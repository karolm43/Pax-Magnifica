"""PAX (Absol) agenda batch 0 (T-0122): the ten cards, each through the real agenda path.

One ``PaxCardCase`` per card (R67 Â§67.8 point 6): the same setup, vote and resolution run once in
an official game and once in a PAX game; the case asserts the official result, the Absol result
and that the two differ. The shared mechanics (top voter, notes in vote order, strategy card by
initiative) live in ``tests/test_agenda_tally.py``.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable
from typing import Any

import pytest

from src.core import (
    agenda_phase,
    agenda_tally,
    command_tokens,
    economy,
    exploration,
    offer_inputs,
    offers,
    rules_hooks,
    state_grid,
    technology,
    triggers,
    unit_ops,
    variants,
)
from src.core.game_state import AgendaPhaseState, GameState, Phase, PlayerState, SystemState
from src.core.registry import StaticDataRegistry
from src.core.unit_ops import UnitCause
from tests.pax_kit import PaxCardCase, PaxRun, run_pax_case
from tests.test_pax_ruling_coverage import pax_ruling

LAW = "revolution"


# --- Scenario helpers -------------------------------------------------------------------------


def _planet_by_influence(registry: StaticDataRegistry, want: int, used: set[str]) -> str:
    from src.core.planet_stats import influence_of

    empty = GameState()
    for pid in sorted(registry.planets):
        if pid not in used and influence_of(empty, registry, pid) == want:
            used.add(pid)
            return pid
    raise AssertionError(f"no free planet with influence {want}")


def _three_planets(registry: StaticDataRegistry) -> dict[str, str]:
    """p1 has the strongest planet, p2 middle, p3 weakest - no vote tie by accident."""
    used: set[str] = set()
    return {
        "p1": _planet_by_influence(registry, 3, used),
        "p2": _planet_by_influence(registry, 2, used),
        "p3": _planet_by_influence(registry, 1, used),
    }


def _by_planet(by_player: dict[str, str]) -> dict[str, str]:
    """``{player: planet}`` -> ``{planet: player}`` (the state keeps owners by planet)."""
    return {planet: pid for pid, planet in by_player.items()}


def _against_owners(registry: StaticDataRegistry) -> dict[str, str]:
    """p2 has the strongest planet and p3 the weakest: the Against side wins the vote."""
    used: set[str] = set()
    return _by_planet(
        {
            "p1": _planet_by_influence(registry, 2, used),
            "p2": _planet_by_influence(registry, 3, used),
            "p3": _planet_by_influence(registry, 1, used),
        }
    )


def _agenda_state(
    registry: StaticDataRegistry,
    *,
    card: str,
    owners: dict[str, str],
) -> GameState:
    """Three players (p1, p2, p3), speaker p2, and one system holding ``owners``."""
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
    state.decks.agenda_deck = [card, LAW]
    state.decks.agenda_deck_seeded = True
    state.decks.content_set = (
        "pax-1.0" if registry.content_set == variants.PAX else "official"
    )
    state.systems["101"] = SystemState(position="101", system_id="1", planet_owners=dict(owners))
    return state


def _planet_of(state: GameState, pid: str) -> str:
    owners = state.systems["101"].planet_owners
    return next(p for p, o in owners.items() if o == pid)


def _elect_p1_votes(state: GameState) -> list[tuple[str, str, list[str]]]:
    """Vote order p3, p1, p2: p1 is elected with the most votes (p2 second, p3 third)."""
    return [
        ("p3", "p1", [_planet_of(state, "p3")]),
        ("p1", "p1", [_planet_of(state, "p1")]),
        ("p2", "p2", [_planet_of(state, "p2")]),
    ]


def _all_for_p1_votes(state: GameState) -> list[tuple[str, str, list[str]]]:
    """Everyone votes for p1: p1 (3) is the top voter, p2 (2) the other top voter, p3 (1)."""
    return [
        ("p3", "p1", [_planet_of(state, "p3")]),
        ("p1", "p1", [_planet_of(state, "p1")]),
        ("p2", "p1", [_planet_of(state, "p2")]),
    ]


def _for_votes(state: GameState) -> list[tuple[str, str, list[str]]]:
    """p1 (3 votes) and p3 (1) vote For, p2 (2) Against - For wins with p1 as the top voter."""
    return [
        ("p3", "for", [_planet_of(state, "p3")]),
        ("p1", "for", [_planet_of(state, "p1")]),
        ("p2", "against", [_planet_of(state, "p2")]),
    ]


def _against_votes(state: GameState) -> list[tuple[str, str, list[str]]]:
    """p1 (3) votes For, p2 (2) and p3 (1) Against - Against wins with p2 as the top voter."""
    return [
        ("p3", "against", [_planet_of(state, "p3")]),
        ("p1", "for", [_planet_of(state, "p1")]),
        ("p2", "against", [_planet_of(state, "p2")]),
    ]


Answers = Callable[[GameState, StaticDataRegistry], GameState]


def _resolve(
    votes: Callable[[GameState], list[tuple[str, str, list[str]]]],
    answers: Answers | None = None,
) -> Callable[[Any], GameState]:
    """Act: reveal, cast the given votes, confirm the outcome, answer card decisions."""

    def act(game: Any) -> GameState:
        registry = game.registry
        state = agenda_phase.reveal_agenda(game.state, registry, "p2")
        for pid, outcome, planets in votes(state):
            state = agenda_phase.cast_vote(state, registry, pid, outcome, planets)
        state = agenda_phase.confirm_outcome(state, registry, "p2")
        if answers is not None:
            state = answers(state, registry)
        return state

    return act


def _answer(state: GameState, registry: StaticDataRegistry, params: dict[str, Any]) -> GameState:
    """Answers the first pending offer with ``params`` (one step of a multi-step card)."""
    offer = state.pending_offers[0]
    return triggers.accept_offer(state, offer.player_id, offer.id, params)


def _answer_all_single(state: GameState, registry: StaticDataRegistry) -> GameState:
    """Answers every pending offer with its first legal option (test shortcut, not the bot)."""
    for _ in range(20):
        if not state.pending_offers:
            return state
        window = state.pending_window
        responder = window.current_responder if window is not None else None
        offer = next(
            (o for o in state.pending_offers if responder is None or o.player_id == responder),
            state.pending_offers[0],
        )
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


# --- Archived Secret ---------------------------------------------------------------------------


def _setup_secret(state: GameState, registry: StaticDataRegistry) -> GameState:
    out = _agenda_state(registry, card="secret", owners=_by_planet(_three_planets(registry)))
    out.decks.secret_objective_deck = [
        "form_a_bond", "make_an_example", "amass_wealth", "diversify",
    ]
    out.players["p1"].private.promissory_notes = ["grn_an"]
    return out


def test_archived_secret(registry: StaticDataRegistry, pax_registry: StaticDataRegistry) -> None:
    """Absol: 2 secret objectives and 1 note to the other top voter; official: 1 objective."""

    def expect_official(run: PaxRun) -> None:
        assert len(run.after.players["p1"].private.secret_objectives) == 1
        assert run.after.players["p3"].private.promissory_notes == []

    def expect_pax(run: PaxRun) -> None:
        assert len(run.after.players["p1"].private.secret_objectives) == 2
        # p1 (the elected player and top voter) gives its only note to the other top voter (p3).
        assert run.after.players["p1"].private.promissory_notes == []
        assert run.after.players["p3"].private.promissory_notes == ["grn_an"]

    run_pax_case(
        _case(
            "agendas:secret",
            setup=_setup_secret,
            act=_resolve(_elect_p1_votes, _answer_all_single),
            expect_official=expect_official,
            expect_pax=expect_pax,
            outcome=lambda run: len(run.after.players["p1"].private.secret_objectives),
        ),
        official=registry,
        pax=pax_registry,
    )


# --- Armed Forces Standardization --------------------------------------------------------------


def _setup_standardization(state: GameState, registry: StaticDataRegistry) -> GameState:
    out = _agenda_state(
        registry, card="standardization", owners=_by_planet(_three_planets(registry))
    )
    out.players["p3"].private.promissory_notes = ["grn_an"]
    for pid in ("p1", "p2", "p3"):
        out.players[pid].cc_reinf = 12
    return out


def test_armed_forces_standardization(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """Absol adds the other top voter's note on top of the official 3/3/2 setting."""

    def pools(run: PaxRun) -> tuple[int, ...]:
        return tuple(
            command_tokens.pool_count(run.after, "p1", pool)
            for pool in ("tactical", "fleet", "strategic")
        )

    def expect_official(run: PaxRun) -> None:
        assert pools(run) == (3, 3, 2)
        assert run.after.players["p1"].private.promissory_notes == []

    def expect_pax(run: PaxRun) -> None:
        assert pools(run) == (3, 3, 2)
        # The other top voter for p1 (p3) gives the note.
        assert run.after.players["p1"].private.promissory_notes == ["grn_an"]
        assert run.after.players["p3"].private.promissory_notes == []

    run_pax_case(
        _case(
            "agendas:standardization",
            setup=_setup_standardization,
            act=_resolve(_elect_p1_votes, _answer_all_single),
            expect_official=expect_official,
            expect_pax=expect_pax,
            outcome=lambda run: len(run.after.players["p1"].private.promissory_notes),
        ),
        official=registry,
        pax=pax_registry,
    )


