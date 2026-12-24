"""Chat proposals - RULES.md 47.9 (``core/proposals.py``, ``api/routers/promises.py``)."""

from __future__ import annotations

import json
import random
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from httpx2 import Response

from src.api.actor import ACTOR_HEADER
from src.api.app import create_app
from src.api.routers.chat import CHAT_META_KEY
from src.api.web_data import build_web_data
from src.core import action_budget, bot_seat, chat, promises, proposals, transaction_table
from src.core.event_store import EventStore
from src.core.game_state import (
    AgendaPhaseState,
    AgendaStep,
    ControlType,
    GameState,
    Phase,
    PromiseTerms,
    ProposalSide,
    TradeDeal,
)
from src.core.hex_grid import HexGrid
from src.core.registry import StaticDataRegistry
from src.core.visibility import project_all_redacted, project_for_viewer, project_strict
from src.engine import simulate
from src.engine.actions import Action, EngineContext
from src.engine.observation import observe
from tests.engine.driver import BotTable, Report
from tests.engine.test_passive_games import FOUR
from tests.setup_helpers import ApiClientFactory
from tests.test_promises import (
    MARK,
    MARK_COMMODITIES,
    MARK_TG,
    MARKERS,
    OUTPUTS,
    REMOTE,
    WEB_DATA,
    Table,
    client,
    leaks,
    table,
    terms,
)
from tests.test_transaction import _grid, _state

__all__ = ["client", "table"]  # fixtures

NOTE = "red_ceasefire"  # in p1's hand


def side(*promised: PromiseTerms, **components: object) -> ProposalSide:
    return ProposalSide(components=dict(components), promises=list(promised))


def proposed(
    give: ProposalSide,
    get: ProposalSide,
    *,
    private: bool = False,
    state: GameState | None = None,
    author: str = "p1",
    recipient: str = "p2",
) -> GameState:
    return proposals.create(
        state or _state(), _grid(), 1, author, recipient, give, get, private=private
    )


def status(state: GameState, proposal_id: int = 1) -> str:
    proposal = proposals.find(state, proposal_id)
    assert proposal is not None
    return proposal.state


# --- core -----------------------------------------------------------------------------------


def test_agree_creates_the_promises_and_one_filled_table() -> None:
    state = proposed(
        side(terms("no attack", tg=1), trade_goods=2, promissory_note=NOTE),
        side(terms("my vote"), commodities=1),
    )
    assert status(state) == "open"
    assert state.promises == [] and state.transaction_tables == []
    agreed = proposals.agree(state, _grid(), "p2", 1)
    assert status(agreed) == "agreed"
    assert [(p.giver, p.holder, p.text) for p in agreed.promises] == [
        ("p1", "p2", "no attack"), ("p2", "p1", "my vote")
    ]
    assert agreed.debt_tokens == {"p2": {"p1": {"tg": 1}}}
    (opened,) = agreed.transaction_tables
    assert opened.prefilled and opened.ready == []
    mine = transaction_table.side_of(opened, "p1")
    assert (mine.trade_goods, mine.promissory_note) == (2, NOTE)
    assert transaction_table.side_of(opened, "p2").commodities == 1
    # Nothing changed hands yet: both still press Ready, by the usual rules.
    assert agreed.players == state.players
    done = transaction_table.set_ready(agreed, _grid(), "p1", "p2", True, opened.stamp)
    done = transaction_table.set_ready(done, _grid(), "p2", "p1", True, opened.stamp)
    assert done.transaction_tables == []
    assert NOTE in done.players["p2"].private.promissory_notes


def test_promises_alone_open_no_table_and_need_no_neighbour() -> None:
    state = proposed(side(terms("peace")), side(), author="p3", recipient="p2")
    agreed = proposals.agree(state, _grid(), "p2", 1)
    assert len(agreed.promises) == 1 and agreed.transaction_tables == []


def test_agreed_table_replaces_an_open_one() -> None:
    state = transaction_table.open_table(_state(), "p2", "p1")
    old = state.transaction_tables[0].stamp
    agreed = proposals.agree(
        proposed(side(trade_goods=1), side(), state=state), _grid(), "p2", 1
    )
    (opened,) = agreed.transaction_tables
    assert opened.stamp > old  # a late Ready for the old table cannot match


