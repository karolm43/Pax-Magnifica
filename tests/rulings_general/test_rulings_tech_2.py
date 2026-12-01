"""Ships, structures, space docks, space stations and production - rulings of ``R_ships``,
``R_structures``, ``R_space_dock``, ``R_space_stations``, ``R_production`` and
``R_producing_units``.

Every test marks the ``@ruling(...)`` points it checks (guard ``tests/test_ruling_coverage.py``);
statuses without a test live in ``tests/rulings_status.json``.
"""

from __future__ import annotations

import pytest

from src.core import (
    capacity,
    coexistence,
    control,
    damage,
    exhaust,
    fleet_pool,
    floating_structures,
    invasion,
    movement,
    planet_stats,
    production,
    rules_hooks,
    strategic_action,
)
from src.core.combat import resolve_unit_variant
from src.core.game_state import GameState, Phase, PlayerState, SystemState, TacticalStep
from src.core.hex_grid import HexGrid
from src.core.registry import StaticDataRegistry
from src.core.strategy_cards.common import STRUCTURE_LIMIT_PER_PLANET, structure_problem
from src.core.unit_catalog import Placement, placement_allows_zone, placement_of
from tests.rulings import ruling
from tests.rulings_general.test_rulings_technology import _ie_state
from tests.test_fleet_pool import _state as fleet_state
from tests.test_production import _grid as prod_grid
from tests.test_production import _state_with_dock_on_jord
from tests.test_strategy_construction_warfare import _state as construction_state


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


@pytest.fixture(autouse=True)
def _bound(registry: StaticDataRegistry) -> None:
    rules_hooks.bind_registry(registry)


def _structures_state() -> GameState:
    """p1 controls Jord with a space dock and two PDS units."""
    return GameState(
        players={"p1": PlayerState(player_id="p1", color="red", faction="sol")},
        systems={
            "000": SystemState(
                position="000",
                system_id="18",
                planet_owners={"jord": "p1"},
                planet_units={"jord": {"p1": {"spacedock": 1, "pds": 2}}},
            )
        },
    )


def _space_producer_state() -> GameState:
    """p1 produces from a ship in space (Bastion flagship, PRODUCTION 1)."""
    return GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        active_system="000",
        tactical_step=TacticalStep.PRODUCTION,
        players={
            "p1": PlayerState(player_id="p1", color="red", faction="bastion", trade_goods=10),
            "p2": PlayerState(player_id="p2", color="blue"),
        },
        systems={
            "000": SystemState(
                position="000",
                system_id="18",
                space_units={"p1": {"flagship": 1}},
                planet_owners={"a": "p1", "b": "p2"},
            )
        },
        rng_seed=1,
    )


# ======================================================================================== ships


@ruling("R_ships/rules-reference/1")
def test_ships_are_always_placed_in_space(registry: StaticDataRegistry) -> None:
    assert placement_of("cruiser") is Placement.SPACE
    assert placement_allows_zone("cruiser", "jord") is False
    assert placement_allows_zone("infantry", "jord") is True
    state = _state_with_dock_on_jord(trade_goods=10)
    done = production.produce(
        state, prod_grid(), registry, "p1", [production.ProductionOrder("cruiser", 1)]
    )
    assert done.systems["000"].space_units["p1"]["cruiser"] == 1
    with pytest.raises(ValueError, match="can only be placed in space"):
        production.produce(
            state,
            prod_grid(),
            registry,
            "p1",
            [production.ProductionOrder("cruiser", 1, "jord")],
        )


@ruling("R_ships/rules-reference/2", "R_ships/rules-reference/2.1")
def test_the_fleet_pool_limits_ships_in_a_system(registry: StaticDataRegistry) -> None:
    state = fleet_state({"cruiser": 3, "fighter": 5}, pool=2)
    report = fleet_pool.fleet_report(state, "000", "p1")
    assert report.pool == 2
    assert report.ships == {"cruiser": 3}  # fighters are not ships for the fleet pool
    assert report.excess == 1
    assert capacity.capacity_report(state, registry, "000", "p1").cargo == {"fighter": 5}


