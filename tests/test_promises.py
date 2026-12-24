"""Promise cards - RULES.md 47.9 (``core/promises.py``, ``api/routers/promises.py``)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Literal

import pytest
from fastapi.testclient import TestClient
from httpx2 import Response
from starlette.websockets import WebSocketDisconnect

from src.api.actor import ACTOR_HEADER
from src.api.app import create_app
from src.api.seats import SEAT_TOKEN_HEADER
from src.core import cooperative, debt, promises, settle_labels
from src.core.event_store import EventStore
from src.core.game_state import (
    BoostOffer,
    GameState,
    Phase,
    PromiseTerms,
)
from src.core.registry import StaticDataRegistry
from src.core.visibility import project_all_redacted, project_for_viewer, project_strict
from src.engine.actions import EngineContext
from src.engine.observation import observe
from tests.setup_helpers import ApiClientFactory
from tests.test_transaction import _grid, _state

MARK = "zzmarker"
MARK_TG, MARK_COMMODITIES = 73219, 86427
MARKERS = (MARK, str(MARK_TG), str(MARK_COMMODITIES))
HOST = "host-token-for-tests"
REMOTE = {"X-Forwarded-For": "10.147.17.5"}
WEB_DATA = "/api/public/game/g/web-data"


def terms(text: str = "", tg: int = 0, commodities: int = 0) -> PromiseTerms:
    return PromiseTerms(text=text, tg=tg, commodities=commodities)


SECRET = terms(f"{MARK} I will not attack", MARK_TG, MARK_COMMODITIES)


def leaks(text: str) -> list[str]:
    return [marker for marker in MARKERS if marker in text]


# --- core -----------------------------------------------------------------------------------


def test_give_keep_returns_the_tokens() -> None:
    given = promises.give(_state(), "p1", "p2", terms(" I will not attack you ", tg=2))
    promise = given.promises[0]
    assert (promise.id, promise.giver, promise.holder) == (1, "p1", "p2")
    assert promise.text == "I will not attack you"
    assert (promise.state, promise.private) == ("open", False)
    assert given.debt_tokens == {"p2": {"p1": {"tg": 2}}}
    kept = promises.close(given, "p2", 1, "kept")
    assert kept.promises[0].state == "kept"
    assert kept.debt_tokens == {}
    # A table aid: no player record changes (that is what lets the author undo it).
    assert kept.players == given.players == _state().players


def test_broken_leaves_the_tokens_until_they_are_returned_by_hand() -> None:
    given = promises.give(_state(), "p1", "p2", terms("refresh", commodities=2))
    broken = promises.close(given, "p2", 1, "broken")
    assert broken.promises[0].state == "broken"
    assert debt.held_tokens(broken, "p2", "p1", "commodities") == 2
    assert debt.return_debt_tokens(broken, "p2", "p1", 2, "commodities").debt_tokens == {}


@pytest.mark.parametrize(
    ("bad", "error"),
    [
        (terms("   "), "Write what you promise"),
        (terms("x" * 501), "too long"),
        (terms("x", tg=-1), "negative"),
    ],
)
def test_a_promise_needs_a_text_or_debt(bad: PromiseTerms, error: str) -> None:
    with pytest.raises(ValueError, match=error):
        promises.give(_state(), "p1", "p2", bad)
    assert promises.give(_state(), "p1", "p2", terms(tg=1)).promises[0].text == ""
    for giver, holder in (("p1", "p1"), ("p1", "nobody")):
        with pytest.raises(ValueError):
            promises.give(_state(), giver, holder, terms("x"))


@pytest.mark.parametrize("phase", list(Phase))
def test_any_phase_and_not_a_neighbour(phase: Phase) -> None:
    state = _state()
    state.phase = phase
    # p3 is nobody's neighbour and p1 is the active player.
    assert promises.give(state, "p3", "p2", terms("my vote")).promises[0].giver == "p3"


def test_only_the_holder_ends_a_promise_and_only_once() -> None:
    given = promises.give(_state(), "p1", "p2", terms("x"))
    for stranger in ("p1", "p3"):
        with pytest.raises(ValueError, match="do not hold"):
            promises.close(given, stranger, 1, "kept")
    with pytest.raises(ValueError, match="do not hold"):
        promises.close(given, "p2", 7, "kept")
    done = promises.close(given, "p2", 1, "broken")
    results: tuple[Literal["kept", "broken"], ...] = ("kept", "broken")
    for result in results:
        with pytest.raises(ValueError, match="do not hold"):
            promises.close(done, "p2", 1, result)


def test_private_debt_is_apart_from_public_debt() -> None:
    state = debt.give_debt_tokens(_state(), "p1", "p2", 3)
    state = promises.give(state, "p1", "p2", terms("quiet", tg=2), private=True)
    assert state.debt_tokens == {"p2": {"p1": {"tg": 3}}}
    assert state.private_debt_tokens == {"p2": {"p1": {"tg": 2}}}
    state = debt.return_debt_tokens(state, "p2", "p1", 1)  # part of the public debt
    state = promises.close(state, "p2", 1, "kept")
    assert state.debt_tokens == {"p2": {"p1": {"tg": 2}}}
    assert state.private_debt_tokens == {}


def test_tokens_returned_by_hand_are_not_returned_twice() -> None:
    state = promises.give(_state(), "p1", "p2", terms("first", tg=2))
    state = promises.give(state, "p1", "p2", terms("second", tg=2))
    state = debt.return_debt_tokens(state, "p2", "p1", 2)  # the first one, paid by hand
    state = promises.close(state, "p2", 1, "kept")
    assert debt.held_tokens(state, "p2", "p1") == 2  # the second one is still covered
    state = promises.close(state, "p2", 2, "kept")
    assert state.debt_tokens == {}


@pytest.mark.parametrize("private", [False, True])
def test_new_loose_debt_is_not_taken_by_kept(private: bool) -> None:
    state = promises.give(_state(), "p1", "p2", terms("x", tg=3), private=private)
    state = debt.return_debt_tokens(state, "p2", "p1", 2, private=private)
    assert state.promises[0].paid == {"tg": 2}
    state = debt.give_debt_tokens(state, "p1", "p2", 5, private=private)  # something else
    state = promises.close(state, "p2", 1, "kept")
    assert debt.held_tokens(state, "p2", "p1", private=private) == 5


def test_a_hand_return_counts_loose_tokens_first() -> None:
    """The limit written in RULES.md 47.9: a token does not say which debt it stands for."""
    state = debt.give_debt_tokens(_state(), "p1", "p2", 2)
    state = promises.give(state, "p1", "p2", terms("x", tg=2))
    state = debt.return_debt_tokens(state, "p2", "p1", 2)  # perhaps meant for the promise
    assert state.promises[0].paid == {}
    assert promises.close(state, "p2", 1, "kept").debt_tokens == {}


def test_a_hand_return_pays_the_oldest_promise_by_number() -> None:
    state = promises.give(_state(), "p1", "p2", terms("old", tg=2))
    state = promises.give(state, "p1", "p2", terms("new", tg=2))
    state.promises.reverse()  # the place in the list says nothing
    state = debt.return_debt_tokens(state, "p2", "p1", 3)
    assert {p.id: p.paid for p in state.promises} == {1: {"tg": 2}, 2: {"tg": 1}}


def test_a_promise_is_found_by_its_number() -> None:
    state = _state()
    for text in ("a", "b", "c"):
        state = promises.give(state, "p1", "p2", terms(text))
    del state.promises[0]
    state = promises.give(state, "p1", "p2", terms("d"))
    assert [p.id for p in state.promises] == [2, 3, 4]
    state = promises.close(state, "p2", 3, "broken")
    assert [(p.text, p.state) for p in state.promises] == [
        ("b", "open"), ("c", "broken"), ("d", "open")
    ]
    with pytest.raises(ValueError, match="do not hold"):
        promises.close(state, "p2", 1, "kept")


def test_reveal_shows_the_text_and_never_the_amounts() -> None:
    state = promises.give(_state(), "p1", "p2", SECRET, private=True)
    for early in (state, promises.close(state, "p2", 1, "kept")):
        with pytest.raises(ValueError, match="broken"):
            promises.reveal(early, "p2", 1)
    state = promises.close(state, "p2", 1, "broken")
    assert project_strict(state, "p3").promises[0].text == ""
    with pytest.raises(ValueError):
        promises.reveal(state, "p1", 1)  # the giver does not decide
    seen = project_strict(promises.reveal(state, "p2", 1), "p3").promises[0]
    assert seen.text == SECRET.text
    assert (seen.tg, seen.commodities, seen.hidden) == (0, 0, True)


def test_eliminated_player() -> None:
    state = promises.give(_state(), "p1", "p2", terms("x", tg=2))
    state = promises.give(state, "p2", "p3", terms("y"))
    del state.players["p1"]
    assert promises.close(state, "p2", 1, "kept").promises[0].state == "kept"
    assert project_strict(state, None).promises[0].text == "x"


def test_projections_of_a_state_without_players_hide_it_too() -> None:
    state = promises.give(_state(), "p1", "p2", SECRET, private=True)
    state.players = {}
    for view in (
        project_all_redacted(state), project_strict(state, None), project_strict(state, "p1"),
        project_for_viewer(state, "p1"),
    ):
        assert leaks(view.model_dump_json()) == []
        assert view.private_debt_tokens == {} and view.promises[0].hidden


def test_projections_hide_a_private_promise() -> None:
    state = promises.give(_state(), "p1", "p2", SECRET, private=True)
    state = debt.return_debt_tokens(state, "p2", "p1", 5, private=True)
    registry = StaticDataRegistry()
    ctx = EngineContext(registry=registry, grid=_grid(), now=0.0)
    for view in (
        project_strict(state, "p3"),
        project_strict(state, None),
        project_for_viewer(state, "p3"),
        observe(state, ctx, "p3").view,
    ):
        assert leaks(view.model_dump_json()) == []
        seen = view.promises[0]
        assert (seen.giver, seen.holder, seen.state, seen.hidden) == ("p1", "p2", "open", True)
        assert view.private_debt_tokens == {} and seen.paid == {}
    for party in ("p1", "p2"):
        mine = project_strict(state, party)
        assert mine.promises == state.promises
        assert mine.private_debt_tokens == state.private_debt_tokens
    assert state.promises[0].text == SECRET.text  # the input is not touched


def test_old_save_loads_with_its_debt_unchanged() -> None:
    raw = json.loads(debt.give_debt_tokens(_state(), "p1", "p2", 3).model_dump_json())
    for field in ("promises", "private_debt_tokens", "proposals"):
        del raw[field]
    loaded = GameState.model_validate(raw)
    assert loaded.debt_tokens == {"p2": {"p1": {"tg": 3}}}
    assert loaded.promises == [] and loaded.proposals == []


def test_promises_do_not_prune_boosts() -> None:
    before = _state()
    before.boosts = [
        BoostOffer(id="b1", owner="p2", hook_id="h", covers="p2", hook_seq=0, event="e", moment="w")
    ]
    for label in (
        settle_labels.deal_step("promise", "give", "p1", "p2", private=False),
        settle_labels.deal_step("proposal", "agree", "p1", "p2", private=True),
    ):
        after = before.clone()
        cooperative.prune(before, after, label)
        assert [b.id for b in after.boosts] == ["b1"]


# --- API ------------------------------------------------------------------------------------


@pytest.fixture
def client(api_client: ApiClientFactory) -> TestClient:
    return api_client(
        create_app(
            registry=StaticDataRegistry(), store=EventStore(":memory:"), initial_state=_state(),
            now=lambda: 1000.0,
        )
    )


@pytest.fixture
def table(api_client: ApiClientFactory, tmp_path: Path) -> Table:
    return Table(
        api_client(
            create_app(
                registry=StaticDataRegistry(), store=EventStore(":memory:"),
                initial_state=_state(), now=lambda: 1000.0, network=True, host_token=HOST,
                bug_reports_dir=tmp_path,
            )
        )
    )


OUTPUTS = (
    WEB_DATA, f"{WEB_DATA}?viewing_player=p1", f"{WEB_DATA}?viewing_player=p2", "/state",
    "/history", "/history/activity", "/chat", "/chat?player=p2", "/transactions/state",
    "/transactions/state?player=p2", "/offers", "/api/game/local/hand",
    UNDO_OF_P2 := "/undo/mine?player_id=p2", "/network/me", "/map",
)


class Table:
    """A network game: p1 and p2 make deals, p3 and a spectator look on."""

    def __init__(self, client: TestClient) -> None:
        self.client = client
        seats = client.post("/network/seats", headers={SEAT_TOKEN_HEADER: HOST}).json()["seats"]
        self.tokens = {s["player_id"]: s["token"] for s in seats}
        watch = client.post("/lobby/watch", json={"name": "Watcher"}, headers=REMOTE).json()
        self.tokens["spectator"] = watch["token"]

    @property
    def state(self) -> GameState:
        return self.client.app.state.ctx.service.current_state()  # type: ignore[attr-defined, no-any-return]

    def headers(self, who: str) -> dict[str, str]:
        return {SEAT_TOKEN_HEADER: self.tokens[who], **REMOTE}

    def try_post(self, who: str, path: str, **body: object) -> Response:
        return self.client.post(path, json=body, headers=self.headers(who))

    def post(self, who: str, path: str, **body: object) -> Response:
        response = self.try_post(who, path, **body)
        assert response.status_code == 200, response.text
        return response

    def give(self, private: bool = True) -> None:
        self.post(
            "p1", "/promises/give", giver_id="p1", holder_id="p2", private=private,
            **SECRET.model_dump(),
        )

    def outputs(self, who: str) -> dict[str, str]:
        """Everything the server tells ``who`` now, a fresh WebSocket (reconnect) included."""
        out = {}
        for path in (*OUTPUTS, *([] if who == "spectator" else [f"/undo/mine?player_id={who}"])):
            response = self.client.get(path, headers=self.headers(who))
            # An unexpected refusal would make the search in the text pass for nothing.
            expected = 403 if path == UNDO_OF_P2 and who != "p2" else 200
            assert response.status_code == expected, (who, path, response.text)
            out[path] = response.text
        with self.client.websocket_connect(f"/ws?token={self.tokens[who]}") as ws:
            out["/ws"] = json.dumps(ws.receive_json())
        return out

    def assert_no_leak(self) -> None:
        for who in ("p3", "spectator"):
            for path, text in self.outputs(who).items():
                assert leaks(text) == [], (who, path)
        # The labels and the feed are the same for everybody, so also in the host's copy; and
        # p3's view opened by the host. The host's own view shows it: see the policy test.
        for path in ("/history", "/history/activity", f"{WEB_DATA}?viewing_player=p3"):
            response = self.client.get(path, headers={SEAT_TOKEN_HEADER: HOST})
            assert response.status_code == 200
            assert leaks(response.text) == [], ("host", path)

    def web_data(self, who: str) -> dict[str, Any]:
        return dict(self.client.get(WEB_DATA, headers=self.headers(who)).json())


def debt_of(web_data: dict[str, Any], color: str, field: str) -> Any:
    return next(p[field] for p in web_data["playerData"] if p["color"] == color)


def test_private_promise_marker_is_in_no_output(table: Table) -> None:
    with table.client.websocket_connect(f"/ws?token={table.tokens['p3']}") as ws:
        assert leaks(json.dumps(ws.receive_json())) == []
        table.give()
        table.assert_no_leak()
        seen = table.web_data("p3")["gameState"]["promises"][0]  # THAT there is a deal is public
        assert (seen["giver"], seen["holder"], seen["state"]) == ("p1", "p2", "open")
        assert seen["private"] and seen["hidden"]
        for party in ("p1", "p2"):
            assert leaks(json.dumps(table.web_data(party))) == list(MARKERS)
        host = {SEAT_TOKEN_HEADER: HOST}
        table.post("p2", "/promises/close", holder_id="p2", promise_id=1, result="kept")
        table.assert_no_leak()
        table.post("p2", "/undo/mine", player_id="p2")
        table.assert_no_leak()
        assert table.client.post("/undo", headers=host).status_code == 200
        assert table.client.post("/redo", headers=host).status_code == 200
        table.post("p2", "/promises/close", holder_id="p2", promise_id=1, result="broken")
        table.assert_no_leak()
        table.post(
            "p2", "/debt/return", holder_id="p2", issuer_id="p1", count=3, private=True
        )
        table.assert_no_leak()
        # What a third player gets back from an action of their own.
        for path, body in (
            ("/chat/send", {"player_id": "p3", "text": "hi"}),
            ("/debt/give", {"issuer_id": "p3", "holder_id": "p1"}),
        ):
            assert leaks(table.post("p3", path, **body).text) == []
        seq = table.client.app.state.ctx.service.current_seq()  # type: ignore[attr-defined]
        for _ in range(60):
            pushed = ws.receive_json()
            assert leaks(json.dumps(pushed)) == []
            if pushed.get("type") == "changed" and pushed.get("seq") == seq:
                break
        else:
            raise AssertionError("the last change was never announced")


def test_unseated_host_sees_everything_by_policy(table: Table) -> None:
    """RULES.md 44.2a: a host without a seat runs the table and gets the full state, this too."""
    table.give()
    for path in ("/state", f"{WEB_DATA}?viewing_player=p1"):
        text = table.client.get(path, headers={SEAT_TOKEN_HEADER: HOST}).text
        assert leaks(text) == list(MARKERS), path


def test_logged_out_client_gets_nothing(table: Table) -> None:
    table.give()
    for path in OUTPUTS:
        response = table.client.get(path, headers=REMOTE)
        # Who am I: the one public answer, it says "nobody".
        assert response.status_code == (200 if path == "/network/me" else 401), path
        assert leaks(response.text) == []
    for path in ("/promises/close", "/promises/reveal", "/proposals/agree", "/bug-report"):
        assert table.client.post(path, json={}, headers=REMOTE).status_code == 401
    with (
        table.client.websocket_connect("/ws", headers=REMOTE) as ws,
        pytest.raises(WebSocketDisconnect) as closed,
    ):
        ws.receive_json()
    assert closed.value.code == 4401


def test_bug_report_answers_carry_no_private_content(table: Table, tmp_path: Path) -> None:
    """The file on the host's disk holds the whole state; no answer to a player shows any of it."""
    table.give()
    written = table.post("p3", "/bug-report", description=f"{MARK} looks wrong")
    report_id = written.json()["report_id"]
    assert written.json() == {"report_id": report_id} and leaks(written.text) == []
    assert leaks((tmp_path / report_id / "state.json").read_text("utf-8")) == list(MARKERS)
    empty = table.try_post("p3", "/bug-report", description=" ")
    assert empty.status_code == 422 and leaks(empty.text) == []
    for who in ("p1", "p3", "spectator"):
        listed = table.client.get("/bug-report", headers=table.headers(who))
        loaded = table.try_post(who, f"/bug-report/{report_id}/load")
        for response in (listed, loaded):
            assert response.status_code == 403
            assert leaks(response.text) == []


