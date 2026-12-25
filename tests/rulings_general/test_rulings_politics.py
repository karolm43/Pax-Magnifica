"""Agenda phase, agenda cards, Politics (strategy card) and the speaker - ruling by ruling.

Covers ``R_agenda_phase.md``, ``R_agenda_card.md``, ``R_politics.md`` and ``R_speaker.md``.
Every test marks the ``@ruling(...)`` points it checks (guard ``tests/test_ruling_coverage.py``);
rulings with no test live in ``tests/rulings_status.json`` (``na`` / ``gap``).
"""

from __future__ import annotations

import dataclasses
import random
from collections.abc import Iterator

import pytest

from src.core import (
    agenda_phase,
    elimination,
    exhaust,
    game_setup,
    objectives,
    rules_hooks,
    status_phase,
    strategic_action,
    strategy_phase,
    transaction,
    triggers,
)
from src.core.game_state import (
    AgendaStep,
    GameState,
    Phase,
    PlayerState,
    SetupStage,
    SetupState,
    StatusStep,
    SystemState,
)
from src.core.planet_stats import influence_of
from src.core.registry import StaticDataRegistry
from src.core.transaction import TransactionSide
from tests.rulings import ruling
from tests.rulings_general.test_rulings_agendas import _abstain_all, _reveal, _state
from tests.test_agenda_effects import _planet
from tests.test_agenda_effects import _resolve as _resolve
from tests.test_agenda_effects import registry as registry  # noqa: F401 - module fixture
from tests.test_reactions_agenda import _play, _playable
from tests.test_status_phase import _enter_status
from tests.test_status_phase import _state as _status_state
from tests.test_transaction import _grid as tx_grid
from tests.test_transaction import _state as tx_state

LAW = "revolution"  # Law, For/Against (no immediate "For" effect)
DIRECTIVE = "economic_equality"  # Directive, For/Against


@pytest.fixture(autouse=True)
def _no_uniform_pause(monkeypatch: pytest.MonkeyPatch) -> None:
    """These tests check card effects; the always-on COUNTED pause (user decision 2026-11-30)
    is covered in ``tests/test_reactions_agenda.py``."""
    monkeypatch.setattr(agenda_phase, "PAUSE_BEFORE_RESOLUTION_ALWAYS", False)


@pytest.fixture(autouse=True)
def _bound(registry: StaticDataRegistry) -> Iterator[None]:
    rules_hooks.bind_registry(registry)
    yield


def _equal_influence_pair(
    state: GameState, registry: StaticDataRegistry
) -> tuple[str, str]:
    """Two planets with the same (non-zero) influence - for a genuine vote tie."""
    by_value: dict[int, list[str]] = {}
    for planet in sorted(registry.planets):
        value = influence_of(state, registry, planet)
        if value > 0:
            by_value.setdefault(value, []).append(planet)
    pair = next(planets for planets in by_value.values() if len(planets) >= 2)
    return pair[0], pair[1]


# ==================================================================== Agenda phase: steps


@ruling("R_agenda_phase/rules-reference/2")
def test_first_agenda_is_revealed_voted_and_resolved(registry: StaticDataRegistry) -> None:
    state = _state(registry, [LAW])
    state.agenda.agenda_number = 1  # type: ignore[union-attr]
    out = _reveal(state, registry)
    assert out.agenda is not None and out.agenda.step is AgendaStep.VOTE
    out = _abstain_all(out, registry)  # no votes: the speaker picks the outcome
    assert out.agenda is not None and out.agenda.step is AgendaStep.TIEBREAK
    out = agenda_phase.decide_tie(out, registry, "p2", "for")
    assert out.agenda is not None and out.agenda.step is AgendaStep.RESOLVED
    assert out.agenda.resolved_outcome == "for"


@ruling("R_agenda_phase/rules-reference/2.1")
def test_speaker_reveals_the_top_agenda_with_all_its_outcomes(
    registry: StaticDataRegistry,
) -> None:
    state = _state(registry, ["disarmament"])  # Elect Planet
    with pytest.raises(ValueError, match="speaker"):
        agenda_phase.reveal_agenda(state, registry, "p1")  # not the speaker (p2)
    out = _reveal(state, registry)
    assert out.agenda is not None
    assert out.agenda.agenda_id == "disarmament"  # the top card
    assert out.decks.agenda_deck == []
    outcomes = agenda_phase.candidate_outcomes(out, registry, out.agenda.kind)
    assert outcomes and out.agenda.outcomes == outcomes  # every possible outcome is read


