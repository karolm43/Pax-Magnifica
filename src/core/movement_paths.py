"""Ruch: przejezdność, ścieżki i trasy (anomalie, wormhole, blokady, szczeliny) — RULES.md 32.

Warstwa pod ``movement.py`` (graf = czyste sąsiedztwo, blokady liczone tutaj);
``movement`` eksportuje te nazwy dalej.
"""

from __future__ import annotations

from collections import deque

from src.core import board_graph, rules_hooks, ship_roles, unit_immunity
from src.core.game_state import GameState, MoveCargo, MoveLoss, MoveRecord
from src.core.hex_grid import HexGrid
from src.core.unit_catalog import is_space_unit

# Anomalie znaczące dla przejezdności węzłów POŚREDNICH trasy (RULES.md 32.1 R6).
_SUPERNOVA = "SUPERNOVA"
_ASTEROID = "ASTEROID_FIELD"
_NEBULA = "NEBULA"
_GRAVITY_RIFT = "GRAVITY_RIFT"

# Gravity rift (R_gravity_rift): rzut d10 dla każdego statku wychodzącego ze szczeliny lub
# przez nią przelatującego; wynik 1–3 usuwa statek z planszy (wraca do rezerwy).
_RIFT_REMOVED_ON = 3
# Ile skoków ponad długość najkrótszej trasy sprawdzamy, szukając trasy przez szczeliny.
_RIFT_SEARCH_EXTRA = 3
_RIFT_SEARCH_CAP = 7


def _ships_of_other_players(state: GameState, position: str, player_id: str) -> bool:
    """Czy w systemie stoją statki INNEGO gracza (blokada R4).

    Only ships block: a Floating Factory (Saar space dock in the space area) or ordinary ground
    forces do not (F_saar floating-factory/12). Eidolon Maximum on a planet is a ship, so it
    blocks too (F_naaz_rokha eidolon-maximum 2.2).
    """
    system = state.systems.get(position)
    if system is None:
        return False
    for owner, by_type in system.space_units.items():
        if owner == player_id:
            continue
        if any(count > 0 and is_space_unit(bt) for bt, count in by_type.items()):
            return True
    return any(
        other != player_id and ship_roles.has_planet_ships(state, other, position)
        for other in state.players
    )


def passage_blocked(state: GameState, position: str, player_id: str) -> bool:
    """Czy inny gracz zabrania ``player_id`` przelotu statkami PRZEZ system (hook
    ``movement.passage_blocked`` pytany o każdego innego gracza; Aerie Hololattice). Dotyczy
    węzłów pośrednich trasy - nie celu. Wyjątki przelotu (Light/Wave Deflector) tego nie znoszą."""
    return any(
        rules_hooks.permits(
            rules_hooks.POINT_MOVEMENT_PASSAGE_BLOCKED, state, other,
            {"position": position, "mover": player_id},
        )
        for other in state.players
        if other != player_id
    )


def _node_passable_intermediate(
    grid: HexGrid,
    state: GameState,
    position: str,
    player_id: str,
    *,
    can_enter_asteroids: bool,
    from_pos: str | None = None,
    ignore_anomalies: bool = False,
    base_type: str = "",
    transporting: bool = False,
) -> bool:
    """Czy węzeł POŚREDNI trasy jest przejezdny dla gracza (R4 + R6).

    Węzeł pośredni (nie start, nie cel): bez statków obcego gracza, bez supernowej,
    asteroid tylko z Antimass, nebula nieprzejezdna jako węzeł pośredni (wejście do
    nebuli tylko gdy jest systemem aktywnym = celem — RULES.md 1.2).
    ``ignore_anomalies`` (Nav Suite) pomija blokady anomalii; ``from_pos`` trafia do hooka
    „przelot przez obce statki" (In The Silence Of Space: dotyczy statków z wybranego systemu).
    """
    anomalies = (
        set()
        if ignore_anomalies
        and _ignores_anomalies(state, player_id, base_type, position)
        else grid.anomalies_at(position)
    )
    if _SUPERNOVA in anomalies and not can_pass_supernova(state, player_id, base_type):
        return False  # Gashlai Physiology: przelot przez supernowe (RULES.md 62.13)
    if _ASTEROID in anomalies and not can_enter_asteroids:
        return False
    if _NEBULA in anomalies and not rules_hooks.permits(
        rules_hooks.POINT_MOVEMENT_THROUGH_NEBULA, state, player_id
    ):
        return False  # Shared Research: przelot przez mgławicę (wejście nadal tylko do aktywnej)
    if passage_blocked(state, position, player_id):
        return False  # Aerie Hololattice: przelot przez system ze strukturami Argent (F_argent)
    if _ships_of_other_players(state, position, player_id) and not rules_hooks.permits(
        rules_hooks.POINT_MOVEMENT_PASS_FOREIGN_SHIPS,
        state,
        player_id,
        {"position": position, "from": from_pos, "base_type": base_type,
         "transporting": transporting},
    ):
        return False
    return True