def test_a_broken_bug_report_is_refused_without_quoting_it(
    api_client: ApiClientFactory, tmp_path: Path
) -> None:
    local = api_client(
        create_app(
            registry=StaticDataRegistry(), store=EventStore(":memory:"), initial_state=_state(),
            bug_reports_dir=tmp_path,
        )
    )
    (tmp_path / "bad").mkdir()
    (tmp_path / "bad" / "state.json").write_text(
        json.dumps({"promises": MARK, "private_debt_tokens": MARK_TG}), "utf-8"
    )
    refused = local.post("/bug-report/bad/load")
    assert refused.status_code == 422
    assert leaks(refused.text) == []


def test_a_promise_is_closed_and_shown_by_its_number(table: Table) -> None:
    for text in ("first", "second", "third"):
        table.post(
            "p1", "/promises/give", giver_id="p1", holder_id="p2", text=text, private=True
        )
    service = table.client.app.state.ctx.service  # type: ignore[attr-defined]
    state = table.state.clone()
    del state.promises[0]
    service.replace_state(state, label="test:gap")
    table.post("p2", "/promises/close", holder_id="p2", promise_id=2, result="broken")
    table.post("p2", "/promises/reveal", holder_id="p2", promise_id=2)
    seen = table.web_data("p3")["gameState"]["promises"]
    assert [(p["id"], p["state"], p["text"]) for p in seen] == [
        (2, "broken", "second"), (3, "open", "")
    ]


