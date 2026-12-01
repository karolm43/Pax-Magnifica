"""Map rulings, part 2: tactical action, fleet pool, game board, system tiles and planets.

Covers ``R_tactical_action``, ``R_fleet_pool``, ``R_game_board``, ``R_system_tiles`` and
``R_planets`` point by point (guard ``tests/test_ruling_coverage.py``). Every assertion runs
real engine functions; data (resources, traits, tile backs, technologies) comes from
``assets/`` through the registry. Statuses without a test: ``tests/rulings_status.json``.
"""

from __future__ import annotations

from collections.abc import Iterator
from functools import lru_cache

import pytest

from src.core import (
    battle,
    board_edge,
    board_graph,
    capacity,
    command_tokens,
    control,
    exhaust,
    exploration,
    fleet_pool,
    hyperlanes,
    invasion,
    legendary_planets,
    movement,
    payment,
    planet_stats,
    production,
    rules_hooks,
    space_cannon,
    system_planets,
    tactical,
    technology,
    turn_flow,
)
from src.core.game_events import GameEvent, Moment
from src.core.game_state import (
    GameState,
    Phase,
    PlayerState,
    SystemState,
    TacticalStep,
    WindowType,
)
from src.core.hex_grid import Hex, HexGrid
from src.core.registry import StaticDataRegistry
from src.core.state_grid import grid_from_state
from src.core.unit_catalog import PLACEMENT_BY_BASE_TYPE, Placement
from tests.rulings import ruling
from tests.rulings_general.test_rulings_board_edge import _board
from tests.rulings_general.test_rulings_board_edge import _state as _edge_state
from tests.rulings_general.test_rulings_hyperlanes import _RING1
from tests.rulings_general.test_rulings_hyperlanes import _grid as _hyper_grid
from tests.test_fleet_pool import _grid as _fleet_grid
from tests.test_fleet_pool import _state as _fleet_state
from tests.test_invasion import _grid as _invasion_grid
from tests.test_invasion import _state as _invasion_state
from tests.test_production import _grid as _prod_grid
from tests.test_production import _state_with_dock_on_jord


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

_SYSTEM = "19"  # Wellon: one ordinary planet, no anomaly


@lru_cache(maxsize=1)
def _data() -> StaticDataRegistry:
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
) -> GameState:
    return GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        active_system=active,
        tactical_step=step,
        seating_order=["p1", "p2"],
        players={
            "p1": PlayerState(
                player_id="p1", color="red", faction=faction, technologies=list(techs),
                trade_goods=10,
            ),
            "p2": PlayerState(player_id="p2", color="blue", faction="letnev"),
        },
        systems={system.position: system for system in systems},
        rng_seed=1,
    )


def _grid(tiles: dict[str, str], *, hexes: dict[str, Hex] | None = None) -> HexGrid:
    grid = HexGrid()
    for position, system_id in tiles.items():
        definition = _data().systems.get(system_id)
        override = (hexes or {}).get(position)
        if override is None and not position.isdigit():
            override = Hex(9, -9, 0)
        grid.place_system(
            position,
            system_id,
            anomalies=set(definition.anomalies) if definition is not None else set(),
            wormholes=list(definition.wormholes) if definition is not None else [],
            hex_override=override,
        )
    grid.build_edges()
    return grid


def _map() -> HexGrid:
    return _grid({"000": _SYSTEM, "101": _SYSTEM, "102": _SYSTEM})


# ================================================================================ R_tactical_action


def _tactical_state(tokens: list[str] | None = None) -> GameState:
    return _game([_system("101", tokens=tokens)], active=None, step=None)


@ruling("R_tactical_action/rules-reference/1")
def test_activation_must_use_a_system_without_your_own_token() -> None:
    state = _tactical_state(tokens=["p1"])
    with pytest.raises(ValueError, match="command token"):
        tactical.activate_system(state, _map(), "101")
    activated = tactical.activate_system(_tactical_state(), _map(), "101")
    assert activated.active_system == "101"


@ruling("R_tactical_action/rules-reference/1.1")
def test_the_tactic_token_placed_by_activation_marks_the_active_system() -> None:
    state = _tactical_state()
    activated = tactical.activate_system(state, _map(), "101")
    assert activated.systems["101"].command_tokens == ["p1"]
    assert activated.players["p1"].tactical_cc == state.players["p1"].tactical_cc - 1
    assert activated.tactical_step is TacticalStep.MOVEMENT