def _target_passable(
    grid: HexGrid,
    position: str,
    *,
    can_enter_asteroids: bool,
    ignore_anomalies: bool = False,
    into_supernova: bool = False,
    state: GameState | None = None,
    player_id: str = "",
    base_type: str = "",
) -> bool:
    """Czy CEL (aktywny system) jest przejezdny anomalicznie (R6).

    Cel może mieć obce statki (tam dojdzie do walki). Supernowa blokuje (poza ``into_supernova``
    — Magmus Reactor), a asteroid wymaga Antimass. Nebula jako cel jest dozwolona (wejście tylko
    do aktywnego — a cel nim jest). ``ignore_anomalies`` (Nav Suite) pomija te blokady; asked per
    system when ``state`` is given, so a waiver that spares an anomaly with a frontier token (PAX
    Shared Research) still blocks the target. A unit immune to anomalies (PAX Tyrant's Lament)
    reaches every flag through the caller's values.
    """
    if ignore_anomalies and (
        state is None or _ignores_anomalies(state, player_id, base_type, position)
    ):
        return True
    anomalies = grid.anomalies_at(position)
    if _SUPERNOVA in anomalies and not into_supernova:
        return False
    if _ASTEROID in anomalies and not can_enter_asteroids:
        return False
    return True


_WORMHOLE_TYPES = ("ALPHA", "BETA", "GAMMA", "DELTA", "EPSILON", "ZETA", "ETA", "IOTA", "THETA")

WORMHOLE_TYPES = _WORMHOLE_TYPES  # public alias (Sundered, Sever - RULES.md 62.28)


def wormhole_link_blocked(
    grid: HexGrid, state: GameState, player_id: str, a: str, b: str
) -> bool:
    """Czy krawędź ``a``-``b`` istnieje TYLKO dzięki wormholom, które nie działają w ruchu.

    Hook FORBID ``movement.wormholes_blocked`` (prawa Enforced Travel Ban, Nexus Sovereignty -
    RULES.md 51.6) zwraca typy wormholi bez efektu dla tej krawędzi. Sąsiedztwo geometryczne
    i portale zostają. Dotyczy ruchu i odwrotu (C_agendas), nie efektów „adjacent".
    """
    if grid.link_kind(a, b) != "wormhole" or grid.linked_without_wormhole(a, b):
        return False
    # Creuss Quantum Entanglement: "Game effects cannot prevent you from using this ability"
    # (F_creuss: Enforced Travel Ban / Nexus Sovereignty do not affect Creuss) - RULES.md 62.19.
    ctx = {"position": a, "neighbor": b}
    blocked = {t.upper() for t in rules_hooks.forbidden(
        rules_hooks.POINT_MOVEMENT_WORMHOLES_BLOCKED, state, player_id, ctx
    )}
    # ... which covers alpha and beta only: Sever still stops its other wormholes (62.28).
    if blocked and rules_hooks.permits(
        rules_hooks.POINT_MOVEMENT_WORMHOLE_LAWS_IMMUNE, state, player_id
    ):
        blocked -= {"ALPHA", "BETA"}
    # Sundered (RULES.md 62.28): types the player's own ships cannot move through.
    blocked |= {t.upper() for t in rules_hooks.forbidden(
        rules_hooks.POINT_MOVEMENT_WORMHOLES_UNUSABLE, state, player_id, ctx
    )}
    if not blocked:
        return False
    shared = {
        t for t in _WORMHOLE_TYPES
        if a in grid.wormhole_positions(t) and b in grid.wormhole_positions(t)
    }
    if not shared or not shared <= blocked:
        return False
    # Systems also adjacent through linked types (Wormhole Reconstruction), not through the
    # shared wormhole: that link is an effect, not a wormhole (F_rebellion sundered 4).
    return not any(
        not shared & group
        and any(a in grid.wormhole_positions(t) for t in group)
        and any(b in grid.wormhole_positions(t) for t in group)
        for group in grid.linked_wormholes
    )