@ruling("R_ships/rules-reference/3")
def test_ship_attributes_come_from_the_asset_data(registry: StaticDataRegistry) -> None:
    cruiser = resolve_unit_variant(registry, None, [], "cruiser")
    carrier = resolve_unit_variant(registry, None, [], "carrier")
    assert cruiser is not None and carrier is not None
    assert cruiser.cost == 2 and cruiser.combat_hits_on == 7 and cruiser.move_value == 2
    assert carrier.capacity_value == 4


@ruling("R_ships/notes/1")
def test_fighter_ii_may_count_toward_the_fleet_pool(registry: StaticDataRegistry) -> None:
    state = fleet_state({"carrier": 1, "fighter": 7}, pool=2)
    state.players["p1"].technologies = ["ff2"]
    report = capacity.capacity_report(state, registry, "000", "p1")
    assert report.fighter_only == 0 and report.general == 4
    assert report.fleet_fighters == 3  # fighters in excess of capacity
    pool = fleet_pool.fleet_report(state, "000", "p1", registry)
    assert pool.ships["fighter"] == 3
    assert pool.excess == 2


# ==================================================================================== structures


@ruling("R_structures/rules-reference/1", "R_space_dock/rules-reference/3")
def test_structures_stand_on_planets(registry: StaticDataRegistry) -> None:
    assert placement_of("pds") is Placement.PLANET
    assert placement_of("spacedock") is Placement.PLANET
    assert placement_allows_zone("pds", "space") is False
    assert placement_allows_zone("spacedock", "space") is False
    state = _structures_state()
    assert "maximum number of spacedock" in (
        structure_problem(state, "p1", "jord", "spacedock") or ""
    )
    assert "maximum number of pds" in (structure_problem(state, "p1", "jord", "pds") or "")
    assert structure_problem(state, "p1", "arinam", "pds") == "You do not control arinam."


@ruling("R_structures/rules-reference/1.1", "R_space_dock/notes/1")
def test_the_saar_floating_factory_stands_in_space(registry: StaticDataRegistry) -> None:
    saar = GameState(players={"p1": PlayerState(player_id="p1", color="red", faction="saar")})
    sol = GameState(players={"p1": PlayerState(player_id="p1", color="red", faction="sol")})
    assert floating_structures.floats(saar, "p1", "spacedock") is True
    assert floating_structures.floats(sol, "p1", "spacedock") is False
    assert floating_structures.landing_zone(saar, "p1", "spacedock", "jord") == "space"
    # A space dock is both a structure and a unit.
    assert "spacedock" in production.STRUCTURES
    assert placement_of("spacedock") is Placement.PLANET
    assert production.reinforcements_left(saar, "p1", "spacedock") == 3


@ruling("R_structures/rules-reference/2", "R_space_dock/rules-reference/2")
def test_structures_are_placed_with_the_construction_card(registry: StaticDataRegistry) -> None:
    state = construction_state(4)
    state.systems["101"].planet_owners["x"] = "p1"
    state = strategic_action.play_strategy_card(state, registry, "p1", 4)
    state = strategic_action.submit_primary_step(state, registry, "p1", {"option": "structure"})
    state = strategic_action.submit_primary_step(
        state, registry, "p1", {"planet": "x", "structure": "spacedock"}
    )
    assert state.systems["101"].planet_units["x"]["p1"] == {"spacedock": 1}
    state = strategic_action.submit_primary_step(
        state, registry, "p1", {"planet": "jord", "structure": "pds"}
    )
    assert state.systems["101"].planet_units["jord"]["p1"] == {"spacedock": 1, "pds": 1}


@ruling("R_structures/rules-reference/3")
def test_structures_do_not_move_or_get_transported(registry: StaticDataRegistry) -> None:
    state = _state_with_dock_on_jord()
    state.active_system = "000"
    ok, reason = movement.can_move(state, prod_grid(), registry, "000", "spacedock", "p1")
    assert not ok and "not a ship" in reason
    # Only Miniaturization transports structures.
    assert movement.is_free_cargo(state, "p1", "pds") is False


