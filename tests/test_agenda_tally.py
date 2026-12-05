"""The three PAX agenda mechanics (T-0122): top voter, strategy card by initiative, note order.

These are the shared mechanics behind the Absol agendas, tested without the agenda phase:
``core.agenda_tally`` (M1, M5) and the initiative lookup in ``core.exhaust`` (M2).
"""

from __future__ import annotations

import pytest

from src.core import agenda_tally, exhaust, rules_hooks
from src.core.game_state import (
    AgendaPhaseState,
    AgendaStep,
    AgendaVote,
    GameState,
    Phase,
    PlayerState,
)
from src.core.registry import StaticDataRegistry
from tests.pax_kit import bound_registry


def _state() -> GameState:
    return GameState(
        phase=Phase.AGENDA,
        seating_order=["p1", "p2", "p3"],
        speaker_id="p2",
        active_player_id="p2",
        agenda=AgendaPhaseState(
            agenda_id="secret",
            kind="player",
            outcomes=["p1", "p2"],
            vote_order=["p3", "p1", "p2"],
            step=AgendaStep.COUNTED,  # only the tally data matters here
            pending_outcome="p1",
            votes={
                "p3": AgendaVote(outcome="p1", votes=3),
                "p1": AgendaVote(outcome="p1", votes=5),
                "p2": AgendaVote(outcome="p2", votes=1),
            },
        ),
        players={p: PlayerState(player_id=p, color=p) for p in ("p1", "p2", "p3")},
    )


# --- M1: the top voter -------------------------------------------------------------------------


def test_top_voter_and_other_top_voter(pax_registry: StaticDataRegistry) -> None:
    state = _state()
    with bound_registry(pax_registry):
        assert agenda_tally.voters_ranked(state, "p1") == ["p1", "p3"]
        assert agenda_tally.top_voter(state, "p1") == "p1"
        # The elected player is the top voter: the other one is the next voter for them.
        assert agenda_tally.other_top_voter(state, "p1") == "p3"
        # Nobody voted for an outcome: no top voter (R_agenda_phase 41 - the speaker's pick is
        # not a vote).
        assert agenda_tally.top_voter(state, "against") is None
        assert agenda_tally.other_top_voter(state, "against") is None


def test_top_voter_tie_is_decided_by_the_speaker(pax_registry: StaticDataRegistry) -> None:
    state = _state()
    # A tie at the top of the OTHER top voter question: p3 and p2 both cast 1 vote for p1.
    assert state.agenda is not None
    state.agenda.votes = {
        "p3": AgendaVote(outcome="p1", votes=1),
        "p1": AgendaVote(outcome="p1", votes=5),
        "p2": AgendaVote(outcome="p1", votes=1),
    }
    with bound_registry(pax_registry):
        questions = agenda_tally.tie_questions(state, "secret", pax_registry, "p1")
        assert [q["leaders"] for q in questions] == [["p3", "p2"]]
        assert agenda_tally.ask_top_voter(state, pax_registry, "secret", "p2") is True
        offer = state.pending_offers[0]
        assert offer.player_id == "p2" and offer.mandatory
        assert offer.ctx["questions"][0]["key"] == "p1|p1"
        # The speaker's choice is the one the card reads, not the voting order.
        from src.core import triggers

        answered = triggers.accept_offer(state, "p2", offer.id, {"top0": "p3"})
        assert answered.agenda is not None
        assert answered.agenda.top_voter_order["p1|p1"] == ["p3", "p2"]
        assert agenda_tally.other_top_voter(answered, "p1") == "p3"
        # No open offer once answered.
        assert agenda_tally.top_voter_pending(answered) is False


def test_top_voter_question_only_for_declaring_cards(pax_registry: StaticDataRegistry) -> None:
    state = _state()
    with bound_registry(pax_registry):
        # "mutiny" is an official card: no declaration, so an official game asks nothing.
        assert agenda_tally.tie_questions(state, "mutiny", pax_registry, "p1") == []


# --- M2: exhaust a strategy card by initiative ------------------------------------------------


def test_exhaust_strategy_card_by_initiative() -> None:
    state = GameState(
        seating_order=["p1", "p2"],
        players={
            "p1": PlayerState(player_id="p1", color="red", strategy_cards=[1, 4]),
            "p2": PlayerState(player_id="p2", color="blue", strategy_cards=[2, 8]),
        },
    )
    assert exhaust.strategy_card_owner(state, 8) == "p2"
    assert exhaust.exhaust_strategy_card_by_initiative(state, 8) == "p2"
    assert state.players["p2"].exhausted_strategy_cards == [8]
    # The card in the pool has no owner: nothing to exhaust.
    assert exhaust.exhaust_strategy_card_by_initiative(state, 3) is None
    assert state.players["p1"].exhausted_strategy_cards == []


# --- M5: promissory notes in vote order --------------------------------------------------------


def test_notes_are_given_in_vote_order(pax_registry: StaticDataRegistry) -> None:
    state = _state()
    state.players["p1"].private.promissory_notes = ["grn_an", "red_pc"]
    with bound_registry(pax_registry):
        agenda_tally.queue_notes(state, "seed_empire", "p1", ["p3", "p2"])
        effect = next(e for e in state.active_effects if e.key == agenda_tally.GIVE_NOTES_KEY)
        assert effect.data["queue"] == ["p3", "p2"]
        from src.core import triggers

        first = state.pending_offers[0]
        assert first.player_id == "p1"
        state = triggers.accept_offer(state, "p1", first.id, {"note": "red_pc"})
        assert state.players["p3"].private.promissory_notes == ["red_pc"]
        # The second receiver's offer was created up front; it reads the queue head when answered.
        second = state.pending_offers[0]
        state = triggers.accept_offer(state, "p1", second.id, {"note": "grn_an"})
        assert state.players["p2"].private.promissory_notes == ["grn_an"]
        assert not state.pending_offers
        assert not [e for e in state.active_effects if e.key == agenda_tally.GIVE_NOTES_KEY]


def test_empty_hand_gives_no_offer(pax_registry: StaticDataRegistry) -> None:
    state = _state()
    with bound_registry(pax_registry):
        agenda_tally.queue_notes(state, "secret", "p1", ["p3"])
        assert state.pending_offers == []
        assert not [e for e in state.active_effects if e.key == agenda_tally.GIVE_NOTES_KEY]


@pytest.mark.parametrize("giver", ["p1"])
def test_notes_skip_the_giver_and_an_empty_hand(
    giver: str, pax_registry: StaticDataRegistry
) -> None:
    state = _state()
    state.players[giver].private.promissory_notes = ["grn_an"]
    with bound_registry(pax_registry), rules_hooks.temporary_hooks():
        # The giver is never a receiver of their own note; a single note is applied at once.
        agenda_tally.queue_notes(state, "secret", giver, ["p1", "p3"])
        assert state.players["p3"].private.promissory_notes == ["grn_an"]
        assert not state.pending_offers
