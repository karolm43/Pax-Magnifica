"""Taking a waiting play back leaves no trace in history (RULES.md 54.17, T-0906 attempt 3).

The take back is private bookkeeping: the play leaves EVERY stored snapshot in one transaction,
nothing else in any snapshot changes, no rule is settled, and only the owner's own windows are
told to refresh. What other players may know is always read from their projections.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.api.app import create_app
from src.api.bot_runner import EXPECTED_SEQ_HEADER
from src.api.context import AppContext
from src.api.seats import SEAT_TOKEN_HEADER
from src.core import reaction_pause, save_migrations
from src.core.event_store import EventStore
from src.core.game_state import BoostOffer, GameState
from src.core.registry import StaticDataRegistry
from src.core.visibility import project_strict
from tests.test_reactions_agenda import DIRECTIVE, LAW, _revealed

HOST = "host-token-for-tests"
REMOTE = {"X-Forwarded-For": "10.147.17.5"}
RIDER_PARAMS = {"outcome": "for", "tactical": 1, "fleet": 0, "strategic": 2}
HANDS = {"p1": ["lead_rider"], "p2": ["imp_rider"], "p3": ["salvage"]}


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


class Table:
    """A network game with an open agenda pause; every player acts through their own seat."""

    def __init__(self, registry: StaticDataRegistry, db: str | Path = ":memory:") -> None:
        self.clock = [100.0]
        state = _revealed(registry, [LAW, DIRECTIVE], HANDS)
        reaction_pause.sync(state, registry, now=100.0)
        assert state.reaction_pause is not None
        self.app: FastAPI = create_app(
            registry=registry, store=EventStore(db), initial_state=state,
            now=lambda: self.clock[0], network=True, host_token=HOST,
        )
        self.client = TestClient(self.app)
        self.client.__enter__()
        seats = self.client.post("/network/seats", headers={SEAT_TOKEN_HEADER: HOST})
        assert seats.status_code == 200
        self.tokens = {s["player_id"]: s["token"] for s in seats.json()["seats"]}
        self.tokens["host"] = HOST

    @property
    def ctx(self) -> AppContext:
        ctx = self.app.state.ctx
        assert isinstance(ctx, AppContext)
        return ctx

    @property
    def store(self) -> EventStore:
        return self.ctx.service._store

    def post(
        self, who: str, path: str, body: dict[str, Any] | None = None, *, status: int = 200,
        headers: dict[str, str] | None = None,
    ) -> Any:
        response = self.client.post(
            path, json=body, headers={SEAT_TOKEN_HEADER: self.tokens[who], **(headers or {})}
        )
        assert response.status_code == status, response.text
        return response.json()

    def get(self, who: str, path: str) -> Any:
        response = self.client.get(path, headers={SEAT_TOKEN_HEADER: self.tokens[who]})
        assert response.status_code == 200, response.text
        return response.json()

    def queue(self, who: str) -> None:
        self.post(who, "/action-card/play", {
            "player_id": who, "card_id": HANDS[who][0], "actor_id": who, "params": RIDER_PARAMS,
        })

    def answer(self, who: str) -> None:
        self.post(who, "/reaction-pause/pass", {"actor_id": who})

    def take_back(self, who: str = "p1", *, status: int = 200) -> Any:
        return self.post(who, "/reaction-pause/take-back", {"actor_id": who}, status=status)

    def more_time(self, who: str) -> None:
        """A public step of ``who`` that leaves the pause open."""
        self.post(who, "/reaction-pause/wait", {"actor_id": who})

    def view(self, who: str) -> dict[str, Any]:
        state: dict[str, Any] = self.get(who, "/state")["state"]
        return state

    def waiting(self, who: str) -> list[str]:
        """The owner's waiting plays in their OWN projection."""
        return [q["item_id"] for q in self.view(who)["queued_plays"]]

    def rows(self) -> list[tuple[Any, ...]]:
        """The raw stored history, byte for byte, with the pointer."""
        conn = self.store._conn
        rows = [tuple(r) for r in conn.execute("SELECT * FROM snapshots ORDER BY seq")]
        return [*rows, tuple(conn.execute("SELECT current FROM pointer").fetchone())]

    def snapshots(self) -> dict[int, GameState]:
        states = {seq: self.store.load(seq) for seq, _label, _current in self.store.history()}
        return {seq: state for seq, state in states.items() if state is not None}