def test_errors_never_carry_private_content(table: Table) -> None:
    table.give()
    table.post("p2", "/promises/close", holder_id="p2", promise_id=1, result="broken")
    refused = [
        table.try_post("p3", "/promises/close", holder_id="p3", promise_id=1, result="kept"),
        table.try_post("p3", "/promises/close", holder_id="p2", promise_id=1, result="kept"),
        table.try_post("p3", "/promises/reveal", holder_id="p3", promise_id=1),
        table.try_post("p3", "/promises/reveal", holder_id="p2", promise_id=1),
        table.try_post("spectator", "/promises/reveal", holder_id="p2", promise_id=1),
        table.try_post(
            "p3", "/debt/return", holder_id="p2", issuer_id="p1", count=1, private=True
        ),
        table.try_post(
            "p3", "/debt/return", holder_id="p3", issuer_id="p1", count=1, private=True
        ),
    ]
    for response in refused:
        assert response.status_code in (403, 422), response.text
        assert leaks(response.text) == []


def test_revealed_text_reaches_the_table_without_amounts(table: Table) -> None:
    table.give()
    table.post("p2", "/promises/close", holder_id="p2", promise_id=1, result="broken")
    table.post("p2", "/promises/reveal", holder_id="p2", promise_id=1)
    assert table.web_data("p3")["gameState"]["promises"][0]["text"] == SECRET.text
    feed = table.client.get("/history/activity", headers=table.headers("p3")).text
    assert leaks(feed) == [MARK]
    for text in table.outputs("p3").values():
        assert str(MARK_TG) not in text and str(MARK_COMMODITIES) not in text