@ruling(
    "R_structures/rules-reference/4",
    "R_structures/rules-reference/5",
    "R_structures/rules-reference/6",
)
def test_structure_limits_per_planet(registry: StaticDataRegistry) -> None:
    assert STRUCTURE_LIMIT_PER_PLANET == {"spacedock": 1, "pds": 2}
    state = _structures_state()
    assert "maximum number of spacedock" in (
        structure_problem(state, "p1", "jord", "spacedock") or ""
    )
    assert "maximum number of pds" in (structure_problem(state, "p1", "jord", "pds") or "")
    room = _structures_state()
    room.systems["000"].planet_units["jord"]["p1"] = {"spacedock": 1, "pds": 1}
    assert structure_problem(room, "p1", "jord", "pds") is None  # the second PDS still fits


# =================================================================================== space docks


@ruling("R_space_dock/rules-reference/1")
def test_a_space_dock_has_a_production_ability(registry: StaticDataRegistry) -> None:
    dock = resolve_unit_variant(registry, "sol", [], "spacedock")
    assert dock is not None and dock.production_value == "+2"
    state = _state_with_dock_on_jord()
    # Jord has 4 resources, the base dock "+2": PRODUCTION 6.
    assert production.production_limit(state, prod_grid(), registry, "p1") == 6


@ruling("R_space_dock/rules-reference/4.1")
def test_a_blockaded_floating_factory_is_destroyed(registry: StaticDataRegistry) -> None:
    state = GameState(
        players={
            "p1": PlayerState(player_id="p1", color="red", faction="saar"),
            "p2": PlayerState(player_id="p2", color="blue"),
        },
        systems={
            "000": SystemState(
                position="000",
                system_id="18",
                space_units={"p1": {"spacedock": 1}, "p2": {"destroyer": 1}},
            )
        },
    )
    assert floating_structures.is_blockaded(state, "p1", "000") is True
    assert floating_structures.destroy_blockaded(state, "000") == {"p1": {"spacedock": 1}}
    assert state.systems["000"].space_units == {"p2": {"destroyer": 1}}


@ruling("R_space_dock/rules-reference/4.2")
def test_a_structure_only_planet_keeps_control(registry: StaticDataRegistry) -> None:
    state = GameState(
        players={
            "p1": PlayerState(player_id="p1", color="red"),
            "p2": PlayerState(player_id="p2", color="blue"),
        },
        systems={
            "000": SystemState(
                position="000",
                system_id="18",
                planet_owners={"jord": "p1"},
                planet_units={"jord": {"p1": {"spacedock": 1}, "p2": {"infantry": 2}}},
            )
        },
    )
    assert coexistence.coexisting_players(state, "000", "jord") == ["p2"]
    assert control.settle_planet(state, "000", "jord") is None
    assert state.systems["000"].planet_owners["jord"] == "p1"


@ruling("R_space_dock/notes/2", "R_space_dock/notes/2.1")
def test_fighters_count_for_a_dock_only_after_movement(registry: StaticDataRegistry) -> None:
    grid = HexGrid()
    grid.place_system("000", "18")
    grid.place_system("101", "20")
    grid.build_edges()

    def state() -> GameState:
        return GameState(
            phase=Phase.ACTION,
            active_player_id="p1",
            active_system="000",
            tactical_step=TacticalStep.MOVEMENT,
            seating_order=["p1", "p2"],
            players={
                "p1": PlayerState(player_id="p1", color="red"),
                "p2": PlayerState(player_id="p2", color="blue"),
            },
            systems={
                "101": SystemState(
                    position="101",
                    system_id="20",
                    space_units={"p1": {"carrier": 1, "fighter": 4}},
                ),
                "000": SystemState(
                    position="000",
                    system_id="18",
                    planet_owners={"jord": "p1", "a": "p1"},
                    planet_units={
                        "jord": {"p1": {"spacedock": 1}},
                        "a": {"p1": {"infantry": 1}},
                    },
                ),
            },
            rng_seed=1,
        )

    # During movement the fighters are the carrier's cargo: the dock cannot free capacity yet.
    with pytest.raises(ValueError, match="Capacity exceeded"):
        movement.move_fleet(
            state(),
            grid,
            registry,
            "101",
            {"carrier": 1},
            [
                movement.CargoPickup("fighter", 4, "space", "101"),
                movement.CargoPickup("infantry", 1, "a", "000"),
            ],
            "p1",
        )
    moved = movement.move_fleet(
        state(),
        grid,
        registry,
        "101",
        {"carrier": 1},
        [movement.CargoPickup("fighter", 4, "space", "101")],
        "p1",
    )
    report = capacity.capacity_report(moved, registry, "000", "p1")
    assert report.cargo == {"fighter": 4} and report.fighter_only == 3 and report.excess == 0


