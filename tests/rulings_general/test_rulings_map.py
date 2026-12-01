"""Map rulings: movement value, anomalies, wormholes, the wormhole nexus and neighbors.

Covers ``R_move``, ``R_active_system``, ``R_anomalies``, ``R_asteroid_field``, ``R_supernova``,
``R_nebula``, ``R_gravity_rift``, ``R_wormholes``, ``R_wormhole_nexus`` and ``R_neighbors``
point by point (guard ``tests/test_ruling_coverage.py``). Every assertion runs real engine
functions on a built state; numbers and card data come from ``assets/`` via the registry.
Statuses without a test live in ``tests/rulings_status.json``.
"""

from __future__ import annotations

from collections.abc import Iterator
from functools import lru_cache
from typing import Any

import pytest

from src.core import (
    active_effects,
    battle_units,
    board_edge,
    board_graph,
    capacity,
    command_tokens,
    exploration,
    fleet_pool,
    map_anomalies,
    movement,
    neighbors,
    nexus,
    rules_hooks,
    step_settle,
    system_planets,
    tactical,
    transaction,
)
from src.core.combat import resolve_unit_variant
from src.core.game_events import Duration, GameEvent, Moment
from src.core.game_state import (
    ExplorationState,
    ExploreCurrent,
    GameState,
    Phase,
    PlayerState,
    SystemState,
    TacticalStep,
)
from src.core.hex_grid import Hex, HexGrid
from src.core.hooks.factions import saar
from src.core.registry import StaticDataRegistry
from tests.factions.test_ghost import LODOR, QUANN
from tests.factions.test_ghost import _bind as _ghost_bind
from tests.factions.test_ghost import _state as _ghost_state
from tests.rulings import ruling


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


@pytest.fixture(autouse=True)
def _bound(registry: StaticDataRegistry) -> Iterator[None]:
    rules_hooks.bind_registry(registry)
    board_graph.bind_grid_provider(None)
    yield
    board_graph.bind_grid_provider(None)


# ===================================================================================== helpers

_SYSTEM = "19"  # Wellon: one ordinary planet, no anomaly, no wormhole


@lru_cache(maxsize=1)
def _data() -> StaticDataRegistry:
    """Static data for grids built outside the fixture (tile anomalies and wormholes)."""
    return StaticDataRegistry()


def _system(
    position: str,
    system_id: str = _SYSTEM,
    *,
    space: dict[str, dict[str, int]] | None = None,
    planets: dict[str, dict[str, dict[str, int]]] | None = None,
    owners: dict[str, str] | None = None,
    tokens: list[str] | None = None,
) -> SystemState:
    state = SystemState(position=position, system_id=system_id)
    for player_id, units in (space or {}).items():
        state.space_units[player_id] = dict(units)
    for planet, by_player in (planets or {}).items():
        for player_id, units in by_player.items():
            state.planet_units.setdefault(planet, {})[player_id] = dict(units)
    state.planet_owners.update(owners or {})
    state.command_tokens = list(tokens or [])
    return state


def _game(
    systems: list[SystemState],
    *,
    active: str | None = "000",
    step: TacticalStep | None = TacticalStep.MOVEMENT,
    faction: str = "sol",
    techs: tuple[str, ...] = (),
    relics: tuple[str, ...] = (),
) -> GameState:
    return GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        active_system=active,
        tactical_step=step,
        seating_order=["p1", "p2"],
        players={
            "p1": PlayerState(
                player_id="p1", color="red", faction=faction,
                technologies=list(techs), relics=list(relics), trade_goods=10,
            ),
            "p2": PlayerState(player_id="p2", color="blue", faction="letnev"),
        },
        systems={system.position: system for system in systems},
        rng_seed=1,
    )


def _grid(
    tiles: dict[str, str],
    *,
    anomalies: dict[str, set[str]] | None = None,
    wormholes: dict[str, list[str]] | None = None,
    hexes: dict[str, Hex] | None = None,
) -> HexGrid:
    grid = HexGrid()
    for position, system_id in tiles.items():
        definition = _data().systems.get(system_id)
        tile_anomalies = set(definition.anomalies) if definition is not None else set()
        tile_wormholes = list(definition.wormholes) if definition is not None else []
        override_hex = (hexes or {}).get(position)
        if override_hex is None and not position.isdigit():
            override_hex = Hex(9, -9, 0)  # off-board slots (nexus, home system)
        grid.place_system(
            position,
            system_id,
            anomalies=tile_anomalies | (anomalies or {}).get(position, set()),
            wormholes=tile_wormholes + list((wormholes or {}).get(position, [])),
            hex_override=override_hex,
        )
    grid.build_edges()
    return grid


def _line() -> HexGrid:
    """``000 - 101 - 201 - 301``: each position touches only its neighbours in the list."""
    grid = _grid({"000": _SYSTEM, "101": _SYSTEM, "201": _SYSTEM, "301": _SYSTEM})
    assert grid.are_adjacent("000", "101") and grid.are_adjacent("101", "201")
    assert not grid.are_adjacent("000", "201") and not grid.are_adjacent("101", "301")
    return grid


def _value(registry: StaticDataRegistry, base_type: str, techs: tuple[str, ...] = ()) -> Any:
    unit = resolve_unit_variant(registry, None, list(techs), base_type)
    assert unit is not None
    return unit


# ========================================================================================= R_move


@ruling("R_move/rules-reference/1")
def test_move_value_is_the_distance_a_unit_reaches_in_the_movement_step(
    registry: StaticDataRegistry,
) -> None:
    cruiser = _value(registry, "cruiser")
    assert cruiser.move_value == 2  # assets: Cruiser I
    two = _game([_system("201", space={"p1": {"cruiser": 1}})], active="000")
    assert movement.can_move(two, _line(), registry, "201", "cruiser", "p1") == (True, "")
    three = _game([_system("301", space={"p1": {"cruiser": 1}})], active="000")
    ok, reason = movement.can_move(three, _line(), registry, "301", "cruiser", "p1")
    assert not ok and "Range too short" in reason


@ruling("R_move/notes/1")
def test_a_movement_effect_moves_to_an_adjacent_system_ignoring_move_value(
    registry: StaticDataRegistry,
) -> None:
    """A retreat is an effect that moves ships one system; a move bonus cannot extend it."""
    grid = _line()
    state = _game(
        [
            _system("000", space={"p1": {"cruiser": 1}}),
            _system("101", space={"p1": {"cruiser": 1}}),
            _system("201", space={"p1": {"cruiser": 1}}),
        ],
        active=None,
        step=None,
    )
    # A big move bonus (Captain Mendosa-like effect) changes nothing for a retreat.
    active_effects.add_effect(
        state, saar.MENDOSA, Duration.TACTICAL_ACTION, owner="p1",
        data={"position": "000", "base_type": "cruiser", "value": 9, "used": False},
    )
    from src.core import retreat

    destinations = retreat.retreat_destinations(state, grid, "000", "p1")
    assert destinations == ["101"]  # adjacent presence only
    assert "201" not in destinations  # two systems away, despite move value 9