@ruling("R_tactical_action/rules-reference/1.2")
def test_other_players_tokens_do_not_prevent_activation() -> None:
    activated = tactical.activate_system(_tactical_state(tokens=["p2"]), _map(), "101")
    assert activated.active_system == "101"
    assert "p2" in activated.systems["101"].command_tokens


@ruling("R_tactical_action/rules-reference/1.3")
def test_warfare_primary_activates_despite_your_own_token() -> None:
    activated = tactical.activate_system(_tactical_state(tokens=["p1"]), _map(), "101", free=True)
    assert activated.active_system == "101"
    assert activated.systems["101"].command_tokens == ["p1"]


@ruling("R_tactical_action/rules-reference/2")
def test_ships_move_from_systems_without_your_own_command_token(
    registry: StaticDataRegistry,
) -> None:
    grid = _map()
    state = _game(
        [
            _system("000"),
            _system("101", space={"p1": {"carrier": 1}}, tokens=["p1"]),
            _system("102", space={"p1": {"destroyer": 1}}),
        ],
        active="000",
    )
    ok, reason = movement.can_move(state, grid, registry, "101", "carrier", "p1")
    assert not ok and "command token" in reason
    assert movement.can_move(state, grid, registry, "102", "destroyer", "p1") == (True, "")


@ruling("R_tactical_action/rules-reference/2.1")
def test_capacity_ships_transport_fighters_and_ground_forces(
    registry: StaticDataRegistry,
) -> None:
    grid = _map()
    state = _game(
        [
            _system("000"),
            _system(
                "101",
                space={"p1": {"carrier": 1, "fighter": 2}},
                planets={"wellon": {"p1": {"infantry": 2}}},
            ),
        ],
        active="000",
    )
    moved = movement.move_fleet(
        state, grid, registry, "101", {"carrier": 1},
        [movement.CargoPickup("fighter", 2), movement.CargoPickup("infantry", 2, "wellon")],
        "p1",
    )
    assert moved.systems["000"].space_units["p1"] == {
        "carrier": 1, "fighter": 2, "infantry": 2,
    }


@ruling("R_tactical_action/rules-reference/2.2")
def test_the_active_player_may_choose_not_to_move_any_ships() -> None:
    state = _game([_system("000")], active="000")
    advanced = tactical.next_step(state)
    assert advanced.tactical_step is TacticalStep.SPACE_CANNON
    assert advanced.tactical_moved is False
    assert advanced.systems["000"].space_units == {}


@ruling("R_tactical_action/rules-reference/2.3")
def test_after_the_move_all_players_may_fire_space_cannon_in_the_active_system(
    registry: StaticDataRegistry,
) -> None:
    state = _game(
        [
            _system(
                "000",
                planets={
                    "wellon": {"p1": {"pds": 1}, "p2": {"pds": 1}},
                },
            )
        ],
        active="000",
        step=TacticalStep.SPACE_CANNON,
    )
    grid = _map()
    assert space_cannon.offense_shooters(state, grid, registry, "p1")
    assert space_cannon.offense_shooters(state, grid, registry, "p2")


@ruling("R_tactical_action/rules-reference/3.1")
def test_space_combat_is_skipped_when_only_the_active_player_has_ships() -> None:
    state = _game([_system("000", space={"p1": {"carrier": 1}})], active="000")
    assert not battle.space_combat_required(state)
    state.tactical_step = TacticalStep.SPACE_COMBAT
    advanced = tactical.advance_skipping_empty(state, _map(), _data())
    assert advanced.tactical_step is not TacticalStep.SPACE_COMBAT


@ruling("R_tactical_action/rules-reference/4")
def test_the_invasion_step_opens_with_ground_forces_over_an_enemy_planet(
    registry: StaticDataRegistry,
) -> None:
    state = _invasion_state(
        {"p1": {"infantry": 2}},
        {"pl": {"p2": {"infantry": 1}}},
        {"pl": "p2"},
    )
    begun = invasion.begin_invasion(state, _invasion_grid(), registry)
    assert begun.invasion is not None
    assert begun.invasion.position == "000"


