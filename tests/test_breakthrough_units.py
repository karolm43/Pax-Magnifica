"""Breakthrough units keep their own numbers everywhere (T-0914, find C-1 of T-0912).

Player-visible seam: a Mentak Corsair (capacity 2, move 3) carrying 2 infantry must be
accepted by the move / retreat endpoints; before the breakthrough (or for Eidolon Maximum
before the Naaz breakthrough card is flipped) the ordinary unit under the card applies
and the same action is refused (422 at the API, ``ValueError`` in core).

Cost (Q-1, attempt 2): every cost reader keeps its HEAD result - the cost of the unit
under the breakthrough card - through ``combat.cost_variant``; the tests below pin that.
"""

from __future__ import annotations

import ast
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any, cast

import pytest
from fastapi.testclient import TestClient

from src.api.app import create_app
from src.core import (
    battle,
    capacity,
    destruction,
    fleet_pool,
    movement,
    movement_route,
    production,
    retreat,
    tactical,
    unit_ops,
    variants,
)
from src.core.combat import player_variant
from src.core.event_store import EventStore
from src.core.game_state import (
    CombatStep,
    GameState,
    Phase,
    PlayerState,
    SystemState,
    TacticalStep,
)
from src.core.hex_grid import HexGrid
from src.core.movement import CargoPickup
from src.core.registry import StaticDataRegistry
from src.core.unit_ops import UnitCause
from tests.pax_kit import bound_registry

REGISTRY = StaticDataRegistry()


def _grid(anomalies: dict[str, set[str]] | None = None) -> HexGrid:
    """000 centre + ring: 203 -> 202 -> 101 -> 000 is a 3-hop route."""
    anomalies = anomalies or {}
    grid = HexGrid()
    for pos in ("000", "101", "102", "103", "106", "201", "202", "203", "204"):
        grid.place_system(pos, "20", anomalies=anomalies.get(pos, set()))
    grid.build_edges()
    return grid


def _mentak_state(
    *, unlocked: bool, infantry: int = 2, cruisers: int = 1, from_pos: str = "103"
) -> GameState:
    player = PlayerState(
        player_id="p1", color="red", faction="mentak",
        technologies=["cr2"], breakthrough_unlocked=unlocked,
    )
    return GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        active_system="000",
        tactical_step=TacticalStep.MOVEMENT,
        players={"p1": player},
        systems={
            from_pos: SystemState(
                position=from_pos, system_id="x",
                space_units={"p1": {"cruiser": cruisers, "infantry": infantry}},
            )
        },
    )


def _client(state: GameState) -> TestClient:
    return TestClient(
        create_app(registry=REGISTRY, store=EventStore(":memory:"), initial_state=state)
    )


def _move_body(*, infantry: int) -> dict[str, Any]:
    return {
        "faction": "mentak",
        "fromPosition": "103",
        "ships": [{"baseType": "cruiser", "count": 1}],
        "cargo": [{"baseType": "infantry", "count": infantry, "fromPosition": "103"}],
        "route": ["103", "000"],
    }


# --- Corsair: movement (RED on HEAD code) -------------------------------------------------------


def test_full_corsair_moves_with_two_infantry_through_api() -> None:
    state = _mentak_state(unlocked=True)
    moved = _client(state).post("/tactical/move", json=_move_body(infantry=2))
    assert moved.status_code == 200, moved.text
    dest_units = moved.json()["state"]["systems"]["000"]["space_units"]["p1"]
    assert dest_units.get("cruiser") == 1
    assert dest_units.get("infantry") == 2
    # After the move the Corsair still provides 2 capacity and counts in the fleet pool.
    after = state.clone()
    after.systems["000"] = SystemState(
        position="000", system_id="x",
        space_units={"p1": {"cruiser": 1, "infantry": 2}},
    )
    report = capacity.capacity_report(after, REGISTRY, "000", "p1")
    assert report.general == 2 and report.excess == 0
    assert fleet_pool.fleet_report(after, "000", "p1", REGISTRY).ships == {"cruiser": 1}


def test_corsair_moves_exactly_three_systems() -> None:
    """203 -> 202 -> 101 -> 000 is 3 hops: the Corsair's move 3 fits, 4 hops do not."""
    grid = _grid()
    state = _mentak_state(unlocked=True, from_pos="203")
    moved = movement.move_fleet(
        state, grid, REGISTRY, "203", {"cruiser": 1},
        [CargoPickup("infantry", 2, "space", "203")], "p1",
        route=["203", "202", "101", "000"],
    )
    dest = moved.systems["000"].space_units["p1"]
    assert dest.get("cruiser") == 1 and dest.get("infantry") == 2
    with pytest.raises(ValueError, match="Range too short"):
        movement.move_fleet(
            state, grid, REGISTRY, "203", {"cruiser": 1},
            [CargoPickup("infantry", 2, "space", "203")], "p1",
            route=["203", "202", "201", "101", "000"],
        )