# ================================================================================ R_active_system


def _activation_state(tokens: list[str] | None = None) -> GameState:
    state = _game([_system("101", tokens=tokens)], active=None, step=None)
    state.phase = Phase.ACTION
    return state


def _activation_grid() -> HexGrid:
    return _grid({"000": _SYSTEM, "101": _SYSTEM, "102": _SYSTEM})


@ruling("R_active_system/rules-reference/1")
def test_activating_places_a_tactic_token_and_becomes_the_active_system() -> None:
    state = _activation_state()
    result = tactical.activate_system(state, _activation_grid(), "101")
    assert result.systems["101"].command_tokens == ["p1"]
    assert result.active_system == "101"
    assert result.tactical_step is TacticalStep.MOVEMENT
    assert state.players["p1"].tactical_cc == 3  # input untouched
    assert result.players["p1"].tactical_cc == 2


@ruling("R_active_system/rules-reference/2")
def test_cannot_activate_a_system_with_your_own_command_token() -> None:
    state = _activation_state(tokens=["p1"])
    with pytest.raises(ValueError, match="command token"):
        tactical.activate_system(state, _activation_grid(), "101")


@ruling("R_active_system/rules-reference/2.1")
def test_warfare_primary_activates_without_placing_a_token() -> None:
    state = _activation_state(tokens=["p1"])
    result = tactical.activate_system(state, _activation_grid(), "101", free=True)
    assert result.active_system == "101"
    assert result.systems["101"].command_tokens == ["p1"]  # no second token
    assert result.players["p1"].tactical_cc == 3  # nothing spent from the tactic pool


@ruling("R_active_system/rules-reference/3")
def test_a_system_with_other_players_tokens_can_be_activated() -> None:
    state = _activation_state(tokens=["p2", "p3"])
    result = tactical.activate_system(state, _activation_grid(), "101")
    assert "p1" in result.systems["101"].command_tokens
    assert {"p2", "p3"} <= set(result.systems["101"].command_tokens)


@ruling("R_active_system/rules-reference/4")
def test_the_active_system_stays_active_for_the_whole_tactical_action() -> None:
    state = tactical.activate_system(_activation_state(), _activation_grid(), "101")
    current = state
    for _ in range(3):
        current = tactical.next_step(current)
        assert current.active_system == "101"
    ended = tactical.end_tactical_action(current)
    assert ended.active_system is None


@ruling("R_active_system/notes/1")
def test_a_token_placed_by_another_effect_does_not_activate_the_system() -> None:
    """Diplomacy-like tokens (``command_tokens.place_token``) never set ``active_system``."""
    state = _game([_system("101")], active=None, step=None)
    command_tokens.place_token(state, state.systems["101"], "p1")
    assert state.systems["101"].command_tokens == ["p1"]
    assert state.active_system is None
    assert state.tactical_step is None


# ==================================================================================== R_anomalies


@ruling("R_anomalies/rules-reference/1")
def test_anomaly_tiles_have_the_red_back(registry: StaticDataRegistry) -> None:
    """Red-backed tiles are anomalies or planetless systems (faction home systems stay green)."""
    standard = ["41", "42", "43", "44", "45", "79", "113", "115", "116", "117"]
    assert all(registry.systems[system_id].anomalies for system_id in standard)
    assert all(registry.systems[system_id].tile_back == "red" for system_id in standard)
    # Anomalies added to a faction home system keep its green back (Empyrean).
    assert registry.systems["56"].tile_back == "green"


@ruling("R_anomalies/rules-reference/2")
def test_the_four_standard_anomaly_types(registry: StaticDataRegistry) -> None:
    expected = {
        "42": {"NEBULA"},
        "44": {"ASTEROID_FIELD"},
        "43": {"SUPERNOVA"},
        "41": {"GRAVITY_RIFT"},
    }
    for system_id, names in expected.items():
        assert registry.systems[system_id].anomalies == names
    standard = {
        name
        for system in registry.systems.values()
        for name in system.anomalies
        if name != "ENTROPIC_SCAR"
    }
    assert standard == {"NEBULA", "ASTEROID_FIELD", "SUPERNOVA", "GRAVITY_RIFT"}


@ruling("R_anomalies/rules-reference/2.1")
def test_an_anomaly_may_contain_planets(registry: StaticDataRegistry) -> None:
    grid = _grid({"000": "67"})  # Cormund: gravity rift with a planet
    state = _game([_system("000", "67")], active=None, step=None)
    assert grid.anomalies_at("000") == {"GRAVITY_RIFT"}
    assert system_planets.planets_of_system(state, registry, "000", grid) == ["cormund"]


@ruling("R_anomalies/rules-reference/2.2")
def test_entropic_scar_is_a_fifth_anomaly_type(registry: StaticDataRegistry) -> None:
    from src.core import entropic_scar

    assert registry.systems["116"].anomalies == {"ENTROPIC_SCAR"}  # Lemox (Thunder's Edge)
    state = _game([_system("000", "116")], active=None, step=None)
    grid = _grid({"000": "116"})
    assert "ENTROPIC_SCAR" in grid.anomalies_at("000")
    assert entropic_scar.is_scar(state, "000", registry)


@ruling(
    "R_anomalies/rules-reference/4",
    "R_anomalies/notes/3",
    "R_gravity_rift/notes/9",
)
def test_a_unit_can_make_a_system_an_anomaly_keeping_its_other_properties() -> None:
    """A Vuil'raith Dimensional Tear turns its system into a gravity rift (RULES.md 62.17)."""
    state = _game(
        [_system("000", "18", planets={"mr": {"p1": {"spacedock": 1}}})],
        active=None,
        step=None,
        faction="cabal",
    )
    grid = _grid({"000": "18"})
    map_anomalies.sync_grid(grid, state)
    assert grid.anomalies_at("000") == {"GRAVITY_RIFT"}
    assert state.systems["000"].planet_units["mr"]["p1"]["spacedock"] == 1


