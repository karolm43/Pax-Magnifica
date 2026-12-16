"""The three PAX agenda mechanics (T-0122): top voter, strategy card by initiative, note order.

These are the shared mechanics behind the Absol agendas, tested without the agenda phase:
``core.agenda_tally`` (M1, M5) and the initiative lookup in ``core.exhaust`` (M2).
"""

from __future__ import annotations

import pytest

from src.core import agenda_tally, exhaust, rules_hooks, variants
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
from tests.test_pax_ruling_coverage import pax_ruling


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
        assert agenda_tally.other_top_voter_for(state, "p1") == "p3"
        # Nobody voted for an outcome: no top voter (R_agenda_phase 41 - the speaker's pick is
        # not a vote).
        assert agenda_tally.top_voter(state, "against") is None
        assert agenda_tally.other_top_voter_for(state, "against") is None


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
        assert agenda_tally.other_top_voter_for(answered, "p1") == "p3"
        # No open offer once answered.
        assert agenda_tally.top_voter_pending(answered) is False


def test_top_voter_question_only_for_declaring_cards(pax_registry: StaticDataRegistry) -> None:
    state = _state()
    with bound_registry(pax_registry):
        # "mutiny" is an official card: no declaration, so an official game asks nothing.
        assert agenda_tally.tie_questions(state, "mutiny", pax_registry, "p1") == []


# --- Confusing Legal Text: the declared top voter (T-0222) ------------------------------------


@pax_ruling("C_action_cards/confusing-legal-text/4")
def test_declared_top_voter_ranks_first_even_without_voting_for_the_outcome() -> None:
    """The card's player ranks first whether they voted for another outcome or did not vote."""
    state = _state()
    # p2 voted for the OTHER outcome: the card still makes them the top voter of "p1".
    agenda_tally.declare_role(state, "p2", agenda_tally.PROPONENT, "p1")
    assert agenda_tally.voters_ranked(state, "p1") == ["p2", "p1", "p3"]
    assert agenda_tally.top_voter(state, "p1") == "p2"
    # A player who did not vote at all is treated the same way.
    state = _state()
    assert state.agenda is not None
    state.agenda.votes.pop("p2")
    agenda_tally.declare_role(state, "p2", agenda_tally.PROPONENT, "p1")
    assert agenda_tally.voters_ranked(state, "p1") == ["p2", "p1", "p3"]


@pax_ruling("C_action_cards/confusing-legal-text/4")
def test_declared_top_voter_keeps_the_speakers_tie_order_for_second() -> None:
    """A tie at the top is the speaker's: their chosen player ranks after the card's player."""
    state = _state()
    assert state.agenda is not None
    state.agenda.votes = {
        "p3": AgendaVote(outcome="p1", votes=5),
        "p1": AgendaVote(outcome="p1", votes=5),
        "p2": AgendaVote(outcome="p2", votes=1),
    }
    # Vote order alone would put p3 first; the speaker chose p1 for the shared top.
    state.agenda.top_voter_order[agenda_tally.query_key("p1")] = ["p1", "p3"]
    agenda_tally.declare_role(state, "p2", agenda_tally.PROPONENT, "p1")
    assert agenda_tally.voters_ranked(state, "p1") == ["p2", "p1", "p3"]
    assert agenda_tally.top_voter(state, "p1") == "p2"


