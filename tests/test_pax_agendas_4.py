"""PAX (Absol) agenda batch 4 (T-0126): the heavy cards, through the real agenda path.

Official-id cards (Anti-Intellectual Revolution, Homeland Defense Act, Rearmament Agreement) run
one ``PaxCardCase`` each (R67 §67.8 point 6: the same setup, vote and resolution once in an official
game and once in a PAX game). The Absol-only cards have no official namesake to pair with, so they
are proven through the same ``core`` functions the server and the bot call. M6 (Emergency Session)
and the "skip to Ready Planets" of Pax Magnifica are tested on the real phase.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest

from src.core import (
    agenda_phase,
    board_graph,
    command_tokens,
    economy,
    exploration,
    promissory_notes,
    rules_hooks,
    technology,
    triggers,
    unit_ops,
    variants,
)
from src.core.game_events import Duration, GameEvent, Moment
from src.core.game_state import (
    ActiveEffect,
    AgendaStep,
    ControlType,
    GameState,
    Phase,
    PlayerState,
    SystemState,
)
from src.core.hooks import agendas_pax_4
from src.core.hooks.card_helpers import system_of_planet
from src.core.registry import StaticDataRegistry
from tests.pax_kit import PaxCardCase, PaxRun, bound_registry, run_pax_case
from tests.test_exploration import _choice_card_id, draw_by_hand
from tests.test_pax_agendas_0 import (
    _against_owners,
    _against_votes,
    _agenda_state,
    _answer_all_single,
    _by_planet,
    _for_votes,
    _planet_of,
    _resolve,
    _three_planets,
)
from tests.test_pax_ruling_coverage import pax_ruling

# The batch's card ids.
REVOLUTION = "revolution"
AFFIRMATION = "absol_affirmation"
SPENDING = "absol_spending"
HYPERLANE = "absol_hyperlane"
PAX = "absol_pax"
SITES = "absol_sites"
LIMITS = "absol_limits"
DEFENSE = "defense_act"
REARMAMENT = "rearmament"


# --- Scenario helpers -------------------------------------------------------------------------


def _case(
    component_key: str,
    *,
    setup: Callable[[GameState, StaticDataRegistry], GameState],
    act: Callable[[Any], GameState],
    expect_official: Callable[[PaxRun], None],
    expect_pax: Callable[[PaxRun], None],
    outcome: Callable[[PaxRun], Any],
    partial: bool = False,
) -> PaxCardCase:
    return PaxCardCase(
        component_key=component_key,
        setup=setup,
        act=act,
        expect_official=expect_official,
        expect_pax=expect_pax,
        outcome=outcome,
        label="agenda:confirm",
        mechanisms=("windows-offers",),
        partial=partial,
    )


def _setup_card(card: str) -> Callable[[GameState, StaticDataRegistry], GameState]:
    def setup(state: GameState, registry: StaticDataRegistry) -> GameState:
        return _agenda_state(registry, card=card, owners=_by_planet(_three_planets(registry)))

    return setup


def _mecatol_system_id(registry: StaticDataRegistry) -> str:
    for system_id, tile in registry.systems.items():
        for planet in tile.planets:
            definition = registry.planets.get(planet)
            name = definition.name if definition is not None else None
            if (name or "").strip().lower() == "mecatol rex":
                return system_id
    raise AssertionError("no Mecatol Rex tile")


def _add_mecatol(state: GameState, registry: StaticDataRegistry, owner: str) -> None:
    system_id = _mecatol_system_id(registry)
    state.systems["112"] = SystemState(
        position="112", system_id=system_id, planet_owners={"mr": owner}
    )


def _techs_by_prerequisites(registry: StaticDataRegistry) -> dict[int, str]:
    """One generic technology id per printed prerequisite count (1 and 2)."""
    found: dict[int, str] = {}
    for tech_id, tech in sorted(registry.technologies.items()):
        if tech.faction:
            continue
        count = sum(technology.prerequisites(tech).values())
        if count in (1, 2) and count not in found:
            found[count] = tech_id
    return found


def _empty_system_id(registry: StaticDataRegistry) -> str:
    for system_id, tile in registry.systems.items():
        if not tile.planets and not tile.anomalies:
            return system_id
    raise AssertionError("no empty system tile")


def _resolve_current(state: GameState, registry: StaticDataRegistry) -> GameState:
    """Vote "for" with every player's strongest ready planet (abstain when none), then resolve."""
    for pid in agenda_phase.vote_order(state):
        ready = [
            row for row in agenda_phase.voting_planets(state, registry, pid)
            if not row["exhausted"] and int(row["influence"]) > 0
        ]
        if not ready:
            state = agenda_phase.abstain(state, registry, pid)
            continue
        best = max(ready, key=lambda row: int(row["influence"]))
        state = agenda_phase.cast_vote(state, registry, pid, "for", [str(best["planet"])])
    assert state.agenda is not None
    if state.agenda.step is AgendaStep.TIEBREAK:  # nobody had a ready planet: the speaker picks
        state = agenda_phase.decide_tie(state, registry, "p2", "for")
    state = agenda_phase.confirm_outcome(state, registry, "p2")
    return _answer_all_single(state, registry)


def _play_agendas(
    state: GameState, registry: StaticDataRegistry, count: int
) -> GameState:
    """Resolve ``count`` agendas from the current state (an Emergency Session reveal is skipped)."""
    for index in range(count):
        assert state.agenda is not None
        if state.agenda.step is AgendaStep.REVEAL:
            state = agenda_phase.reveal_agenda(state, registry, "p2")
        assert state.agenda is not None
        assert state.agenda.agenda_number == index + 1
        state = _resolve_current(state, registry)
        state = _answer_all_single(
            agenda_phase.continue_agenda(state, registry, "p2"), registry
        )
    return state


# =========================================================================================
# M6: Emergency Session
# =========================================================================================