@ruling("R_agenda_phase/rules-reference/2.2")
def test_voting_starts_left_of_the_speaker_and_the_speaker_votes_last(
    registry: StaticDataRegistry,
) -> None:
    out = _reveal(_state(registry, [LAW]), registry)
    assert out.agenda is not None
    assert out.agenda.vote_order == ["p3", "p1", "p2"]  # speaker p2, clockwise
    assert agenda_phase.current_voter(out) == "p3"


@ruling("R_agenda_phase/rules-reference/2.3")
def test_the_outcome_with_the_most_votes_is_resolved(registry: StaticDataRegistry) -> None:
    state = _state(registry, [DIRECTIVE])
    ranked = sorted(
        (planet for planet in registry.planets if influence_of(state, registry, planet) > 0),
        key=lambda planet: influence_of(state, registry, planet),
        reverse=True,
    )
    p1_planets = ranked[:3]  # the strongest planets
    p3_planet = ranked[3]  # the next one, weaker than the sum of the three
    state.systems["101"].planet_owners = {
        p3_planet: "p3", **{planet: "p1" for planet in p1_planets},
    }
    out = _reveal(state, registry)
    out = agenda_phase.cast_vote(out, registry, "p3", "for", [p3_planet])
    assert agenda_phase.current_voter(out) == "p1"
    out = agenda_phase.cast_vote(out, registry, "p1", "against", p1_planets)
    out = agenda_phase.abstain(out, registry, "p2")
    assert out.agenda is not None
    for_votes = influence_of(out, registry, p3_planet)
    against_votes = sum(influence_of(out, registry, planet) for planet in p1_planets)
    assert against_votes > for_votes
    assert agenda_phase.totals(out.agenda) == {"for": for_votes, "against": against_votes}
    assert out.agenda.resolved_outcome == "against"


@ruling("R_agenda_phase/rules-reference/3")
def test_the_second_agenda_follows_the_first(registry: StaticDataRegistry) -> None:
    out = _resolve(registry, _state(registry, [LAW, DIRECTIVE]), "for")
    assert out.agenda is not None and out.agenda.agenda_number == 1
    out = agenda_phase.continue_agenda(out, registry, "p2")
    assert out.agenda is not None
    assert out.agenda.agenda_number == 2 and out.agenda.step is AgendaStep.REVEAL
    out = _reveal(out, registry)
    assert out.agenda is not None and out.agenda.agenda_id == DIRECTIVE


@ruling("R_agenda_phase/rules-reference/4")
def test_ready_planets_then_a_new_round_starts_with_the_strategy_phase(
    registry: StaticDataRegistry,
) -> None:
    state = _state(registry, [])
    assert state.agenda is not None
    state.agenda.agenda_number = 2
    state.agenda.step = AgendaStep.RESOLVED
    state.players["p1"].exhausted_planets = [_planet(state, "p1")]
    out = agenda_phase.continue_agenda(state, registry, "p2")
    assert out.agenda is not None and out.agenda.step is AgendaStep.COMPLETE
    assert out.players["p1"].exhausted_planets == []  # step 3: planets readied
    before = out.round_number
    out = agenda_phase.finish_agenda(out, registry)
    assert out.phase is Phase.STRATEGY and out.round_number == before + 1


# ==================================================================== Agenda phase: votes


@ruling("R_agenda_phase/rules-reference/5")
def test_votes_are_the_combined_influence_of_exhausted_planets(
    registry: StaticDataRegistry,
) -> None:
    state = _state(registry, [LAW])
    extra = next(
        planet for planet in sorted(registry.planets)
        if planet not in state.systems["101"].planet_owners
        and influence_of(state, registry, planet) > 0
    )
    state.systems["102"] = SystemState(
        position="102", system_id="27", planet_owners={extra: "p1"}
    )
    out = _reveal(state, registry)
    out = agenda_phase.abstain(out, registry, "p3")
    planets = [_planet(out, "p1"), extra]
    out = agenda_phase.cast_vote(out, registry, "p1", "for", planets)
    assert out.agenda is not None
    assert out.agenda.votes["p1"].votes == sum(
        influence_of(out, registry, planet) for planet in planets
    )
    assert set(planets) <= set(out.players["p1"].exhausted_planets)