def test_corsair_before_breakthrough_limit_is_one() -> None:
    refused = _client(_mentak_state(unlocked=False)).post(
        "/tactical/move", json=_move_body(infantry=2)
    )
    assert refused.status_code == 422
    ok = _client(_mentak_state(unlocked=False)).post(
        "/tactical/move", json=_move_body(infantry=1)
    )
    assert ok.status_code == 200, ok.text


def test_gravity_rift_move_with_corsair_cargo() -> None:
    """A rift on the route rolls per ship; the surviving Corsair keeps its 2 infantry.

    On HEAD code capacity reads 1, so no seed ever arrives with both infantry."""
    grid = _grid({"201": {"GRAVITY_RIFT"}})
    base = _mentak_state(unlocked=True, from_pos="202")
    arrived = lost = False
    for seed in range(1, 300):
        state = base.clone()
        state.rng_seed = seed
        moved = movement.move_fleet(
            state, grid, REGISTRY, "202", {"cruiser": 1},
            [CargoPickup("infantry", 2, "space", "202")], "p1",
            route=["202", "201", "101", "000"],
        )
        dest = moved.systems["000"].space_units.get("p1", {})
        if dest.get("cruiser") == 1 and dest.get("infantry") == 2:
            arrived = True
        elif "cruiser" not in dest:
            lost = True
        if arrived and lost:
            break
    assert arrived, "no seed brought the Corsair through the rift with 2 infantry"
    assert lost, "no seed lost the Corsair to the rift"


def test_capacity_after_carrier_lost() -> None:
    """Corsair (2) + carrier (4) carrying 3: legal; without the carrier, excess is 1."""
    state = _mentak_state(unlocked=True, infantry=3)
    state.systems["103"].space_units["p1"]["carrier"] = 1
    report = capacity.capacity_report(state, REGISTRY, "103", "p1")
    assert report.general == 6 and report.excess == 0
    unit_ops.remove_units(
        state, state.systems["103"], "space", "p1", "carrier", 1, UnitCause.REMOVED
    )
    after = capacity.capacity_report(state, REGISTRY, "103", "p1")
    assert after.general == 2 and after.excess == 1


def test_two_players_same_base_type_independent_variants() -> None:
    """Mentak unlocked next to another player's Cruiser II: numbers stay per-player."""
    state = _mentak_state(unlocked=True)
    state.players["p2"] = PlayerState(
        player_id="p2", color="blue", faction="sol", technologies=["cr2"],
    )
    state.systems["103"].space_units["p2"] = {"cruiser": 1, "infantry": 2}
    mentak = capacity.capacity_report(state, REGISTRY, "103", "p1")
    sol = capacity.capacity_report(state, REGISTRY, "103", "p2")
    assert mentak.general == 2 and mentak.excess == 0
    assert sol.general == 1 and sol.excess == 1


def test_breakthrough_gained_mid_move_and_mid_combat() -> None:
    """Same board, flags flipped between actions: the new numbers apply from then on."""
    grid = _grid()
    state = _mentak_state(unlocked=False, from_pos="203")
    state.systems["000"] = SystemState(position="000", system_id="x")
    cargo2 = [CargoPickup("infantry", 2, "space", "203")]
    with pytest.raises(ValueError, match="[Cc]apacity"):
        movement.move_fleet(state, grid, REGISTRY, "203", {"cruiser": 1}, cargo2, "p1")
    state.players["p1"].breakthrough_unlocked = True  # gained between the two moves
    moved = movement.move_fleet(state, grid, REGISTRY, "203", {"cruiser": 1}, cargo2, "p1")
    assert moved.systems["000"].space_units["p1"].get("infantry") == 2

    # Mid-combat: a locked Mentak's retreat capacity becomes 2 once unlocked.
    rolled = _rolled_retreat_state(unlocked=False)
    assert retreat.retreat_load(rolled, REGISTRY, "000", "p2").capacity == 1
    rolled.players["p2"].breakthrough_unlocked = True
    assert retreat.retreat_load(rolled, REGISTRY, "000", "p2").capacity == 2


def test_route_cargo_and_preview_use_corsair_capacity() -> None:
    """The route preview (movement_route) and its cargo list read the Corsair's 2."""
    grid = _grid()
    state = _mentak_state(unlocked=True, from_pos="203")
    report = movement_route.route_report(state, grid, REGISTRY, "203", ["202"], "p1")
    assert report.route == ["203", "202", "101", "000"]
    (ship,) = [s for s in report.ships if s.base_type == "cruiser"]
    assert ship.capacity == 2 and ship.reachable
    cargo = movement.route_cargo(state, REGISTRY, report.route, "p1")
    picked = {(c.base_type, c.count, c.capacity_used) for c in cargo}
    assert ("infantry", 2, 1) in picked


# --- Eidolon Maximum


