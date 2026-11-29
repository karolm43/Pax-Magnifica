"""Setup-specific board edge designation (RULES.md 2, R_hyperlanes notes/1.2).

By default the edge of the game board is geometric (``HexGrid.is_edge``): a system with a side
touching no tile. The seven- and eight-player alternate setups designate it instead:

    "When using the seven- and eight-player alternate setups, only the system tiles designated
    as 'Ring 3' and home systems are on the edge of the game board, along with the Creuss home
    system and the wormhole nexus." (R_hyperlanes notes/1.2)

``GameState.board_edge_ring`` holds that designation (set at game creation, ``None`` = geometric
edge). :func:`sync_grid` pushes the designated set into the ``HexGrid`` on every map read, so
every ``is_edge`` caller (Control the Borderlands, Populate the Outer Rim, Fracture) follows it.
"""

from __future__ import annotations

from src.core import board_graph
from src.core.game_state import GameState
from src.core.hex_grid import HexGrid
from src.core.nexus import NEXUS_ACTIVE_ID, NEXUS_LOCKED_ID
from src.core.registry import StaticDataRegistry

CREUSS_HOME_ID = "51"


def position_ring(position: str) -> int | None:
    """Ring of an AsyncTI4 ``RPP`` position (``301`` = 3); off-board slots -> ``None``."""
    if not position.isdigit() or len(position) < 3:
        return None
    return int(position[:-2])


def designated_edge(
    state: GameState, registry: StaticDataRegistry, grid: HexGrid
) -> frozenset[str] | None:
    """Positions on the board edge under the setup designation; ``None`` = geometric edge."""
    ring = state.board_edge_ring
    if ring is None:
        return None
    special = board_graph.home_system_ids(state, registry) | {
        CREUSS_HOME_ID,
        NEXUS_LOCKED_ID,
        NEXUS_ACTIVE_ID,
    }
    edge = set(board_graph.home_positions(state, registry))
    for position in grid.positions:
        if position_ring(position) == ring or grid.system_id_at(position) in special:
            edge.add(position)
    return frozenset(edge)


def sync_grid(grid: HexGrid, state: GameState, registry: StaticDataRegistry) -> None:
    """Sets the designated board edge in the grid from the state (``None`` = geometric)."""
    grid.sync_designated_edge(designated_edge(state, registry, grid))