@pytest.mark.parametrize(
    ("give", "get", "error"),
    [
        (side(), side(), "empty"),
        (side(*[terms("x")] * 6), side(*[terms("y")] * 5), "10 promises at most"),
        (side(trade_goods=-1), side(), "negative"),
        (side(promised_tg=1), side(), "components and promises only"),
        (side(wash=1), side(), "components and promises only"),
        (side(terms(" ")), side(), "Write what you promise"),
        (side(), side(action_cards=["sabo1"]), "You can only ask"),
        (side(), side(promissory_note="green_ps"), "could own"),
    ],
)
def test_refused_proposals(give: ProposalSide, get: ProposalSide, error: str) -> None:
    with pytest.raises(ValueError, match=error):
        proposed(give, get)


@pytest.mark.parametrize("lost", ["trade_goods", "note"])
def test_impossible_part_creates_nothing_and_names_no_hand(lost: str) -> None:
    offer = side(terms("no attack", tg=1), trade_goods=3, promissory_note=NOTE)
    state = proposed(offer, side())
    author = state.players["p1"]
    if lost == "note":
        author.private.promissory_notes = []
    else:
        author.trade_goods = 0
    before = state.model_dump()
    with pytest.raises(ValueError) as refused:
        proposals.agree(state, _grid(), "p2", 1)
    assert str(refused.value) == proposals.NOT_POSSIBLE_MESSAGE
    assert state.model_dump() == before and status(state) == "open"


def test_answering_player_reads_why_their_own_side_fails() -> None:
    state = proposed(side(terms("later")), side(trade_goods=50))
    with pytest.raises(ValueError, match="You cannot give 50 trade goods"):
        proposals.agree(state, _grid(), "p2", 1)


def _not_now(case: str) -> GameState:
    state = _state()
    if case == "other_turn":
        state.active_player_id = "p3"
        action_budget.reset_turn(state, "p3")
    elif case != "not_a_neighbour":
        state.phase = Phase(case)
    return state


@pytest.mark.parametrize(
    "case", ["other_turn", "not_a_neighbour", "STRATEGY", "STATUS", "AGENDA"]
)
def test_components_are_proposed_any_time_and_checked_on_agree(case: str) -> None:
    other = "p3" if case == "not_a_neighbour" else "p2"
    state = proposed(
        side(terms("x"), trade_goods=1), side(commodities=0), state=_not_now(case),
        recipient=other,
    )
    assert status(state) == "open"
    with pytest.raises(ValueError, match="cannot make a transaction .* now.*stays open"):
        proposals.agree(state, _grid(), other, 1)
    assert state.promises == [] and state.transaction_tables == [] and status(state) == "open"
    # Later it is possible, and the same proposal is agreed.
    if case == "not_a_neighbour":
        state.systems["000"].space_units["p3"] = {"cruiser": 1}
    state.phase, state.active_player_id = Phase.ACTION, "p1"
    action_budget.reset_turn(state, "p1")
    agreed = proposals.agree(state, _grid(), other, 1)
    assert len(agreed.promises) == 1 and len(agreed.transaction_tables) == 1


def test_author_may_offer_what_they_get_later() -> None:
    state = proposed(side(trade_goods=9), side())
    with pytest.raises(ValueError) as refused:
        proposals.agree(state, _grid(), "p2", 1)
    assert str(refused.value) == proposals.NOT_POSSIBLE_MESSAGE
    state.players["p1"].trade_goods = 9
    assert status(proposals.agree(state, _grid(), "p2", 1)) == "agreed"


def test_components_during_an_agenda() -> None:
    # While an agenda is resolved every pair may make a transaction (47.5).
    agenda = _state()
    agenda.phase = Phase.AGENDA
    agenda.agenda = AgendaPhaseState(agenda_id="mutiny", step=AgendaStep.VOTE)
    agreed = proposals.agree(
        proposed(side(trade_goods=1), side(), state=agenda, recipient="p3"), _grid(), "p3", 1
    )
    assert len(agreed.transaction_tables) == 1