@ruling("R_tactical_action/rules-reference/5")
def test_the_active_player_resolves_production_in_the_active_system(
    registry: StaticDataRegistry,
) -> None:
    state = _state_with_dock_on_jord(trade_goods=3)
    produced = production.produce(
        state, _prod_grid(), registry, "p1", [production.ProductionOrder("destroyer", 1)]
    )
    assert produced.systems["000"].space_units["p1"]["destroyer"] == 1


@ruling("R_tactical_action/rules-reference/5.1")
def test_production_is_allowed_without_moving_or_landing(
    registry: StaticDataRegistry,
) -> None:
    state = _state_with_dock_on_jord(trade_goods=3)
    assert state.tactical_moved is False
    produced = production.produce(
        state, _prod_grid(), registry, "p1", [production.ProductionOrder("destroyer", 1)]
    )
    assert produced.tactical_moved is False  # nothing moved and nothing landed
    assert produced.systems["000"].space_units["p1"]["destroyer"] == 1


@ruling("R_tactical_action/notes/1")
def test_every_step_happens_unless_it_is_skipped() -> None:
    state = _game([_system("000")], active="000")
    seen: list[TacticalStep | None] = []
    current = state
    while current.tactical_step is not None:
        current = tactical.next_step(current)
        seen.append(current.tactical_step)
    assert seen == [
        TacticalStep.SPACE_CANNON,
        TacticalStep.SPACE_COMBAT,
        TacticalStep.INVASION,
        TacticalStep.PRODUCTION,
        None,
    ]


@ruling("R_tactical_action/notes/2")
def test_end_of_action_abilities_resolve_before_end_of_turn_abilities(
    registry: StaticDataRegistry,
) -> None:
    seen: list[str] = []
    with rules_hooks.temporary_hooks():
        for event in (GameEvent.TACTICAL_ACTION, GameEvent.TURN):
            rules_hooks.on_event(
                event, Moment.END,
                rules_hooks.HookSource(rules_hooks.SOURCE_FACTION, "map_order_test"),
            )((lambda name: lambda *_a: seen.append(name))(event.value))

        state = _game([_system("000")], active="000")
        state.players["p1"].faction = "map_order_test"
        state.players["p1"].took_action_this_turn = True
        turn_flow.end_turn(state, "p1", registry=registry)
    assert seen == [GameEvent.TACTICAL_ACTION.value, GameEvent.TURN.value]


# ===================================================================================== R_fleet_pool


@ruling("R_fleet_pool/rules-reference/1")
def test_the_fleet_pool_limits_non_fighter_ships_in_a_system() -> None:
    within = _fleet_state({"cruiser": 3, "fighter": 5}, pool=3)
    report = fleet_pool.fleet_report(within, "000", "p1")
    assert report.ships == {"cruiser": 3}
    assert report.total == 3 and report.excess == 0
    over = fleet_pool.fleet_report(
        _fleet_state({"cruiser": 3, "destroyer": 1}, pool=3), "000", "p1"
    )
    assert over.total == 4 and over.excess == 1


@ruling("R_fleet_pool/rules-reference/1.1")
def test_planets_and_capacity_units_do_not_count_against_the_pool() -> None:
    state = _fleet_state({"carrier": 1, "fighter": 6, "infantry": 2}, pool=1)
    state.systems["000"].planet_units["pl"] = {"p1": {"infantry": 3, "pfd": 0}}
    report = fleet_pool.fleet_report(state, "000", "p1")
    assert report.ships == {"carrier": 1}  # fighters and ground forces are not pool ships
    assert report.total == 1 and report.excess == 0


@ruling("R_fleet_pool/rules-reference/4")
def test_normal_flows_never_spend_from_the_fleet_pool() -> None:
    state = _game([_system("101")], active=None, step=None)
    before = command_tokens.pool_count(state, "p1", "fleet")
    activated = tactical.activate_system(state, _map(), "101")
    assert command_tokens.pool_count(activated, "p1", "fleet") == before
    assert command_tokens.pool_count(activated, "p1", "tactical") == before - 1