@pytest.fixture
def table(registry: StaticDataRegistry) -> Iterator[Table]:
    game = Table(registry)
    yield game
    game.client.__exit__(None, None, None)


@pytest.fixture
def twin(registry: StaticDataRegistry) -> Iterator[Table]:
    """The same game, for the "nothing waiting" / "keep" side of a comparison."""
    game = Table(registry)
    yield game
    game.client.__exit__(None, None, None)


def _seqs(table: Table) -> list[int]:
    return [seq for seq, _label, _current in table.store.history()]


# --- 1-2: no way back in history revives the play ----------------------------------------------


def test_take_back_leaves_no_snapshot_with_the_play(table: Table) -> None:
    table.queue("p1")
    table.more_time("p2")  # another player's commit in between: it stored the play too
    table.take_back()
    assert table.waiting("p1") == []

    _first, queued, others = _seqs(table)
    table.post("host", "/undo")
    assert table.store.current_seq() == queued and table.waiting("p1") == []
    table.post("host", "/redo")
    assert table.store.current_seq() == others and table.waiting("p1") == []
    table.post("host", f"/history/goto/{queued}")
    assert table.waiting("p1") == []
    # The answer that queueing made is undone there as well: p1 may play in that window.
    pause = table.view("p1")["reaction_pause"]
    assert "p1" not in pause["passed"] and "p1" not in pause["answered"]
    table.queue("p1")
    assert table.waiting("p1") == ["lead_rider"]


def test_take_back_after_a_host_undo_also_cleans_the_redo_steps(table: Table) -> None:
    table.queue("p1")
    table.more_time("p2")
    table.post("host", "/undo")
    assert table.waiting("p1") == ["lead_rider"]
    table.take_back()
    assert table.get("p3", "/state")["history"]["can_redo"] is True  # nobody sees a cut history
    table.post("host", "/redo")
    assert table.waiting("p1") == []


# --- 3, 6: nothing else changes ----------------------------------------------------------------


def _without_owner_bookkeeping(state: GameState, owner: str) -> dict[str, Any]:
    """The full server state minus the private bookkeeping of ``owner``'s waiting play."""
    data = state.model_dump()
    data["queued_plays"] = [q for q in data["queued_plays"] if q["player_id"] != owner]
    data.pop("queued_play_chain")
    data.pop("queued_play_passes")
    data["players"][owner]["private"]["reaction_prefs"].pop("notices")
    pause = data["reaction_pause"]
    if pause is not None:
        for key in ("passed", "answered", "queued_answered"):
            pause[key] = [pid for pid in pause[key] if pid != owner]
    return data


def test_take_back_changes_nothing_else_in_history(table: Table) -> None:
    table.queue("p1")
    table.more_time("p2")
    table.answer("p2")
    before_rows, before_states = table.rows(), table.snapshots()
    before_view = {who: table.view(who) for who in ("p2", "p3")}
    before_feed = table.get("p3", "/history/activity")
    table.take_back()

    after_rows, after_states = table.rows(), table.snapshots()
    # Pointer, seq, label, created_at, activity and author: the same bytes. Only column 2
    # (state_json) of the three snapshots that held the play differs.
    assert after_rows[-1] == before_rows[-1]
    for old, new in zip(before_rows[:-1], after_rows[:-1], strict=True):
        assert (*new[:2], *new[3:]) == (*old[:2], *old[3:])
    changed = [o[0] for o, n in zip(before_rows[:-1], after_rows[:-1], strict=True) if o != n]
    assert changed == _seqs(table)[1:]
    for seq, state in before_states.items():
        assert _without_owner_bookkeeping(after_states[seq], "p1") == (
            _without_owner_bookkeeping(state, "p1")
        )
        for viewer in ("p2", "p3", None):  # None = an observer
            assert project_strict(after_states[seq], viewer) == project_strict(state, viewer)
    assert {who: table.view(who) for who in ("p2", "p3")} == before_view
    assert table.get("p3", "/history/activity") == before_feed