def test_private_debt_is_returned_by_hand_and_never_given_loose(table: Table) -> None:
    table.give()
    assert debt_of(table.web_data("p1"), "blue", "privateDebtTokens") == {
        "red": {"tg": MARK_TG, "commodities": MARK_COMMODITIES}
    }
    for who in ("p1", "p2", "p3"):
        assert debt_of(table.web_data(who), "blue", "debtTokens") == {}
    assert debt_of(table.web_data("p3"), "blue", "privateDebtTokens") == {}
    refused = table.try_post(
        "p1", "/debt/give", issuer_id="p1", holder_id="p2", count=1, private=True
    )
    assert refused.status_code == 422
    assert table.state.debt_tokens == {}
    table.post(
        "p2", "/debt/return", holder_id="p2", issuer_id="p1", count=MARK_TG, private=True
    )
    assert table.state.private_debt_tokens == {"p2": {"p1": {"commodities": MARK_COMMODITIES}}}


def test_public_promise_is_seen_by_everybody(table: Table) -> None:
    table.give(private=False)
    for who in ("p3", "spectator"):
        data = table.web_data(who)
        assert data["gameState"]["promises"][0]["text"] == SECRET.text
        assert debt_of(data, "blue", "debtTokens")["red"]["tg"] == MARK_TG


def test_undo_of_give_keep_and_break(client: TestClient) -> None:
    def state() -> GameState:
        return client.app.state.ctx.service.current_state()  # type: ignore[attr-defined, no-any-return]

    def act(who: str, path: str, **body: object) -> None:
        response = client.post(path, json=body, headers={ACTOR_HEADER: who})
        assert response.status_code == 200, response.text

    give = {"giver_id": "p1", "holder_id": "p2", "text": "x", "tg": 2}
    act("p1", "/promises/give", **give)
    act("p1", "/undo/mine", player_id="p1")
    assert state().promises == [] and state().debt_tokens == {}
    act("p1", "/promises/give", **give, private=True)
    for result in ("kept", "broken"):
        act("p2", "/promises/close", holder_id="p2", promise_id=1, result=result)
        assert state().promises[0].state == result
        act("p2", "/undo/mine", player_id="p2")
        assert state().promises[0].state == "open"
        assert state().private_debt_tokens == {"p2": {"p1": {"tg": 2}}}
    assert client.post("/undo").status_code == 200
    assert client.post("/redo").status_code == 200
    assert len(state().promises) == 1
