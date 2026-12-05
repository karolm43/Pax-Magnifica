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

from typing import Any

import pytest

from src.core import (
    board_graph,
    capacity,
    floating_structures,
    map_anomalies,
    movement_paths,
    planet_stats,
    production,
    triggers,
)
from src.core.game_events import GameEvent, Moment
from src.core.game_state import (
    GameState,
    Phase,
    PlayerState,
    SystemState,
    TacticalStep,
)
from src.core.hex_grid import HexGrid
from src.core.registry import StaticDataRegistry
from tests.pax_kit import PaxCardCase, PaxGame, PaxRun, bound_registry, run_pax_case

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
        grid.place_system(position, "18")
    grid.build_edges()
    return grid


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
        # The true home still comes first: callers taking ``positions[0]`` keep the real home.
        assert board_graph.home_positions_by_player(state, pax_registry)["p1"] == [
            HOME, DOCK_SYSTEM
        ]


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


def _sd2_case() -> PaxCardCase:
    def setup(state: GameState, _registry: StaticDataRegistry) -> None:
        _techs(state, "p1", "sd2", "st")

    def prod(run: PaxRun) -> int:
        return int(_value(
            run,
            lambda: production.system_production_value(
                run.after, None, run.registry, "p1", DOCK_SYSTEM
            ),
        ))

    def docks(run: PaxRun) -> int:
        return int(_value(run, lambda: production.sarween_home_docks(
            run.after, run.registry, "p1"
        )))

    return PaxCardCase(
        component_key="technologies:sd2",
        setup=setup,
        act=lambda _game: None,
        expect_official=lambda run: _check(
            prod(run) == 8 and docks(run) == 0,
            "official Space Dock II: PRODUCTION +4, the dock planet is not home",
        ),
        expect_pax=lambda run: _check(
            prod(run) == 9 and docks(run) == 1,
            "PAX Space Dock II: PRODUCTION +5 and the dock planet is home (Sarween sees it)",
        ),
        outcome=lambda run: (prod(run), docks(run)),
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

    def fighter_room(run: PaxRun) -> int:
        return int(_value(run, lambda: capacity.capacity_report(
            run.after, run.registry, DOCK_SYSTEM, "p1"
        ).fighter_only))

    return PaxCardCase(
        component_key="technologies:dt2",
        setup=setup,
        act=lambda _game: None,
        expect_official=lambda run: _check(
            fighter_room(run) == 12, "official Dimensional Tear II: 12 fighters"
        ),
        expect_pax=lambda run: _check(
            fighter_room(run) == 13, "PAX Dimensional Tear II: 13 fighters (card text)"
        ),
        outcome=fighter_room,
        visible=False,
    )


def _helios2_case() -> PaxCardCase:
    def setup(state: GameState, _registry: StaticDataRegistry) -> None:
        _techs(state, "p1", "helios2")
        state.players["p1"].faction = "bastion"

    def prod(run: PaxRun) -> int:
        return int(_value(
            run,
            lambda: production.system_production_value(
                run.after, None, run.registry, "p1", DOCK_SYSTEM
            ),
        ))

    def resources(run: PaxRun) -> int:
        return int(_value(
            run, lambda: planet_stats.resources_of(run.after, run.registry, JORD)
        ))

    return PaxCardCase(
        component_key="technologies:helios2",
        setup=setup,
        act=lambda _game: None,
        expect_official=lambda run: _check(
            resources(run) == 6 and prod(run) == 10,
            "official Helios V2: +2 resources (4+2) and PRODUCTION +4 (10)",
        ),
        expect_pax=lambda run: _check(
            resources(run) == 6 and prod(run) == 11,
            "PAX Helios V2: PRODUCTION +5 on the same +2 resources (11)",
        ),
        outcome=prod,
        visible=False,
    )


def _sdn2_state(seed: int) -> GameState:
    state = _state(seed, faction="l1z1x")
    _techs(state, "p1", "sdn2", "gd")
    state.players["p1"].exhausted_technologies = ["gd"]
    state.players["p1"].strategic_cc = 1
    state.systems[DOCK_SYSTEM].space_units = {"p1": {"dreadnought": 1}}
    state.control_changes = [
        {"planet": JORD, "position": DOCK_SYSTEM, "player": "p1", "previous": None}
    ]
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
        visible=False,
    )


def _ac2_state(seed: int) -> GameState:
    state = _state(seed, faction="sol")
    _techs(state, "p1", "ac2")
    state.systems["001"] = SystemState(
        position="001", system_id="19", command_tokens=["p1"]
    )
    state.systems["002"] = SystemState(
        position="002", system_id="19", command_tokens=["p1"]
    )
    state.systems["003"] = SystemState(position="003", system_id="19")
    return state


def _ac2_case() -> PaxCardCase:
    route = ["000", "001", "002", "003"]

    def bonus(run: PaxRun) -> int:
        return int(_value(run, lambda: movement_paths.range_bonus(
            run.after, _grid(), route, "p1", "carrier"
        )))

    return PaxCardCase(
        component_key="technologies:ac2",
        act=lambda _game: None,
        expect_official=lambda run: _check(
            bonus(run) == 0, "official Advanced Carrier II: no route bonus"
        ),
        expect_pax=lambda run: _check(
            bonus(run) == 1,
            "PAX Advanced Carrier II: +1 through 2 systems with command tokens",
        ),
        outcome=bonus,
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
        expect_official=lambda run: _check(
            supernova(run) is False and not run.after.pending_offers,
            "official Prototype War Sun II: no supernova clause",
        ),
        expect_pax=lambda run: _check(
            supernova(run) is True,
            "PAX Prototype War Sun II: the flagship system is a supernova this action",
        ),
        outcome=supernova,
        visible=False,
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