def _naaz_state(*, unlocked: bool, flipped: bool) -> GameState:
    player = PlayerState(
        player_id="p1", color="red", faction="naaz",
        breakthrough_unlocked=unlocked, breakthrough_flipped=flipped,
    )
    return GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        active_system="000",
        tactical_step=TacticalStep.MOVEMENT,
        players={"p1": player},
        systems={
            "101": SystemState(
                position="101", system_id="x", space_units={"p1": {"mech": 1}}
            )
        },
    )


def test_eidolon_maximum_moves_only_when_flipped() -> None:
    body = {
        "faction": "naaz",
        "fromPosition": "101",
        "ships": [{"baseType": "mech", "count": 1}],
        "cargo": [],
        "route": ["101", "000"],
    }
    moved = _client(_naaz_state(unlocked=True, flipped=True)).post(
        "/tactical/move", json=body
    )
    assert moved.status_code == 200, moved.text
    for unlocked, flipped in ((True, False), (False, False)):
        refused = _client(_naaz_state(unlocked=unlocked, flipped=flipped)).post(
            "/tactical/move", json=body
        )
        assert refused.status_code == 422, (unlocked, flipped, refused.text)


def test_eidolon_flipped_on_same_board() -> None:
    """Flip the card mid-game on the same board: the mech starts moving as a ship."""
    grid = _grid()
    state = _naaz_state(unlocked=True, flipped=False)
    state.systems["000"] = SystemState(position="000", system_id="x")
    ok, _reason = movement.can_move(state, grid, REGISTRY, "101", "mech", "p1")
    assert not ok
    state.players["p1"].breakthrough_flipped = True
    ok, reason = movement.can_move(state, grid, REGISTRY, "101", "mech", "p1")
    assert ok, reason
    moved = movement.move_fleet(state, grid, REGISTRY, "101", {"mech": 1}, [], "p1")
    assert moved.systems["000"].space_units["p1"].get("mech") == 1


def test_eidolon_maximum_name_and_fleet_pool() -> None:
    flipped = _naaz_state(unlocked=True, flipped=True)
    assert fleet_pool.unit_name(flipped, REGISTRY, "p1", "mech") == "Eidolon Maximum"
    assert fleet_pool.fleet_report(flipped, "101", "p1", REGISTRY).ships == {"mech": 1}
    locked = _naaz_state(unlocked=True, flipped=False)
    assert fleet_pool.unit_name(locked, REGISTRY, "p1", "mech") != "Eidolon Maximum"
    assert fleet_pool.fleet_report(locked, "101", "p1", REGISTRY).ships == {}


def test_breakthrough_unit_names_in_fleet_pool() -> None:
    state = _mentak_state(unlocked=True)
    assert fleet_pool.unit_name(state, REGISTRY, "p1", "cruiser") == "Corsair"
    from src.core import capture

    with bound_registry(REGISTRY):
        assert "Corsair" in capture.unit_label(state, "p1", "cruiser", 1)


# --- Cost: HEAD behaviour pinned (Q-1 open; unchanged behaviour, green on HEAD) -------------------


