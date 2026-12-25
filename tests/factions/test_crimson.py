"""The Crimson Rebellion - every faction component (RULES.md 62.28) and rulings F_rebellion.

Scenarios through the real API: ``test_flows_crimson.py``.
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import pytest

from src.core import (
    active_effects,
    battle,
    battle_units,
    board_graph,
    breaches,
    elimination,
    faction_components,
    faction_tokens,
    fleet_pool,
    invasion,
    invasion_common,
    leaders,
    limits,
    movement,
    movement_paths,
    neighbors,
    production,
    promissory_play,
    retreat,
    rules_hooks,
    save_migrations,
    space_cannon,
    system_swap,
    tile_swap,
    triggers,
    turn_flow,
    unit_abilities,
    unit_ops,
)
from src.core.game_events import Duration, GameEvent, Moment
from src.core.game_state import (
    ActiveCombat,
    CombatStep,
    EliminatedPlayer,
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
from src.core.hooks.factions import bastion, crimson, ghost
from src.core.neutral import NEUTRAL_PLAYER_ID
from src.core.production import ProductionOrder
from src.core.registry import StaticDataRegistry
from src.core.state_grid import grid_from_state
from src.core.unit_ops import UnitCause
from tests.factions.completeness import missing_components
from tests.rulings import ruling

# Lodor 26 (alpha), Vefut II 20, Tar'mann 22, The Sorrow 94 (epsilon), Jord 01 (p2 home), Quann 25
# (beta), alpha wormhole 39 (far from Lodor), Wellon 19 (3 away), Ahk Creuxx 118 off-board.
MECATOL, LODOR, VEFUT, TARMANN, SORROW, JORD = "000", "101", "102", "103", "104", "105"
QUANN, ALPHA, FAR, HOME = "204", "207", "309", "tr"
CREUXX = "ahkcreuxx"
SUPPLY = breaches.SUPPLY


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    reg = StaticDataRegistry()
    rules_hooks.bind_registry(reg)
    return reg


@pytest.fixture(autouse=True)
def _bound(registry: StaticDataRegistry) -> Iterator[None]:
    rules_hooks.bind_registry(registry)
    previous = board_graph.grid_provider()
    board_graph.bind_grid_provider(None)
    yield
    board_graph.bind_grid_provider(previous)


def _grid(state: GameState, registry: StaticDataRegistry) -> HexGrid:
    """The map with the off-board home (as the API builds it)."""
    grid = grid_from_state(state, registry)
    grid.place_system(HOME, "118", wormholes=["EPSILON"], hex_override=Hex(9, -9, 0))
    grid.build_edges()
    return grid


def _state(other: str = "sol") -> GameState:
    """p1 = Crimson Rebellion (active; dock on Ahk Creuxx), p2 = rival on Jord."""
    p1 = PlayerState(player_id="p1", color="red", faction="crimson", home_position=SORROW,
                     controlled_planets=[CREUXX], strategy_cards=[4])
    p2 = PlayerState(player_id="p2", color="blue", faction=other, home_position=JORD,
                     controlled_planets=["jord"], strategy_cards=[2])
    tiles = {
        MECATOL: "18", LODOR: "26", VEFUT: "20", TARMANN: "22", SORROW: "94", JORD: "01",
        QUANN: "25", ALPHA: "39", FAR: "19", HOME: "118",
    }
    systems = {p: SystemState(position=p, system_id=tile) for p, tile in tiles.items()}
    systems[HOME].planet_owners = {CREUXX: "p1"}
    systems[HOME].planet_units = {CREUXX: {"p1": {"spacedock": 1, "infantry": 2}}}
    systems[JORD].planet_owners = {"jord": "p2"}
    systems[JORD].planet_units = {"jord": {"p2": {"infantry": 2}}}
    state = GameState(
        phase=Phase.ACTION, active_player_id="p1", speaker_id="p1", seating_order=["p1", "p2"],
        players={"p1": p1, "p2": p2}, systems=systems, round_number=2,
    )
    for player in state.players.values():
        player.cc_reinf = 8
        player.commodity_value = 3
    state.rng_seed = 7
    return state


def _ships(state: GameState, position: str, pid: str, **units: int) -> None:
    state.systems[position].space_units[pid] = dict(units)


def _active(state: GameState, position: str, n: int = 1) -> None:
    state.systems[position].breaches_active = n


def _eliminate_rebellion(state: GameState) -> None:
    del state.players["p1"]
    state.seating_order = ["p2"]
    state.active_player_id = "p2"
    state.eliminated_players.append(EliminatedPlayer(
        player_id="p1", faction="crimson", home_position=SORROW,
    ))


def _offers(state: GameState, pid: str, label: str) -> list[Any]:
    return [o for o in triggers.offers_for(state, pid) if label in o.label]


def _inputs(state: GameState, offer: Any) -> list[dict[str, Any]]:
    hook = rules_hooks.hook_by_seq(offer.hook_seq)
    assert hook is not None and hook.inputs is not None
    return list(hook.inputs(state, rules_hooks.bound_registry(), offer.player_id, offer.ctx))


def _accept(state: GameState, pid: str, label: str, params: dict[str, Any] | None = None
            ) -> GameState:
    return triggers.accept_offer(state, pid, _offers(state, pid, label)[0].id, params)


def _combat_end(state: GameState, position: str = VEFUT, attacker: str = "p1",
                defender: str = "p2", kind: str = "space", planet: str = "") -> GameState:
    work = state.clone()
    triggers.fire(work, GameEvent.COMBAT, Moment.END, ctx={
        "kind": kind, "position": position, "planet": planet, "attacker": attacker,
        "defender": defender, "winner": attacker,
    })
    return work


def _options(inputs: list[dict[str, Any]], key: str) -> list[Any]:
    return [o["value"] for item in inputs if item["key"] == key for o in item["options"]]


def test_crimson_has_every_component(registry: StaticDataRegistry) -> None:
    assert missing_components(registry, "crimson") == []


# ================================================================================ Sundered


@ruling("abilities:sundered#1", "F_rebellion/sundered/1")
def test_sundered_only_stops_movement(registry: StaticDataRegistry) -> None:
    state = _state()
    grid = _grid(state, registry)
    blocked = movement_paths.wormhole_link_blocked
    assert blocked(grid, state, "p1", LODOR, ALPHA)  # alpha
    assert not blocked(grid, state, "p2", LODOR, ALPHA)  # only the Rebellion's ships
    assert not blocked(grid, state, "p1", SORROW, HOME)  # epsilon
    assert HOME in movement_paths._neighbors_for_move(grid, state, SORROW, "p1")
    # Every other purpose: adjacency, neighbors, Space Cannon.
    assert board_graph.are_adjacent_for_player(state, grid, "p1", LODOR, ALPHA)
    _ships(state, LODOR, "p1", cruiser=1)
    _ships(state, ALPHA, "p2", cruiser=1)
    assert "p2" in neighbors.neighbors_of("p1", state, grid)


def test_sundered_stops_retreats_too(registry: StaticDataRegistry) -> None:
    state = _state()
    grid = _grid(state, registry)
    _ships(state, LODOR, "p1", cruiser=1)
    _ships(state, ALPHA, "p1", cruiser=1)
    _ships(state, LODOR, "p2", cruiser=1)
    state.active_system = LODOR
    assert ALPHA not in retreat.retreat_destinations(state, grid, LODOR, "p1")
    _ships(state, ALPHA, "p2", cruiser=1)
    state.systems[ALPHA].space_units.pop("p1")
    assert ALPHA in retreat.retreat_destinations(state, grid, LODOR, "p2")


def test_a_shared_edge_is_never_only_a_wormhole(registry: StaticDataRegistry) -> None:
    """Two touching systems with the same wormhole stay passable (also under the law)."""
    state = _state()
    state.systems[VEFUT].wormhole_tokens = ["ALPHA"]  # VEFUT touches LODOR (alpha)
    grid = _grid(state, registry)
    assert grid.link_kind(LODOR, VEFUT) == "wormhole"
    assert grid.linked_without_wormhole(LODOR, VEFUT)
    assert not movement_paths.wormhole_link_blocked(grid, state, "p1", LODOR, VEFUT)
    state.decks.agenda_laws["travel_ban"] = "for"
    assert not movement_paths.wormhole_link_blocked(grid, state, "p2", LODOR, VEFUT)
    assert movement_paths.wormhole_link_blocked(grid, state, "p2", LODOR, ALPHA)


@ruling("F_rebellion/sundered/2")
def test_creuss_tokens_do_not_help_their_ships(registry: StaticDataRegistry) -> None:
    state = _state("ghost")
    faction_tokens.place(state, "p2", "creussbeta", FAR, "space")
    grid = _grid(state, registry)
    assert grid.are_adjacent(FAR, QUANN)
    assert movement_paths.wormhole_link_blocked(grid, state, "p1", FAR, QUANN)
    # The note itself can be played by the Rebellion (nothing in it looks at Sundered).
    assert rules_hooks.effect_for("promissory_notes:iff") is not None


@ruling("F_rebellion/sundered/3")
def test_taivra_and_lost_star_chart_work(registry: StaticDataRegistry) -> None:
    state = _state("ghost")
    grid = _grid(state, registry)
    board_graph.bind_grid_provider(lambda: grid)
    assert ALPHA not in movement_paths._neighbors_for_move(grid, state, LODOR, "p1")
    active_effects.add_effect(state, ghost.TAIVRA_LINK, Duration.TACTICAL_ACTION,
                              data={"position": LODOR, "by": "p2"})
    assert ALPHA in movement_paths._neighbors_for_move(grid, state, LODOR, "p1")
    state.active_effects = []
    assert QUANN not in movement_paths._neighbors_for_move(grid, state, ALPHA, "p1")
    active_effects.add_effect(state, "action_cards:lost_star", Duration.TACTICAL_ACTION,
                              owner="p1")
    assert rules_hooks.permits(
        rules_hooks.POINT_MOVEMENT_ALPHA_BETA_ADJACENT, state, "p1"
    )
    assert QUANN in movement_paths._neighbors_for_move(grid, state, ALPHA, "p1")


@ruling("F_rebellion/sundered/4")
def test_wormhole_reconstruction_links_can_be_crossed(registry: StaticDataRegistry) -> None:
    state = _state()
    state.decks.agenda_laws["wormhole_recon"] = "for"
    grid = _grid(state, registry)
    for target in (ALPHA, QUANN):  # alpha - alpha and alpha - beta
        assert not movement_paths.wormhole_link_blocked(grid, state, "p1", LODOR, target)
    # Not overridden: a gamma link still cannot be used.
    state.systems[FAR].wormhole_tokens = ["GAMMA"]
    state.systems[TARMANN].wormhole_tokens = ["GAMMA"]
    grid = _grid(state, registry)
    assert movement_paths.wormhole_link_blocked(grid, state, "p1", FAR, TARMANN)


@ruling("abilities:sundered#2", "F_rebellion/sundered/5")
def test_intruders_in_ahk_creuxx_are_destroyed_at_once(registry: StaticDataRegistry) -> None:
    state = _state()
    home = state.systems[HOME]
    _ships(state, JORD, "p2", carrier=1, infantry=2)
    for base_type, n in (("carrier", 1), ("infantry", 2)):  # moved
        unit_ops.transfer_units(state, state.systems[JORD], "space", home, "space", "p2",
                                base_type, n)
    assert "p2" not in home.space_units
    unit_ops.place_units(state, home, CREUXX, "p2", "infantry", 3)  # placed
    assert not home.planet_units[CREUXX].get("p2")
    assert home.planet_owners[CREUXX] == "p1"  # destroyed before anybody gains control
    # Neutral units are another player's; the Rebellion's own units stay.
    unit_ops.place_units(state, home, "space", NEUTRAL_PLAYER_ID, "cruiser", 1)
    assert NEUTRAL_PLAYER_ID not in home.space_units
    unit_ops.place_units(state, home, "space", "p1", "cruiser", 1)
    assert home.space_units["p1"] == {"cruiser": 1}
    # The sweep after every step is the safety net; elsewhere nothing happens.
    home.space_units["p2"] = {"fighter": 2}
    _ships(state, VEFUT, "p2", cruiser=1)
    unit_ops.sweep_intruders(state)
    assert "p2" not in home.space_units
    assert state.systems[VEFUT].space_units["p2"] == {"cruiser": 1}


@ruling("F_rebellion/the-sorrow/1")
def test_home_destroys_units_after_elimination(registry: StaticDataRegistry) -> None:
    state = _state()
    _eliminate_rebellion(state)
    home = state.systems[HOME]
    unit_ops.place_units(state, home, "space", "p2", "cruiser", 1)
    assert "p2" not in home.space_units
    # Without the Rebellion (a minor faction's tile, C_events) nothing is destroyed.
    state.eliminated_players = []
    unit_ops.place_units(state, home, "space", "p2", "cruiser", 1)
    assert home.space_units["p2"] == {"cruiser": 1}


# =============================================================================== Incursion


@ruling("abilities:incursion#2", "F_rebellion/incursion/1")
def test_active_breaches_link_systems_for_everyone(registry: StaticDataRegistry) -> None:
    state = _state("ghost")
    _active(state, FAR)
    state.systems[LODOR].breaches_inactive = 1
    assert not _grid(state, registry).are_adjacent(FAR, LODOR)
    state.systems[LODOR].breaches_inactive, state.systems[LODOR].breaches_active = 0, 1
    grid = _grid(state, registry)
    assert grid.link_kind(FAR, LODOR) == "breach"
    for pid in ("p1", "p2"):
        assert FAR in movement_paths._neighbors_for_move(grid, state, LODOR, pid)
    # Not wormholes: no wormhole in the system, no law and no Sundered touches the link.
    assert board_graph.wormholes_at(state, registry, FAR) == set()
    state.decks.agenda_laws["travel_ban"] = "for"
    assert not movement_paths.wormhole_link_blocked(grid, state, "p1", LODOR, FAR)
    # A removed breach unlinks them again.
    breaches.remove(state, FAR, breaches.ACTIVE)
    grid.sync_breaches(set(breaches.positions(state, breaches.ACTIVE)))
    assert not grid.are_adjacent(FAR, LODOR)


def _activate(state: GameState, position: str, pid: str = "p1") -> GameState:
    work = state.clone()
    triggers.fire(work, GameEvent.SYSTEM_ACTIVATED, Moment.AFTER, subject=pid,
                  ctx={"player": pid, "position": position})
    return work


@ruling("abilities:incursion#1")
def test_incursion_flips_the_breach_of_the_activated_system(registry: StaticDataRegistry) -> None:
    state = _state()
    assert not _offers(_activate(state, VEFUT), "p1", "Incursion")
    state.systems[VEFUT].breaches_inactive = 1
    assert not _offers(_activate(state, VEFUT, "p2"), "p1", "Incursion")  # "you activate"
    # One breach: the form still asks ("may"), with that single chip.
    work = _activate(state, VEFUT)
    offer = _offers(work, "p1", "Incursion")[0]
    inputs = _inputs(work, offer)
    assert inputs[0]["kind"] == "choice" and inputs[0]["always"]
    assert _options(inputs, "breaches") == ["inactive:0"]
    after = _accept(work, "p1", "Incursion", {"breaches": "inactive:0"})
    assert breaches.has_active(after, VEFUT)
    back = _accept(_activate(after, VEFUT), "p1", "Incursion", {"breaches": "active:0"})
    assert not breaches.has_active(back, VEFUT)
    # Several breaches: ONE pick ("that breach"); the ones not picked stay as they were.
    state.systems[VEFUT].breaches_active, state.systems[VEFUT].breaches_inactive = 1, 2
    work = _activate(state, VEFUT)
    offer = _offers(work, "p1", "Incursion")[0]
    inputs = _inputs(work, offer)
    assert inputs[0]["kind"] == "choice"
    assert _options(inputs, "breaches") == ["active:0", "inactive:0", "inactive:1"]
    mixed = _accept(work, "p1", "Incursion", {"breaches": "active:0"})
    system = mixed.systems[VEFUT]
    assert (system.breaches_active, system.breaches_inactive) == (0, 3)
    # One breach per activation: a payload naming two breaches is rejected by the effect...
    two = {"position": VEFUT, "params": {"breaches": ["active:0", "inactive:0"]}}
    with pytest.raises(ValueError, match="one breach"):
        crimson.incursion_flip(state.clone(), "p1", two)
    # ... and cannot come out of the form at all.
    with pytest.raises(ValueError):
        _accept(_activate(state, VEFUT), "p1", "Incursion",
                {"breaches": ["active:0", "inactive:0"]})


def _status_end(state: GameState) -> GameState:
    work = state.clone()
    work.phase = Phase.STATUS
    triggers.fire(work, GameEvent.PHASE, Moment.END, ctx={"phase": "status"})
    return work


@ruling("abilities:incursion#3", "F_rebellion/incursion/2")
def test_any_player_with_ships_may_remove_any_or_all(registry: StaticDataRegistry) -> None:
    state = _state()
    _active(state, VEFUT, 2)
    state.systems[TARMANN].breaches_inactive = 1
    _ships(state, VEFUT, "p2", fighter=1)
    _ships(state, TARMANN, "p2", cruiser=1)
    work = _status_end(state)
    assert not _offers(work, "p1", "Remove an active breach")  # no ships there
    offer = _offers(work, "p2", "Remove an active breach")[0]
    assert _options(_inputs(work, offer), "system") == [VEFUT]  # inactive ones cannot go
    work = _accept(work, "p2", "Remove an active breach", {"system": VEFUT})
    assert breaches.count(work.systems[VEFUT], breaches.ACTIVE) == 1
    work = _accept(work, "p2", "Remove an active breach", {"system": VEFUT})  # ... or all
    assert breaches.total(work.systems[VEFUT]) == 0
    assert not _offers(work, "p2", "Remove an active breach")
    assert breaches.supply_left(work) == SUPPLY - 1
    # Ground forces are not ships.
    state.systems[VEFUT].space_units = {"p2": {"infantry": 1}}
    assert not _offers(_status_end(state), "p2", "Remove an active breach")


@ruling("F_rebellion/incursion/3", "F_rebellion/incursion/3.1")
def test_empty_supply_takes_an_inactive_breach_only(registry: StaticDataRegistry) -> None:
    state = _state()
    _active(state, FAR, SUPPLY - 1)
    state.systems[LODOR].breaches_inactive = 1
    assert breaches.supply_left(state) == 0 and breaches.can_place(state)
    with pytest.raises(ValueError, match="No breach tokens are left"):
        breaches.place(state, VEFUT, breaches.ACTIVE)
    with pytest.raises(ValueError, match="No breach tokens are left"):
        breaches.place(state, VEFUT, breaches.ACTIVE, FAR)  # an active one stays
    assert _options(crimson.source_input(state), "source") == [LODOR]
    breaches.place(state, VEFUT, breaches.ACTIVE, LODOR)
    assert breaches.total(state.systems[LODOR]) == 0 and breaches.has_active(state, VEFUT)
    assert breaches.on_board(state) == SUPPLY
    assert not breaches.can_place(state)  # only active ones are left


@ruling("F_rebellion/incursion/4")
def test_breaches_outlive_the_rebellion(registry: StaticDataRegistry) -> None:
    state = _state()
    _active(state, FAR)
    _active(state, LODOR)
    _ships(state, FAR, "p2", cruiser=1)
    _eliminate_rebellion(state)
    assert _grid(state, registry).are_adjacent(FAR, LODOR)
    assert breaches.tokens_owned(state) == 0 and not breaches.can_place(state)
    work = _accept(_status_end(state), "p2", "Remove an active breach", {"system": FAR})
    assert not breaches.has_active(work, FAR)


def test_breaches_follow_or_leave_with_the_tile(registry: StaticDataRegistry) -> None:
    state = _state()
    _active(state, VEFUT)
    system_swap.swap_systems(state, VEFUT, TARMANN)
    assert breaches.has_active(state, TARMANN) and not breaches.has_active(state, VEFUT)
    tile_swap.replace_tile(state, registry, TARMANN, "43")
    assert breaches.on_board(state) == 0


# ======================================================================= The Sorrow / setup


@ruling("abilities:sorrow#1", "abilities:sorrow#2", "abilities:sorrow#3")
def test_the_sorrow_setup(registry: StaticDataRegistry) -> None:
    state = _state()
    triggers.fire(state, GameEvent.SETUP, Moment.WHEN)
    assert breaches.positions(state, breaches.INACTIVE) == [SORROW]
    assert breaches.positions(state, breaches.ACTIVE) == []
    assert not board_graph.is_home_system(state, registry, SORROW)
    assert board_graph.home_positions_by_player(state, registry)["p1"] == [HOME]
    assert registry.factions["crimson"].home_system == "94"
    assert crimson.HOME_TILE == "118"


@ruling("R_breakthroughs/notes/4")
def test_starting_breakthrough_with_the_fracture_roll(registry: StaticDataRegistry) -> None:
    state = _state()
    grid = _grid(state, registry)
    board_graph.bind_grid_provider(lambda: grid)
    triggers.fire(state, GameEvent.SETUP, Moment.DURING)
    assert state.players["p1"].breakthrough_unlocked
    assert not state.players["p2"].breakthrough_unlocked
    assert state.fracture.last_roll is not None
    assert state.fracture.last_roll["playerId"] == "p1"
    # A roll of 1 or 10 puts The Fracture into play during setup.
    entered = False
    for seed in range(60):
        again = _state()
        again.rng_seed = seed
        triggers.fire(again, GameEvent.SETUP, Moment.DURING)
        entered = entered or again.fracture.in_play
    assert entered


# ======================================================================= Subatomic Splicer


def _splicer(state: GameState) -> GameState:
    state.players["p1"].technologies.append("subatomic")
    state.players["p1"].trade_goods = 10
    _ships(state, VEFUT, "p1", cruiser=3, destroyer=1, fighter=2)
    return state


def _destroy(state: GameState, base_type: str, n: int = 1) -> None:
    unit_ops.remove_units(state, state.systems[VEFUT], "space", "p1", base_type, n,
                          UnitCause.DESTROYED)


@ruling("technologies:subatomic#1", "F_rebellion/subatomic-splicer/2")
def test_splicer_produces_the_same_type_and_is_paid(registry: StaticDataRegistry) -> None:
    state = _splicer(_state())
    _destroy(state, "cruiser")
    assert _offers(state, "p1", "Subatomic Splicer")
    state = _accept(state, "p1", "Subatomic Splicer")
    grant = state.production_grant
    assert grant is not None and grant.position == HOME and grant.ships_only
    assert grant.type_limits == {"cruiser": 1}
    grid = _grid(state, registry)
    with pytest.raises(ValueError):
        production.produce(state, grid, registry, "p1", [ProductionOrder("destroyer", 1)])
    after = production.produce(
        state, grid, registry, "p1", [ProductionOrder("cruiser", 1)],
        production.Spend((), 2),
    )
    assert after.systems[HOME].space_units["p1"] == {"cruiser": 1}
    assert after.players["p1"].trade_goods == 8  # cruiser: cost 2
    poor = state.clone()
    poor.players["p1"].trade_goods = 0
    poor.players["p1"].exhausted_planets = [CREUXX]
    with pytest.raises(ValueError, match="Not enough resources"):
        production.produce(poor, grid, registry, "p1", [ProductionOrder("cruiser", 1)])


def test_splicer_merges_with_a_limit_per_type(registry: StaticDataRegistry) -> None:
    state = _splicer(_state())
    _destroy(state, "cruiser", 2)
    _destroy(state, "destroyer")
    state = _accept(state, "p1", "Subatomic Splicer")
    state = _accept(state, "p1", "Subatomic Splicer")
    grant = state.production_grant
    assert grant is not None
    assert grant.type_limits == {"cruiser": 2, "destroyer": 1} and grant.units == 3
    with pytest.raises(ValueError, match="at most 1 destroyer"):
        production.produce(state, _grid(state, registry), registry, "p1",
                           [ProductionOrder("destroyer", 2)])
    # Another effect's production is never replaced.
    blocked = _splicer(_state())
    _destroy(blocked, "cruiser")
    blocked.production_grant = grant.model_copy(update={"source": "Salvage Operations"})
    with pytest.raises(ValueError, match="Another production is still open"):
        _accept(blocked, "p1", "Subatomic Splicer")


def test_splicer_not_offered_while_another_production_is_open(
    registry: StaticDataRegistry,
) -> None:
    """Regression: an offer that could only fail on acceptance is never made."""
    state = _splicer(_state())
    state.production_grant = ProductionGrant(
        player_id="p1", position=HOME, units=1, source="Salvage Operations",
    )
    _destroy(state, "cruiser")
    assert not _offers(state, "p1", "Subatomic Splicer")
    rival = _splicer(_state())
    rival.production_grant = ProductionGrant(
        player_id="p2", position=HOME, units=1, source=crimson.SPLICER_SOURCE,
    )
    _destroy(rival, "cruiser")
    assert not _offers(rival, "p1", "Subatomic Splicer")  # another player's Splicer production


@ruling("F_rebellion/subatomic-splicer/1")
def test_splicer_needs_a_free_home_with_a_dock(registry: StaticDataRegistry) -> None:
    blockaded = _splicer(_state())
    blockaded.systems[HOME].space_units["p2"] = {"cruiser": 1}
    _destroy(blockaded, "cruiser")
    assert not _offers(blockaded, "p1", "Subatomic Splicer")
    dockless = _splicer(_state())
    dockless.systems[HOME].planet_units[CREUXX]["p1"].pop("spacedock")
    _destroy(dockless, "cruiser")
    assert not _offers(dockless, "p1", "Subatomic Splicer")
    rival = _splicer(_state())
    _ships(rival, VEFUT, "p2", cruiser=1)
    unit_ops.remove_units(rival, rival.systems[VEFUT], "space", "p2", "cruiser", 1,
                          UnitCause.DESTROYED)
    assert not _offers(rival, "p1", "Subatomic Splicer")


# =============================================================================== Exile


@ruling("units:crimson_destroyer#1", "F_rebellion/exile/1", "F_rebellion/exile/2",
        "F_rebellion/exile/3")
def test_exile_one(registry: StaticDataRegistry) -> None:
    label = "Exile I: place"
    state = _state()
    assert not _offers(_combat_end(state), "p1", label)  # no destroyer on the board (exile/1)
    _ships(state, FAR, "p1", destroyer=1)
    assert not _offers(_combat_end(state), "p1", label)  # too far away
    state.systems[FAR].space_units = {}
    _ships(state, TARMANN, "p1", destroyer=2)  # adjacent to Vefut
    # Any player's combat, space and ground, also against neutral units (exile/2, 3).
    for kind, planet, attacker, defender in (
        ("space", "", "p1", "p2"), ("ground", "vefutii", "p2", NEUTRAL_PLAYER_ID),
    ):
        work = _combat_end(state, VEFUT, attacker, defender, kind, planet)
        work = _accept(work, "p1", label)
        assert work.systems[VEFUT].breaches_inactive == 1
        work = _accept(work, "p1", label)  # the second Exile is its own ability
        assert work.systems[VEFUT].breaches_inactive == 2
        assert not _offers(work, "p1", label)
    assert _offers(_combat_end(state, TARMANN), "p1", label)  # its own system


def test_exile_reaches_through_a_breach_link(registry: StaticDataRegistry) -> None:
    state = _state()
    _ships(state, FAR, "p1", destroyer=1)
    _active(state, FAR)
    _active(state, VEFUT)
    assert crimson.exiles_in_range(state, "p1", VEFUT, 1) == 1


@ruling("technologies:exile2#1", "technologies:exile2#2")
def test_exile_two(registry: StaticDataRegistry) -> None:
    unit = registry.units["crimson_destroyer2"]
    assert (unit.cost, unit.combat_hits_on, unit.move_value) == (1, 7, 2)
    assert (unit.afb_hits_on, unit.afb_die_count) == (6, 3)
    state = _state()
    _ships(state, JORD, "p1", destroyer=1)  # 2 systems from Tar'mann (103)
    assert crimson.exiles_in_range(state, "p1", TARMANN, 1) == 0
    assert crimson.exiles_in_range(state, "p1", TARMANN, 2) == 1
    assert not triggers.offers_for(_combat_end(state, TARMANN), "p1")
    state.players["p1"].technologies.append("exile2")
    for side in breaches.SIDES:
        work = _combat_end(state, TARMANN)
        assert not _offers(work, "p1", "Exile I:")
        work = _accept(work, "p1", "Exile II", {"side": side})
        assert breaches.count(work.systems[TARMANN], side) == 1


# ================================================================================ Quietus


def _quietus(state: GameState) -> GameState:
    """Quietus on an active breach; p2's units on another active breach (Vefut II)."""
    _ships(state, FAR, "p1", flagship=1)
    _active(state, FAR)
    _active(state, VEFUT)
    system = state.systems[VEFUT]
    system.space_units["p2"] = {"dreadnought": 1, "destroyer": 1}
    system.planet_units = {"vefutii": {"p2": {"pds": 1, "spacedock": 1, "mech": 1}}}
    system.planet_owners = {"vefutii": "p2"}
    return state