def _wormhole_oscillation(
    grid: HexGrid, state: GameState, player_id: str, a: str, b: str
) -> bool:
    """Czy ``a``-``b`` to krawędź wormholu, przez którą gracz może przejść tam i z powrotem.

    R_wormholes notes/4.3: a ship may go back and forth through a wormhole between two systems
    any number of times, as long as its movement value is high enough. R_wormholes notes/4.1:
    when the systems are also adjacent for another reason the player chooses the wormhole, so
    the shared type is what counts - not ``link_kind``. Wormholes shut down by a law
    (``wormhole_link_blocked``) cannot be used at all.
    """
    if wormhole_link_blocked(grid, state, player_id, a, b):
        return False
    return any(
        a in grid.wormhole_positions(kind) and b in grid.wormhole_positions(kind)
        for kind in _WORMHOLE_TYPES
    )


def _neighbors_for_move(
    grid: HexGrid, state: GameState, position: str, player_id: str, base_type: str = ""
) -> set[str]:
    """Sąsiedzi systemu na potrzeby RUCHU gracza: graf mapy + efekty tej akcji.

    Lost Star Chart (hook PERMIT): systemy z wormholem alpha i beta sąsiadują ze sobą w tej
    akcji. Graf mapy (czyste sąsiedztwo) zostaje nietknięty - to osobna warstwa (RULES.md 1/3).
    ``base_type`` = the moving unit: a unit-only layer (Memoria, RULES.md 62.21) adds the systems
    that unit treats as adjacent - never for other ships.
    """
    result = {
        n for n in grid.neighbors(position)
        if not wormhole_link_blocked(grid, state, player_id, position, n)
    }
    if rules_hooks.permits(rules_hooks.POINT_MOVEMENT_ALPHA_BETA_ADJACENT, state, player_id):
        alpha = grid.wormhole_positions("ALPHA")
        beta = grid.wormhole_positions("BETA")
        if position in alpha:
            result |= beta
        if position in beta:
            result |= alpha
        result.discard(position)
    # Hook FORBID: systemy dodatkowo sąsiadujące w tej aktywacji (Spatial Conduit Cylinder).
    extra = rules_hooks.forbidden(
        rules_hooks.POINT_MOVEMENT_EXTRA_ADJACENT, state, player_id, {"position": position}
    )
    if extra:
        result |= set(extra) - {position}
    # Player-dependent adjacency (RULES.md 61.7): added AFTER the wormhole-law filter - these are
    # not map wormhole links (F_creuss: Enforced Travel Ban does not affect Quantum Entanglement).
    result |= board_graph.extra_adjacent_for_player(state, player_id, position, grid)
    # Layer 4 (RULES.md 61.7): edges the player does not treat as adjacent (Void Tether).
    result -= board_graph.cut_adjacent_for_player(state, player_id, position, grid)
    if base_type:
        # One unit treats these systems as adjacent (Memoria: systems with your mechs, 62.21).
        result |= set(rules_hooks.forbidden(
            rules_hooks.POINT_MOVEMENT_UNIT_EXTRA_ADJACENT, state, player_id,
            {"position": position, "base_type": base_type},
        )) - {position}
    return result


def unit_extra_adjacent_hops(
    grid: HexGrid,
    state: GameState,
    route: list[str],
    player_id: str,
    base_type: str,
) -> list[tuple[str, str]]:
    """Hops of ``route`` that only the unit's extra adjacency allows (read-only).

    A hop ``a -> b`` qualifies when ``b`` is adjacent to ``a`` through FORBID
    ``movement.unit_extra_adjacent`` for ``base_type`` (Memoria, RULES.md 62.21) and not on
    the plain movement graph for the player (map, wormholes, Lost Star Chart, Spatial Conduit
    Cylinder, player adjacency). Nothing is written here: the move functions note the use once
    the move is done.
    """
    if not base_type:
        return []
    plain: dict[str, set[str]] = {}
    hops: list[tuple[str, str]] = []
    for start, end in zip(route, route[1:], strict=False):
        extra = rules_hooks.forbidden(
            rules_hooks.POINT_MOVEMENT_UNIT_EXTRA_ADJACENT, state, player_id,
            {"position": start, "base_type": base_type},
        )
        if end not in extra:
            continue
        reachable = plain.get(start)
        if reachable is None:
            reachable = _neighbors_for_move(grid, state, start, player_id)
            plain[start] = reachable
        if end not in reachable:
            hops.append((start, end))
    return hops