def test_eidolon_cost_matches_head_at_every_reader() -> None:
    """Q-1 pin: where HEAD read the mech's cost (2), it still does - Scuttle's reader
    (``fleet_pool.unit_cost``), the production order cost, and the production help listing.
    The Corsair's cost is 2 before and after (Cruiser II and Corsair both print 2)."""
    flipped = _naaz_state(unlocked=True, flipped=True)
    # Scuttle gain reads fleet_pool.unit_cost (hooks/action_cards_units).
    assert fleet_pool.unit_cost(flipped, REGISTRY, "p1", "mech") == 2.0
    # Production order cost (printed and payable) for one mech.
    orders = [production.ProductionOrder("mech", 1)]
    assert production.printed_order_cost(flipped, REGISTRY, "p1", orders) == 2.0
    assert production.order_cost(flipped, REGISTRY, "p1", orders) == 2.0
    # The mech is still OFFERED for production at HEAD cost, now under its variant's name.
    help_units = {u.base_type: u for u in tactical.production_help(
        flipped, REGISTRY, "p1").units}
    assert "mech" in help_units
    assert help_units["mech"].cost == 2.0
    # Corsair cost unchanged.
    corsair = _mentak_state(unlocked=True)
    assert fleet_pool.unit_cost(corsair, REGISTRY, "p1", "cruiser") == 2.0
    assert production.printed_order_cost(
        corsair, REGISTRY, "p1", [production.ProductionOrder("cruiser", 1)]
    ) == 2.0
    # Capacity's variant reader (its cost feeds the cheapest-removal ordering; a flipped
    # mech itself sits in the fleet pool, so it never reaches the report's cargo dict).
    assert capacity._variant_value(REGISTRY, flipped.players["p1"], "mech")[2] == 2.0  # noqa: SLF001
    # Cabal's agent options: at commodity value 1 the mech (HEAD cost 2) is NOT offered;
    # at 2 it is. (Attempt-1 cost 0 would offer it at both values.)
    from src.core.hooks.factions import cabal

    flipped.players["p2"] = PlayerState(player_id="p2", color="blue", faction="cabal")
    flipped.players["p1"].commodity_value = 1
    with bound_registry(REGISTRY):
        assert "mech" not in {o["value"] for o in cabal._agent_options(flipped, "p2", "p1")}
        flipped.players["p1"].commodity_value = 2
        assert "mech" in {o["value"] for o in cabal._agent_options(flipped, "p2", "p1")}
    # Ghost's splicer auto-pick ranks by cost (an Eidolon Maximum itself is a mech base
    # type, never a splicer target; the Corsair pins this reader): damaged Corsair
    # (cost 2) beats damaged destroyer (cost 1) as the auto pick.
    from src.core import damage
    from src.core.hooks.factions import ghost
    from tests.factions.test_ghost import LODOR, _combat
    from tests.factions.test_ghost import _state as _ghost_state

    gstate = _ghost_state(REGISTRY)
    defender = gstate.players["p2"]
    defender.faction = "mentak"
    defender.technologies = ["cr2"]
    defender.breakthrough_unlocked = True
    _combat(gstate, LODOR, {"cruiser": 1, "destroyer": 1})
    damage.set_damaged(gstate.systems[LODOR], "space", "p2", "cruiser", 1)
    damage.set_damaged(gstate.systems[LODOR], "space", "p2", "destroyer", 1)
    inputs = ghost.splicer_inputs(gstate, REGISTRY, "p1", {})
    assert inputs[0]["auto"] == "cruiser:damaged"
    # Engine readers: evaluate, legal_tactical's _unit_cost, prescore's production score.
    from types import SimpleNamespace

    from src.engine.actions import EngineContext
    from src.engine.evaluate import _unit_cost as _eval_unit_cost
    from src.engine.legal_tactical import _unit_cost as _lt_unit_cost
    from src.engine.prescore import _Scorer

    ctx = EngineContext(registry=REGISTRY, grid=HexGrid())
    naaz = flipped.players["p1"]
    assert _eval_unit_cost(ctx, naaz, "mech") == 2.0
    assert _lt_unit_cost(REGISTRY, "naaz", [], "mech") == 2.0
    item = SimpleNamespace(base_type="mech", count=1)
    scorer = _Scorer(flipped, ctx, "p1")
    assert scorer._production_score(cast(Any, None), [item]) == 2.0  # noqa: SLF001


def test_production_help_shows_breakthrough_variant_at_head_cost() -> None:
    """RED on HEAD: the help listing shows the breakthrough variant (id/name/capacity)
    while its cost stays the HEAD cost (see the pin test above)."""
    flipped = _naaz_state(unlocked=True, flipped=True)
    help_units = {u.base_type: u for u in tactical.production_help(
        flipped, REGISTRY, "p1").units}
    assert help_units["mech"].unit_id == "naaz_voltron"
    assert help_units["mech"].cost == 2.0
    corsair = _mentak_state(unlocked=True)
    corsair_help = {u.base_type: u for u in tactical.production_help(
        corsair, REGISTRY, "p1").units}
    assert corsair_help["cruiser"].unit_id == "mentak_cruiser3"
    assert corsair_help["cruiser"].capacity == 2


# --- Retreat


def test_scuttle_gives_head_cost_for_eidolon_maximum() -> None:
    """Scuttle (real card play): scuttling the flipped Eidolon Maximum gains the HEAD
    cost of the mech under it (2 TG), not 0. Pin of unchanged behaviour."""
    from src.core import action_cards

    state = _naaz_state(unlocked=True, flipped=True)
    state.players["p1"].private.action_cards = ["scuttle"]
    state.players["p1"].trade_goods = 0
    new, implemented = action_cards.play_action_card(
        state, REGISTRY, "p1", "scuttle",
        {"ships": [{"position": "101", "base_type": "mech"}]},
    )
    assert implemented
    assert new.players["p1"].trade_goods == 2
    assert not new.systems["101"].space_units.get("p1", {}).get("mech")


def _rolled_retreat_state(*, unlocked: bool) -> GameState:
    """Combat in 000: p1 (attacker) vs Mentak p2 with a full Corsair; p2 announced retreat."""
    grid = _grid()
    state = GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        active_system="000",
        tactical_step=TacticalStep.SPACE_COMBAT,
        seating_order=["p1", "p2"],
        players={
            "p1": PlayerState(player_id="p1", color="p1"),
            "p2": PlayerState(
                player_id="p2", color="blue", faction="mentak",
                technologies=["cr2"], breakthrough_unlocked=unlocked,
            ),
        },
        systems={
            "000": SystemState(
                position="000", system_id="18",
                space_units={
                    "p1": {"cruiser": 2},
                    "p2": {"cruiser": 1, "infantry": 2},
                },
            ),
            "101": SystemState(
                position="101", system_id="20",
                space_units={"p2": {"destroyer": 1}},
            ),
        },
        rng_seed=1,
    )
    from src.core import triggers

    started = battle.start_combat(state, grid, REGISTRY)
    current = started
    # Mentak's Ambush offer opens first; decline every start-of-combat offer.
    while current.pending_offers:
        offer = current.pending_offers[0]
        current = triggers.decline_offer(current, offer.player_id, offer.id)
    current = battle.resume_parked(current, REGISTRY)
    while current.pending_window is not None:
        responder = current.pending_window.current_responder
        assert responder is not None
        current = battle.announce_retreat(
            current, grid, responder, announce=responder == "p2"
        )
    for seed in range(1, 600):
        candidate = current.clone()
        candidate.rng_seed = seed
        rolled = battle.roll_round(candidate, grid, REGISTRY)
        if rolled.pending_window is None:
            assert rolled.active_combat is not None
            assert rolled.active_combat.step is CombatStep.RETREAT
            return rolled
    raise AssertionError("no seed without hits")


