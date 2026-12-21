"""Dostęp efektów kart do mapy: siatka, systemy bez wpisu w stanie, systemy domowe (RULES.md 53).

Efekt karty ma sygnaturę ``(state, registry, player_id, params)`` i nie dostaje siatki mapy
(``HexGrid``), a wiele kart akcji patrzy na całą planszę: „system bez statków innych graczy”,
„system sąsiadujący z Twoim statkiem”, „system z wormholem”. Warstwa API podpina więc
dostawcę siatki (``bind_grid_provider``, jak ``rules_hooks.bind_registry`` dla danych
statycznych); bez niego funkcje widzą tylko systemy, które mają wpis w ``state.systems``,
a sąsiedztwo jest puste (bezpieczny, węższy zakres).

Adjacency ≠ traversability: tu liczy się wyłącznie czyste sąsiedztwo grafu mapy.

Player-dependent adjacency (RULES.md 61.7, block I3) also lives here, as the ONE central point:
``extra_adjacent_for_player`` reads hook ``adjacency.extra_for_player`` (e.g. Creuss Quantum
Entanglement) and ``neighbors_for_player`` / ``are_adjacent_for_player`` combine the three layers
(map graph + tactical-action adjacency + the player's own) minus the player's cut edges (layer 4:
``cut_adjacent_for_player``, Void Tether). The map graph is never mutated.
"""

from __future__ import annotations

from collections.abc import Callable
from contextvars import ContextVar

from src.core import action_adjacency, rules_hooks
from src.core.faction_setup import OFF_BOARD_HOME
from src.core.game_state import GameState, SystemState
from src.core.hex_grid import HexGrid
from src.core.registry import StaticDataRegistry
from src.core.unit_catalog import is_space_dock

GridProvider = Callable[[], HexGrid]

_GRID_PROVIDER: ContextVar[GridProvider | None] = ContextVar(
    "board_graph_grid_provider", default=None
)


def grid_provider() -> GridProvider | None:
    """The provider bound in the current task context (``None`` = no board graph). A caller
    that rebinds the provider can restore exactly what was there before (test isolation,
    T-0242 review)."""
    return _GRID_PROVIDER.get()


def bind_grid_provider(provider: GridProvider | None) -> None:
    """Podpina (albo odpina, ``None``) dostawcę bieżącej siatki mapy dla efektów kart.

    ``ContextVar``: each request / bot task binds its own table's grid (T-0833).
    """
    _GRID_PROVIDER.set(provider)


def bound_grid() -> HexGrid | None:
    """Bieżąca siatka mapy albo ``None``, gdy nikt jej nie podpiął."""
    provider = _GRID_PROVIDER.get()
    return provider() if provider is not None else None


def board_positions(state: GameState) -> list[str]:
    """Pozycje wszystkich systemów na planszy: z siatki i ze stanu (posortowane)."""
    grid = bound_grid()
    positions = set(state.systems)
    if grid is not None:
        positions |= grid.positions
    return sorted(positions)


def system_id_at(state: GameState, position: str) -> str:
    """Id kafelka na pozycji (ze stanu, a gdy brak wpisu - z siatki); pusty napis, gdy nieznany."""
    system = state.systems.get(position)
    if system is not None:
        return system.system_id
    grid = bound_grid()
    if grid is not None and position in grid.positions:
        return grid.system_id_at(position)
    return ""


def ensure_system(state: GameState, position: str) -> SystemState:
    """System ze stanu albo nowy wpis (``system_id`` z siatki) - mutuje ``state`` (klon roboczy)."""
    system = state.systems.get(position)
    if system is None:
        if position in state.purged_systems:
            raise ValueError("That system was purged - it is no longer on the board.")
        system = SystemState(position=position, system_id=system_id_at(state, position))
        state.systems[position] = system
    return system


def adjacent_positions(position: str) -> set[str]:
    """Pozycje sąsiadujące (geometria + wormhole + portale) - pusty zbiór bez siatki."""
    grid = bound_grid()
    return grid.neighbors(position) if grid is not None else set()


def extra_adjacent_for_player(
    state: GameState, player_id: str, position: str, grid: HexGrid | None = None
) -> frozenset[str]:
    """Systems adjacent to ``position`` ONLY for ``player_id`` (layer 3, RULES.md 61.7).

    Union of hook FORBID ``adjacency.extra_for_player`` (ctx: ``position``, ``grid`` - the given
    grid or the bound one). A system is never adjacent to itself (R_adjacency rules-reference/2.1),
    so ``position`` is dropped. Hooks must return a symmetric relation.
    """
    if player_id not in state.players:
        return frozenset()
    found = rules_hooks.forbidden(
        rules_hooks.POINT_ADJACENCY_EXTRA_FOR_PLAYER, state, player_id,
        {"position": position, "grid": grid if grid is not None else bound_grid()},
    )
    return frozenset(found - {position})