def _ignores_own_command_token(
    state: GameState, player_id: str, base_type: str = "", position: str = ""
) -> bool:
    """Czy gracz może ruszać i transportować jednostki z systemów ze SWOIM żetonem (Dominus Orb).

    ``base_type`` = the moving ship (or the carrier of a pickup): Ahk-Syl Siven lets only the
    flagship and the units it transports leave such systems (RULES.md 62.21). ``position`` = the
    system the unit leaves, so a card can require a property of THAT system (PAX Aerie
    Hololattice: "both your structures and your command tokens", T-0114).
    """
    return rules_hooks.permits(
        rules_hooks.POINT_MOVEMENT_IGNORE_OWN_CC, state, player_id,
        {"base_type": base_type, "position": position},
    )


def _ignores_anomalies(
    state: GameState, player_id: str, base_type: str = "", position: str = ""
) -> bool:
    """Czy jednostka gracza ignoruje efekty anomalii w RUCHU (Nav Suite: tylko w kroku Movement;
    Circlet of the Void, PAX Tyrant's Lament - per unit type, other ships keep them).

    ``position`` = the system whose anomaly is being crossed, so a law can waive some anomalies
    and not others (PAX Shared Research: an anomaly holding a frontier token still counts). A
    route-level call without a position asks "does the player waive anomaly effects at all".
    """
    if base_type and unit_immunity.immune_to_anomaly(state, player_id, base_type):
        return True
    ctx = {"base_type": base_type, "position": position}
    return rules_hooks.permits(
        rules_hooks.POINT_MOVEMENT_IGNORE_ANOMALIES, state, player_id, ctx
    ) or rules_hooks.permits(
        rules_hooks.POINT_MOVEMENT_IGNORE_ANOMALIES_KEEP_RIFT, state, player_id, ctx
    )


def shortest_legal_path(
    grid: HexGrid,
    state: GameState,
    from_pos: str,
    to_pos: str,
    player_id: str,
    *,
    can_enter_asteroids: bool,
    ignore_anomalies: bool = False,
    goal_is_target: bool = True,
    base_type: str = "",
) -> list[str] | None:
    """Najkrótsza LEGALNA trasa jako lista systemów (od ``from_pos`` do ``to_pos``) albo None.

    BFS po krawędziach sąsiedztwa grafu. Węzły POŚREDNIE muszą być przejezdne
    (``_node_passable_intermediate``). Koniec trasy sprawdzany osobno: dla celu ruchu
    (aktywny system, ``goal_is_target=True``) przez ``_target_passable``, dla punktu
    pośredniego wybranego przez gracza (waypoint) jak dla węzła pośredniego.
    """
    if from_pos == to_pos:
        return [from_pos]
    if goal_is_target:
        if not _target_passable(
            grid,
            to_pos,
            can_enter_asteroids=can_enter_asteroids,
            ignore_anomalies=ignore_anomalies,
            into_supernova=can_enter_supernova(state, player_id, base_type),
            state=state,
            player_id=player_id,
            base_type=base_type,
        ):
            return None
    elif not _node_passable_intermediate(
        grid,
        state,
        to_pos,
        player_id,
        can_enter_asteroids=can_enter_asteroids,
        from_pos=from_pos,
        ignore_anomalies=ignore_anomalies,
        base_type=base_type,
    ):
        return None
    # BFS z rodzicami. Do celu wchodzimy wprost, przez węzeł pośredni tylko gdy przejezdny.
    parent: dict[str, str] = {}
    visited = {from_pos}
    queue: deque[str] = deque([from_pos])
    while queue:
        pos = queue.popleft()
        for neighbor in sorted(_neighbors_for_move(grid, state, pos, player_id, base_type)):
            if neighbor in visited:
                continue
            if neighbor == to_pos:
                path = [to_pos, pos]
                while path[-1] != from_pos:
                    path.append(parent[path[-1]])
                return path[::-1]
            if _node_passable_intermediate(
                grid,
                state,
                neighbor,
                player_id,
                can_enter_asteroids=can_enter_asteroids,
                from_pos=from_pos,
                ignore_anomalies=ignore_anomalies,
                base_type=base_type,
            ):
                visited.add(neighbor)
                parent[neighbor] = pos
                queue.append(neighbor)
    return None


def _shortest_legal_distance(
    grid: HexGrid,
    state: GameState,
    from_pos: str,
    to_pos: str,
    player_id: str,
    *,
    can_enter_asteroids: bool,
    ignore_anomalies: bool = False,
    base_type: str = "",
) -> int | None:
    """Długość najkrótszej LEGALNEJ trasy (liczba wejść) albo None, gdy brak.

    Długość = liczba systemów, w które statek WCHODZI (R2: ≤ moveValue).
    """
    path = shortest_legal_path(
        grid,
        state,
        from_pos,
        to_pos,
        player_id,
        can_enter_asteroids=can_enter_asteroids,
        ignore_anomalies=ignore_anomalies,
        base_type=base_type,
    )
    return None if path is None else len(path) - 1