def test_second_answer_is_refused() -> None:
    state = proposed(side(terms("x")), side())
    for stranger in ("p1", "p3"):
        with pytest.raises(ValueError, match="no open proposal"):
            proposals.agree(state, _grid(), stranger, 1)
    with pytest.raises(ValueError, match="no open proposal"):
        proposals.decline(state, "p3", 1)
    for answered, created in (
        (proposals.agree(state, _grid(), "p2", 1), 1), (proposals.decline(state, "p2", 1), 0)
    ):
        with pytest.raises(ValueError, match="no open proposal"):
            proposals.agree(answered, _grid(), "p2", 1)
        with pytest.raises(ValueError, match="no open proposal"):
            proposals.decline(answered, "p2", 1)
        assert len(answered.promises) == created


def test_author_takes_a_proposal_back() -> None:
    state = proposals.decline(proposed(side(terms("x")), side()), "p1", 1)
    with pytest.raises(ValueError, match="no open proposal"):
        proposals.agree(state, _grid(), "p2", 1)


def test_change_over_change_stays_private() -> None:
    grid = _grid()
    state = proposed(side(terms("a")), side(), private=True)
    state = proposals.change(state, grid, "p2", 1, 2, side(), side(terms("b")))
    state = proposals.change(state, grid, "p1", 2, 3, side(terms("c")), side())
    assert [p.state for p in state.proposals] == ["changed", "changed", "open"]
    assert [p.replaces for p in state.proposals] == [None, 1, 2]
    assert all(p.private for p in state.proposals)
    for old in (1, 2):
        with pytest.raises(ValueError, match="no open proposal"):
            proposals.agree(state, grid, "p2", old)
    agreed = proposals.agree(state, grid, "p2", 3)
    assert [(p.text, p.private) for p in agreed.promises] == [("c", True)]


@pytest.mark.parametrize("gone", ["p1", "p2"])
@pytest.mark.parametrize("offer", [side(terms("x")), side(trade_goods=1)])
def test_eliminated_player(gone: str, offer: ProposalSide) -> None:
    state = proposed(offer, side())
    del state.players[gone]
    with pytest.raises(ValueError, match="out of the game"):
        proposals.agree(state, _grid(), "p2", 1)
    assert status(state) == "open" and state.promises == []
    assert status(proposals.decline(state, "p2", 1)) == "declined"


def test_limit_of_open_proposals_per_pair() -> None:
    grid = _grid()
    state = _state()
    for number in range(1, proposals.MAX_OPEN + 1):
        author, recipient = ("p1", "p2") if number % 2 else ("p2", "p1")
        state = proposals.create(state, grid, number, author, recipient, side(terms("x")), side())
    with pytest.raises(ValueError, match="already have 5 open proposals"):
        proposals.create(state, grid, 6, "p2", "p1", side(terms("x")), side())

    def waiting(of: GameState) -> list[int]:
        return [
            p.id for p in of.proposals
            if p.state == "open" and {p.author, p.recipient} == {"p1", "p2"}
        ]

    assert waiting(state) == [1, 2, 3, 4, 5]
    # Another pair is free.
    state = proposals.create(state, grid, 6, "p1", "p3", side(terms("x")), side())
    assert status(state, 6) == "open" and waiting(state) == [1, 2, 3, 4, 5]
    # A change replaces one: still five.
    state = proposals.change(state, grid, "p2", 1, 7, side(terms("x")), side())
    assert status(state, 1) == "changed" and waiting(state) == [2, 3, 4, 5, 7]
    with pytest.raises(ValueError, match="already have 5 open proposals"):
        proposals.create(state, grid, 8, "p1", "p2", side(terms("x")), side())
    # An answer makes room.
    state = proposals.decline(state, "p1", 7)
    state = proposals.create(state, grid, 8, "p2", "p1", side(terms("x")), side())
    assert status(state, 7) == "declined" and waiting(state) == [2, 3, 4, 5, 8]


def test_next_number_is_above_the_state_and_the_chat() -> None:
    state = proposals.create(_state(), _grid(), 7, "p1", "p2", side(terms("x")), side())
    assert proposals.next_id(state, 0) == 8
    assert proposals.next_id(state, 20) == 21
    assert proposals.next_id(_state(), 0) == 1