def test_full_corsair_retreats_with_two_infantry() -> None:
    grid = _grid()
    rolled = _rolled_retreat_state(unlocked=True)
    load = retreat.retreat_load(rolled, REGISTRY, "000", "p2")
    assert load.capacity == 2
    cargo = [CargoPickup("infantry", 2)]
    done = battle.retreat_from_combat(rolled, grid, REGISTRY, "p2", "101", cargo=cargo)
    moved = done.systems["101"].space_units["p2"]
    assert moved.get("infantry") == 2 and moved.get("cruiser") == 1

    # Without the breakthrough the same retreat load is illegal (capacity 1).
    locked = _rolled_retreat_state(unlocked=False)
    assert retreat.retreat_load(locked, REGISTRY, "000", "p2").capacity == 1
    with pytest.raises(ValueError, match="capacity|Capacity|retreat"):
        battle.retreat_from_combat(locked, grid, REGISTRY, "p2", "101", cargo=cargo)


# --- Hooks that read capacity through the threaded helpers (RED on HEAD for Corsair)


def test_crimson_swap_transports_two_infantry_on_corsair() -> None:
    """Ahk Ravin (Crimson agent): the swapped Corsair carries its 2 capacity."""
    from src.core.hooks.factions import crimson
    from tests.factions.test_crimson import FAR, VEFUT, _swap_state

    state = _swap_state()
    player = state.players["p2"]
    player.faction = "mentak"
    player.technologies = ["cr2"]
    player.breakthrough_unlocked = True
    state.systems[FAR].space_units.setdefault("p2", {})["infantry"] = 2

    crimson.resolve_swap(
        state, "p1", "p2", (VEFUT, "carrier"), (FAR, "cruiser"),
        [f"{FAR}|space|infantry|0", f"{FAR}|space|infantry|1"],
    )
    assert state.systems[VEFUT].space_units["p2"].get("infantry") == 2
    assert state.systems[VEFUT].space_units["p2"].get("cruiser") == 1


def test_rescue_transports_two_infantry_on_corsair() -> None:
    """Rescue action card: a rescued Corsair brings 2 infantry into the active system."""
    from tests import test_reactions_tactical as rt

    grid = _grid()
    state = rt._state({"p1": ["rescue"], "p2": ["rescue"]})
    state.active_system = "000"
    player = state.players["p2"]
    player.faction = "mentak"
    player.technologies = ["cr2"]
    player.breakthrough_unlocked = True
    state.systems["000"] = SystemState(
        position="000", system_id="18", command_tokens=["p1"],
        space_units={"p2": {"cruiser": 1}},
    )
    state.systems["101"] = SystemState(
        position="101", system_id="20", space_units={"p1": {"destroyer": 1}}
    )
    state.systems["104"] = SystemState(
        position="104", system_id="21",
        space_units={"p2": {"cruiser": 1, "infantry": 2}},
    )
    moved = movement.move_fleet(state, grid, REGISTRY, "101", {"destroyer": 1}, {}, "p1")
    new = rt._play(moved, REGISTRY, "p2", "rescue",
                   {"from": "104", "base_type": "cruiser", "carry_infantry": 2})
    assert new.systems["000"].space_units["p2"].get("infantry") == 2
    with pytest.raises(ValueError):
        rt._play(moved, REGISTRY, "p2", "rescue",
                 {"from": "104", "base_type": "cruiser", "carry_infantry": 3})


def test_naalu_foresight_capacity_follows_ships() -> None:
    """Foresight (Naalu): capacity is the moving ships' - with Cruiser II (cr2) it is
    cruiser 1 + carrier 4 = 5, so mech + 4 infantry fit. Pin of the threaded helper."""
    from tests.factions.test_naalu import _accept, _foresight_state, _p2_moved

    state = _foresight_state()
    state.players["p1"].technologies = ["cr2"]
    state.systems["102"].space_units["p1"]["infantry"] = 5
    moved = _p2_moved(state)
    after = _accept(moved, "p1", "Foresight",
                    {"destination": "103", "carry_mech": 1, "carry_infantry": 4})
    assert after.systems["103"].space_units["p1"].get("infantry") == 4