def route_through(
    state: GameState,
    grid: HexGrid,
    from_pos: str,
    via: list[str],
    player_id: str,
    base_type: str = "",
) -> list[str] | None:
    """Najkrótsza legalna trasa ``from_pos`` → ``via[0]`` → … → aktywny system.

    Punkty ``via`` to waypointy wybrane przez gracza (jak w nawigacji): trasa przechodzi
    przez nie w podanej kolejności, a odcinki między nimi są najkrótsze. Zwraca None, gdy
    którykolwiek odcinek jest nielegalny albo trasa wracałaby do tego samego systemu.
    """
    active = state.active_system
    if active is None:
        return None
    ast = _can_enter_asteroids(state, player_id, base_type)
    ignore = _ignores_anomalies(state, player_id, base_type)
    stops = [from_pos, *[v for v in dict.fromkeys(via) if v not in (from_pos, active)], active]
    path = [from_pos]
    for start, end in zip(stops, stops[1:], strict=False):
        segment = shortest_legal_path(
            grid,
            state,
            start,
            end,
            player_id,
            can_enter_asteroids=ast,
            ignore_anomalies=ignore,
            goal_is_target=end == active,
            base_type=base_type,
        )
        if segment is None:
            return None
        path.extend(segment[1:])
    if len(set(path)) != len(path):
        return None
    return path


def route_error(
    state: GameState, grid: HexGrid, route: list[str], player_id: str, base_type: str = "",
    *, transporting: bool = False,
) -> str | None:
    """Powód nielegalności gotowej trasy (lista systemów od źródła do aktywnego) albo None.

    ``transporting`` = the moving group carries units (Myru Vos: only ships that transport
    nothing pass through other players' ships - F_firmament myru-vos 1)."""
    active = state.active_system
    if active is None:
        return "No active system - movement is only allowed during a tactical action (R1)."
    if len(route) < 2 or route[-1] != active:
        return "The route must end at the active system."
    # R_wormholes notes/4.3: a ship may go back and forth through a wormhole between two systems
    # any number of times while its move value suffices - such an oscillation is not a "visit".
    # Every other system may be visited once; the ACTIVE system also as both ends (R_movement 2.5).
    oscillation = {
        index for index in range(2, len(route))
        if route[index] == route[index - 2]
        and _wormhole_oscillation(grid, state, player_id, route[index - 1], route[index])
    }
    visited = [pos for index, pos in enumerate(route) if index not in oscillation]
    if route[0] == active:
        visited = visited[1:]
    if len(set(visited)) != len(visited):
        return "The route cannot visit the same system twice."
    ast = _can_enter_asteroids(state, player_id, base_type)
    ignore = _ignores_anomalies(state, player_id, base_type)
    for start, end in zip(route, route[1:], strict=False):
        if end not in _neighbors_for_move(grid, state, start, player_id, base_type):
            return f"Systems {start} and {end} are not adjacent (R4)."
    for node in route[1:-1]:
        if not _node_passable_intermediate(
            grid,
            state,
            node,
            player_id,
            can_enter_asteroids=ast,
            from_pos=route[0],
            ignore_anomalies=ignore,
            base_type=base_type,
            transporting=transporting,
        ):
            return f"The route passes through system {node}, which blocks movement (R4/R6)."
    if not _target_passable(
        grid, active, can_enter_asteroids=ast, ignore_anomalies=ignore,
        into_supernova=can_enter_supernova(state, player_id, base_type),
        state=state, player_id=player_id, base_type=base_type,
    ):
        return "The active system cannot be entered (R6)."
    return None