def test_emergency_session_is_not_voted_and_adds_one_agenda(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _agenda_state(
        pax_registry, card="absol_emergency1", owners=_by_planet(_three_planets(pax_registry))
    )
    state.decks.agenda_deck = [
        "absol_emergency1", "economic_equality", "plowshares", "mutiny",
    ]
    with bound_registry(pax_registry):
        state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        assert state.agenda is not None
        # the session is not an agenda: the next card is already open for voting
        assert state.agenda.agenda_id == "economic_equality"
        assert state.agenda.step is AgendaStep.VOTE
        assert agenda_phase.agendas_this_phase(state) == 3
        # it sits in the common play area (an effect of the phase), not in a vote
        assert any(e.key == agenda_phase.EMERGENCY_SESSION_KEY for e in state.active_effects)
        assert state.agenda.history[-1] == {
            "number": 1, "agenda": "absol_emergency1", "emergency": True,
        }
        state = _play_agendas(state, pax_registry, 3)
        assert state.agenda is not None
        assert state.agenda.step is AgendaStep.COMPLETE
        assert "absol_emergency1" in state.decks.agenda_discard
        assert not any(
            e.key == agenda_phase.EMERGENCY_SESSION_KEY for e in state.active_effects
        )
        # Ready Planets happened: every voted planet is ready again
        assert all(not p.exhausted_planets for p in state.players.values())


def test_two_emergency_sessions_stack_one_agenda_each(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _agenda_state(
        pax_registry, card="absol_emergency1", owners=_by_planet(_three_planets(pax_registry))
    )
    state.decks.agenda_deck = [
        "absol_emergency1", "absol_emergency2", "economic_equality", "plowshares",
        "mutiny", "conscription", "conventions",
    ]
    with bound_registry(pax_registry):
        state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        assert agenda_phase.agendas_this_phase(state) == 4
        state = _play_agendas(state, pax_registry, 4)
        assert state.agenda is not None
        assert state.agenda.step is AgendaStep.COMPLETE
        assert {"absol_emergency1", "absol_emergency2"} <= set(state.decks.agenda_discard)


def test_emergency_session_components_are_coded(pax_registry: StaticDataRegistry) -> None:
    with bound_registry(pax_registry):
        for card in agendas_pax_4._EMERGENCIES:  # noqa: SLF001 (the batch's declared ids)
            assert variants.pax_component_status(
                pax_registry, f"agendas:{card}"
            ) == variants.PAX_STATUS_CODED


# =========================================================================================
# M6b: Covert Legislation (T-0191) - the official hidden draw plus the Emergency Session clause
# =========================================================================================


def _covert_state(
    registry: StaticDataRegistry,
    deck: list[str],
    *,
    owners: dict[str, str] | None = None,
) -> GameState:
    """Three players, speaker p2, the given agenda deck on top, Covert Legislation about to open."""
    state = _agenda_state(
        registry,
        card=agenda_phase.COVERT_LEGISLATION,
        owners=owners if owners is not None else _by_planet(_three_planets(registry)),
    )
    state.decks.agenda_deck = list(deck)
    return state


def _session_cards(state: GameState) -> list[str]:
    return [
        str(effect.data.get("card") or "")
        for effect in state.active_effects
        if effect.key == agenda_phase.EMERGENCY_SESSION_KEY
    ]


def test_covert_hides_an_emergency_session_and_draws_the_next_card(
    pax_registry: StaticDataRegistry,
) -> None:
    """The PAX clause: a hidden Emergency Session is played as normal, then the draw goes on."""
    state = _covert_state(
        pax_registry, ["covert", "absol_emergency1", "revolution", "mutiny"]
    )
    with bound_registry(pax_registry):
        state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
    assert state.agenda is not None
    assert state.agenda.agenda_id == "covert"
    assert state.agenda.covert_card == "revolution"  # the next card, still hidden
    assert state.agenda.kind == "for_against"  # the hidden card's outcomes
    assert state.agenda.outcomes == ["for", "against"]
    assert _session_cards(state) == ["absol_emergency1"]
    assert agenda_phase.agendas_this_phase(state) == 3  # the session grants one more agenda
    assert {
        "number": 1, "agenda": "absol_emergency1", "emergency": True,
    } in state.agenda.history


def test_covert_hidden_chain_stacks_two_emergency_sessions(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _covert_state(
        pax_registry,
        ["covert", "absol_emergency1", "absol_emergency2", "revolution", "mutiny"],
    )
    with bound_registry(pax_registry):
        state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
    assert state.agenda is not None
    assert state.agenda.covert_card == "revolution"
    assert _session_cards(state) == ["absol_emergency1", "absol_emergency2"]
    assert agenda_phase.agendas_this_phase(state) == 4


def test_covert_votes_on_the_hidden_card_and_the_phase_finishes(
    pax_registry: StaticDataRegistry,
) -> None:
    """No stall: the hidden outcomes are voted on, the hidden card resolves, the phase ends."""
    state = _covert_state(
        pax_registry,
        ["covert", "absol_emergency1", "conscription", "regulations", "shared_research"],
    )
    with bound_registry(pax_registry):
        state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        state = _play_agendas(state, pax_registry, 3)
    assert state.agenda is not None
    assert state.agenda.step is AgendaStep.COMPLETE
    assert state.decks.agenda_laws.get("conscription") == "for"  # the HIDDEN card resolved
    assert "absol_emergency1" in state.decks.agenda_discard
    assert "covert" in state.decks.agenda_discard
    assert not _session_cards(state)


def test_executive_order_hidden_draw_discards_the_emergency_session(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _covert_state(pax_registry, ["covert", "absol_emergency1", "revolution"])
    state.agenda = None
    state.phase = Phase.ACTION
    work = state.clone()
    with bound_registry(pax_registry):
        work = agenda_phase.open_executive_agenda(work, pax_registry, "p2")
    assert work.agenda is not None
    assert work.agenda.agenda_id == "covert"
    assert work.agenda.covert_card == "revolution"  # the speaker drew again, still hidden
    assert "absol_emergency1" in work.decks.agenda_discard
    assert _session_cards(work) == []


def test_executive_order_bottom_draw_hides_the_bottom_card(
    pax_registry: StaticDataRegistry,
) -> None:
    """pok.json notes: a bottom-drawn Covert hides the bottom card too (replacements as well)."""
    state = _covert_state(
        pax_registry, ["mutiny", "absol_emergency1", "covert"]
    )
    state.agenda = None
    state.phase = Phase.ACTION
    work = state.clone()
    with bound_registry(pax_registry):
        work = agenda_phase.open_executive_agenda(work, pax_registry, "p2", bottom=True)
    assert work.agenda is not None
    assert work.agenda.agenda_id == "covert"  # drawn from the bottom
    # The bottom card was an Emergency Session: discarded (Executive Order grants nothing) and
    # the next hidden draw is again the bottom of the deck.
    assert "absol_emergency1" in work.decks.agenda_discard
    assert work.agenda.covert_card == "mutiny"
    assert _session_cards(work) == []


def test_veto_keeps_the_hidden_emergency_session(
    pax_registry: StaticDataRegistry,
) -> None:
    """Decision 5: the session was already played, so a Veto of the hidden pair leaves it alone."""
    state = _covert_state(
        pax_registry, ["covert", "absol_emergency1", "revolution", "mutiny"]
    )
    with bound_registry(pax_registry):
        state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        state = agenda_phase.veto_agenda(state, pax_registry)
    assert state.agenda is not None
    assert state.agenda.agenda_id == "mutiny"  # the vetoed pair is gone, the next card opened
    assert {"covert", "revolution"} <= set(state.decks.agenda_discard)
    assert _session_cards(state) == ["absol_emergency1"]


def test_pax_magnifica_against_keeps_the_emergency_session_for_the_next_phase(
    pax_registry: StaticDataRegistry,
) -> None:
    """Absol FAQ 8: the skipped Timing window leaves the session in the common play area."""
    state = _covert_state(
        pax_registry,
        ["absol_emergency1", PAX, "revolution"],
        owners=_against_owners(pax_registry),
    )
    with bound_registry(pax_registry):
        state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        # Pax Magnifica, Bellum Gloriosum Against: the phase jumps to Ready Planets.
        for pid, outcome, planets in _against_votes(state):
            state = agenda_phase.cast_vote(state, pax_registry, pid, outcome, planets)
        state = _answer_all_single(
            agenda_phase.confirm_outcome(state, pax_registry, "p2"), pax_registry
        )
        state = _answer_all_single(
            agenda_phase.continue_agenda(state, pax_registry, "p2"), pax_registry
        )
    assert state.agenda is not None
    assert state.agenda.step is AgendaStep.COMPLETE  # the extra agenda is skipped
    assert _session_cards(state) == ["absol_emergency1"]
    assert "absol_emergency1" not in state.decks.agenda_discard
    # ... and it survives the end of the phase (the effect outlives ``Duration.PHASE``).
    with bound_registry(pax_registry):
        state = agenda_phase.finish_agenda(state, pax_registry)
    assert state.phase is Phase.STRATEGY and state.round_number == 4
    assert _session_cards(state) == ["absol_emergency1"]


def test_a_kept_emergency_session_grants_its_agenda_next_phase(
    pax_registry: StaticDataRegistry,
) -> None:
    kept = ActiveEffect(
        id="fx1",
        key=agenda_phase.EMERGENCY_SESSION_KEY,
        scope=Duration.WHILE_IN_PLAY.value,
        data={"card": "absol_emergency1", "granted": False},
    )
    state = _covert_state(
        pax_registry, ["regulations", "conscription", "shared_research"]
    )
    state.active_effects = [kept]
    assert agenda_phase.agendas_this_phase(state) == 3
    with bound_registry(pax_registry):
        state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        state = _play_agendas(state, pax_registry, 3)
    assert state.agenda is not None
    assert state.agenda.step is AgendaStep.COMPLETE
    assert _session_cards(state) == []  # discarded after its agenda resolved
    assert "absol_emergency1" in state.decks.agenda_discard


# =========================================================================================
# Anti-Intellectual Revolution
# =========================================================================================


def test_anti_intellectual_revolution_for_returns_the_most_prerequisite_technology(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    techs = _techs_by_prerequisites(pax_registry)
    rich, poor = techs[2], techs[1]

    def setup(state: GameState, reg: StaticDataRegistry) -> GameState:
        out = _agenda_state(reg, card=REVOLUTION, owners=_by_planet(_three_planets(reg)))
        out.players["p1"].technologies = [rich, poor]
        out.players["p3"].technologies = [poor]
        return out

    def expect_official(run: PaxRun) -> None:
        assert set(run.after.players["p1"].technologies) == {rich, poor}
        assert run.after.players["p3"].technologies == [poor]

    def expect_pax(run: PaxRun) -> None:
        # the technology with the most prerequisites goes back to the deck
        assert run.after.players["p1"].technologies == [poor]
        assert run.after.players["p3"].technologies == []

    run_pax_case(
        _case(
            "agendas:revolution",
            setup=setup,
            act=_resolve(_for_votes, _answer_all_single),
            expect_official=expect_official,
            expect_pax=expect_pax,
            outcome=lambda run: len(run.after.players["p1"].technologies),
        ),
        official=registry,
        pax=pax_registry,
    )


def test_anti_intellectual_revolution_against_destroys_units_worth_six(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    from tests.test_pax_agendas_0 import _against_owners

    def setup(state: GameState, reg: StaticDataRegistry) -> GameState:
        out = _agenda_state(reg, card=REVOLUTION, owners=_against_owners(reg))
        system = out.systems["101"]
        planet = _planet_of(out, "p2")
        unit_ops.place_units(out, system, planet, "p2", "dreadnought", 1)
        unit_ops.place_units(out, system, planet, "p2", "cruiser", 2)
        return out

    def cost(run: PaxRun) -> float:
        system = run.after.systems["101"]
        planet = _planet_of(run.after, "p2")
        units = system.planet_units.get(planet, {}).get("p2", {})
        return (
            units.get("dreadnought", 0) * 4
            + units.get("cruiser", 0) * 2
            + units.get("infantry", 0) * 1
        )

    def expect_official(run: PaxRun) -> None:
        assert cost(run) == 8  # official schedules the losses for the next strategy phase

    def expect_pax(run: PaxRun) -> None:
        assert cost(run) <= 2  # at least 6 resources of units are gone

    run_pax_case(
        _case(
            "agendas:revolution",
            setup=setup,
            act=_resolve(_against_votes, _answer_all_single),
            expect_official=expect_official,
            expect_pax=expect_pax,
            outcome=cost,
        ),
        official=registry,
        pax=pax_registry,
    )


@pax_ruling("C_agendas/anti-intellectual-revolution/4")
def test_pax_x89_anti_intellectual_revolution_does_not_repick(
    pax_registry: StaticDataRegistry,
) -> None:
    """X-89 replaces the destruction (user 2026-12-08): no re-pick to reach 6.

    The player picks units worth 6; the card keeps half of those the destruction covers, and the
    Activity note states the units and the value that really left the board.
    """
    from src.core import offers, state_grid

    state = _agenda_state(
        pax_registry, card="revolution", owners=_by_planet(_three_planets(pax_registry))
    )
    planet = _planet_of(state, "p2")
    system = state.systems["101"]
    for _ in range(3):
        unit_ops.place_units(state, system, planet, "p2", "mech", 1)
    state.players["p2"].technologies = ["x89c4"]
    picks = [f"101|{planet}|mech|{index}" for index in range(3)]
    with bound_registry(pax_registry):
        agendas_pax_4._destroy_to_worth_six(state, "p2", {"params": {"units": picks}})
        assert state.pending_destruction is not None
        offer = next(o for o in state.pending_offers if "X-89" in o.label)
        (form,) = offers.offer_view(state, pax_registry, offer)["inputs"]
        assert (form["min"], form["max"]) == (2, 2)  # ceil(3 / 2) of the chosen units survive
        keep = [option["value"] for option in form["options"]][:2]
        grid = state_grid.grid_from_state(state, pax_registry)
        after = offers.accept(state, grid, pax_registry, "p2", offer.id, {"survivors": keep})
    assert after.systems["101"].planet_units[planet]["p2"] == {"mech": 2}
    note = after.ability_notes[-1]
    assert note["component"] == "agendas:revolution"
    assert note["detail"] == "destroys 1 unit(s) worth 2 resources"  # not "at least 6"
    assert note["lost"] == {"mech": 1}


# =========================================================================================
# Affirmation of Divine Right
# =========================================================================================


@pax_ruling("C_agendas/affirmation-of-divine-right/2")
def test_affirmation_against_keeps_the_law_with_the_custodians_token(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    def setup(state: GameState, reg: StaticDataRegistry) -> GameState:
        from tests.test_pax_agendas_0 import _against_owners

        out = _agenda_state(reg, card=AFFIRMATION, owners=_against_owners(reg))
        if reg.content_set == variants.PAX:
            _add_mecatol(out, reg, "p1")
        out.custodians_removed = True
        out.objectives.scored["custodians"] = ["p3"]
        out.players["p3"].victory_points = 1
        return out

    def expect_official(run: PaxRun) -> None:
        assert AFFIRMATION not in run.after.decks.agenda_laws
        assert run.after.players["p3"].victory_points == 1

    def expect_pax(run: PaxRun) -> None:
        assert run.after.decks.agenda_laws.get(AFFIRMATION) == "against"
        assert run.after.custodians_removed is True  # the card holds the Custodians token
        assert run.after.players["p3"].victory_points == 0  # the Custodians holder loses 1

    run_pax_case(
        _case(
            "agendas:absol_affirmation",
            setup=setup,
            act=_resolve(_against_votes, _answer_all_single),
            expect_official=expect_official,
            expect_pax=expect_pax,
            outcome=lambda run: run.after.players["p3"].victory_points,
        ),
        official=registry,
        pax=pax_registry,
    )


@pax_ruling("C_agendas/affirmation-of-divine-right/5")
def test_affirmation_notes_at_the_end_of_the_strategy_phase(
    pax_registry: StaticDataRegistry,
) -> None:
    """Affirmation 5: at the end of EACH strategy phase every other player gives 1
    promissory note from their hand to the Mecatol Rex controller, if able."""
    state = _agenda_state(
        pax_registry, card=AFFIRMATION, owners=_by_planet(_three_planets(pax_registry))
    )
    _add_mecatol(state, pax_registry, "p1")
    state.decks.agenda_laws[AFFIRMATION] = "for"
    state.agenda = None  # the real end of the strategy phase: no agenda state at all
    state.phase = Phase.STRATEGY
    state.players["p1"].private.promissory_notes = ["grn_an"]  # the controller keeps their own
    state.players["p2"].private.promissory_notes = ["blu_an"]
    with bound_registry(pax_registry):
        triggers.fire(state, GameEvent.PHASE, Moment.END, ctx={"phase": "strategy"})
        state = _answer_all_single(state, pax_registry)
    # p2 gave its only note; p3 had none and was skipped ("if able"); p1 kept its own.
    assert state.players["p1"].private.promissory_notes == ["grn_an", "blu_an"]
    assert state.players["p2"].private.promissory_notes == []
    # The next strategy phase asks again.
    state.players["p3"].private.promissory_notes = ["red_an"]
    with bound_registry(pax_registry):
        triggers.fire(state, GameEvent.PHASE, Moment.END, ctx={"phase": "strategy"})
        state = _answer_all_single(state, pax_registry)
    assert state.players["p1"].private.promissory_notes == ["grn_an", "blu_an", "red_an"]
    assert state.players["p3"].private.promissory_notes == []


@pax_ruling("C_agendas/affirmation-of-divine-right/3")
def test_affirmation_discarded_gives_mecatol_its_token_and_a_point(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _agenda_state(
        pax_registry, card=AFFIRMATION, owners=_by_planet(_three_planets(pax_registry))
    )
    _add_mecatol(state, pax_registry, "p1")
    state.decks.agenda_laws[AFFIRMATION] = "against"
    state.custodians_removed = True
    with bound_registry(pax_registry):
        agenda_phase.remove_law(state, AFFIRMATION)
    assert state.custodians_removed is False
    assert state.players["p1"].victory_points == 1
    # The Custodians point is never scored twice: the law is gone, a second discard is
    # refused and no second point is awarded.
    with bound_registry(pax_registry), pytest.raises(ValueError):
        agenda_phase.remove_law(state, AFFIRMATION)
    assert state.players["p1"].victory_points == 1


@pax_ruling("C_agendas/affirmation-of-divine-right/1")
def test_affirmation_against_imperial_primary_still_draws_a_secret(
    pax_registry: StaticDataRegistry,
) -> None:
    """Affirmation 1: with the Against outcome in play, the Imperial primary still draws a
    secret objective for a player who controls Mecatol Rex (the victory point is blocked)."""
    from src.core import strategic_action
    from src.core.map_string import mecatol_system_id

    system_id = mecatol_system_id(pax_registry)
    mecatol = str(pax_registry.systems[system_id].planets[0])

    def imperial(blocked: bool) -> tuple[GameState, dict[str, Any]]:
        state = GameState(
            phase=Phase.ACTION,
            active_player_id="p1",
            speaker_id="p2",
            seating_order=["p1", "p2", "p3"],
            custodians_removed=True,
            systems={
                "000": SystemState(
                    position="000", system_id=system_id, planet_owners={mecatol: "p1"}
                )
            },
            players={
                "p1": PlayerState(player_id="p1", color="red", strategy_cards=[8]),
                "p2": PlayerState(player_id="p2", color="green"),
                "p3": PlayerState(player_id="p3", color="blue"),
            },
        )
        state.decks.secret_objective_deck = ["s1", "s2"]
        if blocked:
            state.decks.agenda_laws[AFFIRMATION] = "against"
        state = strategic_action.play_strategy_card(state, pax_registry, "p1", 8)
        step_options = strategic_action.step_options(state, pax_registry, "p1")
        assert step_options is not None
        state = strategic_action.submit_primary_step(
            state, pax_registry, "p1", {"objective": None}
        )
        return state, step_options["options"]

    with bound_registry(pax_registry):
        plain, plain_options = imperial(blocked=False)
        blocked, blocked_options = imperial(blocked=True)

    # Without the law the Mecatol Rex controller gains the point and draws nothing.
    assert plain_options["will_draw"] is False and plain_options["mecatolVPBlocked"] is False
    assert plain.players["p1"].victory_points == 1
    assert plain.players["p1"].private.secret_objectives == []
    # Under the Against law the point is blocked but the draw still happens.
    assert blocked_options["will_draw"] is True and blocked_options["mecatolVPBlocked"] is True
    assert blocked.players["p1"].victory_points == 0
    assert blocked.players["p1"].private.secret_objectives == ["s1"]


@pax_ruling("C_agendas/affirmation-of-divine-right/4")
def test_affirmation_mecatol_is_legendary_while_the_for_law_is_in_play(
    pax_registry: StaticDataRegistry,
) -> None:
    """Affirmation 4: Mecatol Rex counts as a legendary planet while the law is For."""
    state = _agenda_state(
        pax_registry, card=AFFIRMATION, owners=_by_planet(_three_planets(pax_registry))
    )
    _add_mecatol(state, pax_registry, "p1")
    mecatol = next(iter(state.systems["112"].planet_owners))
    other = _planet_of(state, "p1")
    with bound_registry(pax_registry):
        assert not rules_hooks.permits(
            rules_hooks.POINT_PLANET_LEGENDARY, state, "p1", {"planet": mecatol}
        )
        state.decks.agenda_laws[AFFIRMATION] = "for"
        assert rules_hooks.permits(
            rules_hooks.POINT_PLANET_LEGENDARY, state, "p1", {"planet": mecatol}
        )
        assert not rules_hooks.permits(
            rules_hooks.POINT_PLANET_LEGENDARY, state, "p1", {"planet": other}
        )
        state.decks.agenda_laws[AFFIRMATION] = "against"
        assert not rules_hooks.permits(
            rules_hooks.POINT_PLANET_LEGENDARY, state, "p1", {"planet": mecatol}
        )


# =========================================================================================
# Term Limits
# =========================================================================================


@pax_ruling("C_agendas/term-limits/1", "C_agendas/term-limits/2")
def test_term_limits_locks_each_speaker_until_everyone_has_been(
    pax_registry: StaticDataRegistry,
) -> None:
    """Term Limits 1+2: For - the speaker places 1 control token; every player who takes
    or receives the speaker token places 1; a token holder may not take or receive it;
    when every player has a token on the card, all tokens are removed."""
    from src.core import law_tokens, strategy_phase

    state = _agenda_state(
        pax_registry, card=LIMITS, owners=_by_planet(_three_planets(pax_registry))
    )
    with bound_registry(pax_registry):
        state = _resolve_pax(state, pax_registry)
        # The agenda speaker (p2) placed the first token when the law passed.
        assert state.decks.agenda_laws.get(LIMITS) == "for"
        assert law_tokens.holders(state, LIMITS) == ["p2"]
        # The next speaker places one too, on taking the token.
        strategy_phase.set_speaker(state, "p1")
        assert state.speaker_id == "p1"
        assert law_tokens.holders(state, LIMITS) == ["p1", "p2"]
        # A token holder may not take (or receive) the speaker token again.
        assert rules_hooks.forbidden(rules_hooks.POINT_CANNOT_TAKE_SPEAKER, state, "p2")
        strategy_phase.set_speaker(state, "p2")
        assert state.speaker_id == "p1"
        # The last player places theirs: every player has one, so all tokens are removed.
        strategy_phase.set_speaker(state, "p3")
        assert state.speaker_id == "p3"
        assert law_tokens.holders(state, LIMITS) == []
        assert law_tokens.tokens(state, LIMITS) == {}
        # The cycle restarts: p2 may be speaker again and places a fresh token.
        strategy_phase.set_speaker(state, "p2")
        assert state.speaker_id == "p2"
        assert law_tokens.holders(state, LIMITS) == ["p2"]


@pax_ruling("C_agendas/term-limits/3")
def test_term_limits_against_draws_exhausts_politics_and_moves_notes(
    pax_registry: StaticDataRegistry,
) -> None:
    """Term Limits 3: Against - the top Against voter draws 2 action cards, Politics is
    exhausted, and each Against voter or abstainer gives 1 promissory note to a player
    who voted For, if able."""
    from tests.test_pax_agendas_0 import _against_owners

    state = _agenda_state(
        pax_registry, card=LIMITS, owners=_against_owners(pax_registry)
    )
    state.players["p3"].strategy_cards = [3]  # Politics (initiative 3 in the PAX set), readied
    state.decks.action_card_deck = ["ac1", "ac2", "ac3"]
    state.players["p2"].private.promissory_notes = ["grn_an"]  # top Against voter
    state.players["p3"].private.promissory_notes = ["blu_an"]  # the abstainer
    with bound_registry(pax_registry):
        state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        state = agenda_phase.abstain(state, pax_registry, "p3")
        state = agenda_phase.cast_vote(
            state, pax_registry, "p1", "for", [_planet_of(state, "p1")]
        )
        state = agenda_phase.cast_vote(
            state, pax_registry, "p2", "against", [_planet_of(state, "p2")]
        )
        state = agenda_phase.confirm_outcome(state, pax_registry, "p2")
        state = _answer_all_single(state, pax_registry)
    # An Against law does not stay in play (the generic law rule): it is discarded.
    assert LIMITS not in state.decks.agenda_laws
    assert LIMITS in state.decks.agenda_discard
    # The top Against voter (p2, the strongest planet) drew 2 action cards.
    assert state.players["p2"].private.action_cards == ["ac1", "ac2"]
    # Politics is exhausted.
    assert state.players["p3"].exhausted_strategy_cards == [3]
    # Both the Against voter and the abstainer gave their note to the For voter (p1).
    assert state.players["p2"].private.promissory_notes == []
    assert state.players["p3"].private.promissory_notes == []
    assert sorted(state.players["p1"].private.promissory_notes) == ["blu_an", "grn_an"]


# =========================================================================================
# Discretionary Spending
# =========================================================================================


def _resolve_pax(state: GameState, registry: StaticDataRegistry) -> GameState:
    state = agenda_phase.reveal_agenda(state, registry, "p2")
    for pid in agenda_phase.vote_order(state):
        state = agenda_phase.cast_vote(
            state, registry, pid, "for", [_planet_of(state, pid)]
        )
    return _answer_all_single(agenda_phase.confirm_outcome(state, registry, "p2"), registry)


def test_discretionary_spending_for_gains_by_planets(pax_registry: StaticDataRegistry) -> None:
    state = _agenda_state(
        pax_registry, card=SPENDING, owners=_by_planet(_three_planets(pax_registry))
    )
    state.players["p1"].commodities = 0
    with bound_registry(pax_registry):
        state = _resolve_pax(state, pax_registry)
    for pid in ("p1", "p2", "p3"):
        assert state.players[pid].trade_goods == 1  # one planet each
    # p1 is the top "For" voter (influence 3): commodities replenished
    assert state.players["p1"].commodities == economy.commodity_value(state, "p1")


def test_discretionary_spending_against_halves_everyone_but_the_top_voter(
    pax_registry: StaticDataRegistry,
) -> None:
    from tests.test_pax_agendas_0 import _against_owners

    state = _agenda_state(
        pax_registry, card=SPENDING, owners=_against_owners(pax_registry)
    )
    for pid, goods in (("p1", 4), ("p2", 5), ("p3", 1)):
        state.players[pid].trade_goods = goods
    with bound_registry(pax_registry):
        state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        for pid, outcome in (("p3", "against"), ("p1", "against"), ("p2", "against")):
            state = agenda_phase.cast_vote(
                state, pax_registry, pid, outcome, [_planet_of(state, pid)]
            )
        state = _answer_all_single(
            agenda_phase.confirm_outcome(state, pax_registry, "p2"), pax_registry
        )
    # p2 (influence 3) is the top "Against" voter and keeps its goods
    assert state.players["p2"].trade_goods == 5
    assert state.players["p1"].trade_goods == 2  # loses 2 of 4
    assert state.players["p3"].trade_goods == 0  # loses 1 of 1


# =========================================================================================
# Hyperlane Development Program
# =========================================================================================


def _hyperlane_law(state: GameState) -> None:
    state.decks.agenda_laws[HYPERLANE] = "for"


def test_hyperlane_empty_systems_cost_no_movement_and_can_be_passed(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _agenda_state(pax_registry, card=HYPERLANE, owners={})
    empty = _empty_system_id(pax_registry)
    state.systems["103"] = SystemState(position="103", system_id=empty)
    with bound_registry(pax_registry):
        _hyperlane_law(state)
        route = ["101", "103", "102"]
        assert agendas_pax_4.hyperlane_route_bonus(
            state, "p1", {"route": route}
        ) == 1
        assert agendas_pax_4.hyperlane_pass_foreign(state, "p1", {"position": "103"})
        state.decks.agenda_laws.pop(HYPERLANE)
        assert agendas_pax_4.hyperlane_route_bonus(state, "p1", {"route": route}) == 0
        assert not agendas_pax_4.hyperlane_pass_foreign(state, "p1", {"position": "103"})


def test_hyperlane_for_researches_a_propulsion_technology(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _agenda_state(
        pax_registry, card=HYPERLANE, owners=_by_planet(_three_planets(pax_registry))
    )
    with bound_registry(pax_registry):
        propulsion = agendas_pax_4._propulsion_techs(state, pax_registry, "p1")  # noqa: SLF001
        assert propulsion, "the PAX data has propulsion technologies"
        state = _resolve_pax(state, pax_registry)
    assert any(
        technology.tech_color(pax_registry.technologies[tech]) == "PROPULSION"
        for tech in state.players["p1"].technologies
    )


def test_hyperlane_against_returns_trade_goods_and_places_a_ship(
    pax_registry: StaticDataRegistry,
) -> None:
    from tests.test_pax_agendas_0 import _against_owners

    state = _agenda_state(
        pax_registry, card=HYPERLANE, owners=_against_owners(pax_registry)
    )
    empty = _empty_system_id(pax_registry)
    # p2 (the top "Against" voter) has a ship in an empty, non-anomaly system
    state.systems["103"] = SystemState(
        position="103", system_id=empty, space_units={"p2": {"carrier": 1}}
    )
    for pid in ("p1", "p2", "p3"):
        state.players[pid].trade_goods = 5
    with bound_registry(pax_registry):
        state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        for pid, outcome in (("p3", "against"), ("p1", "against"), ("p2", "against")):
            state = agenda_phase.cast_vote(
                state, pax_registry, pid, outcome, [_planet_of(state, pid)]
            )
        state = _answer_all_single(
            agenda_phase.confirm_outcome(state, pax_registry, "p2"), pax_registry
        )
    for pid in ("p1", "p2", "p3"):
        assert state.players[pid].trade_goods == 2  # 3 returned
    assert state.systems["103"].space_units["p2"].get("cruiser", 0) == 1


# =========================================================================================
# Pax Magnifica, Bellum Gloriosum
# =========================================================================================


@pax_ruling("C_agendas/pax-magnifica-bellum-gloriosum/4")
def test_pax_magnifica_for_gives_the_ceasefire_to_another_player(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _agenda_state(
        pax_registry, card=PAX, owners=_by_planet(_three_planets(pax_registry))
    )
    state.players["p1"].private.promissory_notes = ["p1_cf"]
    state.players["p3"].private.promissory_notes = ["p2_cf"]  # not p3's colour: stays
    with bound_registry(pax_registry):
        state = _resolve_pax(state, pax_registry)
    assert state.players["p1"].private.promissory_notes == []
    assert state.players["p3"].private.promissory_notes == ["p2_cf"]
    assert "p1_cf" in (
        state.players["p2"].private.promissory_notes
        + state.players["p3"].private.promissory_notes
    )
    # the ban covers TRANSACTIONS only (user decision 2026-12-08): outside one, p1 may receive
    # their own colour's Ceasefire; inside a deal the receipt stays forbidden
    with bound_registry(pax_registry):
        assert promissory_notes.can_receive(state, "p1", "p1_cf")
        assert not promissory_notes.can_receive(state, "p1", "p1_cf", transaction=True)


def test_pax_magnifica_against_skips_to_ready_planets(
    pax_registry: StaticDataRegistry,
) -> None:
    from tests.test_pax_agendas_0 import _against_owners, _against_votes

    state = _agenda_state(
        pax_registry, card=PAX, owners=_against_owners(pax_registry)
    )
    state.decks.agenda_deck = [PAX, "economic_equality"]
    with bound_registry(pax_registry):
        state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        for pid, outcome, planets in _against_votes(state):
            state = agenda_phase.cast_vote(state, pax_registry, pid, outcome, planets)
        state = _answer_all_single(
            agenda_phase.confirm_outcome(state, pax_registry, "p2"), pax_registry
        )
        state = _answer_all_single(
            agenda_phase.continue_agenda(state, pax_registry, "p2"), pax_registry
        )
    assert state.agenda is not None
    assert state.agenda.step is AgendaStep.COMPLETE  # the second agenda is skipped
    assert all(not p.exhausted_planets for p in state.players.values())


# =========================================================================================
# Preservation of Historical Sites
# =========================================================================================


def test_preservation_for_pays_per_legendary_and_attachment_planet(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _agenda_state(
        pax_registry, card=SITES, owners=_by_planet(_three_planets(pax_registry))
    )
    legendary = next(
        planet
        for planet, definition in pax_registry.planets.items()
        if definition.legendary_ability_name
    )
    state.systems["113"] = SystemState(
        position="113", system_id="113", planet_owners={legendary: "p1"}
    )
    state.planet_attachments[_planet_of(state, "p1")] = ["dmz"]
    state.players["p1"].trade_goods = 0
    with bound_registry(pax_registry):
        state = _resolve_pax(state, pax_registry)
    assert state.players["p1"].trade_goods == 4  # 2 planets x 2 trade goods


def test_preservation_against_explores_one_system(pax_registry: StaticDataRegistry) -> None:
    from tests.test_pax_agendas_0 import _against_owners, _against_votes

    state = _agenda_state(
        pax_registry, card=SITES, owners=_against_owners(pax_registry)
    )
    with bound_registry(pax_registry):
        # the elected watchers: p2 is the top "Against" voter and controls a planet with a trait
        state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        for pid, outcome, planets in _against_votes(state):
            state = agenda_phase.cast_vote(state, pax_registry, pid, outcome, planets)
        state = _answer_all_single(
            agenda_phase.confirm_outcome(state, pax_registry, "p2"), pax_registry
        )
        # p2 explores the planets they control in the one chosen system, drawing by hand.
        ex = state.exploration
        assert ex is not None and ex.player_id == "p2" and ex.current is None
        assert ex.queue and set(ex.queue) <= set(_owned(state, "p2"))
        assert {system_of_planet(state, p).position for p in ex.queue} == {
            ex.position
        }
        state = exploration.draw(state, pax_registry, ex.queue[0])
        assert state.exploration is not None and ex.queue[0] not in state.exploration.queue


# =========================================================================================
# Homeland Defense Act
# =========================================================================================


def test_homeland_defense_top_for_places_a_pds(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    def pds(run: PaxRun) -> int:
        system = run.after.systems["101"]
        planet = _planet_of(run.after, "p1")
        return system.planet_units.get(planet, {}).get("p1", {}).get("pds", 0)

    def expect_official(run: PaxRun) -> None:
        assert pds(run) == 0

    def expect_pax(run: PaxRun) -> None:
        # the top "For" voter's PDS and the extra PDS the same law offers on that placement
        assert pds(run) == 2

    run_pax_case(
        _case(
            "agendas:defense_act",
            setup=_setup_card(DEFENSE),
            act=_resolve(_for_votes, _answer_all_single),
            expect_official=expect_official,
            expect_pax=expect_pax,
            outcome=pds,
        ),
        official=registry,
        pax=pax_registry,
    )


def test_homeland_defense_against_takes_notes_from_against_voters(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    def setup(state: GameState, reg: StaticDataRegistry) -> GameState:
        from tests.test_pax_agendas_0 import _against_owners

        out = _agenda_state(reg, card=DEFENSE, owners=_against_owners(reg))
        system = out.systems["101"]
        planet = _planet_of(out, "p2")
        unit_ops.place_units(out, system, planet, "p2", "pds", 1)
        out.players["p2"].private.promissory_notes = ["grn_an"]
        return out

    def notes(run: PaxRun) -> int:
        return len(run.after.players["p1"].private.promissory_notes)

    def expect_official(run: PaxRun) -> None:
        assert notes(run) == 0

    def expect_pax(run: PaxRun) -> None:
        assert notes(run) == 1  # the "Against" voter gives a note to a "For" voter

    run_pax_case(
        _case(
            "agendas:defense_act",
            setup=setup,
            act=_resolve(_against_votes, _answer_all_single),
            expect_official=expect_official,
            expect_pax=expect_pax,
            outcome=notes,
        ),
        official=registry,
        pax=pax_registry,
    )


# =========================================================================================
# Rearmament Agreement
# =========================================================================================


@pax_ruling("C_agendas/rearmament-agreement/1", "C_agendas/rearmament-agreement/4")
def test_rearmament_top_for_places_an_extra_mech_and_a_fleet_token(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    def setup(state: GameState, reg: StaticDataRegistry) -> GameState:
        out = _agenda_state(reg, card=REARMAMENT, owners=_by_planet(_three_planets(reg)))
        for pid in ("p1", "p2", "p3"):
            out.players[pid].cc_reinf = 12
        return out

    def mechs(run: PaxRun) -> int:
        system = run.after.systems["101"]
        planet = _planet_of(run.after, "p1")
        return system.planet_units.get(planet, {}).get("p1", {}).get("mech", 0)

    def expect_official(run: PaxRun) -> None:
        assert mechs(run) == 0  # no home planet in this scenario: nothing to place

    def expect_pax(run: PaxRun) -> None:
        assert mechs(run) == 1  # the top "For" voter's additional mech
        before = command_tokens.pool_count(run.before, "p1", "fleet")
        after = command_tokens.pool_count(run.after, "p1", "fleet")
        assert after - before == 1

    run_pax_case(
        _case(
            "agendas:rearmament",
            setup=setup,
            act=_resolve(_for_votes, _answer_all_single),
            expect_official=expect_official,
            expect_pax=expect_pax,
            outcome=mechs,
        ),
        official=registry,
        pax=pax_registry,
    )


@pax_ruling("C_agendas/rearmament-agreement/5")
def test_rearmament_against_top_voter_gains_strategy_tokens(
    pax_registry: StaticDataRegistry,
) -> None:
    from tests.test_pax_agendas_0 import _against_owners, _against_votes

    state = _agenda_state(
        pax_registry, card=REARMAMENT, owners=_against_owners(pax_registry)
    )
    for pid in ("p1", "p2", "p3"):
        state.players[pid].cc_reinf = 12
    # p2 controls three planets without ground forces -> 3 // 2 = 1 strategy token
    for index, planet in enumerate(("extra_a", "extra_b")):
        state.systems[f"20{index}"] = SystemState(
            position=f"20{index}", system_id="1", planet_owners={planet: "p2"}
        )
    before = command_tokens.pool_count(state, "p2", "strategic")
    with bound_registry(pax_registry):
        state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        for pid, outcome, planets in _against_votes(state):
            state = agenda_phase.cast_vote(state, pax_registry, pid, outcome, planets)
        state = _answer_all_single(
            agenda_phase.confirm_outcome(state, pax_registry, "p2"), pax_registry
        )
    assert command_tokens.pool_count(state, "p2", "strategic") == before + 1


def test_edges_of_the_batch_are_coded(pax_registry: StaticDataRegistry) -> None:
    with bound_registry(pax_registry):
        for card in (REVOLUTION, AFFIRMATION, SPENDING, HYPERLANE, PAX, SITES, DEFENSE,
                     REARMAMENT):
            assert variants.pax_component_status(
                pax_registry, f"agendas:{card}"
            ) == variants.PAX_STATUS_CODED


# =========================================================================================
# The follow-up clauses: prerequisite doubling, Imperial Mecatol VP, extra PDS, exploration
# cost, the paid menu, every player's production, the M6 agenda count
# =========================================================================================


def _one_prerequisite_tech(registry: StaticDataRegistry) -> tuple[str, str]:
    for tech_id, tech in sorted(registry.technologies.items()):
        if tech.faction:
            continue
        required = technology.prerequisites(tech)
        if sum(required.values()) == 1:
            return tech_id, next(iter(required))
    raise AssertionError("no generic technology with exactly 1 prerequisite")


def _tech_of_color(registry: StaticDataRegistry, color: str, skip: str) -> str:
    for tech_id, tech in sorted(registry.technologies.items()):
        if tech_id != skip and not tech.faction and technology.tech_color(tech) == color:
            return tech_id
    raise AssertionError(f"no generic {color} technology")


def test_anti_intellectual_revolution_doubles_prerequisites(
    pax_registry: StaticDataRegistry,
) -> None:
    target, color = _one_prerequisite_tech(pax_registry)
    owned = _tech_of_color(pax_registry, color, target)
    second = next(
        tech_id
        for tech_id, tech in sorted(pax_registry.technologies.items())
        if tech_id not in (target, owned)
        and not tech.faction
        and technology.tech_color(tech) == color
    )
    state = _agenda_state(pax_registry, card="x", owners={})
    state.players["p1"].technologies = [owned]
    with bound_registry(pax_registry):
        tech = pax_registry.technologies[target]
        assert technology.missing_prerequisites(state, pax_registry, "p1", tech) == {}
        assert technology.plan_research(state, pax_registry, "p1", target, []) is not None
        state.decks.agenda_laws[REVOLUTION] = "for"
        missing = technology.missing_prerequisites(state, pax_registry, "p1", tech)
        assert dict(missing) == {color: 1}  # 1 printed symbol doubled to 2
        with pytest.raises(ValueError):
            technology.plan_research(state, pax_registry, "p1", target, [])
        # a second technology of the colour makes the doubled requirement
        state.players["p1"].technologies = [owned, second]
        assert technology.missing_prerequisites(state, pax_registry, "p1", tech) == {}
        assert technology.plan_research(state, pax_registry, "p1", target, []) is not None


def test_affirmation_blocks_the_imperial_mecatol_victory_point(
    pax_registry: StaticDataRegistry,
) -> None:
    from src.core import strategic_action

    def imperial() -> GameState:
        return GameState(
            phase=Phase.ACTION,
            active_player_id="p1",
            speaker_id="p2",
            seating_order=["p1", "p2", "p3"],
            systems={
                "000": SystemState(
                    position="000", system_id="18", planet_owners={"mecatolrex": "p1"}
                )
            },
            players={
                "p1": PlayerState(
                    player_id="p1", color="red", strategy_cards=[8]
                ),
                "p2": PlayerState(player_id="p2", color="green"),
                "p3": PlayerState(player_id="p3", color="blue"),
            },
        )

    with bound_registry(pax_registry):
        plain = imperial()
        plain.decks.secret_objective_deck = ["s1", "s2"]
        plain = strategic_action.play_strategy_card(plain, pax_registry, "p1", 8)
        plain = strategic_action.submit_primary_step(
            plain, pax_registry, "p1", {"objective": None}
        )
        assert plain.players["p1"].victory_points == 1

        blocked = imperial()
        blocked.decks.secret_objective_deck = ["s1", "s2"]
        blocked.decks.agenda_laws[AFFIRMATION] = "against"
        blocked = strategic_action.play_strategy_card(blocked, pax_registry, "p1", 8)
        blocked = strategic_action.submit_primary_step(
            blocked, pax_registry, "p1", {"objective": None}
        )
    assert blocked.players["p1"].victory_points == 0
    # The point is blocked, but the primary still draws the secret objective (absol-faq).
    assert blocked.players["p1"].private.secret_objectives == ["s1"]


def test_homeland_defense_places_an_extra_pds(pax_registry: StaticDataRegistry) -> None:
    state = _agenda_state(
        pax_registry, card=DEFENSE, owners=_by_planet(_three_planets(pax_registry))
    )
    planet = _planet_of(state, "p1")
    system = state.systems["101"]
    unit_ops.place_units(state, system, planet, "p1", "pds", 1)
    assert not state.pending_offers  # the official For does not add a PDS
    state = state.clone()
    state.systems["101"].planet_units[planet]["p1"]["pds"] = 0
    state.decks.agenda_laws[DEFENSE] = "for"
    with bound_registry(pax_registry):
        unit_ops.place_units(state, state.systems["101"], planet, "p1", "pds", 1)
        offers = [o for o in state.pending_offers if o.player_id == "p1"]
        assert offers, "the law offers the additional PDS"
        state = triggers.accept_offer(state, "p1", offers[0].id, {})
    assert state.systems["101"].planet_units[planet]["p1"]["pds"] == 2


def _trait_planet(registry: StaticDataRegistry, trait: str, skip: str = "") -> str:
    for planet_id in sorted(registry.planets):
        if planet_id != skip and trait in exploration.planet_traits(registry, planet_id):
            return planet_id
    raise AssertionError(f"no {trait} planet")


@pax_ruling("C_agendas/preservation-of-historical-sites/2")
def test_preservation_charges_for_exploring_industrial_and_cultural_planets(
    pax_registry: StaticDataRegistry,
) -> None:
    """The law adds the cost; the player decides each time whether to explore and pay."""
    industrial = _trait_planet(pax_registry, "industrial")
    cultural = _trait_planet(pax_registry, "cultural", industrial)
    state = _agenda_state(
        pax_registry, card=SITES, owners=_by_planet(_three_planets(pax_registry))
    )
    state.systems["113"] = SystemState(
        position="113", system_id="113", planet_owners={industrial: "p1"}
    )
    state.systems["114"] = SystemState(
        position="114", system_id="114", planet_owners={cultural: "p1"}
    )
    with bound_registry(pax_registry):
        assert exploration.exploration_cost(state, pax_registry, "p1", industrial) == 0
        state.decks.agenda_laws[SITES] = "for"
        assert exploration.exploration_cost(state, pax_registry, "p1", industrial) == 1
        assert exploration.exploration_cost(state, pax_registry, "p1", cultural) == 2
        # Choice cards on the industrial deck top (T-0906): drawn cards stay revealed for
        # the assertions below instead of self-resolving.
        state.decks.exploration_deck["industrial"] = [_choice_card_id(pax_registry, "industrial")]

        # ACCEPT: the player pays the influence and the planet is queued for exploration.
        accepted = state.clone()
        exhausted = list(accepted.players["p1"].exhausted_planets)
        exploration.start_exploration(accepted, pax_registry, "p1", "113", [industrial])
        offer = next(o for o in accepted.pending_offers if o.player_id == "p1")
        assert offer.mandatory  # the decision is explicit, never silent
        hook = rules_hooks.hook_by_seq(offer.hook_seq)
        assert hook is not None and hook.inputs is not None
        inputs = hook.inputs(accepted, pax_registry, "p1", offer.ctx)
        assert [o["value"] for o in inputs[0]["options"]] == ["yes", "no"]
        accepted = triggers.accept_offer(accepted, "p1", offer.id, {"explore": "yes"})
        paid = accepted.players["p1"].exhausted_planets
        assert paid != exhausted  # the influence was paid with the answer, before the draw
        accepted = draw_by_hand(accepted, pax_registry, "p1", industrial)
        assert accepted.exploration is not None
        assert accepted.exploration.current is not None  # the choice card waits
        assert accepted.players["p1"].exhausted_planets == paid  # the draw costs nothing more

        # DECLINE: no offer, no payment; without the law nothing is asked at all.
        declined = state.clone()
        exploration.start_exploration(declined, pax_registry, "p1", "113", [industrial])
        offer = next(o for o in declined.pending_offers if o.player_id == "p1")
        declined = triggers.accept_offer(declined, "p1", offer.id, {"explore": "no"})
        assert declined.exploration is None
        assert declined.players["p1"].exhausted_planets == state.players["p1"].exhausted_planets

        plain = state.clone()
        plain.decks.agenda_laws.pop(SITES)
        exploration.start_exploration(plain, pax_registry, "p1", "113", [industrial])
        assert not plain.pending_offers  # no cost, no decision (today's behaviour)
        draw_by_hand(plain, pax_registry, "p1", industrial)


def test_preservation_paid_planet_pauses_the_rest_of_the_exploration(
    pax_registry: StaticDataRegistry,
) -> None:
    """Order holds: a costed planet stops the queue; the answer resumes the later planets."""
    industrial = _trait_planet(pax_registry, "industrial")
    hazardous = _trait_planet(pax_registry, "hazardous", industrial)
    state = _agenda_state(
        pax_registry, card=SITES, owners=_by_planet(_three_planets(pax_registry))
    )
    state.systems["113"] = SystemState(
        position="113", system_id="113", planet_owners={industrial: "p1"}
    )
    state.systems["115"] = SystemState(
        position="115", system_id="115", planet_owners={hazardous: "p1"}
    )
    systems = {industrial: "113", hazardous: "115"}
    state.players["p1"].trade_goods = 5  # influence for BOTH paid planets (the second too)
    with bound_registry(pax_registry):
        state.decks.agenda_laws[SITES] = "for"
        state.decks.exploration_deck["industrial"] = [_choice_card_id(pax_registry, "industrial")]
        # Core Mine stays revealed (mech clause enabled next to the skip) with a mech here.
        state.systems["115"].planet_units = {hazardous: {"p1": {"mech": 1}}}
        state.decks.exploration_deck["hazardous"] = ["cm1"]
        exploration.start_exploration(
            state, pax_registry, "p1", "113", [industrial, hazardous], positions=systems
        )
        # The costed planet comes first: nothing is queued until the player decides.
        assert state.exploration is None
        offer = next(o for o in state.pending_offers if o.player_id == "p1")
        state = triggers.accept_offer(state, "p1", offer.id, {"explore": "yes"})
        assert state.exploration is not None
        assert state.exploration.queue == [industrial, hazardous]  # the caller's order holds
        state = exploration.draw(state, pax_registry, industrial)
        assert state.exploration is not None
        current = state.exploration.current
        assert current is not None and current.planet == industrial
        assert state.exploration.queue == [hazardous]  # the later planet kept its place

        # The free planet first: it may be drawn at once, the costed one waits behind it.
        other = state.clone()
        other.exploration = None
        other.pending_offers = []
        exploration.start_exploration(
            other, pax_registry, "p1", "115", [hazardous, industrial], positions=systems
        )
        other = draw_by_hand(other, pax_registry, "p1", hazardous)
        assert other.exploration is not None
        drawn = other.exploration.current
        assert drawn is not None and drawn.planet == hazardous
        assert [o.player_id for o in other.pending_offers] == ["p1"]  # the costed planet waits


def _owned(state: GameState, player_id: str) -> list[str]:
    return [
        planet for system in state.systems.values()
        for planet, owner in system.planet_owners.items() if owner == player_id
    ]


def test_preservation_asks_about_every_paid_planet_in_turn(
    pax_registry: StaticDataRegistry,
) -> None:
    """Each paid planet is its own decision (user decision 2026-12-08): the answer about one never
    pays for the next one silently, however many planets wait (T-0929 attempt 4)."""
    paid = [
        planet_id for planet_id in sorted(pax_registry.planets)
        if exploration.planet_traits(pax_registry, planet_id) == ["industrial"]
    ][:3]
    state = _agenda_state(
        pax_registry, card=SITES, owners=_by_planet(_three_planets(pax_registry))
    )
    systems = {planet: str(113 + index) for index, planet in enumerate(paid)}
    for planet, position in systems.items():
        state.systems[position] = SystemState(
            position=position, system_id=position, planet_owners={planet: "p1"}
        )
    state.players["p1"].exhausted_planets = _owned(state, "p1")
    state.players["p1"].trade_goods = 5
    with bound_registry(pax_registry):
        state.decks.agenda_laws[SITES] = "for"
        exploration.start_exploration(
            state, pax_registry, "p1", systems[paid[0]], paid, positions=systems
        )
        for number, (planet, answer) in enumerate(zip(paid, ("yes", "yes", "no"), strict=True)):
            asked = [o for o in state.pending_offers if o.player_id == "p1"]
            assert [o.ctx["planet"] for o in asked] == [planet]
            assert state.players["p1"].trade_goods == 5 - number  # only the answered ones
            state = triggers.accept_offer(state, "p1", asked[0].id, {"explore": answer})
        assert not state.pending_offers and state.players["p1"].trade_goods == 3
        assert state.exploration is not None and state.exploration.queue == paid[:2]


def test_preservation_planet_nobody_can_pay_for_does_not_repeat_the_rest(
    pax_registry: StaticDataRegistry,
) -> None:
    """A planet the player cannot pay for is skipped on the spot (still gained); the free planet
    after it is explored exactly once (T-0929 attempt 4). A bot seat, so it draws by itself."""
    industrial = _trait_planet(pax_registry, "industrial")
    hazardous = next(
        planet_id for planet_id in sorted(pax_registry.planets)
        if exploration.planet_traits(pax_registry, planet_id) == ["hazardous"]
    )
    state = _agenda_state(
        pax_registry, card=SITES, owners=_by_planet(_three_planets(pax_registry))
    )
    state.players["p1"].control_type = ControlType.BOT
    state.players["p1"].trade_goods = 0
    state.systems["113"] = SystemState(
        position="113", system_id="113", planet_owners={industrial: "p2"}
    )
    state.systems["115"] = SystemState(
        position="115", system_id="115", planet_owners={hazardous: "p1"}
    )
    state.players["p1"].exhausted_planets = _owned(state, "p1")
    fragments = [
        card for card in exploration.deck_card_ids(pax_registry, "hazardous")
        if card.startswith("hrf")
    ]
    state.decks.exploration_deck["hazardous"] = fragments[:2]
    with bound_registry(pax_registry):
        state.decks.agenda_laws[SITES] = "for"
        exploration.start_exploration(
            state, pax_registry, "p1", "113", [industrial, hazardous],
            gain={industrial: False}, positions={industrial: "113", hazardous: "115"},
        )
    assert not state.pending_offers
    assert state.systems["113"].planet_owners[industrial] == "p1"
    assert [entry["planet"] for entry in state.exploration_outcomes] == [hazardous]


def test_discretionary_spending_menu_waits_for_the_exploration_decision(
    pax_registry: StaticDataRegistry,
) -> None:
    """H25 + Discretionary Spending: the menu chain stops at the law's exploration decision."""
    industrial = _trait_planet(pax_registry, "industrial")
    state = _agenda_state(
        pax_registry, card=SPENDING, owners=_by_planet(_three_planets(pax_registry))
    )
    state.players["p1"].trade_goods = 10
    state.systems["113"] = SystemState(
        position="113", system_id="113", planet_owners={industrial: "p1"}
    )
    state.decks.agenda_laws[SITES] = "for"
    with bound_registry(pax_registry):
        state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        for pid in ("p3", "p1", "p2"):
            state = agenda_phase.cast_vote(
                state, pax_registry, pid, "for", [_planet_of(state, pid)]
            )
        state = agenda_phase.confirm_outcome(state, pax_registry, "p2")
        state = _answer_until(state, pax_registry, "p1")
        menu = next(
            o for o in state.pending_offers
            if o.player_id == "p1" and o.label.startswith("Discretionary Spending")
        )
        state = triggers.accept_offer(
            state, "p1", menu.id,
            {"item": "explore", "explore_target": f"planet:{industrial}"},
        )
        # The menu does not prompt again: the only open decision is the law's exploration offer.
        assert [
            o.label for o in state.pending_offers if o.player_id == "p1"
        ] == ["Preservation of Historical Sites: explore and pay, or decline"]
        answer = next(o for o in state.pending_offers if o.player_id == "p1")
        state = triggers.accept_offer(state, "p1", answer.id, {"explore": "yes"})
        # Answered: the same player's menu continues.
        assert any(
            o.player_id == "p1" and o.label.startswith("Discretionary Spending")
            for o in state.pending_offers
        )
        state = _answer_all_single(state, pax_registry)
    assert not [o for o in state.pending_offers if o.player_id == "p1"]


def test_preservation_declining_still_gains_the_invaded_planet(
    pax_registry: StaticDataRegistry,
) -> None:
    """Declining the paid exploration keeps an invasion's control gain (never optional)."""
    industrial = _trait_planet(pax_registry, "industrial")
    state = _agenda_state(
        pax_registry, card=SITES, owners=_by_planet(_three_planets(pax_registry))
    )
    state.systems["113"] = SystemState(
        position="113", system_id="113", planet_owners={industrial: "p2"}
    )
    with bound_registry(pax_registry):
        state.decks.agenda_laws[SITES] = "for"
        # An invaded planet: its control passes only through the deferred gain of the exploration.
        exploration.start_exploration(
            state, pax_registry, "p1", "113", [industrial], gain={industrial: False}
        )
        offer = next(o for o in state.pending_offers if o.player_id == "p1")
        state = triggers.accept_offer(state, "p1", offer.id, {"explore": "no"})
    assert state.exploration is None  # not explored
    assert state.systems["113"].planet_owners[industrial] == "p1"  # but still gained


def _answer(state: GameState, params: dict[str, Any]) -> GameState:
    window = state.pending_window
    responder = window.current_responder if window is not None else None
    offer = next(
        (o for o in state.pending_offers if responder is None or o.player_id == responder),
        state.pending_offers[0],
    )
    return triggers.accept_offer(state, offer.player_id, offer.id, params)


def _answer_until(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> GameState:
    """Answer every pending decision with its first legal answer until ``player_id`` is asked."""
    from src.core import offer_inputs

    for _ in range(30):
        if not state.pending_offers:
            return state
        window = state.pending_window
        responder = window.current_responder if window is not None else None
        offer = next(
            (o for o in state.pending_offers if responder is None or o.player_id == responder),
            state.pending_offers[0],
        )
        if offer.player_id == player_id and responder in (None, player_id):
            return state
        hook = rules_hooks.hook_by_seq(offer.hook_seq)
        inputs = (
            hook.inputs(state, registry, offer.player_id, offer.ctx)
            if hook is not None and hook.inputs is not None
            else []
        )
        state = triggers.accept_offer(
            state, offer.player_id, offer.id, offer_inputs.single_params(inputs)
        )
    return state


def test_discretionary_spending_menu_nekro_research_counts_tokens_and_cost(
    pax_registry: StaticDataRegistry,
) -> None:
    """Nekro buys N researches for 4 TG each and gains 3 tokens per research (no pick)."""
    from src.core import card_amounts, offers

    state = _agenda_state(
        pax_registry, card=SPENDING, owners=_by_planet(_three_planets(pax_registry))
    )
    state.players["p1"].trade_goods = 10
    state.players["p1"].cc_reinf = 8
    state.players["p1"].fleet_cc = 0
    before_techs = list(state.players["p1"].technologies)
    with bound_registry(pax_registry):
        state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        state.players["p1"].faction = "nekro"  # after reveal: no Galactic Threat prediction
        for pid in ("p3", "p1", "p2"):
            state = agenda_phase.cast_vote(
                state, pax_registry, pid, "for", [_planet_of(state, pid)]
            )
        state = agenda_phase.confirm_outcome(state, pax_registry, "p2")
        state = _answer_until(state, pax_registry, "p1")
        offer = next(
            o for o in state.pending_offers
            if o.player_id == "p1" and "Discretionary Spending" in o.label
        )
        view = offers.offer_view(state, pax_registry, offer)
        keys = [field["key"] for field in view["inputs"]]
        assert "techs" not in keys and "researches" in keys
        field = next(field for field in view["inputs"] if field["key"] == "researches")
        choices = [option["value"] for option in field["options"]]
        assert choices == list(range(1, max(choices) + 1))
        count = choices[0]
        raw = next(option for option in field["options"] if option["value"] == count)
        assert f"{count} research" in raw["label"] and "3 command tokens" in raw["label"]
        tg_before = state.players["p1"].trade_goods
        state = triggers.accept_offer(
            state, "p1", offer.id, {"item": "research", "researches": count}
        )
        cost = card_amounts.law_spending_menu(pax_registry, SPENDING)["tech_cost"]
        assert state.players["p1"].trade_goods == tg_before - count * cost
        assert state.players["p1"].technologies == before_techs
        propagation = [
            o for o in state.pending_offers
            if o.player_id == "p1" and "Propagation" in o.label
        ]
        assert len(propagation) == count


def test_discretionary_spending_menu_pays_for_research(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _agenda_state(
        pax_registry, card=SPENDING, owners=_by_planet(_three_planets(pax_registry))
    )
    state.players["p1"].trade_goods = 10
    with bound_registry(pax_registry):
        state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        for pid in ("p3", "p1", "p2"):
            state = agenda_phase.cast_vote(
                state, pax_registry, pid, "for", [_planet_of(state, pid)]
            )
        state = agenda_phase.confirm_outcome(state, pax_registry, "p2")
        state = _answer_until(state, pax_registry, "p1")
        assert state.pending_offers and state.pending_offers[0].player_id == "p1"
        tech = agendas_pax_4._menu_techs(state, pax_registry, "p1")[0]  # noqa: SLF001
        goods = state.players["p1"].trade_goods
        state = _answer(state, {"item": "research", "techs": [tech]})
        assert state.players["p1"].trade_goods == goods - 4
        assert tech in state.players["p1"].technologies
        state = _answer(state, {"item": "done"})
        state = _answer_all_single(state, pax_registry)
    assert not [o for o in state.pending_offers if o.player_id == "p1"]


def test_discretionary_spending_menu_opens_a_production_window(
    pax_registry: StaticDataRegistry,
) -> None:
    from src.core import production

    state = _agenda_state(
        pax_registry, card=SPENDING, owners=_by_planet(_three_planets(pax_registry))
    )
    planet = _planet_of(state, "p1")
    unit_ops.place_units(state, state.systems["101"], planet, "p1", "spacedock", 1)
    with bound_registry(pax_registry):
        state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        for pid in ("p3", "p1", "p2"):
            state = agenda_phase.cast_vote(
                state, pax_registry, pid, "for", [_planet_of(state, pid)]
            )
        state = agenda_phase.confirm_outcome(state, pax_registry, "p2")
        state = _answer_until(state, pax_registry, "p1")
        state = _answer(
            state, {"item": "production", "production_position": "101"}
        )
        assert state.production_grant is not None
        assert state.production_grant.source == "agendas:absol_spending"
        # the phase cannot move on with the production window open
        with pytest.raises(ValueError, match="production window"):
            agenda_phase.continue_agenda(state, pax_registry, "p2")
        state = production.skip_grant(state)
        # the menu resumes for the same player after the window finishes
        assert any(o.player_id == "p1" for o in state.pending_offers)
        state = _answer_all_single(state, pax_registry)
    assert state.production_grant is None


def test_pax_magnifica_lets_every_player_produce_then_skips(
    pax_registry: StaticDataRegistry,
) -> None:
    from src.core import production

    state = _agenda_state(
        pax_registry, card=PAX, owners=_against_owners(pax_registry)
    )
    state.decks.agenda_deck = [PAX, "economic_equality"]
    planet = _planet_of(state, "p1")
    unit_ops.place_units(state, state.systems["101"], planet, "p1", "spacedock", 1)
    with bound_registry(pax_registry):
        state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        for pid, outcome in (("p3", "against"), ("p1", "against"), ("p2", "against")):
            state = agenda_phase.cast_vote(
                state, pax_registry, pid, outcome, [_planet_of(state, pid)]
            )
        state = agenda_phase.confirm_outcome(state, pax_registry, "p2")
        state = _answer_until(state, pax_registry, "p1")
        state = _answer(state, {"position": "101"})
        assert state.production_grant is not None
        # the phase cannot move on while the production window is open (the open reaction
        # window or the production grant both refuse; the grant guard is covered by the
        # Discretionary Spending test)
        with pytest.raises(ValueError):
            agenda_phase.continue_agenda(state, pax_registry, "p2")
        state = production.skip_grant(state)
        state = _answer_all_single(state, pax_registry)
        state = agenda_phase.continue_agenda(state, pax_registry, "p2")
        state = _answer_all_single(state, pax_registry)
    assert state.agenda is not None
    assert state.agenda.step is AgendaStep.COMPLETE


def test_web_data_counts_the_emergency_session_agendas(
    pax_registry: StaticDataRegistry,
) -> None:
    from src.api import web_agenda

    state = _agenda_state(
        pax_registry, card="absol_emergency1", owners=_by_planet(_three_planets(pax_registry))
    )
    state.decks.agenda_deck = ["absol_emergency1", "economic_equality"]
    with bound_registry(pax_registry):
        state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        payload = web_agenda.build_agenda_payload(state, pax_registry)
    assert payload is not None
    assert payload["totalAgendas"] == 3


def test_executive_order_total_agendas_is_one(
    pax_registry: StaticDataRegistry,
) -> None:
    """A carried-over Emergency Session is not part of an Executive Order action (T-0191)."""
    from src.api import web_agenda

    state = _agenda_state(
        pax_registry, card="absol_emergency1", owners=_by_planet(_three_planets(pax_registry))
    )
    state.agenda = None
    state.phase = Phase.ACTION
    # A copy kept from a skipped agenda phase: it grants nothing in this action phase.
    state.active_effects = [
        ActiveEffect(
            id="fx1",
            key=agenda_phase.EMERGENCY_SESSION_KEY,
            scope=Duration.WHILE_IN_PLAY.value,
            data={"card": "absol_emergency1", "granted": False},
        )
    ]
    state.decks.agenda_deck = ["economic_equality"]
    work = state.clone()
    with bound_registry(pax_registry):
        work = agenda_phase.open_executive_agenda(work, pax_registry, "p2")
        payload = web_agenda.build_agenda_payload(work, pax_registry)
        assert agenda_phase.agendas_this_phase(work) == 1
    assert payload is not None
    assert payload["totalAgendas"] == 1
    assert payload["agendaNumber"] == 1
    assert payload["executive"] == "p2"


def test_executive_order_discards_an_emergency_session(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _agenda_state(
        pax_registry, card="absol_emergency1", owners=_by_planet(_three_planets(pax_registry))
    )
    state.agenda = None
    state.decks.agenda_deck = ["absol_emergency1", "economic_equality"]
    work = state.clone()
    with bound_registry(pax_registry):
        work = agenda_phase.open_executive_agenda(work, pax_registry, "p2")
    assert work.agenda is not None
    assert work.agenda.agenda_id == "economic_equality"
    assert "absol_emergency1" in work.decks.agenda_discard
    assert not any(
        e.key == agenda_phase.EMERGENCY_SESSION_KEY for e in work.active_effects
    )


def test_hyperlane_research_nekro_question_gains_tokens(pax_registry: StaticDataRegistry) -> None:
    """Hyperlane research replaces the technology pick with the tokens for 1 research."""
    from src.core import offers

    state = _agenda_state(
        pax_registry, card=HYPERLANE, owners=_by_planet(_three_planets(pax_registry))
    )
    state.players["p1"].cc_reinf = 5
    state.players["p1"].fleet_cc = 0
    before_techs = list(state.players["p1"].technologies)
    with bound_registry(pax_registry):
        state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        state.players["p1"].faction = "nekro"  # after reveal: no Galactic Threat prediction
        for pid, outcome, planets in _for_votes(state):
            state = agenda_phase.cast_vote(state, pax_registry, pid, outcome, planets)
        state = agenda_phase.confirm_outcome(state, pax_registry, "p2")
        offer = next(
            o for o in state.pending_offers
            if o.player_id == "p1" and "Hyperlane" in o.label and "research" in o.label.lower()
        )
        field = offers.offer_view(state, pax_registry, offer)["inputs"][0]
        assert field["kind"] == "choice" and field["always"] is True
        assert [option["value"] for option in field["options"]] == [1]
        assert "1 research" in field["options"][0]["label"]
        assert "3 command tokens" in field["options"][0]["label"]
        state = triggers.accept_offer(state, "p1", offer.id, {"researches": 1})
        token_offer = next(
            o for o in state.pending_offers if o.player_id == "p1" and "Propagation" in o.label
        )
        state = triggers.accept_offer(
            state, "p1", token_offer.id,
            {"token_1": "fleet", "token_2": "fleet", "token_3": "fleet"},
        )
    assert state.players["p1"].technologies == before_techs
    assert state.players["p1"].fleet_cc == 3 and state.players["p1"].cc_reinf == 2


def test_hyperlane_research_meets_prerequisites(pax_registry: StaticDataRegistry) -> None:
    target = next(
        tech_id
        for tech_id, tech in sorted(pax_registry.technologies.items())
        if not tech.faction
        and technology.tech_color(tech) == "PROPULSION"
        and sum(technology.prerequisites(tech).values()) == 1
    )
    color = next(iter(technology.prerequisites(pax_registry.technologies[target])))
    color_tech = _tech_of_color(pax_registry, color, target)
    state = _agenda_state(pax_registry, card="x", owners={})
    with bound_registry(pax_registry):
        assert target not in agendas_pax_4._propulsion_techs(  # noqa: SLF001
            state, pax_registry, "p1"
        )
        state.players["p1"].technologies = [color_tech]
        assert target in agendas_pax_4._propulsion_techs(  # noqa: SLF001
            state, pax_registry, "p1"
        )


def test_custodians_second_removal_scores_nothing(pax_registry: StaticDataRegistry) -> None:
    from src.core import custodians

    state = _agenda_state(
        pax_registry, card="x", owners=_by_planet(_three_planets(pax_registry))
    )
    state.custodians_removed = False  # the token is still on Mecatol Rex
    state.players["p1"].trade_goods = 20
    with bound_registry(pax_registry):
        state = custodians.remove_token(state, pax_registry, "p1", [], 6)
        assert state.players["p1"].victory_points == 1
        # Affirmation of Divine Right discarded resets the board token ...
        state.custodians_removed = False
        state.players["p1"].trade_goods = 20
        state = custodians.remove_token(state, pax_registry, "p1", [], 6)
    # ... but the Custodians point is scored once per game
    assert state.players["p1"].victory_points == 1
    assert state.objectives.scored["custodians"] == ["p1"]


def test_spending_structure_uses_the_structure_gate(
    pax_registry: StaticDataRegistry,
) -> None:
    from src.core.strategy_cards.common import STRUCTURE_LIMIT_PER_PLANET

    state = _agenda_state(
        pax_registry, card=SPENDING, owners=_by_planet(_three_planets(pax_registry))
    )
    state.players["p1"].trade_goods = 10
    planet = _planet_of(state, "p1")
    unit_ops.place_units(
        state, state.systems["101"], planet, "p1", "pds",
        STRUCTURE_LIMIT_PER_PLANET["pds"],
    )
    with bound_registry(pax_registry):
        state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        for pid in ("p3", "p1", "p2"):
            state = agenda_phase.cast_vote(
                state, pax_registry, pid, "for", [_planet_of(state, pid)]
            )
        state = agenda_phase.confirm_outcome(state, pax_registry, "p2")
        state = _answer_until(state, pax_registry, "p1")
        with pytest.raises(ValueError):
            _answer(
                state,
                {"item": "structure", "structure": "pds", "structure_planet": planet},
            )


def test_homeland_defense_note_is_chosen_by_the_giver(
    pax_registry: StaticDataRegistry,
) -> None:
    from tests.test_pax_agendas_0 import _against_owners, _against_votes

    state = _agenda_state(
        pax_registry, card=DEFENSE, owners=_against_owners(pax_registry)
    )
    state.players["p2"].private.promissory_notes = ["grn_an", "grn_ta"]
    with bound_registry(pax_registry):
        state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        for pid, outcome, planets in _against_votes(state):
            state = agenda_phase.cast_vote(state, pax_registry, pid, outcome, planets)
        state = agenda_phase.confirm_outcome(state, pax_registry, "p2")
        # p2 chooses the receiver, then which note to give
        state = _answer_all_single(state, pax_registry)
    assert state.players["p2"].private.promissory_notes == ["grn_ta"]
    assert state.players["p1"].private.promissory_notes == ["grn_an"]


def test_hyperlane_pass_needs_the_ship_owner_consent(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _agenda_state(pax_registry, card=HYPERLANE, owners={})
    empty = _empty_system_id(pax_registry)
    state.systems["103"] = SystemState(
        position="103", system_id=empty, space_units={"p2": {"carrier": 1}}
    )
    with bound_registry(pax_registry):
        state.decks.agenda_laws[HYPERLANE] = "for"
        assert not agendas_pax_4.hyperlane_pass_foreign(state, "p1", {"position": "103"})
        agendas_pax_4.hyperlane_for_permissions(state, "p2", {})
        # the moving player's own consent changes nothing
        mine = next(o for o in state.pending_offers if o.player_id == "p1")
        state = triggers.accept_offer(state, "p1", mine.id, {})
        assert not agendas_pax_4.hyperlane_pass_foreign(state, "p1", {"position": "103"})
        # the ship owner's consent opens the system
        owner = next(o for o in state.pending_offers if o.player_id == "p2")
        state = triggers.accept_offer(state, "p2", owner.id, {})
        assert agendas_pax_4.hyperlane_pass_foreign(state, "p1", {"position": "103"})


def test_hyperlane_consent_offer_carries_its_source_and_systems(
    pax_registry: StaticDataRegistry,
) -> None:
    """T-0216: ``GET /offers`` names the law (``source``) and the systems the consent concerns."""
    from src.api.app import create_app
    from src.core.event_store import EventStore
    from tests.setup_helpers import close_client, enter_client

    state = _agenda_state(pax_registry, card=HYPERLANE, owners={})
    empty = _empty_system_id(pax_registry)
    state.systems["103"] = SystemState(
        position="103", system_id=empty, space_units={"p2": {"carrier": 1}}
    )
    # 101 holds a planet: the consent concerns only the empty systems, so it is not listed.
    state.systems["101"] = SystemState(
        position="101", system_id="01", space_units={"p2": {"carrier": 1}}
    )
    # The app binds the game's registry (``AppContext.registry``); keep that inside the bound
    # block so the next module runs against its own registry, not the PAX one (order-independence).
    with bound_registry(pax_registry):
        state.decks.agenda_laws[HYPERLANE] = "for"
        agendas_pax_4.hyperlane_for_permissions(state, "p2", {})
        client = enter_client(
            create_app(registry=pax_registry, store=EventStore(":memory:"), initial_state=state)
        )
        try:
            offers = client.get("/offers", params={"player_id": "p2"}).json()["offers"]
            assert len(offers) == 1
            offer = offers[0]
            assert offer["source"] == "agendas:absol_hyperlane"
            assert offer["name"] == "Hyperlane Development Program"
            assert offer["kind"] == "Law"
            assert offer["systems"] == ["103"]
            # A player with no ships in an empty system gets no systems (the field stays empty).
            mine = client.get("/offers", params={"player_id": "p1"}).json()["offers"]
            assert [row["systems"] for row in mine] == [[]]
        finally:
            close_client(client)


# =========================================================================================
# Batch 5 (T-0196): Unconventional Measures, Wormhole Reconstruction, Wormhole Research
# =========================================================================================
#
# The three cards that used to resolve as text only. Numbers come from the card text
# (``core.card_amounts``); every "may" is an offer the real path answers. Sources:
# docs/rules_pax/C_agendas.md (the three sections, incl. the [C] points).

MEASURES = "unconventional"
RECON = "wormhole_recon"
WHRESEARCH = "wormhole_research"
ALPHA, BETA, DELTA = "39", "40", "17"  # wormhole tiles: alpha, beta, Creuss Gate (delta)


def _cards(registry: StaticDataRegistry, count: int) -> list[str]:
    from src.core.components import ComponentCategory

    return list(registry.catalog.all(ComponentCategory.ACTION_CARD))[:count]


def _offers_for(state: GameState, pid: str) -> list[Any]:
    return [offer for offer in state.pending_offers if offer.player_id == pid]


def _answer_first(state: GameState, registry: StaticDataRegistry, pid: str) -> GameState:
    """Accept the player's first pending offer with its minimal legal answer."""
    from src.core import offer_inputs, triggers

    offer = _offers_for(state, pid)[0]
    hook = rules_hooks.hook_by_seq(offer.hook_seq)
    inputs = (
        hook.inputs(state, registry, pid, offer.ctx)
        if hook is not None and hook.inputs is not None
        else []
    )
    return triggers.accept_offer(state, pid, offer.id, offer_inputs.single_params(inputs))


@pax_ruling("C_agendas/unconventional-measures/2")
def test_unconventional_measures_for_draws_and_gains_tokens(
    pax_registry: StaticDataRegistry,
) -> None:
    """For: "For" voters draw 2 action cards; each "Against" voter gains 1 command token."""
    from src.core import triggers

    state = _agenda_state(
        pax_registry, card=MEASURES, owners=_by_planet(_three_planets(pax_registry))
    )
    state.decks.action_card_deck = _cards(pax_registry, 20)
    with bound_registry(pax_registry):
        state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        for pid, outcome, planets in _for_votes(state):
            state = agenda_phase.cast_vote(state, pax_registry, pid, outcome, planets)
        state = agenda_phase.confirm_outcome(state, pax_registry, "p2")
        offer = _offers_for(state, "p2")[0]
        state = triggers.accept_offer(state, "p2", offer.id, {"pools": ["tactical"]})
    assert len(state.players["p1"].private.action_cards) == 2
    assert len(state.players["p3"].private.action_cards) == 2
    assert state.players["p2"].private.action_cards == []
    assert state.players["p2"].tactical_cc == 4
    assert state.players["p2"].cc_reinf == 7


@pax_ruling("C_agendas/unconventional-measures/1")
def test_unconventional_measures_against_discards_and_exhausts(
    pax_registry: StaticDataRegistry,
) -> None:
    """Against: "Against" voters / abstainers discard; the top "For" voter exhausts a card."""
    from src.core import triggers

    state = _agenda_state(
        pax_registry, card=MEASURES, owners=_against_owners(pax_registry)
    )
    state.players["p1"].private.action_cards = _cards(pax_registry, 2)
    state.players["p2"].private.action_cards = _cards(pax_registry, 3)
    state.players["p3"].private.action_cards = _cards(pax_registry, 1)
    state.strategy_card_tg[1] = 2  # PAX 8.23: the trade goods return to the supply
    with bound_registry(pax_registry):
        state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        for pid, outcome, planets in _against_votes(state):
            state = agenda_phase.cast_vote(state, pax_registry, pid, outcome, planets)
        state = agenda_phase.confirm_outcome(state, pax_registry, "p2")
        offer = _offers_for(state, "p1")[0]
        state = triggers.accept_offer(state, "p1", offer.id, {"card": "1"})
    assert len(state.players["p1"].private.action_cards) == 2  # the "For" voter keeps theirs
    assert state.players["p2"].private.action_cards == []
    assert state.players["p3"].private.action_cards == []
    assert state.strategy_card_tg.get(1, 0) == 0
    assert 1 in state.exhausted_pool_strategy_cards


def test_wormhole_reconstruction_for_places_a_control_token(
    pax_registry: StaticDataRegistry,
) -> None:
    """For: the top "For" voter places the card's control token on the law."""
    from src.core import law_tokens

    state = _agenda_state(
        pax_registry, card=RECON, owners=_by_planet(_three_planets(pax_registry))
    )
    state.systems["103"] = SystemState(position="103", system_id=ALPHA)
    state.systems["105"] = SystemState(position="105", system_id=BETA)
    with bound_registry(pax_registry):
        state = _resolve_pax(state, pax_registry)
    assert state.decks.agenda_laws.get(RECON) == "for"
    assert law_tokens.count(state, RECON, "p1") == 1  # p1 cast the most "For" votes
    assert law_tokens.holders(state, RECON) == ["p1"]


def _swap_state(
    registry: StaticDataRegistry, laws: dict[str, str]
) -> tuple[GameState, Any]:
    """p1's cruiser in an alpha system (101), the beta system 104 a wormhole hop away."""
    from src.core.game_state import TacticalStep
    from src.core.hex_grid import HexGrid

    grid = HexGrid()
    for position, system_id in (("101", ALPHA), ("104", BETA)):
        definition = registry.systems[system_id]
        grid.place_system(
            position, system_id, wormholes=list(definition.wormholes),
            anomalies=set(definition.anomalies),
        )
    grid.build_edges()
    state = GameState(
        phase=Phase.ACTION,
        round_number=3,
        seating_order=["p1", "p2"],
        speaker_id="p2",
        active_player_id="p1",
        custodians_removed=True,
        players={p: PlayerState(player_id=p, color=p) for p in ("p1", "p2")},
        systems={
            "101": SystemState(
                position="101", system_id=ALPHA, space_units={"p1": {"cruiser": 1}}
            ),
            "104": SystemState(position="104", system_id=BETA),
        },
    )
    state.active_system, state.tactical_step = "104", TacticalStep.MOVEMENT
    state.decks.content_set = variants.PAX
    state.decks.agenda_laws = dict(laws)
    return state, grid


@pax_ruling("C_agendas/wormhole-reconstruction/2")
def test_wormhole_reconstruction_for_swaps_alpha_and_beta_during_movement(
    pax_registry: StaticDataRegistry,
) -> None:
    """For: alpha is treated as beta (and back) during movement - not on the map graph."""
    from src.core import board_graph, movement

    state, grid = _swap_state(pax_registry, {RECON: "for"})
    with bound_registry(pax_registry):
        error = movement.route_error(state, grid, ["101", "104"], "p1", "cruiser")
        linked = board_graph.linked_wormhole_types(state)  # PAX is not a map-graph link
        banned, _grid = _swap_state(pax_registry, {RECON: "for", "travel_ban": "for"})
        banned_error = movement.route_error(banned, grid, ["101", "104"], "p1", "cruiser")
        blocked = rules_hooks.forbidden(
            rules_hooks.POINT_MOVEMENT_WORMHOLES_BLOCKED, banned, "p1"
        )
    assert error is None  # the swap carries the cruiser across
    assert not linked
    assert blocked == frozenset({"ALPHA", "BETA"})
    assert banned_error is not None  # C_agendas: Enforced Travel Ban makes the swap moot


def test_wormhole_reconstruction_commodities_for_the_token_holder(
    pax_registry: StaticDataRegistry,
) -> None:
    """For: the control-token holder gains 1 commodity per other player's wormhole move."""
    from src.core import law_tokens, triggers

    state, _grid = _swap_state(pax_registry, {RECON: "for"})
    state.players["p2"].commodity_value = 4
    law_tokens.place(state, RECON, "p2", 1)
    with bound_registry(pax_registry):
        before = state.clone()
        triggers.fire(
            state, GameEvent.SHIPS_MOVED, Moment.AFTER, subject="p1",
            ctx={
                "player": "p1", "from": "101", "position": "104",
                "route": ["101", "104"], "mover": "p1",
            },
            open_window=False,
        )
        other_ship = state.players["p2"].commodities
        triggers.fire(
            state, GameEvent.SHIPS_MOVED, Moment.AFTER, subject="p2",
            ctx={
                "player": "p2", "from": "101", "position": "104",
                "route": ["101", "104"], "mover": "p2",
            },
            open_window=False,
        )
    assert before.players["p2"].commodities == 0
    assert other_ship == 1  # another player's ships used the wormhole
    assert state.players["p2"].commodities == 1  # the holder's own move gains nothing


@pax_ruling("C_agendas/wormhole-reconstruction/1")
def test_wormhole_reconstruction_against_takes_and_places_tokens(
    pax_registry: StaticDataRegistry,
) -> None:
    """Against: the top "For" voter takes 1 token from each "Against" voter and places them."""
    state = _agenda_state(
        pax_registry, card=RECON, owners=_by_planet(_three_planets(pax_registry))
    )
    state.systems["101"].system_id = ALPHA
    state.systems["103"] = SystemState(position="103", system_id=BETA)
    with bound_registry(pax_registry):
        state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        for pid in agenda_phase.vote_order(state):
            state = agenda_phase.cast_vote(
                state, pax_registry, pid, "against", [_planet_of(state, pid)]
            )
        state = agenda_phase.confirm_outcome(state, pax_registry, "p2")
        for _ in range(len(state.players) + 1):
            if not _offers_for(state, "p2"):
                break
            state = _answer_first(state, pax_registry, "p2")
    placed = {
        position: list(state.systems[position].command_tokens)
        for position in ("101", "103")
    }
    tokens = [pid for owners in placed.values() for pid in owners]
    assert len(tokens) == 3  # every "Against" voter gave one token
    assert sorted(tokens) == ["p1", "p2", "p3"]
    for pid in ("p1", "p2", "p3"):
        assert state.players[pid].cc_reinf == 7
    # With no "For" vote the speaker (p2) places them, and only in wormhole systems
    # (C_agendas, absol-faq).
    assert all(
        board_graph.wormholes_at(state, pax_registry, position) & {"ALPHA", "BETA"}
        for position, owners in placed.items()
        if owners
    )


@pax_ruling("C_agendas/wormhole-research/5")
def test_wormhole_research_for_caps_prerequisites_per_wormhole_type(
    pax_registry: StaticDataRegistry,
) -> None:
    """For: one prerequisite per wormhole type in the systems with the player's ships."""
    from src.core.hooks import agendas_pax_5

    state = _agenda_state(
        pax_registry, card=WHRESEARCH, owners=_by_planet(_three_planets(pax_registry))
    )
    state.systems["103"] = SystemState(
        position="103", system_id=ALPHA, space_units={"p1": {"cruiser": 1}}
    )
    state.systems["105"] = SystemState(
        position="105", system_id=DELTA, space_units={"p2": {"carrier": 1}}
    )
    state.systems["107"] = SystemState(
        position="107", system_id=ALPHA, space_units={"p2": {"cruiser": 1}}
    )
    state.systems["107"].wormhole_tokens = ["BETA"]
    with bound_registry(pax_registry):
        one_type = agendas_pax_5._wh_techs(state, pax_registry, "p1")  # noqa: SLF001
        two_types = agendas_pax_5._wh_techs(state, pax_registry, "p2")  # noqa: SLF001
    assert one_type and two_types
    assert all(
        sum(technology.prerequisites(pax_registry.technologies[t]).values()) <= 1
        for t in one_type
    )
    assert any(
        sum(technology.prerequisites(pax_registry.technologies[t]).values()) == 2
        for t in two_types
    )


@pax_ruling("C_agendas/wormhole-research/1", "C_agendas/wormhole-research/6")
def test_wormhole_research_for_researches_and_the_top_voter_gains(
    pax_registry: StaticDataRegistry,
) -> None:
    """For: each eligible player may research; the top "For" voter may gain one.
    A delta wormhole allows the research (C_agendas); a gained technology needs no prerequisites.
    """
    from src.core import triggers
    from src.core.hooks import agendas_pax_5

    state = _agenda_state(
        pax_registry, card=WHRESEARCH, owners=_by_planet(_three_planets(pax_registry))
    )
    state.systems["103"] = SystemState(
        position="103", system_id=ALPHA, space_units={"p1": {"cruiser": 1}}
    )
    state.systems["105"] = SystemState(
        position="105", system_id=DELTA, space_units={"p2": {"carrier": 1}}
    )
    with bound_registry(pax_registry):
        state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        for pid in agenda_phase.vote_order(state):
            state = agenda_phase.cast_vote(
                state, pax_registry, pid, "for", [_planet_of(state, pid)]
            )
        state = agenda_phase.confirm_outcome(state, pax_registry, "p2")
        # p1 (alpha only) declines; p2 (delta) researches a free technology.
        offer = _offers_for(state, "p1")[0]
        state = triggers.accept_offer(
            state, "p1", offer.id, {"research": {"tech": None}}
        )
        offer = _offers_for(state, "p2")[0]
        available = {
            tech.id for tech in technology.researchable_techs(state, pax_registry, "p2")
        }
        techs = agendas_pax_5._wh_techs(state, pax_registry, "p2")  # noqa: SLF001
        chosen = next(t for t in techs if t in available)
        state = triggers.accept_offer(
            state, "p2", offer.id, {"research": {"tech": chosen}}
        )
        assert chosen in state.players["p2"].technologies
        # The top "For" voter (p1) may gain a non-faction technology researched this way.
        offer = _offers_for(state, "p1")[0]
        state = triggers.accept_offer(state, "p1", offer.id, {"tech": chosen})
    assert chosen in state.players["p1"].technologies
    assert not _offers_for(state, "p1")
    assert not _offers_for(state, "p2")


@pax_ruling("C_agendas/wormhole-research/1")
def test_wormhole_research_against_destroys_ships_and_returns_tokens(
    pax_registry: StaticDataRegistry,
) -> None:
    """Against: "For" voters destroy non-fighter ships per alpha/beta wormhole; the others
    return 1 command token. Delta systems are untouched (C_agendas)."""
    state = _agenda_state(
        pax_registry, card=WHRESEARCH, owners=_against_owners(pax_registry)
    )
    state.systems["101"].system_id = ALPHA
    state.systems["101"].space_units = {"p1": {"cruiser": 1, "dreadnought": 1}}
    state.systems["105"] = SystemState(
        position="105", system_id=ALPHA,
        space_units={"p1": {"carrier": 1, "cruiser": 1}},
    )
    state.systems["105"].wormhole_tokens = ["BETA"]
    state.systems["103"] = SystemState(
        position="103", system_id=DELTA, space_units={"p1": {"cruiser": 1}}
    )
    state.systems["104"] = SystemState(
        position="104", system_id=BETA, space_units={"p2": {"carrier": 1}}
    )
    for pid in ("p2", "p3"):
        state.players[pid].tactical_cc, state.players[pid].fleet_cc = 1, 0
        state.players[pid].strategic_cc = 0
    with bound_registry(pax_registry):
        state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        for pid, outcome, planets in _against_votes(state):
            state = agenda_phase.cast_vote(state, pax_registry, pid, outcome, planets)
        state = agenda_phase.confirm_outcome(state, pax_registry, "p2")
        state = _answer_all_single(state, pax_registry)
    assert not state.systems["101"].space_units.get("p1")
    assert state.systems["105"].space_units["p1"] == {"cruiser": 1}  # one of the two destroyed
    assert state.systems["103"].space_units["p1"] == {"cruiser": 1}  # delta: not destroyed
    assert state.systems["104"].space_units["p2"] == {"carrier": 1}  # "Against" voter
    for pid in ("p2", "p3"):
        assert state.players[pid].tactical_cc == 0
        assert state.players[pid].cc_reinf == 9


def test_the_three_text_only_agendas_are_coded_once_registered(
    pax_registry: StaticDataRegistry,
) -> None:
    """T-0196: no ``text-only`` agenda left - the three cards count as coded."""
    from src.audit import pax_coverage

    with bound_registry(pax_registry):
        rows = pax_coverage.collect_rows(pax_registry)
        statuses = {
            entry_id: pax_coverage.row_status(pax_registry, row)
            for row in rows
            if row.stage == "P7"
            for entry_id in row.ids
        }
    for card in ("absol_measures", "absol_recon", "absol_whresearch"):
        assert statuses[card] == variants.PAX_STATUS_CODED
    assert variants.PAX_STATUS_TEXT_ONLY not in statuses.values()


# --- fix round 1 (review): the guards the offer form alone did not enforce -------------------


@pax_ruling("C_agendas/wormhole-research/5")
def test_wormhole_research_over_cap_answer_is_rejected(
    pax_registry: StaticDataRegistry,
) -> None:
    """For: the prerequisite cap holds in the answer, not only in the UI tree.

    ``da`` needs 2 WARFARE prerequisites and p1 owns both, so the ordinary research path would
    accept it; only the card's cap (1 prerequisite per wormhole type, here ALPHA = 1) forbids it.
    The cap travels as ``allowed`` into the ONE research gate (``research_offer.resolve``).
    """
    from src.core.hooks import agendas_pax_5

    state = _agenda_state(
        pax_registry, card=WHRESEARCH, owners=_by_planet(_three_planets(pax_registry))
    )
    state.systems["103"] = SystemState(
        position="103", system_id=ALPHA, space_units={"p1": {"cruiser": 1}}
    )
    for tech_id in ("md", "sar"):  # the two WARFARE prerequisites of `da`
        technology.grant_technology(state, "p1", tech_id)
    with bound_registry(pax_registry):
        cap = agendas_pax_5._wormhole_prereq_cap(state, pax_registry, "p1")  # noqa: SLF001
        offered = agendas_pax_5._wh_techs(state, pax_registry, "p1")  # noqa: SLF001
        state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        for pid, outcome, planets in _for_votes(state):
            state = agenda_phase.cast_vote(state, pax_registry, pid, outcome, planets)
        state = agenda_phase.confirm_outcome(state, pax_registry, "p2")
        offer = _offers_for(state, "p1")[0]
        with pytest.raises(ValueError, match="cannot be researched with this component"):
            triggers.accept_offer(state, "p1", offer.id, {"research": {"tech": "da"}})
    assert cap == 1
    assert "da" not in offered
    assert sum(technology.prerequisites(pax_registry.technologies["da"]).values()) == 2
    assert "da" not in state.players["p1"].technologies  # the answer changed nothing
    assert _offers_for(state, "p1")  # the decision is still open


def test_wormhole_reconstruction_refuses_a_system_outside_the_card(
    pax_registry: StaticDataRegistry,
) -> None:
    """Against: a system with no alpha/beta wormhole is refused there and then.

    The offer form lists only the card's systems, so the offer path rejects a wrong answer a
    step earlier; this pins the hook's own guard, which must not advance the chain without
    placing the token.
    """
    from src.core.hooks import agendas_pax_5

    state = _agenda_state(
        pax_registry, card=RECON, owners=_by_planet(_three_planets(pax_registry))
    )
    state.systems["101"].system_id = ALPHA
    state.systems["103"] = SystemState(position="103", system_id=BETA)
    with bound_registry(pax_registry):
        state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        for pid in agenda_phase.vote_order(state):
            state = agenda_phase.cast_vote(
                state, pax_registry, pid, "against", [_planet_of(state, pid)]
            )
        state = agenda_phase.confirm_outcome(state, pax_registry, "p2")
        offer = _offers_for(state, "p2")[0]
        with pytest.raises(ValueError, match="wormhole"):
            agendas_pax_5.recon_place_a(state, "p2", {**offer.ctx, "params": {"system": "107"}})
        placed = [list(state.systems[position].command_tokens) for position in ("101", "103")]
    assert placed == [[], []]  # nothing was placed
    assert _offers_for(state, "p2")  # the chain did not advance


def test_wormhole_reconstruction_swap_keeps_nexus_sovereignty(
    pax_registry: StaticDataRegistry,
) -> None:
    """Both laws For: a system in the Wormhole Nexus gets no swap neighbour.

    The nexus laws answer ``POINT_MOVEMENT_WORMHOLES_BLOCKED`` per PAIR, so the swap has to ask
    them with the position and the neighbour (C_agendas, Nexus Sovereignty).
    """
    from src.core import movement, movement_paths

    state, grid = _swap_state(pax_registry, {RECON: "for", "nexus": "for"})
    state.systems["104"].system_id = "82b"  # Mallice - Nexus: alpha, beta and gamma printed
    open_state, _grid = _swap_state(pax_registry, {RECON: "for"})
    open_state.systems["104"].system_id = "82b"
    with bound_registry(pax_registry):
        blocked = rules_hooks.forbidden(
            rules_hooks.POINT_MOVEMENT_WORMHOLES_BLOCKED, state, "p1",
            {"position": "101", "neighbor": "104"},
        )
        assert "104" not in movement_paths._neighbors_for_move(grid, state, "101", "p1")
        assert movement.route_error(state, grid, ["101", "104"], "p1", "cruiser") is not None
        # ... while the swap still carries the cruiser across without the nexus law
        assert "104" in movement_paths._neighbors_for_move(grid, open_state, "101", "p1")
    assert blocked == frozenset({"ALPHA", "BETA"})


# =========================================================================================
# T-0371 (W3-AG-5): Public Execution rulings 1-3 through the PAX card
# =========================================================================================


@pax_ruling(
    "C_agendas/public-execution/1",
    "C_agendas/public-execution/2",
    "C_agendas/public-execution/3",
)
def test_pax_public_execution_crafty_takers_and_no_vote_block(
    pax_registry: StaticDataRegistry,
) -> None:
    """1: Crafty (Yssaril, no hand limit) does not stop the discard - it is not the hand limit.
    2: the elected player is not blocked from voting later in the phase (PAX text drops the ban).
    3: takers are the players who voted for the elected player, in order of most to least
    votes (the card text; p2's 2 votes before p3's 1 - p3 voted first in vote order, so this
    ranking is NOT vote order), each may take one revealed card or nothing; rest discarded."""
    from src.core import hand_limit

    state = _agenda_state(
        pax_registry, card="execution", owners=_by_planet(_three_planets(pax_registry))
    )
    state.players["p1"].faction = "yssaril"  # Crafty: no action-card hand limit at all
    state.players["p1"].private.action_cards = _cards(pax_registry, 9)
    with bound_registry(pax_registry):
        assert hand_limit.action_card_limit(state, "p1") is None  # Crafty really is active
        state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        for pid in agenda_phase.vote_order(state):
            state = agenda_phase.cast_vote(
                state, pax_registry, pid, "p1", [_planet_of(state, pid)]
            )
        state = agenda_phase.confirm_outcome(state, pax_registry, "p2")
        first_card = state.players["p1"].private.action_cards[0]
        offer = _offers_for(state, "p2")[0]  # p2 (2 votes for p1) is asked first
        state = triggers.accept_offer(state, "p2", offer.id, {"card": first_card})
        offer = _offers_for(state, "p3")[0]  # p3 (1 vote) may take one too - declines
        state = triggers.accept_offer(state, "p3", offer.id, {"card": "none"})
    assert state.players["p1"].private.action_cards == []  # the discard Crafty cannot stop
    assert state.players["p2"].private.action_cards == [first_card]
    assert state.players["p3"].private.action_cards == []
    assert state.agenda is not None
    assert state.agenda.phase_blocked == []  # not blocked from voting (PAX text)


# =========================================================================================
# T-0371: Publicize Weapon Schematics rulings 2-3 (1 is the physical marker: not-engine)
# =========================================================================================


@pax_ruling(
    "C_agendas/publicize-weapon-schematics/2",
    "C_agendas/publicize-weapon-schematics/3",
)
def test_pax_schematics_every_player_ignores_and_top_voter_gains_without_prerequisites(
    pax_registry: StaticDataRegistry,
) -> None:
    """2: the elected technology is the law's value ("cr2"): EVERY player ignores the
    prerequisites of cruiser unit upgrades and that upgrade loses SUSTAIN DAMAGE; the top
    voter may gain one such upgrade. 3: the top voter's gain needs no prerequisites."""
    state = _agenda_state(
        pax_registry, card="schematics", owners=_by_planet(_three_planets(pax_registry))
    )
    state.players["p2"].technologies = ["cr2"]  # the elected cruiser upgrade must be owned
    with bound_registry(pax_registry):
        state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        assert state.agenda is not None
        outcome = state.agenda.outcomes[0]
        for pid in agenda_phase.vote_order(state):
            state = agenda_phase.cast_vote(
                state, pax_registry, pid, outcome, [_planet_of(state, pid)]
            )
        state = agenda_phase.confirm_outcome(state, pax_registry, "p2")
        state = _answer_all_single(state, pax_registry)
    assert state.decks.agenda_laws.get("schematics") == "cr2"  # the law's value marks the type
    cruiser_ii = pax_registry.technologies["cr2"]
    prereqs = sum(technology.prerequisites(cruiser_ii).values())
    with bound_registry(pax_registry):
        for pid in ("p1", "p2", "p3"):
            assert technology.free_prerequisite_ignores(state, pid, cruiser_ii) == prereqs
            assert rules_hooks.forbidden(
                rules_hooks.POINT_UNIT_SUSTAIN_LOST, state, pid, {}
            ) == {"cruiser"}
    # 3: p1 (top voter, strongest planet) gained cr2 owning none of its prerequisites.
    assert state.players["p1"].technologies == ["cr2"]


# =========================================================================================
# T-0371: Rearmament Agreement rulings 2-3 (1 and 4/5 cited on the batch tests below)
# =========================================================================================


@pax_ruling("C_agendas/rearmament-agreement/2")
def test_pax_rearmament_extra_mech_taken_from_the_board_when_reinforcements_empty(
    pax_registry: StaticDataRegistry,
) -> None:
    """2: with no mech left in reinforcements (the whole plastic cap on the board), the top
    "For" voter may remove one from a system without their command token (102) and place
    that mech, undamaged, instead; a mech in a system WITH their command token (104) is
    not a legal source. The fleet token follows the real placement."""
    from src.core import board_reinforcements

    state = _agenda_state(
        pax_registry, card=REARMAMENT, owners=_by_planet(_three_planets(pax_registry))
    )
    tiles = [sid for sid, t in sorted(pax_registry.systems.items()) if t.planets]
    source_tile, token_tile = tiles[0], tiles[1]
    source_planet = str(pax_registry.systems[source_tile].planets[0])
    token_planet = str(pax_registry.systems[token_tile].planets[0])
    state.systems["102"] = SystemState(
        position="102", system_id=source_tile, planet_owners={source_planet: "p2"}
    )
    state.systems["104"] = SystemState(
        position="104", system_id=token_tile, planet_owners={token_planet: "p2"},
        command_tokens=["p1"],  # p1's token here: this mech may NOT be taken from the board
    )
    unit_ops.place_units(
        state, state.systems["102"], source_planet, "p1", "mech", 3
    )
    unit_ops.place_units(
        state, state.systems["104"], token_planet, "p1", "mech", 1  # cap 4 total: reinf empty
    )
    sources = board_reinforcements.board_sources(state, "p1", "mech")
    assert f"102|{source_planet}" in sources
    assert f"104|{token_planet}" not in sources  # the command-token filter (board_sources)
    target = _planet_of(state, "p1")
    before_fleet = command_tokens.pool_count(state, "p1", "fleet")
    with bound_registry(pax_registry):
        state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        for pid, outcome, planets in _for_votes(state):
            state = agenda_phase.cast_vote(state, pax_registry, pid, outcome, planets)
        state = agenda_phase.confirm_outcome(state, pax_registry, "p2")
        offer = _offers_for(state, "p1")[0]  # the additional-mech placement
        state = triggers.accept_offer(
            state, "p1", offer.id,
            {"source": f"102|{source_planet}", "planet": target},
        )
    assert state.systems["102"].planet_units[source_planet]["p1"]["mech"] == 2
    assert state.systems["104"].planet_units[token_planet]["p1"]["mech"] == 1  # untouched
    assert state.systems["101"].planet_units[target]["p1"] == {"mech": 1}
    assert command_tokens.pool_count(state, "p1", "fleet") == before_fleet + 1


@pax_ruling("C_agendas/rearmament-agreement/4")
def test_pax_rearmament_no_placement_no_fleet_token(
    pax_registry: StaticDataRegistry,
) -> None:
    """4 (negative half): the fleet token follows only when the extra mech was really
    placed - with every mech already on the board and no board source taken, answering
    "do not place" leaves the fleet pool unchanged."""
    state = _agenda_state(
        pax_registry, card=REARMAMENT, owners=_by_planet(_three_planets(pax_registry))
    )
    source_tile = next(sid for sid, t in sorted(pax_registry.systems.items()) if t.planets)
    source_planet = str(pax_registry.systems[source_tile].planets[0])
    state.systems["102"] = SystemState(
        position="102", system_id=source_tile, planet_owners={source_planet: "p2"}
    )
    unit_ops.place_units(
        state, state.systems["102"], source_planet, "p1", "mech", 4  # cap: reinf empty
    )
    before_fleet = command_tokens.pool_count(state, "p1", "fleet")
    with bound_registry(pax_registry):
        state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        for pid, outcome, planets in _for_votes(state):
            state = agenda_phase.cast_vote(state, pax_registry, pid, outcome, planets)
        state = agenda_phase.confirm_outcome(state, pax_registry, "p2")
        offer = _offers_for(state, "p1")[0]
        state = triggers.accept_offer(
            state, "p1", offer.id,
            {"source": "none", "planet": _planet_of(state, "p1")},
        )
    assert command_tokens.pool_count(state, "p1", "fleet") == before_fleet
    placed = state.systems["101"].planet_units.get(_planet_of(state, "p1"), {}).get("p1", {})
    assert "mech" not in placed


@pax_ruling("C_agendas/rearmament-agreement/3")
def test_pax_rearmament_against_ignores_a_player_without_mechs(
    pax_registry: StaticDataRegistry,
) -> None:
    """3: Against replaces each mech with infantry - a player with no mech on the board
    (p2) is unaffected, while p1's mech really is replaced (the clause ran)."""
    state = _agenda_state(
        pax_registry, card=REARMAMENT, owners=_against_owners(pax_registry)
    )
    unit_ops.place_units(state, state.systems["101"], _planet_of(state, "p1"), "p1", "mech", 1)
    with bound_registry(pax_registry):
        state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        for pid, outcome, planets in _against_votes(state):
            state = agenda_phase.cast_vote(state, pax_registry, pid, outcome, planets)
        state = _answer_all_single(
            agenda_phase.confirm_outcome(state, pax_registry, "p2"), pax_registry
        )
    p1_units = state.systems["101"].planet_units[_planet_of(state, "p1")]["p1"]
    p2_units = state.systems["101"].planet_units.get(_planet_of(state, "p2"), {}).get("p2", {})
    assert p1_units.get("mech", 0) == 0 and p1_units.get("infantry", 0) == 1  # clause ran for p1
    assert p2_units == {}  # p2 had no mech: nothing replaced, nothing placed


# =========================================================================================
# T-0371: Regulated Conscription ruling 2
# =========================================================================================


@pax_ruling("C_agendas/regulated-conscription/2")
def test_pax_regulated_conscription_exhausts_industrial_once_next_strategy_phase(
    pax_registry: StaticDataRegistry,
) -> None:
    """2: the Against voters' industrial planets are exhausted once, at the start of the
    NEXT strategy phase (not during the agenda phase, and not again the phase after)."""
    owners = _against_owners(pax_registry)
    industrials = [
        pid for pid in sorted(pax_registry.planets)
        if pid not in owners and "industrial" in exploration.planet_traits(pax_registry, pid)
    ]
    industrial_a, industrial_b = industrials[0], industrials[1]
    state = _agenda_state(pax_registry, card="conscription", owners=owners)
    state.systems["102"] = SystemState(
        position="102", system_id="115",
        planet_owners={industrial_a: "p3", industrial_b: "p3"},
    )
    with bound_registry(pax_registry):
        state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        for pid, outcome, planets in _against_votes(state):
            state = agenda_phase.cast_vote(state, pax_registry, pid, outcome, planets)
        state = _answer_all_single(
            agenda_phase.confirm_outcome(state, pax_registry, "p2"), pax_registry
        )
        assert industrial_a not in state.players["p3"].exhausted_planets  # deferred
        triggers.fire(state, GameEvent.PHASE, Moment.START, ctx={"phase": "strategy"})
        assert industrial_a in state.players["p3"].exhausted_planets
        assert industrial_b in state.players["p3"].exhausted_planets
        # Ready them again; a second strategy-phase start must not exhaust them once more.
        for planet in (industrial_a, industrial_b):
            state.players["p3"].exhausted_planets.remove(planet)
        triggers.fire(state, GameEvent.PHASE, Moment.START, ctx={"phase": "strategy"})
    assert industrial_a not in state.players["p3"].exhausted_planets
    assert industrial_b not in state.players["p3"].exhausted_planets


# =========================================================================================
# T-0371: Representative Government rulings 1-2
# =========================================================================================


@pax_ruling("C_agendas/representative-government/1")
def test_pax_representative_government_zero_influence_planet_and_mecatol_extra_vote(
    pax_registry: StaticDataRegistry,
) -> None:
    """1: under the For law every exhausted planet casts one vote - including a planet
    with 0 influence - Mecatol Rex casts one more, and the printed influence never counts."""
    from src.core.planet_stats import influence_of

    planets = _three_planets(pax_registry)
    mecatol = _mecatol_system_id(pax_registry)
    mecatol_planet = str(pax_registry.systems[mecatol].planets[0])
    zero = next(
        pid for pid in sorted(pax_registry.planets)
        if pid not in (mecatol_planet, *planets.values())
        and influence_of(GameState(), pax_registry, pid) == 0
    )
    owners = {zero: "p1", mecatol_planet: "p1", planets["p2"]: "p2", planets["p3"]: "p3"}
    state = _agenda_state(pax_registry, card="secret", owners=owners)
    state.decks.agenda_laws = {"rep_govt": "for"}
    with bound_registry(pax_registry):
        state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        rows = {
            str(r["planet"]): int(r["influence"])
            for r in agenda_phase.voting_planets(state, pax_registry, "p1")
        }
        assert rows[zero] == 1  # 0 influence still casts 1
        assert rows[mecatol_planet] == 2  # Mecatol Rex: 1 + 1 additional
        state = agenda_phase.abstain(state, pax_registry, "p3")  # p3 votes before p1
        state = agenda_phase.cast_vote(state, pax_registry, "p1", "p1", [zero, mecatol_planet])
    assert state.agenda is not None
    assert state.agenda.votes["p1"].votes == 3  # 1 (zero) + 2 (Mecatol), not influence sums


@pax_ruling("C_agendas/representative-government/2")
def test_pax_representative_government_shard_never_adds_votes(
    pax_registry: StaticDataRegistry,
) -> None:
    """2: the Shard of the Throne never adds its two votes while the law is For; without
    the law the same Shard really would add them (the block is the law's)."""
    state = _agenda_state(
        pax_registry, card="secret", owners=_by_planet(_three_planets(pax_registry))
    )
    state.players["p1"].relics = ["shard"]
    with bound_registry(pax_registry):
        assert agenda_phase.extra_votes(state, pax_registry, "p1", base_votes=3) == 2
        state.decks.agenda_laws = {"rep_govt": "for"}
        assert agenda_phase.extra_votes(state, pax_registry, "p1", base_votes=3) == 0


# =========================================================================================
# T-0371: Research Grant Reallocation rulings 1, 3, 4
# =========================================================================================


def _grant_elect(state: GameState, registry: StaticDataRegistry) -> GameState:
    """Reveal the grant card and elect p1 (p3+p1 vote p1; p2 votes p2)."""
    state = agenda_phase.reveal_agenda(state, registry, "p2")
    for pid in agenda_phase.vote_order(state):
        outcome = "p2" if pid == "p2" else "p1"
        state = agenda_phase.cast_vote(state, registry, pid, outcome, [_planet_of(state, pid)])
    return agenda_phase.confirm_outcome(state, registry, "p2")


def _grant_state(pax_registry: StaticDataRegistry) -> tuple[GameState, str, str]:
    """(state, specialty planet of p1, a 1-prerequisite tech of that specialty's colour)."""
    owners = _by_planet(_three_planets(pax_registry))
    planet = next(
        pid for pid in sorted(pax_registry.planets)
        if pid not in owners and pax_registry.planets[pid].tech_specialties
    )
    color = str((pax_registry.planets[planet].tech_specialties or [""])[0]).upper()
    tile = next(sid for sid, t in sorted(pax_registry.systems.items()) if planet in t.planets)
    tech_id = next(
        tid for tid, tech in sorted(pax_registry.technologies.items())
        if not tech.faction
        and technology.tech_color(tech) == color
        and sum(technology.prerequisites(tech).values()) == 1
    )
    state = _agenda_state(pax_registry, card="grant_reallocation", owners=owners)
    state.systems["103"] = SystemState(position="103", system_id=tile, planet_owners={planet: "p1"})
    state.players["p3"].trade_goods = 10
    return state, planet, tech_id


@pax_ruling("C_agendas/research-grant-reallocation/1")
def test_pax_research_grant_normal_research_costs_no_resources(
    pax_registry: StaticDataRegistry,
) -> None:
    """1: the elected player researches a non-faction technology NORMALLY - prerequisites
    apply (researching without a skip is refused), a specialty planet or AI Development
    Algorithm may skip them, and the research itself costs no resources."""
    state, planet, tech_id = _grant_state(pax_registry)
    state.players["p1"].trade_goods = 5
    with bound_registry(pax_registry):
        state = _grant_elect(state, pax_registry)
        offer = _offers_for(state, "p1")[0]
        with pytest.raises(ValueError):  # the prerequisite is missing and no skip was offered
            triggers.accept_offer(state, "p1", offer.id, {"research": {"tech": tech_id}})
        assert tech_id not in state.players["p1"].technologies
        offer = _offers_for(state, "p1")[0]  # still open after the refused answer
        state = triggers.accept_offer(
            state, "p1", offer.id, {"research": {"tech": tech_id, "skips": [planet]}}
        )
    assert tech_id in state.players["p1"].technologies
    assert planet in state.players["p1"].exhausted_planets  # the specialty skip was used
    assert state.players["p1"].trade_goods == 5  # the research itself cost nothing

    # The AI Development Algorithm skip, on a unit upgrade that needs its prerequisite.
    state, _planet, _tech = _grant_state(pax_registry)
    unit_tech = next(
        tid for tid, tech in sorted(pax_registry.technologies.items())
        if not tech.faction
        and technology.UNIT_UPGRADE in tech.types
        and sum(technology.prerequisites(tech).values()) == 2
    )
    needed_color = next(iter(technology.prerequisites(pax_registry.technologies[unit_tech])))
    owned_prereq = _tech_of_color(pax_registry, needed_color, unit_tech)
    state.players["p1"].technologies = ["aida", owned_prereq]
    state.players["p1"].trade_goods = 5
    with bound_registry(pax_registry):
        state = _grant_elect(state, pax_registry)
        offer = _offers_for(state, "p1")[0]
        state = triggers.accept_offer(
            state, "p1", offer.id, {"research": {"tech": unit_tech, "skips": ["aida"]}}
        )
    assert unit_tech in state.players["p1"].technologies
    assert "aida" in state.players["p1"].exhausted_technologies
    assert state.players["p1"].trade_goods == 5


@pax_ruling("C_agendas/research-grant-reallocation/3")
def test_pax_research_grant_may_research_nothing(
    pax_registry: StaticDataRegistry,
) -> None:
    """3: the elected player may research nothing - they forfeit only their own free
    research (no technology, no payment, and no offer reaches the other top voter)."""
    state, _planet, _tech = _grant_state(pax_registry)
    state.players["p1"].trade_goods = 5
    with bound_registry(pax_registry):
        state = _grant_elect(state, pax_registry)
        offer = _offers_for(state, "p1")[0]
        state = triggers.accept_offer(state, "p1", offer.id, {"research": {"tech": None}})
    assert state.players["p1"].technologies == []
    assert state.players["p1"].trade_goods == 5
    assert _offers_for(state, "p3") == []  # the other top voter is not asked to pay for nothing
    assert state.players["p3"].technologies == []


def test_pax_research_grant_nekro_gains_tokens_instead(
    pax_registry: StaticDataRegistry,
) -> None:
    """Propagation replaces the grant's research: the Nekro gains command tokens."""
    state, _planet, _tech_id = _grant_state(pax_registry)
    with bound_registry(pax_registry):
        state = _grant_elect(state, pax_registry)
    state.players["p1"].faction = "nekro"
    state.players["p1"].fleet_cc = 0
    state.players["p1"].cc_reinf = 5
    with bound_registry(pax_registry):
        offer = _offers_for(state, "p1")[0]
        state = triggers.accept_offer(state, "p1", offer.id, {"research": {}})
        token_offer = next(
            o for o in _offers_for(state, "p1") if "Propagation" in o.label
        )
        state = triggers.accept_offer(
            state,
            "p1",
            token_offer.id,
            {"token_1": "fleet", "token_2": "fleet", "token_3": "fleet"},
        )
    assert state.players["p1"].technologies == []
    assert state.players["p1"].cc_reinf == 2 and state.players["p1"].fleet_cc == 3
    assert _offers_for(state, "p3") == []  # nobody gets a technology none researched


@pax_ruling("C_agendas/research-grant-reallocation/4")
def test_pax_research_grant_other_top_voter_pays_or_is_skipped(
    pax_registry: StaticDataRegistry,
) -> None:
    """4: the other top voter pays 2 TG per prerequisite to gain the researched technology;
    the offer is skipped when they already own it or cannot pay."""
    def run(other_setup: Callable[[GameState, str], None]) -> tuple[GameState, str]:
        state, planet, tech_id = _grant_state(pax_registry)
        other_setup(state, tech_id)
        with bound_registry(pax_registry):
            state = _grant_elect(state, pax_registry)
            offer = _offers_for(state, "p1")[0]
            state = triggers.accept_offer(
                state, "p1", offer.id, {"research": {"tech": tech_id, "skips": [planet]}}
            )
        return state, tech_id

    # Pays: 10 TG - 2 (one prerequisite) and gains the technology.
    paid, tech_id = run(lambda s, _t: None)
    with bound_registry(pax_registry):
        offer = _offers_for(paid, "p3")[0]
        paid = triggers.accept_offer(paid, "p3", offer.id, {"pay": "yes"})
    assert tech_id in paid.players["p3"].technologies
    assert paid.players["p3"].trade_goods == 8

    # Already owns it: no offer, no payment.
    owned, tech_id = run(lambda s, t: s.players["p3"].technologies.append(t))
    assert _offers_for(owned, "p3") == []
    assert owned.players["p3"].trade_goods == 10

    # Cannot pay (1 TG < 2): no offer, no technology.
    broke, tech_id = run(lambda s, _t: setattr(s.players["p3"], "trade_goods", 1))
    assert _offers_for(broke, "p3") == []
    assert tech_id not in broke.players["p3"].technologies
    assert broke.players["p3"].trade_goods == 1


# =========================================================================================
# T-0371: Search Warrant rulings 1-4 (5 is covered by the agendas_3 flow test)
# =========================================================================================


def _warrant_elect_p1(
    pax_registry: StaticDataRegistry, votes: list[tuple[str, str]]
) -> GameState:
    """State with p1 at 3 scored secrets; reveal the warrant and cast ``votes`` (pid, outcome)."""
    state = _agenda_state(
        pax_registry, card="warrant", owners=_by_planet(_three_planets(pax_registry))
    )
    state.decks.secret_objective_deck = [
        "drive_the_debate", "form_a_bond", "amass_wealth", "diversify",
    ]
    state.players["p1"].scored_secrets = ["score_a", "score_b", "score_c"]
    with bound_registry(pax_registry):
        state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        for pid in agenda_phase.vote_order(state):
            outcome = dict(votes)[pid]
            if outcome == "abstain":
                state = agenda_phase.abstain(state, pax_registry, pid)
            else:
                state = agenda_phase.cast_vote(
                    state, pax_registry, pid, outcome, [_planet_of(state, pid)]
                )
        state = agenda_phase.confirm_outcome(state, pax_registry, "p2")
    return state


@pax_ruling(
    "C_agendas/search-warrant/1",
    "C_agendas/search-warrant/2",
    "C_agendas/search-warrant/3",
)
def test_pax_search_warrant_three_scored_draws_revealed_and_returns(
    pax_registry: StaticDataRegistry,
) -> None:
    """1: a player with three scored secrets may draw more; the excess returns shuffled
    into the deck. 2: the drawn cards are in hand (revealed) before the owner chooses
    which to return. 3: Drive the Debate drawn this way cannot be scored immediately -
    it sits in hand unscored after the resolution."""
    from src.core import secret_objectives
    from src.core.hooks import agendas_directives as official

    state = _warrant_elect_p1(
        pax_registry, [("p3", "p1"), ("p1", "p1"), ("p2", "p1")]
    )
    with bound_registry(pax_registry):
        # 1+2 (when elected): both drawn cards are already in hand before any return
        # choice, and the return form offers the whole hand (drawn cards included).
        assert state.players["p1"].private.secret_objectives == [
            "drive_the_debate", "form_a_bond",
        ]
        (form,) = official._return_inputs(state, pax_registry, "p1", {})  # noqa: SLF001
        assert [o["value"] for o in form["options"]] == ["drive_the_debate", "form_a_bond"]
        take_offer = _offers_for(state, "p2")[0]  # the token holder may take instead
        state = triggers.accept_offer(state, "p2", take_offer.id, {"objectives": []})
        # 1 (second half): the returned excess went back into the (shuffled) deck.
        assert {"drive_the_debate", "form_a_bond"} <= set(state.decks.secret_objective_deck)
        # 2 (later): a secret drawn by another effect afterwards is likewise revealed
        # (public) before the player chooses any return (mirrors the tirules warrant test).
        from src.api import web_agenda

        drawn = secret_objectives.draw_to_hand(state, "p1")
        assert drawn is not None
        assert web_agenda.revealed_secrets(state)["p1"] == [drawn]
        secret_objectives.discard_unscored(state, "p1", drawn)  # the excess goes back
        assert drawn in state.decks.secret_objective_deck
        assert state.players["p1"].private.secret_objectives == []
    # 3: Drive the Debate was never scored by this draw.
    assert state.players["p1"].scored_secrets == ["score_a", "score_b", "score_c"]


@pax_ruling("C_agendas/search-warrant/4")
def test_pax_search_warrant_token_holder_and_the_no_other_voter_case(
    pax_registry: StaticDataRegistry,
) -> None:
    """4: the token holder is the non-elected player with the most votes for the elected
    player; when nobody else voted for them, no token is placed."""
    from src.core import law_tokens

    with bound_registry(pax_registry):
        state = _warrant_elect_p1(
            pax_registry, [("p3", "p1"), ("p1", "p1"), ("p2", "p1")]
        )
        assert state.decks.agenda_laws.get("warrant") == "p1"
        assert law_tokens.tokens(state, "warrant") == {"p2": 1}  # p2: most votes for p1

        alone = _warrant_elect_p1(
            pax_registry, [("p3", "abstain"), ("p1", "p1"), ("p2", "p2")]
        )
        assert alone.decks.agenda_laws.get("warrant") == "p1"
        assert law_tokens.tokens(alone, "warrant") == {}  # nobody else voted for p1


# =========================================================================================
# T-0371: Seed of an Empire rulings 1-2
# =========================================================================================


def _seed_state(
    pax_registry: StaticDataRegistry, *, vp: dict[str, int], extra: dict[str, int]
) -> GameState:
    """Seed card, the given VPs, and extra 1-influence planets per player in system 101."""
    from src.core.planet_stats import influence_of

    owners = _by_planet(_three_planets(pax_registry))
    state = _agenda_state(pax_registry, card="seed_empire", owners=owners)
    used = set(owners)
    spare = [
        pid for pid in sorted(pax_registry.planets)
        if pid not in used and influence_of(GameState(), pax_registry, pid) == 1
    ]
    for pid, count in extra.items():
        for planet_id in spare[:count]:
            state.systems["101"].planet_owners[planet_id] = pid
        spare = spare[count:]
    for pid, points in vp.items():
        state.players[pid].victory_points = points
    return state


def _seed_vote_for(state: GameState, registry: StaticDataRegistry) -> GameState:
    state = agenda_phase.reveal_agenda(state, registry, "p2")
    for pid in agenda_phase.vote_order(state):
        planets = [p for p, o in state.systems["101"].planet_owners.items() if o == pid]
        state = agenda_phase.cast_vote(state, registry, pid, "for", planets)
    return agenda_phase.confirm_outcome(state, registry, "p2")


@pax_ruling("C_agendas/seed-of-an-empire/1")
def test_pax_seed_speaker_chooses_among_the_tied_and_only_the_chosen_gains(
    pax_registry: StaticDataRegistry,
) -> None:
    """1: tied for the most (For) or fewest (Against) VP - the speaker chooses among
    them and only the chosen player gains the point."""
    # Most-VP tie p1/p2 at 5: the speaker (p2) picks p1; p2 gains nothing.
    state = _seed_state(pax_registry, vp={"p1": 5, "p2": 5, "p3": 1}, extra={})
    with bound_registry(pax_registry):
        state = _seed_vote_for(state, pax_registry)
        offer = _offers_for(state, "p2")[0]  # the agenda speaker's tie choice
        state = triggers.accept_offer(state, "p2", offer.id, {"winner": "p1"})
        state = _answer_all_single(state, pax_registry)
    assert state.players["p1"].victory_points == 6
    assert state.players["p2"].victory_points == 5
    assert state.players["p3"].victory_points == 1
    assert state.speaker_id == "p1"

    # Fewest-VP tie p2/p3 at 1 (Against): the speaker picks p3; p2 gains nothing.
    state = _seed_state(pax_registry, vp={"p1": 5, "p2": 1, "p3": 1}, extra={})
    state.decks.action_card_deck = ["ac1", "ac2", "ac3"]
    with bound_registry(pax_registry):
        state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        state = agenda_phase.cast_vote(
            state, pax_registry, "p3", "against", [_planet_of(state, "p3")]
        )
        state = agenda_phase.abstain(state, pax_registry, "p1")
        state = agenda_phase.cast_vote(
            state, pax_registry, "p2", "against", [_planet_of(state, "p2")]
        )
        state = agenda_phase.confirm_outcome(state, pax_registry, "p2")
        offer = _offers_for(state, "p2")[0]
        state = triggers.accept_offer(state, "p2", offer.id, {"winner": "p3"})
        state = _answer_all_single(state, pax_registry)
    assert state.players["p3"].victory_points == 2
    assert state.players["p2"].victory_points == 1


@pax_ruling("C_agendas/seed-of-an-empire/2")
def test_pax_seed_notes_go_most_to_fewest_votes_ties_keep_vote_order(
    pax_registry: StaticDataRegistry,
) -> None:
    """2: the winner's notes go from the most votes to the fewest; with ONE note to give,
    the receiver is the top of that ranking - vote order breaks an equal-vote tie."""

    def sole_note_winner(extra: dict[str, int]) -> str:
        owners_vp = {"p1": 5, "p2": 3, "p3": 1}
        state = _seed_state(pax_registry, vp=owners_vp, extra=extra)
        state.players["p1"].private.promissory_notes = ["grn_an"]  # one note to give
        with bound_registry(pax_registry):
            state = _seed_vote_for(state, pax_registry)
            state = _answer_all_single(state, pax_registry)
        for pid in ("p2", "p3"):
            if "grn_an" in state.players[pid].private.promissory_notes:
                assert state.players["p1"].private.promissory_notes == []
                return pid
        raise AssertionError("nobody received the note")

    # p2 and p3 both cast 2 votes (p3: two 1-influence planets): p3 is earlier in the
    # vote order (p3, p1, p2 from speaker p2), so p3 receives the sole note.
    assert sole_note_winner({"p3": 1}) == "p3"
    # p2 casts 3 votes against p3's 1: most-to-fewest wins over the vote order.
    assert sole_note_winner({"p2": 1}) == "p2"


# =========================================================================================
# T-0371: Shared Research rulings 1-2
# =========================================================================================


@pax_ruling("C_agendas/shared-research/1")
def test_pax_shared_research_token_comes_from_reinforcements_only(
    pax_registry: StaticDataRegistry,
) -> None:
    """1: the Against token comes from the giver's reinforcements; a giver with none
    (p3, cc_reinf=0) has nothing taken and no token is taken from their command sheet."""
    from src.core import state_grid

    state = _agenda_state(
        pax_registry, card="shared_research", owners=_against_owners(pax_registry)
    )
    state.systems["102"] = SystemState(position="102", system_id="42")  # nebula anomaly
    state.systems["103"] = SystemState(position="103", system_id="41")  # gravity rift
    state.players["p2"].cc_reinf = 4
    state.players["p3"].cc_reinf = 0
    state.players["p3"].tactical_cc = 2
    state.players["p3"].fleet_cc, state.players["p3"].strategic_cc = 1, 1
    sheet_before = (
        state.players["p3"].tactical_cc, state.players["p3"].fleet_cc,
        state.players["p3"].strategic_cc, state.players["p3"].cc_reinf,
    )
    grid = state_grid.grid_from_state(state, pax_registry)
    board_graph.bind_grid_provider(lambda: grid)
    try:
        with bound_registry(pax_registry):
            state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
            for pid, outcome in (("p3", "against"), ("p1", "for"), ("p2", "against")):
                state = agenda_phase.cast_vote(
                    state, pax_registry, pid, outcome, [_planet_of(state, pid)]
                )
            state = agenda_phase.confirm_outcome(state, pax_registry, "p2")
            offers = _offers_for(state, "p1")  # placements for the top "For" voter
            assert len(offers) == 1  # only p2's token is placed - p3 has no reinforcements
            state = triggers.accept_offer(state, "p1", offers[0].id, {"position": "102"})
    finally:
        board_graph.bind_grid_provider(None)
    assert state.players["p2"].cc_reinf == 3
    assert "p2" in state.systems["102"].command_tokens
    assert (
        state.players["p3"].tactical_cc, state.players["p3"].fleet_cc,
        state.players["p3"].strategic_cc, state.players["p3"].cc_reinf,
    ) == sheet_before
    placed = [pid for s in state.systems.values() for pid in s.command_tokens]
    assert "p3" not in placed


@pax_ruling("C_agendas/shared-research/2")
def test_pax_shared_research_active_player_waives_anomalies_except_frontier(
    pax_registry: StaticDataRegistry,
) -> None:
    """2: during their own tactical action the active player decides whether an anomaly
    affects movement - an anomaly holding a frontier token still does; others waive it."""
    from src.core.game_state import TacticalStep

    state = _agenda_state(
        pax_registry, card="shared_research", owners=_by_planet(_three_planets(pax_registry))
    )
    state.decks.agenda_laws["shared_research"] = "for"
    state.phase = Phase.ACTION
    state.active_player_id = "p1"
    state.tactical_step = TacticalStep.MOVEMENT
    state.systems["102"] = SystemState(position="102", system_id="42")  # nebula
    state.systems["102"].frontier_token = True
    state.systems["103"] = SystemState(position="103", system_id="41")  # gravity rift
    with bound_registry(pax_registry):
        def waives(pid: str, position: str) -> bool:
            return rules_hooks.permits(
                rules_hooks.POINT_MOVEMENT_IGNORE_ANOMALIES, state, pid,
                {"position": position},
            )

        assert waives("p1", "103") is True  # the active player waives a plain anomaly
        assert waives("p1", "102") is False  # ... but not one holding a frontier token
        assert waives("p2", "103") is False  # only the active player decides


# =========================================================================================
# T-0371: Swords to Plowshares rulings 1-5
# =========================================================================================


@pax_ruling(
    "C_agendas/swords-to-plowshares/2",
    "C_agendas/swords-to-plowshares/3",
    "C_agendas/swords-to-plowshares/4",
)
def test_pax_swords_for_mechs_neutral_and_rounding_down(
    pax_registry: StaticDataRegistry,
) -> None:
    """2: mechs are ignored by the For. 3: neutral infantry are unaffected. 4: half the
    infantry per planet is removed rounding DOWN - three lose one, one keeps its infantry."""
    from src.core.neutral import NEUTRAL_PLAYER_ID

    state = _agenda_state(
        pax_registry, card="plowshares", owners=_by_planet(_three_planets(pax_registry))
    )
    system = state.systems["101"]
    unit_ops.place_units(state, system, _planet_of(state, "p1"), "p1", "infantry", 3)
    unit_ops.place_units(state, system, _planet_of(state, "p1"), "p1", "mech", 2)
    unit_ops.place_units(state, system, _planet_of(state, "p2"), "p2", "infantry", 2)
    unit_ops.place_units(state, system, _planet_of(state, "p3"), "p3", "infantry", 1)
    neutral_planet = next(
        pid for pid in sorted(pax_registry.planets)
        if pid not in system.planet_owners
    )
    neutral_tile = next(
        sid for sid, t in sorted(pax_registry.systems.items()) if neutral_planet in t.planets
    )
    state.systems["102"] = SystemState(
        position="102", system_id=neutral_tile,
        planet_units={neutral_planet: {NEUTRAL_PLAYER_ID: {"infantry": 2}}},
    )
    with bound_registry(pax_registry):
        state = _resolve_pax(state, pax_registry)

    def units(pid: str, base: str) -> int:
        return (
            state.systems["101"].planet_units[_planet_of(state, pid)]
            .get(pid, {}).get(base, 0)
        )

    assert units("p1", "infantry") == 2 and units("p1", "mech") == 2  # 4: floor(3/2)=1 lost
    assert units("p2", "infantry") == 1
    assert units("p3", "infantry") == 1  # 4: a planet with one infantry keeps it
    assert state.systems["102"].planet_units[neutral_planet][NEUTRAL_PLAYER_ID] == {
        "infantry": 2
    }  # 3: neutral infantry untouched
    assert state.players["p1"].trade_goods == 1
    assert state.players["p2"].trade_goods == 1
    assert state.players["p3"].trade_goods == 0


@pax_ruling("C_agendas/swords-to-plowshares/1")
def test_pax_swords_for_all_trade_goods_gained_together(
    pax_registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    """1: all trade goods are gained together in ONE gain (so Mentak's Pillage triggers
    once per affected neighbour, not once per planet)."""
    state = _agenda_state(
        pax_registry, card="plowshares", owners=_by_planet(_three_planets(pax_registry))
    )
    extra_planet = next(
        pid for pid in sorted(pax_registry.planets)
        if pid not in state.systems["101"].planet_owners
    )
    extra_tile = next(
        sid for sid, t in sorted(pax_registry.systems.items()) if extra_planet in t.planets
    )
    state.systems["102"] = SystemState(
        position="102", system_id=extra_tile, planet_owners={extra_planet: "p1"}
    )
    unit_ops.place_units(state, state.systems["101"], _planet_of(state, "p1"), "p1", "infantry", 2)
    unit_ops.place_units(state, state.systems["102"], extra_planet, "p1", "infantry", 3)
    gains: list[tuple[str, int]] = []
    real_gain = economy.gain_trade_goods

    def spy(st: Any, pid: str, amount: int, *, cause: str = "") -> None:
        gains.append((pid, amount))
        real_gain(st, pid, amount, cause=cause)

    monkeypatch.setattr(economy, "gain_trade_goods", spy)
    with bound_registry(pax_registry):
        state = _resolve_pax(state, pax_registry)
    assert gains == [("p1", 2)]  # floor(2/2) + floor(3/2) paid in a single gain


@pax_ruling("C_agendas/swords-to-plowshares/5")
def test_pax_swords_against_only_top_voter_places_on_each_planet(
    pax_registry: StaticDataRegistry,
) -> None:
    """5: Against - only the top "Against" voter (p2) places the infantry, one on EACH
    planet they control; the other Against voter (p3) places nothing."""
    state = _agenda_state(
        pax_registry, card="plowshares", owners=_against_owners(pax_registry)
    )
    extra_planet = next(
        pid for pid in sorted(pax_registry.planets)
        if pid not in state.systems["101"].planet_owners
    )
    extra_tile = next(
        sid for sid, t in sorted(pax_registry.systems.items()) if extra_planet in t.planets
    )
    state.systems["102"] = SystemState(
        position="102", system_id=extra_tile, planet_owners={extra_planet: "p2"}
    )
    with bound_registry(pax_registry):
        state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        for pid, outcome, planets in _against_votes(state):
            state = agenda_phase.cast_vote(state, pax_registry, pid, outcome, planets)
        state = _answer_all_single(
            agenda_phase.confirm_outcome(state, pax_registry, "p2"), pax_registry
        )
    assert state.systems["101"].planet_units[_planet_of(state, "p2")]["p2"]["infantry"] == 1
    assert state.systems["102"].planet_units[extra_planet]["p2"]["infantry"] == 1
    assert state.systems["101"].planet_units.get(_planet_of(state, "p3"), {}).get("p3", {}) == {}
    assert state.systems["101"].planet_units.get(_planet_of(state, "p1"), {}).get("p1", {}) == {}


# =========================================================================================
# T-0371: Wormhole Research rulings 2-4
# =========================================================================================


def _wh_research_state(pax_registry: StaticDataRegistry) -> tuple[GameState, str, str]:
    """(state, specialty planet of p1, 1-prerequisite tech of its colour); p1 has a
    cruiser in an alpha system, so the card's cap for p1 is one prerequisite."""
    owners = _by_planet(_three_planets(pax_registry))
    planet = next(
        pid for pid in sorted(pax_registry.planets)
        if pid not in owners and pax_registry.planets[pid].tech_specialties
    )
    color = str((pax_registry.planets[planet].tech_specialties or [""])[0]).upper()
    tile = next(sid for sid, t in sorted(pax_registry.systems.items()) if planet in t.planets)
    tech_id = next(
        tid for tid, tech in sorted(pax_registry.technologies.items())
        if not tech.faction
        and technology.tech_color(tech) == color
        and sum(technology.prerequisites(tech).values()) == 1
    )
    state = _agenda_state(pax_registry, card=WHRESEARCH, owners=owners)
    state.systems["103"] = SystemState(
        position="103", system_id=ALPHA, space_units={"p1": {"cruiser": 1}}
    )
    state.systems["105"] = SystemState(
        position="105", system_id=BETA, space_units={"p1": {"cruiser": 1}}
    )  # alpha+beta: the card's cap for p1 is two prerequisites
    state.systems["104"] = SystemState(
        position="104", system_id=tile, planet_owners={planet: "p1"}
    )
    state.players["p1"].trade_goods = 3
    state.decks.agenda_deck = [WHRESEARCH, "mutiny"]  # harmless second agenda for the phase end
    return state, planet, tech_id


def _wh_finish_phase(state: GameState, registry: StaticDataRegistry) -> GameState:
    """Play out the phase's second agenda so Ready Planets (end of agenda phase) happens."""
    state = agenda_phase.continue_agenda(state, registry, state.speaker_id or "p2")
    state = agenda_phase.reveal_agenda(state, registry, state.speaker_id or "p2")
    state = _resolve_current(state, registry)
    return agenda_phase.continue_agenda(state, registry, state.speaker_id or "p2")


def _wh_for_votes(state: GameState, registry: StaticDataRegistry) -> GameState:
    state = agenda_phase.reveal_agenda(state, registry, "p2")
    for pid, outcome, planets in _for_votes(state):
        state = agenda_phase.cast_vote(state, registry, pid, outcome, planets)
    return agenda_phase.confirm_outcome(state, registry, "p2")


@pax_ruling("C_agendas/wormhole-research/2")
def test_pax_wormhole_research_prerequisites_and_both_skips(
    pax_registry: StaticDataRegistry,
) -> None:
    """2: prerequisites still apply (no skip -> refused); a specialty planet skips one
    and readies at the end of the agenda phase, AI Development Algorithm skips one on a
    unit upgrade and does NOT ready."""
    state, planet, tech_id = _wh_research_state(pax_registry)
    with bound_registry(pax_registry):
        state = _wh_for_votes(state, pax_registry)
        offer = _offers_for(state, "p1")[0]
        with pytest.raises(ValueError):
            triggers.accept_offer(state, "p1", offer.id, {"research": {"tech": tech_id}})
        assert tech_id not in state.players["p1"].technologies
        offer = _offers_for(state, "p1")[0]
        state = triggers.accept_offer(
            state, "p1", offer.id, {"research": {"tech": tech_id, "skips": [planet]}}
        )
        assert planet in state.players["p1"].exhausted_planets  # exhausted for the skip
        state = _answer_all_single(state, pax_registry)
        state = _wh_finish_phase(state, pax_registry)
    assert tech_id in state.players["p1"].technologies
    assert state.players["p1"].trade_goods == 3  # the research cost nothing
    assert planet not in state.players["p1"].exhausted_planets  # readied at phase end

    # AI Development Algorithm: skips the last prerequisite of a unit upgrade, stays exhausted.
    state, _planet, _tech = _wh_research_state(pax_registry)
    unit_tech = next(
        tid for tid, tech in sorted(pax_registry.technologies.items())
        if not tech.faction
        and technology.UNIT_UPGRADE in tech.types
        and sum(technology.prerequisites(tech).values()) == 2
    )
    needed_color = next(iter(technology.prerequisites(pax_registry.technologies[unit_tech])))
    state.players["p1"].technologies = [
        "aida", _tech_of_color(pax_registry, needed_color, unit_tech)
    ]
    with bound_registry(pax_registry):
        state = _wh_for_votes(state, pax_registry)
        offer = _offers_for(state, "p1")[0]
        state = triggers.accept_offer(
            state, "p1", offer.id, {"research": {"tech": unit_tech, "skips": ["aida"]}}
        )
        state = _answer_all_single(state, pax_registry)
        state = _wh_finish_phase(state, pax_registry)
    assert unit_tech in state.players["p1"].technologies
    assert "aida" in state.players["p1"].exhausted_technologies  # does NOT ready


def test_pax_wormhole_research_nekro_gains_tokens(
    pax_registry: StaticDataRegistry,
) -> None:
    """Propagation replaces a Wormhole Research window (no chosen technology needed)."""
    state, _planet, _tech = _wh_research_state(pax_registry)
    with bound_registry(pax_registry):
        state = _wh_for_votes(state, pax_registry)
    state.players["p1"].faction = "nekro"
    state.players["p1"].cc_reinf = 5
    with bound_registry(pax_registry):
        offer = _offers_for(state, "p1")[0]
        state = triggers.accept_offer(state, "p1", offer.id, {"research": {}})
    assert any("Propagation" in o.label for o in _offers_for(state, "p1"))


@pax_ruling("C_agendas/wormhole-research/3")
def test_pax_wormhole_research_against_spares_saar_floating_factory(
    pax_registry: StaticDataRegistry,
) -> None:
    """3: the Saar player's Floating Factory (a space dock in the space area) is not
    destroyed by the Against clause - a space dock is not a ship; the cruiser beside it
    really is destroyed (the clause ran)."""
    state = _agenda_state(
        pax_registry, card=WHRESEARCH, owners=_against_owners(pax_registry)
    )
    state.players["p1"].faction = "saar"
    state.systems["103"] = SystemState(
        position="103", system_id=ALPHA,
        space_units={"p1": {"spacedock": 1, "cruiser": 1}},  # the dock floats in space
    )
    for pid in ("p2", "p3"):
        state.players[pid].tactical_cc, state.players[pid].fleet_cc = 1, 0
        state.players[pid].strategic_cc = 0
    with bound_registry(pax_registry):
        state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        for pid, outcome, planets in _against_votes(state):
            state = agenda_phase.cast_vote(state, pax_registry, pid, outcome, planets)
        state = _answer_all_single(
            agenda_phase.confirm_outcome(state, pax_registry, "p2"), pax_registry
        )
    assert state.systems["103"].space_units["p1"] == {"spacedock": 1}


@pax_ruling("C_agendas/wormhole-research/4")
def test_pax_wormhole_research_against_capacity_causes(
    pax_registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    """4 (PAX half): destroying the carrier drops capacity from 5 (carrier 4 +
    dreadnought 1) to 1, leaving 2 cargo units (fighter + infantry) with a real choice
    of excess - so a CAPACITY window (not a forced removal) must let the owner remove
    the excess, the space infantry with UnitCause.REMOVED (no destroyed effects). The
    PAX card destroys no fighters itself, so the ruling's fighter half has no PAX case;
    capacity removal is the central REMOVED path.

    The window is opened by the central post-step settle (``step_settle`` ->
    ``limits.enforce_limits`` -> ``capacity.open_capacity_check``) on the commit that
    closes the agenda reaction window - not by the destruction hook itself (which fires
    DURING resolution; an in-hook limit interrupt would strand the reaction queue).
    Every answer below goes through ``settle_step``, the server/bot commit path."""
    from src.core import capacity, offer_inputs, step_settle
    from src.core.game_state import WindowType
    from src.core.unit_ops import UnitCause

    def settle(s: GameState) -> GameState:
        return step_settle.settle_step(s, pax_registry, 0.0, "agenda:resolve")

    def answer_all(s: GameState) -> GameState:
        """Answer every pending offer, settling after each - the API commit path."""
        for _ in range(20):
            if not s.pending_offers:
                return s
            window = s.pending_window
            responder = window.current_responder if window is not None else None
            offer = next(
                (o for o in s.pending_offers if responder is None or o.player_id == responder),
                s.pending_offers[0],
            )
            hook = rules_hooks.hook_by_seq(offer.hook_seq)
            inputs = (
                hook.inputs(s, pax_registry, offer.player_id, offer.ctx)
                if hook is not None and hook.inputs is not None
                else []
            )
            s = settle(
                triggers.accept_offer(
                    s, offer.player_id, offer.id, offer_inputs.single_params(inputs)
                )
            )
        return s

    state = _agenda_state(
        pax_registry, card=WHRESEARCH, owners=_against_owners(pax_registry)
    )
    state.decks.agenda_deck = [WHRESEARCH, "mutiny"]  # a next agenda exists after this one
    state.systems["103"] = SystemState(
        position="103", system_id=ALPHA,
        space_units={"p1": {"carrier": 1, "dreadnought": 1, "fighter": 1, "infantry": 1}},
    )
    for pid in ("p2", "p3"):
        state.players[pid].tactical_cc, state.players[pid].fleet_cc = 1, 0
        state.players[pid].strategic_cc = 0
    causes: dict[str, UnitCause] = {}
    real_remove = unit_ops.remove_units

    def spy(st: Any, system: Any, zone: str, pid: str, base: str, n: int,
            cause: UnitCause = UnitCause.REMOVED, **kw: Any) -> int:
        causes[base] = cause
        return real_remove(st, system, zone, pid, base, n, cause, **kw)

    monkeypatch.setattr(unit_ops, "remove_units", spy)
    with bound_registry(pax_registry):
        state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        for pid, outcome, planets in _against_votes(state):
            state = agenda_phase.cast_vote(state, pax_registry, pid, outcome, planets)
        state = agenda_phase.confirm_outcome(state, pax_registry, "p2")
        offer = _offers_for(state, "p1")[0]  # destroy exactly one non-fighter ship
        state = settle(
            triggers.accept_offer(
                state, "p1", offer.id, {"ships": ["103|space|carrier|0"]}
            )
        )
        assert causes.get("carrier") is UnitCause.DESTROYED
        # Remaining offers (Against voters return a command token) are answered on the
        # same commit path; the settle of the last answer closes the reaction window
        # and the central limits check opens CAPACITY for the excess (cap 1, cargo 2).
        state = answer_all(state)
        assert state.pending_window is not None
        assert state.pending_window.window_type is WindowType.CAPACITY
        assert state.pending_window.context.get("position") == "103"
        assert state.pending_window.current_responder == "p1"
        state = capacity.resolve_capacity(state, pax_registry, "p1", {"infantry": 1})
    assert causes.get("infantry") is UnitCause.REMOVED
    assert state.systems["103"].space_units["p1"] == {"dreadnought": 1, "fighter": 1}
    # No window is stuck (in particular no REACTION left on a responder with no offers):
    # the agenda continues to its next step.
    assert state.pending_window is None
    assert state.suspended_window is None
    assert state.pending_offers == []
    with bound_registry(pax_registry):
        state = agenda_phase.continue_agenda(state, pax_registry, "p2")
    assert state.agenda is not None
    assert state.agenda.step is AgendaStep.REVEAL