@ruling("R_fleet_pool/notes/1")
def test_combat_ignores_pool_and_capacity_until_it_ends(
    registry: StaticDataRegistry,
) -> None:
    state = _fleet_state(
        {"carrier": 1, "fighter": 6, "destroyer": 1}, pool=3, step=TacticalStep.SPACE_COMBAT
    )
    state.systems["000"].space_units["p2"] = {"cruiser": 1}
    state.players["p2"] = PlayerState(player_id="p2", color="blue", faction="letnev")
    grid = _fleet_grid()
    fighting = battle.start_combat(state, grid, registry, None)
    report = fleet_pool.fleet_report(fighting, "000", "p1")
    assert report.ships == {"carrier": 1, "destroyer": 1}  # fighters do not count in combat
    ended = fighting.clone()
    ended.active_combat = None
    checked = capacity.open_capacity_check(ended, registry, "000")
    # Capacity applies again once combat ends: the surplus fighters are removed (4 fit).
    assert checked.systems["000"].space_units["p1"]["fighter"] == 4
    assert checked.pending_window is None


@ruling("R_fleet_pool/notes/2")
def test_ships_may_be_produced_over_the_pool_then_removed(
    registry: StaticDataRegistry,
) -> None:
    state = _fleet_state({"cruiser": 3}, pool=3, step=TacticalStep.PRODUCTION)
    state.players["p1"].faction = "sol"
    state.players["p1"].trade_goods = 20
    state.systems["000"].planet_owners["jord"] = "p1"
    state.systems["000"].planet_units["jord"] = {"p1": {"spacedock": 1}}
    produced = production.produce(
        state, _prod_grid(), registry, "p1", [production.ProductionOrder("destroyer", 1)]
    )
    assert len(produced.systems["000"].space_units["p1"]) == 2  # over the pool, allowed
    blocked = tactical.next_step(produced, registry)
    assert blocked.pending_window is not None
    assert blocked.pending_window.window_type is WindowType.FLEET_POOL
    assert blocked.tactical_step is TacticalStep.PRODUCTION


@ruling("R_fleet_pool/notes/2.1")
def test_fighter_ii_over_capacity_counts_as_fleet_pool_ships(
    registry: StaticDataRegistry,
) -> None:
    state = _fleet_state({"carrier": 1, "fighter": 6}, pool=3)
    state.players["p1"].technologies = ["ff2"]
    report = fleet_pool.fleet_report(state, "000", "p1", registry)
    # Carrier capacity 4: the two surplus fighters are half-ships of the pool, not removed.
    assert report.ships["fighter"] == 2
    assert report.total == 3
    capacity_report = capacity.capacity_report(state, registry, "000", "p1")
    assert capacity_report.fleet_fighters == 2


@ruling("R_fleet_pool/notes/3")
def test_a_ship_may_pass_through_a_system_over_the_pool(
    registry: StaticDataRegistry,
) -> None:
    grid = _grid({"000": _SYSTEM, "101": _SYSTEM, "201": _SYSTEM})
    state = _game(
        [
            _system("000"),
            _system("101", space={"p1": {"cruiser": 5}}),
            _system("201", space={"p1": {"destroyer": 1}}),
        ],
        active="000",
    )
    state.players["p1"].fleet_cc = 1  # 101 holds far more ships than the pool allows
    assert fleet_pool.fleet_report(state, "101", "p1").excess == 4
    assert movement.can_move(
        state, grid, registry, "201", "destroyer", "p1", route=["201", "101", "000"]
    ) == (True, "")


# ===================================================================================== R_game_board


@ruling("R_game_board/rules-reference/1")
def test_a_disconnected_home_tile_is_still_part_of_the_board() -> None:
    grid = _grid({"000": _SYSTEM, "tr": "51"}, hexes={"tr": Hex(9, -9, 0)})
    state = _game([_system("000"), _system("tr", "51")], active=None, step=None)
    board_graph.bind_grid_provider(lambda: grid)
    assert "tr" in grid.positions
    assert grid.neighbors("tr") == set()  # touching no other tile
    assert "tr" in board_graph.board_positions(state)


@ruling("R_game_board/rules-reference/2")
def test_a_tile_is_on_the_edge_when_a_side_touches_no_tile() -> None:
    partial = _grid({"000": _SYSTEM, "101": _SYSTEM, "102": _SYSTEM})
    assert partial.is_edge("000")  # four sides uncovered
    full = _grid({"000": _SYSTEM, **{position: _SYSTEM for position in _RING1}})
    assert not full.is_edge("000")  # every side touches a ring-one tile
    assert full.is_edge("101")