@ruling("R_anomalies/rules-reference/5")
def test_a_system_can_be_two_anomalies_at_once() -> None:
    state = _game(
        [_system("000", "42", space={"p1": {"spacedock": 1}})],  # nebula + Dimensional Tear
        active=None,
        step=None,
        faction="cabal",
    )
    grid = _grid({"000": "42"})
    map_anomalies.sync_grid(grid, state)
    assert grid.anomalies_at("000") == {"NEBULA", "GRAVITY_RIFT"}


@ruling("R_anomalies/notes/1")
def test_an_empty_system_is_not_an_anomaly(registry: StaticDataRegistry) -> None:
    for system_id in ("46", "47", "48"):
        definition = registry.systems[system_id]
        assert not definition.planets and definition.anomalies == set()
    grid = _grid({"000": "46"})
    assert grid.anomalies_at("000") == set()


@ruling("R_anomalies/notes/2")
def test_a_system_with_a_wormhole_is_not_an_anomaly(registry: StaticDataRegistry) -> None:
    for system_id in ("39", "40"):  # alpha / beta wormhole tiles
        definition = registry.systems[system_id]
        assert definition.wormholes and definition.anomalies == set()


@ruling(
    "R_nebula/notes/1",
    "R_anomalies/notes/4",
    "R_asteroid_field/notes/2",
    "R_supernova/notes/3",
    "R_gravity_rift/notes/10",
)
def test_anomaly_entry_restrictions_apply_to_every_unit_not_only_ships(
    registry: StaticDataRegistry,
) -> None:
    """``movement.entry_blocked`` is the non-ship entry point (G'hom Sek'kus and other effects):
    it knows no unit type at all, so the restriction is not limited to ships."""
    state = _game([_system("000")], active=None, step=None)
    nova = _grid({"000": "43", "101": "43", "201": "43"})
    assert movement.entry_blocked(nova, state, "101", "p1") == "Units cannot enter a supernova."
    asteroids = _grid({"000": "44", "101": "44", "201": "44"})
    assert "asteroid field" in (movement.entry_blocked(asteroids, state, "101", "p1") or "")
    state.players["p1"].technologies = ["amd"]  # Antimass Deflectors
    assert movement.entry_blocked(asteroids, state, "101", "p1") is None


# ==================================================================================== R_supernova


@ruling("R_supernova/notes/1")
def test_a_supernova_can_be_activated_and_ships_may_leave_it(
    registry: StaticDataRegistry,
) -> None:
    grid = _grid({"000": "43", "101": _SYSTEM}, anomalies={"000": {"SUPERNOVA"}})
    activation = _game([_system("000", "43")], active=None, step=None)
    activated = tactical.activate_system(activation, grid, "000")
    assert activated.active_system == "000"
    leaving = _game([_system("000", "43", space={"p1": {"carrier": 1}})], active="101")
    assert movement.can_move(
        leaving, grid, registry, "000", "carrier", "p1", route=["000", "101"]
    ) == (True, "")
    # Only moving INTO or THROUGH it is prevented.
    entering = _game([_system("101", space={"p1": {"carrier": 1}})], active="000")
    assert not movement.can_move(
        entering, grid, registry, "101", "carrier", "p1", route=["101", "000"]
    )[0]


@ruling("R_supernova/notes/2")
def test_a_ship_that_finds_itself_in_a_supernova_stays_unharmed(
    registry: StaticDataRegistry,
) -> None:
    grid = _grid({"000": "43", "101": _SYSTEM}, anomalies={"000": {"SUPERNOVA"}})
    state = _game([_system("000", "43", space={"p1": {"cruiser": 1}})], active="101")
    state.players["p1"].fleet_cc = 3
    checked = capacity.open_capacity_check(state, registry, "000")
    assert checked.pending_window is None  # nothing removes it
    report = fleet_pool.fleet_report(state, "000", "p1")
    assert report.ships == {"cruiser": 1} and report.excess == 0
    assert state.systems["000"].space_units["p1"] == {"cruiser": 1}
    assert grid.anomalies_at("000") == {"SUPERNOVA"}


@ruling("R_supernova/notes/4")
def test_the_mirage_planet_can_be_placed_in_a_supernova(
    registry: StaticDataRegistry,
) -> None:
    state = _game([_system("000", "43")], active=None, step=None)
    state.exploration = ExplorationState(
        player_id="p1",
        position="000",
        current=ExploreCurrent(planet="", deck="frontier", card_id="mirage"),
    )
    resolved = exploration.resolve(state, registry, "place")
    system = resolved.systems["000"]
    assert system.system_id == "43"
    assert "mirage" in system.added_planets
    grid = _grid({"000": "43"}, anomalies={"000": {"SUPERNOVA"}})
    assert "mirage" in system_planets.planets_of_system(resolved, registry, "000", grid)
    assert grid.anomalies_at("000") == {"SUPERNOVA"}


# ====================================================================================== R_nebula


@ruling("R_nebula/rules-reference/1.1")
def test_a_ship_cannot_move_through_a_nebula(registry: StaticDataRegistry) -> None:
    grid = _grid(
        {"000": _SYSTEM, "101": "42", "201": _SYSTEM},
        anomalies={"101": {"NEBULA"}},
    )
    state = _game([_system("201", space={"p1": {"cruiser": 1}})], active="000")
    error = movement.route_error(state, grid, ["201", "101", "000"], "p1")
    assert error is not None and "blocks movement" in error
    # A nebula can be entered when it is the active system.
    entering = _game([_system("201", space={"p1": {"cruiser": 1}})], active="101")
    assert movement.can_move(
        entering, grid, registry, "201", "cruiser", "p1", route=["201", "101"]
    ) == (True, "")


@ruling("R_nebula/rules-reference/2.1")
def test_another_effect_raises_the_nebula_move_value_of_one(
    registry: StaticDataRegistry,
) -> None:
    grid = _grid(
        {"000": "42", "101": _SYSTEM, "102": _SYSTEM},
        anomalies={"000": {"NEBULA"}},
    )
    state = _game([_system("000", "42", space={"p1": {"cruiser": 1}})], active="102")
    route = ["000", "101", "102"]
    assert not movement.can_move(
        state, grid, registry, "000", "cruiser", "p1", route=route
    )[0]
    active_effects.add_effect(
        state, saar.MENDOSA, Duration.TACTICAL_ACTION, owner="p1",
        data={"position": "000", "base_type": "cruiser", "value": 2, "used": False},
    )
    assert movement.can_move(state, grid, registry, "000", "cruiser", "p1", route=route) == (
        True,
        "",
    )