def test_projections_hide_a_private_proposal() -> None:
    state = proposed(
        side(terms(MARK, MARK_TG), promissory_note=NOTE), side(terms(MARK, 0, MARK_COMMODITIES)),
        private=True,
    )
    ctx = EngineContext(registry=StaticDataRegistry(), grid=_grid(), now=0.0)
    nobody = state.clone()
    nobody.players = {}
    for view in (
        project_strict(state, "p3"), project_strict(state, None), project_for_viewer(state, "p3"),
        observe(state, ctx, "p3").view, project_all_redacted(nobody),
        project_strict(nobody, None), project_strict(nobody, "p1"),
    ):
        text = view.model_dump_json()
        assert leaks(text) == [] and NOTE not in text
        assert (view.proposals[0].author, view.proposals[0].state) == ("p1", "open")
    assert project_strict(state, "p2").proposals == state.proposals
    assert observe(state, ctx, "p2").view.proposals == state.proposals
    # Agreed: the debt, the promises and the filled table are as hidden as the proposal was.
    agreed = proposals.agree(state, _grid(), "p2", 1)
    seen = observe(agreed, ctx, "p3").view
    assert leaks(seen.model_dump_json()) == [] and NOTE not in seen.model_dump_json()
    assert seen.private_debt_tokens == {} and all(p.hidden for p in seen.promises)
    assert observe(agreed, ctx, "p1").view.private_debt_tokens == agreed.private_debt_tokens


def test_projections_hide_the_content_of_a_table_and_a_trade_deal() -> None:
    state = proposals.agree(proposed(side(promissory_note=NOTE), side()), _grid(), "p2", 1)
    state.proposals = []  # it was a public one
    state.trade_deals = {
        "p2": TradeDeal(
            holder="p1", holder_side={"trade_goods": MARK_TG},
            player_side={"commodities": MARK_COMMODITIES}, wash=1,
        )
    }
    for viewer in ("p3", None):
        view = project_strict(state, viewer)
        for part in (view.transaction_tables[0], view.trade_deals["p2"]):
            text = part.model_dump_json()
            assert leaks(text) == [] and NOTE not in text
        assert view.trade_deals["p2"].wash is None
        assert view.transaction_tables[0].stamp == state.transaction_tables[0].stamp
    for party in ("p1", "p2"):
        assert project_strict(state, party).transaction_tables == state.transaction_tables
        assert project_strict(state, party).trade_deals == state.trade_deals


def test_save_and_load_keep_an_open_proposal() -> None:
    state = proposed(side(terms("x", tg=1), trade_goods=1), side(commodities=1), private=True)
    loaded = GameState.model_validate_json(state.model_dump_json())
    assert loaded == state
    assert proposals.agree(loaded, _grid(), "p2", 1).private_debt_tokens == {
        "p2": {"p1": {"tg": 1}}
    }


# --- bots -----------------------------------------------------------------------------------


@pytest.mark.parametrize("autonomy", [False, True])
def test_bot_answers_like_at_the_table(autonomy: bool) -> None:
    state = _state()
    state.players["p2"].control_type = ControlType.BOT
    state.players["p2"].bot_autonomy = autonomy
    fair = proposed(side(trade_goods=1), side(commodities=1), state=state)
    assert status(fair) == "agreed" and len(fair.transaction_tables) == 1
    # A promise is worth nothing to a bot, so it does not pay for one.
    greedy = proposed(side(terms("much later", tg=9)), side(commodities=1), state=state)
    assert status(greedy) == "declined" and greedy.promises == []
    # It cannot give what it does not hold; it refuses and says no reason.
    empty = proposed(side(trade_goods=3), side(trade_goods=3), state=state)
    assert status(empty) == "declined"


def test_covering_bot_answers_like_any_bot() -> None:
    """The bot of an absent person (65.10) plays their seat, proposals included."""
    state = bot_seat.cover_seat(_state(), "p2")
    fair = proposed(side(trade_goods=1), side(terms("later"), commodities=1), state=state)
    assert status(fair) == "agreed"
    assert len(fair.promises) == 1 and len(fair.transaction_tables) == 1
    assert status(proposed(side(terms("soon")), side(commodities=1), state=state)) == "declined"


@pytest.mark.parametrize("covering", [False, True])
def test_bot_declines_components_that_are_not_possible_now(covering: bool) -> None:
    state = bot_seat.cover_seat(_not_now("STRATEGY"), "p2")
    if not covering:
        state.players["p2"].covered_from = None
    gift = proposed(side(terms("x"), trade_goods=1), side(), state=state)
    assert status(gift) == "declined"
    assert gift.promises == [] and gift.transaction_tables == []


