"""PAX unit upgrades: the Space Dock II family and the dock/ship upgrades (T-0113, R67.7-67.8).

One ``PaxCardCase`` per card: the same setup and act run once in an official game and once in a
PAX game, so the official card stays untouched and the PAX text produces its own result. The unit
data decides the numbers (PRODUCTION, capacity, combat); the code here only reads it. The home
mechanic ("this space dock and this planet") has its own tests: an official dock planet is NEVER
home, a PAX dock planet is home for its owner and for nobody else, and a multi-planet system does
not become wholly home.

Text sources: ``assets/data/units/black_spectrum.json`` (PAX units) and
``assets/data/technologies/black_spectrum.json`` (the seven cards). Rulings: ``C_units.md``,
``F_saar.md``, ``F_bastion.md``, ``F_lizix.md``, ``F_sol.md``, ``F_muaat.md``, ``R_anomalies.md``.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

import pytest

from src.core import (
    action_adjacency,
    action_cards,
    agenda_phase,
    battle,
    board_graph,
    board_reinforcements,
    breakthrough,
    capacity,
    coexistence,
    custodians,
    damage,
    faction_components,
    fleet_pool,
    floating_structures,
    invasion_common,
    map_anomalies,
    movement,
    movement_paths,
    objective_progress,
    payment,
    planet_stats,
    plots,
    production,
    retreat,
    rules_hooks,
    ship_roles,
    space_cannon,
    strategic_action,
    technology,
    triggers,
    unit_catalog,
    unit_ops,
)
from src.core.combat import resolve_unit_variant
from src.core.game_events import Duration, GameEvent, Moment
from src.core.game_state import (
    ActiveCombat,
    CombatStep,
    GameState,
    InvasionPhase,
    InvasionState,
    Phase,
    PlayerState,
    ProductionGrant,
    SystemState,
    TacticalStep,
)
from src.core.hex_grid import Hex, HexGrid
from src.core.production import ProductionOrder
from src.core.registry import StaticDataRegistry
from src.core.strategy_cards import common as strategy_common
from tests.pax_kit import PaxCardCase, PaxGame, PaxRun, bound_registry, run_pax_case
from tests.test_pax_ruling_coverage import pax_ruling

HOME = "100"
DOCK_SYSTEM = "000"
JORD = "jord"
BEREG = "bereg"


# ===================================================================================== helpers


def _value(run: PaxRun, fn: Any) -> Any:
    with bound_registry(run.registry):
        return fn()


def _check(condition: bool, message: str = "") -> None:
    assert condition, message


def _state(
    seed: int,
    *,
    faction: str = "sol",
    home: str = HOME,
) -> GameState:
    """p1 owns a dock on Jord (resources 4) in system 000; its home system is 100."""
    return GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        active_system=DOCK_SYSTEM,
        tactical_step=TacticalStep.PRODUCTION,
        seating_order=["p1", "p2"],
        players={
            "p1": PlayerState(player_id="p1", color="red", faction=faction, home_position=home),
            "p2": PlayerState(player_id="p2", color="blue", faction="sol"),
        },
        systems={
            DOCK_SYSTEM: SystemState(
                position=DOCK_SYSTEM,
                system_id="19",
                planet_owners={JORD: "p1"},
                planet_units={JORD: {"p1": {"spacedock": 1}}},
            ),
            home: SystemState(position=home, system_id="27"),
        },
        rng_seed=seed,
    )


def _techs(state: GameState, player_id: str, *aliases: str) -> None:
    state.players[player_id].technologies = list(aliases)


def _grid(*positions: str) -> HexGrid:
    grid = HexGrid()
    for position in positions or ("000", "001", "002", "003"):
        grid.place_system(position, "19")
    grid.build_edges()
    return grid


def _line_grid() -> HexGrid:
    """000 - 101 - 201 - 301: a straight line of 3 hops (hex-overridden coordinates)."""
    grid = HexGrid()
    for position, q in (("000", 0), ("101", 1), ("201", 2), ("301", 3)):
        grid.place_system(position, "19", hex_override=Hex(q, 0, -q))
    grid.build_edges()
    return grid


def _produce_fighters(game: PaxGame, count: int) -> None:
    """Drive the REAL production rule: the limit decides whether the order is legal."""
    game.state.players["p1"].trade_goods = 20
    try:
        game.state = production.produce(
            game.state, _grid(), game.registry, "p1",
            [ProductionOrder("fighter", count)],
        )
    except ValueError:
        pass  # the official limit rejects the order; the state is unchanged


# ===================================================================================== home rule


def test_official_dock_planet_is_never_home(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    state = _state(1)
    _techs(state, "p1", "sd2")
    with bound_registry(registry):
        assert board_graph.is_home_for_player(state, registry, "p1", planet=JORD) is False
        assert board_graph.home_positions_by_player(state, registry)["p1"] == [HOME]
        assert board_graph.dock_home_planets(state, registry, "p1") == set()


def test_pax_dock_planet_is_home_only_for_its_owner(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    state = _state(1)
    _techs(state, "p1", "sd2")
    with bound_registry(pax_registry):
        assert board_graph.is_home_for_player(state, pax_registry, "p1", planet=JORD) is True
        assert board_graph.is_home_for_player(state, pax_registry, "p2", planet=JORD) is False
        # Global sets keep the true homes; only an explicit opt-in sees the treated system, and
        # then only for the ACTIVE player. The true home always comes first.
        assert board_graph.home_positions_by_player(state, pax_registry)["p1"] == [HOME]
        assert board_graph.home_positions_by_player(
            state, pax_registry, treated=True
        )["p1"] == [HOME, DOCK_SYSTEM]
        state.active_player_id = "p2"
        assert board_graph.home_positions_by_player(
            state, pax_registry, treated=True
        )["p1"] == [HOME]
        assert board_graph.is_home_for_player(state, pax_registry, "p1", planet=JORD) is False


def test_pax_dock_is_home_only_during_its_owners_turn(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    state = _state(1)
    _techs(state, "p1", "sd2")
    with bound_registry(pax_registry):
        assert board_graph.is_home_for_player(state, pax_registry, "p1", planet=JORD)
        state.active_player_id = "p2"
        assert not board_graph.is_home_for_player(state, pax_registry, "p1", planet=JORD)
        assert not board_graph.dock_home_planets(state, pax_registry, "p1")


def test_pax_dock_does_not_make_the_whole_system_home(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    state = _state(1)
    _techs(state, "p1", "sd2")
    system = state.systems[DOCK_SYSTEM]
    system.planet_owners[BEREG] = "p1"
    system.planet_units[BEREG] = {"p1": {"infantry": 1}}
    with bound_registry(pax_registry):
        assert board_graph.is_home_for_player(
            state, pax_registry, "p1", position=DOCK_SYSTEM, planet=JORD
        )
        assert not board_graph.is_home_for_player(
            state, pax_registry, "p1", position=DOCK_SYSTEM, planet=BEREG
        )
        # A position-only query is the true home only: the treated planet does not make the
        # whole system home. Only the dock UNIT itself is treated as home.
        assert not board_graph.is_home_for_player(
            state, pax_registry, "p1", position=DOCK_SYSTEM
        )
        assert board_graph.is_home_for_player(
            state, pax_registry, "p1", position=DOCK_SYSTEM, base_type="spacedock"
        )


def test_floating_factory_home_is_the_players_planets_in_its_system(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    state = _state(1, faction="saar")
    _techs(state, "p1", "ffac2")
    system = state.systems[DOCK_SYSTEM]
    system.planet_units = {}
    system.space_units = {"p1": {"spacedock": 1}}
    system.planet_owners = {JORD: "p1", BEREG: "p1", "arnor": "p2"}
    state.systems["200"] = SystemState(
        position="200", system_id="19", planet_owners={"lodor": "p1"}
    )
    with bound_registry(pax_registry):
        assert floating_structures.floats(state, "p1", "spacedock") is True
        assert board_graph.dock_home_planets(state, pax_registry, "p1") == {JORD, BEREG}
        assert board_graph.is_treated_home_dock(
            state, pax_registry, "p1", DOCK_SYSTEM
        )
        assert not board_graph.is_home_for_player(state, pax_registry, "p1", planet="lodor")
    with bound_registry(registry):
        assert board_graph.dock_home_planets(state, registry, "p1") == set()


def test_sarween_counts_a_treated_dock(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    for reg, expected in ((registry, 0), (pax_registry, 1)):
        state = _state(1)
        _techs(state, "p1", "sd2", "st")
        with bound_registry(reg):
            assert production.sarween_home_docks(state, reg, "p1") == expected
            assert production.sarween_home_production(state, reg, "p1") is bool(expected)


# ===================================================================================== the cards


def test_official_sarween_counts_planet_docks_only(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """Item 4: the official game keeps the exact old count - a floating dock in the home system
    is not a "dock on a planet" for Sarween (R67.7 changed only the PAX card text)."""
    state = _state(1, faction="saar")
    _techs(state, "p1", "ffac2")
    state.players["p1"].home_position = DOCK_SYSTEM
    system = state.systems[DOCK_SYSTEM]
    system.planet_units = {}
    system.space_units = {"p1": {"spacedock": 1}}
    with bound_registry(registry):
        assert production.sarween_home_docks(state, registry, "p1") == 0
    with bound_registry(pax_registry):
        assert production.sarween_home_docks(state, pax_registry, "p1") == 1


def _sd2_case() -> PaxCardCase:
    def setup(state: GameState, _registry: StaticDataRegistry) -> None:
        _techs(state, "p1", "sd2", "st")

    def act(game: PaxGame) -> None:
        _produce_fighters(game, 9)

    def placed(run: PaxRun) -> int:
        return int(sum(run.after.production_placed.get("space", {}).values()))

    def docks(run: PaxRun) -> int:
        return int(_value(run, lambda: production.sarween_home_docks(
            run.after, run.registry, "p1"
        )))

    return PaxCardCase(
        component_key="technologies:sd2",
        setup=setup,
        act=act,
        expect_official=lambda run: _check(
            placed(run) == 0 and docks(run) == 0,
            "official Space Dock II: PRODUCTION 8 rejects 9 units, the dock planet is not home",
        ),
        expect_pax=lambda run: _check(
            placed(run) == 9 and docks(run) == 1,
            "PAX Space Dock II: PRODUCTION 9 produces 9 units and the dock planet is home",
        ),
        outcome=lambda run: (placed(run), docks(run)),
        visible=False,
    )


def _ffac2_case() -> PaxCardCase:
    def setup(state: GameState, _registry: StaticDataRegistry) -> None:
        _techs(state, "p1", "ffac2")
        system = state.systems[DOCK_SYSTEM]
        system.planet_units = {}
        system.space_units = {"p1": {"spacedock": 1}}
        system.planet_owners = {JORD: "p1", BEREG: "p1"}

    def homes(run: PaxRun) -> int:
        return len(_value(run, lambda: board_graph.dock_home_planets(
            run.after, run.registry, "p1"
        )))

    return PaxCardCase(
        component_key="technologies:ffac2",
        setup=setup,
        act=lambda _game: None,
        expect_official=lambda run: _check(
            homes(run) == 0 and _value(
                run, lambda: floating_structures.floats(run.after, "p1", "spacedock")
            ),
            "official Floating Factory II: floats, no home clause",
        ),
        expect_pax=lambda run: _check(
            homes(run) == 2,
            "PAX Floating Factory II: both planets in the dock's system are home",
        ),
        outcome=homes,
        visible=False,
    )


def _dt2_case() -> PaxCardCase:
    def setup(state: GameState, _registry: StaticDataRegistry) -> None:
        _techs(state, "p1", "dt2")
        state.players["p1"].faction = "cabal"
        state.systems[DOCK_SYSTEM].space_units = {"p1": {"fighter": 13}}

    def excess(run: PaxRun) -> bool:
        return bool(_value(run, lambda: capacity.players_with_excess(
            run.after, run.registry, DOCK_SYSTEM
        )))

    return PaxCardCase(
        component_key="technologies:dt2",
        setup=setup,
        act=lambda _game: None,
        expect_official=lambda run: _check(
            excess(run), "official Dimensional Tear II: 12 fighter slots, 13 fighters = excess"
        ),
        expect_pax=lambda run: _check(
            not excess(run), "PAX Dimensional Tear II: 13 slots, no excess"
        ),
        outcome=excess,
        visible=False,
    )


def _helios2_case() -> PaxCardCase:
    def setup(state: GameState, _registry: StaticDataRegistry) -> None:
        _techs(state, "p1", "helios2")
        state.players["p1"].faction = "bastion"

    def act(game: PaxGame) -> None:
        _produce_fighters(game, 11)

    def placed(run: PaxRun) -> int:
        return int(sum(run.after.production_placed.get("space", {}).values()))

    def resources(run: PaxRun) -> int:
        return int(_value(
            run, lambda: planet_stats.resources_of(run.after, run.registry, JORD)
        ))

    return PaxCardCase(
        component_key="technologies:helios2",
        setup=setup,
        act=act,
        expect_official=lambda run: _check(
            placed(run) == 0 and resources(run) == 6,
            "official Helios V2: +2 resources, PRODUCTION 10 rejects 11 units",
        ),
        expect_pax=lambda run: _check(
            placed(run) == 11 and resources(run) == 6,
            "PAX Helios V2: +2 resources, PRODUCTION 11 produces 11 units",
        ),
        outcome=placed,
        visible=False,
    )


def _sdn2_state(seed: int) -> GameState:
    state = _state(seed, faction="l1z1x")
    _techs(state, "p1", "sdn2", "gd")
    state.players["p1"].exhausted_technologies = ["gd"]
    state.players["p1"].strategic_cc = 1
    state.systems[DOCK_SYSTEM].space_units = {"p1": {"dreadnought": 1}}
    state.invasion = InvasionState(
        position=DOCK_SYSTEM,
        attacker="p1",
        phase=InvasionPhase.ESTABLISH,
        results=[{"planet": JORD, "previousOwner": None, "outcome": "captured"}],
    )
    return state


def _sdn2_case() -> PaxCardCase:
    def act(game: PaxGame) -> None:
        triggers.fire(
            game.state,
            GameEvent.INVASION,
            Moment.END,
            subject="p1",
            ctx={"position": DOCK_SYSTEM, "player": "p1"},
        )
        offers = [offer for offer in game.state.pending_offers if offer.player_id == "p1"]
        if offers:
            game.state = triggers.accept_offer(
                game.state, "p1", offers[0].id, {"technology": "gd"}
            )

    def readied(run: PaxRun) -> bool:
        return "gd" not in run.after.players["p1"].exhausted_technologies

    return PaxCardCase(
        component_key="technologies:sdn2",
        act=act,
        label="invasion:next",
        expect_official=lambda run: _check(
            "gd" in run.after.players["p1"].exhausted_technologies
            and not run.after.pending_offers,
            "official Super Dreadnought II: no after-invasion clause",
        ),
        expect_pax=lambda run: _check(
            readied(run) and run.after.players["p1"].strategic_cc == 0,
            "PAX Super Dreadnought II: spend a strategy token to ready a technology",
        ),
        outcome=readied,
        visible=True,
    )


def _ac2_state(seed: int) -> GameState:
    state = _state(seed, faction="sol")
    _techs(state, "p1", "ac2")
    state.active_system = "301"
    state.tactical_step = TacticalStep.MOVEMENT
    state.systems["000"].planet_units = {}
    state.systems["000"].space_units = {"p1": {"carrier": 1}}
    state.systems["101"] = SystemState(
        position="101", system_id="19", command_tokens=["p1"]
    )
    state.systems["201"] = SystemState(
        position="201", system_id="19", command_tokens=["p1"]
    )
    state.systems["301"] = SystemState(
        position="301", system_id="19", command_tokens=["p1"]
    )
    return state


def _ac2_case() -> PaxCardCase:
    route = ["000", "101", "201", "301"]

    def act(game: PaxGame) -> None:
        grid = _line_grid()
        legal, _reason = movement.can_move(
            game.state, grid, game.registry, "000", "carrier", "p1", route=route
        )
        if legal:
            game.state = movement.move_fleet(
                game.state, grid, game.registry, "000", {"carrier": 1}, {}, "p1",
                route=route,
            )

    def moved(run: PaxRun) -> int:
        return int(run.after.systems["301"].space_units.get("p1", {}).get("carrier", 0))

    return PaxCardCase(
        component_key="technologies:ac2",
        act=act,
        label="tactical:move:000",
        expect_official=lambda run: _check(
            moved(run) == 0, "official Advanced Carrier II: 3 hops are out of range"
        ),
        expect_pax=lambda run: _check(
            moved(run) == 1,
            "PAX Advanced Carrier II: the route bonus makes the 3-hop move legal",
        ),
        outcome=moved,
        visible=False,
    )


def _pws2_state(seed: int) -> GameState:
    state = _state(seed, faction="muaat")
    _techs(state, "p1", "pws2")
    state.systems[DOCK_SYSTEM].space_units = {"p1": {"warsun": 1}}
    state.systems["001"] = SystemState(
        position="001", system_id="19", space_units={"p1": {"flagship": 1}}
    )
    return state


def _pws2_case() -> PaxCardCase:
    def act(game: PaxGame) -> None:
        triggers.fire(
            game.state,
            GameEvent.UNIT_SUSTAIN_DAMAGE,
            Moment.AFTER,
            subject="p1",
            ctx={
                "player": "p1", "base_type": "warsun", "count": 1,
                "position": DOCK_SYSTEM, "zone": "space",
            },
        )
        offers = [offer for offer in game.state.pending_offers if offer.player_id == "p1"]
        if offers:
            game.state = triggers.accept_offer(
                game.state, "p1", offers[0].id, {"position": "001"}
            )

    def supernova(run: PaxRun) -> bool:
        with bound_registry(run.registry):
            found = map_anomalies.extra_anomalies(run.after)
        return map_anomalies.SUPERNOVA in found.get("001", set())

    return PaxCardCase(
        component_key="technologies:pws2",
        act=act,
        label="battle:assign:p1",
        expect_official=lambda run: _check(
            supernova(run) is False and not run.after.pending_offers,
            "official Prototype War Sun II: no supernova clause",
        ),
        expect_pax=lambda run: _check(
            supernova(run) is True,
            "PAX Prototype War Sun II: the flagship system is a supernova this action",
        ),
        outcome=supernova,
        visible=True,
    )


CASES = {
    "sd2": _sd2_case,
    "ffac2": _ffac2_case,
    "dt2": _dt2_case,
    "helios2": _helios2_case,
    "sdn2": _sdn2_case,
    "ac2": _ac2_case,
    "pws2": _pws2_case,
}

FACTORIES: dict[str, Any] = {
    "sd2": _state,
    "ffac2": _state,
    "dt2": _state,
    "helios2": _state,
    "sdn2": _sdn2_state,
    "ac2": _ac2_state,
    "pws2": _pws2_state,
}


@pytest.mark.parametrize("alias", sorted(CASES))
def test_pax_unit_upgrade(
    alias: str, registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    result = run_pax_case(
        CASES[alias](),
        state_factory=FACTORIES[alias],
        official=registry,
        pax=pax_registry,
    )
    assert result.pax.mode != result.official.mode


# ===================================================================================== the clauses


def test_pax_prototype_war_sun_strips_planetary_shield(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    from src.core import invasion_common

    for reg, active in ((registry, True), (pax_registry, False)):
        state = _state(1, faction="muaat")
        _techs(state, "p1", "pws2")
        system = state.systems[DOCK_SYSTEM]
        system.space_units = {"p1": {"warsun": 1}}
        system.planet_units = {JORD: {"p2": {"pds": 1}}}
        system.planet_owners = {JORD: "p2"}
        with bound_registry(reg):
            present, works = invasion_common.planet_shield(
                state, reg, DOCK_SYSTEM, JORD, exclude="p1"
            )
        assert present is True
        assert works is active


def test_pax_cabal_rift_is_re_registered(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    for reg in (registry, pax_registry):
        state = _state(1, faction="cabal")
        _techs(state, "p1", "dt2")
        with bound_registry(reg):
            found = map_anomalies.extra_anomalies(state)
            assert map_anomalies.GRAVITY_RIFT in found.get(DOCK_SYSTEM, set())
            assert movement_paths.rolls_at(state, "p1", DOCK_SYSTEM) is False


# ------------------------------------------------- Prototype War Sun II without SUSTAIN DAMAGE


def _pws2_combat_state(seed: int, *, tactical: bool = True) -> GameState:
    """p1 (Muaat) has a damaged war sun in the active system and the flagship in 001.

    A damaged war sun cannot use SUSTAIN DAMAGE, so the assigned hit destroys it - the second
    way to assign a hit that the card allows.
    """
    state = _state(seed, faction="muaat")
    _techs(state, "p1", "pws2")
    state.tactical_step = TacticalStep.SPACE_COMBAT if tactical else None
    state.active_system = DOCK_SYSTEM
    state.systems["001"] = SystemState(
        position="001", system_id="19", space_units={"p1": {"flagship": 1}}
    )
    system = state.systems[DOCK_SYSTEM]
    system.space_units = {"p1": {"warsun": 1}, "p2": {"dreadnought": 1}}
    damage.set_damaged(system, "space", "p1", "warsun", 1)
    combat = ActiveCombat(kind="space", position=DOCK_SYSTEM, attacker="p1", defender="p2")
    combat.step = CombatStep.ROLL
    combat.pending_hits = {"p1": 1}
    state.active_combat = combat
    return state


def _accept_pws2(state: GameState) -> GameState:
    offer = next(
        (o for o in state.pending_offers if "Prototype War Sun II" in o.label), None
    )
    assert offer is not None, [o.label for o in state.pending_offers]
    return triggers.accept_offer(state, "p1", offer.id, {"position": "001"})


def test_pax_war_sun_hit_without_sustain_still_offers_the_supernova(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _pws2_combat_state(1)
    grid = _grid()
    with bound_registry(pax_registry):
        state = battle._open_assign(state, grid, pax_registry)
        state = battle.assign_combat_hits(
            state, grid, pax_registry, "p1",
            sustain={}, destroy={}, destroy_damaged={"warsun": 1},
        )
        assert "warsun" not in state.systems[DOCK_SYSTEM].space_units.get("p1", {})
        state = _accept_pws2(state)
        found = map_anomalies.extra_anomalies(state)
    assert map_anomalies.SUPERNOVA in found.get("001", set())


def test_pax_war_sun_destroyed_by_an_effect_does_not_offer_the_supernova(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _pws2_combat_state(2)
    with bound_registry(pax_registry):
        unit_ops.remove_units(
            state, state.systems[DOCK_SYSTEM], "space", "p1", "warsun", 1,
            unit_ops.UnitCause.DESTROYED,
        )
        offered = [o for o in state.pending_offers if "Prototype War Sun II" in o.label]
    assert not offered


@pax_ruling("C_technology/prototype-war-sun-ii/3", "C_units/prototype-war-sun-ii/6")
def test_pax_war_sun_supernova_ends_with_the_turn(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _pws2_combat_state(4)
    grid = _grid()
    with bound_registry(pax_registry):
        state = battle._open_assign(state, grid, pax_registry)
        state = battle.assign_combat_hits(
            state, grid, pax_registry, "p1",
            sustain={}, destroy={}, destroy_damaged={"warsun": 1},
        )
        state = _accept_pws2(state)
        effect = next(e for e in state.active_effects if e.key == map_anomalies.SUPERNOVA_EFFECT)
        assert effect.scope == Duration.TURN.value
        triggers.fire(
            state, GameEvent.TACTICAL_ACTION, Moment.END, subject="p1",
            ctx={"player": "p1", "position": DOCK_SYSTEM},
        )
        # The action ended, the turn did not: the supernova stays (user decision K11).
        assert map_anomalies.SUPERNOVA in map_anomalies.extra_anomalies(state).get(
            "001", set()
        )
        triggers.fire(
            state, GameEvent.TURN, Moment.END, subject="p1", ctx={"player": "p1"},
        )
        assert map_anomalies.SUPERNOVA not in map_anomalies.extra_anomalies(state).get(
            "001", set()
        )


@pax_ruling("C_technology/prototype-war-sun-ii/3", "C_units/prototype-war-sun-ii/6")
def test_pax_war_sun_supernova_survives_a_component_action_combat(
    pax_registry: StaticDataRegistry,
) -> None:
    """A combat inside a component action does not end the action: the effect lasts the turn."""
    state = _pws2_combat_state(3, tactical=False)
    grid = _grid()
    with bound_registry(pax_registry):
        state = battle._open_assign(state, grid, pax_registry)
        state = battle.assign_combat_hits(
            state, grid, pax_registry, "p1",
            sustain={}, destroy={}, destroy_damaged={"warsun": 1},
        )
        state = _accept_pws2(state)
        effect = next(e for e in state.active_effects if e.key == map_anomalies.SUPERNOVA_EFFECT)
        assert effect.scope == Duration.TURN.value
        assert map_anomalies.SUPERNOVA in map_anomalies.extra_anomalies(state).get(
            "001", set()
        )
        triggers.fire(
            state, GameEvent.COMBAT, Moment.END, subject="p1",
            ctx={"kind": "space", "position": DOCK_SYSTEM},
        )
        assert map_anomalies.SUPERNOVA in map_anomalies.extra_anomalies(state).get(
            "001", set()
        )
        triggers.fire(
            state, GameEvent.TURN, Moment.END, subject="p1", ctx={"player": "p1"},
        )
        assert map_anomalies.SUPERNOVA not in map_anomalies.extra_anomalies(state).get(
            "001", set()
        )


# ====================================================================== T-0391: lazax ... archon
#
# Body-checked PAX proofs for the W3-TE-5 todo points. Points whose every clause is already
# asserted by a PAX test elsewhere are proposed as covered-by-flow in the ticket Result (the
# status file is the orchestrator's to edit); everything else gets a test here on the PAX set.


@contextmanager
def _r39_grid(grid: HexGrid) -> Iterator[None]:
    board_graph.bind_grid_provider(lambda: grid)
    try:
        yield
    finally:
        board_graph.bind_grid_provider(None)


def _r39_state(p1: str = "sol", p2: str = "sol", active: str = "p1") -> GameState:
    return GameState(
        phase=Phase.ACTION,
        active_player_id=active,
        active_system="000",
        seating_order=["p1", "p2"],
        players={
            "p1": PlayerState(player_id="p1", color="red", faction=p1),
            "p2": PlayerState(player_id="p2", color="blue", faction=p2),
        },
        rng_seed=1,
    )


def _r39_add(
    state: GameState, position: str, tile: str, planets: tuple[str, ...] = ()
) -> SystemState:
    system = SystemState(position=position, system_id=tile)
    for planet in planets:
        system.planet_units.setdefault(planet, {})
    state.systems[position] = system
    return system


def _r39_tiles(pairs: list[tuple[str, str, list[str]]]) -> HexGrid:
    grid = HexGrid()
    for position, tile, wormholes in pairs:
        grid.place_system(position, tile, wormholes=wormholes)
    grid.build_edges()
    return grid


def _r39_line_grid() -> HexGrid:
    """000 - 101 - 201 - 301 in a straight line (hex-overridden coordinates)."""
    grid = HexGrid()
    line = (("000", "19", 0), ("101", "20", 1), ("201", "21", 2), ("301", "22", 3))
    for position, tile, q in line:
        grid.place_system(position, tile, hex_override=Hex(q, 0, -q))
    grid.build_edges()
    return grid


def _r39_offers(state: GameState, player_id: str, text: str) -> list[Any]:
    return [o for o in state.pending_offers if o.player_id == player_id and text in o.label]


def _r39_accept(state: GameState, player_id: str, text: str, params: dict[str, Any]) -> GameState:
    offer = _r39_offers(state, player_id, text)[0]
    return triggers.accept_offer(state, player_id, offer.id, params)


# --------------------------------------------------------------- Lazax Gate Folding


@pax_ruling("C_technology/lazax-gate-folding/1")
def test_pax_lazax_no_wormhole_clause_for_other_players(
    pax_registry: StaticDataRegistry,
) -> None:
    """User decision 2026-12-12: the PAX card has no wormhole clause, so during the Winnu
    action at Mecatol no path opens for other players: no Deep Space Cannon from the alpha
    system, no retreat to it, and no Dimensional Splicer in the Mecatol system."""
    with bound_registry(pax_registry):
        state = _r39_state(p1="winnu")
        state.players["p1"].technologies = ["lgf"]
        state.active_system = "000"
        state.tactical_step = TacticalStep.SPACE_CANNON
        mecatol = _r39_add(state, "000", "18", ("mr",))
        alpha = _r39_add(state, "301", "26", ("lodor",))
        _r39_add(state, "101", "20")
        grid = _r39_tiles([("000", "18", []), ("301", "26", ["alpha"]), ("101", "20", [])])
        with _r39_grid(grid):
            state.players["p2"].technologies = ["pds2"]  # PDS II: Deep Space Cannon
            alpha.planet_units = {"lodor": {"p2": {"pds": 1}}}
            alpha.planet_owners = {"lodor": "p2"}
            shooters = space_cannon.offense_shooters(state, grid, pax_registry, "p2")
            assert shooters == [], "no Deep Space Cannon via Mecatol"
            mecatol.space_units = {"p1": {"carrier": 1}, "p2": {"cruiser": 1}}
            alpha.planet_units, alpha.planet_owners = {}, {}
            alpha.space_units = {"p1": {"carrier": 1}}
            assert "301" not in retreat.retreat_destinations(state, grid, "000", "p2")
            state.players["p1"].faction = "ghost"
            state.players["p1"].technologies = ["ds"]
            state.players["p2"].faction = "winnu"
            state.players["p2"].technologies = ["lgf"]
            state.active_player_id = "p2"
            state.tactical_step = TacticalStep.SPACE_COMBAT
            mecatol.space_units = {"p1": {"cruiser": 1}, "p2": {"destroyer": 1}}
            state.active_combat = ActiveCombat(
                kind="space", position="000", attacker="p2", defender="p1"
            )
            triggers.fire(
                state, GameEvent.COMBAT, Moment.START, subject="p1",
                ctx={"kind": "space", "position": "000", "attacker": "p2",
                     "defender": "p1", "player": "p1"},
            )
            assert not _r39_offers(state, "p1", "Dimensional Splicer")


@pax_ruling("C_technology/lazax-gate-folding/2", "C_technology/lazax-gate-folding/5")
def test_pax_lazax_mecatol_adjacent_to_structure_systems(
    pax_registry: StaticDataRegistry,
) -> None:
    """Points 2+5: the first clause treats Mecatol Rex as adjacent to each system with your
    structures for this tactical action - and the adjacency remains while the card is exhausted
    (real offer, then the movement layer's adjacency)."""
    with bound_registry(pax_registry):
        state = _r39_state(p1="winnu")
        state.players["p1"].technologies = ["lgf"]
        state.active_system = "101"
        state.tactical_step = TacticalStep.MOVEMENT
        _r39_add(state, "000", "18", ("mr",))
        structure = _r39_add(state, "402", "20")
        planet = pax_registry.systems["20"].planets[0]
        structure.planet_units = {planet: {"p1": {"pds": 1}}}
        structure.planet_owners = {planet: "p1"}
        _r39_add(state, "101", "20")
        grid = _r39_tiles([("000", "18", []), ("402", "20", []), ("101", "20", [])])
        with _r39_grid(grid):
            assert "402" not in action_adjacency.neighbors(state, grid, "000")
            triggers.fire(
                state, GameEvent.SYSTEM_ACTIVATED, Moment.AFTER, subject="p1",
                ctx={"player": "p1", "position": "101"},
            )
            state.adopt(_r39_accept(state, "p1", "Lazax Gate Folding", {}))
            assert "lgf" in state.players["p1"].exhausted_technologies
            assert "402" in action_adjacency.neighbors(state, grid, "000")
            assert "000" in action_adjacency.neighbors(state, grid, "402")
            assert action_adjacency.are_adjacent(state, grid, "000", "402")


@pax_ruling("C_technology/lazax-gate-folding/3")
def test_pax_lazax_action_needs_no_mecatol_control_but_removes_the_token(
    pax_registry: StaticDataRegistry,
) -> None:
    """Point 3: the ACTION needs no Mecatol control (p2 owns it) and still removes the Custodians
    token first; the removal is the standard landing gate (6 influence). The landing player is
    deliberately non-Winnu (an assimilated Lazax Gate Folding): Blood Ties would make a Winnu's
    removal free and mask the 6-influence clause this point asserts."""
    with bound_registry(pax_registry):
        state = _r39_state(p1="nekro")
        state.players["p1"].technologies = ["lgf"]
        state.players["p1"].trade_goods = 6
        mecatol = _r39_add(state, "000", "18", ("mr",))
        mecatol.planet_units["mr"] = {"p2": {"infantry": 1}}
        mecatol.planet_owners["mr"] = "p2"
        assert custodians.on_board(state)
        assert custodians.removal_cost(state, "p1") == custodians.INFLUENCE_COST == 6
        effect = rules_hooks.effect_for("technologies:lgf")
        assert effect is not None
        with pytest.raises(ValueError, match="costs 6 influence"):
            effect(state.clone(), pax_registry, "p1", {"trade_goods": 5})
        assert custodians.on_board(state), "the underpaid attempt removes nothing"
        effect(state, pax_registry, "p1", {"trade_goods": 6})
        assert state.players["p1"].trade_goods == 0, "the landing player paid the 6 influence"
        assert state.systems["000"].planet_owners["mr"] == "p2"  # never controlled it
        assert not custodians.on_board(state), "the token is removed before the landing"
        assert state.objectives.scored.get("custodians") == ["p1"]
        # 2 infantry: committing player did not own the token before the removal.
        assert state.systems["000"].planet_units["mr"]["p1"]["infantry"] == 2
        assert state.invasion is None, "p2 controls Mecatol Rex: the units coexist"
        assert state.systems["000"].coexisting.get("mr") == ["p1"]


# --------------------------------------------------------------- Hegemonic Trade Policy


@pax_ruling("C_technology/hegemonic-trade-policy/1", "C_technology/hegemonic-trade-policy/2")
def test_pax_hegemonic_swap_changes_production_without_exhausting(
    pax_registry: StaticDataRegistry,
) -> None:
    """Points 1+2: the swap changes a dock's PRODUCTION value; the PAX card has no exhaust, works
    on every PRODUCTION use, and lasts the tactical action (the turn outside one)."""
    with bound_registry(pax_registry):
        planet = pax_registry.systems["19"].planets[0]  # Wellon: 1 resource / 2 influence
        assert (pax_registry.planets[planet].resources,
                pax_registry.planets[planet].influence) == (1, 2)
        grid = _r39_tiles([("000", "19", [])])
        with _r39_grid(grid):
            state = _r39_state(p1="winnu")
            state.players["p1"].technologies = ["htp"]
            state.tactical_step = TacticalStep.PRODUCTION
            system = _r39_add(state, "000", "19", (planet,))
            system.planet_units[planet] = {"p1": {"spacedock": 1}}
            system.planet_owners[planet] = "p1"
            before = production.system_production_value(state, grid, pax_registry, "p1", "000")
            ability = rules_hooks.ability_for("htp")
            assert ability is not None
            ability[0](state, pax_registry, "p1", {"planet": planet})
            after = production.system_production_value(state, grid, pax_registry, "p1", "000")
            assert after - before == 1, "Wellon dock: PRODUCTION follows the swapped value"
            assert "htp" not in state.players["p1"].exhausted_technologies
            assert [e.scope for e in state.active_effects] == [Duration.TACTICAL_ACTION.value]
            ability[0](state, pax_registry, "p1", {"planet": planet})  # still usable: no exhaust
            # Outside a tactical action (standalone strategy grant): the swap lasts the turn.
            idle = _r39_state(p1="winnu")
            idle.players["p1"].technologies = ["htp"]
            idle.tactical_step = None
            idle.active_system = None
            other = _r39_add(idle, "000", "19", (planet,))
            other.planet_owners[planet] = "p1"
            idle.production_grant = ProductionGrant(
                player_id="p1", position="000", standalone=True
            )
            ability[0](idle, pax_registry, "p1", {"planet": planet})
            assert [e.scope for e in idle.active_effects] == [Duration.TURN.value]
            assert "htp" not in idle.players["p1"].exhausted_technologies


# --------------------------------------------------------------- Valkyrie Particle Weave


@pax_ruling("C_technology/valkyrie-particle-weave/1")
def test_pax_valkyrie_hit_mandatory_before_assignment(
    pax_registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Point 1: the extra hit is added at the Roll Dice step (present before any assignment or
    cancellation), is produced even when the N'orr rolled zero dice hits, and is mandatory only
    when the opponent produced a hit."""

    def rolled(attacker: list[int], defender: list[int]) -> GameState:
        state = _r39_state(p1="sardakk")
        state.players["p1"].technologies = ["vpw"]
        system = _r39_add(state, "000", "19", ("jord",))
        system.planet_units["jord"] = {
            "p2": {"infantry": len(attacker)},
            "p1": {"infantry": len(defender)},
        }
        system.planet_owners["jord"] = "p1"
        state.active_combat = ActiveCombat(
            kind="ground", position="000", planet="jord", attacker="p2", defender="p1",
            step=CombatStep.ROLL,
        )
        queue = iter([attacker, defender])

        def fake_roll(
            _state: GameState, count: int, _sides: int = 10
        ) -> tuple[GameState, list[int]]:
            values = next(queue)
            assert len(values) == count
            return _state, list(values)

        monkeypatch.setattr(battle, "roll_dice", fake_roll)
        grid = _r39_tiles([("000", "19", [])])
        with _r39_grid(grid):
            return battle.roll_round(state, grid, pax_registry)

    with bound_registry(pax_registry):
        zero_own = rolled([10, 1], [1, 1])  # attacker 1 hit, N'orr 0 dice hits
        combat = zero_own.active_combat
        assert combat is not None
        assert combat.pending_hits == {"p1": 1, "p2": 1}  # attacker's hit + mandatory VPW hit
        no_opp = rolled([1, 1], [10, 1])  # opponent produced no hit: no VPW hit
        combat = no_opp.active_combat
        assert combat is not None
        assert combat.pending_hits == {"p1": 0, "p2": 1}  # only the N'orr's own dice hit


# --------------------------------------------------------------- Magmus Reactor


@pax_ruling("C_technology/magmus-reactor/1")
def test_pax_magmus_commodity_after_placement_cannot_pay_for_it(
    pax_registry: StaticDataRegistry,
) -> None:
    """Point 1: the commodity is gained only after the placement, so it cannot pay for the units
    just placed (an unfunded production fails outright; a funded one gains the commodity after)."""
    with bound_registry(pax_registry):
        state = _r39_state(p1="muaat")
        state.players["p1"].technologies = ["mr"]
        state.players["p1"].commodity_value = 4
        state.tactical_step = TacticalStep.PRODUCTION
        system = _r39_add(state, "000", "19", ("jord",))
        system.planet_units["jord"] = {"p1": {"spacedock": 1}}
        system.planet_owners["jord"] = "p1"
        state.players["p1"].exhausted_planets = ["jord"]
        _r39_add(state, "104", "43")  # supernova, adjacent to 000 on this grid
        grid = _r39_tiles([("000", "19", []), ("104", "43", [])])
        with _r39_grid(grid):
            with pytest.raises(ValueError, match="Not enough resources"):
                production.produce(
                    state.clone(), grid, pax_registry, "p1", [ProductionOrder("fighter", 1)]
                )
            assert state.players["p1"].commodities == 0
            state.players["p1"].exhausted_planets = []
            out = production.produce(
                state, grid, pax_registry, "p1", [ProductionOrder("fighter", 1)]
            )
            assert out.systems["000"].space_units.get("p1", {}).get("fighter") == 1
            assert out.players["p1"].commodities == 0, "the offer waits for the player's answer"
            out.adopt(_r39_accept(out, "p1", "Magmus Reactor", {}))
            assert out.players["p1"].commodities == 1


@pax_ruling("C_technology/magmus-reactor/2")
def test_pax_magmus_commodity_once_per_turn_outside_tactical_action(
    pax_registry: StaticDataRegistry,
) -> None:
    """Point 2, turn half: the tactical-action marker is proven by
    ``test_magmus_commodity_is_once_per_action``; outside a tactical action the once-per-action
    marker lives for the turn, so a second placement in the same turn gains nothing and the
    next turn gains again."""
    from src.core import active_effects

    with bound_registry(pax_registry):
        state = _r39_state(p1="muaat")
        state.players["p1"].technologies = ["mr"]
        state.players["p1"].commodity_value = 4
        state.tactical_step = None
        _r39_add(state, "000", "43")  # the supernova system itself
        grid = _r39_tiles([("000", "43", [])])
        with _r39_grid(grid):

            def place() -> None:
                triggers.fire(
                    state, GameEvent.UNIT_PLACED, Moment.AFTER, subject="p1",
                    ctx={"player": "p1", "position": "000", "base_type": "fighter",
                         "zone": "space", "count": 1},
                )
                offers = _r39_offers(state, "p1", "Magmus Reactor")
                if offers:
                    state.adopt(triggers.accept_offer(state, "p1", offers[0].id, {}))

            place()
            assert state.players["p1"].commodities == 1
            marker = next(e for e in state.active_effects if e.key == "technologies:mr:commodity")
            assert marker.scope == Duration.TURN.value
            assert marker.owner == "p1"
            place()  # same turn, another placement: no second commodity
            assert state.players["p1"].commodities == 1
            active_effects.expire(state, Duration.TURN)  # a new turn starts
            place()
            assert state.players["p1"].commodities == 2


@pax_ruling("C_technology/magmus-reactor/3")
def test_pax_magmus_supernova_produces_but_is_not_a_dock(pax_registry: StaticDataRegistry) -> None:
    """Point 3: the supernova counts as a unit using PRODUCTION (limit 5, Sarween discount) but
    is not a space dock (no home-dock Sarween count)."""
    with bound_registry(pax_registry):
        state = _r39_state(p1="muaat")
        state.players["p1"].technologies = ["mr", "st"]
        state.players["p1"].trade_goods = 30
        state.tactical_step = TacticalStep.PRODUCTION
        state.active_system = "104"
        nova = _r39_add(state, "104", "43")
        nova.space_units = {"p1": {"destroyer": 1}}
        grid = _r39_tiles([("104", "43", [])])
        with _r39_grid(grid):
            producers = production.producers(state, pax_registry, "p1", "104")
            assert [(p.zone, p.value) for p in producers] == [("space", 5)]
            assert production.remaining_production(state, grid, pax_registry, "p1") == 5
            assert production.sarween_home_docks(state, pax_registry, "p1") == 0
            out = production.produce(
                state, grid, pax_registry, "p1", [ProductionOrder("cruiser", 1)]
            )
            assert out.players["p1"].trade_goods == 29, "Sarween: a cruiser costs 2 - 1"
            with pytest.raises(ValueError, match="Production limit"):
                production.produce(
                    state.clone(), grid, pax_registry, "p1", [ProductionOrder("fighter", 6)]
                )


# --------------------------------------------------------------- Dimensional Splicer


@pax_ruling("C_technology/dimensional-splicer/1")
def test_pax_splicer_any_wormhole_including_hil_colish(
    pax_registry: StaticDataRegistry,
) -> None:
    """Point 1: any wormhole triggers the PAX Splicer - a printed alpha and the Hil Colish
    flagship wormhole in a wormhole-free system both open the offer at combat start."""
    with bound_registry(pax_registry):
        for tile, extra in (("26", {}), ("20", {"flagship": 1})):
            state = _r39_state(p1="ghost")
            state.players["p1"].technologies = ["ds"]
            system = _r39_add(state, "000", tile)
            system.space_units = {"p1": {"destroyer": 1, **extra}, "p2": {"cruiser": 1}}
            state.active_combat = ActiveCombat(
                kind="space", position="000", attacker="p1", defender="p2"
            )
            grid = _r39_tiles([("000", tile, [])])
            with _r39_grid(grid):
                assert board_graph.wormhole_list(state, pax_registry, "000")
                triggers.fire(
                    state, GameEvent.COMBAT, Moment.START, subject="p1",
                    ctx={"kind": "space", "position": "000", "attacker": "p1",
                         "defender": "p2", "player": "p1"},
                )
                assert _r39_offers(state, "p1", "Dimensional Splicer")


@pax_ruling("C_technology/dimensional-splicer/3")
def test_pax_splicer_chosen_ship_sustains_then_direct_hit(
    pax_registry: StaticDataRegistry,
) -> None:
    """Point 3: only the chosen ship may cancel its Splicer hit with SUSTAIN DAMAGE (another
    ship with that ability cannot), and Direct Hit may then be played against it."""
    with bound_registry(pax_registry):
        state = _r39_state(p1="ghost")
        state.players["p1"].technologies = ["ds"]
        state.tactical_step = TacticalStep.SPACE_COMBAT
        system = _r39_add(state, "000", "82b", ("mallice",))
        system.space_units = {
            "p1": {"destroyer": 1},
            "p2": {"cruiser": 1, "dreadnought": 2, "flagship": 1},
        }
        grid = _r39_tiles([("000", "82b", [])])
        with _r39_grid(grid):
            state = battle.start_combat(state, grid, pax_registry)
            state = _r39_accept(
                state, "p1", "Dimensional Splicer",
                {"target1": "dreadnought", "target2": "dreadnought"},
            )
            state = battle.resume_after_triggers(state, grid, pax_registry)
            combat = state.active_combat
            assert combat is not None and combat.pending_hits == {"p2": 2}
            with pytest.raises(ValueError, match="Dimensional Splicer"):
                battle.assign_combat_hits(
                    state.clone(), grid, pax_registry, "p2", sustain={"flagship": 1},
                    destroy={"dreadnought": 1}, destroy_damaged={},
                )
            state.players["p1"].private.action_cards = ["dh1"]
            out = battle.assign_combat_hits(
                state, grid, pax_registry, "p2", sustain={"dreadnought": 1},
                destroy={"dreadnought": 1}, destroy_damaged={},
            )
            assert out.systems["000"].damaged_units["space"]["p2"] == {"dreadnought": 1}
            row = next(r for r in action_cards.playability(out, pax_registry, "p1")
                       if r["card_id"] == "dh1")
            assert row["playable"], "Direct Hit may be played against the sustained ship"
            played, _events = action_cards.play_action_card(
                out, pax_registry, "p1", "dh1", {"ship": "dreadnought"}
            )
            assert "dreadnought" not in played.systems["000"].space_units.get("p2", {})


# --------------------------------------------------------------- Aerie Hololattice


def _r39_aerie_state(pax_registry: StaticDataRegistry) -> tuple[GameState, HexGrid]:
    """p2 (with Light/Wave Deflector) flies 101 -> 102 -> 103; the Argent's PDS sits in 102."""
    state = _r39_state(p1="argent", p2="sol", active="p2")
    state.players["p1"].technologies = ["ah"]
    state.players["p2"].technologies = ["lwd"]
    state.active_system = "103"
    start = _r39_add(state, "101", "20")
    start.space_units = {"p2": {"cruiser": 1}}
    planet = pax_registry.systems["21"].planets[0]
    middle = _r39_add(state, "102", "21", (planet,))
    middle.planet_units[planet] = {"p1": {"pds": 1}}
    middle.planet_owners[planet] = "p1"
    _r39_add(state, "103", "22")
    grid = HexGrid()
    for position, tile, q in (("101", "20", 0), ("102", "21", 1), ("103", "22", 2)):
        grid.place_system(position, tile, hex_override=Hex(q, 0, -q))
    grid.build_edges()
    return state, grid


@pax_ruling("C_technology/aerie-hololattice/1", "C_technology/aerie-hololattice/3")
def test_pax_hololattice_blocks_lwd_mover_until_allowed(
    pax_registry: StaticDataRegistry,
) -> None:
    """Points 1+3: a Light/Wave Deflector mover cannot pass through the Argent's structure
    system; the owner's allow offer names that mover for this tactical action - declining it
    leaves the passage blocked, accepting it opens the route."""
    with bound_registry(pax_registry):
        for accept in (False, True):
            state, grid = _r39_aerie_state(pax_registry)
            with _r39_grid(grid):
                route = ["101", "102", "103"]
                assert movement.route_error(state, grid, route, "p2", "cruiser") is not None
                triggers.fire(
                    state, GameEvent.SYSTEM_ACTIVATED, Moment.AFTER, subject="p2",
                    ctx={"player": "p2", "position": "101"},
                )
                offer = _r39_offers(state, "p1", "Aerie Hololattice")[0]
                if accept:
                    state.adopt(triggers.accept_offer(state, "p1", offer.id, {}))
                else:
                    state.adopt(triggers.decline_offer(state, "p1", offer.id))
                blocked = movement.route_error(state, grid, route, "p2", "cruiser") is not None
                assert blocked is (not accept)
                if accept:
                    effect = next(e for e in state.active_effects if e.key.endswith("pax_allow"))
                    assert effect.owner == "p1" and effect.data["mover"] == "p2"
                    assert effect.scope == Duration.TACTICAL_ACTION.value


@pax_ruling("C_technology/aerie-hololattice/2", "C_technology/aerie-hololattice/5")
def test_pax_hololattice_production_one_on_exhausted_planet(
    pax_registry: StaticDataRegistry,
) -> None:
    """Points 2+5: the structure planet gains PRODUCTION 1 and counts as being on itself for
    ground forces even while exhausted; it counts for Sarween but is not a space dock."""
    with bound_registry(pax_registry):
        state = _r39_state(p1="argent")
        state.players["p1"].technologies = ["ah", "st"]
        state.players["p1"].trade_goods = 10
        planet = pax_registry.systems["20"].planets[0]
        system = _r39_add(state, "101", "20", (planet,))
        system.planet_units[planet] = {"p1": {"pds": 1}}
        system.planet_owners[planet] = "p1"
        state.players["p1"].exhausted_planets = [planet]
        state.active_system = "101"
        state.tactical_step = TacticalStep.PRODUCTION
        grid = _r39_tiles([("101", "20", [])])
        with _r39_grid(grid):
            producers = production.producers(state, pax_registry, "p1", "101")
            assert [(p.zone, p.value) for p in producers] == [(planet, 1)]
            assert production.allowed_ground_zones(state, pax_registry, "p1", "101") == [planet]
            assert production.sarween_home_docks(state, pax_registry, "p1") == 0
            out = production.produce(
                state, grid, pax_registry, "p1",
                [ProductionOrder("infantry", 1, zone=planet)],
            )
            assert out.systems["101"].planet_units[planet]["p1"]["infantry"] == 1
            assert out.players["p1"].trade_goods == 10, "Sarween covers the 1-cost infantry"


@pax_ruling("C_technology/aerie-hololattice/4")
def test_pax_hololattice_move_out_needs_structure_and_token(
    pax_registry: StaticDataRegistry,
) -> None:
    """Point 4: the move-out clause is offered after activation and permits leaving only a
    system containing both the owner's structure and their command token."""
    with bound_registry(pax_registry):
        state = _r39_state(p1="argent")
        state.players["p1"].technologies = ["ah"]
        state.active_system = "000"
        _r39_add(state, "000", "19")
        planet = pax_registry.systems["20"].planets[0]
        both = _r39_add(state, "101", "20", (planet,))
        both.planet_units[planet] = {"p1": {"pds": 1}}
        both.planet_owners[planet] = "p1"
        both.command_tokens = ["p1"]
        both.space_units = {"p1": {"cruiser": 1}}
        structure_only = _r39_add(state, "102", "21")
        other_planet = pax_registry.systems["21"].planets[0]
        structure_only.planet_units[other_planet] = {"p1": {"pds": 1}}
        structure_only.space_units = {"p1": {"cruiser": 1}}
        token_only = _r39_add(state, "103", "22")
        token_only.command_tokens = ["p1"]
        token_only.space_units = {"p1": {"cruiser": 1}}
        grid = _r39_tiles(
            [("000", "19", []), ("101", "20", []), ("102", "21", []), ("103", "22", [])]
        )
        with _r39_grid(grid):
            triggers.fire(
                state, GameEvent.SYSTEM_ACTIVATED, Moment.AFTER, subject="p1",
                ctx={"player": "p1", "position": "000"},
            )
            state.adopt(_r39_accept(state, "p1", "Aerie Hololattice", {}))
            assert "ah" in state.players["p1"].exhausted_technologies
            point = rules_hooks.POINT_MOVEMENT_IGNORE_OWN_CC
            assert rules_hooks.permits(point, state, "p1", {"position": "101"})
            assert not rules_hooks.permits(point, state, "p1", {"position": "102"})
            assert not rules_hooks.permits(point, state, "p1", {"position": "103"})


# --------------------------------------------------------------- Breakthroughs (general)


@pax_ruling("C_technology/breakthroughs/1")
def test_pax_breakthrough_is_a_faction_card_nekro_has_no_synergy(
    pax_registry: StaticDataRegistry,
) -> None:
    """Point 1: a breakthrough is a faction card carrying abilities and a synergy - Sol's gives
    its colour pair once unlocked, the Nekro's gives none."""
    with bound_registry(pax_registry):
        covered = rules_hooks.covered_components(pax_registry)
        for faction in ("sol", "nekro"):
            card = pax_registry.breakthrough_for_faction(faction)
            assert card is not None and card.faction == faction
            assert f"breakthroughs:{card.id}" in covered, f"{card.id} carries coded abilities"
            state = _r39_state(p1=faction)
            state.players["p1"].breakthrough_unlocked = True
            synergy = technology.synergy(state, pax_registry, "p1")
            if faction == "sol":
                assert synergy == ("BIOTIC", "CYBERNETIC")
            else:
                assert card.synergy == ["NONE"]
                assert synergy is None


@pax_ruling("C_technology/breakthroughs/2")
def test_pax_breakthrough_passive_stays_while_exhausted(
    pax_registry: StaticDataRegistry,
) -> None:
    """Point 2: with a passive and an exhaust ability (Crimson's Resonance Generator), the
    passive +1 move still applies while the card is exhausted - only the ACTION is blocked."""
    with bound_registry(pax_registry):
        state = _r39_state(p1="crimson")
        state.players["p1"].breakthrough_unlocked = True
        state.players["p1"].home_position = "000"
        for position, tile in (("000", "19"), ("101", "20"), ("201", "21"), ("301", "22")):
            _r39_add(state, position, tile)
        state.systems["000"].space_units = {"p1": {"cruiser": 1}}
        state.systems["000"].breaches_active = 1  # the passive's active-breach clause
        state.active_system = "301"
        state.tactical_step = TacticalStep.MOVEMENT
        grid = _r39_line_grid()
        route = ["000", "101", "201", "301"]  # 3 hops: a cruiser (move 2) needs the +1
        with _r39_grid(grid):
            legal, _reason = movement.can_move(
                state, grid, pax_registry, "000", "cruiser", "p1", route=route
            )
            assert legal
            assert faction_components.block_reason(
                state, pax_registry, "p1", "breakthrough", "crimsonbt"
            ) is None
            state.players["p1"].breakthrough_exhausted = True
            legal, _reason = movement.can_move(
                state, grid, pax_registry, "000", "cruiser", "p1", route=route
            )
            assert legal, "the passive move bonus survives exhaustion"
            assert faction_components.block_reason(
                state, pax_registry, "p1", "breakthrough", "crimsonbt"
            ) == "Your breakthrough is exhausted."


# --------------------------------------------------------------- The Sowing / The Reaping


@pax_ruling("C_technology/the-sowing/2")
def test_pax_sowing_has_no_gain_clause(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """Point 2: gaining The Sowing opens its offer in an official game but not in a PAX game -
    the PAX card has no "when you gain this card" clause."""
    from tests.factions.test_firmament import _state as firmament_state

    for reg, expect_offer in ((registry, True), (pax_registry, False)):
        with bound_registry(reg):
            state = firmament_state(reg)
            state.players["p1"].trade_goods = 5
            card = breakthrough.unlock_breakthrough(state, reg, "p1")
            assert card is not None
            assert bool(_r39_offers(state, "p1", "The Sowing")) is expect_offer


def _r39_obsidian(pax_registry: StaticDataRegistry, *, tokens: int = 2) -> GameState:
    """PAX Obsidian: the Firmament flipped with `tokens` p2 control tokens on plot cards."""
    from tests.factions.test_firmament import _state as firmament_state

    with bound_registry(pax_registry):
        state = firmament_state(pax_registry)
        state.players["p1"].breakthrough_unlocked = True
        plots.place(state, "p1", "assail", "p2")
        if tokens > 1:
            plots.place(state, "p1", "siphon", "p2")
        flip = rules_hooks.effect_for("abilities:puppetsoftheblade")
        assert flip is not None
        flip(state, pax_registry, "p1", {})
        state.pending_offers = []
        state.pending_window = None
        return state


@pax_ruling("C_technology/the-sowing/3")
def test_pax_sowing_trade_goods_transfer_on_flip(pax_registry: StaticDataRegistry) -> None:
    """Point 3: trade goods on The Sowing transfer to The Reaping when the card flips - the
    stack survives the flip onto the Obsidian's breakthrough card."""
    from tests.factions.test_firmament import _state as firmament_state

    with bound_registry(pax_registry):
        state = firmament_state(pax_registry)
        state.players["p1"].breakthrough_unlocked = True
        state.players["p1"].breakthrough_tg = 2
        plots.place(state, "p1", "assail", "p2")
        flip = rules_hooks.effect_for("abilities:puppetsoftheblade")
        assert flip is not None
        flip(state, pax_registry, "p1", {})
        player = state.players["p1"]
        assert player.faction == "obsidian"
        assert player.breakthrough_tg == 2
        card = pax_registry.breakthrough_for_faction("obsidian")
        assert card is not None and card.id == "obsidianbt"


@pax_ruling("C_technology/the-reaping/1")
def test_pax_reaping_win_per_token_then_harvest(pax_registry: StaticDataRegistry) -> None:
    """Point 1: winning a combat against a puppeted player places 1 trade good per control
    token of theirs on plot cards; at the start of the status phase the card pays out and the
    supply pays an equal number again (two separate gains)."""
    with bound_registry(pax_registry):
        state = _r39_obsidian(pax_registry)
        assert plots.token_count(state, "p1", "p2") == 2
        triggers.fire(
            state, GameEvent.COMBAT_WON, Moment.AFTER, subject="p1",
            ctx={"winner": "p1", "attacker": "p1", "defender": "p2"},
        )
        triggers.fire(
            state, GameEvent.COMBAT_WON, Moment.AFTER, subject="p1",
            ctx={"winner": "p1", "attacker": "p1", "defender": "p1"},
        )
        assert state.players["p1"].breakthrough_tg == 2
        before = state.players["p1"].trade_goods
        triggers.fire(state, GameEvent.PHASE, Moment.START, ctx={"phase": "status"})
        player = state.players["p1"]
        assert player.breakthrough_tg == 0
        assert player.trade_goods == before + 4


# --------------------------------------------------------------- Archon's Gift


@pax_ruling("C_technology/archon-s-gift/1")
def test_pax_archon_swap_uses_larger_value_for_spending_and_votes(
    pax_registry: StaticDataRegistry,
) -> None:
    """Point 1: the swap uses the larger of the two values automatically - for spending
    (Maaluuk 0/2 pays 2 resources, Druaa 3/1 pays 3) and for agenda votes alike."""
    with bound_registry(pax_registry):
        state = _r39_state(p1="xxcha")
        state.players["p1"].breakthrough_unlocked = True
        _r39_add(state, "000", "19", ("jord",))
        home_tile = _r39_add(state, "101", "09", ("maaluuk", "druaa"))
        home_tile.planet_owners = {"maaluuk": "p1", "druaa": "p1"}
        state.players["p1"].controlled_planets = ["maaluuk", "druaa"]
        assert payment.validate_payment(
            state, pax_registry, "p1", "resources", ["maaluuk"], 0
        ) == 2
        assert payment.validate_payment(
            state, pax_registry, "p1", "resources", ["druaa"], 0
        ) == 3
        rows = agenda_phase._planets_of(state, pax_registry, "p1")
        votes = {str(row["planet"]): int(row["influence"]) for row in rows}
        assert votes["maaluuk"] == 2 and votes["druaa"] == 3


def _r39_archon_window(pax_registry: StaticDataRegistry, *, coexist: bool = True) -> GameState:
    """Diplomacy secondary window (p2 played Diplomacy) at p1's turn: p1 (Xxcha, Archon's Gift,
    no strategy token) coexists with p2 on Jord (unless ``coexist`` is false, when p1 has no
    unit on Jord) and has one exhausted planet of their own."""
    state = GameState(
        phase=Phase.ACTION,
        active_player_id="p2",
        active_system="000",
        seating_order=["p1", "p2", "p3"],
        players={
            "p1": PlayerState(player_id="p1", color="red", faction="xxcha"),
            "p2": PlayerState(player_id="p2", color="blue", strategy_cards=[2]),
            "p3": PlayerState(player_id="p3", color="green"),
        },
        rng_seed=1,
    )
    state.players["p1"].breakthrough_unlocked = True
    state.players["p1"].strategic_cc = 0
    system = _r39_add(state, "000", "19", ("jord",))
    system.planet_owners["jord"] = "p2"
    system.planet_units["jord"] = {"p2": {"infantry": 1}}
    if coexist:
        system.planet_units["jord"]["p1"] = {"infantry": 1}
        system.coexisting = {"jord": ["p1"]}
    mine = pax_registry.systems["20"].planets[0]
    home = _r39_add(state, "101", "20", (mine,))
    home.planet_owners[mine] = "p1"
    state.players["p1"].controlled_planets = [mine]
    state.players["p1"].exhausted_planets = [mine]
    grid = _r39_tiles([("000", "19", []), ("101", "20", [])])
    with bound_registry(pax_registry), _r39_grid(grid):
        state = strategic_action.play_strategy_card(state, pax_registry, "p2", 2)
        state = strategic_action.submit_primary_step(state, pax_registry, "p2", {"system": "000"})
        state = strategic_action.submit_primary_step(state, pax_registry, "p2", {"planets": []})
        while state.pending_window is not None and (
            state.pending_window.current_responder != "p1"
        ):
            responder = state.pending_window.current_responder
            assert responder is not None
            state = strategic_action.resolve_secondary(
                state, pax_registry, responder, execute=False
            )
    if coexist:
        assert state.pending_window is not None
        assert state.pending_window.current_responder == "p1"
    # Without coexistence the token-less p1 is skipped (§30.1a) and the window closes.
    return state


@pax_ruling("C_technology/archon-s-gift/2")
def test_pax_archon_secondary_without_token_stays_optional(
    pax_registry: StaticDataRegistry,
) -> None:
    """Point 2: while coexisting on p2's planet, p1 may resolve p2's Diplomacy secondary with
    no strategy token in the pool - and may still pass (it stays optional). Without coexistence
    the waiver does not apply: the token-less respondent is skipped, not prompted (§30.1a)."""
    with bound_registry(pax_registry):
        passed = strategic_action.resolve_secondary(
            _r39_archon_window(pax_registry), pax_registry, "p1", execute=False
        )
        assert passed.pending_window is None  # the pass was accepted, not forced
        resolved = strategic_action.resolve_secondary(
            _r39_archon_window(pax_registry), pax_registry, "p1", execute=True,
            payload={"planets": []},
        )
        assert resolved.players["p1"].strategic_cc == 0
        assert resolved.pending_window is None
        skipped = _r39_archon_window(pax_registry, coexist=False)
        # Without coexistence there is no waiver: per §30.1a the token-less respondent is
        # skipped (not prompted-and-refused), with the cannot-pay note in the Activity feed.
        assert skipped.pending_window is None  # p1 was last in the queue; the window closed
        skips = [e for e in skipped.ability_notes if e.get("secondary_skipped")]
        assert [(s["player"], s["detail"], s["initiative"]) for s in skips] == [
            ("p1", "cannot_pay:no_strategy_token", "2")
        ]
        assert skipped.players["p1"].strategic_cc == 0
        mine = skipped.players["p1"].controlled_planets[0]
        assert mine in skipped.players["p1"].exhausted_planets  # the secondary never resolved


@pax_ruling("C_technology/archon-s-gift/3")
def test_pax_archon_only_the_token_is_waived(pax_registry: StaticDataRegistry) -> None:
    """Point 3: only the command token is waived - Diplomacy's other condition (ready up to 2
    of YOUR exhausted planets) still applies, and a valid choice readies the planet token-free."""
    with bound_registry(pax_registry):
        state = _r39_archon_window(pax_registry)
        mine = state.players["p1"].controlled_planets[0]
        with pytest.raises(ValueError, match="not yours or is not exhausted"):
            strategic_action.resolve_secondary(
                state.clone(), pax_registry, "p1", execute=True, payload={"planets": ["jord"]}
            )
        out = strategic_action.resolve_secondary(
            state, pax_registry, "p1", execute=True, payload={"planets": [mine]}
        )
        assert mine not in out.players["p1"].exhausted_planets
        assert out.players["p1"].strategic_cc == 0


# ================================================================ T-0392: C_units (units..AC II)
#
# Body-checked PAX proofs for the W3-UN-1 todo points. Every test runs on the PAX registry
# (``variants.PAX``) through the real core path; nothing is cited from an official-set near miss.


def _u_state(p1: str = "sol", p2: str = "sol") -> GameState:
    return _r39_state(p1=p1, p2=p2)


def _u_dock_state(pax_registry: StaticDataRegistry, techs: list[str]) -> GameState:
    """p1 (Sol) owns Jord with a space dock in system 000; its true home system is HOME
    (100), away from the dock system."""
    state = _state(1)
    _techs(state, "p1", *techs)
    system = state.systems[DOCK_SYSTEM]
    system.planet_units[JORD] = {"p1": {"spacedock": 1}}
    system.planet_owners[JORD] = "p1"
    return state


# --------------------------------------------------------------- generic units points


@pax_ruling("C_units/units/1")
def test_pax_mech_is_a_ground_force_not_infantry(pax_registry: StaticDataRegistry) -> None:
    """Point 1: a mech counts wherever ground forces count, and nowhere infantry alone counts."""
    with bound_registry(pax_registry):
        state = _u_state(p1="sol")
        system = _r39_add(state, "000", "19", ("jord",))
        # Mech-only board first: the mech counts as a ground force everywhere, and the
        # infantry-only reader must NOT count it as infantry.
        system.planet_units["jord"] = {"p1": {"mech": 1}, "p2": {"infantry": 1}}
        assert ship_roles.ground_types(state, "p1") == ("infantry", "mech")
        assert invasion_common._ground_in_zone(  # noqa: SLF001
            system, "jord", "p1"
        ) == {"mech": 1}
        assert technology.infantry_locations(state, "p1") == []
        # A planet with only a mech still has the owner's ground forces (coexistence reader).
        assert coexistence.exposed_structures(system, "jord", "p1") == {}
        # With real infantry on the board the infantry-only reader does find it.
        system.planet_units["jord"] = {"p1": {"mech": 1, "infantry": 1, "pds": 1}}
        assert technology.infantry_locations(state, "p1") == [("000", "jord")]


@pax_ruling("C_units/units/2")
def test_pax_mech_unit_card_is_not_a_technology(pax_registry: StaticDataRegistry) -> None:
    """Point 2: the mech is a unit on the faction sheet, never a researchable technology."""
    with bound_registry(pax_registry):
        unit = resolve_unit_variant(pax_registry, "sol", [], "mech")
        assert unit is not None and unit.base_type == "mech" and unit.id == "sol_mech"
        assert "mech" not in pax_registry.technologies
        state = _u_state(p1="sol")
        assert "mech" not in technology.tech_pool(state, pax_registry, "p1")
        assert not any(definition.id == "mech" for definition in pax_registry.technologies.values())


@pax_ruling("C_units/units/3")
def test_pax_unit_upgrade_is_a_technology_replacing_the_unit(
    pax_registry: StaticDataRegistry,
) -> None:
    """Point 3: a unit upgrade is a UNITUPGRADE technology whose resolved unit replaces the
    printed I unit's attributes and abilities (PAX Space Dock II and Advanced Carrier II)."""
    with bound_registry(pax_registry):
        for tech_id, base_type, faction in (
            ("sd2", "spacedock", None),
            ("ac2", "carrier", "sol"),
        ):
            card = pax_registry.technologies[tech_id]
            assert "UNITUPGRADE" in card.types
            assert technology.is_unit_upgrade(pax_registry, tech_id)
            base = resolve_unit_variant(pax_registry, faction, [], base_type)
            upgraded = resolve_unit_variant(pax_registry, faction, [tech_id], base_type)
            assert base is not None and upgraded is not None
            assert upgraded.id != base.id and upgraded.base_type == base_type
            assert upgraded.required_tech_id == tech_id
            assert upgraded.upgrades_from_unit_id == base.id
            assert base.upgrades_to_unit_id == upgraded.id
        dock = resolve_unit_variant(pax_registry, None, ["sd2"], "spacedock")
        assert dock is not None
        assert "PRODUCTION" in (pax_registry.technologies["sd2"].text or "")
        assert "Up to 4 fighters" in (pax_registry.technologies["sd2"].text or "")
        assert dock.capacity_value == 4 and dock.production_value == "+5"
        carrier = resolve_unit_variant(pax_registry, "sol", ["ac2"], "carrier")
        assert carrier is not None and carrier.move_value == 2 and carrier.capacity_value == 8
        assert carrier.sustain_damage
        state = _u_state(p1="sol")
        state.players["p1"].technologies = ["ac2", "sd2"]
        assert production.aida_discount(state, pax_registry, "p1") == 2


@pax_ruling("C_units/units/4")
def test_pax_faction_specific_unit_counts_as_its_base_type(
    pax_registry: StaticDataRegistry,
) -> None:
    """Point 4: faction-sheet units (Advanced Carrier II, Super Dreadnought II, the Sol mech,
    the dock upgrades) count as their base type for every reader."""
    with bound_registry(pax_registry):
        for faction, techs, base_type, unit_id in (
            ("sol", ["ac2"], "carrier", "sol_carrier2"),
            ("l1z1x", ["sdn2"], "dreadnought", "l1z1x_dreadnought2"),
            ("sol", [], "mech", "sol_mech"),
            ("saar", ["ffac2"], "spacedock", "saar_spacedock2"),
            ("cabal", ["dt2"], "spacedock", "cabal_spacedock2"),
            ("bastion", ["helios2"], "spacedock", "bastion_spacedock2"),
        ):
            unit = resolve_unit_variant(pax_registry, faction, techs, base_type)
            assert unit is not None and unit.id == unit_id and unit.base_type == base_type
        state = _u_state(p1="sol")
        state.players["p1"].technologies = ["ac2"]
        system = _r39_add(state, "000", "19", ("jord",))
        system.space_units = {"p1": {"carrier": 4}}
        assert capacity.capacity_report(state, pax_registry, "000", "p1").general == 32


@pax_ruling("C_units/units/5")
def test_pax_structure_is_a_unit_on_planets_except_the_floating_factory(
    pax_registry: StaticDataRegistry,
) -> None:
    """Point 5: PDS and space docks are structures (and units); structures stand on planets,
    except the Saar Floating Factory, which sits in space."""
    with bound_registry(pax_registry):
        for base_type in ("pds", "spacedock"):
            assert unit_catalog.is_structure(base_type, pax_registry)
            assert unit_catalog.placement_allows_zone(base_type, "jord")
            assert not unit_catalog.placement_allows_zone(base_type, "space")
        assert not unit_catalog.is_structure("carrier", pax_registry)
        assert not unit_catalog.is_structure("mech", pax_registry)
        state = _u_state(p1="saar")
        state.players["p1"].technologies = ["ffac2"]
        system = _r39_add(state, "000", "19", ("jord",))
        system.space_units = {"p1": {"spacedock": 1}}
        assert floating_structures.floats(state, "p1", "spacedock")
        assert floating_structures.floating_in(state, "p1", "000") == {"spacedock": 1}
        assert production.player_structures(state, pax_registry, "p1") == 1
        assert production.deployed_count(state, "p1", "spacedock") == 1
        assert production.reinforcements_left(state, "p1", "spacedock") == 2


@pax_ruling("C_units/units/6")
def test_pax_component_limits_and_replacement_from_the_board(
    pax_registry: StaticDataRegistry,
) -> None:
    """Point 6: fighters and infantry are unlimited (tokens); every other type is limited to
    its reinforcements, and an empty reserve may be refilled by removing a unit from a system
    without the owner's command token."""
    with bound_registry(pax_registry):
        state = _u_state(p1="sol")
        _r39_add(state, "000", "19", ("jord",))
        _r39_add(state, "101", "20")
        bereg_system = _r39_add(state, "201", "21")
        planet = pax_registry.systems["21"].planets[0]
        assert production.reinforcements_left(state, "p1", "fighter") is None
        assert production.reinforcements_left(state, "p1", "infantry") is None
        assert production.reinforcements_left(state, "p1", "carrier") == 4
        assert not board_reinforcements.needs_board_source(state, "p1", "fighter")
        assert not board_reinforcements.needs_board_source(state, "p1", "infantry")
        # All four mech pieces on the board: the reserve is empty.
        state.systems["000"].planet_units = {"jord": {"p1": {"mech": 2}}}
        state.systems["000"].command_tokens = ["p1"]
        bereg_system.planet_units = {planet: {"p1": {"mech": 2}}}
        assert production.reinforcements_left(state, "p1", "mech") == 0
        assert board_reinforcements.needs_board_source(state, "p1", "mech")
        assert board_reinforcements.board_sources(state, "p1", "mech") == [f"201|{planet}"]
        with pytest.raises(ValueError, match="No mech left"):
            board_reinforcements.place_unit(
                state, state.systems["000"], "jord", "p1", "mech"
            )
        board_reinforcements.place_unit(
            state, state.systems["000"], "jord", "p1", "mech", source=f"201|{planet}"
        )
        assert state.systems["000"].planet_units["jord"]["p1"]["mech"] == 3
        assert bereg_system.planet_units[planet]["p1"]["mech"] == 1


@pax_ruling("C_units/units/7")
def test_pax_destroyed_flagship_returns_to_reinforcements(
    pax_registry: StaticDataRegistry,
) -> None:
    """Point 7: a destroyed flagship leaves the board and its reserve slot opens again, so it
    may be produced a second time."""
    with bound_registry(pax_registry):
        state = _u_state(p1="sol")
        system = _r39_add(state, "000", "19", ("jord",))
        system.space_units = {"p1": {"flagship": 1}}
        assert production.reinforcements_left(state, "p1", "flagship") == 0
        assert board_reinforcements.needs_board_source(state, "p1", "flagship")
        unit_ops.remove_units(
            state, system, "space", "p1", "flagship", 1, unit_ops.UnitCause.DESTROYED
        )
        assert production.reinforcements_left(state, "p1", "flagship") == 1
        assert board_reinforcements.can_place(state, "p1", "flagship")


@pax_ruling("C_units/units/8")
def test_pax_home_treatment_only_through_the_player_aware_check(
    pax_registry: StaticDataRegistry,
) -> None:
    """Point 8: during its owner's turn the PAX dock planet is home only through the
    player-aware check; the global home sets keep the true home (so board edges, audio,
    objectives and faction hooks that read them do not change)."""
    with bound_registry(pax_registry):
        state = _u_dock_state(pax_registry, ["sd2"])
        assert board_graph.is_home_for_player(state, pax_registry, "p1", planet=JORD)
        assert board_graph.home_positions_by_player(state, pax_registry)["p1"] == [HOME]
        assert not board_graph.is_home_for_player(state, pax_registry, "p1", position=DOCK_SYSTEM)
        assert board_graph.home_positions_by_player(
            state, pax_registry, treated=True
        )["p1"] == [HOME, DOCK_SYSTEM]
        state.active_player_id = "p2"
        assert not board_graph.is_home_for_player(state, pax_registry, "p1", planet=JORD)
        assert board_graph.dock_home_planets(state, pax_registry, "p1") == set()
        assert board_graph.home_positions_by_player(
            state, pax_registry, treated=True
        )["p1"] == [HOME]


@pax_ruling("C_units/units/9")
def test_pax_sarween_counts_treated_dock_objective_uses_true_home(
    pax_registry: StaticDataRegistry,
) -> None:
    """Point 9: Sarween counts the treated dock; an "outside your home system" objective
    still uses the true home, so the treated dock's planet counts as outside."""
    with bound_registry(pax_registry):
        state = _u_dock_state(pax_registry, ["sd2", "st"])
        grid = _grid()
        with _r39_grid(grid):
            assert production.sarween_home_docks(state, pax_registry, "p1") == 1
            progress, _threshold, _done = objective_progress.evaluate(
                state, pax_registry, grid, "p1", "infrastructure"
            )
            assert progress == 1


@pax_ruling("C_units/units/10")
def test_pax_integrated_economy_treated_home_counts_for_both_clauses(
    pax_registry: StaticDataRegistry,
) -> None:
    """Point 10: Integrated Economy's fresh placement and its token return both read the
    treated home: here the only dock is a PAX Space Dock II away from the true home."""
    with bound_registry(pax_registry):
        state = _u_dock_state(pax_registry, ["sd2", "ie"])
        state.players["p1"].trade_goods = 2
        state.systems[DOCK_SYSTEM].planet_units[JORD]["p1"]["pds"] = 1
        grid = _r39_tiles([("000", "19", []), ("101", "20", [])])
        with _r39_grid(grid):
            assert production.production_in_home_system(state, pax_registry, "p1", "000")
            assert production.integrated_economy_allowance(state, pax_registry, "p1") == 1
            strategy_before = state.players["p1"].strategic_cc
            tactical_before = state.players["p1"].tactical_cc
            effect = rules_hooks.effect_for("technologies:ie")
            assert effect is not None
            effect(
                state, pax_registry, "p1",
                {"unit": f"{DOCK_SYSTEM}|{JORD}|spacedock", "planets": [], "trade_goods": 2},
            )
            assert state.players["p1"].strategic_cc == strategy_before
            assert state.players["p1"].tactical_cc == tactical_before
            assert state.players["p1"].trade_goods == 0
            assert "ie" in state.players["p1"].exhausted_technologies
            assert state.production_grant is not None


@pax_ruling("C_units/units/11")
def test_pax_home_treatment_scope_dock_planet_vs_floating_factory(
    pax_registry: StaticDataRegistry,
) -> None:
    """Point 11: Space Dock II treats the dock and its own planet only; Floating Factory II
    treats the dock and the owner's planets in its system; another planet is never home."""
    with bound_registry(pax_registry):
        state = _u_dock_state(pax_registry, ["sd2"])
        system = state.systems[DOCK_SYSTEM]
        system.planet_units[BEREG] = {"p1": {"infantry": 1}}
        system.planet_owners[BEREG] = "p1"
        assert board_graph.is_home_for_player(state, pax_registry, "p1", planet=JORD)
        assert not board_graph.is_home_for_player(state, pax_registry, "p1", planet=BEREG)
        assert board_graph.is_home_for_player(
            state, pax_registry, "p1", position=DOCK_SYSTEM, base_type="spacedock"
        )
        factory = _u_state(p1="saar", p2="saar")
        factory.players["p1"].technologies = ["ffac2"]
        fsystem = _r39_add(factory, "000", "19", ("jord", "bereg"))
        fsystem.space_units = {"p1": {"spacedock": 1}}
        fsystem.planet_owners = {"jord": "p1", "bereg": "p2"}
        assert floating_structures.floats(factory, "p1", "spacedock")
        assert board_graph.dock_home_planets(factory, pax_registry, "p1") == {"jord"}
        assert board_graph.is_home_for_player(factory, pax_registry, "p1", planet="jord")
        assert not board_graph.is_home_for_player(factory, pax_registry, "p1", planet="bereg")
        assert board_graph.is_home_for_player(
            factory, pax_registry, "p1", position="000", base_type="spacedock"
        )


# --------------------------------------------------------------- Space Dock II


@pax_ruling("C_units/space-dock-ii/1")
def test_pax_space_dock_ii_fighter_allowance_no_capacity_no_ground(
    pax_registry: StaticDataRegistry,
) -> None:
    """Point 1: the PAX dock has no general capacity; it frees 4 fighters (not 3) and cannot
    hold ground forces in the space area."""
    with bound_registry(pax_registry):
        state = _u_dock_state(pax_registry, ["sd2"])
        system = state.systems[DOCK_SYSTEM]
        system.space_units = {"p1": {"fighter": 4}}
        report = capacity.capacity_report(state, pax_registry, "000", "p1")
        assert report.general == 0 and report.fighter_only == 4 and report.excess == 0
        system.space_units = {"p1": {"fighter": 5}}
        assert capacity.capacity_report(state, pax_registry, "000", "p1").excess == 1
        system.space_units = {"p1": {"fighter": 4, "infantry": 1}}
        report = capacity.capacity_report(state, pax_registry, "000", "p1")
        assert report.fighter_only == 4 and report.excess == 1


@pax_ruling("C_units/space-dock-ii/2")
def test_pax_space_dock_production_ignores_planet_exhaustion(
    pax_registry: StaticDataRegistry,
) -> None:
    """Point 2: exhausting the dock's planet does not reduce the dock's PRODUCTION value."""
    with bound_registry(pax_registry):
        ready = _u_dock_state(pax_registry, ["sd2"])
        spent = _u_dock_state(pax_registry, ["sd2"])
        spent.players["p1"].exhausted_planets = [JORD]
        grid = _grid()
        with _r39_grid(grid):
            assert production.system_production_value(ready, grid, pax_registry, "p1", "000") == 9
            assert production.system_production_value(spent, grid, pax_registry, "p1", "000") == 9
            assert production.production_limit(ready, grid, pax_registry, "p1") == 9
            assert production.production_limit(spent, grid, pax_registry, "p1") == 9


@pax_ruling("C_units/space-dock-ii/3")
def test_pax_space_dock_is_both_structure_and_unit(pax_registry: StaticDataRegistry) -> None:
    """Point 3: the dock is a structure (placement, structure counts) and a limited unit."""
    with bound_registry(pax_registry):
        unit = resolve_unit_variant(pax_registry, None, ["sd2"], "spacedock")
        assert unit is not None and unit.is_structure and unit.base_type == "spacedock"
        assert unit_catalog.is_structure("spacedock", pax_registry)
        assert unit_catalog.is_space_dock("spacedock", pax_registry)
        state = _u_dock_state(pax_registry, ["sd2"])
        assert production.player_structures(state, pax_registry, "p1") == 1
        assert production.deployed_count(state, "p1", "spacedock") == 1
        assert production.reinforcements_left(state, "p1", "spacedock") == 2


@pax_ruling("C_units/space-dock-ii/4")
def test_pax_one_space_dock_per_planet(pax_registry: StaticDataRegistry) -> None:
    """Point 4: the construction limit is one space dock per planet (a second planet in the
    same system may still take its own dock)."""
    with bound_registry(pax_registry):
        state = _u_dock_state(pax_registry, ["sd2"])
        system = state.systems[DOCK_SYSTEM]
        system.planet_units[BEREG] = {}
        system.planet_owners[BEREG] = "p1"
        assert strategy_common.STRUCTURE_LIMIT_PER_PLANET["spacedock"] == 1
        problem = strategy_common.structure_problem(state, "p1", JORD, "spacedock")
        assert problem is not None and "maximum" in problem
        assert strategy_common.structure_problem(state, "p1", BEREG, "spacedock") is None


@pax_ruling("C_units/space-dock-ii/5")
def test_pax_space_dock_destroyed_without_ground_forces(
    pax_registry: StaticDataRegistry,
) -> None:
    """Point 5: a dock is destroyed when another player's unit shares its planet and the
    owner has no ground forces there; with ground forces, or alone, it survives."""
    with bound_registry(pax_registry):
        exposed = _u_dock_state(pax_registry, ["sd2"])
        exposed.systems[DOCK_SYSTEM].planet_units[JORD]["p2"] = {"infantry": 1}
        assert coexistence.exposed_structures(
            exposed.systems[DOCK_SYSTEM], JORD, "p1"
        ) == {"spacedock": 1}
        state_after = exposed.clone()
        destroyed = coexistence.destroy_exposed_structures(state_after, DOCK_SYSTEM, JORD)
        assert destroyed == {"p1": {"spacedock": 1}}
        defended = _u_dock_state(pax_registry, ["sd2"])
        defended.systems[DOCK_SYSTEM].planet_units[JORD]["p1"]["infantry"] = 1
        defended.systems[DOCK_SYSTEM].planet_units[JORD]["p2"] = {"infantry": 1}
        assert coexistence.exposed_structures(
            defended.systems[DOCK_SYSTEM], JORD, "p1"
        ) == {}
        alone = _u_dock_state(pax_registry, ["sd2"])
        assert coexistence.exposed_structures(alone.systems[DOCK_SYSTEM], JORD, "p1") == {}


@pax_ruling("C_units/space-dock-ii/6")
def test_pax_two_space_dock_ii_cover_eight_fighters(pax_registry: StaticDataRegistry) -> None:
    """Point 6: each dock applies its own "up to 4 fighters" - two docks cover 8, not 9."""
    with bound_registry(pax_registry):
        state = _u_dock_state(pax_registry, ["sd2"])
        system = state.systems[DOCK_SYSTEM]
        system.planet_units[BEREG] = {"p1": {"spacedock": 1}}
        system.space_units = {"p1": {"fighter": 8}}
        report = capacity.capacity_report(state, pax_registry, "000", "p1")
        assert report.fighter_only == 8 and report.excess == 0
        system.space_units = {"p1": {"fighter": 9}}
        assert capacity.capacity_report(state, pax_registry, "000", "p1").excess == 1


# --------------------------------------------------------------- Floating Factory II


@pax_ruling("C_units/floating-factory-ii/1")
def test_pax_floating_factory_official_rulings_unchanged(
    pax_registry: StaticDataRegistry,
) -> None:
    """Point 1 (all official rulings apply unchanged): on the PAX set the factory still
    floats in space as a structure, does not count toward the fleet pool, produces with
    ground forces placeable in space or on a controlled planet, moves as a ship, cannot be
    hit by Space Cannon Offense, and is destroyed when blockaded - only its data numbers
    and the PAX home clause differ."""
    with bound_registry(pax_registry):
        state = _u_state(p1="saar", p2="sol")
        state.players["p1"].technologies = ["ffac2"]
        system = _r39_add(state, "000", "19", ("jord",))
        system.space_units = {"p1": {"spacedock": 1}}
        system.planet_owners = {"jord": "p1"}
        state.active_system = "000"
        assert floating_structures.floats(state, "p1", "spacedock")
        assert floating_structures.moves_as_ship(state, "p1", "spacedock")
        assert unit_catalog.is_structure("spacedock", pax_registry)
        assert not fleet_pool.fleet_report(state, "000", "p1", pax_registry).ships
        producers = production.producers(state, pax_registry, "p1", "000")
        assert [(p.zone, p.value) for p in producers] == [("space", 8)]
        assert production.allowed_ground_zones(state, pax_registry, "p1", "000") == [
            "jord",
            "space",
        ]
        assert capacity.capacity_report(state, pax_registry, "000", "p1").general == 5
        assert space_cannon.target_ships(state, "p1") == {}
        assert space_cannon.offense_ships(state, "p1") == {}
        system.space_units["p2"] = {"cruiser": 1}
        assert floating_structures.is_blockaded(state, "p1", "000")
        assert floating_structures.destroy_blockaded(state, "000") == {"p1": {"spacedock": 1}}


# --------------------------------------------------------------- Dimensional Tear II


def _u_tear_state(pax_registry: StaticDataRegistry) -> tuple[GameState, HexGrid]:
    state = _r39_state(p1="cabal")
    state.players["p1"].technologies = ["dt2"]
    system = _r39_add(state, "000", "19", ("jord",))
    system.planet_units["jord"] = {"p1": {"spacedock": 1}}
    grid = _r39_tiles([("000", "19", []), ("101", "20", [])])
    return state, grid


@pax_ruling("C_units/dimensional-tear-ii/1")
def test_pax_dimensional_tear_system_is_an_anomaly_for_make_history(
    pax_registry: StaticDataRegistry,
) -> None:
    """Point 1: a Dimensional Tear makes its system an anomaly, so the system counts for
    Make History; destroying the dock removes that count."""
    with bound_registry(pax_registry):
        state, grid = _u_tear_state(pax_registry)
        state.systems["000"].space_units = {"p1": {"cruiser": 1}}
        _r39_add(state, "101", "20")
        with _r39_grid(grid):
            map_anomalies.sync_grid(grid, state)
            assert "GRAVITY_RIFT" in grid.anomalies_at("000")
            progress, _threshold, _done = objective_progress.evaluate(
                state, pax_registry, grid, "p1", "make_history"
            )
            assert progress == 1
            unit_ops.remove_units(
                state, state.systems["000"], "jord", "p1", "spacedock", 1,
                unit_ops.UnitCause.DESTROYED,
            )
            map_anomalies.sync_grid(grid, state)
            progress, _threshold, _done = objective_progress.evaluate(
                state, pax_registry, grid, "p1", "make_history"
            )
            assert progress == 0


@pax_ruling("C_units/dimensional-tear-ii/2")
def test_pax_multiple_tears_have_no_additional_effect(pax_registry: StaticDataRegistry) -> None:
    """Point 2: two tears in one system are still a single gravity rift (+1 once)."""
    with bound_registry(pax_registry):
        state, grid = _u_tear_state(pax_registry)
        state.systems["000"].planet_units["jord"] = {"p1": {"spacedock": 2}}
        with _r39_grid(grid):
            assert map_anomalies.extra_anomalies(state).get("000") == {"GRAVITY_RIFT"}
            map_anomalies.sync_grid(grid, state)
            assert grid.anomalies_at("000") == {"GRAVITY_RIFT"}
            assert movement.rift_bonus(state, grid, ["000", "101"], "p1") == 1


@pax_ruling("C_units/dimensional-tear-ii/3")
def test_pax_tear_in_nebula_rift_bonus_after_nebulas_one(
    pax_registry: StaticDataRegistry,
) -> None:
    """Point 3: in a nebula the rift's +1 applies after the nebula sets the move value to 1,
    so a cruiser moves exactly 2 hops."""
    with bound_registry(pax_registry):
        state = _r39_state(p1="cabal")
        state.players["p1"].technologies = ["dt2"]
        state.tactical_step = TacticalStep.MOVEMENT
        state.active_system = "201"
        for position, tile in (("000", "42"), ("101", "20"), ("201", "21")):
            _r39_add(state, position, tile)
        state.systems["000"].space_units = {"p1": {"spacedock": 1, "cruiser": 1}}
        grid = HexGrid()
        grid.place_system("000", "42", anomalies={"NEBULA"})
        grid.place_system("101", "20")
        grid.place_system("201", "21")
        grid.build_edges()
        with _r39_grid(grid):
            map_anomalies.sync_grid(grid, state)
            assert grid.anomalies_at("000") == {"NEBULA", "GRAVITY_RIFT"}
            assert movement._effective_move_value(  # noqa: SLF001
                state, grid, pax_registry, "000", "cruiser", "p1", boost=False, tempesta=False
            ) == 1
            assert movement.rift_bonus(state, grid, ["000", "101", "201"], "p1") == 1
            assert movement.can_move(
                state, grid, pax_registry, "000", "cruiser", "p1",
                route=["000", "101", "201"],
            ) == (True, "")


@pax_ruling("C_units/dimensional-tear-ii/4")
def test_pax_tear_token_removed_with_the_dock(pax_registry: StaticDataRegistry) -> None:
    """Point 4: destroying the plastic dock removes the rift (the token) with it."""
    with bound_registry(pax_registry):
        state, _unused_grid = _u_tear_state(pax_registry)
        assert map_anomalies.extra_anomalies(state).get("000") == {"GRAVITY_RIFT"}
        unit_ops.remove_units(
            state, state.systems["000"], "jord", "p1", "spacedock", 1,
            unit_ops.UnitCause.DESTROYED,
        )
        assert map_anomalies.extra_anomalies(state).get("000") is None


@pax_ruling("C_units/dimensional-tear-ii/5", "C_units/dimensional-tear-ii/6")
def test_pax_tear_gravity_rift_bonus_and_owner_only_roll_exemption(
    pax_registry: StaticDataRegistry,
) -> None:
    """Points 5+6: the tear system is a gravity rift - moving out of or through it grants
    +1 move and forces a removal roll per moving ship, but the owner's own ships never roll
    for their own rift."""
    with bound_registry(pax_registry):
        state = _r39_state(p1="cabal")
        state.players["p1"].technologies = ["dt2"]
        state.tactical_step = TacticalStep.MOVEMENT
        state.active_system = "201"
        for position, tile in (("000", "19"), ("101", "20"), ("201", "21")):
            _r39_add(state, position, tile)
        state.systems["000"].space_units = {
            "p1": {"spacedock": 1, "cruiser": 1},
            "p2": {"cruiser": 2},
        }
        state.systems["000"].planet_units = {"jord": {"p1": {"spacedock": 1}}}
        state.systems["000"].space_units["p1"].pop("spacedock")
        grid = _r39_tiles([("000", "19", []), ("101", "20", []), ("201", "21", [])])
        with _r39_grid(grid):
            map_anomalies.sync_grid(grid, state)
            assert movement.rift_bonus(state, grid, ["000", "101"], "p2") == 1
            assert movement.rift_bonus(state, grid, ["000", "101", "201"], "p2") == 1
            assert movement.rift_roll_nodes(state, grid, ["000", "101"], "p1") == []
            assert movement.rift_roll_nodes(state, grid, ["000", "101"], "p2") == ["000"]
            moved = movement.move_fleet(
                state.clone(), grid, pax_registry, "000", {"cruiser": 2}, {}, "p2",
                route=["000", "101", "201"],
            )
            assert moved.table_roll is not None
            assert moved.table_roll["kind"] == "gravity_rift"
            assert len(moved.table_roll["dice"]) == 2
            own = movement.move_fleet(
                state.clone(), grid, pax_registry, "000", {"cruiser": 1}, {}, "p1",
                route=["000", "101", "201"],
            )
            assert own.table_roll is None
            assert own.systems["201"].space_units.get("p1", {}).get("cruiser") == 1


# --------------------------------------------------------------- Helios V2


@pax_ruling("C_units/4x41c-helios-v2/1")
def test_pax_helios_v2_resource_plus_two_no_stacking(pax_registry: StaticDataRegistry) -> None:
    """Point 1: Helios V2 adds exactly +2 resources (Jord 4 -> 6), and Helios I / Space
    Dock II bonuses do not stack on top of it."""
    with bound_registry(pax_registry):
        assert pax_registry.planets[JORD].resources == 4
        assert "increased by 2" in (pax_registry.technologies["helios2"].text or "")
        # No techs: the Bastion V1 dock alone gives +1 (5). Helios V2 replaces it with +2
        # (6, not a stacked 7); adding SD II on top still gives 6.
        for techs, expected in (
            ([], 5), (["helios2"], 6), (["sd2"], 4), (["sd2", "helios2"], 6)
        ):
            state = _r39_state(p1="bastion")
            state.players["p1"].technologies = list(techs)
            system = _r39_add(state, DOCK_SYSTEM, "19", (JORD,))
            system.planet_owners[JORD] = "p1"
            system.planet_units[JORD] = {"p1": {"spacedock": 1}}
            assert planet_stats.resources_of(state, pax_registry, JORD) == expected


@pax_ruling("C_units/4x41c-helios-v2/2")
def test_pax_helios_v2_production_from_the_modified_value(
    pax_registry: StaticDataRegistry,
) -> None:
    """Point 2: PRODUCTION is calculated after the +2 (modified 6 + 5 = 11, vs 4 + 5 = 9
    for plain Space Dock II)."""
    with bound_registry(pax_registry):
        grid = _r39_tiles([("000", "19", [])])
        with _r39_grid(grid):
            for techs, expected in ((["helios2"], 11), (["sd2"], 9)):
                state = _r39_state(p1="bastion")
                state.players["p1"].technologies = list(techs)
                system = _r39_add(state, "000", "19", (JORD,))
                system.planet_owners[JORD] = "p1"
                system.planet_units[JORD] = {"p1": {"spacedock": 1}}
                assert planet_stats.resources_of(state, pax_registry, JORD) == expected - 5
                assert production.system_production_value(
                    state, grid, pax_registry, "p1", "000"
                ) == expected
                producers = production.producers(state, pax_registry, "p1", "000")
                assert [(p.zone, p.value) for p in producers] == [(JORD, expected)]


# --------------------------------------------------------------- Super Dreadnought II


def _u_sdn2_state(
    results: list[dict[str, Any]],
    *,
    dreadnoughts: int = 1,
    exhausted: tuple[str, ...] = ("gd",),
    strategic: int = 1,
) -> GameState:
    state = _r39_state(p1="l1z1x")
    state.players["p1"].technologies = ["sdn2", *exhausted]
    state.players["p1"].exhausted_technologies = list(exhausted)
    state.players["p1"].strategic_cc = strategic
    system = _r39_add(state, "000", "19", ("jord", "bereg"))
    system.space_units = {"p1": {"dreadnought": dreadnoughts}}
    state.invasion = InvasionState(
        position="000",
        attacker="p1",
        phase=InvasionPhase.ESTABLISH,
        results=results,
    )
    return state


def _u_sdn2_offers(state: GameState) -> list[Any]:
    triggers.fire(
        state, GameEvent.INVASION, Moment.END, subject="p1",
        ctx={"position": "000", "player": "p1"},
    )
    return [o for o in state.pending_offers if o.player_id == "p1"]


@pax_ruling("C_units/super-dreadnought-ii/1")
def test_pax_super_dreadnought_ii_is_a_dreadnought(pax_registry: StaticDataRegistry) -> None:
    """Point 1: Super Dreadnought II counts as its base type, a dreadnought (variant, space
    placement and capacity all read it as a dreadnought)."""
    with bound_registry(pax_registry):
        unit = resolve_unit_variant(pax_registry, "l1z1x", ["sdn2"], "dreadnought")
        assert unit is not None and unit.id == "l1z1x_dreadnought2"
        assert unit.base_type == "dreadnought" and unit.is_ship
        assert unit_catalog.is_space_unit("dreadnought")
        state = _u_state(p1="l1z1x")
        state.players["p1"].technologies = ["sdn2"]
        system = _r39_add(state, "000", "19", ("jord",))
        system.space_units = {"p1": {"dreadnought": 1}}
        assert capacity.capacity_report(state, pax_registry, "000", "p1").general == 2


@pax_ruling("C_units/super-dreadnought-ii/2")
def test_pax_super_dreadnought_counts_only_this_invasions_gained_planets(
    pax_registry: StaticDataRegistry,
) -> None:
    """Point 2: the ability triggers at the end of that invasion and counts only planets
    gained in it - captured, with a previous owner other than the attacker."""
    with bound_registry(pax_registry):
        gained: list[dict[str, Any]] = [
            {"planet": "jord", "previousOwner": "p2", "outcome": "captured"}
        ]
        assert _u_sdn2_offers(_u_sdn2_state(gained))
        unowned = [{"planet": "jord", "previousOwner": None, "outcome": "captured"}]
        assert _u_sdn2_offers(_u_sdn2_state(unowned))
        recaptured = [{"planet": "jord", "previousOwner": "p1", "outcome": "captured"}]
        assert _u_sdn2_offers(_u_sdn2_state(recaptured)) == []
        failed = [{"planet": "jord", "previousOwner": "p2", "outcome": "resisted"}]
        assert _u_sdn2_offers(_u_sdn2_state(failed)) == []


@pax_ruling("C_units/super-dreadnought-ii/3")
def test_pax_super_dreadnought_conditions_all_required(pax_registry: StaticDataRegistry) -> None:
    """Point 3: every condition is required - at least one gained planet, gained >= the
    owner's dreadnoughts in the system, an exhausted technology, a strategy token."""
    gained_two: list[dict[str, Any]] = [
        {"planet": "jord", "previousOwner": "p2", "outcome": "captured"},
        {"planet": "bereg", "previousOwner": "p2", "outcome": "captured"},
    ]
    with bound_registry(pax_registry):
        assert _u_sdn2_offers(_u_sdn2_state(gained_two, dreadnoughts=2))
        assert _u_sdn2_offers(_u_sdn2_state(gained_two[:1], dreadnoughts=2)) == []
        assert _u_sdn2_offers(_u_sdn2_state([], dreadnoughts=1)) == []
        assert _u_sdn2_offers(_u_sdn2_state(gained_two[:1], exhausted=())) == []
        assert _u_sdn2_offers(_u_sdn2_state(gained_two[:1], strategic=0)) == []


@pax_ruling("C_units/super-dreadnought-ii/4")
def test_pax_super_dreadnought_readies_any_exhausted_technology(
    pax_registry: StaticDataRegistry,
) -> None:
    """Point 4: any exhausted technology may be readied - the card restricts no type."""
    gained: list[dict[str, Any]] = [
        {"planet": "jord", "previousOwner": "p2", "outcome": "captured"}
    ]
    with bound_registry(pax_registry):
        for tech_id in ("gd", "st", "sdn2"):
            state = _u_sdn2_state(gained, exhausted=(tech_id,))
            offers = _u_sdn2_offers(state)
            assert offers, tech_id
            out = triggers.accept_offer(state, "p1", offers[0].id, {"technology": tech_id})
            assert tech_id not in out.players["p1"].exhausted_technologies
            assert out.players["p1"].strategic_cc == 0


@pax_ruling("C_units/super-dreadnought-ii/5")
def test_pax_super_dreadnought_resolves_once_per_invasion(
    pax_registry: StaticDataRegistry,
) -> None:
    """Point 5: with several Super Dreadnought II in the system the ability still resolves
    once per invasion (the condition counts all the owner's dreadnoughts)."""
    gained_two: list[dict[str, Any]] = [
        {"planet": "jord", "previousOwner": "p2", "outcome": "captured"},
        {"planet": "bereg", "previousOwner": None, "outcome": "captured"},
    ]
    with bound_registry(pax_registry):
        state = _u_sdn2_state(gained_two, dreadnoughts=2)
        offers = _u_sdn2_offers(state)
        assert len(offers) == 1
        out = triggers.accept_offer(state, "p1", offers[0].id, {"technology": "gd"})
        assert [o for o in out.pending_offers if o.player_id == "p1"] == []
        assert "gd" not in out.players["p1"].exhausted_technologies


# --------------------------------------------------------------- Advanced Carrier II


def _u_ac2_state(token_positions: list[str]) -> GameState:
    state = _ac2_state(1)
    for position in ("000", "101", "201", "301"):
        if position in state.systems:
            state.systems[position].command_tokens = []
    for position in token_positions:
        assert position in state.systems
        state.systems[position].command_tokens = ["p1"]
    return state


def _u_ac2_bonus(state: GameState, route: list[str]) -> int:
    return int(
        rules_hooks.modify(
            rules_hooks.POINT_MOVEMENT_ROUTE_BONUS, state, "p1", 0,
            {"base_type": "carrier", "route": route},
        )
    )


@pax_ruling("C_units/advanced-carrier-ii/1")
def test_pax_advanced_carrier_bonus_counts_intermediate_systems_only(
    pax_registry: StaticDataRegistry,
) -> None:
    """Point 1: only intermediate systems count (start and destination do not), and at
    least 2 different intermediate systems with the owner's tokens grant the +1."""
    route = ["000", "101", "201", "301"]
    with bound_registry(pax_registry):
        grid = _line_grid()
        with _r39_grid(grid):
            one = _u_ac2_state(["101"])
            assert _u_ac2_bonus(one, route) == 0
            assert not movement.can_move(
                one, grid, pax_registry, "000", "carrier", "p1", route=route
            )[0]
            two = _u_ac2_state(["101", "201"])
            assert _u_ac2_bonus(two, route) == 1
            assert movement.can_move(
                two, grid, pax_registry, "000", "carrier", "p1", route=route
            )[0]
            ends = _u_ac2_state(["101", "301"])
            assert _u_ac2_bonus(ends, route) == 0
            both_ends = _u_ac2_state(["000", "301"])
            assert _u_ac2_bonus(both_ends, route) == 0
            repeated = _u_ac2_state(["101"])
            assert _u_ac2_bonus(repeated, ["000", "101", "101", "301"]) == 0


@pax_ruling("C_units/advanced-carrier-ii/2")
def test_pax_advanced_carrier_bonus_is_one_however_many_systems(
    pax_registry: StaticDataRegistry,
) -> None:
    """Point 2: the route bonus is +1 however many qualifying systems the carrier crosses
    (three qualifying intermediates still grant exactly one)."""
    with bound_registry(pax_registry):
        state = _u_ac2_state(["101", "201", "301"])
        _r39_add(state, "401", "22")
        route = ["000", "101", "201", "301", "401"]
        assert _u_ac2_bonus(state, route) == 1
        grid = _r39_tiles(
            [("000", "19", []), ("101", "20", []), ("201", "21", []),
             ("301", "22", []), ("401", "23", [])]
        )
        state.active_system = "401"
        with _r39_grid(grid):
            legal, reason = movement.can_move(
                state, grid, pax_registry, "000", "carrier", "p1", route=route
            )
            assert not legal and "Range too short" in reason


@pax_ruling("C_units/advanced-carrier-ii/3")
def test_pax_cannot_move_through_foreign_fighters(pax_registry: StaticDataRegistry) -> None:
    """Point 3: during Movement a ship cannot move through a system containing another
    player's fighters, unless an effect (Light/Wave Deflector) allows it."""
    with bound_registry(pax_registry):
        state = _u_state(p1="sol")
        state.tactical_step = TacticalStep.MOVEMENT
        state.active_system = "201"
        for position, tile in (("000", "19"), ("101", "20"), ("201", "21")):
            _r39_add(state, position, tile)
        state.systems["101"].space_units = {"p2": {"fighter": 1}}
        grid = _r39_tiles([("000", "19", []), ("101", "20", []), ("201", "21", [])])
        with _r39_grid(grid):
            assert not movement_paths._node_passable_intermediate(  # noqa: SLF001
                grid, state, "101", "p1", can_enter_asteroids=True
            )
            assert not movement.can_move(
                state, grid, pax_registry, "000", "cruiser", "p1",
                route=["000", "101", "201"],
            )[0]
            state.systems["101"].space_units = {"p1": {"fighter": 1}}
            assert movement_paths._node_passable_intermediate(  # noqa: SLF001
                grid, state, "101", "p1", can_enter_asteroids=True
            )
            state.systems["101"].space_units = {"p2": {"fighter": 2}}
            state.players["p1"].technologies = ["lwd"]
            state.players["p1"].exhausted_technologies = ["lwd"]
            from src.core import active_effects

            active_effects.add_effect(
                state, "technologies:lwd:movement", Duration.TACTICAL_ACTION, owner="p1",
                data={"silent": True},
            )
            assert movement_paths._node_passable_intermediate(  # noqa: SLF001
                grid, state, "101", "p1", can_enter_asteroids=True
            )


@pax_ruling("C_units/advanced-carrier-ii/4")
def test_pax_advanced_carrier_capacity_fighters_and_ground(
    pax_registry: StaticDataRegistry,
) -> None:
    """Point 4: capacity is the maximum fighters plus ground forces it can transport, and
    Advanced Carrier II is still a carrier (base type, Capacity 8)."""
    with bound_registry(pax_registry):
        unit = resolve_unit_variant(pax_registry, "sol", ["ac2"], "carrier")
        assert unit is not None and unit.id == "sol_carrier2"
        assert unit.base_type == "carrier" and unit.capacity_value == 8
        state = _u_state(p1="sol")
        state.players["p1"].technologies = ["ac2"]
        system = _r39_add(state, "000", "19", ("jord",))
        system.space_units = {"p1": {"carrier": 1, "fighter": 4, "infantry": 4}}
        report = capacity.capacity_report(state, pax_registry, "000", "p1")
        assert report.general == 8 and report.excess == 0
        system.space_units = {"p1": {"carrier": 1, "fighter": 4, "infantry": 5}}
        assert capacity.capacity_report(state, pax_registry, "000", "p1").excess == 1
        system.space_units = {"p1": {"carrier": 1, "fighter": 4, "mech": 4}}
        assert capacity.capacity_report(state, pax_registry, "000", "p1").excess == 0


# ================================================================ T-0394: C_units viper range
#
# Body-checked PAX proofs for the W3-UN-3 todo points. Every test runs on the PAX registry
# (``variants.PAX``) through the real core path; nothing is cited from an official-set near miss.


def _u94_total_mechs(state: GameState) -> int:
    return sum(
        by.get("p1", {}).get("mech", 0)
        for system in state.systems.values()
        for by in system.planet_units.values()
    )


@pax_ruling("C_units/viper-ex-23/1")
def test_pax_viper_deploy_is_optional_and_from_reinforcements(
    pax_registry: StaticDataRegistry,
) -> None:
    """Point 1: the DEPLOY ability is optional (declining places nothing) and places its mech
    only from reinforcements - an existing board mech stays put, and with an empty reserve
    no DEPLOY offer opens at all."""
    from src.core import turn_flow
    from tests.test_pax_capture import (
        FM_HOME,
        FM_TARMANN,
        _fm_accept,
        _fm_offers,
        _fm_state,
    )

    def build(board_mechs: int) -> tuple[GameState, list[Any]]:
        state = _fm_state(pax_registry)
        state.decks.content_set = "pax-1.1"
        state.systems[FM_TARMANN].planet_owners = {"tarmann": "p2"}
        state.systems[FM_TARMANN].planet_units = {"tarmann": {"p2": {"infantry": 1}}}
        state.players["p2"].controlled_planets.append("tarmann")
        if board_mechs:
            state.systems[FM_HOME].planet_units["cronos"]["p1"]["mech"] = board_mechs
        state.phase = Phase.STATUS
        assert production.reinforcements_left(state, "p1", "mech") == 4 - board_mechs
        after = turn_flow.next_round(state)
        return after, _fm_offers(after, "p1", "Viper EX-23: DEPLOY")

    with bound_registry(pax_registry):
        # Declined: the offer exists but is not mandatory, and nothing is placed.
        declined_state, offers = build(1)
        assert offers and not offers[0].mandatory, "DEPLOY is a 'you may' offer"
        declined = triggers.decline_offer(declined_state, "p1", offers[0].id)
        assert unit_ops.count_in_zone(
            declined.systems[FM_TARMANN], "tarmann", "p1", "mech"
        ) == 0
        assert unit_ops.count_in_zone(
            declined.systems[FM_HOME], "cronos", "p1", "mech"
        ) == 1
        assert _u94_total_mechs(declined) == 1
        assert production.reinforcements_left(declined, "p1", "mech") == 3
        # Accepted: exactly one mech appears, from the reinforcements (3 -> 2); the board
        # mech already at home is not consumed or moved.
        accepted_state, offers = build(1)
        assert offers
        accepted = _fm_accept(
            accepted_state, "p1", "Viper EX-23: DEPLOY",
            {"planet": f"{FM_TARMANN}|tarmann"},
        )
        assert unit_ops.count_in_zone(
            accepted.systems[FM_TARMANN], "tarmann", "p1", "mech"
        ) == 1
        assert "p1" in accepted.systems[FM_TARMANN].coexisting["tarmann"]
        assert unit_ops.count_in_zone(
            accepted.systems[FM_HOME], "cronos", "p1", "mech"
        ) == 1
        assert _u94_total_mechs(accepted) == 2
        assert production.reinforcements_left(accepted, "p1", "mech") == 2
        # Empty reserve (all four mechs on the board): no offer, nothing to place from.
        empty_state, offers = build(4)
        assert not offers
        assert _u94_total_mechs(empty_state) == 4
        assert production.reinforcements_left(empty_state, "p1", "mech") == 0


@pax_ruling("C_units/viper-ex-23/2")
def test_pax_after_flip_viper_hollow_has_no_deploy(pax_registry: StaticDataRegistry) -> None:
    """Point 2: after the faction flips the player's mech card is Viper Hollow, whose text has
    no DEPLOY - so the end-of-status DEPLOY offer that the Firmament side gets never opens."""
    from src.core.hooks.factions import firmament as fm
    from tests.test_pax_capture import (
        FM_TARMANN,
        _fm_flip,
        _fm_offers,
        _fm_place,
        _fm_state,
    )

    with bound_registry(pax_registry):
        firmament_unit = resolve_unit_variant(pax_registry, "firmament", [], "mech")
        assert firmament_unit is not None and "DEPLOY:" in (firmament_unit.ability or "")
        state = _fm_state(pax_registry)
        state.decks.content_set = "pax-1.1"
        state.systems[FM_TARMANN].planet_owners = {"tarmann": "p2"}
        state.systems[FM_TARMANN].planet_units = {"tarmann": {"p2": {"infantry": 1}}}
        state.players["p2"].controlled_planets.append("tarmann")
        # Positive control on a clone: the Firmament side DOES get the DEPLOY offer here.
        probe = state.clone()
        triggers.fire(probe, GameEvent.PHASE, Moment.END, ctx={"phase": "status"})
        assert _fm_offers(probe, "p1", "Viper EX-23: DEPLOY")
        flipped = _fm_flip(_fm_place(state, fm.ASSAIL, "p2"), pax_registry)
        assert flipped.players["p1"].faction == "obsidian"
        hollow_unit = resolve_unit_variant(pax_registry, "obsidian", [], "mech")
        assert hollow_unit is not None and hollow_unit.name == "Viper Hollow"
        assert "DEPLOY" not in (hollow_unit.ability or "")
        triggers.fire(flipped, GameEvent.PHASE, Moment.END, ctx={"phase": "status"})
        assert not _fm_offers(flipped, "p1", "Viper EX-23")
        assert _u94_total_mechs(flipped) == 0
        assert production.reinforcements_left(flipped, "p1", "mech") == 4


@pax_ruling("C_units/viper-hollow/1")
def test_pax_viper_hollow_mech_is_a_ground_force(pax_registry: StaticDataRegistry) -> None:
    """Point 1: the Viper Hollow mech is a ground force - the central ground-type reader counts
    it, it alone defends the player's structures on the planet, and it coexists as a ground
    force on another player's planet."""
    with bound_registry(pax_registry):
        unit = resolve_unit_variant(pax_registry, "obsidian", [], "mech")
        assert unit is not None and unit.base_type == "mech"
        state = _r39_state(p1="obsidian", p2="sol")
        assert ship_roles.ground_types(state, "p1") == ("infantry", "mech")
        system = _r39_add(state, "000", "19", (JORD,))
        system.planet_owners = {JORD: "p2"}
        system.planet_units[JORD] = {
            "p1": {"mech": 1, "pds": 1},
            "p2": {"infantry": 1},
        }
        assert invasion_common._ground_in_zone(system, JORD, "p1") == {"mech": 1}  # noqa: SLF001
        # The mech is the ground force defending the PDS: with it the structure is not exposed.
        assert coexistence.exposed_structures(system, JORD, "p1") == {}
        assert coexistence.is_coexisting(state, "000", JORD, "p1")


@pax_ruling("C_units/viper-hollow/2")
def test_pax_viper_hollow_non_coexisting_mech_does_nothing_at_flip(
    pax_registry: StaticDataRegistry,
) -> None:
    """Point 2: at the flip only a mech that was coexisting (units on another player's planet,
    R_coexistence notes 2) does anything. A mech on the player's own planet and a mech on an
    unowned planet are not coexisting, so those planets are untouched by the same flip that
    gains the coexisting mech's planet."""
    from src.core.hooks.factions import firmament as fm
    from tests.test_pax_capture import (
        FM_LODOR,
        FM_TARMANN,
        FM_VEFUT,
        _fm_flip,
        _fm_place,
        _fm_state,
    )

    with bound_registry(pax_registry):
        state = _fm_state(pax_registry)
        # Coexisting mech: p1's mech on p2's Lodor (chosen coexistence also recorded).
        lodor = state.systems[FM_LODOR]
        lodor.planet_owners = {"lodor": "p2"}
        lodor.planet_units = {"lodor": {"p2": {"infantry": 1}, "p1": {"mech": 1}}}
        lodor.coexisting = {"lodor": ["p1"]}
        state.players["p2"].controlled_planets.append("lodor")
        state.players["p2"].exhausted_planets = ["lodor"]
        # Own-planet mech: p1 controls Tar'mann, so the mech there is not coexisting.
        tarmann = state.systems[FM_TARMANN]
        tarmann.planet_owners = {"tarmann": "p1"}
        tarmann.planet_units = {"tarmann": {"p1": {"mech": 1}}}
        state.players["p1"].controlled_planets.append("tarmann")
        state.players["p1"].exhausted_planets = ["tarmann"]
        # Unowned-planet mech: no controller, so not coexisting either.
        vefut_planet = pax_registry.systems["20"].planets[0]
        vefut = state.systems[FM_VEFUT]
        vefut.planet_units = {vefut_planet: {"p1": {"mech": 1}}}
        assert coexistence.is_coexisting(state, FM_LODOR, "lodor", "p1")
        assert not coexistence.is_coexisting(state, FM_TARMANN, "tarmann", "p1")
        assert not coexistence.is_coexisting(state, FM_VEFUT, vefut_planet, "p1")
        done = _fm_flip(_fm_place(state, fm.ASSAIL, "p2"), pax_registry)
        # The coexisting mech's planet is gained (and ready: the former controller's
        # exhaustion marker is gone), with the former controller now coexisting.
        assert done.systems[FM_LODOR].planet_owners["lodor"] == "p1"
        assert "lodor" not in done.players["p2"].exhausted_planets
        assert "lodor" not in done.players["p1"].exhausted_planets
        assert "p2" in done.systems[FM_LODOR].coexisting["lodor"]
        assert "p1" not in done.systems[FM_LODOR].coexisting.get("lodor", [])
        # The player's own planet: untouched - still controlled, still exhausted, and
        # nobody starts coexisting on it.
        assert done.systems[FM_TARMANN].planet_owners["tarmann"] == "p1"
        assert "tarmann" in done.players["p1"].exhausted_planets
        assert "p2" not in done.systems[FM_TARMANN].coexisting.get("tarmann", [])
        assert unit_ops.count_in_zone(done.systems[FM_TARMANN], "tarmann", "p1", "mech") == 1
        # The unowned planet: still unowned, mech still there.
        assert vefut_planet not in done.systems[FM_VEFUT].planet_owners
        assert unit_ops.count_in_zone(
            done.systems[FM_VEFUT], vefut_planet, "p1", "mech"
        ) == 1
        # Exactly one Viper Hollow gain was recorded: the coexisting planet only.
        notes = [
            n for n in done.ability_notes
            if n.get("component") == f"units:{fm.MECH_O}"
        ]
        assert len(notes) == 1


