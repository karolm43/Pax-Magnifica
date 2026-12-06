"""Wymiana kafla systemu w trakcie gry (Nova Seed Muaat - RULES.md 62.13).

Kafel na pozycji zmienia się na inny (np. supernowa ``81``): ``SystemState.system_id`` i
``GameState.replaced_tiles`` trzymają nowy kafel, mapa (``HexGrid``) jest z nich synchronizowana
przez :func:`sync_grid` (jak strona Wormhole Nexus - ``core/nexus``). Kafel sprzed wymiany
pamięta mapa (``HexGrid.tile_originals``), więc Undo przywraca układ.

F_muaat Nova Seed 3: żetony dowodzenia, żeton frontier i jednostki gracza zostają na nowym
kaflu; pozostałe żetony (wormhole, Ion Storm, ingress, planety-żetony jak Mirage / Avernus)
przepadają. Planety starego kafla wychodzą z gry: tracą kontrolera, załączniki są purge.
Decyzja użytkownika (RULES.md 62.13): siły naziemne gracza z planet kafla trafiają do przestrzeni,
jego struktury z tych planet wracają do rezerwy.
"""

from __future__ import annotations

from src.core import breaches, control, exploration, faction_tokens, unit_ops
from src.core.game_state import GameState
from src.core.hex_grid import HexGrid
from src.core.registry import StaticDataRegistry
from src.core.system_planets import planets_of_system
from src.core.unit_catalog import is_structure
from src.core.unit_ops import UnitCause

_SPACE = "space"


def replace_tile(
    state: GameState, registry: StaticDataRegistry, position: str, system_id: str
) -> list[str]:
    """Wymienia kafel na ``position`` na ``system_id`` (MUTUJE ``state``). Zwraca usunięte planety.

    Jednostki na planetach trzeba zniszczyć wcześniej (wołający decyduje, czyje giną); tu
    zostają już tylko jednostki, które przechodzą na nowy kafel.

    Raises:
        ValueError: Nieznany system albo kafel.
    """
    system = state.systems.get(position)
    if system is None:
        raise ValueError(f"Unknown system {position}.")
    if system_id not in registry.systems:
        raise ValueError(f"Unknown system tile {system_id}.")
    planets = planets_of_system(state, registry, position)
    for planet in planets:
        for owner, units in list(system.planet_units.get(planet, {}).items()):
            for base_type, count in list(units.items()):
                if count <= 0:
                    continue
                if not is_structure(base_type, registry):
                    unit_ops.transfer_units(
                        state, system, planet, system, _SPACE, owner, base_type, count
                    )
                else:
                    unit_ops.remove_units(
                        state, system, planet, owner, base_type, count, UnitCause.REMOVED
                    )
        unit_ops.clear_planet(system, planet)
        if system.planet_owners.get(planet) is not None:
            control.set_planet_control(state, position, planet, None, registry)
        exploration.purge_planet_attachments(state, planet)
        # F_muaat: żetony sleeper wracają do Ul (RULES.md 61.6).
        faction_tokens.clear_zone(state, position, planet)
    faction_tokens.clear_zone(state, position, "space")
    breaches.clear(system)  # back to the Rebellion's supply, as faction tokens (62.28)
    system.added_planets = []
    system.destroyed_planets = []
    system.wormhole_tokens = []
    system.ion_storm = None
    system.ingress_token = False
    system.system_id = system_id
    state.replaced_tiles[position] = system_id
    return planets


def purge_tile(state: GameState, registry: StaticDataRegistry, position: str) -> list[str]:
    """Purges the system tile at ``position`` and all units in it (MUTATES ``state``).

    R_purge 1: a purged component "is removed from the game and returned to the box" - the
    tile leaves the board (The Silver Flame, C_relics). Every unit in it is removed (not
    destroyed), its planets lose their controller and attachments, faction tokens go home,
    command tokens return to their owners' reinforcements. Returns the purged planets.

    Raises:
        ValueError: Unknown system.
    """
    from src.core import command_tokens  # local: command_tokens -> triggers -> hooks

    system = state.systems.get(position)
    if system is None:
        raise ValueError(f"Unknown system {position}.")
    planets = planets_of_system(state, registry, position)
    for owner, units in list(system.space_units.items()):
        for base_type, count in list(units.items()):
            if count > 0:
                unit_ops.remove_units(state, system, _SPACE, owner, base_type, count,
                                      UnitCause.REMOVED)
    for planet in planets:
        for owner, units in list(system.planet_units.get(planet, {}).items()):
            for base_type, count in list(units.items()):
                if count > 0:
                    unit_ops.remove_units(state, system, planet, owner, base_type, count,
                                          UnitCause.REMOVED)
        unit_ops.clear_planet(system, planet)
        if system.planet_owners.get(planet) is not None:
            control.set_planet_control(state, position, planet, None, registry)
        exploration.purge_planet_attachments(state, planet)
        faction_tokens.clear_zone(state, position, planet)
    faction_tokens.clear_zone(state, position, _SPACE)
    for owner in list(system.command_tokens):
        if owner in state.players:
            command_tokens.remove_from_board(state, system, owner)
    del state.systems[position]
    state.replaced_tiles.pop(position, None)
    if position not in state.purged_systems:
        state.purged_systems.append(position)
    return planets


def is_purged(state: GameState, position: str) -> bool:
    """Whether the tile at ``position`` was purged (no system there any more)."""
    return position in state.purged_systems


def sync_grid(grid: HexGrid, state: GameState, registry: StaticDataRegistry) -> None:
    """Kafle mapy zgodne ze stanem: wymienione wg ``replaced_tiles``, cofnięte (Undo) z powrotem;
    purged tiles (``purged_systems``) removed, restored on Undo."""
    _sync_purged(grid, state, registry)
    for position in sorted(grid.tile_originals):
        if position in state.replaced_tiles:
            continue
        _swap(grid, registry, position, grid.tile_originals.pop(position))
    for position, system_id in sorted(state.replaced_tiles.items()):
        if position not in grid.positions:
            continue
        current = grid.system_id_at(position)
        if current == system_id:
            continue
        grid.tile_originals.setdefault(position, current)
        _swap(grid, registry, position, system_id)


def _swap(grid: HexGrid, registry: StaticDataRegistry, position: str, system_id: str) -> None:
    definition = registry.systems.get(system_id)
    if definition is None:
        return
    grid.swap_system_tile(
        position, system_id, list(definition.wormholes), set(definition.anomalies)
    )


def _sync_purged(grid: HexGrid, state: GameState, registry: StaticDataRegistry) -> None:
    from src.core.positions import load_positions  # local: positions reads assets lazily

    changed = False
    for position in sorted(grid.purged_originals):
        if position in state.purged_systems:
            continue
        system_id = grid.purged_originals.pop(position)
        definition = registry.systems.get(system_id)
        grid.place_system(
            position, system_id,
            wormholes=list(definition.wormholes) if definition is not None else [],
            anomalies=set(definition.anomalies) if definition is not None else set(),
            hex_override=load_positions().get(position),
        )
        changed = True
    for position in state.purged_systems:
        if position in grid.positions:
            grid.purged_originals[position] = grid.system_id_at(position)
            grid.remove_system(position)
            changed = True
    if changed:
        grid.build_edges()