# ================================================================================ space stations


@ruling("R_space_stations/notes/1")
def test_some_systems_contain_space_stations(registry: StaticDataRegistry) -> None:
    in_systems = {planet for system in registry.systems.values() for planet in system.planets}
    stations = sorted(p for p in in_systems if planet_stats.is_space_station(registry, p))
    assert len(stations) >= 2
    assert planet_stats.is_space_station(registry, "jord") is False


@ruling("R_space_stations/notes/5", "R_space_stations/notes/5.1")
def test_a_station_card_exhausts_and_readies_like_a_planet(registry: StaticDataRegistry) -> None:
    state = GameState(
        players={
            "p1": PlayerState(
                player_id="p1", color="red", controlled_planets=["thewatchtower"]
            )
        },
        systems={
            "101": SystemState(
                position="101", system_id="117", planet_owners={"thewatchtower": "p1"}
            )
        },
    )
    assert planet_stats.is_space_station(registry, "thewatchtower") is True
    exhaust.exhaust_planets(state, "p1", ["thewatchtower"])
    assert state.players["p1"].exhausted_planets == ["thewatchtower"]
    assert planet_stats.resources_of(state, registry, "thewatchtower") == 1
    # The status phase and the agenda phase both ready every planet card this way.
    exhaust.ready_all_planets(state, "p1")
    assert state.players["p1"].exhausted_planets == []


# =================================================================================== production


@ruling("R_production/rules-reference/1")
def test_a_production_value_is_the_maximum_number_of_units(
    registry: StaticDataRegistry,
) -> None:
    state = _state_with_dock_on_jord()
    producers = production.producers(state, registry, "p1", "000")
    assert len(producers) == 1 and producers[0].per_unit == 6  # 4 planet resources + "+2"
    assert production.production_limit(state, prod_grid(), registry, "p1") == 6


@ruling("R_production/rules-reference/1.1")
def test_production_values_of_units_in_the_system_add_up(
    registry: StaticDataRegistry,
) -> None:
    state = _state_with_dock_on_jord()
    state.systems["000"].planet_owners["a"] = "p1"
    state.systems["000"].planet_units["a"] = {"p1": {"spacedock": 1}}
    producers = {p.zone: p.value for p in production.producers(state, registry, "p1", "000")}
    assert producers == {"jord": 6, "a": 2}
    assert production.production_limit(state, prod_grid(), registry, "p1") == 8


@ruling("R_production/rules-reference/1.2", "R_production/rules-reference/1.3")
def test_each_fighter_and_infantry_counts_toward_the_limit(
    registry: StaticDataRegistry,
) -> None:
    state = _state_with_dock_on_jord(trade_goods=100)
    grid = prod_grid()
    with pytest.raises(ValueError, match="Production limit exceeded"):
        production.validate_production(
            state, grid, registry, "p1", [production.ProductionOrder("infantry", 7, "jord")]
        )
    production.validate_production(
        state, grid, registry, "p1", [production.ProductionOrder("infantry", 6, "jord")]
    )
    # One infantry may be produced instead of two - paid as a full pair.
    one = production.order_cost(state, registry, "p1", [production.ProductionOrder("infantry", 1)])
    two = production.order_cost(state, registry, "p1", [production.ProductionOrder("infantry", 2)])
    assert one == two == 1