def cut_adjacent_for_player(
    state: GameState, player_id: str, position: str, grid: HexGrid | None = None
) -> frozenset[str]:
    """Systems that are NOT adjacent to ``position`` for ``player_id`` (layer 4, RULES.md 61.7).

    Union of hook FORBID ``adjacency.cut_for_player`` (Empyrean Void Tether: "other players do not
    treat those systems as adjacent to each other unless you allow it"). It removes an edge of
    every lower layer, even a matching-wormhole link (F_empyrean void-tether 1). Symmetric.
    """
    if player_id not in state.players:
        return frozenset()
    found = rules_hooks.forbidden(
        rules_hooks.POINT_ADJACENCY_CUT_FOR_PLAYER, state, player_id,
        {"position": position, "grid": grid if grid is not None else bound_grid()},
    )
    return frozenset(found - {position})


def neighbors_for_player(
    state: GameState, grid: HexGrid, player_id: str, position: str
) -> set[str]:
    """Systems adjacent to ``position`` from ``player_id``'s point of view (RULES.md 61.7).

    Map graph (geometry + wormholes + portals) + tactical-action adjacency (``action_adjacency``,
    valid for everybody) + the player's own adjacency (``extra_adjacent_for_player``). Pure
    adjacency: traversability (anomalies, blockades, laws) is the caller's separate layer.
    """
    result = action_adjacency.neighbors(state, grid, position)
    result |= extra_adjacent_for_player(state, player_id, position, grid)
    result -= cut_adjacent_for_player(state, player_id, position, grid)
    result.discard(position)
    return result


def are_adjacent_for_player(
    state: GameState, grid: HexGrid, player_id: str, a: str, b: str
) -> bool:
    """Whether systems ``a`` and ``b`` are adjacent for ``player_id`` (all three layers)."""
    if a == b:
        return False
    if b in cut_adjacent_for_player(state, player_id, a, grid):
        return False  # layer 4 (Void Tether)
    if action_adjacency.are_adjacent(state, grid, a, b):
        return True
    return b in extra_adjacent_for_player(
        state, player_id, a, grid
    ) or a in extra_adjacent_for_player(state, player_id, b, grid)


def home_system_ids(state: GameState, registry: StaticDataRegistry) -> set[str]:
    """Id kafelków będących systemami domowymi graczy (także wyeliminowanych).

    Creuss i Crimson mają dom POZA planszą (RULES.md 17): bramę (``home_system`` frakcji)
    NIE liczymy jako domu - prawdziwy dom to wpis z ``OFF_BOARD_HOME``.
    R_elimination: dom wyeliminowanego gracza nadal jest domem dla efektów gry - tak samo jak
    ``card_targets_economy.home_planet_ids`` (Reactor Meltdown, Uprising), także gdy rekord
    eliminacji nie ma ``home_position`` (Mercenary Contract, Ghost Ship, Signal Jamming).
    """
    ids: set[str] = set()
    factions = [p.faction for p in state.players.values()]
    factions += [e.faction for e in state.eliminated_players]
    for faction_id in factions:
        faction = registry.factions.get(faction_id or "")
        if faction is None:
            continue
        if faction.id in OFF_BOARD_HOME:
            ids.add(OFF_BOARD_HOME[faction.id])
        elif faction.home_system:
            ids.add(faction.home_system)
    return ids


def home_positions(
    state: GameState, registry: StaticDataRegistry, *, treated: bool = False
) -> set[str]:
    """Pozycje systemów domowych graczy przy stole (slot domowy lub kafelek domowy frakcji).

    ``treated=True`` (an explicit opt-in, never the default): also the systems the ACTIVE player
    treats as home through a PAX dock (R67.7). The card text says "during your turn", so a treated
    planet is home only for its owner while that owner is the active player; board edges, audio
    and faction hooks keep the true homes.
    """
    positions: set[str] = set()
    for player in state.players.values():
        faction = registry.factions.get(player.faction or "")
        if faction is not None and faction.id in OFF_BOARD_HOME:
            continue  # slot trzyma bramę, nie dom
        if player.home_position:
            positions.add(player.home_position)
    # R_elimination: an eliminated player's home system remains a home system for game effects
    # (C_action_cards ghost-ship/2, signal-jamming/2).
    positions |= {e.home_position for e in state.eliminated_players if e.home_position}
    ids = home_system_ids(state, registry)
    positions |= {pos for pos, system in state.systems.items() if system.system_id in ids}
    if treated and state.active_player_id in state.players:
        positions |= treated_home_positions(state, registry, state.active_player_id)
    return positions