@ruling("R_agenda_phase/rules-reference/7")
def test_for_and_against_agendas_accept_only_for_or_against(
    registry: StaticDataRegistry,
) -> None:
    out = _reveal(_state(registry, [LAW]), registry)
    assert out.agenda is not None and out.agenda.outcomes == ["for", "against"]
    with pytest.raises(ValueError, match="possible outcome"):
        agenda_phase.cast_vote(out, registry, "p3", "p1", [_planet(out, "p3")])
    voted = agenda_phase.cast_vote(out, registry, "p3", "for", [_planet(out, "p3")])
    assert voted.agenda is not None and voted.agenda.votes["p3"].outcome == "for"


@ruling("R_agenda_phase/rules-reference/17")
def test_tie_or_no_votes_is_decided_by_the_speaker(registry: StaticDataRegistry) -> None:
    # No votes at all: every outcome is tied and the speaker chooses.
    out = _abstain_all(_reveal(_state(registry, [DIRECTIVE]), registry), registry)
    assert out.agenda is not None and out.agenda.step is AgendaStep.TIEBREAK
    assert out.agenda.tied == out.agenda.outcomes
    out = agenda_phase.decide_tie(out, registry, "p2", "for")
    assert out.agenda is not None and out.agenda.resolved_outcome == "for"
    # A genuine tie: equal votes on both sides.
    state = _state(registry, ["secret"])  # Elect Player
    first, second = _equal_influence_pair(state, registry)
    state.systems["101"].planet_owners = {first: "p3", second: "p1"}
    out = _reveal(state, registry)
    out = agenda_phase.cast_vote(out, registry, "p3", "p1", [first])
    out = agenda_phase.cast_vote(out, registry, "p1", "p2", [second])
    out = agenda_phase.abstain(out, registry, "p2")
    assert out.agenda is not None and out.agenda.step is AgendaStep.TIEBREAK
    assert set(out.agenda.tied) == {"p1", "p2"}
    with pytest.raises(ValueError, match="tied outcomes"):
        agenda_phase.decide_tie(out, registry, "p2", "p3")  # eligible, but not tied
    out = agenda_phase.decide_tie(out, registry, "p2", "p2")
    assert out.agenda is not None and out.agenda.resolved_outcome == "p2"


@ruling("R_agenda_phase/rules-reference/18")
def test_for_outcome_of_a_law_stays_in_play(registry: StaticDataRegistry) -> None:
    out = _resolve(registry, _state(registry, ["conventions"]), "for")
    assert out.decks.agenda_laws == {"conventions": "for"}
    assert "conventions" not in out.decks.agenda_discard
    # ... and it is still in play after the speaker moves on.
    out = agenda_phase.continue_agenda(out, registry, "p2")
    assert out.decks.agenda_laws == {"conventions": "for"}


@ruling("R_agenda_phase/rules-reference/19")
def test_directive_and_against_law_are_discarded(registry: StaticDataRegistry) -> None:
    directive = _resolve(registry, _state(registry, [DIRECTIVE]), "for")
    assert directive.decks.agenda_laws == {}  # one-time effect
    assert directive.decks.agenda_discard == [DIRECTIVE]
    law = _resolve(registry, _state(registry, ["conventions"]), "against")
    assert law.decks.agenda_laws == {}
    assert law.decks.agenda_discard == ["conventions"]


@ruling("R_agenda_phase/rules-reference/20.2")
def test_prediction_pays_off_after_the_outcome_is_resolved(
    registry: StaticDataRegistry,
) -> None:
    state = _state(registry, [DIRECTIVE])
    state.players["p1"].private.action_cards = ["trade_rider"]
    out = _reveal(state, registry)
    assert _playable(out, registry, "p1", "trade_rider")
    out = _play(out, registry, "p1", "trade_rider", outcome="for")
    before = out.players["p1"].trade_goods
    out = agenda_phase.cast_vote(out, registry, "p3", "for", [_planet(out, "p3")])
    out = _abstain_all(out, registry)  # p1 is blocked by its rider
    assert out.agenda is not None and out.agenda.resolved_outcome == "for"
    assert out.players["p1"].trade_goods > before  # reward paid after the agenda effect
    assert out.agenda.history[-1]["riders"][0]["correct"] is True