def legal_routes(
    state: GameState,
    grid: HexGrid,
    from_pos: str,
    player_id: str,
    *,
    max_len: int,
    cap: int = 300,
    base_type: str = "",
) -> list[list[str]]:
    """Wszystkie proste legalne trasy ``from_pos`` → aktywny system o długości ≤ ``max_len``.

    Posortowane rosnąco po długości, potem leksykograficznie. ``cap`` ogranicza liczbę
    zebranych tras (podgląd dla UI, nie wyczerpujące przeszukiwanie).
    """
    active = state.active_system
    if active is None or from_pos == active or max_len < 1:
        return []
    ast = _can_enter_asteroids(state, player_id, base_type)
    ignore = _ignores_anomalies(state, player_id, base_type)
    target_ok = _target_passable(
        grid, active, can_enter_asteroids=ast, ignore_anomalies=ignore,
        into_supernova=can_enter_supernova(state, player_id, base_type),
        state=state, player_id=player_id, base_type=base_type,
    )
    if not target_ok:
        return []
    found: list[list[str]] = []
    # Per-search constants (T-0017): the movement graph and node passability depend only on
    # (state, player, base_type, from_pos), which do not change while the search runs. The DFS
    # backtracks over the same systems again and again, so answering each of them ONCE is exact
    # and removes thousands of hook reads.
    neighbors: dict[str, tuple[str, ...]] = {}
    passable: dict[str, bool] = {}

    def move_neighbors(position: str) -> tuple[str, ...]:
        found_neighbors = neighbors.get(position)
        if found_neighbors is None:
            found_neighbors = tuple(
                sorted(_neighbors_for_move(grid, state, position, player_id, base_type))
            )
            neighbors[position] = found_neighbors
        return found_neighbors

    def node_passable(position: str) -> bool:
        cached = passable.get(position)
        if cached is None:
            cached = _node_passable_intermediate(
                grid,
                state,
                position,
                player_id,
                can_enter_asteroids=ast,
                from_pos=from_pos,
                ignore_anomalies=ignore,
                base_type=base_type,
            )
            passable[position] = cached
        return cached

    def walk(path: list[str]) -> None:
        if len(found) >= cap:
            return
        for neighbor in move_neighbors(path[-1]):
            if neighbor in path:
                continue
            if neighbor == active:
                found.append([*path, neighbor])
                continue
            # Wejście do węzła pośredniego zostawia jeszcze jeden skok do celu.
            if len(path) + 1 > max_len:
                continue
            if node_passable(neighbor):
                walk([*path, neighbor])

    walk([from_pos])
    found.sort(key=lambda p: (len(p), p))
    return found


def rift_nodes(
    state: GameState, grid: HexGrid, route: list[str], player_id: str, base_type: str = ""
) -> list[str]:
    """Systemy trasy będące gravity rift, z których statek WYCHODZI albo przez które przelatuje -
    każdy daje +1 do ruchu.

    Cel trasy (aktywny system) się nie liczy: wejście do szczeliny nie daje +1 ani rzutu
    (R_gravity_rift). Nav Suite ignoruje efekty anomalii, więc zwraca pustą listę („Those ships
    will not get +1”, C_action_cards); Circlet of the Void premię zachowuje (C_relics). A unit
    immune to anomalies (PAX Tyrant's Lament) gets nothing either - ``base_type``.
    """
    if base_type and unit_immunity.immune_to_anomaly(state, player_id, base_type):
        return []
    return [
        node
        for node in route[:-1]
        if _GRAVITY_RIFT in grid.anomalies_at(node)
        and not rules_hooks.permits(
            rules_hooks.POINT_MOVEMENT_IGNORE_ANOMALIES,
            state,
            player_id,
            {"base_type": base_type, "position": node},
        )
    ]


def rift_bonus(
    state: GameState, grid: HexGrid, route: list[str], player_id: str, base_type: str = ""
) -> int:
    """Premia ruchu z gravity rift na trasie: +1 za każdą RÓŻNĄ szczelinę, z której statek wychodzi
    lub przez którą przelatuje (ta sama szczelina wielokrotnie = +1 raz, ale rzut za każde wyjście
    - R_gravity_rift notes/2, F_vuilraith dimensional-tear/2), plus JEDNO +1, gdy jest choć jedna
    szczelina i działa efekt Crucible (F_vuilraith crucible/2)."""
    nodes = set(rift_nodes(state, grid, route, player_id, base_type))
    # Nav Suite zeruje zwykłe +1, ale Crucible nadal daje swoje +1 (F_vuilraith Crucible 6).
    through = any(_GRAVITY_RIFT in grid.anomalies_at(node) for node in route[:-1])
    if base_type and unit_immunity.immune_to_anomaly(state, player_id, base_type):
        return 0  # no rift bonus for a unit immune to anomalies (PAX Tyrant's Lament)
    extra = through and rules_hooks.permits(
        rules_hooks.POINT_MOVEMENT_RIFT_EXTRA_BONUS, state, player_id
    )
    return len(nodes) + (1 if extra else 0)