@contextmanager
def _bound_grid(grid: HexGrid) -> Iterator[None]:
    from src.core import board_graph

    previous = board_graph.grid_provider()  # noqa: SLF001
    board_graph.bind_grid_provider(lambda: grid)
    try:
        yield
    finally:
        board_graph.bind_grid_provider(previous)


def test_fleet_logistics_pax_moves_corsair_with_cargo() -> None:
    """PAX Fleet Logistics ACTION: the form caps cargo at the Corsair's 2 and the
    applied move lands ship + 2 infantry in the destination."""
    from src.core import technology_abilities

    pax = StaticDataRegistry(content_set=variants.PAX)
    player = PlayerState(
        player_id="p1", color="red", faction="mentak", technologies=["cr2", "fl"],
        breakthrough_unlocked=True, trade_goods=2,
    )
    state = GameState(
        phase=Phase.ACTION, active_player_id="p1", players={"p1": player},
        systems={
            "000": SystemState(
                position="000", system_id="19",
                space_units={"p1": {"cruiser": 1, "infantry": 2}},
            ),
            "101": SystemState(
                position="101", system_id="20", space_units={"p1": {"destroyer": 1}}
            ),
        },
    )
    with bound_registry(pax), _bound_grid(_grid()):
        info = technology_abilities.form(state, pax, "p1", "fl")
        cargo_fields = [f for f in info["inputs"] if f.get("key") == "cargo"]
        assert cargo_fields and cargo_fields[0]["max"] == 2
        technology_abilities.run_action_effect(
            state, pax, "p1", "fl",
            {"move": "000|cruiser|101", "cargo": ["000|infantry|0", "000|infantry|1"],
             "planets": [], "trade_goods": 1},
        )
    dest = state.systems["101"].space_units["p1"]
    assert dest.get("cruiser") == 1 and dest.get("infantry") == 2


# --- Destruction survivor naming (RED on HEAD)


def test_survivor_form_names_the_corsair() -> None:
    """The save-a-ship form lists the owner's variant ("Corsair"), not "Cruiser"."""
    state = _mentak_state(unlocked=True)
    ctx = {
        "site": destruction.SITE_DESTROY, "kind": "ship", "position": "103",
        "losses": [{"base_type": "cruiser", "plain": 1}],
    }
    form = destruction.survivors_form(state, REGISTRY, "p1", ctx)
    labels = [str(o.get("label")) for f in form for o in f.get("options", [])]
    assert labels and labels[0].startswith("Corsair"), labels


# --- Save / load (real serializer)


def test_save_and_load_keeps_breakthrough_numbers() -> None:
    state = _mentak_state(unlocked=True)
    restored = GameState.model_validate_json(state.model_dump_json())
    assert restored.players["p1"].breakthrough_unlocked is True
    report = capacity.capacity_report(restored, REGISTRY, "103", "p1")
    assert report.general == 2 and report.excess == 0

    naaz = _naaz_state(unlocked=True, flipped=True)
    restored_naaz = GameState.model_validate_json(naaz.model_dump_json())
    assert restored_naaz.players["p1"].breakthrough_flipped is True
    assert fleet_pool.unit_name(restored_naaz, REGISTRY, "p1", "mech") == "Eidolon Maximum"


# --- Bots: offered legal moves and acceptance (RED on HEAD)


def test_bot_legal_moves_offer_and_accept_full_corsair() -> None:
    """The bot's legal-action catalog offers the full-Corsair move (2 infantry) and
    ``apply_and_settle`` accepts it; before the breakthrough only 1 infantry is offered."""
    from src.engine.actions import EngineContext, apply_and_settle
    from src.engine.legal import legal_actions
    from src.engine.observation import observe

    grid = _grid()
    ctx = EngineContext(registry=REGISTRY, grid=grid)

    def offers(state: GameState) -> list[Any]:
        return [
            a for a in legal_actions(observe(state, ctx, "p1"), ctx)
            if a.kind == "tactical_move" and a.ships == {"cruiser": 1}
        ]

    full = _mentak_state(unlocked=True, from_pos="203")
    full.systems["000"] = SystemState(position="000", system_id="x")
    moves = offers(full)
    assert any(
        [(c.base_type, c.count) for c in a.cargo] == [("infantry", 2)] for a in moves
    )
    for action in moves:
        apply_and_settle(full, ctx, action)  # every offered move is accepted

    locked = _mentak_state(unlocked=False, from_pos="203")
    locked.systems["000"] = SystemState(position="000", system_id="x")
    locked_moves = offers(locked)
    assert all(
        sum(c.count for c in a.cargo if c.base_type == "infantry") <= 1
        for a in locked_moves
    )
    assert locked_moves  # the 1-infantry move is still offered


# --- Parity: unlocking changes only the breakthrough unit (item 4)