# ==================================================================== Agenda phase: notes


@ruling("R_agenda_phase/notes/3")
def test_planet_exhausted_for_another_purpose_cannot_vote(
    registry: StaticDataRegistry,
) -> None:
    out = _reveal(_state(registry, [DIRECTIVE]), registry)
    planet = _planet(out, "p3")
    exhaust.exhaust_planets(out, "p3", [planet])  # e.g. spent resources / tech specialty
    with pytest.raises(ValueError, match="cannot give votes"):
        agenda_phase.cast_vote(out, registry, "p3", "for", [planet])
    assert agenda_phase.current_voter(out) == "p3"


@ruling("R_agenda_phase/notes/4")
def test_zero_votes_is_abstaining_and_gains_no_effects(registry: StaticDataRegistry) -> None:
    state = _state(registry, ["mutiny"])  # For: "For" voters gain 1 VP
    out = _reveal(state, registry)
    with pytest.raises(ValueError, match="zero votes"):
        agenda_phase.cast_vote(out, registry, "p3", "for", [])
    out = agenda_phase.abstain(out, registry, "p3")
    out = agenda_phase.cast_vote(out, registry, "p1", "for", [_planet(out, "p1")])
    out = agenda_phase.abstain(out, registry, "p2")
    assert out.agenda is not None and out.agenda.resolved_outcome == "for"
    assert agenda_phase.voters_for(out, "for") == ["p1"]
    assert out.players["p1"].victory_points == 1  # the voter
    assert out.players["p3"].victory_points == 0  # zero votes = abstained


@ruling("R_agenda_phase/notes/5")
def test_speaker_decides_a_tie_even_when_they_cannot_vote(
    registry: StaticDataRegistry,
) -> None:
    out = _reveal(_state(registry, [DIRECTIVE]), registry)
    out = agenda_phase.block_voter(out, registry, "p2")  # the speaker cannot vote
    out = _abstain_all(out, registry)
    assert out.agenda is not None and out.agenda.step is AgendaStep.TIEBREAK
    assert "p2" in out.agenda.blocked
    out = agenda_phase.decide_tie(out, registry, "p2", "against")
    assert out.agenda is not None and out.agenda.decided_by_speaker
    assert out.agenda.resolved_outcome == "against"


@ruling("R_agenda_phase/notes/6")
def test_outcome_affects_every_player_including_abstainers(
    registry: StaticDataRegistry,
) -> None:
    state = _state(registry, [DIRECTIVE])
    for player in state.players.values():
        player.trade_goods = 0
    out = _reveal(state, registry)
    out = agenda_phase.cast_vote(out, registry, "p3", "for", [_planet(out, "p3")])
    out = agenda_phase.abstain(out, registry, "p1")
    out = agenda_phase.abstain(out, registry, "p2")
    assert out.agenda is not None and out.agenda.resolved_outcome == "for"
    assert {player.trade_goods for player in out.players.values()} == {5}  # all set to 5


@ruling("R_agenda_phase/notes/10")
def test_each_pair_may_transact_once_per_agenda(registry: StaticDataRegistry) -> None:
    out = _resolve(registry, _state(registry, [LAW, DIRECTIVE]), "for")
    assert out.agenda is not None
    for player in out.players.values():
        player.transacted_with = ["p1", "p2"]
    out = agenda_phase.continue_agenda(out, registry, "p2")  # the second agenda begins
    assert out.agenda is not None and out.agenda.agenda_number == 2
    assert all(player.transacted_with == [] for player in out.players.values())


@ruling("R_agenda_phase/notes/11.1")
def test_ocean_cards_stations_and_the_triad_are_readied_with_planets(
    registry: StaticDataRegistry,
) -> None:
    state = _state(registry, [])
    assert state.agenda is not None
    state.agenda.agenda_number = 2
    state.agenda.step = AgendaStep.RESOLVED
    station = next(
        planet for planet, definition in sorted(registry.planets.items())
        if "SPACESTATION" in (definition.planet_types or [])
    )
    state.systems["101"].planet_owners[station] = "p1"
    player = state.players["p1"]
    player.ocean_cards = ["ocean1"]
    player.exhausted_planets = [station, "ocean1"]
    player.relics = ["thetriad"]
    player.exhausted_relics = ["thetriad"]
    out = agenda_phase.continue_agenda(state, registry, "p2")
    assert out.players["p1"].exhausted_planets == []  # station + ocean card
    assert out.players["p1"].exhausted_relics == []  # The Triad