@ruling("units:crimson_flagship#1", "F_rebellion/quietus/1", "F_rebellion/quietus/1.1")
def test_quietus_takes_every_unit_ability(registry: StaticDataRegistry) -> None:
    state = _quietus(_state())
    grid = _grid(state, registry)

    def snapshot(s: GameState) -> tuple[bool, bool, int, int, tuple[bool, bool]]:
        units = {u.base_type: u for u in battle_units.combat_units(
            s, grid, registry, kind="space", position=VEFUT, planet=None, player_id="p2",
        )}
        s.active_system = VEFUT
        s.invasion = InvasionState(position=VEFUT, attacker="p2",
                                   phase=InvasionPhase.BOMBARDMENT)
        return (
            units["dreadnought"].sustain, units["destroyer"].has_afb,
            len(space_cannon._system_shooters(s, registry, "p2", VEFUT)),
            # PRODUCTION X of the dock is a text that relies on the ability (1.1).
            production.system_production_value(s, grid, registry, "p2", VEFUT),
            invasion_common.planet_shield(s, registry, VEFUT, "vefutii"),
        )

    assert snapshot(state) == (False, False, 0, 0, (True, False))
    for change in (
        lambda s: breaches.remove(s, FAR, breaches.ACTIVE),  # Quietus not on a breach
        lambda s: breaches.remove(s, VEFUT, breaches.ACTIVE),  # p2 not on a breach
        lambda s: s.systems[FAR].space_units.clear(),  # no Quietus
    ):
        other = state.clone()
        change(other)
        sustain, afb, shooters, value, shield = snapshot(other)
        assert sustain and afb and shooters == 1 and value > 0 and shield == (True, True)
    # The Rebellion's own units keep theirs; neutral units are another player's.
    assert not unit_abilities.lost(state, "p1", VEFUT)
    assert unit_abilities.lost(state, NEUTRAL_PLAYER_ID, VEFUT)
    # Text abilities and statistics stay: combat value, dice, move, capacity.
    unit = next(u for u in battle_units.combat_units(
        state, grid, registry, kind="space", position=VEFUT, planet=None, player_id="p2",
    ) if u.base_type == "dreadnought")
    assert unit.total_dice == 1 and unit.base_hits_on == 5


