"""History of finished games (T-0841): one record per finished game, written by the server.

The games end through the real host route (``PUT /state``), so the record comes from the
table's own change listener, never from a call made by the test.
"""

from __future__ import annotations

import sqlite3
import threading
import time
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any, cast

import pytest
from fastapi import FastAPI
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

from src.api.accounts import GAME_RECORDS_LIMIT, AccountStore, GameRecord, GameRecordPlayer
from src.api.context import TABLE_HEADER, AppContext
from src.api.seats import SEAT_TOKEN_HEADER
from src.core import bot_seat, elimination
from src.core.event_store import EventStore
from src.core.game_state import ControlType, EliminatedPlayer, GameState, PlayerState
from tests.test_tables_api import (
    _account,
    _admin,
    _app,
    _create,
    _flatten_routes,
    _join,
    _login,
    _store,
)

URL = "/lobby-hub/history"


class Table:
    """A started game: Alice (table host, p1) and Bob (p2), plus Carol who never sits."""

    def __init__(self, tmp_path: Path, visibility: str = "public") -> None:
        self.app = _app(tmp_path)
        self.admin = _admin(self.app)
        self.alice, self.alice_id = _account(self.app, self.admin, "Alice")
        self.bob, self.bob_id = _account(self.app, self.admin, "Bob")
        self.carol, self.carol_id = _account(self.app, self.admin, "Carol")
        self.id: str = _create(self.alice, "Friday", visibility)["table_id"]
        if visibility == "private":
            for nick in ("Bob", "Carol"):
                res = self.alice.post(f"/tables/{self.id}/invite", json={"nick": nick})
                assert res.status_code == 200, res.text
        self.headers = {TABLE_HEADER: self.id}
        members = [_join(client, self.id).json()["member_id"] for client in (self.alice, self.bob)]
        self.new_game()
        self.ctx.seats.bind({"p1": members[0], "p2": members[1]})

    @property
    def ctx(self) -> AppContext:
        ctx = self.app.state.tables.get(self.id)
        assert ctx is not None
        return cast(AppContext, ctx)

    def new_game(self) -> None:
        res = self.alice.post(
            "/game/new",
            json={"players": [{"faction_id": "sol"}, {"faction_id": "arborec"}]},
            headers=self.headers,
        )
        assert res.status_code == 200, res.text

    def put(self, state: GameState, *, wait: bool = True) -> None:
        res = self.alice.put(
            "/state", json=state.model_dump(mode="json"), headers=self.headers
        )
        assert res.status_code == 200, res.text
        if wait:
            self.wait_recorded()

    def wait_recorded(self) -> None:
        """The record is written after the answer; until then it counts as in flight."""
        _until(lambda: self.ctx.in_flight == 0)

    def end(self, winner: str = "p1", *, vp: tuple[int, int] = (10, 7)) -> None:
        self.put(_ended(self.ctx.service.current_state(), winner, vp))

    def post(self, path: str) -> None:
        res = self.alice.post(path, json={}, headers=self.headers)
        assert res.status_code == 200, res.text
        self.wait_recorded()


def _until(done: Callable[[], bool]) -> None:
    deadline = time.monotonic() + 20
    while not done():
        assert time.monotonic() < deadline, "timed out"
        time.sleep(0.01)


def _ended(state: GameState, winner: str, vp: tuple[int, int]) -> GameState:
    state = state.clone()
    state.players["p1"].victory_points, state.players["p2"].victory_points = vp
    state.winner_id = winner
    state.round_number = 5
    return state


def _records(client: TestClient) -> list[dict[str, Any]]:
    res = client.get(URL)
    assert res.status_code == 200, res.text
    return cast(list[dict[str, Any]], res.json())


def _names(record: dict[str, Any]) -> list[str]:
    return [p["name"] for p in record["players"]]


def _winner(record: dict[str, Any]) -> list[str]:
    return [p["name"] for p in record["players"] if p["winner"]]