# PAX dock home scope ("this space dock and this planet" / Floating Factory's "your planets in
# this system") is a DATA flag on the PAX unit entry - never a text search (R67.7).


def _position_of_planet(
    state: GameState, registry: StaticDataRegistry, planet: str
) -> str | None:
    """Position of the system a planet belongs to on the PLACED map.

    A planet with units or a controller identifies its own system from the state. Otherwise the
    placed map is asked (``hex_grid`` positions and the tile actually on each), never the first
    tile definition that happens to list the planet.
    """
    for position, system in state.systems.items():
        if planet in system.planet_units or planet in system.planet_owners:
            return position
    grid = bound_grid()
    if grid is not None:
        for position in sorted(grid.positions):
            placed = state.systems.get(position)
            system_id = (
                placed.system_id if placed is not None else grid.system_id_at(position)
            )
            definition = registry.systems.get(system_id)
            if definition is not None and planet in definition.planets:
                return position
        return None
    for position, system in state.systems.items():
        definition = registry.systems.get(system.system_id)
        if definition is not None and planet in definition.planets:
            return position
    return None


def _dock_home(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> tuple[set[str], set[str]]:
    """``(planets, positions)`` the player's dock treats as home - resolves the variant ONCE.

    The scope comes from the PAX unit's ``treatedHomeScope`` data flag ("planet" = the dock's own
    planet, "system" = the owner's planets in the dock's system). The official units have no flag,
    so an official game returns nothing. The card says "during your turn": not the owner's turn,
    nothing is treated.
    """
    player = state.players.get(player_id)
    if player is None or state.active_player_id != player_id:
        return set(), set()
    from src.core.combat import resolve_unit_variant  # local: keeps the import graph small

    unit = resolve_unit_variant(
        registry, player.faction, player.technologies, "spacedock",
        player.breakthrough_unlocked, player.breakthrough_flipped,
    )
    scope = unit.treated_home_scope if unit is not None else None
    if scope not in ("planet", "system"):
        return set(), set()
    planets: set[str] = set()
    positions: set[str] = set()
    for position, system in state.systems.items():
        planet_docks = [
            planet for planet, by_player in system.planet_units.items()
            if any(
                count > 0 and is_space_dock(bt, registry)
                for bt, count in by_player.get(player_id, {}).items()
            )
        ]
        space_docks = any(
            count > 0 and is_space_dock(bt, registry)
            for bt, count in system.space_units.get(player_id, {}).items()
        )
        if not planet_docks and not space_docks:
            continue
        if scope == "system":
            # Floating Factory II: "your planets in this system"; the dock itself is home too.
            planets.update(
                planet for planet, owner in system.planet_owners.items()
                if owner == player_id
            )
            positions.add(position)
        else:
            planets.update(planet_docks)
            positions.update(
                found for planet in planet_docks
                if (found := _position_of_planet(state, registry, planet)) is not None
            )
    return planets, positions


def dock_home_planets(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> set[str]:
    """Planets the player's upgraded space dock treats as their home system (R67.7).

    True only while ``player_id`` is the active player (the card's "during your turn").
    """
    return _dock_home(state, registry, player_id)[0]


def treated_home_planets(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> set[str]:
    """Planets the player treats as being in their home system (hooks FORBID ``home.treated``).

    ONE consumer for the Space Dock II family (R67.7): the PAX dock hook returns the dock's own
    planet (Space Dock II, Dimensional Tear II, Helios V2) or the player's planets in the dock's
    system (Floating Factory II). The official game registers no such hook. The card text says
    "during your turn", so nothing is treated when ``player_id`` is not the active player.
    """
    if player_id not in state.players or state.active_player_id != player_id:
        return set()
    return set(
        rules_hooks.forbidden(rules_hooks.POINT_HOME_TREATED_PLANETS, state, player_id)
    )


def treated_home_positions(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> set[str]:
    """Positions of the systems whose planet the player treats as home (R67.7)."""
    found: set[str] = set()
    for planet in treated_home_planets(state, registry, player_id):
        position = _position_of_planet(state, registry, planet)
        if position is not None:
            found.add(position)
    return found


def is_treated_home_dock(
    state: GameState, registry: StaticDataRegistry, player_id: str, position: str
) -> bool:
    """Does the player's space dock in ``position`` count as being in their home system?

    Card text: "this space dock and this planet" - the dock itself is home as well (R67.7), but
    only during its owner's turn.
    """
    system = state.systems.get(position)
    player = state.players.get(player_id)
    if system is None or player is None or state.active_player_id != player_id:
        return False
    space_counts = system.space_units.get(player_id, {})
    planet_has_dock = any(
        count > 0 and is_space_dock(bt, registry)
        for by_player in system.planet_units.values()
        for bt, count in by_player.get(player_id, {}).items()
    )
    has_space = any(count > 0 and is_space_dock(bt, registry) for bt, count in space_counts.items())
    if not (has_space or planet_has_dock):
        return False
    return position in _dock_home(state, registry, player_id)[1]


def dock_home_positions(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> set[str]:
    """Systems in which the player's upgraded dock counts as being in their home system."""
    return _dock_home(state, registry, player_id)[1]


def is_home_for_player(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    *,
    position: str | None = None,
    planet: str | None = None,
    base_type: str | None = None,
) -> bool:
    """Is ``planet`` / ``position`` / a dock unit home for THIS player? (ONE central rule)

    True when:

    - ``planet`` lies in one of the player's HOME systems (always) or is a planet the player
      treats as home through a PAX dock while they are the active player (R67.7);
    - ``position`` is one of the player's HOME systems (always);
    - ``base_type`` is a space dock and the player's dock at ``position`` is the treated one.

    A position alone NEVER makes the whole treated system home: a caller that asks about a planet
    passes ``planet=``. The treated part comes only from a registered PAX hook, so an official
    game always answers exactly as before.
    """
    homes = home_positions_by_player(state, registry).get(player_id, [])
    if planet is not None:
        if position is not None:
            return position in homes or planet in treated_home_planets(
                state, registry, player_id
            )
        if planet in treated_home_planets(state, registry, player_id):
            return True
        found = _position_of_planet(state, registry, planet)
        return found is not None and found in homes
    if position is None:
        return False
    if position in homes:
        return True
    if base_type is not None and is_space_dock(base_type, registry):
        return is_treated_home_dock(state, registry, player_id, position)
    return False


def home_positions_by_player(
    state: GameState, registry: StaticDataRegistry, *, treated: bool = False
) -> dict[str, list[str]]:
    """Pozycje systemu domowego KAŻDEGO gracza osobno (``{player_id: [pozycje]}``).

    Ta sama logika co :func:`home_positions` (slot domowy albo kafelek domowy frakcji; dla
    Ghost/Crimson prawdziwy dom z ``OFF_BOARD_HOME``, nie brama), ale z podziałem na właściciela —
    np. żeby wiedzieć, czy walka toczy się w domu obrońcy.

    ``treated=True`` (an explicit opt-in, never the default): append the systems the ACTIVE player
    treats as home through a PAX dock (R67.7) - only for that player, because the card says
    "during your turn". The true home always comes FIRST, so callers that take ``positions[0]``
    as "the home system" keep the real home. A card hook is the only source, so the official game
    is unchanged.
    """
    result: dict[str, list[str]] = {}
    for pid, player in state.players.items():
        faction = registry.factions.get(player.faction or "")
        positions: set[str] = set()
        home_id = ""
        if faction is not None:
            home_id = OFF_BOARD_HOME.get(faction.id, faction.home_system or "")
        if player.home_position and (faction is None or faction.id not in OFF_BOARD_HOME):
            positions.add(player.home_position)
        if home_id:
            positions |= {
                pos for pos, system in state.systems.items() if system.system_id == home_id
            }
        ordered = sorted(positions)
        if treated and pid == state.active_player_id:
            extra = treated_home_positions(state, registry, pid) - positions
            ordered += sorted(extra)
        result[pid] = ordered
    return result


def is_home_system(state: GameState, registry: StaticDataRegistry, position: str) -> bool:
    """Czy system na pozycji jest systemem domowym któregoś gracza przy stole."""
    return position in home_positions(state, registry) or (
        system_id_at(state, position) in home_system_ids(state, registry)
    )


def non_home_systems(state: GameState, registry: StaticDataRegistry) -> list[str]:
    """Pozycje prawdziwych systemów (znanych w rejestrze, bez hyperlane) poza domami graczy."""
    homes = home_positions(state, registry)
    ids = home_system_ids(state, registry)
    result: list[str] = []
    for position in board_positions(state):
        system_id = system_id_at(state, position)
        definition = registry.systems.get(system_id)
        if definition is None or (definition.name or "").strip().lower() == "hyperlane":
            continue
        if position in homes or system_id in ids:
            continue
        result.append(position)
    return result


def wormholes_at(state: GameState, registry: StaticDataRegistry, position: str) -> set[str]:
    """Typy wormholi w systemie: wydrukowane na kafelku + żetony położone w grze + wormhole
    jednostek (Hil Colish - ``unit_wormholes``)."""
    return set(wormhole_list(state, registry, position))


def wormhole_list(state: GameState, registry: StaticDataRegistry, position: str) -> list[str]:
    """Every wormhole in the system, one entry each (also two of the same type): printed on the
    tile, tokens in play, carried by units. Particle Synthesis counts "each wormhole" (62.19)."""
    definition = registry.systems.get(system_id_at(state, position))
    found = [wh.upper() for wh in (definition.wormholes if definition else [])]
    system = state.systems.get(position)
    if system is not None:
        found += [wh.upper() for wh in system.token_wormholes()]
    found += unit_wormholes(state).get(position, [])
    action = action_wormholes(state, position)
    # "-TYPE" = the ACTIVE player treats the system as if it did not contain that wormhole
    # (PAX Emissary Taivra, R67.8); "TYPE" adds one, as for Lazax Gate Folding.
    excluded = {entry[1:] for entry in action if entry.startswith("-")}
    if excluded:
        found = [kind for kind in found if kind not in excluded]
    found += sorted(entry for entry in action if not entry.startswith("-"))
    return found


def action_wormholes(state: GameState, position: str) -> frozenset[str]:
    """Wormholes the ACTIVE player treats the system as having during their tactical action
    (hook FORBID ``system.action_wormholes`` - Lazax Gate Folding at Mecatol Rex)."""
    active = state.active_player_id
    if state.tactical_step is None or active is None or active not in state.players:
        return frozenset()
    return frozenset(t.upper() for t in rules_hooks.forbidden(
        rules_hooks.POINT_SYSTEM_ACTION_WORMHOLES, state, active, {"position": position}
    ))


def unit_wormholes_by_owner(state: GameState) -> list[tuple[str, str, str]]:
    """``(position, TYPE, owner)`` of every wormhole carried by units (hook FORBID
    ``board.unit_wormholes``, entries ``"<position>|<TYPE>"``) - Hil Colish's delta wormhole
    (RULES.md 62.19). Sorted by owner, then entry."""
    found: list[tuple[str, str, str]] = []
    for player_id in sorted(state.players):
        for entry in sorted(rules_hooks.forbidden(
            rules_hooks.POINT_BOARD_UNIT_WORMHOLES, state, player_id
        )):
            position, _, kind = str(entry).partition("|")
            if position and kind:
                found.append((position, kind.upper(), player_id))
    return found


def unit_wormholes(state: GameState) -> dict[str, list[str]]:
    """``{position: [TYPE]}`` wormholes carried by units (``unit_wormholes_by_owner``)."""
    found: dict[str, list[str]] = {}
    for position, kind, _owner in unit_wormholes_by_owner(state):
        found.setdefault(position, []).append(kind)
    return found


def linked_wormhole_types(state: GameState) -> frozenset[frozenset[str]]:
    """Groups of DIFFERENT wormhole types linked to each other on the map graph for everyone
    (hook FORBID ``board.linked_wormholes``, entries ``"<TYPE>|<TYPE>"``) - Wormhole
    Reconstruction "For": alpha <-> beta for every "adjacent" effect (RULES.md 51.6). The ONE
    input of ``HexGrid.sync_linked_wormholes``."""
    found: set[frozenset[str]] = set()
    for player_id in sorted(state.players):
        for entry in rules_hooks.forbidden(
            rules_hooks.POINT_BOARD_LINKED_WORMHOLES, state, player_id
        ):
            types = frozenset(t.upper() for t in str(entry).split("|") if t)
            if len(types) > 1:
                found.add(types)
    return frozenset(found)


def placed_wormholes(state: GameState) -> dict[str, list[str]]:
    """``{position: [TYPE]}`` of every wormhole put into play on top of the tiles: tokens, the
    Ion Storm side and unit wormholes - the ONE input of ``HexGrid.sync_token_wormholes``."""
    result = {pos: s.token_wormholes() for pos, s in state.systems.items() if s.token_wormholes()}
    for position, types in unit_wormholes(state).items():
        result[position] = [*result.get(position, []), *types]
    return result