@ruling("R_nebula/notes/4")
def test_a_movement_bonus_is_added_to_the_nebula_value_of_one(
    registry: StaticDataRegistry,
) -> None:
    """Gravity Drive adds +1 to the 1 the nebula sets: the ship reaches two systems."""
    grid = _grid(
        {"000": "42", "101": _SYSTEM, "102": _SYSTEM},
        anomalies={"000": {"NEBULA"}},
    )
    state = _game(
        [_system("000", "42", space={"p1": {"cruiser": 1}})], active="102", techs=("gd",)
    )
    route = ["000", "101", "102"]
    assert not movement.can_move(state, grid, registry, "000", "cruiser", "p1", route=route)[0]
    assert movement.can_move(
        state, grid, registry, "000", "cruiser", "p1", route=route, boost=True
    ) == (True, "")


def _nebula_combat_state() -> GameState:
    return _game(
        [
            _system(
                "000", "42",
                space={"p1": {"destroyer": 1}, "p2": {"destroyer": 1, "fighter": 1}},
                planets={"wellon": {"p2": {"infantry": 1}}},
            )
        ],
        active="000",
        step=TacticalStep.SPACE_COMBAT,
    )


@ruling("R_nebula/rules-reference/3")
def test_the_defender_gets_plus_one_in_space_combat_in_a_nebula(
    registry: StaticDataRegistry,
) -> None:
    state = _nebula_combat_state()
    grid = _grid({"000": "42"}, anomalies={"000": {"NEBULA"}})
    defender = {
        unit.base_type: unit
        for unit in battle_units.combat_units(
            state, grid, registry, kind="space", position="000", planet=None,
            player_id="p2", defender=True,
        )
    }
    assert defender["destroyer"].modifier == 1
    assert defender["destroyer"].hits_on == defender["destroyer"].base_hits_on - 1
    attacker = battle_units.combat_units(
        state, grid, registry, kind="space", position="000", planet=None, player_id="p1",
    )
    assert all(unit.modifier == 0 for unit in attacker)


@ruling("R_nebula/notes/5")
def test_the_nebula_bonus_is_only_for_space_combat_rolls(
    registry: StaticDataRegistry,
) -> None:
    state = _nebula_combat_state()
    grid = _grid({"000": "42"}, anomalies={"000": {"NEBULA"}})
    destroyer = next(
        unit for unit in battle_units.combat_units(
            state, grid, registry, kind="space", position="000", planet=None,
            player_id="p2", defender=True,
        ) if unit.base_type == "destroyer"
    )
    # Anti-fighter barrage keeps its printed value (only combat rolls are modified).
    assert destroyer.afb_hits_on == _value(registry, "destroyer").afb_hits_on
    (infantry,) = battle_units.combat_units(
        state, grid, registry, kind="ground", position="000", planet="wellon",
        player_id="p2", defender=True,
    )
    assert infantry.modifier == 0  # ground combat: no nebula bonus


@ruling(
    "R_nebula/notes/6",
    "R_nebula/notes/6.2",
    "R_nebula/notes/6.3",
    "R_nebula/notes/6.4",
    "R_nebula/notes/6.5",
)
def test_effects_that_change_how_a_nebula_affects_movement(
    registry: StaticDataRegistry,
) -> None:
    nebula = _grid(
        {"000": "42", "101": _SYSTEM, "102": _SYSTEM},
        anomalies={"000": {"NEBULA"}},
    )
    route = ["000", "101", "102"]

    # Circlet of the Void: the owner ignores the movement effects of nebulae.
    circlet = _game(
        [_system("000", "42", space={"p1": {"cruiser": 1}})], active="102",
        relics=("circletofthevoid",),
    )
    assert movement.can_move(circlet, nebula, registry, "000", "cruiser", "p1", route=route)[0]

    # Nav Suite: ships may move through a nebula, and leaving one keeps the normal move value.
    through = _grid(
        {"000": _SYSTEM, "101": "42", "201": _SYSTEM},
        anomalies={"101": {"NEBULA"}},
    )
    nav = _game([_system("201", space={"p1": {"cruiser": 1}})], active="000")
    through_route = ["201", "101", "000"]
    assert not movement.can_move(nav, through, registry, "201", "cruiser", "p1",
                                 route=through_route)[0]
    active_effects.add_effect(
        nav, "action_cards:nav_suite", Duration.TACTICAL_ACTION, owner="p1"
    )
    assert movement.can_move(nav, through, registry, "201", "cruiser", "p1",
                             route=through_route) == (True, "")

    # Captain Mendosa (Saar agent): treated as a bonus, overrides the nebula's move value of 1.
    mendosa = _game([_system("000", "42", space={"p1": {"cruiser": 1}})], active="102")
    active_effects.add_effect(
        mendosa, saar.MENDOSA, Duration.TACTICAL_ACTION, owner="p1",
        data={"position": "000", "base_type": "cruiser", "value": 3, "used": False},
    )
    assert movement.can_move(mendosa, nebula, registry, "000", "cruiser", "p1",
                             route=route)[0]

    # A Dimensional Tear inside a nebula: its gravity-rift +1 applies after the move value of 1.
    tear = _game(
        [_system("000", "42", space={"p1": {"spacedock": 1, "cruiser": 1}})],
        active="102",
        faction="cabal",
    )
    tear_grid = _grid(
        {"000": "42", "101": _SYSTEM, "102": _SYSTEM},
        anomalies={"000": {"NEBULA"}},
    )
    map_anomalies.sync_grid(tear_grid, tear)
    assert "GRAVITY_RIFT" in tear_grid.anomalies_at("000")
    assert movement.rift_bonus(tear, tear_grid, route, "p1") == 1
    # 1 (nebula) + 1 (the Dimensional Tear's rift) = exactly the 2-hop route.
    assert movement.can_move(
        tear, tear_grid, registry, "000", "cruiser", "p1", route=route
    ) == (True, "")


# ================================================================================= R_gravity_rift


def _rift_grid(
    *rifts: str, positions: tuple[str, ...] = ("000", "101", "201", "301")
) -> HexGrid:
    return _grid(
        dict.fromkeys(positions, _SYSTEM),
        anomalies={position: {"GRAVITY_RIFT"} for position in rifts},
    )


def _rift_state(start: str = "000", active: str = "301", **space: int) -> GameState:
    return _game([_system(start, space={"p1": space})], active=active)


@ruling("R_gravity_rift/rules-reference/1", "R_gravity_rift/rules-reference/1.1")
def test_leaving_or_passing_a_gravity_rift_adds_one_to_the_move_value(
    registry: StaticDataRegistry,
) -> None:
    unit = _value(registry, "carrier")  # move 1
    assert unit.move_value == 1
    grid = _rift_grid("101")
    state = _rift_state("000", "201", carrier=1)
    # 000 -> 101 -> 201 is two hops: only the rift at 101 makes it reachable.
    assert movement.can_move(state, grid, registry, "000", "carrier", "p1") == (True, "")
    assert movement.rift_bonus(state, grid, ["000", "101", "201"], "p1") == 1
    no_rift = _rift_grid(positions=("000", "101", "201"))
    assert not movement.can_move(state, no_rift, registry, "000", "carrier", "p1")[0]


