"""R_hyperlanes notes/1.2: the seven-/eight-player alternate setups designate the board edge.

"Only the system tiles designated as 'Ring 3' and home systems are on the edge of the game board,
along with the Creuss home system and the wormhole nexus." (``core/board_edge``, RULES.md 2.)
"""

from __future__ import annotations

import pytest

from src.api.routers.game import _OFF_BOARD_HEX
from src.core import board_edge, objective_progress
from src.core.game_state import GameState, Phase, PlayerState, SystemState
from src.core.hex_grid import HexGrid
from src.core.positions import load_positions
from src.core.registry import StaticDataRegistry
from src.core.state_grid import grid_from_state
from tests.rulings import ruling

_SYSTEM = "19"


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


def _state(positions: list[str], ring: int | None, **units: dict[str, dict[str, int]]) -> GameState:
    systems = {
        pos: SystemState(position=pos, system_id=_SYSTEM, space_units=units.get(f"s{pos}", {}))
        for pos in positions
    }
    return GameState(
        phase=Phase.STATUS,
        active_player_id="p1",
        seating_order=["p1", "p2"],
        players={
            "p1": PlayerState(player_id="p1", color="red"),
            "p2": PlayerState(player_id="p2", color="blue", home_position="402"),
        },
        systems=systems,
        board_edge_ring=ring,
    )


def _board() -> list[str]:
    coords = load_positions()
    return [p for p in coords if p.isdigit() and board_edge.position_ring(p) in (0, 1, 2, 3)] + [
        "401",
        "402",
    ]


def test_position_ring() -> None:
    assert board_edge.position_ring("000") == 0
    assert board_edge.position_ring("301") == 3
    assert board_edge.position_ring("1012") == 10
    assert board_edge.position_ring("tl") is None


@ruling("R_hyperlanes/notes/1.2")
def test_ring_three_designation_replaces_the_geometric_edge(registry: StaticDataRegistry) -> None:
    geometric = grid_from_state(_state(_board(), None), registry)
    assert geometric.is_edge("401")  # outermost tile: geometric edge
    designated = grid_from_state(_state(_board(), 3), registry)
    ring3 = [p for p in designated.positions if board_edge.position_ring(p) == 3]
    assert ring3 and all(designated.is_edge(p) for p in ring3)
    assert not designated.is_edge("401")  # outside Ring 3 and not a home system
    assert designated.is_edge("402")  # a home system is on the edge
    assert not designated.is_edge("201") and not designated.is_edge("000")


@ruling(
    "R_hyperlanes/notes/1.2",
    "C_objectives/control-the-borderlands/6.2",
    "C_objectives/populate-the-outer-rim/6.2",
)
def test_creuss_home_and_nexus_are_edge_and_objectives_follow(registry: StaticDataRegistry) -> None:
    state = _state(
        _board(), 3, s301={"p1": {"cruiser": 1}}, s401={"p1": {"cruiser": 1}},
        s402={"p1": {"destroyer": 1}}, s201={"p1": {"destroyer": 1}},
    )
    state.systems["tr"] = SystemState(position="tr", system_id="51",
                                      space_units={"p1": {"destroyer": 1}})
    state.systems["tl"] = SystemState(position="tl", system_id="82b",
                                      space_units={"p1": {"destroyer": 1}})
    grid: HexGrid = grid_from_state(state, registry)
    grid.place_system("tr", "51", hex_override=_OFF_BOARD_HEX["tr"])  # Creuss home (off-board)
    grid.place_system("tl", "82b", hex_override=_OFF_BOARD_HEX["tl"])  # Wormhole Nexus
    board_edge.sync_grid(grid, state, registry)
    assert grid.is_edge("tr") and grid.is_edge("tl")
    for objective in ("control_borderlands", "outer_rim"):
        # 301 (Ring 3), 402 (p2's home), tr (Creuss home), tl (nexus); not 401 or 201.
        assert objective_progress.progress(state, registry, grid, "p1", objective) == 4