def test_only_the_taken_back_play_leaves_every_snapshot(table: Table) -> None:
    table.queue("p1")
    table.queue("p2")
    before = table.snapshots()
    table.take_back("p1")
    assert table.waiting("p1") == [] and table.waiting("p2") == ["imp_rider"]
    for seq, state in table.snapshots().items():
        kept = [q for q in before[seq].queued_plays if q.player_id == "p2"]
        assert state.queued_plays == kept
    table.post("host", "/undo")  # the step before p2 queued: neither play waits
    assert table.waiting("p1") == [] and table.waiting("p2") == []
    table.post("host", "/redo")
    assert table.waiting("p2") == ["imp_rider"]


# --- 4: Hold and the player's own Undo ----------------------------------------------------------


def test_hold_and_undo_answer_like_after_a_plain_pass(table: Table, twin: Table) -> None:
    table.queue("p1")
    twin.answer("p1")
    for game in (table, twin):
        game.post("p2", "/reaction-settings/auto-pass", {"actor_id": "p2", "enabled": False})
    table.take_back()

    def answers(game: Table) -> list[Any]:
        return [
            game.get(who, f"{path}?player_id={who}")
            for who in ("p2", "p3")
            for path in ("/hold/candidates", "/undo/mine")
        ]

    assert answers(table) == answers(twin)
    for game in (table, twin):  # the window closes by its clock: the steps can be reached now
        game.clock[0] = 200.0
        game.post("p3", "/reaction-pause/release", {"actor_id": "p3"})
        assert game.view("p3")["reaction_pause"] is None
    assert answers(table) == answers(twin)


# --- 5: a saved game ----------------------------------------------------------------------------


def test_take_back_survives_save_load_and_undo(
    registry: StaticDataRegistry, tmp_path: Path
) -> None:
    path = tmp_path / "take-back.db"
    game = Table(registry, path)
    game.queue("p1")
    game.more_time("p2")
    game.take_back()
    game.client.__exit__(None, None, None)
    game.store.close()

    loaded = EventStore(path)
    try:
        for step in (loaded.current(), loaded.undo(), loaded.undo()):
            assert step is not None
            own = project_strict(step, "p1")
            assert own.queued_plays == []
            assert own.players["p1"].private.action_cards == ["lead_rider"]
    finally:
        loaded.close()


# --- 7-9: all or nothing, silent refusal, no settlement -----------------------------------------


def _sent(table: Table, monkeypatch: pytest.MonkeyPatch) -> list[object]:
    """Every payload any socket would get from now on."""
    sent: list[object] = []

    async def record(payloads: dict[Any, object]) -> None:
        sent.extend(payloads.values())

    monkeypatch.setattr(table.ctx.manager, "_send", record)
    return sent


def test_failed_write_leaves_everything_and_signals_nobody(
    table: Table, monkeypatch: pytest.MonkeyPatch
) -> None:
    table.queue("p1")
    table.more_time("p2")
    last = _seqs(table)[-1]
    before = table.rows()
    # The first snapshot is written, the second one is refused by the database.
    table.store._conn.execute(
        "CREATE TRIGGER disk_full BEFORE UPDATE OF state_json ON snapshots"
        f" WHEN NEW.seq = {last} BEGIN SELECT RAISE(ABORT, 'disk full'); END"
    )
    with table.client.websocket_connect(f"/ws?token={table.tokens['p1']}") as socket:
        socket.receive_json()
        sent = _sent(table, monkeypatch)
        with pytest.raises(sqlite3.IntegrityError, match="disk full"):
            table.take_back()
        assert sent == []
        assert table.rows() == before
        assert table.waiting("p1") == ["lead_rider"]
        table.store._conn.execute("DROP TRIGGER disk_full")
        table.take_back()  # the same request works once the disk does
        assert table.waiting("p1") == []