# ==================================================================== Agenda cards


@ruling("R_agenda_card/rules-reference/3")
def test_a_law_that_for_or_elects_stays_in_play(registry: StaticDataRegistry) -> None:
    for_law = _resolve(registry, _state(registry, ["conventions"]), "for")
    assert for_law.decks.agenda_laws.get("conventions") == "for"
    elect = _state(registry, ["arbiter"])  # Law, Elect Player
    out = _reveal(elect, registry)
    out = agenda_phase.cast_vote(out, registry, "p3", "p1", [_planet(out, "p3")])
    out = _abstain_all(out, registry)
    assert out.agenda is not None and out.agenda.resolved_outcome == "p1"
    assert out.decks.agenda_laws.get("arbiter") == "p1"  # an election law also stays


@ruling("R_agenda_card/rules-reference/4")
def test_law_in_a_players_play_area_is_owned_by_that_player(
    registry: StaticDataRegistry,
) -> None:
    out = _reveal(_state(registry, ["arbiter"]), registry)
    out = agenda_phase.cast_vote(out, registry, "p3", "p1", [_planet(out, "p3")])
    out = _abstain_all(out, registry)
    assert agenda_phase.law_owner(out, registry, "arbiter") == "p1"
    assert agenda_phase.owned_laws(out, registry, "p1") == ["arbiter"]
    assert agenda_phase.owned_laws(out, registry, "p2") == []


@ruling("R_agenda_card/rules-reference/6")
def test_against_outcome_of_a_law_is_resolved_then_discarded(
    registry: StaticDataRegistry,
) -> None:
    out = _resolve(registry, _state(registry, ["conventions"]), "against")
    assert out.decks.agenda_laws == {}
    assert out.decks.agenda_discard == ["conventions"]
    assert out.agenda is not None and out.agenda.resolved_outcome == "against"


@ruling("R_agenda_card/notes/1")
def test_politics_does_not_show_the_drawn_agenda_cards(
    registry: StaticDataRegistry,
) -> None:
    from src.api.web_game import _pending_strategy

    state = _sc_state(3)
    state.decks.action_card_deck = ["a1", "a2", "a3"]
    state.decks.agenda_deck = ["mutiny", "conventions", "disarmament", "arbiter"]
    state.decks.agenda_deck_seeded = True
    out = strategic_action.play_strategy_card(state, registry, "p1", 3)
    out = strategic_action.submit_primary_step(out, registry, "p1", {"player": "p3"})
    own = strategic_action.step_options(out, registry, "p1")
    assert own is not None and own["options"]["cards"] == ["mutiny", "conventions"]
    assert strategic_action.step_options(out, registry, "p2") is None  # not shown to others
    public = _pending_strategy(out)
    assert public is not None and "cards" not in public["draft"]
    assert out.players["p2"].private.agenda_peek == []


# ==================================================================== Politics (strategy card)


def _sc_state(initiative: int) -> GameState:
    """p1 active and holding ``initiative``; speaker p2; planets in 101 (not Mecatol)."""
    return GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        speaker_id="p2",
        seating_order=["p1", "p2", "p3"],
        systems={
            "101": SystemState(
                position="101", system_id="26", planet_owners={"lodor": "p1"}
            ),
        },
        players={
            "p1": PlayerState(player_id="p1", color="red", strategy_cards=[initiative]),
            "p2": PlayerState(player_id="p2", color="green"),
            "p3": PlayerState(player_id="p3", color="blue"),
        },
    )


def _politics_ready(registry: StaticDataRegistry) -> GameState:
    state = _sc_state(3)
    state.decks.action_card_deck = ["a1", "a2", "a3", "a4"]
    state.decks.agenda_deck = ["mutiny", "conventions", "disarmament", "arbiter"]
    state.decks.agenda_deck_seeded = True
    state = strategic_action.play_strategy_card(state, registry, "p1", 3)
    return strategic_action.submit_primary_step(state, registry, "p1", {"player": "p3"})