@ruling("R_production/rules-reference/1.4")
def test_an_arborec_space_dock_cannot_produce_infantry(
    registry: StaticDataRegistry,
) -> None:
    state = _state_with_dock_on_jord(trade_goods=100)
    state.players["p1"].faction = "arborec"
    state.systems["000"].planet_units["jord"]["p1"]["infantry"] = 2
    producers = {p.base_type: p for p in production.producers(state, registry, "p1", "000")}
    assert producers["spacedock"].forbids == ("infantry",)
    grid = prod_grid()
    # 3 infantry fit in the combined 6+2, but only the two Letani Warriors can make them.
    with pytest.raises(ValueError, match="cannot produce them"):
        production.validate_production(
            state, grid, registry, "p1", [production.ProductionOrder("infantry", 3, "jord")]
        )
    production.validate_production(
        state, grid, registry, "p1", [production.ProductionOrder("infantry", 2, "jord")]
    )


@ruling("R_production/rules-reference/2")
def test_produced_ships_are_placed_in_the_active_system(
    registry: StaticDataRegistry,
) -> None:
    state = _state_with_dock_on_jord(trade_goods=10)
    done = production.produce(
        state, prod_grid(), registry, "p1", [production.ProductionOrder("cruiser", 1)]
    )
    assert done.systems["000"].space_units["p1"]["cruiser"] == 1
    assert done.systems["000"].planet_units["jord"]["p1"] == {"spacedock": 1}


@ruling("R_production/rules-reference/3", "R_production/notes/2.1")
def test_ground_forces_go_where_the_producing_unit_stands(
    registry: StaticDataRegistry,
) -> None:
    state = _state_with_dock_on_jord(trade_goods=10)
    done = production.produce(
        state,
        prod_grid(),
        registry,
        "p1",
        [production.ProductionOrder("infantry", 2, "jord")],
    )
    assert done.systems["000"].planet_units["jord"]["p1"] == {"spacedock": 1, "infantry": 2}
    # A planet without a producing unit cannot receive them.
    state.systems["000"].planet_owners["a"] = "p1"
    with pytest.raises(ValueError, match="needs a planet with your producing unit"):
        production.produce(
            state,
            prod_grid(),
            registry,
            "p1",
            [production.ProductionOrder("infantry", 1, "a")],
        )


@ruling("R_production/rules-reference/4")
def test_a_unit_producing_in_space_places_ground_forces_on_my_planets(
    registry: StaticDataRegistry,
) -> None:
    state = _space_producer_state()
    assert production.allowed_ground_zones(state, registry, "p1", "000") == ["a", "space"]
    on_planet = production.produce(
        state, prod_grid(), registry, "p1", [production.ProductionOrder("infantry", 1, "a")]
    )
    assert on_planet.systems["000"].planet_units["a"]["p1"] == {"infantry": 1}
    in_space = production.produce(
        state, prod_grid(), registry, "p1", [production.ProductionOrder("infantry", 1, "space")]
    )
    assert in_space.systems["000"].space_units["p1"] == {"flagship": 1, "infantry": 1}


@ruling("R_production/notes/1")
def test_production_counts_units_not_their_cost(registry: StaticDataRegistry) -> None:
    state = _state_with_dock_on_jord(trade_goods=100)
    orders = [production.ProductionOrder("dreadnought", 6)]
    assert production.order_cost(state, registry, "p1", orders) == 24
    production.validate_production(state, prod_grid(), registry, "p1", orders)  # six units fit


@ruling("R_production/notes/2")
def test_placement_is_not_limited_by_a_single_producers_value(
    registry: StaticDataRegistry,
) -> None:
    state = _state_with_dock_on_jord(trade_goods=100)
    state.systems["000"].planet_owners["a"] = "p1"
    state.systems["000"].planet_units["a"] = {"p1": {"spacedock": 1}}
    assert production.production_limit(state, prod_grid(), registry, "p1") == 8
    done = production.produce(
        state, prod_grid(), registry, "p1", [production.ProductionOrder("infantry", 7, "a")]
    )
    assert done.systems["000"].planet_units["a"]["p1"] == {"spacedock": 1, "infantry": 7}