def test_finished_game_is_recorded_once_with_players_winner_and_rounds(tmp_path: Path) -> None:
    table = Table(tmp_path)
    assert _records(table.carol) == []  # a running game is not history

    table.end()
    (record,) = _records(table.carol)  # public: everybody logged in sees it
    assert record["table_name"] == "Friday" and record["rounds"] == 5
    assert record["ended_at"] > 0
    assert record["players"] == [
        {"name": "Alice", "faction": "sol", "victory_points": 10, "place": 1, "winner": True},
        {"name": "Bob", "faction": "arborec", "victory_points": 7, "place": 2, "winner": False},
    ]
    assert table.carol.get(f"{URL}/{record['id']}").json() == record
    listed = table.alice.get("/tables").json()
    assert [t["state"] for t in listed] == ["finished"]

    table.post("/epilogue/open")  # more steps after the end write nothing new
    assert _records(table.carol) == [record]


def test_reload_of_the_server_and_of_the_save_keeps_the_one_record(tmp_path: Path) -> None:
    table = Table(tmp_path)
    table.end()
    before = _records(table.alice)
    save = table.ctx.save_name
    res = table.alice.post("/saves/load", json={"name": save}, headers=table.headers)
    assert res.status_code == 200, res.text
    table.post("/epilogue/open")
    assert _records(table.alice) == before

    second = _app(tmp_path)
    with TestClient(second) as client:
        _login(second, client, "Alice")
        assert second.state.tables.get(table.id) is not None
        assert _records(client) == before


def test_game_that_ended_without_a_record_gets_one_at_the_next_start(tmp_path: Path) -> None:
    """The server died between the last move and the record (or the save is older).

    The record describes the step that ended the game, not the later one the save stands on.
    """
    table = Table(tmp_path)
    covered = bot_seat.cover_seat(table.ctx.service.current_state(), "p1")
    ended = _ended(covered, "p2", (6, 10))
    # Straight into the save, no broadcast: the listener is never told.
    table.ctx.service.replace_state(ended, label="test:end")
    table.ctx.service.replace_state(bot_seat.uncover_seat(ended, "p1"), label="test:back")
    assert _records(table.alice) == []

    second = _app(tmp_path)
    with TestClient(second) as client:
        _login(second, client, "Alice")
        (record,) = _records(client)
        assert _winner(record) == ["Bob"]
        assert _names(record) == ["Bob", "bot (for Alice)"]


def test_undo_past_the_end_and_a_new_end_leave_one_record_with_the_last_result(
    tmp_path: Path,
) -> None:
    table = Table(tmp_path)
    table.end("p1", vp=(10, 7))
    (first,) = _records(table.alice)

    table.post("/undo")
    assert table.ctx.service.current_state().winner_id is None
    assert _records(table.alice) == [first]  # kept until the game ends again
    table.post("/redo")
    assert _records(table.alice) == [first]  # the same end

    table.post("/undo")
    table.end("p2", vp=(9, 10))
    (last,) = _records(table.alice)
    assert last["id"] == first["id"]
    assert _winner(last) == ["Bob"]
    assert [p["victory_points"] for p in last["players"]] == [10, 9]


def test_second_game_at_the_same_table_is_a_second_record(tmp_path: Path) -> None:
    table = Table(tmp_path)
    table.end("p1")
    table.new_game()
    assert len(_records(table.alice)) == 1
    table.end("p2", vp=(3, 10))
    assert [_winner(r) for r in _records(table.alice)] == [["Bob"], ["Alice"]]


def test_covered_seat_reads_bot_for_nick_even_when_the_player_returns_after_the_end(
    tmp_path: Path,
) -> None:
    table = Table(tmp_path)
    table.put(bot_seat.cover_seat(table.ctx.service.current_state(), "p2"))
    table.end()
    assert _names(_records(table.alice)[0]) == ["Alice", "bot (for Bob)"]

    table.put(bot_seat.uncover_seat(table.ctx.service.current_state(), "p2"))
    assert _names(_records(table.alice)[0]) == ["Alice", "bot (for Bob)"]


def test_player_who_returned_before_the_end_is_not_a_bot(tmp_path: Path) -> None:
    table = Table(tmp_path)
    table.put(bot_seat.cover_seat(table.ctx.service.current_state(), "p2"))
    table.put(bot_seat.uncover_seat(table.ctx.service.current_state(), "p2"))
    table.end()
    assert _names(_records(table.alice)[0]) == ["Alice", "Bob"]