@ruling("R_gravity_rift/rules-reference/2.1")
def test_no_die_is_rolled_for_units_being_transported(
    registry: StaticDataRegistry,
) -> None:
    state = _rift_state("000", "201", carrier=1)
    state.systems["000"].space_units["p1"]["fighter"] = 2
    cargo = [movement.CargoPickup("fighter", 2)]
    rolls: list[int] = []
    for seed in range(1, 30):
        candidate = state.clone()
        candidate.rng_seed = seed
        moved = movement.move_fleet(
            candidate, _rift_grid("101"), registry, "000", {"carrier": 1}, cargo, "p1",
            route=["000", "101", "201"],
        )
        if moved.table_roll is not None:
            rolls.extend(moved.table_roll["dice"])
    assert rolls and all(1 <= die <= 10 for die in rolls)  # one d10 per ship, none per cargo


@ruling("R_gravity_rift/rules-reference/2.2")
def test_transported_units_are_removed_with_their_ship(registry: StaticDataRegistry) -> None:
    state = _rift_state("000", "201", carrier=1)
    state.systems["000"].space_units["p1"]["fighter"] = 2
    cargo = [movement.CargoPickup("fighter", 2)]
    lost_any = False
    for seed in range(1, 60):
        candidate = state.clone()
        candidate.rng_seed = seed
        moved = movement.move_fleet(
            candidate, _rift_grid("101"), registry, "000", {"carrier": 1}, cargo, "p1",
            route=["000", "101", "201"],
        )
        arrived = moved.systems["201"].space_units.get("p1", {})
        if "carrier" not in arrived:
            lost_any = True
            assert "fighter" not in arrived
    assert lost_any


@ruling("R_gravity_rift/rules-reference/2.3", "R_gravity_rift/notes/3")
def test_a_ship_removed_by_a_gravity_rift_is_not_destroyed(
    registry: StaticDataRegistry,
) -> None:
    seen: list[str] = []

    def _record(event: GameEvent) -> Any:
        return lambda *_a: seen.append(event.value)

    with rules_hooks.temporary_hooks():
        for event in (GameEvent.UNIT_REMOVED, GameEvent.UNIT_DESTROYED):
            rules_hooks.on_event(
                event, Moment.AFTER,
                rules_hooks.HookSource(rules_hooks.SOURCE_FACTION, "sol"),
            )(_record(event))
        state = _rift_state("000", "201", carrier=1)
        for seed in range(1, 30):
            candidate = state.clone()
            candidate.rng_seed = seed
            moved = movement.move_fleet(
                candidate, _rift_grid("101"), registry, "000", {"carrier": 1}, [], "p1",
                route=["000", "101", "201"],
            )
            if "carrier" not in moved.systems["201"].space_units.get("p1", {}):
                break
    assert GameEvent.UNIT_REMOVED.value in seen
    assert GameEvent.UNIT_DESTROYED.value not in seen
    assert "carrier" not in moved.systems["000"].space_units.get("p1", {})


@ruling("R_gravity_rift/rules-reference/3", "R_gravity_rift/rules-reference/3.1")
def test_a_rift_can_affect_a_ship_twice_but_adds_its_bonus_once(
    registry: StaticDataRegistry,
) -> None:
    state = _rift_state("000", "301", carrier=1)
    grid = _rift_grid("101")
    route = ["000", "101", "201", "101", "301"]  # leaves the same rift twice
    assert movement.rift_nodes(state, grid, route, "p1") == ["101", "101"]
    assert movement.rift_bonus(state, grid, route, "p1") == 1


@ruling("R_gravity_rift/rules-reference/4")
def test_multiple_rifts_in_one_system_are_a_single_rift(
    registry: StaticDataRegistry,
) -> None:
    state = _game(
        [_system("000", "41", space={"p1": {"spacedock": 1, "cruiser": 1}})],
        active="201",
        faction="cabal",
    )
    grid = _grid({"000": "41", "101": _SYSTEM, "201": _SYSTEM},
                 anomalies={"000": {"GRAVITY_RIFT"}})
    map_anomalies.sync_grid(grid, state)  # tile rift + Dimensional Tear in the same system
    assert grid.anomalies_at("000") == {"GRAVITY_RIFT"}
    assert movement.rift_bonus(state, grid, ["000", "101", "201"], "p1") == 1


@ruling("R_gravity_rift/notes/1")
def test_entering_a_rift_gives_no_bonus_and_no_roll(registry: StaticDataRegistry) -> None:
    state = _rift_state("000", "101", carrier=1)
    grid = _rift_grid("101")  # the active system is the rift
    assert movement.rift_nodes(state, grid, ["000", "101"], "p1") == []
    moved = movement.move_fleet(
        state, grid, registry, "000", {"carrier": 1}, [], "p1", route=["000", "101"]
    )
    assert moved.table_roll is None
    assert moved.systems["101"].space_units["p1"] == {"carrier": 1}


@ruling("R_gravity_rift/notes/2")
def test_each_different_rift_adds_one_and_rolls_separately(
    registry: StaticDataRegistry,
) -> None:
    state = _rift_state("000", "301", carrier=1)
    grid = _rift_grid("101", "201")
    route = ["000", "101", "201", "301"]
    assert movement.rift_nodes(state, grid, route, "p1") == ["101", "201"]
    assert movement.rift_bonus(state, grid, route, "p1") == 2
    assert movement.rift_roll_nodes(state, grid, route, "p1") == ["101", "201"]


@ruling("R_gravity_rift/notes/4")
def test_all_ship_movement_is_declared_before_the_rift_dice(
    registry: StaticDataRegistry,
) -> None:
    """One move call declares the whole fleet; the dice cover every declared ship at once."""
    state = _rift_state("000", "201", carrier=1, cruiser=1)
    moved = movement.move_fleet(
        state, _rift_grid("101"), registry, "000", {"carrier": 1, "cruiser": 1}, [], "p1",
        route=["000", "101", "201"],
    )
    assert moved.table_roll is not None
    assert len(moved.table_roll["dice"]) == 2  # both ships declared before rolling
    assert moved.last_move is not None