def test_second_take_back_is_refused_and_silent(
    table: Table, monkeypatch: pytest.MonkeyPatch
) -> None:
    table.queue("p1")
    table.take_back()
    with table.client.websocket_connect(f"/ws?token={table.tokens['p1']}") as socket:
        socket.receive_json()
        sent = _sent(table, monkeypatch)
        before = table.rows()
        table.take_back(status=422)
        assert table.rows() == before and sent == []


def test_take_back_does_not_settle(table: Table) -> None:
    table.queue("p1")
    service = table.ctx.service
    state = service.current_state()
    boost = BoostOffer(
        id="b1", owner="p2", covers="agent:test", beneficiaries=["p3"], hook_seq=0,
        event="agenda.revealed", moment="after", label="A waiting boost",
    )
    state.boosts = [boost]
    service.replace_state(state, label="reaction-wait", settle=False)
    before = service.current_state()
    table.clock[0] += 2.0  # a settlement would also move the clock
    table.take_back()
    after = service.current_state()
    assert after.boosts == [boost]
    assert _without_owner_bookkeeping(after, "p1") == _without_owner_bookkeeping(before, "p1")


# --- 10-11: who is told --------------------------------------------------------------------------


def test_only_the_owner_is_signalled(table: Table) -> None:
    """Per connection: two windows of the owner, another player, a seatless observer."""
    joined = table.client.post("/lobby/watch", json={"name": "Ola"}, headers=REMOTE)
    assert joined.status_code == 200, joined.text
    urls = [f"/ws?token={table.tokens[p]}" for p in ("p1", "p1", "p2")]
    with (
        table.client.websocket_connect(urls[0]) as own,
        table.client.websocket_connect(urls[1]) as own_too,
        table.client.websocket_connect(urls[2]) as other,
        table.client.websocket_connect(
            f"/ws?token={joined.json()['token']}", headers=REMOTE
        ) as observer,
    ):
        sockets = {"own": own, "own_too": own_too, "other": other, "observer": observer}
        inbox: dict[str, list[Any]] = {name: [] for name in sockets}
        by_socket: dict[Any, str] = {}
        for name, socket in sockets.items():
            assert socket.receive_json()["state"] is not None
            by_socket[list(table.ctx.manager._connections)[len(by_socket)]] = name

        async def record(payloads: dict[Any, object]) -> None:
            for target, payload in payloads.items():
                inbox[by_socket[target]].append(payload)

        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(table.ctx.manager, "_send", record)

            def step(action: Any) -> dict[str, list[Any]]:
                for messages in inbox.values():
                    messages.clear()
                action()
                return {
                    name: [m for m in messages if m["type"] == "changed"]
                    for name, messages in inbox.items()
                }

            nothing = step(lambda: table.take_back(status=422))
            assert nothing == {name: [] for name in sockets}

            queued = step(lambda: table.queue("p1"))
            seq = table.store.current_seq()
            signal = [{"type": "changed", "seq": seq}]
            assert queued == {name: signal for name in sockets}  # looks like p1's pass

            # Keeping it (doing nothing) sends nothing; the others must get just that much.
            taken = step(table.take_back)
            assert taken == {"own": signal, "own_too": signal, "other": [], "observer": []}
            assert table.store.current_seq() == seq

            # A public step afterwards reaches everybody again, once.
            public = step(lambda: table.answer("p2"))
            assert public == {
                name: [{"type": "changed", "seq": table.store.current_seq()}] for name in sockets
            }