def test_quietus_stops_bombardment_but_not_against_its_victims(
    registry: StaticDataRegistry,
) -> None:
    from src.core import invasion_bombard

    state = _quietus(_state())
    system = state.systems[VEFUT]
    system.planet_owners = {"vefutii": "p1"}
    system.planet_units = {"vefutii": {"p1": {"infantry": 1}}}
    state.active_system = VEFUT
    state.invasion = InvasionState(position=VEFUT, attacker="p2",
                                   phase=InvasionPhase.BOMBARDMENT)
    assert invasion_bombard.bombard_groups(state, registry) == []
    # Unlike an Entropic Scar: abilities used AGAINST those units still work.
    system.space_units = {"p1": {"dreadnought": 1}}
    system.planet_owners = {"vefutii": "p2"}
    system.planet_units = {"vefutii": {"p2": {"infantry": 1}}}
    state.invasion.attacker = "p1"
    assert invasion_bombard.bombard_groups(state, registry)


@ruling("F_rebellion/quietus/1.2")
def test_quietus_stops_deploy(registry: StaticDataRegistry) -> None:
    from src.core.hooks.factions import yssaril

    state = _quietus(_state("yssaril"))
    state.players["p2"].controlled_planets.append("vefutii")
    assert (VEFUT, "vefutii") not in yssaril._mech_planets(state, "p2")
    breaches.remove(state, FAR, breaches.ACTIVE)
    assert (VEFUT, "vefutii") in yssaril._mech_planets(state, "p2")