def _numbers(unit: Any) -> tuple[Any, ...]:
    return (
        unit.id, unit.move_value, unit.capacity_value, unit.capacity_used, unit.cost,
        unit.combat_hits_on, unit.combat_die_count, unit.production_value,
        unit.sustain_damage,
    )


def test_breakthrough_unlock_changes_only_its_own_unit() -> None:
    techs = [t for t in REGISTRY.technologies if isinstance(t, str)]
    base_types = sorted({u.base_type for u in REGISTRY.units.values()})
    breakthrough_pair = {("mentak", "cruiser"), ("naaz", "mech")}
    for faction in sorted(REGISTRY.factions):
        locked = PlayerState(player_id="p1", color="red", faction=faction, technologies=techs)
        flipped = PlayerState(
            player_id="p1", color="red", faction=faction, technologies=techs,
            breakthrough_unlocked=True, breakthrough_flipped=True,
        )
        for base_type in base_types:
            if (faction, base_type) in breakthrough_pair:
                continue
            before = player_variant(REGISTRY, locked, base_type)
            after = player_variant(REGISTRY, flipped, base_type)
            assert (before.id if before else None) == (after.id if after else None), (
                faction, base_type,
            )
            if before is not None and after is not None:
                assert _numbers(before) == _numbers(after), (faction, base_type)


def test_breakthrough_units_fixed_numbers_from_assets() -> None:
    """Fixed expectations from assets/data (Corsair / Eidolon Maximum printed numbers)."""
    mentak = PlayerState(
        player_id="p1", color="red", faction="mentak", technologies=["cr2"],
        breakthrough_unlocked=True,
    )
    corsair = player_variant(REGISTRY, mentak, "cruiser")
    assert corsair is not None and corsair.id == "mentak_cruiser3"
    assert (corsair.move_value, corsair.capacity_value, corsair.cost,
            corsair.combat_hits_on) == (3, 2, 2.0, 6)
    mentak_locked = PlayerState(
        player_id="p1", color="red", faction="mentak", technologies=["cr2"],
    )
    cruiser2 = player_variant(REGISTRY, mentak_locked, "cruiser")
    assert cruiser2 is not None and cruiser2.id == "cruiser2"
    assert (cruiser2.move_value, cruiser2.capacity_value, cruiser2.cost) == (3, 1, 2.0)

    naaz = PlayerState(
        player_id="p1", color="red", faction="naaz",
        breakthrough_unlocked=True, breakthrough_flipped=True,
    )
    eidolon = player_variant(REGISTRY, naaz, "mech")
    assert eidolon is not None and eidolon.id == "naaz_voltron"
    assert (eidolon.move_value, eidolon.combat_hits_on, eidolon.combat_die_count,
            eidolon.sustain_damage, eidolon.cost) == (3, 4, 4, True, None)
    naaz_locked = PlayerState(player_id="p1", color="red", faction="naaz")
    mech = player_variant(REGISTRY, naaz_locked, "mech")
    assert mech is not None and mech.id == "naaz_mech"
    assert (mech.move_value, mech.cost) == (None, 2.0)


# --- Guard (step 3): no src call may drop the breakthrough flags


