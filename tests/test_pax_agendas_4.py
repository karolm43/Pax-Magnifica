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
from tests.test_pax_ruling_coverage import pax_ruling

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
        assert accepted.exploration is not None
        assert accepted.exploration.player_id == "p1"
        current = accepted.exploration.current
        assert current is not None and current.planet == industrial  # the card was drawn
        assert accepted.players["p1"].exhausted_planets != exhausted  # the influence was paid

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
        assert plain.exploration is not None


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
        exploration.start_exploration(
            state, pax_registry, "p1", "113", [industrial, hazardous], positions=systems
        )
        # The costed planet comes first: nothing is queued until the player decides.
        assert state.exploration is None
        offer = next(o for o in state.pending_offers if o.player_id == "p1")
        state = triggers.accept_offer(state, "p1", offer.id, {"explore": "yes"})
        assert state.exploration is not None
        current = state.exploration.current
        assert current is not None and current.planet == industrial
        assert state.exploration.queue == [hazardous]  # the later planet kept its place

        # The free planet first: it is queued (and drawn) at once, the costed one waits behind it.
        other = state.clone()
        other.exploration = None
        other.pending_offers = []
        exploration.start_exploration(
            other, pax_registry, "p1", "115", [hazardous, industrial], positions=systems
        )
        assert other.exploration is not None
        drawn = other.exploration.current
        assert drawn is not None and drawn.planet == hazardous
        assert [o.player_id for o in other.pending_offers] == ["p1"]  # the costed planet waits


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
    state.decks.content_set = "pax-1.0"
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