@ruling("R_abilities/notes/12", "R_abilities/notes/12.1")
def test_quietus_stops_granted_unit_abilities(registry: StaticDataRegistry) -> None:
    """An effect that grants or uses a unit ability counts as a unit's own ability."""
    state = _quietus(_state())
    state.systems[VEFUT].space_units["p2"] = {"cruiser": 1}
    state.players["p2"].relics = ["metalivoidshielding", "lightrailordnance"]
    grid = _grid(state, registry)

    def granted(s: GameState) -> tuple[int, set[str]]:
        cruiser = battle_units.combat_units(
            s, grid, registry, kind="space", position=VEFUT, planet=None, player_id="p2",
        )[0]
        shooters = {x.base_type for x in space_cannon._system_shooters(s, registry, "p2", VEFUT)}
        return cruiser.granted, shooters

    assert granted(state) == (0, set())
    breaches.remove(state, FAR, breaches.ACTIVE)
    assert granted(state) == (1, {"pds", "spacedock"})  # Lightrail Ordnance, Void Shielding


@ruling("R_abilities/notes/12.1")
def test_granted_abilities_combo_with_the_argent_commander(registry: StaticDataRegistry) -> None:
    """Trrakan Aun Zulok adds its die to a GRANTED SPACE CANNON - until Quietus shuts it down."""
    state = _quietus(_state("argent"))
    state.players["p2"].relics = ["lightrailordnance"]
    state.players["p2"].leader_states["argentcommander"] = "unlocked"
    assert space_cannon._system_shooters(state, registry, "p2", VEFUT) == []
    breaches.remove(state, FAR, breaches.ACTIVE)
    dock = next(s for s in space_cannon._system_shooters(state, registry, "p2", VEFUT)
                if s.base_type == "spacedock")
    assert space_cannon.plasma_extra_dice(state, dock) == 1