def test_bot_move_computed_before_the_take_back_stays_legal(table: Table) -> None:
    """The take back keeps the seq, so a bot's earlier move passes the ``X-Expected-Seq``
    guard. It is an action, judged on the state of NOW: it lands and revives nothing."""
    table.queue("p1")
    seq = table.store.current_seq()
    view = json.dumps(table.view("p2"), sort_keys=True)
    table.take_back()
    assert table.store.current_seq() == seq
    assert json.dumps(table.view("p2"), sort_keys=True) == view  # the bot would decide the same
    table.tokens["bot"] = table.ctx.seats.bot_token
    move = {"actor_id": "p2"}
    headers = {EXPECTED_SEQ_HEADER: str(seq), "X-Actor-Id": "p2"}
    with table.client.websocket_connect(f"/ws?token={table.tokens['p1']}"):  # not frozen
        table.post("bot", "/reaction-pause/pass", move, headers=headers)
        # The next one computed for the old line is refused, as before.
        table.post("bot", "/reaction-pause/pass", move, headers=headers, status=409)
    assert "p2" in table.view("p2")["reaction_pause"]["passed"]
    assert table.waiting("p1") == []


# --- attempt 4: the search, the empty rewrite and the remaining risk cases ----------------------


def _store_as(table: Table, version: int | None, extra: dict[str, Any]) -> None:
    """Rewrites the stored snapshots as another writer would: spaced JSON, ``version``."""
    conn = table.store._conn
    for seq, raw in conn.execute("SELECT seq, state_json FROM snapshots").fetchall():
        conn.execute(
            "UPDATE snapshots SET state_json = ?, schema_version = ? WHERE seq = ?",
            (json.dumps({**json.loads(raw), **extra}, indent=1), version, seq),
        )
    conn.commit()


@pytest.mark.parametrize(
    ("version", "extra"),
    [(save_migrations.CURRENT_SAVE_VERSION, {}), (3, {}), (None, {"auto_scored": []})],
    ids=["spaced", "version-3", "before-versions"],
)
def test_take_back_finds_the_play_however_the_snapshot_was_written(
    table: Table, version: int | None, extra: dict[str, Any]
) -> None:
    """Other spacing, an older save version, a field the model no longer has."""
    table.queue("p1")
    table.more_time("p2")
    _store_as(table, version, extra)
    assert table.waiting("p1") == ["lead_rider"]
    table.take_back()
    assert all(state.queued_plays == [] for state in table.snapshots().values())
    versions = [
        row[0]
        for row in table.store._conn.execute("SELECT schema_version FROM snapshots ORDER BY seq")
    ]
    # Rewritten snapshots are in today's shape and say so; the untouched first one stays old.
    assert versions == [version, *[save_migrations.CURRENT_SAVE_VERSION] * 2]


def test_a_take_back_that_rewrote_nothing_is_an_error(
    table: Table, monkeypatch: pytest.MonkeyPatch
) -> None:
    table.queue("p1")
    before = table.rows()
    with table.client.websocket_connect(f"/ws?token={table.tokens['p1']}") as socket:
        socket.receive_json()
        sent = _sent(table, monkeypatch)
        monkeypatch.setattr(table.store, "amend_matching", lambda change, *, holding: 0)
        error = table.take_back(status=500)
        assert "still waiting" in error["detail"]
        assert sent == [] and table.rows() == before
        assert table.waiting("p1") == ["lead_rider"]


def test_take_back_behind_a_resolved_play_leaves_the_resolved_step(table: Table) -> None:
    """The host goes back behind the step that resolved the play; the owner takes it back there.
    The redo step stays what the table saw: the play is resolved in it, never waiting again."""
    table.queue("p1")
    table.more_time("p2")
    asked = table.store.current_seq()
    table.clock[0] = 110.0
    table.answer("p2")
    table.answer("p3")
    table.post("p3", "/reaction-pause/release", {"actor_id": "p3"})
    last = table.store.current_seq()
    resolved = table.ctx.service.current_state()
    assert resolved.queued_plays == []
    assert "lead_rider" not in resolved.players["p1"].private.action_cards
    table.post("host", f"/history/goto/{asked}")  # p2 still thinks: the window has time left
    assert table.waiting("p1") == ["lead_rider"]

    table.take_back()
    assert table.waiting("p1") == []
    assert table.view("p1")["players"]["p1"]["private"]["action_cards"] == ["lead_rider"]
    for _step in range(_seqs(table).index(last or 0) - _seqs(table).index(asked or 0)):
        table.post("host", "/redo")
        assert table.waiting("p1") == []
    assert table.store.current_seq() == last
    assert table.ctx.service.current_state() == resolved