@ruling("R_game_board/rules-reference/2.1")
def test_the_creuss_home_and_the_wormhole_nexus_are_on_the_edge() -> None:
    grid = _grid(
        {"000": _SYSTEM, "tr": "51", "tl": "82b"},
        hexes={"tr": Hex(9, -9, 0), "tl": Hex(-9, 9, 0)},
    )
    assert grid.is_edge("tr") and grid.is_edge("tl")
    assert board_edge.position_ring("tr") is None
    assert board_edge.position_ring("tl") is None


@ruling("R_game_board/rules-reference/2.2")
def test_every_system_in_the_fracture_is_on_the_edge(registry: StaticDataRegistry) -> None:
    from src.core import fracture

    grid = HexGrid()
    state = GameState()
    state.fracture.in_play = True
    fracture.sync_grid(grid, state, registry)
    assert set(fracture.FRACTURE_POSITIONS) <= grid.positions
    assert all(grid.is_edge(position) for position in fracture.FRACTURE_POSITIONS)


@ruling("R_game_board/notes/1", "R_game_board/notes/1.1")
def test_a_side_touching_a_hyperlane_is_not_the_board_edge() -> None:
    grid = _hyper_grid({"000": _SYSTEM, **{position: "83a" for position in _RING1}})
    assert all(hyperlanes.is_hyperlane("83a") for _ in (0,))
    assert not grid.is_edge("000")  # the centre of the ring of hyperlanes
    partial = _hyper_grid({"000": _SYSTEM, "101": "83a", "102": _SYSTEM})
    assert partial.is_edge("000")  # the uncovered sides still make it an edge


@ruling("R_game_board/notes/1.2")
def test_the_alternate_setups_designate_ring_three_homes_and_specials(
    registry: StaticDataRegistry,
) -> None:
    state = _edge_state(_board(), 3)
    state.systems["tl"] = SystemState(position="tl", system_id="82b")
    grid: HexGrid = grid_from_state(state, registry)
    grid.place_system("tl", "82b", hex_override=Hex(9, -9, 0))
    board_edge.sync_grid(grid, state, registry)
    assert grid.is_edge("301")  # Ring 3
    assert grid.is_edge("402")  # a home system
    assert grid.is_edge("tl")  # the wormhole nexus is special-cased
    assert not grid.is_edge("401")  # outside Ring 3 and not a home system
    assert not grid.is_edge("201") and not grid.is_edge("000")


# =================================================================================== R_system_tiles


@ruling("R_system_tiles/rules-reference/1")
def test_every_tile_has_a_back_colour_and_the_standard_three_exist(
    registry: StaticDataRegistry,
) -> None:
    backs = {system.tile_back for system in registry.systems.values()}
    assert {"green", "blue", "red"} <= backs
    # Hyperlanes carry no back; black tiles are special components (Mecatol, nexus).
    assert backs <= {"green", "blue", "red", "black", "fracture", None}


@ruling("R_system_tiles/rules-reference/2")
def test_home_systems_are_green_and_unique_to_their_faction(
    registry: StaticDataRegistry,
) -> None:
    homes: list[str] = []
    for faction in registry.factions.values():
        if not faction.home_system:
            continue
        homes.append(faction.home_system)
        assert registry.systems[faction.home_system].tile_back == "green"
    assert len(homes) == len(set(homes)), "each home system belongs to one faction"


@ruling("R_system_tiles/rules-reference/3")
def test_every_blue_tile_contains_planets(registry: StaticDataRegistry) -> None:
    blue = [system for system in registry.systems.values() if system.tile_back == "blue"]
    assert blue and all(system.planets for system in blue)


@ruling("R_system_tiles/rules-reference/4")
def test_every_red_tile_is_an_anomaly_or_has_no_planets(
    registry: StaticDataRegistry,
) -> None:
    red = [system for system in registry.systems.values() if system.tile_back == "red"]
    assert red
    assert all(system.anomalies or not system.planets for system in red)


@ruling("R_system_tiles/rules-reference/5")
def test_planets_are_located_in_systems(registry: StaticDataRegistry) -> None:
    state = _game([_system("000", "19")], active=None, step=None)
    grid = _grid({"000": "19"})
    assert system_planets.planets_of_system(state, registry, "000", grid) == ["wellon"]
    wellon = registry.planets["wellon"]
    assert wellon.tile_id is not None
    assert "wellon" in registry.systems[wellon.tile_id].planets