# --- Compensated Disarmament -------------------------------------------------------------------


def _setup_disarmament(state: GameState, registry: StaticDataRegistry) -> GameState:
    planets = _three_planets(registry)
    out = _agenda_state(registry, card="disarmament", owners=_by_planet(planets))
    system = out.systems["101"]
    target = planets["p1"]
    unit_ops.place_units(out, system, target, "p1", "infantry", 2, UnitCause.PLACED)
    unit_ops.place_units(out, system, target, "p1", "mech", 1, UnitCause.PLACED)
    unit_ops.place_units(out, system, target, "p2", "infantry", 1, UnitCause.PLACED)
    out.players["p2"].private.promissory_notes = ["grn_an"]
    return out


def _elect_planet_votes(state: GameState) -> list[tuple[str, str, list[str]]]:
    target = _planet_of(state, "p1")
    return [
        ("p3", target, [_planet_of(state, "p3")]),
        ("p1", target, [_planet_of(state, "p1")]),
        ("p2", target, [_planet_of(state, "p2")]),
    ]


def test_compensated_disarmament(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """Absol pays 2 TG per mech (official 1 per ground force) and adds the other voter's note."""

    def ground_forces(run: PaxRun) -> int:
        system = run.after.systems["101"]
        target = _planet_of(run.after, "p1")
        return sum(
            count
            for by_player in system.planet_units.get(target, {}).values()
            for count in by_player.values()
        )

    def expect_official(run: PaxRun) -> None:
        assert ground_forces(run) == 0
        assert run.after.players["p1"].trade_goods == 4  # 4 ground forces, 1 TG each
        assert run.after.players["p1"].private.promissory_notes == []

    def expect_pax(run: PaxRun) -> None:
        assert ground_forces(run) == 0
        assert run.after.players["p1"].trade_goods == 5  # 3 infantry + 2 for the mech
        assert run.after.players["p1"].private.promissory_notes == ["grn_an"]

    run_pax_case(
        _case(
            "agendas:disarmament",
            setup=_setup_disarmament,
            act=_resolve(_elect_planet_votes),
            expect_official=expect_official,
            expect_pax=expect_pax,
            outcome=lambda run: run.after.players["p1"].trade_goods,
        ),
        official=registry,
        pax=pax_registry,
    )


def _setup_disarmament_structure(
    state: GameState, registry: StaticDataRegistry
) -> GameState:
    out = _agenda_state(registry, card="disarmament", owners=_by_planet(_three_planets(registry)))
    out.players["p1"].faction = "titans"  # Hel-Titan: a structure that is also a ground force
    system = out.systems["101"]
    target = _planet_of(out, "p1")
    unit_ops.place_units(out, system, target, "p1", "pds", 1, UnitCause.PLACED)
    return out


def test_compensated_disarmament_structure_pays_nothing(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """A structure ground force is removed but pays no TG under the Absol text."""

    def tgs(run: PaxRun) -> int:
        return run.after.players["p1"].trade_goods

    def expect_official(run: PaxRun) -> None:
        assert tgs(run) == 1  # official counts every ground force

    def expect_pax(run: PaxRun) -> None:
        assert tgs(run) == 0  # the text counts infantry and mechs only

    run_pax_case(
        _case(
            "agendas:disarmament",
            setup=_setup_disarmament_structure,
            act=_resolve(_elect_planet_votes),
            expect_official=expect_official,
            expect_pax=expect_pax,
            outcome=tgs,
        ),
        official=registry,
        pax=pax_registry,
    )


# --- Swords to Plowshares ----------------------------------------------------------------------


def _setup_plowshares(state: GameState, registry: StaticDataRegistry) -> GameState:
    planets = _three_planets(registry)
    out = _agenda_state(registry, card="plowshares", owners=_by_planet(planets))
    system = out.systems["101"]
    for pid, count in (("p1", 3), ("p2", 2), ("p3", 1)):
        unit_ops.place_units(out, system, planets[pid], pid, "infantry", count, UnitCause.PLACED)
    return out


def test_swords_to_plowshares(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """Absol rounds the removed infantry DOWN (official rounds up) and pays 1 TG per removal."""

    def infantry(run: PaxRun) -> int:
        system = run.after.systems["101"]
        return sum(
            system.planet_units.get(_planet_of(run.after, pid), {})
            .get(pid, {})
            .get("infantry", 0)
            for pid in ("p1", "p2", "p3")
        )

    def expect_official(run: PaxRun) -> None:
        # ceil: p1 loses 2, p2 loses 1, p3 loses 1 -> 2 infantry left in all.
        assert infantry(run) == 2
        assert run.after.players["p1"].trade_goods == 2

    def expect_pax(run: PaxRun) -> None:
        # floor: p1 loses 1, p2 loses 1, p3 loses 0 -> 4 infantry left in all.
        assert infantry(run) == 4
        assert run.after.players["p1"].trade_goods == 1

    run_pax_case(
        _case(
            "agendas:plowshares",
            setup=_setup_plowshares,
            act=_resolve(_for_votes),
            expect_official=expect_official,
            expect_pax=expect_pax,
            outcome=infantry,
        ),
        official=registry,
        pax=pax_registry,
    )


def _explorable_by_influence(
    registry: StaticDataRegistry, want: int, used: set[str], trait: str = ""
) -> str:
    from src.core import exploration
    from src.core.planet_stats import influence_of

    empty = GameState()
    for pid in sorted(registry.planets):
        traits = exploration.planet_traits(registry, pid)
        if (
            pid not in used
            and influence_of(empty, registry, pid) == want
            and traits
            and (not trait or trait in traits)
        ):
            used.add(pid)
            return pid
    raise AssertionError(f"no free explorable planet with influence {want} ({trait})")


def _setup_plowshares_multi(state: GameState, registry: StaticDataRegistry) -> GameState:
    """p1 owns a cultural planet in each of two systems, with 2 infantry on each."""
    used: set[str] = set()
    planets = {
        "p1": _explorable_by_influence(registry, 3, used, "cultural"),
        "p2": _explorable_by_influence(registry, 2, used, "cultural"),
        "p3": _explorable_by_influence(registry, 1, used, "cultural"),
    }
    out = _agenda_state(registry, card="plowshares", owners=_by_planet(planets))
    second = _explorable_by_influence(registry, 2, used, "cultural")
    out.systems["202"] = SystemState(position="202", system_id="2")
    out.systems["202"].planet_owners[second] = "p1"
    unit_ops.place_units(
        out, out.systems["101"], planets["p1"], "p1", "infantry", 2, UnitCause.PLACED
    )
    unit_ops.place_units(out, out.systems["202"], second, "p1", "infantry", 2, UnitCause.PLACED)
    # A simple card so the test can resolve every drawn card: place 1 infantry on the planet.
    out.decks.exploration_deck["cultural"] = ["mo1", "mo2"]
    return out


def _explore_everything(state: GameState, registry: StaticDataRegistry) -> GameState:
    """Drive the multi-system queue: draw and resolve a card for every waiting planet."""
    del registry
    marker = rules_hooks.bound_registry()
    assert marker is not None
    while state.exploration is not None:
        ex = state.exploration
        if ex.current is not None:
            option = next(
                (o for o in exploration.options_for(state, marker) if o.enabled), None
            )
            if option is None:
                break
            state = exploration.resolve(state, marker, option.id)
        elif ex.queue:
            state = exploration.draw(state, marker, ex.queue[0])
        else:
            break
    return state


def _assert_no_exploration(run: PaxRun) -> None:
    assert run.after.exploration is None, "official Swords never explores"


def test_swords_to_plowshares_explores_planets_in_several_systems(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """T-0120: the top "For" voter's window queues and explores planets from different systems."""

    def p1_planets(state: GameState, player: str) -> list[str]:
        return [
            planet
            for system in state.systems.values()
            for planet, owner in system.planet_owners.items()
            if owner == player
        ]

    def expect_pax(run: PaxRun) -> None:
        ex = run.after.exploration
        assert ex is not None
        assert len(ex.log) == 2, "both queued planets were explored"
        assert {entry["planet"] for entry in ex.log} == set(p1_planets(run.after, "p1"))
        assert {ex.planet_positions[p] for p in p1_planets(run.after, "p1")} == {
            "101", "202"
        }
        # Mercenary Outfit placed 1 infantry on each explored planet (Swords left 1 of 2).
        for planet in p1_planets(run.after, "p1"):
            system = next(s for s in run.after.systems.values() if planet in s.planet_owners)
            assert system.planet_units[planet]["p1"]["infantry"] == 2

    result = run_pax_case(
        _case(
            "agendas:plowshares",
            setup=_setup_plowshares_multi,
            act=_resolve(_for_votes, _explore_everything),
            expect_official=lambda run: _assert_no_exploration(run),
            expect_pax=expect_pax,
            outcome=lambda run: bool(run.after.exploration and run.after.exploration.log),
        ),
        official=registry,
        pax=pax_registry,
    )
    assert result.pax.after.exploration is not None


def _setup_plowshares_against(state: GameState, registry: StaticDataRegistry) -> GameState:
    out = _agenda_state(
        registry, card="plowshares", owners=_against_owners(registry)
    )
    return out

def test_swords_to_plowshares_against(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """Absol: only the top "Against" voter places; official: every "Against" voter."""

    def placed_p3(run: PaxRun) -> int:
        return (
            run.after.systems["101"]
            .planet_units.get(_planet_of(run.after, "p3"), {})
            .get("p3", {})
            .get("infantry", 0)
        )

    def expect_official(run: PaxRun) -> None:
        assert placed_p3(run) == 1

    def expect_pax(run: PaxRun) -> None:
        # The top Against voter is p2; p3 placed nothing.
        assert placed_p3(run) == 0
        assert (
            run.after.systems["101"]
            .planet_units.get(_planet_of(run.after, "p2"), {})
            .get("p2", {})
            .get("infantry", 0)
        ) == 1

    run_pax_case(
        _case(
            "agendas:plowshares",
            setup=_setup_plowshares_against,
            act=_resolve(_against_votes),
            expect_official=expect_official,
            expect_pax=expect_pax,
            outcome=placed_p3,
        ),
        official=registry,
        pax=pax_registry,
    )


# --- Economic Equality -------------------------------------------------------------------------


def _setup_equality(state: GameState, registry: StaticDataRegistry) -> GameState:
    out = _agenda_state(
        registry, card="economic_equality", owners=_by_planet(_three_planets(registry))
    )
    out.players["p1"].trade_goods = 1
    out.players["p2"].trade_goods = 4
    out.players["p3"].trade_goods = 0
    return out


def test_economic_equality_for(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """Absol: all TG returned, commodity value 3, the top For voter replenishes."""

    def expect_official(run: PaxRun) -> None:
        assert run.after.players["p1"].trade_goods == 5  # official: return all, gain 5
        assert run.after.players["p2"].trade_goods == 5

    def expect_pax(run: PaxRun) -> None:
        players = run.after.players
        assert (players["p1"].trade_goods, players["p2"].trade_goods) == (0, 0)
        # The law gives everyone commodity value 3; the top For voter (p1) replenished.
        with BoundRegistry(pax_registry):
            assert economy.commodity_value(run.after, "p2") == 3
        assert players["p1"].commodities == 3

    run_pax_case(
        _case(
            "agendas:economic_equality",
            setup=_setup_equality,
            act=_resolve(_for_votes),
            expect_official=expect_official,
            expect_pax=expect_pax,
            outcome=lambda run: run.after.players["p1"].trade_goods,
        ),
        official=registry,
        pax=pax_registry,
    )


@pax_ruling("C_agendas/economic-equality/2")
def test_economic_equality_returns_commodities_above_the_pinned_value(
    pax_registry: StaticDataRegistry,
) -> None:
    """The pinned commodity value is a MAXIMUM: a player with sheet value 4 keeps only 3.

    R_commodities/rules-reference/2 (the commodity value is a maximum) and
    C_relics/dynamis-core/1 (a lowered value returns the excess); RULES.md 51.7 (T-0190, fuzz
    mixed seeds 11 and 39: ``p1.commodities 4 > value 3``).
    """
    state = _setup_equality(GameState(), pax_registry)
    state.players["p2"].commodity_value = 4  # the faction sheet
    state.players["p2"].commodities = 4
    with BoundRegistry(pax_registry):
        state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        for pid, outcome, planets in _for_votes(state):
            state = agenda_phase.cast_vote(state, pax_registry, pid, outcome, planets)
        state = agenda_phase.confirm_outcome(state, pax_registry, "p2")
        assert economy.commodity_value(state, "p2") == 3  # pinned by the law
    assert state.players["p2"].commodities == 3  # the excess went back to the supply


@pax_ruling("C_agendas/economic-equality/2", "C_agendas/economic-equality/3")
def test_laws_order_blank_returns_the_excess_and_it_is_not_restored(
    pax_registry: StaticDataRegistry,
) -> None:
    """Law's Order blanks the pinned value for one turn: the excess returns at once and the
    un-blank at the end of the turn does not give it back (user decision 2026-12-09).

    The commodity value is a maximum (`R_commodities/rules-reference/2`); a temporary drop counts
    like any other (`C_relics/dynamis-core/1`). Fuzz PAX seeds 16/60/78 got here with the value
    blanked or un-blanked between two commits.
    """
    from src.core import step_settle
    from src.core.game_events import GameEvent, Moment
    from src.core.hooks.factions import keleres

    state = _setup_equality(GameState(), pax_registry)
    state.decks.agenda_laws["economic_equality"] = "for"  # the law is in play
    state.players["p1"].commodity_value = 2  # the faction sheet
    state.players["p1"].commodities = 3  # replenished to the pinned 3
    state.players["p3"].trade_goods = 1  # pays for Law's Order
    with BoundRegistry(pax_registry):
        assert economy.commodity_value(state, "p1") == 3
        keleres.laws_order(state, "p3", {"params": {"pay": "trade_good"}})
        assert rules_hooks.laws_blank(state)
        assert economy.commodity_value(state, "p1") == 2  # the law is blank this turn
    settled = step_settle.settle_step(state, pax_registry, 0.0, "turn:start:p3")
    assert settled.players["p1"].commodities == 2  # the excess returned at once
    with BoundRegistry(pax_registry):
        triggers.fire(settled, GameEvent.TURN, Moment.END, subject="p3",
                      ctx={"player": "p3"})
        assert not rules_hooks.laws_blank(settled)
        assert economy.commodity_value(settled, "p1") == 3  # the law is back in effect
    after = step_settle.settle_step(settled, pax_registry, 0.0, "turn:end:p3")
    assert after.players["p1"].commodities == 2  # NOT restored


def test_commodity_value_is_set_by_the_law(pax_registry: StaticDataRegistry) -> None:
    """The law sets the value to 3, not a delta: another modifier does not change it."""
    out = _setup_equality(GameState(), pax_registry)
    with BoundRegistry(pax_registry):
        out = agenda_phase.reveal_agenda(out, pax_registry, "p2")
        for pid, outcome, planets in _for_votes(out):
            out = agenda_phase.cast_vote(out, pax_registry, pid, outcome, planets)
        out = agenda_phase.confirm_outcome(out, pax_registry, "p2")
        with rules_hooks.temporary_hooks():
            source = rules_hooks.declare_rule_source("test:commodity_bonus")
            rules_hooks.register(
                rules_hooks.POINT_COMMODITY_VALUE,
                source,
                rules_hooks.HookKind.MODIFY,
            )(lambda _s, _p, _c: 2)
            assert economy.commodity_value(out, "p2") == 3  # set value, not 3 + 2


def test_economic_equality_against(pax_registry: StaticDataRegistry) -> None:
    """Against: the top Against voter doubles TG; every other player loses 1 per 3 gained."""
    used: set[str] = set()
    owners = {
        _planet_by_influence(pax_registry, 2, used): "p1",
        _planet_by_influence(pax_registry, 3, used): "p2",
        _planet_by_influence(pax_registry, 1, used): "p3",
    }
    out = _agenda_state(pax_registry, card="economic_equality", owners=owners)
    out.players["p1"].trade_goods = 1
    out.players["p2"].trade_goods = 4
    out.players["p3"].trade_goods = 0
    with BoundRegistry(pax_registry):
        out = agenda_phase.reveal_agenda(out, pax_registry, "p2")
        for pid, outcome, planets in _against_votes(out):
            out = agenda_phase.cast_vote(out, pax_registry, pid, outcome, planets)
        out = agenda_phase.confirm_outcome(out, pax_registry, "p2")
    assert out.players["p2"].trade_goods == 8  # top Against: doubles its 4 TG
    assert out.players["p1"].trade_goods == 0  # 4 // 3 = 1 TG lost
    assert out.players["p3"].trade_goods == 0
    assert "economic_equality" not in out.decks.agenda_laws
    assert "economic_equality" in out.decks.agenda_discard


# --- Vote outcomes nobody voted for (Absol 8.14c / 8.18b, T-0189) ------------------------------


def _abstain_all_then(
    state: GameState, registry: StaticDataRegistry, outcome: str
) -> GameState:
    """Every player abstains, then the speaker resolves the empty tie ``outcome``."""
    state = agenda_phase.reveal_agenda(state, registry, "p2")
    while (voter := agenda_phase.current_voter(state)) is not None:
        state = agenda_phase.abstain(state, registry, voter)
    tie = agenda_phase.decide_tie(state, registry, "p2", outcome)
    return agenda_phase.confirm_outcome(tie, registry, "p2")


def _abstain_all_then_against(state: GameState, registry: StaticDataRegistry) -> GameState:
    return _abstain_all_then(state, registry, "against")


def test_all_abstain_speaker_is_the_top_voter(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """PAX 8.14c: with no votes at all the speaker is the resolved outcome's top voter."""

    def expect_official(run: PaxRun) -> None:
        assert run.after.agenda is not None
        assert run.after.agenda.deemed_top_voter == {}
        # The official directive returns every player's trade goods; no top voter exists.
        assert run.after.players["p2"].trade_goods == 0
        assert run.after.players["p1"].trade_goods == 0

    def expect_pax(run: PaxRun) -> None:
        assert run.after.agenda is not None
        assert run.after.agenda.deemed_top_voter == {"against": "p2"}
        # The "Against" clause now reads the speaker as its top voter: p2 doubles 4 -> 8 (p1
        # loses 1 per 3 gained, 4 // 3 = 1).
        assert run.after.players["p2"].trade_goods == 8
        assert run.after.players["p1"].trade_goods == 0

    run_pax_case(
        _case(
            "agendas:economic_equality",
            setup=_setup_equality,
            act=lambda game: _abstain_all_then_against(game.state, game.registry),
            expect_official=expect_official,
            expect_pax=expect_pax,
            outcome=lambda run: run.after.players["p2"].trade_goods,
        ),
        official=registry,
        pax=pax_registry,
    )


def _setup_secret_note(state: GameState, registry: StaticDataRegistry) -> GameState:
    out = _agenda_state(registry, card="secret", owners=_by_planet(_three_planets(registry)))
    out.decks.secret_objective_deck = [
        "form_a_bond", "make_an_example", "amass_wealth", "diversify",
    ]
    out.players["p1"].private.promissory_notes = ["grn_an"]
    return out


def test_all_abstain_speaker_takes_the_other_top_voters_note(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """PAX 8.18b on the cited hooks: the speaker takes the missing "other top voter" action."""

    def expect_official(run: PaxRun) -> None:
        assert run.after.players["p2"].private.promissory_notes == []

    def expect_pax(run: PaxRun) -> None:
        # p1 is elected: 2 secret objectives, then 1 note to the deemed top voter (the speaker).
        assert len(run.after.players["p1"].private.secret_objectives) == 2
        assert run.after.players["p2"].private.promissory_notes == ["grn_an"]

    run_pax_case(
        _case(
            "agendas:secret",
            setup=_setup_secret_note,
            act=lambda game: _answer_all_single(
                _abstain_all_then(game.state, game.registry, "p1"), game.registry
            ),
            expect_official=expect_official,
            expect_pax=expect_pax,
            outcome=lambda run: run.after.players["p2"].private.promissory_notes,
        ),
        official=registry,
        pax=pax_registry,
    )


def _all_against_then_confirm(state: GameState, registry: StaticDataRegistry) -> GameState:
    """Everyone votes "Against"; nobody votes "For"."""
    state = agenda_phase.reveal_agenda(state, registry, "p2")
    owners = state.systems["101"].planet_owners
    planet_of = {pid: planet for planet, pid in owners.items()}
    assert state.agenda is not None
    for pid in state.agenda.vote_order:
        state = agenda_phase.cast_vote(state, registry, pid, "against", [planet_of[pid]])
    return agenda_phase.confirm_outcome(state, registry, "p2")


def test_outcome_nobody_voted_for_is_the_speaker(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """PAX 8.18b: a clause reading an outcome nobody voted for is performed by the speaker."""
    with BoundRegistry(pax_registry):
        pax = _all_against_then_confirm(_setup_equality(GameState(), pax_registry), pax_registry)
        assert pax.agenda is not None and pax.agenda.resolved_outcome == "against"
        assert agenda_tally.top_voter(pax, "for") == "p2"  # the speaker acts for "For"
    with BoundRegistry(registry):
        official = _all_against_then_confirm(_setup_equality(GameState(), registry), registry)
        assert agenda_tally.top_voter(official, "for") is None  # official: no such player


# --- Research Grant Allocation -----------------------------------------------------------------


def _one_prereq_tech(
    state: GameState, registry: StaticDataRegistry, pid: str, color: str
) -> str:
    """A generic technology whose only prerequisite is one symbol of ``color``."""
    for tech in technology.tech_pool(state, registry, pid).values():
        if tech.faction is not None:
            continue
        if technology.prerequisites(tech) == Counter({color: 1}):
            return tech.id
    raise AssertionError(f"no generic technology with one {color} prerequisite")


def _specialty_planet(registry: StaticDataRegistry, used: set[str]) -> str:
    """A free planet with exactly ONE technology specialty (any colour)."""
    for planet in sorted(registry.planets):
        info = registry.planets[planet]
        if planet not in used and len(info.tech_specialties or []) == 1:
            return planet
    raise AssertionError("no free planet with exactly one technology specialty")


def _grant_skip_planet(state: GameState) -> str:
    """The extra planet the granted research may exhaust (not one of the three voters' planets)."""
    return next(
        planet
        for position, system in state.systems.items()
        if position != "101"
        for planet, owner in system.planet_owners.items()
        if owner == "p1"
    )


def _setup_grant(state: GameState, registry: StaticDataRegistry) -> GameState:
    owners = _by_planet(_three_planets(registry))
    out = _agenda_state(registry, card="grant_reallocation", owners=owners)
    # A technology specialty planet of p1: the research may skip its one prerequisite with it.
    out.systems["103"] = SystemState(
        position="103", system_id="22",
        planet_owners={_specialty_planet(registry, set(owners)): "p1"},
    )
    out.players["p3"].trade_goods = 10
    return out


def test_research_grant_allocation(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """Absol: the elected researches (prerequisites + skips, no cost); the other buys it."""

    def techs(run: PaxRun) -> tuple[int, int]:
        return (
            len(run.after.players["p1"].technologies),
            len(run.after.players["p3"].technologies),
        )

    def expect_official(run: PaxRun) -> None:
        assert len(run.after.players["p1"].technologies) == 1
        assert run.after.players["p3"].technologies == []
        # A "gain": the specialty planet is never exhausted for a prerequisite.
        assert _grant_skip_planet(run.after) not in run.after.players["p1"].exhausted_planets

    def answers(state: GameState, reg: StaticDataRegistry) -> GameState:
        planet = _grant_skip_planet(state)
        specialties = reg.planets[planet].tech_specialties or []
        color = str(specialties[0]).upper()
        tech_id = _one_prereq_tech(state, reg, "p1", color)
        state = _answer(
            state, reg, {"research": {"tech": tech_id, "skips": [planet]}}
        )
        if state.pending_offers:  # only the Absol card asks the other top voter
            state = _answer(state, reg, {"pay": "yes"})
        return state

    def expect_pax(run: PaxRun) -> None:
        owned = run.after.players["p1"].technologies
        assert len(owned) == 1
        assert run.after.players["p3"].technologies == owned
        assert run.after.players["p3"].trade_goods == 8  # 2 TG per prerequisite
        # Normal research: the specialty planet is exhausted for the prerequisite, and no
        # resources are paid (no trade goods spent).
        assert _grant_skip_planet(run.after) in run.after.players["p1"].exhausted_planets
        assert run.after.players["p1"].trade_goods == 0

    run_pax_case(
        _case(
            "agendas:grant_reallocation",
            setup=_setup_grant,
            act=_resolve(_elect_p1_votes, answers),
            expect_official=expect_official,
            expect_pax=expect_pax,
            outcome=techs,
        ),
        official=registry,
        pax=pax_registry,
    )


def test_research_grant_may_decline_the_free_research(
    pax_registry: StaticDataRegistry,
) -> None:
    """A research window always carries the "no technology" answer (the bot's minimal answer).

    Declining only forfeits the free research: no technology is gained and nothing is paid,
    but the offer is answerable instead of raising.
    """
    out = _setup_grant(GameState(), pax_registry)
    with BoundRegistry(pax_registry):
        out = agenda_phase.reveal_agenda(out, pax_registry, "p2")
        for pid, outcome, planets in _elect_p1_votes(out):
            out = agenda_phase.cast_vote(out, pax_registry, pid, outcome, planets)
        out = agenda_phase.confirm_outcome(out, pax_registry, "p2")
        offers = [o for o in out.pending_offers if o.player_id == "p1"]
        assert len(offers) == 1 and "Research Grant" in offers[0].label
        out = triggers.accept_offer(
            out, "p1", offers[0].id, {"research": {"tech": None}}
        )
    assert out.players["p1"].technologies == []
    assert out.players["p1"].trade_goods == 0


@pax_ruling("C_agendas/research-grant-reallocation/2")
def test_research_grant_uses_a_paid_prerequisite_skip(
    pax_registry: StaticDataRegistry,
) -> None:
    """Inheritance Systems may skip the prerequisites; its own price is paid (user 2026-12-08).

    Source: docs/rules_pax/C_agendas.md, Research Grant Reallocation; the price is paid
    separately from the research (docs/rules_tirules/F_lizix.md, Inheritance Systems).
    """
    out = _setup_grant(GameState(), pax_registry)
    out.players["p1"].technologies = ["is"]  # Inheritance Systems
    out.players["p1"].trade_goods = 5
    with BoundRegistry(pax_registry):
        free = [value for value, _label in technology.skip_choices(out, pax_registry, "p1")]
        # A technology the free skips cannot reach: only Inheritance Systems could unlock it.
        target = None
        for tech in technology.tech_pool(out, pax_registry, "p1").values():
            if tech.faction is not None or tech.id in out.players["p1"].technologies:
                continue
            if technology.plan_with_skips(out, pax_registry, "p1", tech.id, free) is not None:
                continue
            try:
                plan = technology.plan_research(
                    out, pax_registry, "p1", tech.id, ["paid:is||2"]
                )
            except ValueError:
                continue
            if plan.paid_ignore is not None:
                target = tech.id
                break
        assert target is not None, "the scenario has a paid-only technology"
        out = agenda_phase.reveal_agenda(out, pax_registry, "p2")
        for pid, outcome, planets in _elect_p1_votes(out):
            out = agenda_phase.cast_vote(out, pax_registry, pid, outcome, planets)
        out = agenda_phase.confirm_outcome(out, pax_registry, "p2")
        offer = next(o for o in out.pending_offers if o.player_id == "p1")
        hook = rules_hooks.hook_by_seq(offer.hook_seq)
        assert hook is not None and hook.inputs is not None
        view = hook.inputs(out, pax_registry, "p1", offer.ctx)[0]["research"]
        # The card stays in the form: the skip is the player's own payment.
        assert [skip["card"] for skip in view["paid_skips"]] == ["is"]
        row = next(row for row in view["tree"] if row["id"] == target)
        assert row["status"] == "skippable"
        exhausted_before = set(out.players["p1"].exhausted_planets)
        out = triggers.accept_offer(
            out, "p1", offer.id, {"research": {"tech": target, "skips": ["paid:is||2"]}}
        )
    assert target in out.players["p1"].technologies
    assert "is" in out.players["p1"].exhausted_technologies  # the card is exhausted
    assert out.players["p1"].trade_goods == 3  # the skip's own 2 resources
    # The research itself paid nothing: only the vote's planets are exhausted.
    assert set(out.players["p1"].exhausted_planets) == exhausted_before


@pax_ruling("C_agendas/research-grant-reallocation/2")
def test_research_grant_locks_a_paid_skip_it_cannot_afford(
    pax_registry: StaticDataRegistry,
) -> None:
    """Without the 2 resources the paid skip unlocks nothing: the technology stays locked."""
    import pytest

    out = _setup_grant(GameState(), pax_registry)
    out.players["p1"].technologies = ["is"]
    out.players["p1"].trade_goods = 2  # just enough to identify a paid-only technology
    with BoundRegistry(pax_registry):
        free = [value for value, _label in technology.skip_choices(out, pax_registry, "p1")]
        target = None
        for tech in technology.tech_pool(out, pax_registry, "p1").values():
            if tech.faction is not None or tech.id in out.players["p1"].technologies:
                continue
            if technology.plan_with_skips(out, pax_registry, "p1", tech.id, free) is not None:
                continue
            try:
                plan = technology.plan_research(
                    out, pax_registry, "p1", tech.id, ["paid:is||2"]
                )
            except ValueError:
                continue
            if plan.paid_ignore is not None:
                target = tech.id
                break
        assert target is not None, "the scenario has a paid-only technology"
        out = agenda_phase.reveal_agenda(out, pax_registry, "p2")
        for pid, outcome, planets in _elect_p1_votes(out):
            out = agenda_phase.cast_vote(out, pax_registry, pid, outcome, planets)
        out = agenda_phase.confirm_outcome(out, pax_registry, "p2")
        offer = next(o for o in out.pending_offers if o.player_id == "p1")
        # Nothing left to pay with: no trade goods and every planet of p1 exhausted.
        out.players["p1"].trade_goods = 0
        out.players["p1"].exhausted_planets = sorted(
            planet
            for system in out.systems.values()
            for planet, owner in system.planet_owners.items()
            if owner == "p1"
        )
        hook = rules_hooks.hook_by_seq(offer.hook_seq)
        assert hook is not None and hook.inputs is not None
        view = hook.inputs(out, pax_registry, "p1", offer.ctx)[0]["research"]
        row = next(row for row in view["tree"] if row["id"] == target)
        assert row["status"] == "locked"
        with pytest.raises(ValueError, match="Not enough trade goods"):
            triggers.accept_offer(
                out, "p1", offer.id, {"research": {"tech": target, "skips": ["paid:is||2"]}}
            )
    assert target not in out.players["p1"].technologies
    assert out.players["p1"].trade_goods == 0
    assert "is" not in out.players["p1"].exhausted_technologies


# --- Seed of an Empire -------------------------------------------------------------------------


def _setup_seed(state: GameState, registry: StaticDataRegistry) -> GameState:
    out = _agenda_state(registry, card="seed_empire", owners=_by_planet(_three_planets(registry)))
    out.players["p1"].victory_points = 5
    out.players["p2"].victory_points = 3
    out.players["p3"].victory_points = 1
    out.players["p1"].private.promissory_notes = ["grn_an", "red_pc"]
    return out


def test_seed_of_an_empire(registry: StaticDataRegistry, pax_registry: StaticDataRegistry) -> None:
    """Absol: the most-VP player takes the speaker token and pays notes in vote order."""

    def expect_official(run: PaxRun) -> None:
        assert run.after.players["p1"].victory_points == 6
        assert run.after.speaker_id == "p2"
        assert run.after.players["p1"].private.promissory_notes == ["grn_an", "red_pc"]

    def expect_pax(run: PaxRun) -> None:
        # p3 voted For next to p1 (p1 voted For, p2 Against): p3 gets one note.
        assert run.after.players["p1"].victory_points == 6
        assert run.after.speaker_id == "p1"
        assert run.after.players["p2"].private.promissory_notes == []
        assert run.after.players["p3"].private.promissory_notes == ["grn_an"]

    run_pax_case(
        _case(
            "agendas:seed_empire",
            setup=_setup_seed,
            act=_resolve(_for_votes, _answer_all_single),
            expect_official=expect_official,
            expect_pax=expect_pax,
            outcome=lambda run: run.after.speaker_id,
        ),
        official=registry,
        pax=pax_registry,
    )


def _setup_seed_against(state: GameState, registry: StaticDataRegistry) -> GameState:
    out = _agenda_state(registry, card="seed_empire", owners=_against_owners(registry))
    out.players["p1"].victory_points = 5
    out.players["p2"].victory_points = 3
    out.players["p3"].victory_points = 1
    out.decks.action_card_deck = ["bribery", "hack", "salvage", "veto", "overrule"]
    return out


def test_seed_of_an_empire_against(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """Absol Against: the least-VP player also draws 3 cards and gains a token to each pool."""

    def cards(run: PaxRun) -> int:
        return len(run.after.players["p3"].private.action_cards)

    def expect_official(run: PaxRun) -> None:
        assert run.after.players["p3"].victory_points == 2  # official: least VP gains 1
        assert run.after.players["p3"].private.action_cards == []
        assert command_tokens.pool_count(run.after, "p3", "tactical") == 3

    def expect_pax(run: PaxRun) -> None:
        assert run.after.players["p3"].victory_points == 2
        assert len(run.after.players["p3"].private.action_cards) == 3
        assert command_tokens.pool_count(run.after, "p3", "tactical") == 4
        assert command_tokens.pool_count(run.after, "p3", "fleet") == 4
        assert command_tokens.pool_count(run.after, "p3", "strategic") == 3

    run_pax_case(
        _case(
            "agendas:seed_empire",
            setup=_setup_seed_against,
            act=_resolve(_against_votes),
            expect_official=expect_official,
            expect_pax=expect_pax,
            outcome=cards,
        ),
        official=registry,
        pax=pax_registry,
    )


def test_seed_of_an_empire_against_fleet_pool_at_its_cap(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """Fleet Regulations at the cap: only the tactic and strategy tokens are gained, none lost.

    The seed-32 failure (T-0271): the old gain took all three tokens first and then failed on
    the fleet cap, and its fallback took two more on top - two tokens vanished and the confirm
    was rejected.
    """

    def setup(state: GameState, reg: StaticDataRegistry) -> GameState:
        out = _setup_seed_against(state, reg)
        out.decks.agenda_laws["regulations"] = "for"
        p3 = out.players["p3"]
        p3.tactical_cc, p3.fleet_cc, p3.strategic_cc, p3.cc_reinf = 5, 4, 4, 3  # the seed 32 shape
        return out

    def tokens(run: PaxRun, pid: str) -> tuple[int, int, int, int]:
        p = run.after.players[pid]
        return p.tactical_cc, p.fleet_cc, p.strategic_cc, p.cc_reinf

    def expect_official(run: PaxRun) -> None:
        assert run.after.players["p3"].victory_points == 2
        assert tokens(run, "p3") == (5, 4, 4, 3)  # the official Against gains no token

    def expect_pax(run: PaxRun) -> None:
        assert tokens(run, "p3") == (6, 4, 5, 1)  # tactic + strategy, fleet skipped at the cap
        assert sum(tokens(run, "p3")) == 16  # every token accounted for
        assert not run.after.pending_offers
        # The Activity feed shows the two tokens that were really gained, and no fleet token.
        assert sorted((f.value, f.delta) for f in run.facts if f.type == "cc") == [
            ("strategic_cc", 1),
            ("tactical_cc", 1),
        ]

    run_pax_case(
        _case(
            "agendas:seed_empire",
            setup=setup,
            act=_resolve(_against_votes),
            expect_official=expect_official,
            expect_pax=expect_pax,
            outcome=lambda run: run.after.players["p3"].tactical_cc,
        ),
        official=registry,
        pax=pax_registry,
    )


# --- Public Execution --------------------------------------------------------------------------


def _setup_execution(state: GameState, registry: StaticDataRegistry) -> GameState:
    out = _agenda_state(registry, card="execution", owners=_by_planet(_three_planets(registry)))
    out.decks.action_card_deck = ["bribery", "hack", "salvage", "veto", "overrule"]
    out.players["p1"].private.action_cards = ["bribery", "hack"]
    return out


def test_public_execution(registry: StaticDataRegistry, pax_registry: StaticDataRegistry) -> None:
    """Absol: the voters take the elected player's revealed cards in vote order; no vote block."""

    def expect_official(run: PaxRun) -> None:
        assert run.after.players["p1"].private.action_cards == []
        assert run.after.agenda is not None
        assert run.after.agenda.phase_blocked == ["p1"]  # official: no vote until phase end

    def answers(state: GameState, reg: StaticDataRegistry) -> GameState:
        if not state.pending_offers:  # the official card discards the hand at once
            return state
        state = _answer(state, reg, {"card": "bribery"})  # p2 (2 votes) takes first
        if state.pending_offers:
            state = _answer(state, reg, {"card": "none"})  # p3 (1 vote) declines
        return state

    def expect_pax(run: PaxRun) -> None:
        # p2 takes bribery, p3 declines, the rest is discarded; the elected player is not blocked.
        assert run.after.players["p2"].private.action_cards == ["bribery"]
        assert run.after.players["p1"].private.action_cards == []
        assert run.after.action_card_reveal is not None
        assert run.after.agenda is not None
        assert run.after.agenda.phase_blocked == []
        assert run.after.players["p1"].exhausted_planets

    run_pax_case(
        _case(
            "agendas:execution",
            setup=_setup_execution,
            act=_resolve(_all_for_p1_votes, answers),
            expect_official=expect_official,
            expect_pax=expect_pax,
            outcome=lambda run: len(run.after.players["p2"].private.action_cards),
        ),
        official=registry,
        pax=pax_registry,
    )


def _setup_execution_speaker(
    state: GameState, registry: StaticDataRegistry
) -> GameState:
    out = _setup_execution(state, registry)
    out.speaker_id = "p1"  # the elected player holds the speaker token
    return out


def _all_for_p1_in_order(answers: Answers | None = None) -> Callable[[Any], GameState]:
    """Act that votes for p1 in the state's own vote order (works with any speaker)."""

    def act(game: Any) -> GameState:
        registry = game.registry
        state = agenda_phase.reveal_agenda(game.state, registry, "p1")
        owners = state.systems["101"].planet_owners
        planet_of = {pid: planet for planet, pid in owners.items()}
        assert state.agenda is not None
        for pid in state.agenda.vote_order:
            state = agenda_phase.cast_vote(state, registry, pid, "p1", [planet_of[pid]])
        state = agenda_phase.confirm_outcome(state, registry, "p1")
        if answers is not None:
            state = answers(state, registry)
        return state

    return act


def test_public_execution_speaker_token(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """Absol: when the elected player is the speaker, the token goes to the other top voter."""

    def answers(state: GameState, reg: StaticDataRegistry) -> GameState:
        if not state.pending_offers:
            return state
        state = _answer(state, reg, {"card": "bribery"})
        if state.pending_offers:
            state = _answer(state, reg, {"card": "none"})
        return state

    def expect_official(run: PaxRun) -> None:
        assert run.after.speaker_id == "p2"  # official: the token passes to the left

    def expect_pax(run: PaxRun) -> None:
        assert run.after.speaker_id == "p2"  # the other top voter for p1 (2 votes)
        assert run.after.players["p2"].private.action_cards == ["bribery"]

    run_pax_case(
        _case(
            "agendas:execution",
            setup=_setup_execution_speaker,
            act=_all_for_p1_in_order(answers),
            expect_official=expect_official,
            expect_pax=expect_pax,
            outcome=lambda run: len(run.after.players["p2"].private.action_cards),
        ),
        official=registry,
        pax=pax_registry,
    )


# --- Incentive Program -------------------------------------------------------------------------


def _setup_incentive(state: GameState, registry: StaticDataRegistry) -> GameState:
    out = _agenda_state(registry, card="incentive", owners=_by_planet(_three_planets(registry)))
    out.decks.action_card_deck = ["bribery", "hack", "salvage", "veto", "overrule"]
    # "Spend 3 resources, 3 influence and 3 trade goods": p1 cannot pay, so it draws cards.
    out.objectives.stage1_deck = ["amass_wealth"]
    return out


def test_incentive_program(registry: StaticDataRegistry, pax_registry: StaticDataRegistry) -> None:
    """Absol: reveal a stage I objective and let the top For voter score it or draw 2 cards."""

    def expect_official(run: PaxRun) -> None:
        assert list(run.after.objectives.revealed) == ["amass_wealth"]
        assert run.after.players["p1"].private.action_cards == []

    def expect_pax(run: PaxRun) -> None:
        assert list(run.after.objectives.revealed) == ["amass_wealth"]
        # p1 cannot pay for the objective, so the fallback draws 2 action cards.
        assert len(run.after.players["p1"].private.action_cards) == 2
        assert run.after.players["p1"].victory_points == 0

    run_pax_case(
        _case(
            "agendas:incentive",
            setup=_setup_incentive,
            act=_resolve(_for_votes),
            expect_official=expect_official,
            expect_pax=expect_pax,
            outcome=lambda run: len(run.after.players["p1"].private.action_cards),
        ),
        official=registry,
        pax=pax_registry,
    )


def _setup_incentive_score(state: GameState, registry: StaticDataRegistry) -> GameState:
    out = _agenda_state(registry, card="incentive", owners=_by_planet(_three_planets(registry)))
    # 20 TG pay Amass Wealth's 4 resources + 4 influence + 4 trade goods.
    out.players["p1"].trade_goods = 20
    out.decks.action_card_deck = ["bribery", "hack", "salvage", "veto", "overrule"]
    out.objectives.stage1_deck = ["amass_wealth"]
    return out


def test_incentive_program_scores(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """Absol: the top For voter scores the revealed objective when it can (normal payment)."""

    def points(run: PaxRun) -> int:
        return run.after.players["p1"].victory_points

    def expect_official(run: PaxRun) -> None:
        assert run.after.players["p1"].victory_points == 0  # official only reveals

    def expect_pax(run: PaxRun) -> None:
        assert run.after.players["p1"].victory_points == 1
        assert "amass_wealth" in run.after.objectives.scored
        assert run.after.players["p1"].private.action_cards == []

    def answers(state: GameState, reg: StaticDataRegistry) -> GameState:
        if state.pending_offers:
            state = _answer(state, reg, {"take": "score"})
        return state

    run_pax_case(
        _case(
            "agendas:incentive",
            setup=_setup_incentive_score,
            act=_resolve(_for_votes, answers),
            expect_official=expect_official,
            expect_pax=expect_pax,
            outcome=points,
        ),
        official=registry,
        pax=pax_registry,
    )


def test_incentive_program_top_voter_draws_instead(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """Absol: a top voter who can score may instead draw the action cards."""

    def cards(run: PaxRun) -> int:
        return len(run.after.players["p1"].private.action_cards)

    def expect_official(run: PaxRun) -> None:
        assert run.after.players["p1"].private.action_cards == []  # official only reveals

    def expect_pax(run: PaxRun) -> None:
        assert run.after.players["p1"].victory_points == 0
        assert "amass_wealth" not in run.after.objectives.scored
        assert len(run.after.players["p1"].private.action_cards) == 2

    def answers(state: GameState, reg: StaticDataRegistry) -> GameState:
        if state.pending_offers:
            state = _answer(state, reg, {"take": "draw"})
        return state

    run_pax_case(
        _case(
            "agendas:incentive",
            setup=_setup_incentive_score,
            act=_resolve(_for_votes, answers),
            expect_official=expect_official,
            expect_pax=expect_pax,
            outcome=cards,
        ),
        official=registry,
        pax=pax_registry,
    )


def _setup_incentive_against_score(
    state: GameState, registry: StaticDataRegistry
) -> GameState:
    out = _agenda_state(registry, card="incentive", owners=_by_planet(_three_planets(registry)))
    # 20 TG pay Centralize Galactic Trade's 14 trade goods (the PAX text), so p1 can score it.
    out.players["p1"].trade_goods = 20
    out.decks.action_card_deck = [
        "bribery", "hack", "salvage", "veto", "overrule", "publicize",
    ]
    out.objectives.stage2_deck = ["centralize_trade"]
    return out


def _p1_against_votes(state: GameState) -> list[tuple[str, str, list[str]]]:
    """p1 (3) and p3 (1) vote Against, p2 (2) For - Against wins with p1 as the top voter."""
    return [
        ("p3", "against", [_planet_of(state, "p3")]),
        ("p1", "against", [_planet_of(state, "p1")]),
        ("p2", "for", [_planet_of(state, "p2")]),
    ]


def test_incentive_program_against_draws_three(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """Absol: the top Against voter can score the stage II objective but draws 3 instead."""

    def cards(run: PaxRun) -> int:
        return len(run.after.players["p1"].private.action_cards)

    def expect_official(run: PaxRun) -> None:
        assert list(run.after.objectives.revealed) == ["centralize_trade"]
        assert run.after.players["p1"].private.action_cards == []

    def expect_pax(run: PaxRun) -> None:
        assert list(run.after.objectives.revealed) == ["centralize_trade"]
        assert run.after.players["p1"].victory_points == 0
        assert "centralize_trade" not in run.after.objectives.scored
        assert len(run.after.players["p1"].private.action_cards) == 3

    def answers(state: GameState, reg: StaticDataRegistry) -> GameState:
        if state.pending_offers:
            state = _answer(state, reg, {"take": "draw"})
        return state

    run_pax_case(
        _case(
            "agendas:incentive",
            setup=_setup_incentive_against_score,
            act=_resolve(_p1_against_votes, answers),
            expect_official=expect_official,
            expect_pax=expect_pax,
            outcome=cards,
        ),
        official=registry,
        pax=pax_registry,
    )


# --- Colonial Redistribution -------------------------------------------------------------------


def _setup_redistribution(state: GameState, registry: StaticDataRegistry) -> GameState:
    """p1 controls the target planet (102) and two home planets (101); p2/p3 tie at fewest VP."""
    used: set[str] = set()
    target = _planet_by_influence(registry, 2, used)
    homes = [_planet_by_influence(registry, 1, used), _planet_by_influence(registry, 1, used)]
    p2_planet = _planet_by_influence(registry, 2, used)
    p3_planet = _planet_by_influence(registry, 1, used)
    out = _agenda_state(registry, card="redistribution", owners={target: "p1"})
    out.systems["101"] = SystemState(
        position="101",
        system_id="2",
        planet_owners={
            homes[0]: "p1",
            homes[1]: "p1",
            p2_planet: "p2",
            p3_planet: "p3",
        },
    )
    out.players["p1"].home_position = "101"
    out.players["p1"].victory_points = 5
    out.players["p2"].victory_points = 1
    out.players["p3"].victory_points = 1
    system = out.systems["102"] = SystemState(
        position="102", system_id="3", planet_owners={target: "p1"}
    )
    unit_ops.place_units(out, system, target, "p1", "infantry", 2, UnitCause.PLACED)
    unit_ops.place_units(out, system, target, "p1", "mech", 1, UnitCause.PLACED)
    return out


def _planet_only_votes(state: GameState) -> list[tuple[str, str, list[str]]]:
    target = next(iter(state.systems["102"].planet_owners))
    return [
        ("p3", target, [_planet_of(state, "p3")]),
        ("p1", target, [_planet_of(state, "p1")]),
        ("p2", target, [_planet_of(state, "p2")]),
    ]


@pax_ruling("C_agendas/colonial-redistribution/3")
def test_colonial_redistribution(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """Absol moves the removed units home and lets the fewest-VP player place 3 infantry."""

    def target_infantry(run: PaxRun) -> int:
        target = next(iter(run.after.systems["102"].planet_owners))
        return (
            run.after.systems["102"]
            .planet_units.get(target, {})
            .get("p3", {})
            .get("infantry", 0)
        )

    def expect_official(run: PaxRun) -> None:
        assert target_infantry(run) == 1
        assert run.after.systems["101"].planet_units == {}

    def answers(state: GameState, reg: StaticDataRegistry) -> GameState:
        first, second = sorted(state.systems["101"].planet_owners)[:2]
        state = _answer(
            state,
            reg,
            {"unit1": first, "unit2": second, "unit3": first, "player": "p3"},
        )
        return _answer_all_single(state, reg)

    def expect_pax(run: PaxRun) -> None:
        assert target_infantry(run) == 3
        first, second = sorted(run.after.systems["101"].planet_owners)[:2]
        moved = run.after.systems["101"].planet_units
        # The two infantry of the SAME stack were split 1/1 over two home-system planets.
        assert moved.get(first, {}).get("p1", {}) == {"infantry": 1, "mech": 1}, moved
        assert moved.get(second, {}).get("p1", {}) == {"infantry": 1}, moved

    run_pax_case(
        _case(
            "agendas:redistribution",
            setup=_setup_redistribution,
            act=_resolve(_planet_only_votes, answers),
            expect_official=expect_official,
            expect_pax=expect_pax,
            outcome=target_infantry,
        ),
        official=registry,
        pax=pax_registry,
    )


@pax_ruling("C_agendas/colonial-redistribution/3")
def test_colonial_redistribution_one_planet_for_all(
    pax_registry: StaticDataRegistry,
) -> None:
    """Picking the same planet for every unit still places them all there ("1 or more planets")."""
    with BoundRegistry(pax_registry):
        state = _setup_redistribution(GameState(), pax_registry)
        state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        for pid, outcome, planets in _planet_only_votes(state):
            state = agenda_phase.cast_vote(state, pax_registry, pid, outcome, planets)
        state = agenda_phase.confirm_outcome(state, pax_registry, "p2")
        first, second = sorted(state.systems["101"].planet_owners)[:2]
        offer = state.pending_offers[0]
        state = triggers.accept_offer(
            state, offer.player_id, offer.id,
            {"unit1": first, "unit2": first, "unit3": first, "player": "p3"},
        )
        state = _answer_all_single(state, pax_registry)
    moved = state.systems["101"].planet_units
    assert moved.get(first, {}).get("p1", {}) == {"infantry": 2, "mech": 1}
    assert not moved.get(second)


# --- helper: bind a registry for the direct (non-kit) test -------------------------------------


class BoundRegistry:
    """Minimal registry binding for the one direct (non-kit) test."""

    def __init__(self, registry: StaticDataRegistry) -> None:
        self.registry = registry
        self.previous: StaticDataRegistry | None = None

    def __enter__(self) -> None:
        self.previous = rules_hooks.bound_registry()
        rules_hooks.bind_registry(self.registry)

    def __exit__(self, *_exc: object) -> None:
        rules_hooks.bind_registry(self.previous)


# --- Imperial primary under Affirmation of Divine Right "Against" ------------------------------


def test_imperial_primary_draws_a_secret_when_the_mecatol_point_is_blocked(
    pax_registry: StaticDataRegistry,
) -> None:
    """absol-faq Affirmation of Divine Right: the Mecatol Rex point is blocked, the draw stays."""
    from src.core import strategic_action
    from src.core.map_string import mecatol_system_id

    system_id = mecatol_system_id(pax_registry)
    mecatol = str(pax_registry.systems[system_id].planets[0])

    def imperial() -> GameState:
        return GameState(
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

    def run(blocked: bool) -> tuple[GameState, dict[str, Any]]:
        state = imperial()
        state.decks.secret_objective_deck = ["s1", "s2"]
        if blocked:
            state.decks.agenda_laws["absol_affirmation"] = "against"
        state = strategic_action.play_strategy_card(state, pax_registry, "p1", 8)
        options = strategic_action.step_options(state, pax_registry, "p1")
        assert options is not None
        state = strategic_action.submit_primary_step(
            state, pax_registry, "p1", {"objective": None}
        )
        return state, options["options"]

    with BoundRegistry(pax_registry):
        plain, plain_options = run(blocked=False)
        blocked, blocked_options = run(blocked=True)

    assert plain_options["will_draw"] is False and plain_options["mecatolVPBlocked"] is False
    assert plain.players["p1"].victory_points == 1
    assert plain.players["p1"].private.secret_objectives == []

    assert blocked_options["will_draw"] is True and blocked_options["mecatolVPBlocked"] is True
    assert blocked.players["p1"].victory_points == 0
    assert blocked.players["p1"].private.secret_objectives == ["s1"]


# --- X-89 Bacterial Weapon on agenda destructions (T-0239) ------------------------------------


def _x89_agenda_state(
    registry: StaticDataRegistry,
    *,
    card: str,
    units: dict[str, int],
    owner: str = "p2",
) -> tuple[GameState, str, str]:
    """A PAX agenda state where ``owner`` controls one planet with ``units`` and owns X-89."""
    planets = _three_planets(registry)
    state = _agenda_state(registry, card=card, owners=_by_planet(planets))
    system = state.systems["101"]
    planet = planets[owner]
    for base_type, count in units.items():
        unit_ops.place_units(state, system, planet, owner, base_type, count, UnitCause.PLACED)
    state.players[owner].technologies = ["x89c4"]
    return state, system.position, planet


def _x89_offer(state: GameState, registry: StaticDataRegistry) -> tuple[Any, dict[str, Any]]:
    """The waiting X-89 offer and its survivors form."""
    offer = next(o for o in state.pending_offers if "X-89" in o.label)
    (form,) = offers.offer_view(state, registry, offer)["inputs"]
    return offer, form


def _answer_x89(
    state: GameState, registry: StaticDataRegistry, offer: Any, params: dict[str, Any] | None
) -> GameState:
    """Accepts (``params``) or declines (``None``) the X-89 offer and resumes the agenda effect."""
    grid = state_grid.grid_from_state(state, registry)
    if params is None:
        return offers.decline(state, grid, registry, offer.player_id, offer.id)
    return offers.accept(state, grid, registry, offer.player_id, offer.id, params)


def test_pax_x89_compensated_disarmament_saves_the_owners_chosen_half(
    pax_registry: StaticDataRegistry,
) -> None:
    """The Absol Compensated Disarmament asks X-89; TG pays only for the units that were destroyed.

    The card's tail (trade goods, control) reads the post-choice board: p2 keeps the 2 infantry
    and the mech it picks, loses its other 2 infantry and pays 2 trade goods (1 per infantry), and
    control stays with p2 because its ground forces survive.
    """
    from src.core.hooks import agendas_pax

    state, position, planet = _x89_agenda_state(
        pax_registry, card="disarmament", units={"infantry": 4, "mech": 1}
    )
    with BoundRegistry(pax_registry):
        agendas_pax.disarmament(state, "p1", {"outcome": planet})
        assert state.pending_destruction is not None
        system = state.systems[position]
        assert system.planet_units[planet]["p2"] == {"infantry": 4, "mech": 1}  # "would be"
        offer, form = _x89_offer(state, pax_registry)
        assert (form["min"], form["max"]) == (3, 3)  # ceil(5 / 2) survive
        values = [option["value"] for option in form["options"]]
        keep = [values[0], values[1], [v for v in values if v.startswith("mech")][0]]
        after = _answer_x89(state, pax_registry, offer, {"survivors": keep})

    units = after.systems[position].planet_units[planet]["p2"]
    assert units == {"infantry": 2, "mech": 1}
    assert after.systems[position].planet_owners[planet] == "p2"  # survivors keep control
    assert after.players["p2"].trade_goods == 2  # 2 infantry destroyed, the mech survived
    assert "x89c4" in after.players["p2"].exhausted_technologies


def test_pax_x89_compensated_disarmament_declined_destroys_every_ground_force(
    pax_registry: StaticDataRegistry,
) -> None:
    """Declining the card leaves the old result: every ground force goes and the owner is paid."""
    from src.core.hooks import agendas_pax

    state, position, planet = _x89_agenda_state(
        pax_registry, card="disarmament", units={"infantry": 4, "mech": 1}
    )
    with BoundRegistry(pax_registry):
        agendas_pax.disarmament(state, "p1", {"outcome": planet})
        offer, _form = _x89_offer(state, pax_registry)
        after = _answer_x89(state, pax_registry, offer, None)

    assert not after.systems[position].planet_units[planet].get("p2")
    assert after.players["p2"].trade_goods == 6  # 4 infantry + 2 for the mech
    assert after.systems[position].planet_owners[planet] == "p2"  # no units left: control stays


def test_pax_x89_swords_to_plowshares_saves_half_of_the_killed_infantry(
    pax_registry: StaticDataRegistry,
) -> None:
    """The Absol Swords to Plowshares rounds the half down; X-89 keeps half of those again."""
    from src.core.hooks import agendas_pax

    state, position, planet = _x89_agenda_state(
        pax_registry, card="plowshares", units={"infantry": 5}
    )
    with BoundRegistry(pax_registry):
        agendas_pax.plowshares_for(state, "p1", {"outcome": "for"})
        assert state.pending_destruction is not None
        offer, form = _x89_offer(state, pax_registry)
        assert (form["min"], form["max"]) == (1, 1)  # 5 // 2 = 2 would be destroyed
        values = [option["value"] for option in form["options"]]
        after = _answer_x89(state, pax_registry, offer, {"survivors": values[:1]})

    assert after.systems[position].planet_units[planet]["p2"] == {"infantry": 4}
    assert after.players["p2"].trade_goods == 1  # only one infantry really left the board

def test_pax_x89_declined_disarmament_keeps_a_coexisting_structure(
    pax_registry: StaticDataRegistry,
) -> None:
    """Declining X-89 still settles control once: a coexisting player's PDS is not exposed.

    C_agendas/compensated-disarmament/3: the whole effect is simultaneous. A mid-way settle (after
    p2's infantry, while p1 still has units) would destroy the PDS (R_pds/4); the settle-once
    removal keeps that true on the pause's resume path too (``destroy(settle=False)``).
    """
    from src.core.hooks import agendas_pax

    state, position, planet = _x89_agenda_state(
        pax_registry, card="disarmament", units={"infantry": 1}, owner="p1"
    )
    system = state.systems[position]
    unit_ops.place_units(state, system, planet, "p2", "infantry", 2, UnitCause.PLACED)
    unit_ops.place_units(state, system, planet, "p2", "pds", 1, UnitCause.PLACED)
    state.players["p1"].technologies = []
    state.players["p2"].technologies = ["x89c4"]
    with BoundRegistry(pax_registry):
        agendas_pax.disarmament(state, "p1", {"outcome": planet})
        offer, _form = _x89_offer(state, pax_registry)
        after = _answer_x89(state, pax_registry, offer, None)
    units = after.systems[position].planet_units.get(planet, {})
    assert units.get("p1", {}).get("infantry", 0) == 0
    assert units.get("p2", {}).get("infantry", 0) == 0
    assert units.get("p2", {}).get("pds") == 1  # the coexisting structure survives

def _redistribution_effect(state: GameState, key: str) -> Any:
    return next((effect for effect in state.active_effects if effect.key == key), None)


def test_pax_x89_official_colonial_redistribution_saves_the_chosen_half(
    pax_registry: StaticDataRegistry,
) -> None:
    """The official Colonial Redistribution asks X-89; its control tail reads the real board."""
    from src.core.hooks import agendas_directives

    state, position, planet = _x89_agenda_state(
        pax_registry, card="redistribution", units={"infantry": 3}, owner="p2"
    )
    with BoundRegistry(pax_registry):
        agendas_directives._redistribution(state, "p1", {"outcome": planet})
        offer, form = _x89_offer(state, pax_registry)
        assert (form["min"], form["max"]) == (2, 2)  # ceil(3 / 2) survive
        values = [option["value"] for option in form["options"]]
        after = _answer_x89(state, pax_registry, offer, {"survivors": values[:2]})
    assert after.systems[position].planet_units[planet]["p2"] == {"infantry": 2}
    # The controller still gets its "choose who places 1 infantry" step.
    effect = _redistribution_effect(after, "agendas:redistribution:choose")
    assert effect is not None and effect.owner == "p2"


def test_pax_x89_pax_colonial_redistribution_asks_for_a_hel_titan(
    pax_registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A Hel-Titan (a structure that is also a ground force) is part of the X-89 plan (T-0239).

    The Absol Colonial Redistribution moves only the units that were destroyed: the Hel-Titan the
    owner keeps is neither destroyed nor moved.
    """
    from src.core.hooks import agendas_pax

    state, position, planet = _x89_agenda_state(
        pax_registry, card="redistribution", units={"infantry": 2}, owner="p2"
    )
    state.players["p2"].faction = "titans"
    system = state.systems[position]
    unit_ops.place_units(state, system, planet, "p2", "pds", 1, UnitCause.PLACED)
    # The fake state has no map homes: the controller can move the removed units to this planet.
    monkeypatch.setattr(agendas_pax, "_home_planets", lambda _s, _r, _p: [planet])
    with BoundRegistry(pax_registry):
        agendas_pax.redistribution(state, "p1", {"outcome": planet})
        offer, form = _x89_offer(state, pax_registry)
        assert (form["min"], form["max"]) == (2, 2)  # 2 infantry + the Hel-Titan
        values = [option["value"] for option in form["options"]]
        assert any(value.startswith("pds") for value in values)  # the Hel-Titan is offered
        keep = [value for value in values if value.startswith("pds")] + [values[0]]
        after = _answer_x89(state, pax_registry, offer, {"survivors": keep})
    units = after.systems[position].planet_units[planet]["p2"]
    assert units.get("pds") == 1  # the Hel-Titan survived
    assert units.get("infantry") == 1  # 2 - 2 + 1
    effect = _redistribution_effect(after, "agendas:redistribution:pax")
    assert effect is not None
    assert effect.data["units"] == [["p2", "infantry", 1]]  # only the destroyed unit moves