def _flag_offenders(
    source: str, *, exempt_functions: frozenset[str] = frozenset()
) -> list[str]:
    """Line numbers of ``resolve_unit_variant`` calls in ``source`` that drop the
    breakthrough flags: missing flags, untrusted starred args, or a literal ``False``
    flag. A literal ``False`` is allowed ONLY in the no-player branch (the ``else`` of
    ``x is not None``, the body of ``x is None``) or inside an exempt named function
    (the central readers in combat.py - not the whole file). Trusted star:
    ``*breakthrough_flags(...)``."""
    tree = ast.parse(source)
    aliases = {"resolve_unit_variant"}
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            for alias in node.names:
                if alias.name == "resolve_unit_variant":
                    aliases.add(alias.asname or alias.name)

    def is_resolve_call(node: ast.AST) -> bool:
        if not isinstance(node, ast.Call):
            return False
        if isinstance(node.func, ast.Name):
            return node.func.id in aliases
        return isinstance(node.func, ast.Attribute) and node.func.attr == "resolve_unit_variant"

    def is_trusted_star(arg: ast.expr) -> bool:
        if not isinstance(arg, ast.Starred) or not isinstance(arg.value, ast.Call):
            return False
        fn = arg.value.func
        return (isinstance(fn, ast.Name) and fn.id == "breakthrough_flags") or (
            isinstance(fn, ast.Attribute) and fn.attr == "breakthrough_flags"
        )

    def none_test_kind(test: ast.expr) -> str | None:
        if (
            isinstance(test, ast.Compare) and len(test.ops) == 1
            and len(test.comparators) == 1
            and isinstance(test.comparators[0], ast.Constant)
            and test.comparators[0].value is None
            and isinstance(test.left, ast.Name)
        ):
            if isinstance(test.ops[0], ast.Is):
                return "is_none"
            if isinstance(test.ops[0], ast.IsNot):
                return "is_not_none"
        return None

    def _is_false(expr: ast.expr | None) -> bool:
        return isinstance(expr, ast.Constant) and expr.value is False

    offenders: list[str] = []

    def visit(node: ast.AST, allow_false: bool, funcs: tuple[str, ...]) -> None:
        if is_resolve_call(node):
            assert isinstance(node, ast.Call)
            keywords = {kw.arg: kw.value for kw in node.keywords}
            flags_kw = {"breakthrough_unlocked", "breakthrough_flipped"}
            starred_ok = all(
                (not isinstance(a, ast.Starred)) or is_trusted_star(a) for a in node.args
            )
            has_trusted_star = any(is_trusted_star(a) for a in node.args)
            ok_missing = flags_kw <= set(keywords) or len(node.args) >= 6 or has_trusted_star
            literal_false = any(
                _is_false(node.args[i]) for i in (4, 5) if len(node.args) > i
            ) or any(_is_false(keywords.get(k)) for k in flags_kw)
            exempt = any(fn in exempt_functions for fn in funcs)
            forbidden_literal = literal_false and not allow_false and not exempt
            if not starred_ok or not ok_missing or forbidden_literal:
                offenders.append(str(getattr(node, "lineno", "?")))
            return
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for stmt in node.body:
                visit(stmt, False, (*funcs, node.name))
            return
        if isinstance(node, ast.IfExp):
            kind = none_test_kind(node.test)
            body_allow = True if kind == "is_none" else False if kind else allow_false
            else_allow = True if kind == "is_not_none" else False if kind else allow_false
            visit(node.test, allow_false, funcs)
            visit(node.body, body_allow, funcs)
            visit(node.orelse, else_allow, funcs)
            return
        if isinstance(node, ast.If):
            kind = none_test_kind(node.test)
            body_allow = True if kind == "is_none" else False if kind else allow_false
            else_allow = True if kind == "is_not_none" else False if kind else allow_false
            visit(node.test, allow_false, funcs)
            for stmt in node.body:
                visit(stmt, body_allow, funcs)
            for stmt in node.orelse:
                visit(stmt, else_allow, funcs)
            return
        for child in ast.iter_child_nodes(node):
            visit(child, allow_false, funcs)

    visit(tree, False, ())
    return offenders


def test_no_src_call_drops_breakthrough_flags() -> None:
    src = Path(__file__).resolve().parent.parent / "src"
    offenders: list[str] = []
    for path in sorted(src.rglob("*.py")):
        # Only the named central readers in combat.py may use literal False pairs
        # (player_variant's no-player branch, cost_variant_for's Q-1 reader).
        exempt = (
            frozenset({"player_variant", "cost_variant_for", "cost_variant"})
            if path.name == "combat.py" else frozenset()
        )
        for line in _flag_offenders(
            path.read_text(encoding="utf-8-sig"), exempt_functions=exempt
        ):
            offenders.append(f"{path.relative_to(src)}:{line}")
    assert offenders == []


def test_guard_rejects_dropped_flag_forms() -> None:
    """Each dropped-flag form is rejected on a snippet; the trusted forms are accepted."""
    rejected = [
        # bare 4-arg call
        "resolve_unit_variant(r, f, [], 'cruiser')",
        # keyword flags missing one
        "resolve_unit_variant(r, f, [], 'cruiser', breakthrough_unlocked=x)",
        # attribute call
        "combat.resolve_unit_variant(r, f, [], 'cruiser')",
        # import alias
        "from src.core.combat import resolve_unit_variant as ruv\nruv(r, f, [], 'cruiser')",
        # untrusted starred args
        "resolve_unit_variant(r, f, t, 'cruiser', *rest)",
        # literal False flags in a plain call
        "resolve_unit_variant(r, f, t, 'cruiser', False, False)",
        "resolve_unit_variant(r, f, t, 'cruiser',"
        " breakthrough_unlocked=False, breakthrough_flipped=y)",
    ]
    for snippet in rejected:
        assert _flag_offenders(snippet), snippet
    accepted = [
        "resolve_unit_variant(r, f, t, 'cruiser', unlocked, flipped)",
        "resolve_unit_variant(r, f, t, 'cruiser', *breakthrough_flags(p))",
        "player_variant(r, p, 'cruiser') if p is not None else"
        " resolve_unit_variant(r, f, t, 'cruiser', False, False)",
    ]
    for snippet in accepted:
        assert not _flag_offenders(snippet), snippet
    # The combat.py exemption is by named function, not by file: the same literal-False
    # body is accepted inside cost_variant_for and rejected inside any other function.
    central = (
        "def cost_variant_for(r, f, t):"
        "\n    return resolve_unit_variant(r, f, t, 'cruiser', False, False)"
    )
    assert not _flag_offenders(central, exempt_functions=frozenset({"cost_variant_for"}))
    other = central.replace("cost_variant_for", "other_reader")
    assert _flag_offenders(other, exempt_functions=frozenset({"cost_variant_for"}))