@pax_ruling("C_action_cards/confusing-legal-text/4")
def test_declared_top_voter_does_not_hide_a_previous_tie_from_the_speaker(
    pax_registry: StaticDataRegistry,
) -> None:
    """The speaker still chooses among the tied previous top voters (the card's player has 0)."""
    state = _state()
    assert state.agenda is not None
    state.agenda.agenda_id = "secret"
    state.agenda.kind = "player"
    state.agenda.outcomes = ["p1", "p2", "p3", "p4"]
    state.agenda.vote_order = ["p1", "p3", "p4", "p2"]
    state.agenda.votes = {
        "p1": AgendaVote(outcome="p1", votes=5),
        "p3": AgendaVote(outcome="p1", votes=1),
        "p4": AgendaVote(outcome="p1", votes=1),
    }
    state.players["p4"] = PlayerState(player_id="p4", color="p4")
    # p2 did not vote at all; the card still puts them above the voters.
    agenda_tally.declare_role(state, "p2", agenda_tally.PROPONENT, "p1")
    with bound_registry(pax_registry):
        questions = agenda_tally.tie_questions(state, "secret", pax_registry, "p1")
    assert [q["leaders"] for q in questions] == [["p3", "p4"]]
    assert questions[0]["votes"] == 1


@pax_ruling("C_action_cards/confusing-legal-text/3", "C_action_cards/confusing-legal-text/4")
def test_declared_top_voter_ranks_above_the_deemed_top_voter() -> None:
    """Committee Formation's deemed top voter is the previous one, not the card's player."""
    state = _state()
    assert state.agenda is not None
    state.agenda.votes = {}
    state.agenda.deemed_top_voter = {"p1": "p3"}
    agenda_tally.declare_role(state, "p1", agenda_tally.PROPONENT, "p1")
    assert agenda_tally.voters_ranked(state, "p1") == ["p1", "p3"]
    assert agenda_tally.top_voter(state, "p1") == "p1"


@pax_ruling("C_action_cards/confusing-legal-text/4")
@pax_ruling("C_action_cards/confusing-legal-text/4")
def test_declared_top_voter_does_not_leak_into_the_next_agenda() -> None:
    """The treatment lasts "the rest of that agenda", never the phase's next one."""
    state = _state()
    assert state.agenda is not None
    agenda_tally.declare_role(state, "p2", agenda_tally.PROPONENT, "p1")
    assert agenda_tally.top_voter(state, "p1") == "p2"
    state.agenda.agenda_number = 2
    assert agenda_tally.declared_role(state, "p1") is None
    assert agenda_tally.top_voter(state, "p1") == "p1"


def test_confusing_legal_text_is_able_when_nobody_voted() -> None:
    """8.14c: with no votes for the outcome the speaker is the top voter the card displaces."""
    state = _state()
    assert state.agenda is not None
    state.decks.content_set = variants.PAX
    state.agenda.votes = {}
    assert agenda_tally.top_voter(state, "p1") == "p2"  # the speaker
    assert agenda_tally.roles(state, "p1") == {agenda_tally.PROPONENT: "p1"}
    # Already the top voter: the card is still "able" (it just changes nothing).
    state.agenda.votes = {"p1": AgendaVote(outcome="p1", votes=5)}
    assert agenda_tally.roles(state, "p1") == {agenda_tally.PROPONENT: "p1"}


# --- The question waits for the count-reaction window (T-0122 review) ---------------------------


def _planets(registry: StaticDataRegistry) -> dict[str, str]:
    """p1 has the strong planet; p2 and p3 tie at 1 influence (the "other top voter" tie)."""
    from src.core.planet_stats import influence_of

    empty = GameState()
    by_influence: dict[int, list[str]] = {}
    for pid in sorted(registry.planets):
        by_influence.setdefault(influence_of(empty, registry, pid), []).append(pid)
    return {
        "p1": by_influence[3][0],
        "p2": by_influence[1][0],
        "p3": by_influence[1][1],
    }


def _agenda_scenario(registry: StaticDataRegistry) -> GameState:
    from src.core.game_state import SystemState

    owners = _planets(registry)
    state = GameState(
        phase=Phase.AGENDA,
        round_number=3,
        seating_order=["p1", "p2", "p3"],
        speaker_id="p2",
        active_player_id="p2",
        custodians_removed=True,
        players={p: PlayerState(player_id=p, color=p) for p in ("p1", "p2", "p3")},
        agenda=AgendaPhaseState(),
    )
    state.decks.content_set = (
        variants.PAX if registry.content_set == variants.PAX else "official"
    )
    state.decks.agenda_deck = ["secret", "revolution"]
    state.decks.agenda_deck_seeded = True
    state.decks.secret_objective_deck = [
        "form_a_bond", "make_an_example", "amass_wealth", "diversify",
    ]
    state.systems["101"] = SystemState(
        position="101",
        system_id="1",
        planet_owners={planet: pid for pid, planet in owners.items()},
    )
    state.players["p1"].private.promissory_notes = ["grn_an"]
    return state