def test_quietus_stops_abilities_an_effect_uses(registry: StaticDataRegistry) -> None:
    """Void Armaments' AFB (a relic's roll) and Proxima's BOMBARDMENT are shut down as well."""
    state = _quietus(_state("bastion"))
    state.systems[VEFUT].space_units = {"p1": {"fighter": 3}, "p2": {"cruiser": 1}}
    state.players["p2"].relics = ["metalivoidarmaments"]
    state.active_system = VEFUT
    state.active_combat = ActiveCombat(kind="space", position=VEFUT, attacker="p1",
                                       defender="p2", step=CombatStep.AFB, afb_extra=["p2"])
    grid = _grid(state, registry)

    def relic_rolls(s: GameState) -> list[Any]:
        combat = battle.resolve_afb(s, grid, registry).active_combat
        assert combat is not None
        rolls = next(e for e in combat.log if e.get("phase") == "AFB")["rolls"].get("p2", [])
        return [r for r in rolls if r["baseType"] == "relic"]

    assert relic_rolls(state) == []
    freed = state.clone()
    breaches.remove(freed, FAR, breaches.ACTIVE)
    assert len(relic_rolls(freed)) == 1
    # Only a granted AFB, shut down by Quietus: no empty AFB step at the start of the combat.
    start = state.clone()
    start_combat = start.active_combat
    assert start_combat is not None
    start_combat.step = CombatStep.ROLL
    assert battle._after_start(start, grid, registry).active_combat.step != CombatStep.AFB  # type: ignore[union-attr]
    breaches.remove(start, FAR, breaches.ACTIVE)
    assert battle._after_start(start, grid, registry).active_combat.step == CombatStep.AFB  # type: ignore[union-attr]

    ground = _quietus(_state("bastion"))
    ground.systems[VEFUT].planet_units = {
        "vefutii": {"p1": {"infantry": 1}, "p2": {"infantry": 1}},
    }
    ground.active_system = VEFUT
    ground.invasion = InvasionState(position=VEFUT, attacker="p1",
                                    phase=InvasionPhase.GROUND_COMBAT)
    ground.active_combat = ActiveCombat(kind="ground", position=VEFUT, planet="vefutii",
                                        attacker="p1", defender="p2", step=CombatStep.ROLL)
    ctx = {"kind": "ground", "attacker": "p1", "defender": "p2"}
    assert not bastion._proxima_ready(ground, "p2", ctx)
    breaches.remove(ground, FAR, breaches.ACTIVE)
    assert bastion._proxima_ready(ground, "p2", ctx)


# =============================================================================== Revenant


def _commit_step(state: GameState, *, active_breach: bool = True) -> GameState:
    if active_breach:
        _active(state, VEFUT)
    state.active_system = VEFUT
    state.tactical_step = TacticalStep.INVASION
    return state


@ruling("units:crimson_mech#1", "F_rebellion/revenant/1")
def test_revenant_deploys_without_units_once_per_action(registry: StaticDataRegistry) -> None:
    state = _commit_step(_state())
    grid = _grid(state, registry)
    # Nothing to land, yet the Commit Ground Forces step opens.
    state = invasion.begin_invasion(state, grid, registry)
    assert state.invasion is not None and state.invasion.phase is InvasionPhase.COMMIT
    assert ("unit", "crimson_mech") in faction_components.owned(state, registry, "p1")
    assert crimson._revenant_window(state, registry, "p1") is None
    assert _options(crimson.revenant_inputs(state, registry, "p1"), "planet") == ["vefutii"]
    crimson.revenant(state, registry, "p1", {"planet": "vefutii"})
    assert state.systems[VEFUT].planet_units["vefutii"]["p1"] == {"mech": 1}
    assert state.invasion is not None
    assert state.invasion.committed == {"vefutii": {"mech": 1}}
    with pytest.raises(ValueError, match="once per tactical action"):
        crimson.revenant(state, registry, "p1", {"planet": "vefutii"})
    # No active breach = no deploy, and the empty invasion does not open.
    plain = _commit_step(_state(), active_breach=False)
    assert invasion.begin_invasion(plain, _grid(plain, registry), registry).invasion is None


def test_revenant_needs_its_own_action_and_reinforcements(registry: StaticDataRegistry) -> None:
    state = _commit_step(_state())
    state.active_player_id = "p2"
    assert not crimson._can_deploy(state, "p1", VEFUT)
    empty = _commit_step(_state())
    empty.systems[FAR].planet_units = {"wellon": {"p1": {"mech": 4}}}
    assert not crimson._can_deploy(empty, "p1", VEFUT)


# ============================================================================== Ahk Ravin


def _swap_state(other: str = "sol") -> GameState:
    state = _state(other)
    _ships(state, VEFUT, "p2", carrier=1, fighter=1)
    _ships(state, FAR, "p2", cruiser=1, fighter=2)
    state.systems[VEFUT].planet_units = {"vefutii": {"p2": {"infantry": 3}}}
    state.systems[VEFUT].planet_owners = {"vefutii": "p2"}
    return state


def _ravin(state: GameState, registry: StaticDataRegistry, target: str = "p2") -> GameState:
    work = state.clone()
    crimson.ahk_ravin(work, registry, "p1", {"player": target})
    return work


@ruling("leaders:crimsonagent#1", "leaders:crimsonagent#2", "leaders:crimsonagent#3",
        "F_rebellion/ahk-ravin/2")
def test_ahk_ravin_swaps_and_transports(registry: StaticDataRegistry) -> None:
    state = _swap_state()
    assert leaders.usage_cost(registry, "crimsonagent") == "exhaust"
    with pytest.raises(ValueError, match="2 different systems"):
        _ravin(state, registry, "p1")  # no ships at all
    work = _ravin(state, registry)
    offer = _offers(work, "p2", "Ahk Ravin")[0]  # "That player may": their decision
    assert offer.mandatory and "none" in _options(_inputs(work, offer), "ship")
    declined = _accept(work, "p2", "Ahk Ravin", {"ship": "none"})
    assert declined.systems[VEFUT].space_units == state.systems[VEFUT].space_units
    work = _accept(work, "p2", "Ahk Ravin", {"ship": f"{VEFUT}|carrier"})
    second = _options(_inputs(work, _offers(work, "p2", "second ship")[0]), "ship")
    assert second == [f"{FAR}|cruiser", f"{FAR}|fighter"]  # another system only
    work = _accept(work, "p2", "second ship", {"ship": f"{FAR}|cruiser"})
    cargo = [f"{VEFUT}|vefutii|infantry|{i}>{FAR}" for i in range(2)]
    work = _accept(work, "p2", "transport units", {"cargo": cargo})
    # The infantry stays in the space area of the destination (ravin/2).
    assert work.systems[FAR].space_units["p2"] == {"fighter": 2, "carrier": 1, "infantry": 2}
    assert work.systems[VEFUT].space_units["p2"] == {"fighter": 1, "cruiser": 1}
    assert work.systems[VEFUT].planet_units["vefutii"]["p2"] == {"infantry": 1}


def test_each_swapped_ship_has_its_own_capacity(registry: StaticDataRegistry) -> None:
    state = _swap_state()
    first, second = (VEFUT, "carrier"), (FAR, "cruiser")
    with pytest.raises(ValueError, match="not that many"):
        crimson.resolve_swap(state.clone(), "p1", "p2", first, second,
                             [f"{FAR}|space|fighter|0"])  # Cruiser I: no capacity
    full = state.clone()
    full.systems[VEFUT].planet_units["vefutii"]["p2"]["infantry"] = 9
    with pytest.raises(ValueError, match="cannot transport that many"):
        crimson.resolve_swap(full, "p1", "p2", first, second,
                             [f"{VEFUT}|vefutii|infantry|{i}" for i in range(7)])
    with pytest.raises(ValueError, match="not that many"):
        crimson.resolve_swap(state.clone(), "p1", "p2", first, second,
                             [f"{VEFUT}|space|fighter|{i}" for i in range(2)])


