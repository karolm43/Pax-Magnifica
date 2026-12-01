"""Retreat fixes from the ruling audit: gravity rift on retreat, wormhole loops.

Covers ``R_gravity_rift`` notes/8 (+8.1/8.2/8.4), ``R_space_combat`` notes/5.7, ``R_destroyed``
notes/1 and ``R_wormholes`` notes/4.3 (guard ``tests/test_ruling_coverage.py``). Every assertion
runs real engine functions on a built state; the dice come from the seedable RNG.
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import pytest

from src.core import board_graph, direct_move, movement, retreat, rules_hooks
from src.core.activity import derive_activity
from src.core.game_events import GameEvent, Moment
from src.core.game_state import GameState, Phase, PlayerState, SystemState, TacticalStep
from src.core.hex_grid import HexGrid
from src.core.movement import CargoPickup
from src.core.registry import StaticDataRegistry
from tests.rulings import ruling

_TILE = "19"  # Wellon: an ordinary system (no printed anomaly, no wormhole)
_RIFT_TILE = "41"  # Gravity Rift: the rift anomaly and nothing else
_POSITIONS = ("000", "101", "201")


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


@pytest.fixture(autouse=True)
def _bound(registry: StaticDataRegistry) -> Iterator[None]:
    rules_hooks.bind_registry(registry)
    board_graph.bind_grid_provider(None)
    yield
    board_graph.bind_grid_provider(None)


# ================================================================================= helpers


def _grid(
    *, rifts: tuple[str, ...] = (), wormholes: dict[str, list[str]] | None = None
) -> HexGrid:
    """``000 - 101 - 201`` in a line; ``rifts`` / ``wormholes`` mark the anomalous systems."""
    grid = HexGrid()
    for position in _POSITIONS:
        grid.place_system(
            position,
            _TILE,
            anomalies={"GRAVITY_RIFT"} if position in rifts else set(),
            wormholes=list((wormholes or {}).get(position, [])),
        )
    grid.build_edges()
    return grid


def _state(
    space: dict[str, dict[str, dict[str, int]]] | None = None,
    *,
    active: str | None = "000",
    techs: tuple[str, ...] = (),
    step: TacticalStep | None = TacticalStep.SPACE_COMBAT,
    system_ids: dict[str, str] | None = None,
) -> GameState:
    systems = {
        pos: SystemState(position=pos, system_id=(system_ids or {}).get(pos, _TILE))
        for pos in _POSITIONS
    }
    for position, by_player in (space or {}).items():
        for player_id, units in by_player.items():
            systems[position].space_units[player_id] = dict(units)
    return GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        active_system=active,
        tactical_step=step,
        seating_order=["p1", "p2"],
        players={
            "p1": PlayerState(
                player_id="p1", color="red", faction="sol", technologies=list(techs)
            ),
            "p2": PlayerState(player_id="p2", color="blue", faction="letnev"),
        },
        systems=systems,
        rng_seed=1,
    )


def _retreat_state(**space: int) -> GameState:
    """p1 fights in ``000`` (the rift) and may retreat to ``101``, where p1 has a destroyer."""
    return _state(
        {"000": {"p1": dict(space), "p2": {"cruiser": 1}}, "101": {"p1": {"destroyer": 1}}}
    )


def _dice(state: GameState) -> int:
    assert state.table_roll is not None, "a gravity rift roll must reach the table"
    return len(state.table_roll["dice"])


def _spy_removals(seen: list[str]) -> Any:
    """Records every UNIT_REMOVED / UNIT_DESTROYED emission (as ``test_rulings_map``)."""

    def _record(event: GameEvent) -> Any:
        return lambda *_args: seen.append(event.value)

    for event in (GameEvent.UNIT_REMOVED, GameEvent.UNIT_DESTROYED):
        rules_hooks.on_event(
            event, Moment.AFTER, rules_hooks.HookSource(rules_hooks.SOURCE_FACTION, "sol")
        )(_record(event))
    return seen


# ============================================================ retreating out of a gravity rift


@ruling("R_gravity_rift/notes/8", "R_gravity_rift/notes/8.2", "R_space_combat/notes/5.7")
def test_a_retreat_out_of_a_rift_rolls_for_every_moving_ship(
    registry: StaticDataRegistry,
) -> None:
    grid = _grid(rifts=("000",))
    base = _retreat_state(cruiser=2, carrier=1, infantry=1)
    ship_lost = False
    carrier_lost = False
    for seed in range(1, 80):
        state = base.clone()
        state.rng_seed = seed
        after, result = retreat.perform_retreat(state, grid, registry, "000", "p1", "101")
        # One die per moving ship: both cruisers and the carrier. The transported infantry
        # never rolls (R_gravity_rift rules-reference/2.1).
        assert _dice(after) == 3
        arrived = after.systems["101"].space_units.get("p1", {})
        left = after.systems["000"].space_units.get("p1", {})
        assert "cruiser" not in left and "carrier" not in left
        if result.lost:
            ship_lost = True
            assert result.removed  # the losses are reported to the battle log
        if "carrier" not in arrived:
            # notes/8.2: the transported infantry leaves the board with its ship.
            carrier_lost = True
            assert "infantry" not in arrived
            assert result.removed.get("infantry") == 1
        else:
            assert result.moved.get("carrier") == 1
    assert ship_lost and carrier_lost


@ruling("R_gravity_rift/notes/8.4")
def test_no_command_token_when_the_whole_fleet_is_lost(registry: StaticDataRegistry) -> None:
    grid = _grid(rifts=("000",))
    base = _retreat_state(cruiser=1)
    before = base.players["p1"].cc_reinf
    assert before > 0
    for seed in range(1, 80):
        state = base.clone()
        state.rng_seed = seed
        after, result = retreat.perform_retreat(state, grid, registry, "000", "p1", "101")
        if result.moved:
            continue
        assert result.lost
        assert not result.token_placed and result.token_from is None
        assert "p1" not in after.systems["101"].command_tokens
        assert after.players["p1"].cc_reinf == before
        assert "cruiser" not in after.systems["101"].space_units.get("p1", {})
        assert after.systems["101"].space_units.get("p1") == {"destroyer": 1}
        return
    pytest.fail("no seed removed the only retreating ship")


@ruling("R_gravity_rift/notes/8.1")
def test_a_fighter_ii_chooses_between_moving_itself_and_riding_a_ship(
    registry: StaticDataRegistry,
) -> None:
    grid = _grid(rifts=("000",))
    base = _state(
        {"000": {"p1": {"carrier": 1, "fighter": 2}, "p2": {"cruiser": 1}},
         "101": {"p1": {"destroyer": 1}}},
        techs=("ff2",),
    )
    # The choice exists (a ship provides capacity) and is the player's, never a default.
    assert retreat.retreat_load(base, registry, "000", "p1").fighter_choices == 2
    with pytest.raises(ValueError, match="Choose which units"):
        retreat.require_choices(base, registry, "000", "p1", "101", None, None)
    retreat.require_choices(base, registry, "000", "p1", "101", [], None)  # all move themselves

    # Declared as cargo: only the carrier rolls, both fighters arrive untested.
    carried = base.clone()
    carried.rng_seed = 1
    after, result = retreat.perform_retreat(
        carried, grid, registry, "000", "p1", "101", cargo=[CargoPickup("fighter", 2)]
    )
    assert _dice(after) == 1
    assert result.moved == {"carrier": 1, "fighter": 2}
    assert after.systems["101"].space_units["p1"] == {
        "destroyer": 1, "carrier": 1, "fighter": 2
    }

    # Moving themselves: each Fighter II has its own die (notes/8.2).
    themselves = base.clone()
    themselves.rng_seed = 1
    after, _result = retreat.perform_retreat(
        themselves, grid, registry, "000", "p1", "101", cargo=[]
    )
    assert _dice(after) == 3
    assert "fighter" not in after.systems["000"].space_units.get("p1", {})


@ruling("R_destroyed/notes/1", "R_gravity_rift/notes/3")
def test_a_rift_loss_on_a_retreat_is_removed_not_destroyed(
    registry: StaticDataRegistry,
) -> None:
    grid = _grid(rifts=("000",))
    base = _retreat_state(cruiser=1)
    seen: list[str] = []
    with rules_hooks.temporary_hooks():
        _spy_removals(seen)
        for seed in range(1, 80):
            state = base.clone()
            state.rng_seed = seed
            after, result = retreat.perform_retreat(state, grid, registry, "000", "p1", "101")
            if result.lost:
                break
        else:
            pytest.fail("no seed removed the retreating ship")
    assert GameEvent.UNIT_REMOVED.value in seen
    assert GameEvent.UNIT_DESTROYED.value not in seen
    assert "cruiser" not in after.systems["000"].space_units.get("p1", {})


@ruling("R_destroyed/notes/1")
def test_a_rift_loss_of_a_direct_move_is_removed_not_destroyed(
    registry: StaticDataRegistry,
) -> None:
    """``direct_move.apply_moves`` (Helix Protocol, Benediction) removes the same way."""
    state = _state(
        {"000": {"p1": {"cruiser": 1}}, "101": {"p1": {"destroyer": 1}}},
        active=None,
        system_ids={"000": _RIFT_TILE},  # a real rift tile: apply_moves rebuilds the grid
    )
    moves = {"101": {"000": {"cruiser": 1}}}
    seen: list[str] = []
    with rules_hooks.temporary_hooks():
        _spy_removals(seen)
        for seed in range(1, 80):
            candidate = state.clone()
            candidate.rng_seed = seed
            before = candidate.systems["101"].space_units.get("p1", {}).copy()
            direct_move.apply_moves(candidate, registry, "p1", moves, fighters_free=False)
            if candidate.systems["101"].space_units.get("p1") == before:
                # Losses happen in the destination: the cruiser left and never arrived.
                assert GameEvent.UNIT_REMOVED.value in seen
                assert GameEvent.UNIT_DESTROYED.value not in seen
                return
    pytest.fail("no seed removed the directly moved ship")


@ruling("R_gravity_rift/notes/8")
def test_the_activity_feed_reports_the_units_a_rift_took(registry: StaticDataRegistry) -> None:
    """A visible effect must reach the Activity feed (``core/activity.py``)."""
    grid = _grid(rifts=("000",))
    base = _retreat_state(cruiser=1)
    for seed in range(1, 80):
        state = base.clone()
        state.rng_seed = seed
        after, result = retreat.perform_retreat(state, grid, registry, "000", "p1", "101")
        if result.lost:
            break
    else:
        pytest.fail("no seed removed the retreating ship")
    entry = derive_activity("battle:retreat:p1:101", base, after)
    assert entry is not None
    assert any(
        fact.type == "units" and fact.player_id == "p1" and fact.value == "cruiser"
        and fact.delta == -1
        for fact in entry.facts
    )


# ============================================================== back and forth through a wormhole

@ruling("R_wormholes/notes/4.3")
def test_a_ship_may_loop_back_and_forth_through_a_wormhole(
    registry: StaticDataRegistry,
) -> None:
    grid = _grid(wormholes={"000": ["ALPHA"], "101": ["ALPHA"]})
    state = _state({"101": {"p1": {"cruiser": 1}}}, active="000", techs=("cr2",))
    loop = ["101", "000", "101", "000"]
    # Same systems, same length, but the wormhole is what makes the loop legal.
    assert movement.route_error(state, grid, loop, "p1", "cruiser") is None
    ok, reason = movement.can_move(
        state, grid, registry, "101", "cruiser", "p1", route=loop
    )
    assert ok, reason  # Cruiser II: move 3 for the 3 hops
    # "any number of times" - the route checker does not count the oscillation as a visit.
    many = ["101", "000", "101", "000", "101", "000"]
    assert movement.route_error(state, grid, many, "p1", "cruiser") is None
    # A move value that is too low still refuses the loop (R_wormholes notes/4.3 "if ... high
    # enough"): a plain cruiser has move 2.
    slow = _state({"101": {"p1": {"cruiser": 1}}}, active="000")
    assert movement.can_move(slow, grid, registry, "101", "cruiser", "p1", route=loop)[0] is False


@ruling("R_wormholes/notes/4.3")
def test_a_plain_revisit_is_still_illegal(registry: StaticDataRegistry) -> None:
    """Only a wormhole lets a route use the same systems again - a lane does not."""
    grid = _grid()
    state = _state({"101": {"p1": {"cruiser": 1}}}, active="000", techs=("cr2",))
    error = movement.route_error(state, grid, ["101", "000", "101", "000"], "p1", "cruiser")
    assert error == "The route cannot visit the same system twice."