@ruling("R_production/notes/3", "R_units/notes/3", "R_producing_units/notes/3")
def test_faction_variations_do_not_block_producing_a_type(
    registry: StaticDataRegistry,
) -> None:
    state = _state_with_dock_on_jord(trade_goods=100)
    state.players["p1"].faction = "naalu"
    state.players["p1"].technologies = ["hcf2"]
    fighter = resolve_unit_variant(registry, "naalu", ["hcf2"], "fighter")
    assert fighter is not None and fighter.name == "Hybrid Crystal Fighter II"
    done = production.produce(
        state, prod_grid(), registry, "p1", [production.ProductionOrder("fighter", 2)]
    )
    assert done.systems["000"].space_units["p1"]["fighter"] == 2


@ruling("R_production/notes/4.1", "R_producing_units/rules-reference/4.1.1")
def test_coexisting_units_produce_ground_forces_but_not_ships(
    registry: StaticDataRegistry,
) -> None:
    state = GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        active_system="000",
        tactical_step=TacticalStep.PRODUCTION,
        players={
            "p1": PlayerState(player_id="p1", color="red", faction="sol", trade_goods=100),
            "p2": PlayerState(player_id="p2", color="blue", faction="sol", trade_goods=100),
        },
        systems={
            "000": SystemState(
                position="000",
                system_id="18",
                planet_owners={"jord": "p1"},
                planet_units={"jord": {"p2": {"spacedock": 1, "infantry": 1}}},
            )
        },
        rng_seed=1,
    )
    producers = production.producers(state, registry, "p2", "000")
    assert len(producers) == 1 and "fighter" in producers[0].forbids
    with pytest.raises(ValueError, match="cannot produce them"):
        production.produce(
            state, prod_grid(), registry, "p2", [production.ProductionOrder("fighter", 2)]
        )
    done = production.produce(
        state, prod_grid(), registry, "p2", [production.ProductionOrder("infantry", 1, "jord")]
    )
    assert done.systems["000"].planet_units["jord"]["p2"] == {"spacedock": 1, "infantry": 2}


@ruling("R_production/notes/5")
def test_ground_forces_produced_after_the_invasion_cannot_land(
    registry: StaticDataRegistry,
) -> None:
    state = _state_with_dock_on_jord(trade_goods=10)
    assert state.tactical_step is TacticalStep.PRODUCTION  # the Invasion step is already resolved
    with pytest.raises(ValueError, match="Invasion starts in the INVASION step"):
        invasion.begin_invasion(state, prod_grid(), registry)


# =============================================================================== producing units


@ruling(
    "R_producing_units/rules-reference/1",
    "R_producing_units/rules-reference/1.1",
    "R_producing_units/rules-reference/1.2",
    "R_producing_units/notes/1",
)
def test_the_cost_of_a_unit_is_paid_from_resources(registry: StaticDataRegistry) -> None:
    state = _state_with_dock_on_jord(trade_goods=3)
    cruiser = resolve_unit_variant(registry, "sol", [], "cruiser")
    assert cruiser is not None and cruiser.cost == 2
    orders = [production.ProductionOrder("cruiser", 1)]
    assert production.order_cost(state, registry, "p1", orders) == 2
    done = production.produce(state, prod_grid(), registry, "p1", orders)
    assert "jord" in done.players["p1"].exhausted_planets
    # 2 resources were spent on a 4-resource planet: the excess is lost.
    assert done.players["p1"].trade_goods == 3
    # Another player's planets cannot pay.
    poor = GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        active_system="000",
        tactical_step=TacticalStep.PRODUCTION,
        players={
            "p1": PlayerState(player_id="p1", color="red", faction="sol"),
            "p2": PlayerState(player_id="p2", color="blue"),
        },
        systems={
            "000": SystemState(
                position="000",
                system_id="18",
                planet_owners={"jord": "p2", "a": "p1"},
                planet_units={"a": {"p1": {"spacedock": 1}}},
            )
        },
        rng_seed=1,
    )
    assert production.available_budget(poor, registry, "p1") == 0
    with pytest.raises(ValueError, match="Not enough resources"):
        production.validate_production(
            poor, prod_grid(), registry, "p1", [production.ProductionOrder("fighter", 2)]
        )