@ruling("R_gravity_rift/notes/5")
def test_the_fleet_pool_counts_only_ships_that_arrived(registry: StaticDataRegistry) -> None:
    state = _rift_state("000", "201", cruiser=2)
    state.players["p1"].fleet_cc = 2
    seen_loss = False
    for seed in range(1, 40):
        candidate = state.clone()
        candidate.rng_seed = seed
        moved = movement.move_fleet(
            candidate, _rift_grid("101"), registry, "000", {"cruiser": 2}, [], "p1",
            route=["000", "101", "201"],
        )
        survivors = moved.systems["201"].space_units.get("p1", {}).get("cruiser", 0)
        report = fleet_pool.fleet_report(moved, "201", "p1")
        assert report.total == survivors  # removed ships never count against the pool
        assert report.excess == 0 and fleet_pool.players_with_excess(moved, "201") == []
        seen_loss = seen_loss or survivors < 2
    assert seen_loss


@ruling("R_gravity_rift/notes/6")
def test_effects_that_skip_rift_removal(registry: StaticDataRegistry) -> None:
    circlet = _rift_state("000", "201", destroyer=1)
    circlet.players["p1"].relics = ["circletofthevoid"]
    moved = movement.move_fleet(
        circlet, _rift_grid("101"), registry, "000", {"destroyer": 1}, [], "p1",
        route=["000", "101", "201"],
    )
    assert moved.table_roll is None
    assert moved.systems["201"].space_units["p1"] == {"destroyer": 1}

    nav = _rift_state("000", "201", destroyer=1)  # move 2: no rift +1 under Nav Suite
    active_effects.add_effect(
        nav, "action_cards:nav_suite", Duration.TACTICAL_ACTION, owner="p1"
    )
    moved = movement.move_fleet(
        nav, _rift_grid("101"), registry, "000", {"destroyer": 1}, [], "p1",
        route=["000", "101", "201"],
    )
    assert moved.table_roll is None
    assert moved.systems["201"].space_units["p1"] == {"destroyer": 1}


@ruling("R_gravity_rift/notes/7")
def test_cargo_picked_up_after_the_rift_stays_behind(registry: StaticDataRegistry) -> None:
    state = _game(
        [
            _system("000", space={"p1": {"carrier": 1}}),  # the rift is the starting system
            _system("101", planets={"wellon": {"p1": {"infantry": 2}}}),
        ],
        active="201",
    )
    cargo = [movement.CargoPickup("infantry", 2, "wellon", "101")]
    for seed in range(1, 60):
        candidate = state.clone()
        candidate.rng_seed = seed
        moved = movement.move_fleet(
            candidate, _rift_grid("000"), registry, "000", {"carrier": 1}, cargo, "p1",
            route=["000", "101", "201"],
        )
        if "carrier" not in moved.systems["201"].space_units.get("p1", {}):
            # The carrier was removed before reaching 101: the infantry is still on Wellon.
            assert moved.systems["101"].planet_units["wellon"]["p1"]["infantry"] == 2
            assert "infantry" not in moved.systems["201"].space_units.get("p1", {})
            return
    pytest.fail("no seed removed the carrier")


@ruling("R_gravity_rift/notes/8.3")
def test_retreat_bonus_does_not_extend_a_retreat(registry: StaticDataRegistry) -> None:
    """A retreat is limited to adjacent systems, so no +1 ever applies."""
    from src.core import retreat

    grid = _line()
    state = _game(
        [
            _system("000", space={"p1": {"cruiser": 1}}),
            _system("101", space={"p1": {"cruiser": 1}}),
            _system("201", space={"p1": {"cruiser": 1}}),
        ],
        active=None,
        step=None,
    )
    assert "201" not in retreat.retreat_destinations(state, grid, "000", "p1")
    assert retreat.retreat_destinations(state, grid, "000", "p1") == ["101"]


# ==================================================================================== R_wormholes


@ruling("R_wormholes/rules-reference/1")
def test_alpha_and_beta_wormholes_exist(registry: StaticDataRegistry) -> None:
    types = {w for system in registry.systems.values() for w in system.wormholes}
    assert {"ALPHA", "BETA"} <= types


@ruling("R_wormholes/rules-reference/4", "R_wormholes/rules-reference/4.1")
def test_advanced_wormhole_types_exist(registry: StaticDataRegistry) -> None:
    types = {w for system in registry.systems.values() for w in system.wormholes}
    assert {"GAMMA", "DELTA", "EPSILON"} <= types


@ruling("R_wormholes/rules-reference/4.2")
def test_delta_wormholes_are_on_the_creuss_gate_and_home(registry: StaticDataRegistry) -> None:
    assert registry.systems["17"].wormholes == ["DELTA"]  # Creuss Gate
    assert registry.systems["51"].wormholes == ["DELTA"]  # Ghosts of Creuss home


@ruling("R_wormholes/rules-reference/4.3")
def test_gamma_wormholes_on_the_nexus_and_from_exploration(registry: StaticDataRegistry) -> None:
    assert "GAMMA" in registry.systems["82a"].wormholes  # inactive nexus side
    assert "GAMMA" in registry.systems["82b"].wormholes  # active nexus side
    grid = _grid({"000": _SYSTEM, "tl": "82b"})
    grid.sync_token_wormholes({"000": ["GAMMA"]})  # Gamma Wormhole card token
    assert grid.are_adjacent("000", "tl")
    assert grid.link_kind("000", "tl") == "wormhole"


@ruling("R_wormholes/rules-reference/4.4")
def test_epsilon_wormholes_are_on_the_sorrow_and_rebellion_home(
    registry: StaticDataRegistry,
) -> None:
    assert registry.systems["94"].wormholes == ["EPSILON"]  # The Sorrow
    assert registry.systems["118"].wormholes == ["EPSILON"]  # Crimson Rebellion home


@ruling("R_wormholes/notes/1")
def test_no_wormhole_system_is_an_anomaly(registry: StaticDataRegistry) -> None:
    """Standard wormhole tiles carry no anomaly (special tiles combine both by design)."""
    for system_id in ("39", "40", "25", "26", "17", "51", "82a", "82b"):
        definition = registry.systems[system_id]
        assert definition.wormholes and definition.anomalies == set()
    assert registry.systems["79"].wormholes == ["ALPHA"]  # Asteroids + Alpha Wormhole tile
    assert registry.systems["113"].anomalies == {"GRAVITY_RIFT"}  # Beta Rift tile