def test_ahk_ravin_owner_chooses_which_identical_units_are_galvanized(
    registry: StaticDataRegistry,
) -> None:
    """RULES.md 62.27: with and without galvanize tokens in a group, the owner picks the variant
    of the swapped ship and how many transported units are galvanized."""
    state = _swap_state()
    state.systems[FAR].galvanized_units = {"space": {"p2": {"fighter": 1}}}
    state.systems[VEFUT].galvanized_units = {"vefutii": {"p2": {"infantry": 1}}}
    work = _ravin(state, registry)
    first = _options(_inputs(work, _offers(work, "p2", "Ahk Ravin")[0]), "ship")
    assert f"{VEFUT}|carrier" in first  # no tokens there: a single option
    work = _accept(work, "p2", "Ahk Ravin", {"ship": f"{VEFUT}|carrier"})
    second = _options(_inputs(work, _offers(work, "p2", "second ship")[0]), "ship")
    assert second == [f"{FAR}|cruiser", f"{FAR}|fighter|plain", f"{FAR}|fighter|galvanized"]
    work = _accept(work, "p2", "second ship", {"ship": f"{FAR}|fighter|galvanized"})
    cargo_offer = _offers(work, "p2", "transport units")[0]
    counts = [i for i in _inputs(work, cargo_offer) if i["key"].startswith("galvanized:")]
    assert [(i["key"], i["min"], i["max"]) for i in counts] == [
        (f"galvanized:{VEFUT}|vefutii|infantry", 0, 1),
    ]
    cargo = [f"{VEFUT}|vefutii|infantry|{i}>{FAR}" for i in range(2)]
    done = _accept(work, "p2", "transport units",
                   {"cargo": cargo, f"galvanized:{VEFUT}|vefutii|infantry": 1})
    assert done.systems[VEFUT].galvanized_units == {"space": {"p2": {"fighter": 1}}}
    assert done.systems[FAR].galvanized_units == {"space": {"p2": {"infantry": 1}}}
    kept = _accept(work, "p2", "transport units",
                   {"cargo": cargo[:1], f"galvanized:{VEFUT}|vefutii|infantry": 0})
    assert kept.systems[VEFUT].galvanized_units["vefutii"] == {"p2": {"infantry": 1}}
    assert kept.systems[FAR].galvanized_units == {}  # the plain infantry moved
    # Choices naming galvanized units that are not there fail before anything moves.
    with pytest.raises(ValueError, match="galvanized"):
        crimson.resolve_swap(state.clone(), "p1", "p2", (VEFUT, "carrier"), (FAR, "cruiser"),
                             [], galvanized=(1, None))
    with pytest.raises(ValueError, match="galvanized"):
        crimson.resolve_swap(state.clone(), "p1", "p2", (VEFUT, "carrier"), (FAR, "cruiser"),
                             [f"{VEFUT}|vefutii|infantry|{i}" for i in range(3)],
                             cargo_galvanized={f"{VEFUT}|vefutii|infantry": 0})


def _user_swap_state() -> GameState:
    """The user's game: Carrier+2 fighters and infantry on two planets at VEFUT, Destroyer at
    HOME."""
    state = _state("letnev")
    state.systems[VEFUT].system_id = "33"  # Corneeq/Resculon
    state.systems[VEFUT].planet_units = {
        "corneeq": {"p1": {"infantry": 1}},
        "resculon": {"p1": {"infantry": 1}},
    }
    state.systems[VEFUT].planet_owners = {"corneeq": "p1", "resculon": "p1"}
    _ships(state, VEFUT, "p1", carrier=1, destroyer=1, fighter=2)
    _ships(state, HOME, "p1", fighter=1, destroyer=1)
    return state


def _cargo_open(registry: StaticDataRegistry) -> GameState:
    state = _user_swap_state()
    work = _ravin(state, registry, "p1")
    work = _accept(work, "p1", "Ahk Ravin", {"ship": f"{VEFUT}|carrier"})
    return _accept(work, "p1", "second ship", {"ship": f"{HOME}|destroyer"})


def test_ahk_ravin_cargo_question_uses_names_and_engine_capacity(
    registry: StaticDataRegistry,
) -> None:
    state = _user_swap_state()
    assert crimson.ravin_inputs(state, registry, "p1")[0]["label"] == "Whose ships swap?"
    work = _ravin(state, registry, "p1")
    first = _inputs(work, _offers(work, "p1", "Ahk Ravin")[0])[0]
    assert first["label"] == "First ship to swap"
    assert "Carrier I in Corneeq/Resculon" in [o["label"] for o in first["options"]]
    assert "Exile I in Ahk Creuxx - Rebellion" in [o["label"] for o in first["options"]]
    work = _accept(work, "p1", "Ahk Ravin", {"ship": f"{VEFUT}|carrier"})
    second = _inputs(work, _offers(work, "p1", "second ship")[0])[0]
    assert second["label"] == "Swap it with"
    assert "Exile I in Ahk Creuxx - Rebellion" in [o["label"] for o in second["options"]]
    work = _accept(work, "p1", "second ship", {"ship": f"{HOME}|destroyer"})
    inputs = _inputs(work, _offers(work, "p1", "transport units")[0])
    cargo = next(i for i in inputs if i["key"] == "cargo")
    assert cargo["label"] == "What the swapped ships take along"
    assert "destination" not in cargo["hint"].lower()
    assert "glowing" not in cargo["hint"].lower()
    ships = cargo["cargo"]["ships"]
    assert len(ships) == 1  # the Destroyer has no cargo hold
    ship = ships[0]
    assert (ship["name"], ship["destinationName"], ship["capacity"]) == (
        "Carrier I", "Ahk Creuxx - Rebellion", 4,
    )
    assert [(g["key"], g["name"], g["place"], g["count"], g["cost"]) for g in ship["groups"]] == [
        (f"{VEFUT}|space|fighter", "Fighter I", "Space area", 2, 1),
        (f"{VEFUT}|corneeq|infantry", "Infantry I", "Corneeq", 1, 1),
        (f"{VEFUT}|resculon|infantry", "Infantry I", "Resculon", 1, 1),
    ]
    assert [o["label"] for o in cargo["options"]] == [
        "Fighter I to Ahk Creuxx - Rebellion",
        "Fighter I to Ahk Creuxx - Rebellion",
        "Infantry I to Ahk Creuxx - Rebellion",
        "Infantry I to Ahk Creuxx - Rebellion",
    ]
    assert not any(o["label"].endswith(f" to {HOME}") for o in cargo["options"])
    # The answer format is unchanged: old saves and bots send these values.
    assert [o["value"] for o in cargo["options"]] == [
        f"{VEFUT}|space|fighter|0>{HOME}",
        f"{VEFUT}|space|fighter|1>{HOME}",
        f"{VEFUT}|corneeq|infantry|0>{HOME}",
        f"{VEFUT}|resculon|infantry|0>{HOME}",
    ]


def test_ahk_ravin_swapped_fighter_is_not_cargo(
    registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch,
) -> None:
    state = _swap_state()
    _ships(state, VEFUT, "p2", fighter=3)
    _ships(state, FAR, "p2", cruiser=1)
    state.systems[VEFUT].planet_units = {}
    monkeypatch.setattr(crimson, "_capacity", lambda _s, _p, bt: 4 if bt == "fighter" else 0)
    assert crimson.cargo_groups(state, "p2", (VEFUT, "fighter")) == [("space", "fighter", 2)]
    work = _ravin(state, registry)
    work = _accept(work, "p2", "Ahk Ravin", {"ship": f"{VEFUT}|fighter"})
    work = _accept(work, "p2", "second ship", {"ship": f"{FAR}|cruiser"})
    cargo = next(
        i for i in _inputs(work, _offers(work, "p2", "transport units")[0]) if i["key"] == "cargo"
    )
    ship = cargo["cargo"]["ships"][0]
    assert [(g["baseType"], g["count"]) for g in ship["groups"]] == [("fighter", 2)]
    assert len(cargo["options"]) == 2


def test_ahk_ravin_transport_question_survives_save_and_load(
    registry: StaticDataRegistry,
) -> None:
    work = _cargo_open(registry)
    loaded = save_migrations.load_state(work.model_dump_json(), None)
    offer = _offers(loaded, "p1", "transport units")[0]
    cargo = next(i for i in _inputs(loaded, offer) if i["key"] == "cargo")
    assert cargo["cargo"]["ships"][0]["capacity"] == 4
    moves = [f"{VEFUT}|space|fighter|{i}>{HOME}" for i in range(2)] + [
        f"{VEFUT}|corneeq|infantry|0>{HOME}",
        f"{VEFUT}|resculon|infantry|0>{HOME}",
    ]
    done = _accept(loaded, "p1", "transport units", {"cargo": moves})
    assert done.systems[HOME].space_units["p1"] == {
        "fighter": 3, "carrier": 1, "infantry": 2,
    }
    assert done.systems[VEFUT].space_units["p1"] == {"destroyer": 2}
    assert "p1" not in done.systems[VEFUT].planet_units.get("corneeq", {})
    assert "p1" not in done.systems[VEFUT].planet_units.get("resculon", {})