def test_undo_into_a_window_whose_time_is_up_resolves_the_play_again(table: Table) -> None:
    """Undo does not give the window new time, so the play is on the table before the take back
    is read: the request is refused like any other that comes too late."""
    table.queue("p1")
    table.clock[0] = 200.0
    table.post("p3", "/reaction-pause/release", {"actor_id": "p3"})
    resolved = table.ctx.service.current_state()
    table.post("host", "/undo")
    assert table.waiting("p1") == ["lead_rider"]
    table.take_back(status=422)
    assert table.ctx.service.current_state() == resolved


def test_queue_take_back_queue_take_back(table: Table) -> None:
    """The second play is a new one: its take back removes it everywhere as well."""
    table.queue("p1")
    table.take_back()
    table.queue("p1")
    table.more_time("p2")
    assert table.waiting("p1") == ["lead_rider"]
    table.take_back()
    assert all(state.queued_plays == [] for state in table.snapshots().values())
    pause = table.view("p1")["reaction_pause"]
    assert "p1" not in pause["passed"] and "p1" not in pause["answered"]
    table.queue("p1")  # and the window is still open for a third time
    assert table.waiting("p1") == ["lead_rider"]


def test_two_tabs_send_the_same_take_back(table: Table, monkeypatch: pytest.MonkeyPatch) -> None:
    """One lands, the other is refused; both windows hear about it once."""
    table.queue("p1")
    url = f"/ws?token={table.tokens['p1']}"
    with table.client.websocket_connect(url) as one, table.client.websocket_connect(url) as two:
        one.receive_json()
        two.receive_json()
        sent = _sent(table, monkeypatch)

        def press(_tab: int) -> int:
            return table.client.post(
                "/reaction-pause/take-back", json={"actor_id": "p1"},
                headers={SEAT_TOKEN_HEADER: table.tokens["p1"]},
            ).status_code

        with ThreadPoolExecutor(2) as tabs:
            assert sorted(tabs.map(press, range(2))) == [200, 422]
        assert sent == [{"type": "changed", "seq": table.store.current_seq()}] * 2
    assert table.waiting("p1") == []


def test_local_game_signals_its_own_windows(
    registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    """No seats: every window is the trusted local client, so each one refreshes."""
    state = _revealed(registry, [LAW, DIRECTIVE], HANDS)
    reaction_pause.sync(state, registry, now=100.0)
    app = create_app(
        registry=registry, store=EventStore(":memory:"), initial_state=state, now=lambda: 100.0
    )
    with TestClient(app) as client:
        played = client.post("/action-card/play", json={
            "player_id": "p1", "card_id": "lead_rider", "actor_id": "p1", "params": RIDER_PARAMS,
        })
        assert played.status_code == 200, played.text
        with client.websocket_connect("/ws") as one, client.websocket_connect("/ws") as two:
            one.receive_json()
            two.receive_json()
            sent: list[object] = []

            async def record(payloads: dict[Any, object]) -> None:
                sent.extend(payloads.values())

            monkeypatch.setattr(app.state.ctx.manager, "_send", record)
            taken = client.post("/reaction-pause/take-back", json={"actor_id": "p1"})
            assert taken.status_code == 200, taken.text
            seq = app.state.ctx.service.current_seq()
            assert sent == [{"type": "changed", "seq": seq}] * 2
        assert app.state.ctx.service.current_state().queued_plays == []