@ruling("R_producing_units/rules-reference/1.3")
def test_the_costs_of_all_units_are_added_up(registry: StaticDataRegistry) -> None:
    state = _state_with_dock_on_jord(trade_goods=0)  # Jord alone pays 4
    orders = [production.ProductionOrder("cruiser", 2)]
    assert production.order_cost(state, registry, "p1", orders) == 4
    done = production.produce(state, prod_grid(), registry, "p1", orders)
    assert done.systems["000"].space_units["p1"]["cruiser"] == 2
    assert done.players["p1"].exhausted_planets == ["jord"]
    assert done.players["p1"].trade_goods == 0


@ruling(
    "R_producing_units/rules-reference/2",
    "R_producing_units/rules-reference/2.1",
    "R_producing_units/rules-reference/2.2",
    "R_producing_units/notes/2",
)
def test_two_units_are_produced_for_one_cost(registry: StaticDataRegistry) -> None:
    state = _state_with_dock_on_jord(trade_goods=0)
    pair = [production.ProductionOrder("infantry", 2, "jord")]
    assert production.order_cost(state, registry, "p1", pair) == 1
    done = production.produce(state, prod_grid(), registry, "p1", pair)
    assert done.systems["000"].planet_units["jord"]["p1"] == {"spacedock": 1, "infantry": 2}
    # One infantry only - still the full cost of the pair.
    single = production.produce(
        state,
        prod_grid(),
        registry,
        "p1",
        [production.ProductionOrder("infantry", 1, "jord")],
    )
    assert single.systems["000"].planet_units["jord"]["p1"] == {"spacedock": 1, "infantry": 1}
    assert single.players["p1"].exhausted_planets == ["jord"]
    # A fighter and an infantry are two separate pairs: two resources.
    mixed = [
        production.ProductionOrder("fighter", 1),
        production.ProductionOrder("infantry", 1, "jord"),
    ]
    assert production.order_cost(state, registry, "p1", mixed) == 2


@ruling("R_producing_units/rules-reference/3")
def test_production_uses_the_production_placement_rules(
    registry: StaticDataRegistry,
) -> None:
    state = _state_with_dock_on_jord(trade_goods=10)
    done = production.produce(
        state,
        prod_grid(),
        registry,
        "p1",
        [
            production.ProductionOrder("cruiser", 1),
            production.ProductionOrder("infantry", 1, "jord"),
        ],
    )
    assert done.systems["000"].space_units["p1"]["cruiser"] == 1
    assert done.systems["000"].planet_units["jord"]["p1"]["infantry"] == 1


@ruling("R_producing_units/rules-reference/4", "R_producing_units/rules-reference/4.2")
def test_an_ability_outside_the_tactical_action_states_its_placement(
    registry: StaticDataRegistry,
) -> None:
    state, planet = _ie_state(registry)
    assert state.production_grant is not None  # Integrated Economy: place where the card says
    on_planet = production.produce(
        state, HexGrid(), registry, "p1", [production.ProductionOrder("infantry", 2, planet)]
    )
    assert on_planet.systems["101"].planet_units[planet]["p1"] == {"infantry": 2}
    in_space = production.produce(
        state, HexGrid(), registry, "p1", [production.ProductionOrder("cruiser", 1)]
    )
    assert in_space.systems["101"].space_units["p1"]["cruiser"] == 1


@ruling("R_producing_units/rules-reference/4.1")
def test_a_planet_you_do_not_control_cannot_receive_units(
    registry: StaticDataRegistry,
) -> None:
    state = _space_producer_state()
    with pytest.raises(ValueError, match="needs a planet with your producing unit"):
        production.produce(
            state, prod_grid(), registry, "p1", [production.ProductionOrder("infantry", 1, "b")]
        )