@ruling("R_wormholes/notes/4")
def test_the_player_chooses_which_adjacent_system_the_ship_uses(
    registry: StaticDataRegistry,
) -> None:
    grid = _grid({"000": _SYSTEM, "101": _SYSTEM, "102": _SYSTEM})
    state = _game(
        [_system("102", space={"p1": {"carrier": 1}}), _system("101")], active="000"
    )
    state.players["p1"].technologies = ["cv2"]  # move 2
    moved = movement.move_fleet(
        state, grid, registry, "102", {"carrier": 1}, [], "p1", route=["102", "101", "000"]
    )
    assert moved.last_move is not None and moved.last_move.route == ["102", "101", "000"]
    assert moved.systems["000"].space_units["p1"] == {"carrier": 1}


def _ban(hook_types: set[str]) -> Any:
    """Temporary FORBID hook: these wormhole types have no effect during movement."""
    return rules_hooks.register(
        rules_hooks.POINT_MOVEMENT_WORMHOLES_BLOCKED,
        rules_hooks.HookSource(rules_hooks.SOURCE_FACTION, "sol"),  # p1's test faction
        rules_hooks.HookKind.FORBID,
    )(lambda _s, _p, _c: frozenset(hook_types))


@ruling("R_wormholes/notes/4.1")
def test_a_shared_edge_lets_the_player_ignore_the_wormhole(
    registry: StaticDataRegistry,
) -> None:
    """The pair is adjacent by a wormhole and by a normal edge: the player chooses the edge."""
    grid = _grid(
        {"000": _SYSTEM, "101": _SYSTEM},
        wormholes={"000": ["ALPHA"], "101": ["ALPHA"]},
    )
    assert grid.are_adjacent("000", "101")
    assert grid.linked_without_wormhole("000", "101")
    state = _game([_system("000")], active=None, step=None)
    with rules_hooks.temporary_hooks():
        _ban({"ALPHA"})
        assert not movement.wormhole_link_blocked(grid, state, "p1", "000", "101")


@ruling("R_wormholes/notes/4.2")
def test_the_player_chooses_between_two_wormhole_types(
    registry: StaticDataRegistry,
) -> None:
    """Two systems sharing alpha and beta stay linked when only alpha is shut down."""
    grid = _grid(
        {"000": _SYSTEM, "301": _SYSTEM},
        wormholes={"000": ["ALPHA", "BETA"], "301": ["ALPHA", "BETA"]},
    )
    assert not grid.linked_without_wormhole("000", "301")
    state = _game([_system("000")], active=None, step=None)
    with rules_hooks.temporary_hooks():
        _ban({"ALPHA"})
        assert not movement.wormhole_link_blocked(grid, state, "p1", "000", "301")
    with rules_hooks.temporary_hooks():
        _ban({"ALPHA", "BETA"})
        assert movement.wormhole_link_blocked(grid, state, "p1", "000", "301")


# ============================================================================== R_wormhole_nexus


def _nexus_state(
    *,
    space: dict[str, dict[str, int]] | None = None,
    owners: dict[str, str] | None = None,
    planets: dict[str, dict[str, dict[str, int]]] | None = None,
    tokens: list[str] | None = None,
) -> GameState:
    return _game(
        [_system("tl", "82a", space=space, owners=owners, planets=planets, tokens=tokens)],
        active=None,
        step=None,
    )


@ruling("R_wormhole_nexus/rules-reference/1")
def test_the_nexus_starts_inactive(registry: StaticDataRegistry) -> None:
    state = _nexus_state()
    assert nexus.activate_nexus(state) is state
    assert state.systems["tl"].system_id == nexus.NEXUS_LOCKED_ID


@ruling("R_wormhole_nexus/rules-reference/1.1")
def test_the_two_sides_carry_different_wormholes(registry: StaticDataRegistry) -> None:
    assert registry.systems["82a"].wormholes == ["GAMMA"]
    assert set(registry.systems["82b"].wormholes) == {"ALPHA", "BETA", "GAMMA"}


@ruling("R_wormhole_nexus/rules-reference/1.2")
def test_the_nexus_is_part_of_the_board(registry: StaticDataRegistry) -> None:
    state = _nexus_state()
    state.systems["tl"].system_id = "82b"
    grid = _grid({"tl": "82a"})
    nexus.sync_grid(grid, state, registry)
    assert "tl" in grid.positions
    assert grid.system_id_at("tl") == "82b"
    assert set(grid.wormhole_positions("ALPHA")) == {"tl"}


@ruling("R_wormhole_nexus/rules-reference/1.3")
def test_the_nexus_lies_on_the_edge_of_the_board(registry: StaticDataRegistry) -> None:
    grid = _grid({"tl": "82a"}, hexes={"tl": Hex(9, -9, 0)})  # off the main galaxy
    assert grid.is_edge("tl")
    assert board_edge.position_ring("tl") is None


@ruling("R_wormhole_nexus/rules-reference/2")
def test_the_nexus_flips_when_a_unit_or_mallice_control_arrives(
    registry: StaticDataRegistry,
) -> None:
    with_unit = nexus.activate_nexus(_nexus_state(space={"p1": {"destroyer": 1}}))
    assert with_unit.systems["tl"].system_id == nexus.NEXUS_ACTIVE_ID
    with_control = nexus.activate_nexus(_nexus_state(owners={"lockedmallice": "p1"}))
    assert with_control.systems["tl"].system_id == nexus.NEXUS_ACTIVE_ID


@ruling("R_wormhole_nexus/rules-reference/2.1")
def test_a_moving_ship_flips_the_nexus_at_the_end_of_the_move(
    registry: StaticDataRegistry,
) -> None:
    grid = _grid({"000": "42", "tl": "82a"}, hexes={"tl": Hex(1, -1, 0)})
    state = _game(
        [
            _system("000", "42", space={"p1": {"carrier": 1}}),
            _system("tl", "82a"),
        ],
        active="tl",
    )
    moved = movement.move_fleet(
        state, grid, registry, "000", {"carrier": 1}, [], "p1", route=["000", "tl"]
    )
    assert moved.systems["tl"].system_id == "82a"  # not during the movement itself
    settled = step_settle.settle_step(moved, registry, 0.0, "tactical:move")
    assert settled.systems["tl"].system_id == nexus.NEXUS_ACTIVE_ID


@ruling("R_wormhole_nexus/notes/1")
def test_any_unit_in_the_inactive_nexus_flips_it() -> None:
    state = _nexus_state(space={"p1": {"infantry": 1}})  # did not move through a gamma wormhole
    assert nexus.activate_nexus(state).systems["tl"].system_id == nexus.NEXUS_ACTIVE_ID