@ruling("R_system_tiles/rules-reference/6")
def test_ships_are_placed_in_space_and_ground_units_on_planets(
    registry: StaticDataRegistry,
) -> None:
    assert PLACEMENT_BY_BASE_TYPE["cruiser"] is Placement.SPACE
    assert PLACEMENT_BY_BASE_TYPE["fighter"] is Placement.SPACE
    assert PLACEMENT_BY_BASE_TYPE["infantry"] is Placement.PLANET
    assert PLACEMENT_BY_BASE_TYPE["spacedock"] is Placement.PLANET
    system = _system(
        "000", "19", space={"p1": {"cruiser": 1}}, planets={"wellon": {"p1": {"infantry": 1}}}
    )
    assert system.space_units["p1"] == {"cruiser": 1}
    assert system.planet_units["wellon"]["p1"] == {"infantry": 1}


@ruling("R_system_tiles/rules-reference/7")
def test_hyperlane_tiles_are_not_systems(registry: StaticDataRegistry) -> None:
    assert hyperlanes.is_hyperlane("83a")
    assert not hyperlanes.is_hyperlane(_SYSTEM)
    grid = _hyper_grid({"000": _SYSTEM, **{position: "83a" for position in _RING1}})
    assert grid.neighbors("000") == set()  # the lane is never a graph node for movement


@ruling("R_system_tiles/notes/1")
def test_a_home_system_stays_the_same_even_when_another_player_holds_its_planets(
    registry: StaticDataRegistry,
) -> None:
    state = _game(
        [_system("402", "01", owners={"jord": "p1"})], active=None, step=None
    )
    state.players["p1"].faction = "letnev"
    state.players["p2"] = PlayerState(
        player_id="p2", color="blue", faction="sol", home_position="402"
    )
    homes = board_graph.home_positions_by_player(state, registry)
    assert homes["p2"] == ["402"]
    assert board_graph.is_home_system(state, registry, "402")
    assert "402" not in homes["p1"]


# ======================================================================================== R_planets


@ruling("R_planets/rules-reference/1")
def test_a_planets_resources_come_from_its_card(registry: StaticDataRegistry) -> None:
    state = _game([_system("000", "26", owners={"lodor": "p1"})], active=None, step=None)
    assert registry.planets["lodor"].resources == 3
    assert planet_stats.resources_of(state, registry, "lodor") == 3
    assert payment.ready_planet_values(state, registry, "p1", "resources")["lodor"] == 3


@ruling("R_planets/rules-reference/2")
def test_a_planets_influence_comes_from_its_card(registry: StaticDataRegistry) -> None:
    state = _game([_system("000", "19", owners={"wellon": "p1"})], active=None, step=None)
    assert registry.planets["wellon"].influence == 2
    assert planet_stats.influence_of(state, registry, "wellon") == 2
    assert payment.ready_planet_values(state, registry, "p1", "influence")["wellon"] == 2


@ruling("R_planets/rules-reference/3")
def test_the_three_planet_traits_have_no_inherent_effect(
    registry: StaticDataRegistry,
) -> None:
    state = _game([_system("000", "19", owners={"wellon": "p1"})], active=None, step=None)
    assert exploration.PLANET_DECKS == ("cultural", "hazardous", "industrial")
    assert planet_stats.traits(state, registry, "wellon") == ["industrial"]
    # The trait itself does not change the printed resources or influence.
    assert planet_stats.resources_of(state, registry, "wellon") == 1
    assert planet_stats.influence_of(state, registry, "wellon") == 2


@ruling("R_planets/rules-reference/4")
def test_a_technology_specialty_satisfies_a_prerequisite_when_exhausted(
    registry: StaticDataRegistry,
) -> None:
    tech = next(
        t for t in technology.generic_pool(registry).values()
        if technology.tech_color(t) == "CYBERNETIC"
        and sum(technology.prerequisites(t).values()) == 1
    )
    state = _game([_system("000", "19", owners={"wellon": "p1"})], active=None, step=None)
    with pytest.raises(ValueError, match="missing 1× cybernetic"):
        technology.research(state, registry, "p1", tech.id)
    researched = technology.research(state, registry, "p1", tech.id, ["wellon"])
    assert tech.id in researched.players["p1"].technologies
    assert "wellon" in researched.players["p1"].exhausted_planets


