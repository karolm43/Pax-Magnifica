"""Rider settlement order (``R_agenda_phase/notes/9``).

A player who predicted SEVERAL riders successfully resolves them one at a time, in the order
that player chooses, and every other player may resolve an ability between each. The engine
queues the successful predictions after the agenda effect (``AgendaPhaseState.pending_riders``,
``core/agenda_riders.py``) and asks that player with ``agenda_phase.choose_rider`` - the
``POST /agenda/rider`` endpoint in the API. A player with one (or no) successful rider needs no
choice and is settled immediately, exactly as before.
"""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from src.core import (
    agenda_phase,
    hand_limit,
    offers,
    rules_hooks,
    step_settle,
    timing,
    turn_flow,
)
from src.core.game_state import AgendaStep, GameState, ProductionGrant, WindowType
from src.core.hex_grid import HexGrid
from src.core.registry import StaticDataRegistry
from tests.rulings import ruling
from tests.test_reactions_agenda import LAW, _planet, _play, _resolve_for, _revealed


@pytest.fixture(scope="module")
def registry() -> Iterator[StaticDataRegistry]:
    reg = StaticDataRegistry()
    rules_hooks.bind_registry(reg)
    yield reg


def _confirmed(state: GameState, registry: StaticDataRegistry) -> GameState:
    """The speaker's COUNTED pause (uniform, ``PAUSE_BEFORE_RESOLUTION_ALWAYS``) confirmed."""
    if state.agenda is not None and state.agenda.step is AgendaStep.COUNTED:
        return agenda_phase.confirm_outcome(state, registry, "p2")
    return state


def _three_successes(registry: StaticDataRegistry) -> GameState:
    """p1 played three riders, all predicting the winning outcome ("for")."""
    state = _revealed(registry, [LAW], {"p1": ["imp_rider", "trade_rider", "lead_rider"]})
    state = _play(state, registry, "p1", "imp_rider", outcome="for")
    state = _play(state, registry, "p1", "trade_rider", outcome="for")
    state = _play(
        state, registry, "p1", "lead_rider", outcome="for", tactical=1, fleet=1, strategic=1
    )
    return _confirmed(_resolve_for(state, registry), registry)


@ruling("R_agenda_phase/notes/9")
def test_player_chooses_the_order_of_their_successful_riders(
    registry: StaticDataRegistry,
) -> None:
    state = _three_successes(registry)
    assert state.agenda is not None and state.agenda.step is AgendaStep.RESOLVED
    assert state.agenda.resolved_outcome == "for"
    # The choice is p1's: all three predictions are successful and nothing is rewarded yet.
    assert agenda_phase.rider_chooser(state) == "p1"
    assert [r.card for r in agenda_phase.rider_options(state)] == [
        "imp_rider", "trade_rider", "lead_rider",
    ]
    assert state.players["p1"].victory_points == 0
    assert state.players["p1"].trade_goods == 0
    # The speaker cannot move on while the order is being chosen.
    with pytest.raises(ValueError, match="order of their successful riders"):
        agenda_phase.continue_agenda(state, registry, "p2")

    # One at a time: the second rider resolves first, two are still waiting.
    first = agenda_phase.choose_rider(state, registry, "p1", "trade_rider")
    assert first.players["p1"].trade_goods == 5
    assert first.players["p1"].victory_points == 0
    assert [r.card for r in agenda_phase.rider_options(first)] == ["imp_rider", "lead_rider"]
    # Another player cannot answer p1's choice, and only p1's own successful riders are offered.
    with pytest.raises(ValueError, match="choice"):
        agenda_phase.choose_rider(first, registry, "p3", "imp_rider")
    with pytest.raises(ValueError, match="successful riders"):
        agenda_phase.choose_rider(first, registry, "p1", "war_rider")

    second = agenda_phase.choose_rider(first, registry, "p1", "lead_rider")
    # The last successful rider needs no more choices and resolves by itself.
    assert second.players["p1"].victory_points == 1
    assert agenda_phase.rider_chooser(second) is None
    assert second.agenda is not None and not second.agenda.pending_riders
    assert [r["card"] for r in second.agenda.history[-1]["riders"]] == [
        "trade_rider", "lead_rider", "imp_rider",
    ]
    # Only now the speaker may continue.
    assert agenda_phase.continue_agenda(second, registry, "p2").agenda is not None