def range_bonus(
    state: GameState, grid: HexGrid, route: list[str], player_id: str, base_type: str = ""
) -> int:
    """Everything the ROUTE adds to a ship's move value: gravity rifts and hooks MODIFY
    ``movement.route_bonus`` (D.W.S. Luminous: +1 per own system passed, RULES.md 62.26)."""
    return rift_bonus(state, grid, route, player_id, base_type) + int(rules_hooks.modify(
        rules_hooks.POINT_MOVEMENT_ROUTE_BONUS, state, player_id, 0,
        {"route": list(route), "base_type": base_type},
        without_owner_unit_sources=bool(
            base_type and unit_immunity.ignores_owner_abilities(state, player_id, base_type)
        ),
    ))


def rift_rolls(state: GameState, player_id: str, position: str = "") -> bool:
    """Czy statki gracza rzucają za szczeliny w tym ruchu (Nav Suite / Circlet / Crucible: nie).

    ``position`` = the rift system, so a waiver that spares an anomaly with a frontier token
    (PAX Shared Research) still rolls there; without one the answer is route-level.
    """
    return not _ignores_anomalies(state, player_id, "", position) and not rules_hooks.permits(
        rules_hooks.POINT_MOVEMENT_RIFT_EXTRA_BONUS, state, player_id
    )


def rolls_at(state: GameState, player_id: str, position: str) -> bool:
    """Czy jednostki gracza rzucają za szczelinę w position (Dimensional Tear własny: nie)."""
    return rift_rolls(state, player_id, position) and position not in rules_hooks.forbidden(
        rules_hooks.POINT_MOVEMENT_RIFT_NO_ROLL, state, player_id
    )


def rift_roll_nodes(
    state: GameState, grid: HexGrid, route: list[str], player_id: str
) -> list[str]:
    """Szczeliny trasy, za które statki gracza RZUCAJĄ (R_gravity_rift; bez własnych Dimensional
    Tear i bez rzutów pod Nav Suite / Crucible).

    Asked per rift system, so a waiver that spares an anomaly with a frontier token (PAX Shared
    Research) still rolls in that system.
    """
    return [n for n in rift_nodes(state, grid, route, player_id) if rolls_at(state, player_id, n)]


def _rift_route_within(
    state: GameState,
    grid: HexGrid,
    from_pos: str,
    player_id: str,
    move_value: int,
    base_type: str = "",
) -> list[str] | None:
    """Trasa, na którą statek o ``move_value`` zdąży dzięki +1 za każdą szczelinę (albo None)."""
    max_len = min(move_value + _RIFT_SEARCH_EXTRA, _RIFT_SEARCH_CAP)
    if not _rift_may_help(state, grid, from_pos, player_id, max_len):
        return None
    candidates = legal_routes(
        state, grid, from_pos, player_id, max_len=max_len, cap=120, base_type=base_type,
    )
    for candidate in candidates:
        bonus = range_bonus(state, grid, candidate, player_id, base_type)
        if len(candidate) - 1 <= move_value + bonus:
            return candidate
    return None


# Hook points that add edges to a player's MOVEMENT graph on top of map adjacency (Lost Star
# Chart, Spatial Conduit Cylinder, Quantum Entanglement, Memoria). With none of them a hop count
# on the plain map graph is a lower bound of a legal route's length - the only thing a cheap
# distance prefilter needs (see ``has_extra_adjacency``).
_EXTRA_ADJACENCY_POINTS = (
    rules_hooks.POINT_MOVEMENT_ALPHA_BETA_ADJACENT,
    rules_hooks.POINT_MOVEMENT_EXTRA_ADJACENT,
    rules_hooks.POINT_ADJACENCY_EXTRA_FOR_PLAYER,
    rules_hooks.POINT_MOVEMENT_UNIT_EXTRA_ADJACENT,
)


def has_extra_adjacency(state: GameState, player_id: str) -> bool:
    """Whether the player's movement graph may have edges beyond map adjacency (RULES.md 61.7).

    Read by the cheap distance prefilters of the movement search: with an extra-adjacency hook
    in play a plain-map hop count is no longer a lower bound of a legal route, so they bail out
    instead of risking a wrong answer.
    """
    return any(rules_hooks.hooks_at(point, state, player_id) for point in _EXTRA_ADJACENCY_POINTS)


