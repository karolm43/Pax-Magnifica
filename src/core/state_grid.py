"""Graf mapy odtwarzany ze STANU gry (dla efektów kart, które nie dostają ``HexGrid``).

Efekty kart akcji mają sygnaturę ``(state, registry, player_id, params)`` - bez siatki mapy.
Karty, którym potrzebne jest sąsiedztwo (sąsiedzi graczy, systemy przyległe), składają
tę samą siatkę co ``AppContext.current_grid``, ale z tego, co jest w ``GameState``:
współrzędne z tabeli pozycji AsyncTI4, wormhole i anomalie z rejestru, żetony wormhole,
portale The Fracture i strona Wormhole Nexus ze stanu.

⚠ ZAŁOŻENIE: system, którego nie ma w ``state.systems`` (nikt go nie dotknął, brak żetonu
frontier), nie jest w siatce. Sąsiedztwo graczy i tak wymaga obecności po obu stronach, a
żeton frontier zawsze leży w stanie, więc wynik zgadza się z siatką aplikacji. Kafli hyperlane
nie ma w stanie, więc ta siatka ich nie zna (siatka aplikacji - tak, RULES.md 2).
"""

from __future__ import annotations

from src.core import breaches, fracture, map_anomalies, nexus, tile_swap
from src.core.game_state import GameState
from src.core.hex_grid import HexGrid
from src.core.positions import load_positions
from src.core.registry import StaticDataRegistry


def sync_layers(
    grid: HexGrid, state: GameState, registry: StaticDataRegistry
) -> HexGrid:
    """Pushes every state-driven map layer into ``grid`` (MUTATES it) and returns it.

    The ONE list of layers both map readers use: ``AppContext.current_grid`` (the server) and
    ``simulate.Table`` (the arena and the bot playouts). A layer read from the wrong grid made
    the catalog and HTTP paths disagree on ``last_move.anomalies`` (T-0028); the caller must
    pass a grid it owns (``HexGrid.copy``), never a shared cache - ``cabal._grid`` syncs the
    gravity rift of a Dimensional Tear onto the grid it is handed.
    """
    from src.core import board_edge, board_graph  # lokalnie: board_graph -> rules_hooks -> hooki

    grid.sync_token_wormholes(board_graph.placed_wormholes(state))
    grid.sync_breaches(set(breaches.positions(state, breaches.ACTIVE)))
    grid.sync_linked_wormholes(board_graph.linked_wormhole_types(state))
    fracture.sync_grid(grid, state, registry)
    nexus.sync_grid(grid, state, registry)
    tile_swap.sync_grid(grid, state, registry)
    map_anomalies.sync_grid(grid, state)
    board_edge.sync_grid(grid, state, registry)
    return grid


def grid_from_state(state: GameState, registry: StaticDataRegistry) -> HexGrid:
    """Buduje ``HexGrid`` z systemów obecnych w ``state`` (czysta funkcja, nie mutuje stanu)."""
    coords = load_positions()
    grid = HexGrid()
    for position, system in state.systems.items():
        hex_coord = coords.get(position)
        if hex_coord is None:
            continue  # pozycje poza tabelą (np. kafle The Fracture) dokłada fracture.sync_grid
        definition = registry.systems.get(system.system_id)
        grid.place_system(
            position,
            system.system_id,
            wormholes=list(definition.wormholes) if definition is not None else [],
            anomalies=set(definition.anomalies) if definition is not None else set(),
            hex_override=hex_coord,
        )
    grid.build_edges()
    return sync_layers(grid, state, registry)