@ruling("R_agenda_phase/notes/9")
def test_only_successful_predictions_need_an_order(registry: StaticDataRegistry) -> None:
    """One hit and one miss: there is no order to choose, both notes are still recorded."""
    state = _revealed(registry, [LAW], {"p1": ["imp_rider", "trade_rider"]})
    state = _play(state, registry, "p1", "imp_rider", outcome="for")
    state = _play(state, registry, "p1", "trade_rider", outcome="against")
    done = _confirmed(_resolve_for(state, registry), registry)
    assert agenda_phase.rider_chooser(done) is None
    assert done.agenda is not None and not done.agenda.pending_riders
    assert done.players["p1"].victory_points == 1
    assert done.players["p1"].trade_goods == 0
    notes = done.agenda.history[-1]["riders"]
    assert [(n["card"], n["correct"]) for n in notes] == [
        ("imp_rider", True), ("trade_rider", False),
    ]


@ruling("R_agenda_phase/notes/9")
def test_single_successful_rider_is_settled_without_a_choice(
    registry: StaticDataRegistry,
) -> None:
    state = _revealed(registry, [LAW], {"p1": ["imp_rider"]})
    state = _play(state, registry, "p1", "imp_rider", outcome="for")
    done = _confirmed(_resolve_for(state, registry), registry)
    assert agenda_phase.rider_chooser(done) is None
    assert done.players["p1"].victory_points == 1


@ruling("R_agenda_phase/notes/9")
def test_other_players_react_between_two_riders(registry: StaticDataRegistry) -> None:
    """Each other player may resolve an ability between two riders: an open window goes first."""
    state = _three_successes(registry)
    open_window = timing.open_window(state, WindowType.REACTION, ["p3"])
    with pytest.raises(ValueError, match="react between two riders"):
        agenda_phase.choose_rider(open_window, registry, "p1", "trade_rider")
    # Once the window is gone the chooser goes on with their order.
    assert agenda_phase.choose_rider(
        timing.close_window(open_window), registry, "p1", "trade_rider"
    ).players["p1"].trade_goods == 5


def _resolve_electing(registry: StaticDataRegistry, state: GameState) -> GameState:
    """Resolves Grant Reallocation for the elected player ``p1`` (speaker ``p2``'s tiebreak)."""
    while state.agenda is not None and state.agenda.step is AgendaStep.VOTE:
        voter = agenda_phase.current_voter(state)
        if voter is None:
            break
        state = agenda_phase.abstain(state, registry, voter)
    if state.agenda is not None and state.agenda.step is AgendaStep.TIEBREAK:
        state = agenda_phase.decide_tie(state, registry, "p2", "p1")
    return _confirmed(state, registry)


def _resolve_vote(registry: StaticDataRegistry, state: GameState, outcome: str) -> GameState:
    """Resolves the agenda with p1's vote for ``outcome`` (floor; speaker p2 abstains)."""
    state = agenda_phase.cast_vote(state, registry, "p1", outcome, [_planet(state, "p1")])
    while state.agenda is not None and state.agenda.step is AgendaStep.VOTE:
        voter = agenda_phase.current_voter(state)
        if voter is None:
            break
        state = agenda_phase.abstain(state, registry, voter)
    return _confirmed(state, registry)


def _research_answer(state: GameState, registry: StaticDataRegistry) -> dict[str, object]:
    """A legal mandatory research answer for the elected player's Grant Reallocation offer."""
    offer = next(o for o in state.pending_offers if o.player_id == "p1")
    tree = offers.offer_view(state, registry, offer)["inputs"][0]["research"]["tree"]
    tech_id = next(row["id"] for row in tree if row["status"] == "available")
    return {"research": {"tech": tech_id}}


