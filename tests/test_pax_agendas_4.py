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
    GameState,
    Phase,
    PlayerState,
    SystemState,
)
from src.core.hooks import agendas_pax_4
from src.core.registry import StaticDataRegistry
from tests.pax_kit import PaxCardCase, PaxRun, bound_registry, run_pax_case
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

# The batch's card ids.
REVOLUTION = "revolution"
AFFIRMATION = "absol_affirmation"
SPENDING = "absol_spending"
HYPERLANE = "absol_hyperlane"
PAX = "absol_pax"
SITES = "absol_sites"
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


# =========================================================================================
# Affirmation of Divine Right
# =========================================================================================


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


def test_affirmation_notes_at_the_end_of_the_strategy_phase(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _agenda_state(
        pax_registry, card=AFFIRMATION, owners=_by_planet(_three_planets(pax_registry))
    )
    _add_mecatol(state, pax_registry, "p1")
    state.decks.agenda_laws[AFFIRMATION] = "for"
    state.agenda = None  # the real end of the strategy phase: no agenda state at all
    state.phase = Phase.STRATEGY
    state.players["p2"].private.promissory_notes = ["grn_an"]
    with bound_registry(pax_registry):
        triggers.fire(state, GameEvent.PHASE, Moment.END, ctx={"phase": "strategy"})
        state = _answer_all_single(state, pax_registry)
    assert state.players["p1"].private.promissory_notes == ["grn_an"]
    assert state.players["p2"].private.promissory_notes == []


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
    # while the law is For, a player cannot receive their own colour's Ceasefire
    with bound_registry(pax_registry):
        assert not promissory_notes.can_receive(state, "p1", "p1_cf")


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
    assert state.exploration is not None
    assert state.exploration.player_id == "p2"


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


def test_preservation_charges_for_exploring_industrial_and_cultural_planets(
    pax_registry: StaticDataRegistry,
) -> None:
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
        exhausted = list(state.players["p1"].exhausted_planets)
        exploration.start_exploration(state, pax_registry, "p1", "113", [industrial])
    assert state.exploration is not None
    assert state.exploration.player_id == "p1"
    assert state.players["p1"].exhausted_planets != exhausted  # the influence was paid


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