def test_bot_answer_that_fails_half_way_leaves_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(*_args: object) -> None:
        raise ValueError("no table")

    monkeypatch.setattr(transaction_table, "open_filled_table", broken)  # the last step of all
    state = bot_seat.cover_seat(_state(), "p2")
    answered = proposed(side(terms("x", tg=2), trade_goods=1), side(), state=state)
    assert status(answered) == "declined"
    assert answered.promises == [] and answered.debt_tokens == {}


def test_bots_play_on_after_proposals() -> None:
    """A short game of four seats: the first is asked for and gives proposals all the way."""
    game = BotTable(StaticDataRegistry(), FOUR)
    asked = 0
    report = Report()
    for step in range(60):
        if step % 10 == 0:
            body: dict[str, Any] = {
                "player_id": "p1", "recipient_id": f"p{2 + step // 10 % 3}",
                "private": step % 20 == 0,
                "give": {"promises": [{"text": "peace", "tg": 1}]},
                "get": {"promises": [{"text": "peace"}]},
            }
            response = game.client.post("/proposals/create", json=body)
            assert response.status_code == 200, response.text
            asked += 1
        assert game.step(report), report.stalled
    assert report.mismatches == []
    assert [p.state for p in game.state.proposals] == ["agreed"] * asked
    assert len(game.state.promises) == 2 * asked


def test_bots_finish_a_game_with_proposals() -> None:
    """The game is played to a winner while p1 keeps proposing (two points win, to stay short)."""
    bots = BotTable(StaticDataRegistry(), FOUR, seed=7)
    ctx = bots.ctx()
    game = simulate.Table(
        state=bots.state.clone(), grid=HexGrid.from_placements(ctx.grid.to_placements()),
        registry=ctx.registry, now=1_000_000.0,
    )
    game.state.vps_to_win = 2
    rng = random.Random(1)

    def policy(_pid: str, legal: Sequence[Action]) -> Sequence[Action]:
        rest = [a for a in legal if a.kind != "status_score"]
        if rng.random() < 0.5:
            rng.shuffle(rest)
        return [a for a in legal if a.kind == "status_score"] + rest

    asked = 0
    while not game.finished:
        asked += 1
        game.state = proposals.create(
            game.state, game.grid, asked, "p1", f"p{2 + asked % 3}",
            side(terms("peace", tg=1)), side(), private=bool(asked % 2),
        )
        assert simulate.playout(game, policy, max_steps=40) > 0, "the bots stopped"
        assert asked < 60
    assert asked > 3 and len(game.state.promises) == asked


# --- API ------------------------------------------------------------------------------------


def _promise(text: str = "", tg: int = 0, commodities: int = 0) -> dict[str, object]:
    return {"text": text, "tg": tg, "commodities": commodities}


def _secret() -> dict[str, Any]:
    return {
        "private": True,
        "give": {
            "components": {"promissory_note": NOTE},
            "promises": [_promise(MARK, MARK_TG)],
        },
        "get": {"promises": [_promise(MARK, 0, MARK_COMMODITIES)]},
    }


def _message(table: Table, who: str) -> dict[str, Any]:
    messages = table.client.get("/chat", headers=table.headers(who)).json()["messages"]
    return dict(messages[-1])