@ruling("R_producing_units/rules-reference/5")
def test_production_is_limited_by_the_reinforcements(
    registry: StaticDataRegistry,
) -> None:
    state = _state_with_dock_on_jord(trade_goods=100)
    state.systems["000"].space_units["p1"] = {"flagship": 1}
    assert production.reinforcements_left(state, "p1", "flagship") == 0
    with pytest.raises(ValueError, match="Not enough flagship in reinforcements"):
        production.produce(
            state, prod_grid(), registry, "p1", [production.ProductionOrder("flagship", 1)]
        )


@ruling("R_producing_units/rules-reference/5.1", "R_producing_units/notes/4")
def test_units_may_be_taken_from_the_board_when_the_reinforcements_are_empty(
    registry: StaticDataRegistry,
) -> None:
    state = GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        active_system="000",
        tactical_step=TacticalStep.PRODUCTION,
        players={"p1": PlayerState(player_id="p1", color="red", faction="sol", trade_goods=100)},
        systems={
            "000": SystemState(
                position="000",
                system_id="18",
                planet_owners={"jord": "p1"},
                planet_units={"jord": {"p1": {"spacedock": 1}}},
            ),
            "101": SystemState(
                position="101",
                system_id="20",
                planet_units={"x": {"p1": {"cruiser": 8}}},
            ),
        },
        rng_seed=1,
    )
    assert production.reinforcements_left(state, "p1", "cruiser") == 0
    with pytest.raises(ValueError, match="Not enough cruiser in reinforcements"):
        production.produce(
            state, prod_grid(), registry, "p1", [production.ProductionOrder("cruiser", 1)]
        )
    damage.set_damaged(state.systems["101"], "x", "p1", "cruiser", 1)
    done = production.produce(
        state,
        prod_grid(),
        registry,
        "p1",
        [production.ProductionOrder("cruiser", 1, sources=("101|x",))],
    )
    assert done.systems["000"].space_units["p1"] == {"cruiser": 1}
    assert done.systems["101"].planet_units["x"]["p1"]["cruiser"] == 7
    # The unit taken from the board is placed undamaged.
    assert damage.damaged_count(done.systems["000"], "space", "p1", "cruiser") == 0


@ruling("R_producing_units/rules-reference/5.2")
def test_fighters_and_infantry_use_tokens_instead_of_plastic(
    registry: StaticDataRegistry,
) -> None:
    state = _state_with_dock_on_jord()
    assert production.reinforcements_left(state, "p1", "fighter") is None
    assert production.reinforcements_left(state, "p1", "infantry") is None


@ruling("R_producing_units/rules-reference/6", "R_producing_units/rules-reference/6.1")
def test_ships_cannot_be_produced_where_enemy_ships_stand(
    registry: StaticDataRegistry,
) -> None:
    state = _state_with_dock_on_jord(trade_goods=100)
    state.systems["000"].space_units["p2"] = {"destroyer": 1}
    state.players["p2"] = PlayerState(player_id="p2", color="blue")
    with pytest.raises(ValueError, match="blockade"):
        production.validate_production(
            state, prod_grid(), registry, "p1", [production.ProductionOrder("destroyer", 1)]
        )
    # Ground forces can still be produced.
    production.validate_production(
        state, prod_grid(), registry, "p1", [production.ProductionOrder("infantry", 2, "jord")]
    )


@ruling("R_producing_units/notes/1.1")
def test_units_placed_by_an_effect_are_free_and_not_produced(
    registry: StaticDataRegistry,
) -> None:
    from src.core import unit_ops

    state = _state_with_dock_on_jord(trade_goods=5)
    unit_ops.place_units(state, state.systems["000"], "space", "p1", "fighter", 2)
    assert state.systems["000"].space_units["p1"]["fighter"] == 2
    assert state.players["p1"].trade_goods == 5  # nothing was paid
    assert state.production_used == 0  # ... and no PRODUCTION was used