def test_host_seat_without_a_member_entry_is_the_table_hosts_account(tmp_path: Path) -> None:
    table = Table(tmp_path, "private")
    alice_member = next(m for m in table.ctx.seats.members() if m.name == "Alice")
    table.ctx.seats.kick(alice_member.member_id)
    table.ctx.seats.bind({"p1": "host"})
    table.end()
    (record,) = _records(table.alice)
    assert _names(record) == ["Alice", "Bob"]


def test_ties_share_a_place_and_an_eliminated_player_is_last(tmp_path: Path) -> None:
    table = Table(tmp_path)
    state = table.ctx.service.current_state()
    for pid, vp in (("p3", 7), ("p4", 4)):
        state.players[pid] = PlayerState(player_id=pid, display_name=pid, victory_points=vp)
        state.seating_order.append(pid)
    state.players["p5"] = bot_seat.cover_seat(state, "p4").players["p4"].model_copy(
        update={"player_id": "p5", "display_name": "", "covered_from": None, "victory_points": 10}
    )  # an ordinary bot, level with the winner
    state.seating_order.append("p5")
    state.eliminated_players = [
        EliminatedPlayer(player_id="p6", faction="hacan", display_name="Gone", round_number=2)
    ]
    table.put(_ended(state, "p1", (10, 7)))

    (record,) = _records(table.alice)
    assert [(p["name"], p["victory_points"], p["place"]) for p in record["players"]] == [
        ("Alice", 10, 1),
        ("Bot", 10, 2),
        ("Bob", 7, 3),
        ("p3", 7, 3),
        ("p4", 4, 5),
        ("Gone", None, 6),
    ]
    assert _winner(record) == ["Alice"]


def test_eliminated_covered_seat_and_eliminated_bot_keep_their_labels(tmp_path: Path) -> None:
    table = Table(tmp_path)
    state = table.ctx.service.current_state()
    for pid, control in (("p3", ControlType.BOT), ("p4", ControlType.HUMAN)):
        state.players[pid] = PlayerState(player_id=pid, control_type=control)
        state.seating_order.append(pid)
    table.put(bot_seat.cover_seat(state, "p2"))
    for pid in ("p2", "p3", "p4"):  # three steps, each looked up on its own
        state = table.ctx.service.current_state()
        elimination.eliminate(state, table.ctx.registry, pid)
        table.put(state)
    state = table.ctx.service.current_state()
    state.winner_id = "p1"
    table.put(state)

    (record,) = _records(table.alice)
    assert [(p["name"], p["place"]) for p in record["players"]] == [
        ("Alice", 1),
        ("bot (for Bob)", 2),
        ("Bot", 2),
        ("Player", 2),
    ]