@ruling("R_agenda_phase/notes/8")
def test_single_rider_waits_for_the_agenda_outcome_decision(
    registry: StaticDataRegistry,
) -> None:
    """An outcome that opens a mandatory decision holds the successful rider until it is
    answered: no payout before, the rider settles as soon as the offer closes."""
    state = _revealed(registry, ["grant_reallocation"], {"p2": ["imp_rider"]})
    state = _play(state, registry, "p2", "imp_rider", outcome="p1")
    out = _resolve_electing(registry, state)
    assert out.agenda is not None and out.agenda.resolved_outcome == "p1"
    assert out.agenda.step is AgendaStep.RESOLVED
    offer = next(o for o in out.pending_offers if o.player_id == "p1")
    assert offer.mandatory
    # The rider is collected and waiting - the agenda's decision comes first.
    assert out.agenda.pending_riders
    assert out.players["p2"].victory_points == 0
    with pytest.raises(ValueError):
        agenda_phase.continue_agenda(out, registry, "p2")

    answered = offers.accept(
        out, HexGrid(), registry, "p1", offer.id, _research_answer(out, registry)
    )
    assert not answered.pending_offers
    assert answered.agenda is not None and answered.agenda.pending_riders
    assert answered.players["p2"].victory_points == 0
    settled = step_settle.settle_step(answered, registry, 0.0, "test")
    assert settled.agenda is not None and not settled.agenda.pending_riders
    assert settled.players["p2"].victory_points == 1


@ruling("R_agenda_phase/notes/8")
def test_rider_order_choice_waits_for_the_agenda_outcome_decision(
    registry: StaticDataRegistry,
) -> None:
    """With two successful riders of one player, the order choice is refused while the agenda's
    mandatory offer is open and accepted once the offer is answered."""
    state = _revealed(registry, ["grant_reallocation"], {"p2": ["imp_rider", "trade_rider"]})
    state = _play(state, registry, "p2", "imp_rider", outcome="p1")
    state = _play(state, registry, "p2", "trade_rider", outcome="p1")
    out = _resolve_electing(registry, state)
    assert out.agenda is not None and out.agenda.resolved_outcome == "p1"
    offer = next(o for o in out.pending_offers if o.player_id == "p1")
    assert agenda_phase.rider_chooser(out) == "p2"
    with pytest.raises(ValueError, match="agenda's own decisions"):
        agenda_phase.choose_rider(out, registry, "p2", "imp_rider")
    assert out.players["p2"].victory_points == 0
    assert out.players["p2"].trade_goods == 0

    answered = offers.accept(
        out, HexGrid(), registry, "p1", offer.id, _research_answer(out, registry)
    )
    settled = step_settle.settle_step(answered, registry, 0.0, "test")
    assert agenda_phase.rider_chooser(settled) == "p2"
    chose = agenda_phase.choose_rider(settled, registry, "p2", "imp_rider")
    assert chose.players["p2"].victory_points == 1
    assert chose.players["p2"].trade_goods == 5  # the last rider settles by itself
    assert chose.agenda is not None and not chose.agenda.pending_riders


@ruling("R_agenda_phase/notes/8")
def test_rider_waits_for_a_standalone_production_window(registry: StaticDataRegistry) -> None:
    """A standalone production window opened by the outcome (PAX Pax Magnifica / Discretionary
    Spending) holds the rider through the same predicate as ``continue_agenda``."""
    state = _revealed(registry, ["grant_reallocation"], {"p2": ["imp_rider"]})
    state = _play(state, registry, "p2", "imp_rider", outcome="p1")
    out = _resolve_electing(registry, state)
    offer = next(o for o in out.pending_offers if o.player_id == "p1")
    answered = offers.accept(
        out, HexGrid(), registry, "p1", offer.id, _research_answer(out, registry)
    )
    answered.production_grant = ProductionGrant(
        player_id="p1", position="101", source="agendas:absol_pax", standalone=True
    )
    assert turn_flow.agenda_decisions_reason(answered) == "Finish the production window first."
    gated = step_settle.settle_step(answered, registry, 0.0, "test")
    assert gated.agenda is not None and gated.agenda.pending_riders
    assert gated.players["p2"].victory_points == 0
    with pytest.raises(ValueError, match="production window"):
        agenda_phase.continue_agenda(gated, registry, "p2")
    gated.production_grant = None
    settled = step_settle.settle_step(gated, registry, 0.0, "test")
    assert settled.agenda is not None and not settled.agenda.pending_riders
    assert settled.players["p2"].victory_points == 1