def test_ahk_ravin_both_ships_carry_with_capacity_upgrade(
    registry: StaticDataRegistry,
) -> None:
    state = _swap_state("letnev")
    state.players["p2"].technologies.append("cv2")  # Carrier II: capacity 6
    _ships(state, VEFUT, "p2", carrier=1, fighter=2)
    _ships(state, FAR, "p2", carrier=1, fighter=1)
    state.systems[VEFUT].planet_units = {"vefutii": {"p2": {"infantry": 4}}}
    work = _ravin(state, registry)
    work = _accept(work, "p2", "Ahk Ravin", {"ship": f"{VEFUT}|carrier"})
    work = _accept(work, "p2", "second ship", {"ship": f"{FAR}|carrier"})
    inputs = _inputs(work, _offers(work, "p2", "transport units")[0])
    cargo = "cargo"
    ships = next(i for i in inputs if i["key"] == cargo)["cargo"]["ships"]
    assert [(s["name"], s["capacity"], s["destinationName"]) for s in ships] == [
        ("Carrier II", 6, "Wellon"),
        ("Carrier II", 6, "Vefut II"),
    ]
    moves = [f"{VEFUT}|space|fighter|{i}>{FAR}" for i in range(2)] + [
        f"{VEFUT}|vefutii|infantry|{i}>{FAR}" for i in range(4)
    ] + [f"{FAR}|space|fighter|0>{VEFUT}"]
    done = _accept(work, "p2", "transport units", {"cargo": moves})
    # Each ship's own fighter rides the other way; the other's two fighters and four infantry land.
    assert done.systems[FAR].space_units["p2"] == {
        "carrier": 1, "fighter": 2, "infantry": 4,
    }
    assert done.systems[VEFUT].space_units["p2"] == {"carrier": 1, "fighter": 1}
    assert done.systems[VEFUT].planet_units.get("vefutii", {}).get("p2", {}) == {}


@ruling("F_rebellion/ahk-ravin/1", "F_rebellion/ahk-ravin/3")
def test_a_swap_is_not_a_move(registry: StaticDataRegistry) -> None:
    state = _swap_state("saar")
    state.systems[VEFUT].space_units["p2"]["spacedock"] = 1  # Floating Factory
    assert (VEFUT, "spacedock") not in crimson.swap_ships(state, "p2")
    assert (VEFUT, "fighter") in crimson.swap_ships(state, "p2")  # ravin/3
    state.systems[VEFUT].system_id = "41"  # gravity rift
    state.systems[VEFUT].command_tokens = ["p2"]
    crimson.resolve_swap(state, "p1", "p2", (VEFUT, "fighter"), (FAR, "cruiser"), [])
    assert state.systems[FAR].space_units["p2"] == {"fighter": 3}
    assert state.systems[VEFUT].space_units["p2"]["cruiser"] == 1  # nothing rolled, nothing lost
    assert state.table_roll is None
    # RULES.md 64.5: the board effect names the two ship types that traded places.
    effect = next(e for e in state.active_effects if e.key == crimson.SWAP_AREAS)
    assert effect.data["units"] == {"fighter": 1, "cruiser": 1}


# ============================================================================= Ahk Siever


@ruling("leaders:crimsoncommander#1", "F_rebellion/ahk-siever/1", "F_rebellion/ahk-siever/3",
        "F_rebellion/ahk-siever/4")
def test_ahk_siever_after_every_combat(registry: StaticDataRegistry) -> None:
    state = _state()
    state.players["p1"].commodities = 1
    assert not _offers(_combat_end(state), "p1", "Ahk Siever")  # still locked
    state.players["p1"].leader_states["crimsoncommander"] = "unlocked"
    # Not a participant; a combat against neutral units; each ground combat separately.
    work = state
    for attacker, defender, planet in (
        ("p2", NEUTRAL_PLAYER_ID, "newalbion"), ("p2", NEUTRAL_PLAYER_ID, "starpoint"),
    ):
        work = _combat_end(work, FAR, attacker, defender, "ground", planet)
        work = _accept(work, "p1", "Ahk Siever", {"pick": "gain"})
    assert work.players["p1"].commodities == 3
    work = _accept(_combat_end(work), "p1", "Ahk Siever", {"pick": "convert"})
    player = work.players["p1"]
    assert (player.commodities, player.trade_goods) == (2, 1)
    # Nothing to convert: gaining is the only answer, applied without asking.
    work.players["p1"].commodities = 0
    work = _combat_end(work)
    assert work.players["p1"].commodities == 1


@ruling("leaders:crimsoncommander#unlock")
def test_ahk_siever_unlock(registry: StaticDataRegistry) -> None:
    state = _state()
    assert leaders.has_event_unlock("crimsoncommander")

    def unlocked(s: GameState) -> bool:
        return leaders.state_of(s, registry, "p1", "crimsoncommander") == "unlocked"

    _ships(state, VEFUT, "p1", cruiser=1)
    crimson.place_breach(state, VEFUT, breaches.INACTIVE, {})
    assert not unlocked(state)  # only the Rebellion's own units
    state.systems[JORD].breaches_inactive = 1
    breaches.flip(state, JORD, breaches.INACTIVE)
    assert not unlocked(state)  # a flip places nothing
    assert crimson.place_breach(state, JORD, breaches.ACTIVE, {})
    assert unlocked(state)


@ruling("F_rebellion/ahk-siever/2")
def test_siever_unlocked_by_an_exile_resolves_for_that_combat(
    registry: StaticDataRegistry,
) -> None:
    state = _state()
    state.players["p1"].commodities = 1
    _ships(state, TARMANN, "p1", destroyer=1)
    _ships(state, VEFUT, "p2", cruiser=1)
    work = _combat_end(state, VEFUT, "p2", NEUTRAL_PLAYER_ID)
    assert not _offers(work, "p1", "Ahk Siever")
    work = _accept(work, "p1", "Exile I: place")
    assert len(_offers(work, "p1", "Ahk Siever")) == 1
    work = _accept(work, "p1", "Ahk Siever", {"pick": "convert"})
    assert work.players["p1"].trade_goods == 1
    assert not _offers(work, "p1", "Ahk Siever")  # once for this combat


# ======================================================================= Homesick Phantom


def _produced(state: GameState) -> GameState:
    work = state.clone()
    _ships(work, HOME, "p1", cruiser=3, fighter=2)
    triggers.fire(work, GameEvent.UNITS_PRODUCED, Moment.AFTER, subject="p1", ctx={
        "player": "p1", "position": HOME, "units": {"cruiser": 2, "fighter": 2, "infantry": 1},
        "zones": {"space": {"cruiser": 2, "fighter": 2}, CREUXX: {"infantry": 1}},
    })
    return work


@ruling("leaders:crimsonhero#1", "F_rebellion/homesick-phantom-fragment-reality/1")
def test_phantom_stores_produced_ships_once_unlocked(registry: StaticDataRegistry) -> None:
    state = _state()
    assert not _offers(_produced(state), "p1", "Homesick Phantom")  # locked
    state.players["p1"].leader_states["crimsonhero"] = "unlocked"
    work = _produced(state)
    inputs = _inputs(work, _offers(work, "p1", "Homesick Phantom")[0])
    assert {i["key"]: i["max"] for i in inputs} == {"ships:cruiser": 2, "ships:fighter": 2}
    assert limits._deferred(work)  # the producing system's limits wait for the answer
    left = production.reinforcements_left(work, "p1", "cruiser")
    work = _accept(work, "p1", "Homesick Phantom",
                   {"ships:cruiser": 1, "ships:fighter": 2})
    assert work.players["p1"].hero_ships == {"cruiser": 1, "fighter": 2}
    assert work.systems[HOME].space_units["p1"] == {"cruiser": 2}
    # Ships on the card are not in the reinforcements.
    assert production.reinforcements_left(work, "p1", "cruiser") == left


def test_phantom_sees_a_ship_produced_in_an_adjacent_system(
    registry: StaticDataRegistry,
) -> None:
    """T-0804: a ship placed next door by PAX IE can go onto Homesick Phantom's card."""
    state = _state()
    state.players["p1"].leader_states["crimsonhero"] = "unlocked"
    _ships(state, VEFUT, "p1", cruiser=1)
    work = state.clone()
    triggers.fire(work, GameEvent.UNITS_PRODUCED, Moment.AFTER, subject="p1", ctx={
        "player": "p1", "position": HOME, "units": {"cruiser": 1},
        "zones": {}, "adjacent_zones": {VEFUT: {"space": {"cruiser": 1}}},
    })
    inputs = _inputs(work, _offers(work, "p1", "Homesick Phantom")[0])
    assert {i["key"]: i["max"] for i in inputs} == {"ships:cruiser": 1}
    done = _accept(work, "p1", "Homesick Phantom", {"ships:cruiser": 1})
    assert done.players["p1"].hero_ships == {"cruiser": 1}
    assert done.systems[VEFUT].space_units.get("p1", {}).get("cruiser", 0) == 0