@ruling("R_politics/rules-reference/1")
def test_politics_is_a_strategic_action_of_its_holder_in_the_action_phase(
    registry: StaticDataRegistry,
) -> None:
    state = strategic_action.play_strategy_card(_sc_state(3), registry, "p1", 3)
    assert state.pending_strategy is not None and state.pending_strategy.initiative == 3
    with pytest.raises(ValueError, match="does not hold"):
        strategic_action.play_strategy_card(_sc_state(3), registry, "p2", 3)
    silent = _sc_state(3)
    silent.phase = Phase.STRATEGY
    with pytest.raises(ValueError, match="action phase"):
        strategic_action.play_strategy_card(silent, registry, "p1", 3)


@ruling("R_politics/rules-reference/2")
def test_politics_primary_resolves_speaker_then_cards_then_agenda_deck(
    registry: StaticDataRegistry,
) -> None:
    state = _sc_state(3)
    state.decks.action_card_deck = ["a1", "a2", "a3"]
    state.decks.agenda_deck = ["mutiny", "conventions", "disarmament"]
    state.decks.agenda_deck_seeded = True
    out = strategic_action.play_strategy_card(state, registry, "p1", 3)
    out = strategic_action.submit_primary_step(out, registry, "p1", {"player": "p3"})
    # first effect: the new speaker; second: two action cards; then the agenda decision
    assert out.speaker_id == "p3"
    assert out.players["p1"].private.action_cards == ["a1", "a2"]
    assert out.pending_strategy is not None and out.pending_strategy.step == "agenda_order"


@ruling("R_politics/rules-reference/2.1")
def test_politics_speaker_may_be_any_player_without_the_token(
    registry: StaticDataRegistry,
) -> None:
    out = _politics_ready(registry)  # p1 (no token) chose p3
    assert out.speaker_id == "p3"
    # A holder without the token may also choose themselves.
    state = _sc_state(3)
    state.decks.action_card_deck = ["a1", "a2", "a3"]
    out = strategic_action.play_strategy_card(state, registry, "p1", 3)
    out = strategic_action.submit_primary_step(out, registry, "p1", {"player": "p1"})
    assert out.speaker_id == "p1"


@ruling("R_politics/rules-reference/2.2")
def test_politics_primary_draws_two_action_cards(registry: StaticDataRegistry) -> None:
    state = _sc_state(3)
    state.decks.action_card_deck = ["a1", "a2", "a3"]
    out = strategic_action.play_strategy_card(state, registry, "p1", 3)
    out = strategic_action.submit_primary_step(out, registry, "p1", {"player": "p3"})
    assert out.players["p1"].private.action_cards == ["a1", "a2"]
    assert out.decks.action_card_deck == ["a3"]


@ruling("R_politics/rules-reference/2.3")
def test_politics_places_the_viewed_agenda_cards_on_top_or_bottom(
    registry: StaticDataRegistry,
) -> None:
    out = _politics_ready(registry)
    peek = out.decks.agenda_deck[:2]
    assert peek == ["mutiny", "conventions"]
    rest = out.decks.agenda_deck[2:]
    # One on the top, one on the bottom.
    out = strategic_action.submit_primary_step(
        out, registry, "p1", {"top": [peek[0]], "bottom": [peek[1]]}
    )
    assert out.decks.agenda_deck == [peek[0], *rest, peek[1]]
    # Both on the same side: any order.
    state = _politics_ready(registry)
    state = strategic_action.submit_primary_step(
        state, registry, "p1", {"top": [peek[1], peek[0]], "bottom": []}
    )
    assert state.decks.agenda_deck[:2] == [peek[1], peek[0]]


@ruling("R_politics/rules-reference/3")
def test_politics_secondary_draws_two_for_a_strategy_token(
    registry: StaticDataRegistry,
) -> None:
    out = _politics_ready(registry)
    peek = out.decks.agenda_deck[:2]
    out = strategic_action.submit_primary_step(
        out, registry, "p1", {"top": peek, "bottom": []}
    )
    assert out.pending_window is not None and out.pending_window.queue == ["p2", "p3"]
    before = out.players["p2"].strategic_cc
    out = strategic_action.resolve_secondary(out, registry, "p2", execute=True)
    assert out.players["p2"].private.action_cards == ["a3", "a4"]
    assert out.players["p2"].strategic_cc == before - 1  # one strategy token
    out = strategic_action.resolve_secondary(out, registry, "p3", execute=False)
    assert out.players["p3"].private.action_cards == []