@ruling("R_agenda_phase/notes/8")
def test_elimination_of_the_offer_holder_settles_pending_riders(
    registry: StaticDataRegistry,
) -> None:
    """The agenda offer belongs to a player eliminated in the same ``settle_step``: the
    elimination drops the offer first, so the queue closes and the rider pays that step."""
    state = _revealed(registry, ["grant_reallocation"], {"p2": ["imp_rider"]})
    state.players["p1"].home_position = "101"
    system = state.systems["101"]
    system.planet_owners = {
        planet: ("p2" if owner == "p1" else owner)
        for planet, owner in system.planet_owners.items()
    }
    state = _play(state, registry, "p2", "imp_rider", outcome="p1")
    out = _resolve_electing(registry, state)
    assert out.agenda is not None and out.agenda.pending_riders
    assert out.players["p2"].victory_points == 0
    settled = step_settle.settle_step(out, registry, 0.0, "test")
    assert "p1" not in settled.players
    assert settled.agenda is not None and not settled.agenda.pending_riders
    assert settled.players["p2"].victory_points == 1


@ruling("R_agenda_phase/notes/8")
def test_winning_rider_ends_the_game_in_the_same_settle_step(
    registry: StaticDataRegistry,
) -> None:
    """A rider that reaches the VP threshold settles inside ``settle_step`` and the victory
    check runs again after it, so the winner is set in that same step."""
    state = _revealed(registry, ["grant_reallocation"], {"p2": ["imp_rider"]})
    state.players["p2"].victory_points = state.vps_to_win - 1
    state = _play(state, registry, "p2", "imp_rider", outcome="p1")
    out = _resolve_electing(registry, state)
    offer = next(o for o in out.pending_offers if o.player_id == "p1")
    answered = offers.accept(
        out, HexGrid(), registry, "p1", offer.id, _research_answer(out, registry)
    )
    assert answered.winner_id is None
    settled = step_settle.settle_step(answered, registry, 0.0, "test")
    assert settled.players["p2"].victory_points == state.vps_to_win
    assert settled.winner_id == "p2"


@ruling("R_agenda_phase/notes/8")
def test_rider_waits_for_the_hand_limit_discard_and_settles_on_step_settle(
    registry: StaticDataRegistry,
) -> None:
    """An outcome that leaves a player over the card hand limit holds the successful rider:
    the hand-limit discards advance no window, so the central settle step settles it."""
    state = _revealed(registry, ["unconventional"], {"p3": ["imp_rider"]})
    state.players["p1"].private.action_cards = ["c1", "c2", "c3", "c4", "c5", "c6"]
    state.decks.action_card_deck = ["d1", "d2", "d3"]
    state = _play(state, registry, "p3", "imp_rider", outcome="for")
    out = _resolve_vote(registry, state, "for")
    assert out.agenda is not None and out.agenda.resolved_outcome == "for"
    # p1 voted For: draws 2 action cards, now over the hand limit of 7 (8 cards).
    assert len(out.players["p1"].private.action_cards) == 8
    assert hand_limit.action_card_excess(out, "p1") == 1
    assert out.agenda.pending_riders
    assert out.players["p3"].victory_points == 0
    discarded = hand_limit.discard_excess(out, "p1", "c1")
    assert hand_limit.action_card_excess(discarded, "p1") == 0
    assert discarded.agenda is not None and discarded.agenda.pending_riders
    assert discarded.players["p3"].victory_points == 0
    settled = step_settle.settle_step(discarded, registry, 0.0, "test")
    assert settled.agenda is not None and not settled.agenda.pending_riders
    assert settled.players["p3"].victory_points == 1