@ruling("R_wormhole_nexus/notes/2")
def test_units_tokens_and_planets_move_to_the_active_side(
    registry: StaticDataRegistry,
) -> None:
    state = _nexus_state(
        space={"p2": {"cruiser": 1}},
        planets={"lockedmallice": {"p1": {"infantry": 2}}},
        owners={"lockedmallice": "p1"},
        tokens=["p2"],
    )
    state.players["p1"].controlled_planets = ["lockedmallice"]
    state.players["p1"].exhausted_planets = ["lockedmallice"]
    flipped = nexus.activate_nexus(state)
    system = flipped.systems["tl"]
    assert system.system_id == nexus.NEXUS_ACTIVE_ID
    assert system.space_units["p2"] == {"cruiser": 1}
    assert system.planet_units["mallice"]["p1"] == {"infantry": 2}
    assert system.planet_owners == {"mallice": "p1"}
    assert system.command_tokens == ["p2"]
    assert "mallice" in flipped.players["p1"].controlled_planets
    assert "mallice" in flipped.players["p1"].exhausted_planets


# ===================================================================================== R_neighbors


def _neighbor_state(p1_at: str, p2_at: str) -> tuple[GameState, HexGrid]:
    grid = _line()
    state = _game(
        [
            _system("000", space={"p1": {"carrier": 1}}),
            _system("101", space={"p2": {"carrier": 1}}),
        ],
        active=None,
        step=None,
    )
    state.systems["000"].space_units = {p1_at: {"carrier": 1}}
    state.systems["101"].space_units = {p2_at: {"carrier": 1}}
    return state, grid


@ruling("R_neighbors/rules-reference/1")
def test_transactions_are_resolved_with_neighbors() -> None:
    state, grid = _neighbor_state("p1", "p2")
    assert "p2" in neighbors.neighbors_of("p1", state, grid)
    assert transaction.can_transact_with(state, grid, "p1", "p2")
    far = _game(
        [
            _system("000", space={"p1": {"carrier": 1}}),
            _system("201", space={"p2": {"carrier": 1}}),
        ],
        active=None,
        step=None,
    )
    assert not transaction.can_transact_with(far, grid, "p1", "p2")


@ruling("R_neighbors/rules-reference/2")
def test_a_wormhole_makes_players_neighbors(registry: StaticDataRegistry) -> None:
    grid = _grid(
        {"000": _SYSTEM, "301": _SYSTEM},
        wormholes={"000": ["ALPHA"], "301": ["ALPHA"]},
    )
    state = _game(
        [
            _system("000", space={"p1": {"carrier": 1}}),
            _system("301", space={"p2": {"carrier": 1}}),
        ],
        active=None,
        step=None,
    )
    assert not grid.linked_without_wormhole("000", "301")
    assert neighbors.neighbors_of("p1", state, grid) == {"p2"}
    assert transaction.reachable(state, grid, "p1", "p2")


@ruling("R_neighbors/rules-reference/3")
def test_quantum_entanglement_makes_the_creuss_player_a_neighbor(
    registry: StaticDataRegistry,
) -> None:
    state = _ghost_state(registry)
    state.systems[LODOR].space_units = {"p1": {"carrier": 1}}
    state.systems[QUANN].space_units = {"p2": {"cruiser": 1}}
    grid = _ghost_bind(state, registry)
    assert not grid.linked_without_wormhole(LODOR, QUANN)
    assert "p2" in neighbors.neighbors_of("p1", state, grid)
    assert "p1" in neighbors.neighbors_of("p2", state, grid)


@ruling("R_neighbors/notes/1")
def test_a_deal_may_be_made_with_anyone_but_a_transaction_needs_neighbors() -> None:
    state = _game(
        [
            _system("000", space={"p1": {"carrier": 1}}),
            _system("201", space={"p2": {"carrier": 1}}),
        ],
        active=None,
        step=None,
    )
    grid = _line()
    assert not transaction.reachable(state, grid, "p1", "p2")
    assert not transaction.components_allowed(state, grid, "p1", "p2")


@ruling("R_neighbors/notes/1.1")
def test_the_agenda_phase_allows_transactions_between_non_neighbors() -> None:
    from src.core.game_state import AgendaPhaseState, AgendaStep

    state = _game(
        [
            _system("000", space={"p1": {"carrier": 1}}),
            _system("201", space={"p2": {"carrier": 1}}),
        ],
        active=None,
        step=None,
    )
    state.phase = Phase.AGENDA
    state.agenda = AgendaPhaseState(agenda_id="test", step=AgendaStep.VOTE)
    grid = _line()
    assert not neighbors.neighbors_of("p1", state, grid)
    assert transaction.components_allowed(state, grid, "p1", "p2")


@ruling("R_neighbors/notes/2")
def test_one_transaction_per_pair_each_agenda_without_making_neighbors() -> None:
    from src.core.game_state import AgendaPhaseState, AgendaStep

    state = _game(
        [
            _system("000", space={"p1": {"carrier": 1}}),
            _system("201", space={"p2": {"carrier": 1}}),
        ],
        active=None,
        step=None,
    )
    state.phase = Phase.AGENDA
    state.agenda = AgendaPhaseState(agenda_id="test", step=AgendaStep.VOTE)
    grid = _line()
    assert transaction.agenda_pair_free(state, "p1", "p2")
    state.players["p1"].transacted_with = ["p2"]
    state.players["p2"].transacted_with = ["p1"]
    assert not transaction.agenda_pair_free(state, "p1", "p2")
    assert not neighbors.neighbors_of("p1", state, grid)  # agenda does not make neighbors


@ruling("R_neighbors/notes/3")
def test_ships_passing_through_a_system_do_not_make_neighbors(
    registry: StaticDataRegistry,
) -> None:
    grid = _grid({"000": _SYSTEM, "101": _SYSTEM, "201": _SYSTEM, "102": _SYSTEM})
    state = _game(
        [
            _system("000", space={"p1": {"carrier": 1}}),
            _system("102", space={"p2": {"cruiser": 1}}),
        ],
        active="201",
    )
    state.players["p1"].technologies = ["cv2"]  # move 2
    moved = movement.move_fleet(
        state, grid, registry, "000", {"carrier": 1}, [], "p1", route=["000", "101", "201"]
    )
    passed = moved.systems.get("101")
    assert passed is None or "p1" not in passed.space_units  # never present there
    assert "p2" not in neighbors.neighbors_of("p1", moved, grid)
    assert not neighbors.neighbors_of("p2", moved, grid)


@ruling("R_neighbors/notes/4")
def test_players_with_units_in_the_same_system_are_neighbors() -> None:
    state = _game(
        [_system("000", space={"p1": {"carrier": 1}, "p2": {"cruiser": 1}})],
        active=None,
        step=None,
    )
    grid = _line()
    assert neighbors.neighbors_of("p1", state, grid) == {"p2"}
    assert neighbors.neighbors_of("p2", state, grid) == {"p1"}