@ruling("R_politics/notes/1")
def test_a_short_action_card_deck_is_reshuffled_mid_deal(
    registry: StaticDataRegistry,
) -> None:
    out = _politics_ready(registry)
    peek = out.decks.agenda_deck[:2]
    out = strategic_action.submit_primary_step(
        out, registry, "p1", {"top": peek, "bottom": []}
    )
    # Only one card left in the deck: p2 draws it, the discard is shuffled for the second card.
    out.decks.action_card_deck = ["x1"]
    out.decks.action_card_discard = ["x2", "x3", "x4"]
    p2_before = len(out.players["p2"].private.action_cards)
    out = strategic_action.resolve_secondary(out, registry, "p2", execute=True)
    out = strategic_action.resolve_secondary(out, registry, "p3", execute=True)
    p2_drawn = out.players["p2"].private.action_cards[p2_before:]
    p3_drawn = out.players["p3"].private.action_cards
    assert len(p2_drawn) == 2
    assert len(p3_drawn) == 2
    assert len([*p2_drawn, *p3_drawn]) == len(set([*p2_drawn, *p3_drawn])) == 4
    assert out.decks.action_card_discard == []  # the discard became the new deck


@ruling("R_politics/notes/2")
def test_politics_keeps_the_agenda_peek_private(registry: StaticDataRegistry) -> None:
    out = _politics_ready(registry)
    peek = out.decks.agenda_deck[:2]
    own = strategic_action.step_options(out, registry, "p1")
    assert own is not None and own["options"]["cards"] == peek
    assert own["options"]["drawn"] == ["a1", "a2"]
    assert strategic_action.step_options(out, registry, "p2") is None
    assert out.players["p1"].private.agenda_peek == []  # remembered only after placement
    placed = strategic_action.submit_primary_step(
        out, registry, "p1", {"top": [peek[0]], "bottom": [peek[1]]}
    )
    assert placed.players["p1"].private.agenda_peek == [peek[0]]
    assert placed.players["p1"].private.agenda_peek_bottom == [peek[1]]
    assert placed.players["p2"].private.agenda_peek == []


@ruling("R_politics/notes/3")
def test_the_speaker_token_cannot_be_traded(registry: StaticDataRegistry) -> None:
    state = tx_state()
    state.speaker_id = "p3"
    # The speaker token is not part of the transaction model at all.
    assert not any("speaker" in field.name for field in dataclasses.fields(TransactionSide))
    out = transaction.resolve_transaction(
        state,
        tx_grid(),
        "p2",
        give=TransactionSide(trade_goods=2, commodities=1, promissory_note="red_ceasefire"),
        receive=TransactionSide(relic_fragments=("crf1",)),
    )
    assert out.speaker_id == "p3"  # everything tradable moved; the token did not


@ruling("R_politics/notes/4")
def test_politics_works_before_the_custodians_token_is_removed(
    registry: StaticDataRegistry,
) -> None:
    state = _sc_state(3)
    state.custodians_removed = False
    state.decks.agenda_deck = ["mutiny", "conventions", "disarmament"]
    state.decks.agenda_deck_seeded = True
    out = strategic_action.play_strategy_card(state, registry, "p1", 3)
    out = strategic_action.submit_primary_step(out, registry, "p1", {"player": "p3"})
    peek = out.decks.agenda_deck[:2]
    out = strategic_action.submit_primary_step(
        out, registry, "p1", {"top": [peek[1]], "bottom": [peek[0]]}
    )
    assert out.decks.agenda_deck[0] == peek[1]
    assert out.decks.agenda_deck[-1] == peek[0]


# ==================================================================== Speaker


@ruling("R_speaker/rules-reference/1")
def test_speaker_is_the_first_to_choose_a_strategy_card(
    registry: StaticDataRegistry,
) -> None:
    state = _strategy_state(speaker="p2")
    assert strategy_phase.next_strategy_picker(state) == "p2"
    out = strategy_phase.reset_strategy_cards(state)
    assert out.active_player_id == "p2"