def _combat_start(state: GameState, attacker: str, defender: str) -> GameState:
    work = state.clone()
    work.active_system = VEFUT
    work.active_combat = ActiveCombat(kind="space", position=VEFUT, attacker=attacker,
                                      defender=defender, step=CombatStep.TRIGGERS)
    triggers.fire(work, GameEvent.COMBAT, Moment.START, subject=attacker, ctx={
        "kind": "space", "position": VEFUT, "planet": "", "attacker": attacker,
        "defender": defender,
    })
    return work


@ruling("leaders:crimsonhero#2", "F_rebellion/homesick-phantom-fragment-reality/2",
        "F_rebellion/homesick-phantom-fragment-reality/3")
def test_fragment_reality(registry: StaticDataRegistry) -> None:
    state = _state()
    player = state.players["p1"]
    player.leader_states["crimsonhero"] = "unlocked"
    player.fleet_cc = 2
    _ships(state, VEFUT, "p1", destroyer=1)
    _ships(state, VEFUT, "p2", cruiser=2)
    assert not _offers(_combat_start(state, "p1", "p2"), "p1", "Fragment Reality")  # empty card
    player.hero_ships = {"cruiser": 3, "fighter": 2}
    assert not _offers(_combat_start(state, "p2", NEUTRAL_PLAYER_ID), "p1", "Fragment Reality")
    for sides in (("p1", "p2"), ("p2", "p1")):  # attacker or defender
        work = _accept(_combat_start(state, *sides), "p1", "Fragment Reality")
        assert work.systems[VEFUT].space_units["p1"] == {
            "destroyer": 1, "cruiser": 3, "fighter": 2,
        }
        assert work.players["p1"].hero_ships == {}
        assert work.players["p1"].leader_states["crimsonhero"] == "purged"
        assert any(
            e.key == crimson.FRAGMENT_AREAS
            and e.data["areas"] == {VEFUT: "crimson_fragment"} for e in work.active_effects
        )
        # Fleet pool at once (4 non-fighter ships > 2); the fighters' capacity waits.
        assert "p1" in fleet_pool.players_with_excess(work, VEFUT)
        window = limits.enforce_limits(work, registry).pending_window
        assert window is not None and window.window_type.value == "FLEET_POOL"


@ruling("leaders:crimsonhero#unlock")
def test_phantom_unlock(registry: StaticDataRegistry) -> None:
    state = _state()
    predicate = leaders.unlock_predicate(registry, "crimsonhero")
    assert predicate is not None and not predicate(state, registry, "p1")
    scored = ["expand_borders", "diversify", "develop"]
    state.objectives.scored = {o: ["p1"] for o in scored[:2]}
    assert not predicate(state, registry, "p1")
    state.objectives.scored = {o: ["p1"] for o in scored}
    assert predicate(state, registry, "p1")


# ================================================================================== Sever


def _sever(state: GameState, registry: StaticDataRegistry, position: str) -> GameState:
    work = state.clone()
    work.players["p2"].promissory_notes_in_play.append("sever")
    crimson.sever(work, registry, "p2",
                  {"system": position, "__note": "sever", "__owner": "p1"})
    return work


@ruling("promissory_notes:sever#1", "promissory_notes:sever#2", "F_rebellion/sever/1",
        "F_rebellion/sever/2")
def test_sever_stops_all_wormhole_movement(registry: StaticDataRegistry) -> None:
    state = _state("ghost")
    _ships(state, LODOR, "p2", cruiser=1)
    assert _options(crimson.sever_inputs(state, registry, "p2"), "system") == [LODOR, JORD]
    with pytest.raises(ValueError, match="contains your units"):
        _sever(state, registry, FAR)
    state.systems[LODOR].wormhole_tokens = ["GAMMA"]
    state.systems[FAR].wormhole_tokens = ["GAMMA"]
    work = _sever(state, registry, LODOR)
    grid = _grid(work, registry)
    blocked = movement_paths.wormhole_link_blocked
    assert blocked(grid, work, "p2", LODOR, FAR)  # gamma: the whole system (sever/2)
    assert blocked(grid, work, "p2", FAR, LODOR)  # both directions
    # Adjacency stays; Quantum Entanglement still links alpha and beta for Creuss (sever/1).
    assert grid.are_adjacent(LODOR, FAR)
    assert ALPHA in movement_paths._neighbors_for_move(grid, work, LODOR, "p2")
    assert FAR not in movement_paths._neighbors_for_move(grid, work, LODOR, "p2")
    # Everybody else is stopped by alpha too.
    sol = _sever(_with_ship(_state()), registry, LODOR)
    assert blocked(_grid(sol, registry), sol, "p2", LODOR, ALPHA)


def _with_ship(state: GameState) -> GameState:
    _ships(state, LODOR, "p2", cruiser=1)
    return state


@ruling("promissory_notes:sever#3")
def test_sever_returns_at_the_end_of_the_status_phase(registry: StaticDataRegistry) -> None:
    work = _status_end(_sever(_with_ship(_state()), registry, LODOR))
    assert faction_tokens.owner_at(work, LODOR, "space", faction_tokens.SEVER) is None
    assert work.players["p2"].promissory_notes_in_play == []
    assert "sever" in work.players["p1"].private.promissory_notes


@ruling("F_rebellion/sever/3")
def test_sever_outlives_the_rebellion_until_it_expires(registry: StaticDataRegistry) -> None:
    assert promissory_play.outlives_owner("sever")
    state = _sever(_with_ship(_state()), registry, LODOR)
    elimination.eliminate(state, registry, "p1")
    assert "sever" in state.players["p2"].promissory_notes_in_play
    grid = _grid(state, registry)
    assert movement_paths.wormhole_link_blocked(grid, state, "p2", LODOR, ALPHA)
    work = _status_end(state)
    assert work.players["p2"].promissory_notes_in_play == []
    assert faction_tokens.owner_at(work, LODOR, "space", faction_tokens.SEVER) is None


# ==================================================================== Resonance Generator


@ruling("breakthroughs:crimsonbt#1", "F_rebellion/resonance-generator/1")
def test_resonance_speed_also_while_exhausted(registry: StaticDataRegistry) -> None:
    state = _state()
    player = state.players["p1"]
    state.active_system = VEFUT
    _active(state, FAR)
    state.systems[LODOR].breaches_inactive = 1
    grid = _grid(state, registry)

    def value(start: str) -> int | None:
        return movement._effective_move_value(
            state, grid, registry, start, "cruiser", "p1", boost=False, tempesta=False,
        )

    base = value(FAR)
    assert base == 2
    player.breakthrough_unlocked = True
    for exhausted in (False, True):
        player.breakthrough_exhausted = exhausted
        assert value(FAR) == 3 and value(HOME) == 3
        assert value(LODOR) == 2 and value(SORROW) == 2  # inactive; not the home system
    state.active_player_id = "p2"
    assert value(FAR) == 2  # "during your tactical actions"


@ruling("breakthroughs:crimsonbt#2")
def test_resonance_flips_any_or_places_an_active_breach(registry: StaticDataRegistry) -> None:
    state = _state()
    state.players["p1"].breakthrough_unlocked = True
    assert crimson._resonance_blocker(state, registry, "p1") is not None  # only the home
    _ships(state, VEFUT, "p1", cruiser=1)
    state.systems[FAR].breaches_inactive = 1  # "any breach": no units there
    fields = crimson.resonance_inputs(state, registry, "p1")
    assert _options(fields, "flip") == [FAR]
    assert _options(fields, "place") == [VEFUT]  # non-home systems with own units
    flipped = state.clone()
    crimson.resonance_generator(flipped, registry, "p1", {"flip": FAR})
    assert breaches.has_active(flipped, FAR)
    placed = state.clone()
    crimson.resonance_generator(placed, registry, "p1", {"place": VEFUT})
    assert breaches.has_active(placed, VEFUT)
    for bad in ({}, {"flip": FAR, "place": VEFUT}, {"place": HOME}, {"flip": VEFUT}):
        with pytest.raises(ValueError):
            crimson.resonance_generator(state.clone(), registry, "p1", bad)
    # Both sides in one system: the player picks which one.
    _active(state, FAR)
    fields = crimson.resonance_inputs(state, registry, "p1")
    assert _options(fields, "side") == list(breaches.SIDES)
    crimson.resonance_generator(state, registry, "p1", {"flip": FAR, "side": "active"})
    assert breaches.count(state.systems[FAR], breaches.INACTIVE) == 2


def test_status_end_with_a_breach_does_not_block_the_next_round(
    registry: StaticDataRegistry,
) -> None:
    state = _state()
    _active(state, VEFUT)
    _ships(state, VEFUT, "p2", cruiser=1)
    state.phase = Phase.STATUS
    after = turn_flow.next_round(state)
    assert after.phase is Phase.STRATEGY
    assert _offers(after, "p2", "Remove an active breach")
    after = _accept(after, "p2", "Remove an active breach", {"system": VEFUT})
    assert not breaches.has_active(after, VEFUT) and after.pending_window is None