def test_private_proposal_marker_is_in_no_output(table: Table) -> None:
    def check() -> None:
        table.assert_no_leak()
        for path in ("/state", "/chat", "/transactions/state", "/history", "/history/activity"):
            for who in ("p3", "spectator"):
                assert NOTE not in table.client.get(path, headers=table.headers(who)).text, path

    table.post("p1", "/proposals/create", player_id="p1", recipient_id="p2", **_secret())
    check()
    seen = _message(table, "p3")
    assert (seen["kind"], seen["sender"], seen["to"]) == ("proposal", "p1", "p2")
    assert seen["text"] is None and seen["params"] == {"id": 1}
    assert leaks(json.dumps(_message(table, "p2"))) == list(MARKERS)
    changed = _secret()
    changed["give"], changed["get"] = {"promises": changed["get"]["promises"]}, {
        "promises": changed["give"]["promises"]
    }
    table.post("p2", "/proposals/change", player_id="p2", proposal_id=1, **changed)
    check()
    table.post("p1", "/proposals/change", player_id="p1", proposal_id=2, **_secret())
    for who, body in (
        ("p3", {"player_id": "p3", "proposal_id": 3}),
        ("p3", {"player_id": "p2", "proposal_id": 3}),
        ("spectator", {"player_id": "p2", "proposal_id": 3}),
    ):
        for path in ("/proposals/agree", "/proposals/decline"):
            refused = table.try_post(who, path, **body)
            assert refused.status_code in (403, 422)
            assert leaks(refused.text) == [] and NOTE not in refused.text
    table.post("p2", "/proposals/agree", player_id="p2", proposal_id=3)
    check()
    for who, column in (("p1", "mine"), ("p2", "theirs")):
        mine = table.client.get("/transactions/state", headers=table.headers(who)).json()
        (opened,) = mine["tables"]
        assert opened["prefilled"] and opened[column]["promissoryNote"] == NOTE
        assert leaks(json.dumps(table.web_data(who))) == list(MARKERS)
    seen_states = [p["state"] for p in table.web_data("p3")["gameState"]["proposals"]]
    assert seen_states == ["changed", "changed", "agreed"]
    table.post("p2", "/undo/mine", player_id="p2")
    check()


def test_public_proposal_is_read_by_everybody(table: Table) -> None:
    body = {**_secret(), "private": False}
    table.post("p1", "/proposals/create", player_id="p1", recipient_id="p2", **body)
    seen = _message(table, "p3")
    assert seen["to"] is None and seen["params"]["recipient"] == "p2"
    assert seen["params"]["give"]["components"] == {"promissory_note": NOTE}
    assert leaks(json.dumps(seen)) == list(MARKERS)


def test_undo_of_agree_opens_the_proposal_again(table: Table) -> None:
    body = {
        "give": {"components": {"trade_goods": 1}, "promises": [_promise("x", 2)]},
        "get": {"promises": [_promise("y")]},
    }
    table.post("p1", "/proposals/create", player_id="p1", recipient_id="p2", **body)
    table.post("p2", "/proposals/agree", player_id="p2", proposal_id=1)
    assert len(table.state.promises) == 2 and len(table.state.transaction_tables) == 1
    second = table.try_post("p2", "/proposals/agree", player_id="p2", proposal_id=1)
    assert second.status_code == 422
    table.post("p2", "/undo/mine", player_id="p2")
    state = table.state
    assert status(state) == "open"
    assert state.promises == [] and state.debt_tokens == {} and state.transaction_tables == []
    table.post("p2", "/proposals/agree", player_id="p2", proposal_id=1)
    assert len(table.state.promises) == 2


@pytest.mark.parametrize("who", ["p1", "p2"])
def test_decline_by_the_recipient_and_by_the_author(table: Table, who: str) -> None:
    body = {"give": {"promises": [_promise("x")]}}
    table.post("p1", "/proposals/create", player_id="p1", recipient_id="p2", **body)
    table.post(who, "/proposals/decline", player_id=who, proposal_id=1)
    seen = table.web_data("p3")["gameState"]["proposals"]
    assert [p["state"] for p in seen] == ["declined"]
    late = table.try_post("p2", "/proposals/agree", player_id="p2", proposal_id=1)
    assert late.status_code == 422
    assert table.state.promises == []


def test_undo_of_change_opens_the_first_proposal_again(table: Table) -> None:
    body = {"give": {"promises": [_promise("first")]}}
    table.post("p1", "/proposals/create", player_id="p1", recipient_id="p2", **body)
    counter = {"get": {"promises": [_promise("second")]}}
    table.post("p2", "/proposals/change", player_id="p2", proposal_id=1, **counter)
    assert [(p.id, p.state) for p in table.state.proposals] == [(1, "changed"), (2, "open")]
    table.post("p2", "/undo/mine", player_id="p2")
    assert [(p.id, p.state) for p in table.state.proposals] == [(1, "open")]
    dead = table.try_post("p1", "/proposals/agree", player_id="p1", proposal_id=2)
    assert dead.status_code == 422
    table.post("p2", "/proposals/agree", player_id="p2", proposal_id=1)
    assert [p.text for p in table.state.promises] == ["first"]