def _rift_may_help(
    state: GameState, grid: HexGrid, from_pos: str, player_id: str, max_len: int
) -> bool:
    """Whether a gravity rift (or a route bonus) could still make a longer route legal.

    A NECESSARY test, so skipping the exhaustive ``legal_routes`` search when it says "no"
    changes nothing (T-0017):

    * a route-bonus hook (D.W.S. Luminous) needs no rift at all - the search must run;
    * otherwise the route must PASS a rift (entering the active system gives no bonus), so some
      rift lies within ``max_len`` hops of the source AND of the active system. Hop counts come
      from the plain map graph, a lower bound of a legal route while the player has no
      extra-adjacency effect; with one, the search runs.

    ``max_len`` = the search's own cap, so the rift must be reachable within it.
    """
    if rules_hooks.hooks_at(rules_hooks.POINT_MOVEMENT_ROUTE_BONUS, state, player_id):
        return True
    active = state.active_system
    if active is None or has_extra_adjacency(state, player_id):
        return True
    rifts = {p for p in grid.positions if _GRAVITY_RIFT in grid.anomalies_at(p)}
    if not rifts:
        return False
    near_source = _rift_hops(grid, from_pos, rifts, max_len)
    if near_source is None:
        return False
    near_target = _rift_hops(grid, active, rifts, max_len, skip_start=True)
    if near_target is None:
        return False
    return near_source + near_target <= max_len


def _rift_hops(
    grid: HexGrid, start: str, rifts: set[str], limit: int, *, skip_start: bool = False
) -> int | None:
    """Hops from ``start`` to the NEAREST rift on the plain map graph, at most ``limit``.

    ``skip_start`` ignores a rift AT ``start`` (the last node of a route gives no bonus).
    """
    if not skip_start and start in rifts:
        return 0
    seen = {start}
    frontier = [start]
    for step in range(1, limit + 1):
        following: list[str] = []
        for position in frontier:
            for neighbor in grid.neighbors(position):
                if neighbor in seen:
                    continue
                if neighbor in rifts:
                    return step
                seen.add(neighbor)
                following.append(neighbor)
        if not following:
            return None
        frontier = following
    return None


def _can_enter_asteroids(state: GameState, player_id: str, base_type: str = "") -> bool:
    """Czy gracz może wchodzić w pola asteroid (hook PERMIT, np. Antimass Deflectors)."""
    if base_type and unit_immunity.immune_to_anomaly(state, player_id, base_type):
        return True
    return rules_hooks.permits(rules_hooks.POINT_MOVEMENT_ENTER_ASTEROIDS, state, player_id)


def can_enter_supernova(state: GameState, player_id: str, base_type: str = "") -> bool:
    """Czy jednostki gracza wchodzą DO supernowej (Magmus Reactor; R_space_combat: także odwrót)."""
    if base_type and unit_immunity.immune_to_anomaly(state, player_id, base_type):
        return True
    return rules_hooks.permits(rules_hooks.POINT_MOVEMENT_INTO_SUPERNOVA, state, player_id)


def can_pass_supernova(state: GameState, player_id: str, base_type: str = "") -> bool:
    """Czy statki gracza przelatują PRZEZ supernowe (Gashlai Physiology; wejście daje też Magmus
    Reactor - przelot to wejście i wyjście)."""
    return rules_hooks.permits(
        rules_hooks.POINT_MOVEMENT_THROUGH_SUPERNOVA, state, player_id
    ) or can_enter_supernova(state, player_id, base_type)


def build_move_record(
    grid: HexGrid,
    route: list[str],
    player_id: str,
    ships: dict[str, int],
    cargo: list[tuple[str, int, str, str]],
    lost: list[MoveLoss] | None = None,
    boosted: list[str] | None = None,
) -> MoveRecord:
    """Presentation record of a confirmed fleet move (``GameState.last_move``).

    ``cargo`` items are ``(base_type, count, from_zone, from_position)``. Hops are classified
    from the map graph: ``lane`` for plain adjacency, otherwise the link kind (``wormhole`` /
    ``portal``), or ``jump`` for adjacency granted by a hook (Lost Star Chart, Conduit).
    ``lost`` = units a gravity rift removed on the way, with the rift they were lost in.
    ``boosted`` = base types of ships that spent the Gravity Drive bonus on this move.
    """
    hops: list[str] = []
    for a, b in zip(route, route[1:], strict=False):
        kind = grid.link_kind(a, b)
        hops.append("lane" if kind in ("adjacent", "hyperlane") else (kind or "jump"))
    anomalies = {
        pos: sorted(found)
        for pos in dict.fromkeys(route)
        if (found := grid.anomalies_at(pos))
    }
    return MoveRecord(
        player_id=player_id,
        route=list(route),
        hops=hops,
        anomalies=anomalies,
        ships={bt: n for bt, n in ships.items() if n > 0},
        cargo=[
            MoveCargo(base_type=bt, count=n, from_zone=zone, from_position=pos)
            for bt, n, zone, pos in cargo
            if n > 0
        ],
        lost=[loss for loss in lost or [] if loss.count > 0],
        boosted=list(boosted or []),
    )