@ruling("R_planets/rules-reference/5")
def test_gaining_a_legendary_planet_gains_its_ability_card(
    registry: StaticDataRegistry,
) -> None:
    state = _game([_system("tl", "82b")], active=None, step=None)
    control.set_planet_control(state, "tl", "mallice", "p1", registry)
    assert legendary_planets.legendary_planets_of(state, registry, "p1") == ["mallice"]
    assert legendary_planets.is_ready(state, "p1", "mallice")


@ruling("R_planets/rules-reference/6")
def test_planets_have_a_readied_and_an_exhausted_state(
    registry: StaticDataRegistry,
) -> None:
    state = _game([_system("000", "26", owners={"lodor": "p1"})], active=None, step=None)
    assert state.players["p1"].exhausted_planets == []
    exhaust.exhaust_planets(state, "p1", ["lodor"])
    assert state.players["p1"].exhausted_planets == ["lodor"]
    exhaust.ready_planets(state, "p1", ["lodor"])
    assert state.players["p1"].exhausted_planets == []


@ruling("R_planets/rules-reference/7")
def test_a_readied_planet_can_pay_its_resources(registry: StaticDataRegistry) -> None:
    state = _game([_system("000", "26", owners={"lodor": "p1"})], active=None, step=None)
    assert payment.validate_payment(state, registry, "p1", "resources", ["lodor"], 0) == 3
    payment.apply_payment(state, "p1", ["lodor"], 0)
    assert state.players["p1"].exhausted_planets == ["lodor"]


@ruling("R_planets/rules-reference/8")
def test_an_exhausted_planet_cannot_pay(registry: StaticDataRegistry) -> None:
    state = _game([_system("000", "26", owners={"lodor": "p1"})], active=None, step=None)
    exhaust.exhaust_planets(state, "p1", ["lodor"])
    with pytest.raises(ValueError, match="already exhausted"):
        payment.validate_payment(state, registry, "p1", "resources", ["lodor"], 0)


@ruling("R_planets/notes/1")
def test_mecatol_rex_and_home_planets_have_no_traits(
    registry: StaticDataRegistry,
) -> None:
    state = _game([_system("000", "18", owners={"mr": "p1"})], active=None, step=None)
    # No cultural / hazardous / industrial trait: neither can be explored.
    assert exploration.planet_traits(registry, "mr", state) == []
    assert not exploration.explorable(registry, "mr", state)
    assert exploration.planet_traits(registry, "jord", state) == []
    assert not exploration.explorable(registry, "jord", state)


@ruling("R_planets/notes/2")
def test_planets_with_a_trait_can_be_explored(registry: StaticDataRegistry) -> None:
    state = _game([_system("000", "19", owners={"wellon": "p1"})], active=None, step=None)
    assert exploration.explorable(registry, "wellon", state)
    assert exploration.planet_traits(registry, "wellon", state) == ["industrial"]
    assert not exploration.explorable(registry, "mr", state)


@ruling("R_planets/notes/4")
def test_a_planet_exhausted_for_its_specialty_provides_no_resources_or_influence(
    registry: StaticDataRegistry,
) -> None:
    state = _game([_system("000", "19", owners={"wellon": "p1"})], active=None, step=None)
    exhaust.exhaust_planets(state, "p1", ["wellon"])
    assert "wellon" not in payment.ready_planet_values(state, registry, "p1", "influence")
    assert "wellon" not in payment.ready_planet_values(state, registry, "p1", "resources")
    with pytest.raises(ValueError, match="already exhausted"):
        payment.validate_payment(state, registry, "p1", "influence", ["wellon"], 0)


@ruling("R_planets/notes/5")
def test_a_player_may_only_exhaust_their_own_planets(
    registry: StaticDataRegistry,
) -> None:
    state = _game(
        [
            _system("000", "26", owners={"lodor": "p2"}),
            _system("101", "19", owners={"wellon": "p1"}),
        ],
        active=None,
        step=None,
    )
    with pytest.raises(ValueError, match="not yours"):
        payment.validate_payment(state, registry, "p1", "resources", ["lodor"], 0)
    assert payment.validate_payment(state, registry, "p1", "resources", ["wellon"], 0) == 1
