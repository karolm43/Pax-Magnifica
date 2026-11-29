"""R_hyperlanes rulings: systems joined by lines across hyperlane tiles are adjacent.

Grids use the AsyncTI4 position table (``core/positions``) - the coordinates of the live map.
Lane matrices come from ``assets/data/hyperlanes.properties`` (``core/hyperlanes``):
``83a`` = one straight lane NE-SW, ``83b`` = lanes N-SE, N-S and NW-S.
"""

from __future__ import annotations

import pytest

from src.core import hyperlanes, movement_paths, space_cannon
from src.core.game_state import GameState, PlayerState, SystemState, TacticalStep
from src.core.hex_grid import HexGrid
from src.core.neighbors import neighbors_of
from src.core.positions import load_positions
from src.core.registry import StaticDataRegistry
from tests.rulings import ruling

_SYSTEM = "20"  # Vefut II - an ordinary one-planet system
_RING1 = ("101", "102", "103", "104", "105", "106")


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


def _grid(tiles: dict[str, str]) -> HexGrid:
    coords = load_positions()
    grid = HexGrid()
    for position, system_id in tiles.items():
        grid.place_system(position, system_id, hex_override=coords[position])
    grid.build_edges()
    return grid


def _across(position: str, side: int) -> str:
    """The board position across ``side`` (0 = N, clockwise) of ``position``."""
    coords = load_positions()
    target = hyperlanes.step(coords[position], side)
    return next(pos for pos, hexc in coords.items() if hexc == target)


def _ships(position: str, player: str, unit: str) -> SystemState:
    return SystemState(position=position, system_id=_SYSTEM, space_units={player: {unit: 1}})


def _lane_grid() -> HexGrid:
    """Hyperlane 83a (NE-SW) on 000, systems on ring 1: 102 (NE) and 105 (SW) are joined."""
    return _grid({"000": "83a", **{pos: _SYSTEM for pos in _RING1}})


def test_side_order_matches_ring_one() -> None:
    assert [_across("000", side) for side in range(6)] == list(_RING1)


@ruling(
    "R_hyperlanes/rules-reference/1", "R_hyperlanes/notes/2.4", "R_adjacency/rules-reference/4"
)
def test_systems_joined_by_a_lane_are_adjacent() -> None:
    grid = _lane_grid()
    assert grid.are_adjacent("102", "105")
    assert grid.link_kind("102", "105") == "hyperlane"
    assert "105" in grid.neighbors("102")
    # Not joined by a lane - only their own geometric neighbours.
    assert not grid.are_adjacent("101", "104")
    assert grid.link_kind("101", "102") == "adjacent"


@ruling("R_hyperlanes/rules-reference/1", "R_adjacency/rules-reference/4")
def test_a_line_across_several_hyperlane_tiles_joins_its_ends() -> None:
    far = _across("102", 1)  # the hex beyond a second NE-SW tile on 102
    grid = _grid({"000": "83a", "102": "83a", far: _SYSTEM, "105": _SYSTEM, "101": _SYSTEM})
    assert grid.link_kind("105", far) == "hyperlane"


@ruling("R_hyperlanes/rules-reference/2")
def test_hyperlane_tile_is_not_a_system() -> None:
    grid = _lane_grid()
    assert hyperlanes.is_hyperlane("83a") and not hyperlanes.is_hyperlane(_SYSTEM)
    assert grid.neighbors("000") == set()
    assert all("000" not in grid.neighbors(pos) for pos in _RING1)


@ruling("R_hyperlanes/notes/3")
def test_lanes_converging_at_one_edge_point_are_not_connected() -> None:
    grid = _grid({"000": "83b", **{pos: _SYSTEM for pos in _RING1}})
    # 83b: N-SE, N-S, NW-S. N=101, SE=103, S=104, NW=106.
    assert grid.link_kind("101", "103") == "hyperlane"
    assert grid.link_kind("101", "104") == "hyperlane"
    assert grid.link_kind("104", "106") == "hyperlane"
    # SE and NW lanes meet the others only at edge points - no line joins them.
    assert not grid.are_adjacent("103", "106")


@ruling("R_hyperlanes/notes/1", "R_hyperlanes/notes/1.1")
def test_side_touching_a_hyperlane_is_not_the_board_edge() -> None:
    # A system in the centre of a ring of hyperlanes is not on the edge of the board.
    grid = _grid({"000": _SYSTEM, **{pos: "83a" for pos in _RING1}})
    assert not grid.is_edge("000")


@ruling("R_hyperlanes/notes/2", "R_hyperlanes/notes/2.2")
def test_movement_crosses_a_hyperlane() -> None:
    grid = _lane_grid()
    state = GameState(
        players={"p1": PlayerState(player_id="p1", color="red")},
        systems={
            "102": _ships("102", "p1", "carrier"),
            "105": SystemState(position="105", system_id=_SYSTEM),
        },
    )
    path = movement_paths.shortest_legal_path(
        grid, state, "102", "105", "p1", can_enter_asteroids=False
    )
    assert path == ["102", "105"]


@ruling("R_hyperlanes/notes/2.3")
def test_players_across_a_hyperlane_are_neighbors() -> None:
    grid = _lane_grid()
    state = GameState(
        players={
            "p1": PlayerState(player_id="p1", color="red"),
            "p2": PlayerState(player_id="p2", color="blue"),
        },
        systems={
            "102": _ships("102", "p1", "carrier"),
            "105": _ships("105", "p2", "carrier"),
        },
    )
    assert neighbors_of("p1", state, grid) == {"p2"}


@ruling("R_hyperlanes/notes/2.1")
def test_deep_space_cannon_fires_across_a_hyperlane(registry: StaticDataRegistry) -> None:
    grid = _lane_grid()
    planet = registry.systems[_SYSTEM].planets[0]
    state = GameState(
        players={
            "p1": PlayerState(player_id="p1", color="red"),
            "p2": PlayerState(player_id="p2", color="blue", technologies=["pds2"]),
        },
        systems={
            "102": _ships("102", "p1", "cruiser"),
            "105": SystemState(
                position="105", system_id=_SYSTEM, planet_units={planet: {"p2": {"pds": 1}}}
            ),
        },
    )
    state.active_system = "102"
    state.active_player_id = "p1"
    state.tactical_step = TacticalStep.SPACE_CANNON
    shooters = space_cannon.offense_shooters(state, grid, registry, "p2")
    assert [s for s in shooters if s.remote]