def test_components_refused_over_the_api_stay_open(table: Table) -> None:
    body = {"give": {"components": {"trade_goods": 1}}}
    table.post("p2", "/proposals/create", player_id="p2", recipient_id="p3", **body)
    refused = table.try_post("p3", "/proposals/agree", player_id="p3", proposal_id=1)
    assert refused.status_code == 422 and "stays open" in refused.json()["detail"]
    assert table.web_data("p3")["gameState"]["proposals"][0]["state"] == "open"


def _fill_chat(table: Table) -> None:
    """So many newer messages that every older one leaves the capped chat."""
    service = table.client.app.state.ctx.service  # type: ignore[attr-defined]
    log = chat.ChatLog.from_json(service.get_meta(CHAT_META_KEY))
    for _ in range(chat.MAX_MESSAGES):
        log = chat.post(log, ["p3"], "p3", "hello", 1.0)
    service.set_meta(CHAT_META_KEY, log.to_json())


@pytest.mark.parametrize(
    ("who", "answer", "result"),
    [("p2", "agree", "agreed"), ("p2", "decline", "declined"), ("p1", "decline", "declined")],
)
def test_private_terms_are_read_by_the_two_after_the_message_is_gone(
    table: Table, who: str, answer: str, result: str
) -> None:
    table.post("p1", "/proposals/create", player_id="p1", recipient_id="p2", **_secret())
    _fill_chat(table)
    for party in ("p1", "p2"):
        assert leaks(table.client.get("/chat", headers=table.headers(party)).text) == []
        (row,) = table.web_data(party)["gameState"]["proposals"]
        assert (row["id"], row["state"]) == (1, "open")
        assert row["give"] == _secret()["give"]
        assert row["get"] == {"components": {}, **_secret()["get"]}

    def others() -> None:
        table.assert_no_leak()
        for other in ("p3", "spectator"):
            for query in ("", "?viewing_player=p1", "?viewing_player=p2"):
                data = table.client.get(WEB_DATA + query, headers=table.headers(other)).json()
                (row,) = data["gameState"]["proposals"]
                assert set(row) == {"id", "author", "recipient", "private", "state", "replaces"}
        for path in OUTPUTS:
            text = table.client.get(path, headers=REMOTE).text
            assert leaks(text) == [] and NOTE not in text, path
        assert table.client.get(WEB_DATA, headers=REMOTE).status_code == 401

    others()
    table.post(who, f"/proposals/{answer}", player_id=who, proposal_id=1)
    assert table.web_data("p2")["gameState"]["proposals"][0]["state"] == result
    assert len(table.state.promises) == (2 if result == "agreed" else 0)
    others()


def test_web_data_without_players_hides_private_deals() -> None:
    secret = terms(MARK, MARK_TG, MARK_COMMODITIES)
    state = proposed(side(secret, promissory_note=NOTE), side(), private=True)
    state = promises.give(state, "p1", "p2", secret, private=True)
    state.players, state.active_player_id = {}, None
    data = build_web_data(_grid(), StaticDataRegistry(), state, game_name="g", now=1.0)
    text = json.dumps(data)
    assert leaks(text) == [] and NOTE not in text
    (row,) = data["gameState"]["proposals"]
    assert (row["id"], row["state"]) == (1, "open") and "give" not in row
    assert data["gameState"]["promises"][0]["hidden"]


def test_public_terms_are_in_web_data_for_everybody(table: Table) -> None:
    body = {**_secret(), "private": False}
    table.post("p1", "/proposals/create", player_id="p1", recipient_id="p2", **body)
    for who in ("p1", "p2", "p3", "spectator"):
        (row,) = table.web_data(who)["gameState"]["proposals"]
        assert row["give"] == body["give"], who


def test_closed_proposals_leave_the_state_with_their_message(table: Table) -> None:
    def propose() -> None:
        body = {"give": {"promises": [_promise("x")]}}
        table.post("p1", "/proposals/create", player_id="p1", recipient_id="p2", **body)

    propose()
    propose()
    table.post("p2", "/proposals/decline", player_id="p2", proposal_id=1)
    _fill_chat(table)
    propose()
    new = 2 + chat.MAX_MESSAGES + 1
    assert [(p.id, p.state) for p in table.state.proposals] == [(2, "open"), (new, "open")]
    table.post("p1", "/undo/mine", player_id="p1")
    assert [(p.id, p.state) for p in table.state.proposals] == [(1, "declined"), (2, "open")]