@ruling("R_speaker/rules-reference/2")
def test_speaker_reveals_votes_last_and_breaks_ties(registry: StaticDataRegistry) -> None:
    state = _state(registry, [DIRECTIVE])
    with pytest.raises(ValueError, match="speaker"):
        agenda_phase.reveal_agenda(state, registry, "p3")
    out = _reveal(state, registry)
    assert out.agenda is not None and out.agenda.vote_order[-1] == "p2"
    out = _abstain_all(out, registry)
    assert out.agenda is not None and out.agenda.step is AgendaStep.TIEBREAK
    with pytest.raises(ValueError, match="speaker"):
        agenda_phase.decide_tie(out, registry, "p1", "for")


@ruling("R_speaker/rules-reference/3")
def test_speaker_prepares_the_objectives_during_setup(
    registry: StaticDataRegistry,
) -> None:
    state = GameState(
        phase=Phase.STRATEGY,
        seating_order=["p1", "p2", "p3"],
        speaker_id="p2",
        players={pid: PlayerState(player_id=pid) for pid in ("p1", "p2", "p3")},
        setup=SetupState(stage=SetupStage.OBJECTIVES),
    )
    state = objectives.setup_objectives(state, registry, random.Random(7), interactive=True)
    assert state.objectives.revealed == []
    with pytest.raises(ValueError, match="Only the speaker"):
        game_setup.reveal_objectives(state, "p1")
    out = game_setup.reveal_objectives(state, "p2")
    assert out.setup is None
    assert len(out.objectives.revealed) == objectives.REVEALED_AT_SETUP


@ruling("R_speaker/rules-reference/4")
def test_the_status_phase_reveals_a_public_objective(
    registry: StaticDataRegistry,
) -> None:
    out = _enter_status(_status_state(registry))
    before = len(out.objectives.revealed)
    while out.status is not None and out.status.step is StatusStep.SCORE_OBJECTIVES:
        out = status_phase.finish_scoring(out, registry, out.active_player_id)
    assert len(out.objectives.revealed) == before  # face down until the speaker acts
    assert out.speaker_id is not None
    with pytest.raises(ValueError, match="Only the speaker"):
        status_phase.reveal(out, registry, next(p for p in out.players if p != out.speaker_id))
    out = status_phase.reveal(out, registry, out.speaker_id)
    assert len(out.objectives.revealed) == before + 1
    assert objectives.objective_stage(registry, out.objectives.revealed[-1]) == 1


@ruling("R_speaker/rules-reference/6")
def test_politics_cannot_pick_the_current_speaker(registry: StaticDataRegistry) -> None:
    state = _sc_state(3)
    state.decks.action_card_deck = ["a1", "a2"]
    out = strategic_action.play_strategy_card(state, registry, "p1", 3)
    with pytest.raises(ValueError, match="already has the speaker"):
        strategic_action.submit_primary_step(out, registry, "p1", {"player": "p2"})
    assert out.speaker_id == "p2"


@ruling("R_speaker/rules-reference/7")
def test_eliminated_speaker_passes_the_token_to_the_next_seat(
    registry: StaticDataRegistry,
) -> None:
    state = _strategy_state(speaker="p2")
    elimination.eliminate(state, registry, "p2")
    assert "p2" not in state.players
    assert state.speaker_id == "p3"  # the player to the speaker's left


@ruling("R_speaker/notes/1")
def test_speaker_has_the_first_timing_window_in_strategy_and_agenda(
    registry: StaticDataRegistry,
) -> None:
    state = _strategy_state(speaker="p2")
    assert triggers.resolution_order(state) == ["p2", "p3", "p1"]
    state.phase = Phase.AGENDA
    assert triggers.resolution_order(state) == ["p2", "p3", "p1"]


def _strategy_state(*, speaker: str) -> GameState:
    return GameState(
        phase=Phase.STRATEGY,
        seating_order=["p1", "p2", "p3"],
        speaker_id=speaker,
        active_player_id=speaker,
        players={pid: PlayerState(player_id=pid, color=pid) for pid in ("p1", "p2", "p3")},
    )