def test_ordinary_move_costs_nothing_extra(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    table = Table(tmp_path)
    table.put(table.ctx.service.current_state())
    parsed: list[int] = []
    parse = EventStore._parse

    def counting(state_json: str, version: int | None) -> GameState:
        parsed.append(1)
        return parse(state_json, version)

    monkeypatch.setattr(EventStore, "_parse", staticmethod(counting))

    def cost() -> int:
        state = table.ctx.service.current_state()
        parsed.clear()
        table.put(state)
        return len(parsed)

    with_history = cost()
    table.ctx.service._listeners.clear()
    assert with_history == cost() > 0


def test_recorded_end_is_neither_rebuilt_nor_written_again(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    table = Table(tmp_path)
    saved: list[int] = []
    save = AccountStore.save_game_record

    def counting(store: AccountStore, record: GameRecord) -> None:
        saved.append(record.end_seq)
        save(store, record)

    monkeypatch.setattr(AccountStore, "save_game_record", counting)
    table.end()
    for path in ("/epilogue/open", "/undo", "/undo", "/redo"):
        table.post(path)
    assert len(saved) == 1


def test_two_tables_ending_together_are_both_recorded(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Both writes are open at once: neither blocks the event loop the other needs."""
    table = Table(tmp_path)
    second_id = _create(table.alice, "Saturday")["table_id"]
    first_id, first_ctx, second_ctx = table.id, table.ctx, table.app.state.tables.get(second_id)
    together = threading.Barrier(2, timeout=10)
    save = AccountStore.save_game_record

    def meeting(store: AccountStore, record: GameRecord) -> None:
        together.wait()
        save(store, record)

    monkeypatch.setattr(AccountStore, "save_game_record", meeting)
    state = _ended(first_ctx.service.current_state(), "p1", (10, 7))
    for table_id in (first_id, second_id):
        table.id, table.headers = table_id, {TABLE_HEADER: table_id}
        table.put(state, wait=False)
    _until(lambda: first_ctx.in_flight == second_ctx.in_flight == 0)
    assert {r["table_name"] for r in _records(table.alice)} == {"Friday", "Saturday"}


@pytest.mark.parametrize("meanwhile", ["undo", "new game", "delete table"])
def test_change_during_the_write_waits_and_the_record_is_of_the_end(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, meanwhile: str
) -> None:
    table = Table(tmp_path)
    ctx, release = table.ctx, threading.Event()
    save_name = ctx.save_name
    save = AccountStore.save_game_record
    order: list[str] = []

    def slow(store: AccountStore, record: GameRecord) -> None:
        assert release.wait(20)
        order.append("recorded")
        assert record.save_name == save_name == ctx.save_name
        assert ctx.service.current_state().winner_id == "p1"
        save(store, record)

    monkeypatch.setattr(AccountStore, "save_game_record", slow)
    table.put(_ended(ctx.service.current_state(), "p1", (10, 7)), wait=False)
    threading.Timer(0.3, release.set).start()
    if meanwhile == "undo":
        table.post("/undo")
        assert ctx.service.current_state().winner_id is None
    elif meanwhile == "new game":
        table.new_game()
        assert ctx.save_name != save_name
    else:
        assert table.alice.delete(f"/tables/{table.id}").status_code == 200
        _until(lambda: _store(table.app).get_table(table.id) is None)
    order.append(meanwhile)
    assert order == ["recorded", meanwhile]
    (record,) = _records(table.alice)
    assert _winner(record) == ["Alice"]


def test_save_without_a_winner_fact_is_recorded_from_its_current_state(tmp_path: Path) -> None:
    """A save from before the Activity feed: no step says where the game ended."""
    table = Table(tmp_path)
    ended = _ended(table.ctx.service.current_state(), "p1", (10, 7))
    table.ctx.service.replace_state(ended, label="test:end")
    conn = table.ctx.service._store._conn
    conn.execute("UPDATE snapshots SET activity_json = NULL")
    conn.commit()

    second = _app(tmp_path)
    with TestClient(second) as client:
        _login(second, client, "Alice")
        (record,) = _records(client)
        assert _names(record) == ["Alice", "Bob"] and record["ended_at"] > 0
        (stored,) = _store(second).list_game_records(table.alice_id)
        assert stored.end_seq == 0


def test_list_holds_the_newest_hundred_visible_games(tmp_path: Path) -> None:
    store = AccountStore(tmp_path / "accounts.sqlite", now=lambda: 1.0)
    for n in range(101):
        store.save_game_record(GameRecord("t1", f"{n}.db", 1, f"G{n}", "public", 5, (), float(n)))
    for n in range(5):  # newer, but not for this account: they must not take a place
        store.save_game_record(GameRecord("t2", f"{n}.db", 1, "X", "private", 5, (), 500.0))
    listed = store.list_game_records(1)
    assert GAME_RECORDS_LIMIT == 100
    assert [r.table_name for r in listed] == [f"G{n}" for n in range(100, 0, -1)]
    (oldest,) = store.list_game_records(1, record_id=1)  # still there by id
    assert oldest.table_name == "G0"
    store.close()


def test_private_game_is_visible_only_to_its_players_and_the_admin(tmp_path: Path) -> None:
    table = Table(tmp_path, "private")
    table.end()
    (record,) = _records(table.alice)
    url = f"{URL}/{record['id']}"
    for client in (table.alice, table.bob, table.admin):
        assert _records(client) == [record]
        assert client.get(url).json() == record

    # Carol was even invited, but did not play: same answer as for a game that is not there.
    assert _records(table.carol) == []
    hidden, missing = table.carol.get(url), table.carol.get(f"{URL}/999999")
    assert hidden.status_code == missing.status_code == 404
    assert hidden.json() == missing.json()

    # Without a login there is nothing, and a seat token alone is not a login.
    token = next(m.token for m in table.ctx.seats.members() if m.name == "Bob")
    anonymous = TestClient(table.app)
    for headers in ({}, {"X-Seat-Token": token, TABLE_HEADER: table.id}):
        assert anonymous.get(URL, headers=headers).status_code == 401
        assert anonymous.get(url, headers=headers).status_code == 401


def test_record_outlives_its_table_and_a_deleted_account(tmp_path: Path) -> None:
    table = Table(tmp_path, "private")
    table.end()
    (record,) = _records(table.alice)
    assert table.admin.delete(f"/admin/accounts/{table.bob_id}").status_code == 200
    assert table.alice.delete(f"/tables/{table.id}").status_code == 200
    assert _records(table.alice) == [record]


def test_failing_history_never_breaks_the_move(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    table = Table(tmp_path)

    def broken(_self: AccountStore, _record: GameRecord) -> None:
        raise sqlite3.OperationalError("disk full")

    with monkeypatch.context() as patch:
        patch.setattr(AccountStore, "save_game_record", broken)
        table.end()
    assert table.ctx.service.current_state().winner_id == "p1"
    assert _records(table.alice) == []
    table.post("/epilogue/open")  # the next change writes it after all
    assert len(_records(table.alice)) == 1


def _history_routes(app: FastAPI) -> Iterator[APIRoute]:
    return (r for r in _flatten_routes(list(app.routes)) if r.path.startswith(URL))


def test_no_route_writes_history(tmp_path: Path) -> None:
    table = Table(tmp_path)
    table.end()
    (record,) = _records(table.alice)
    routes = list(_history_routes(table.app))
    assert {r.path for r in routes} == {URL, URL + "/{record_id}"}
    assert all(r.methods == {"GET"} for r in routes)
    for client in (table.alice, table.admin):
        for url in (URL, f"{URL}/{record['id']}"):
            for method in ("POST", "PUT", "PATCH", "DELETE"):
                assert client.request(method, url, json={}).status_code == 405
    assert _records(table.alice) == [record]


def test_accounts_db_made_before_this_ticket_opens_and_takes_records(tmp_path: Path) -> None:
    path = tmp_path / "accounts.sqlite"
    old = AccountStore(path, now=lambda: 1.0)
    account = old.create_admin("Root", "correct horse battery")
    old.create_table("t1", name="Old", creator_account_id=account.id)
    old.close()
    conn = sqlite3.connect(str(path))  # what the file looked like before T-0841
    conn.executescript("DROP TABLE game_record_players; DROP TABLE game_records;")
    conn.commit()
    conn.close()

    store = AccountStore(path, now=lambda: 2.0)
    assert store.get_account(account.id) == account
    assert store.get_table("t1") is not None
    assert store.list_game_records(account.id) == []
    player = GameRecordPlayer(nick="Root", place=1, account_id=account.id, winner=True)
    stranger = GameRecordPlayer(nick="Lost", place=2, account_id=77)  # no such account
    store.save_game_record(
        GameRecord("t1", "g.db", 3, "Old", "private", 5, (player, stranger))
    )
    (record,) = store.list_game_records(account.id)
    assert record.ended_at == 2.0 and record.players[0] == player
    assert record.players[1].account_id is None
    store.close()


def test_default_table_has_no_history(tmp_path: Path) -> None:
    """Local play (no account, no lobby table) is not recorded."""
    app = _app(tmp_path)
    host = {SEAT_TOKEN_HEADER: app.state.ctx.seats.host_token}
    state = GameState(players={"p1": PlayerState(player_id="p1")}, seating_order=["p1"])
    state.winner_id = "p1"
    ended = _admin(app).put("/state", json=state.model_dump(mode="json"), headers=host)
    assert ended.status_code == 200, ended.text
    assert _store(app).list_game_records(1, is_admin=True) == []