class LocalGame:
    """The host's local server, the only place where a bug report can be loaded."""

    def __init__(self, client: TestClient) -> None:
        self.client = client

    @property
    def state(self) -> GameState:
        return self.client.app.state.ctx.service.current_state()  # type: ignore[attr-defined, no-any-return]

    def try_post(self, who: str, path: str, **body: object) -> Response:
        return self.client.post(path, json=body, headers={ACTOR_HEADER: who})

    def post(self, who: str, path: str, **body: object) -> dict[str, Any]:
        response = self.try_post(who, path, **body)
        assert response.status_code == 200, response.text
        return dict(response.json())

    def propose(self, text: str, private: bool = False) -> Response:
        return self.try_post(
            "p1", "/proposals/create", player_id="p1", recipient_id="p2", private=private,
            give={"promises": [_promise(text)]},
        )

    def report_and_load(self) -> None:
        """A loaded report has the proposals of the game but an empty chat."""
        report = self.post("p1", "/bug-report", description="x")["report_id"]
        self.post("p1", f"/bug-report/{report}/load")
        assert self.client.get("/chat").json()["messages"] == []

    def rows(self, viewer: str) -> list[dict[str, Any]]:
        data = self.client.get(WEB_DATA, params={"viewing_player": viewer}).json()
        return list(data["gameState"]["proposals"])


@pytest.fixture
def local(api_client: ApiClientFactory, tmp_path: Path) -> LocalGame:
    return LocalGame(
        api_client(
            create_app(
                registry=StaticDataRegistry(), store=EventStore(":memory:"),
                initial_state=_state(), bug_reports_dir=tmp_path,
            )
        )
    )


def test_numbers_after_a_bug_report_without_chat(local: LocalGame) -> None:
    for text in ("a", "b", "c"):
        assert local.propose(text).status_code == 200
    local.report_and_load()
    assert local.propose("d").status_code == 200
    assert [p.id for p in local.state.proposals] == [1, 2, 3, 4]
    (message,) = local.client.get("/chat").json()["messages"]
    assert (message["seq"], message["params"]["id"]) == (4, 4)
    local.post("p2", "/proposals/agree", player_id="p2", proposal_id=4)
    assert [p.text for p in local.state.promises] == ["d"]


def test_five_open_proposals_of_a_bug_report_are_read_and_answered(local: LocalGame) -> None:
    texts = ["a", "b", "c", "d", MARK]
    for text in texts:
        assert local.propose(text, private=text == MARK).status_code == 200
    local.report_and_load()
    for party in ("p1", "p2"):
        assert [r["give"]["promises"][0]["text"] for r in local.rows(party)] == texts
    assert ["give" in row for row in local.rows("p3")] == [True] * 4 + [False]
    assert leaks(json.dumps(local.rows("p3"))) == []
    full = local.propose("e")
    assert full.status_code == 422 and "5 open proposals" in full.json()["detail"]
    local.post("p2", "/proposals/agree", player_id="p2", proposal_id=5)
    assert [p.text for p in local.state.promises] == [MARK]
    assert local.propose("e").status_code == 200
    local.post("p1", "/proposals/decline", player_id="p1", proposal_id=1)
    # The agreed one is dropped with the next proposal (it has no message here), no open one is.
    assert [(r["id"], r["state"]) for r in local.rows("p2")] == [
        (1, "declined"), (2, "open"), (3, "open"), (4, "open"), (6, "open")
    ]


def test_undone_proposal_id_is_never_used_again(table: Table) -> None:
    body = {"give": {"promises": [_promise("first")]}}
    table.post("p1", "/proposals/create", player_id="p1", recipient_id="p2", **body)
    table.post("p1", "/undo/mine", player_id="p1")
    assert table.state.proposals == []
    # Its message is still in the chat, but it is dead for good.
    assert _message(table, "p2")["params"]["id"] == 1
    dead = table.try_post("p2", "/proposals/agree", player_id="p2", proposal_id=1)
    assert dead.status_code == 422
    body = {"give": {"promises": [_promise("second")]}}
    table.post("p1", "/proposals/create", player_id="p1", recipient_id="p2", **body)
    assert [p.id for p in table.state.proposals] == [2]