def _all_for_p1(state: GameState, registry: StaticDataRegistry) -> GameState:
    """Vote order p3, p1, p2; everyone votes for p1 (p2/p3 tie for the OTHER top voter)."""
    from src.core import agenda_phase

    owners = state.systems["101"].planet_owners
    planet_of = {pid: planet for planet, pid in owners.items()}
    for pid in state.agenda.vote_order if state.agenda else []:
        state = agenda_phase.cast_vote(state, registry, pid, "p1", [planet_of[pid]])
    return state


def test_tie_question_waits_for_the_count_window(
    pax_registry: StaticDataRegistry,
) -> None:
    """The speaker is asked after the COUNTED reaction window, when the speaker confirms."""
    from src.core import agenda_phase, triggers

    state = _agenda_scenario(pax_registry)
    with bound_registry(pax_registry):
        state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        state = _all_for_p1(state, pax_registry)
        assert state.agenda is not None
        assert state.agenda.step.value == "COUNTED"
        # The window is open and no tie question has been asked yet (vote-changing cards first).
        assert state.pending_offers == []
        # Confirming asks the question; the outcome is not resolved yet.
        asked = agenda_phase.confirm_outcome(state, pax_registry, "p2")
        assert asked.agenda is not None
        assert asked.agenda.resolved_outcome is None
        assert asked.pending_offers and asked.pending_offers[0].mandatory
        # The speaker answers: the previous top voter goes after the chosen one.
        offer = asked.pending_offers[0]
        answered = triggers.accept_offer(asked, "p2", offer.id, {"top0": "p3"})
        assert answered.agenda is not None
        assert answered.agenda.top_voter_order["p1|p1"] == ["p3", "p2"]
        resolved = agenda_phase.confirm_outcome(answered, pax_registry, "p2")
        assert resolved.agenda is not None and resolved.agenda.resolved_outcome == "p1"
        assert resolved.players["p3"].private.promissory_notes == ["grn_an"]


def test_vote_changing_card_resolves_before_the_tie_question(
    pax_registry: StaticDataRegistry,
) -> None:
    """Additional votes after the count settle the tie first; no speaker question follows."""
    from src.core import agenda_phase

    state = _agenda_scenario(pax_registry)
    with bound_registry(pax_registry):
        state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        state = _all_for_p1(state, pax_registry)
        # PAX Bribery / Hack Election style change: p3 now holds the most votes among the others.
        state = agenda_phase.add_votes(state, pax_registry, "p3", 1)
        assert state.pending_offers == []
        resolved = agenda_phase.confirm_outcome(state, pax_registry, "p2")
        assert resolved.agenda is not None
        assert resolved.agenda.top_voter_order == {}
        assert resolved.players["p3"].private.promissory_notes == ["grn_an"]


def test_official_tie_asks_nothing(registry: StaticDataRegistry) -> None:
    """An official game has no "most votes" declarations: a tie resolves without a question."""
    from src.core import agenda_phase

    state = _agenda_scenario(registry)
    with bound_registry(registry):
        state = agenda_phase.reveal_agenda(state, registry, "p2")
        state = _all_for_p1(state, registry)
        resolved = agenda_phase.confirm_outcome(state, registry, "p2")
        assert resolved.pending_offers == []
        assert resolved.agenda is not None
        assert resolved.agenda.top_voter_order == {}
        assert resolved.agenda.resolved_outcome == "p1"
        assert len(resolved.players["p1"].private.secret_objectives) == 1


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
