"""Odwroty w walce kosmicznej: dozwolone systemy i wykonanie odwrotu (RULES.md 39.5).

Moduł nie zna przebiegu walki (kroki, okna) — to robi ``core/battle.py``. Tu są czyste reguły:

- ``retreat_destinations`` — systemy, do których gracz może się wycofać (O4);
- ``perform_retreat`` — przeniesienie statków z ruchem + ładunku, usunięcie tego, czego nie da
  się zabrać, i położenie żetonu dowodzenia w systemie docelowym (O5/O6).

Retreating OUT of a gravity rift rolls for removal like any other move (``R_gravity_rift``
notes/8): every non-fighter ship and every Fighter II that moves on its own rolls, a transported
unit leaves the board with its ship, and when the whole fleet is lost no command token is placed.

Funkcje CZYSTE (``state -> state`` przez klon). Walidacja twarda: ``ValueError`` → HTTP 422.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from src.core import (
    board_graph,
    command_tokens,
    floating_structures,
    ion_storm,
    rules_hooks,
    unit_immunity,
    unit_ops,
    unit_states,
)
from src.core.combat import breakthrough_flags, player_variant
from src.core.game_state import GameState, MoveLoss, SystemState
from src.core.hex_grid import HexGrid
from src.core.movement import (
    _CARGO_BASE_TYPES,
    CargoPickup,
    _can_enter_asteroids,
    _capacity_provided,
    _capacity_used,
    can_enter_supernova,
    fire_ships_moved,
    planet_cargo_forbidden,
    rift_exit_losses,
    wormhole_link_blocked,
)
from src.core.registry import StaticDataRegistry
from src.core.unit_catalog import is_space_unit
from src.core.unit_ops import UnitCause

# Anomalie blokujące odwrót (O4): supernowa nieprzejezdna; pole asteroid tylko z Antimass
# Deflectors. Mgławica NIE blokuje - R_nebula notes/2-3 (decyzja użytkownika 2026-11-24):
# do mgławicy wolno wejść, także odwrotem, choć nie jest systemem aktywnym.
_SUPERNOVA = "SUPERNOVA"
_ASTEROID = "ASTEROID_FIELD"

_GROUND_FORCES = frozenset({"infantry", "mech"})

# Domyślna kolejność ładunku tylko dla botów i przypadków wymuszonych - gracz wybiera sam
# (RULES.md 39.5, ``require_choices``; decyzja użytkownika 2026-11-30).
_AUTO_CARGO_ORDER = ("mech", "infantry", "fighter")

# Pule żetonów na arkuszu dowodzenia (gdy rezerwa pusta — O6). Kolejność = domyślna
# (⚠️ ZAŁOŻENIE, RULES.md 39.5); gracz może wskazać pulę jawnie.
TOKEN_POOLS: dict[str, str] = {
    "tactic": "tactical",
    "fleet": "fleet",
    "strategy": "strategic",
}
# The player may pick a pool or "Auto" = the order of ``TOKEN_POOLS`` (user decision 2026-11-30:
# a command-sheet pool choice is always a manual pick plus "Auto" - Diplomacy, Skilled Retreat).
AUTO_POOL = "auto"


@dataclass
class RetreatResult:
    """Co się stało przy odwrocie (do dziennika walki i animacji okna bitwy)."""

    moved: dict[str, int] = field(default_factory=dict)
    removed: dict[str, int] = field(default_factory=dict)
    token_placed: bool = False
    token_from: str | None = None  # "reinforcements" albo nazwa puli z ``TOKEN_POOLS``
    # Units a gravity rift took on the way out, with the rift system (presentation only).
    lost: list[MoveLoss] = field(default_factory=list)


def _other_ships(system: SystemState, player_id: str) -> bool:
    """Czy w przestrzeni systemu stoją statki innego gracza (blokada O4)."""
    return any(
        count > 0 and is_space_unit(base_type)
        for pid, by_type in system.space_units.items()
        if pid != player_id
        for base_type, count in by_type.items()
    )


def _foreign_units(system: SystemState, player_id: str) -> bool:
    """Czy w systemie stoją jakiekolwiek jednostki innego gracza (statki, naziemne, struktury)."""
    if any(
        count > 0
        for pid, by_type in system.space_units.items()
        if pid != player_id
        for count in by_type.values()
    ):
        return True
    return any(
        count > 0
        for by_player in system.planet_units.values()
        for pid, by_type in by_player.items()
        if pid != player_id
        for count in by_type.values()
    )


def _has_presence(system: SystemState, player_id: str) -> bool:
    """Jednostki gracza (przestrzeń lub planeta) albo kontrolowana planeta (O4)."""
    if any(c > 0 for c in system.space_units.get(player_id, {}).values()):
        return True
    if any(
        c > 0
        for by_player in system.planet_units.values()
        for c in by_player.get(player_id, {}).values()
    ):
        return True
    return player_id in system.planet_owners.values()


def ship_movement_locked(state: GameState, position: str, player_id: str) -> bool:
    """Benediction (RULES.md 62.23): "neither player can retreat or resolve abilities that would
    move their ships" - the space combat in ``position`` forbids every ship-moving effect of its
    two participants (retreats, Skilled Retreat, Foresight). ``retreat_destinations`` and
    ``ships_move_destinations`` are the single gate for those, so each ability checks itself.
    """
    combat = state.active_combat
    return (
        combat is not None and combat.no_retreat
        and combat.position == position
        and player_id in (combat.attacker, combat.defender)
    )


def movable_ships(
    state: GameState,
    registry: StaticDataRegistry | None,
    position: str,
    player_id: str,
) -> dict[str, int]:
    """Ships that retreat on their own from ``position`` (a move value; the ONE list).

    Heavy structures that move as ships (Floating Factory) count too. Used by the destination
    check (an all-anomaly-immune fleet may retreat into a supernova/asteroid field) and by
    ``retreat_in_place``; a missing registry (no data bound) means "unknown" - empty.
    """
    reg = registry if registry is not None else rules_hooks.bound_registry()
    player = state.players.get(player_id)
    system = state.systems.get(position)
    if reg is None or player is None or system is None:
        return {}
    movers: dict[str, int] = {}
    for base_type, count in sorted(system.space_units.get(player_id, {}).items()):
        if count <= 0:
            continue
        unit = player_variant(reg, player, base_type)
        if (
            unit is not None
            and (unit.move_value or 0) > 0
            and floating_structures.moves_as_ship(state, player_id, base_type)
        ):
            movers[base_type] = count
    return movers


def _no_anomaly_effect(state: GameState, player_id: str, ships: dict[str, int] | None) -> bool:
    """Whether EVERY retreating ship is immune to anomalies (PAX Tyrant's Lament).

    A mixed fleet is not: a normal ship in it still cannot enter a supernova/asteroid field.
    """
    if not ships:
        return False
    return all(
        count <= 0 or unit_immunity.immune_to_anomaly(state, player_id, base_type)
        for base_type, count in ships.items()
    )


def retreat_destinations(
    state: GameState, grid: HexGrid, position: str, player_id: str,
    ships: dict[str, int] | None = None,
) -> list[str]:
    """Systemy, do których gracz może się wycofać z walki w ``position`` (O4), posortowane.

    Hook PERMIT ``retreat.anywhere`` (Dark Energy Tap) znosi wymóg własnej obecności: wolno
    wycofać się do sąsiedniego systemu, w którym nie ma jednostek żadnego innego gracza
    (statków, sił naziemnych ani struktur). ``ships`` = the retreating ships; a fleet whose every
    ship is immune to anomalies may retreat into a supernova/asteroid field (Tyrant's Lament).
    """
    if ship_movement_locked(state, position, player_id):
        return []  # Benediction: no ship-moving effect of a combatant (RULES.md 62.23)
    no_anomaly = _no_anomaly_effect(state, player_id, ships)
    can_enter_asteroids = _can_enter_asteroids(state, player_id) or no_anomaly
    into_supernova = can_enter_supernova(state, player_id) or no_anomaly
    anywhere = rules_hooks.permits(rules_hooks.POINT_RETREAT_ANYWHERE, state, player_id)
    result: list[str] = []
    # Tactical-action adjacency (SCC, Lazax Gate Folding) and the retreating player's own
    # adjacency (RULES.md 61.7) also allow a retreat.
    own = board_graph.extra_adjacent_for_player(state, player_id, position, grid)
    for neighbor in sorted(board_graph.neighbors_for_player(state, grid, player_id, position)):
        if neighbor not in own and wormhole_link_blocked(
            grid, state, player_id, position, neighbor
        ):
            continue
        anomalies = grid.anomalies_at(neighbor)
        if _SUPERNOVA in anomalies and not into_supernova:
            continue  # R_space_combat: odwrót do supernowej tylko z Magmus Reactor
        if _ASTEROID in anomalies and not can_enter_asteroids:
            continue
        system = state.systems.get(neighbor)
        if system is None:
            if anywhere:  # pusty system (Dark Energy Tap): brak cudzych jednostek
                result.append(neighbor)
            continue
        if _other_ships(system, player_id):
            continue
        if _has_presence(system, player_id) or (
            anywhere and not _foreign_units(system, player_id)
        ):
            result.append(neighbor)
    return result


def _auto_cargo(
    space_cargo: dict[str, int], free: int, cost: dict[str, int]
) -> list[CargoPickup]:
    """Domyślny ładunek: mechy → piechota → myśliwce z przestrzeni, do zapełnienia pojemności."""
    picked: list[CargoPickup] = []
    for base_type in _AUTO_CARGO_ORDER:
        have = space_cargo.get(base_type, 0)
        unit_cost = cost.get(base_type, 1)
        if have <= 0:
            continue
        take = have if unit_cost == 0 else min(have, free // unit_cost)
        if take > 0:
            picked.append(CargoPickup(base_type=base_type, count=take, from_zone="space"))
            free -= take * unit_cost
    return picked


class RetreatRefusedError(ValueError):
    """The answer given for a retreat - its destination, cargo or token pool - is refused.

    Raised by exactly these checks:

    - ``require_choices``: a cargo or pool that is a real choice was not named;
    - ``_retreat_plan`` (so ``validate_retreat`` and ``retreat_in_place``): an unknown pool,
      a destination that is not allowed, or an illegal cargo;
    - ``_require_pool_token``: the named pool has no command token (``validate_retreat`` up
      front, ``retreat_in_place`` when it places the token).

    Every other refusal around a retreat stays a plain ``ValueError``: nowhere to retreat to
    when announcing (``battle.announce_retreat``), the wrong combat step
    (``battle.retreat_from_combat``), the Ion Storm wormhole choice, and errors from hooks.

    A ``ValueError`` so every caller/route keeps its behaviour, but a distinct type so a
    read-only legality check can tell an illegal answer apart from an error raised inside a
    hook while computing answers, which must surface.
    """


def _require_pool_token(state: GameState, player_id: str, pool: str) -> None:
    """Refuses a named command-sheet pool (a ``TOKEN_POOLS`` key) that holds no token."""
    if command_tokens.pool_count(state, player_id, TOKEN_POOLS[pool]) <= 0:
        raise RetreatRefusedError(f"Your {pool} pool has no command token.")


@dataclass(frozen=True)
class CargoCandidate:
    """Units a retreating fleet may load: ``zone`` is ``"space"`` or a controlled planet id."""

    base_type: str
    from_zone: str
    count: int
    cost: int
    galvanized: int = 0  # galvanized units among them (RULES.md 62.27)


@dataclass(frozen=True)
class RetreatLoad:
    """What the retreating ships can carry and what is there to be carried (O5)."""

    capacity: int
    items: tuple[CargoCandidate, ...]
    # Fighters that move on their own (Fighter II) and may instead be declared as transported -
    # the owner chooses for each fighter (R_gravity_rift notes/8.1). A real choice only when a
    # ship provides capacity; otherwise every fighter has to move itself.
    fighter_choices: int = 0

    @property
    def space_forced(self) -> bool:
        """Only one legal load of the space area: everything fits, or only one unit type (of
        identical units - with some of them galvanized the owner chooses which are left)."""
        space = [i for i in self.items if i.from_zone == "space" and i.cost > 0]
        mixed = any(0 < i.galvanized < i.count for i in space)
        return sum(i.cost * i.count for i in space) <= self.capacity or (
            len(space) <= 1 and not mixed
        )


def retreat_load(
    state: GameState, registry: StaticDataRegistry, position: str, player_id: str
) -> RetreatLoad:
    """Cargo options of ``player_id``'s retreat from ``position`` (read-only, 39.5 O5)."""
    player = state.players.get(player_id)
    faction = player.faction if player is not None else None
    techs = player.technologies if player is not None else []
    system = state.systems.get(position)
    if system is None:
        return RetreatLoad(0, ())
    capacity = 0
    movers = False
    fighters = 0  # fighters with their own move value (Fighter II) - see ``fighter_choices``
    space: dict[str, int] = {}
    for base_type, count in sorted(system.space_units.get(player_id, {}).items()):
        if count <= 0:
            continue
        unit = player_variant(registry, player, base_type)
        mover = floating_structures.moves_as_ship(state, player_id, base_type)
        if mover and unit is not None and (unit.move_value or 0) > 0:
            movers = True
            capacity += _capacity_provided(
                registry, faction, techs, base_type,
                *breakthrough_flags(player),
            ) * count
            if base_type == "fighter":
                fighters += count
        elif base_type in _CARGO_BASE_TYPES:
            space[base_type] = count
    if not movers:
        return RetreatLoad(0, ())

    def item(base_type: str, zone: str, count: int) -> CargoCandidate:
        return CargoCandidate(
            base_type, zone, count, _capacity_used(
                registry, faction, techs, base_type,
                *breakthrough_flags(player),
            ),
            unit_states.read(system, zone, player_id, base_type).all_galvanized,
        )

    items = [item(bt, "space", n) for bt, n in space.items()]
    stays = planet_cargo_forbidden(state, player_id)  # PAX Letani Behemoth
    for planet, by_player in sorted(system.planet_units.items()):
        if system.planet_owners.get(planet) != player_id:
            continue
        for base_type, count in sorted(by_player.get(player_id, {}).items()):
            if base_type in _GROUND_FORCES and base_type not in stays and count > 0:
                items.append(item(base_type, planet, count))
    return RetreatLoad(capacity, tuple(items), fighters if capacity > 0 else 0)


def default_cargo(
    state: GameState, registry: StaticDataRegistry, position: str, player_id: str
) -> tuple[CargoPickup, ...]:
    """The cargo ``retreat_in_place`` would take with ``cargo=None`` (bots and forced cases).

    The HTTP route rejects a missing cargo when the player has a real choice (``require_choices``,
    user decision 2026-11-30), so the bot action carries this default explicitly. Ground forces on
    controlled planets stay behind, exactly like the engine's own default.
    """
    load = retreat_load(state, registry, position, player_id)
    space = {item.base_type: item.count for item in load.items if item.from_zone == "space"}
    cost = {item.base_type: item.cost for item in load.items if item.from_zone == "space"}
    return tuple(_auto_cargo(space, load.capacity, cost))


def cargo_by_priority(
    state: GameState,
    registry: StaticDataRegistry,
    position: str,
    player_id: str,
    space_priority: tuple[str, ...],
    *,
    planet_first: bool = False,
) -> tuple[CargoPickup, ...]:
    """A retreat load filled greedily in the caller's priority order (read-only).

    Space units are taken in ``space_priority`` order (types not listed last, name order),
    optionally behind the ground forces on the player's controlled planets
    (``planet_first``). The capacity arithmetic lives here, next to :func:`default_cargo`;
    callers only name the priority. Whether the load is legal for a destination is
    :func:`validate_retreat`'s question, not this one's.
    """
    load = retreat_load(state, registry, position, player_id)
    if load.capacity <= 0:
        return ()
    rank = {base_type: index for index, base_type in enumerate(space_priority)}

    def order(item: CargoCandidate) -> tuple[int, str]:
        return (rank.get(item.base_type, len(rank)), item.base_type)

    space = sorted(
        (item for item in load.items if item.from_zone == "space"), key=order
    )
    ordered = (
        [item for item in load.items if item.from_zone != "space"]
        if planet_first
        else []
    )
    chosen: list[CargoPickup] = []
    room = load.capacity
    for item in [*ordered, *space]:
        take = item.count if item.cost <= 0 else min(item.count, room // item.cost)
        if take > 0:
            chosen.append(CargoPickup(item.base_type, take, item.from_zone))
            room -= take * item.cost
    return tuple(chosen)


def token_pool_choices(
    state: GameState, position: str, player_id: str
) -> list[str]:
    """Command-sheet pools to choose from for a retreat to ``position`` (O6).

    Empty = no choice is needed: the reinforcements have a token, the destination already
    holds one, or no pool has any.
    """
    system = state.systems.get(position)
    if system is not None and player_id in system.command_tokens:
        return []
    player = state.players.get(player_id)
    if player is None or command_tokens.reinforcements(state, player_id) > 0:
        return []
    return [
        name for name, sheet in TOKEN_POOLS.items()
        if command_tokens.pool_count(state, player_id, sheet) > 0
    ]


def require_choices(
    state: GameState,
    registry: StaticDataRegistry,
    position: str,
    player_id: str,
    destination: str,
    cargo: list[CargoPickup] | None,
    token_pool: str | None,
) -> None:
    """A player's retreat must name every real choice (user decision 2026-11-30).

    The engine defaults of ``retreat_in_place`` stay for bots and forced cases only.

    Raises:
        ValueError: The cargo or the command-sheet pool is a real choice and was not given.
    """
    load = retreat_load(state, registry, position, player_id)
    if cargo is None and (not load.space_forced or load.fighter_choices > 0):
        # Fighter II: each fighter must be declared as moving itself or as transported
        # (R_gravity_rift notes/8.1) - an empty list means "all of them move themselves".
        raise RetreatRefusedError("Choose which units your retreating ships carry.")
    if token_pool is None and len(token_pool_choices(state, destination, player_id)) > 1:
        raise RetreatRefusedError(
            "No command token in your reinforcements - choose the pool to take it from."
        )


def perform_retreat(
    state: GameState,
    grid: HexGrid,
    registry: StaticDataRegistry,
    position: str,
    player_id: str,
    destination: str,
    cargo: list[CargoPickup] | None = None,
    token_pool: str | None = None,
    ion_storm_token: bool | None = None,
) -> tuple[GameState, RetreatResult]:
    """Wycofuje jednostki gracza z ``position`` do ``destination`` (O5/O6) - na KLONIE stanu.

    Opakowanie ``retreat_in_place`` (zwraca nowy stan); parametry i błędy jak tam.
    ``ion_storm_token`` = wybór wormholu przy Ion Storm (``ion_storm.note_move``).
    """
    new_state = state.clone()
    result = retreat_in_place(
        new_state, grid, registry, position, player_id, destination, cargo, token_pool
    )
    ships = {bt: n for bt, n in result.moved.items() if is_space_unit(bt)}
    # Odwrót to ruch (F_muaat Nova Seed 1: „the Muaat player may trigger Nova Seed when they
    # retreat”) - ``kind = retreat`` odróżnia go od ruchu akcji taktycznej.
    fire_ships_moved(new_state, player_id, destination, position, ships, kind="retreat")
    # Koniec kroku Retreat: odwrót przez wormhole Ion Storm obraca żeton (Skilled Retreat: nie).
    ion_storm.note_move(new_state, grid, registry, position, destination, ion_storm_token)
    ion_storm.flip_used(new_state)
    return new_state, result


def ships_move_destinations(
    state: GameState, grid: HexGrid, position: str, player_id: str
) -> list[str]:
    """Sąsiednie systemy, do których wolno PRZENIEŚĆ statki kartą (Skilled Retreat), posortowane.

    To NIE odwrót (O4 bez wymogu własnej obecności): wystarczy, że w celu nie ma statków
    innego gracza; nadal odpadają supernowa i pole asteroid bez Antimass Deflectors (mgławica
    dozwolona - R_nebula notes/2). Benediction: a combatant cannot move its ships out
    (``ship_movement_locked`` - RULES.md 62.23). PAX Ipswitch: the opponent cannot resolve
    ship-moving abilities during the combat (``movement.ship_abilities_locked``) - retreats
    stay allowed.
    """
    if ship_movement_locked(state, position, player_id):
        return []
    combat = state.active_combat
    if (
        combat is not None
        and combat.position == position
        and player_id in (combat.attacker, combat.defender)
        and rules_hooks.permits(
            rules_hooks.POINT_MOVEMENT_SHIP_ABILITIES_LOCKED, state, player_id,
            {"position": position},
        )
    ):
        return []
    can_enter_asteroids = _can_enter_asteroids(state, player_id)
    result: list[str] = []
    own = board_graph.extra_adjacent_for_player(state, player_id, position, grid)
    for neighbor in sorted(board_graph.neighbors_for_player(state, grid, player_id, position)):
        if neighbor not in own and wormhole_link_blocked(
            grid, state, player_id, position, neighbor
        ):
            continue
        anomalies = grid.anomalies_at(neighbor)
        if _SUPERNOVA in anomalies and not can_enter_supernova(state, player_id):
            continue  # R_space_combat: odwrót do supernowej tylko z Magmus Reactor
        if _ASTEROID in anomalies and not can_enter_asteroids:
            continue
        system = state.systems.get(neighbor)
        if system is not None and _other_ships(system, player_id):
            continue
        result.append(neighbor)
    return result


def _retreat_plan(
    state: GameState,
    grid: HexGrid,
    registry: StaticDataRegistry,
    position: str,
    player_id: str,
    destination: str,
    cargo: list[CargoPickup] | None,
    token_pool: str | None,
    *,
    destinations: list[str] | None = None,
    carry_all: bool = False,
) -> tuple[dict[str, int], list[CargoPickup], dict[str, int], str | None]:
    """The read-only half of a retreat: movers, chosen cargo, space cargo left behind,
    and the normalized token pool - or ``ValueError`` for a refused destination, cargo
    or pool. Nothing is mutated (``movers`` is a fresh dict from ``movable_ships``)."""
    if token_pool == AUTO_POOL:
        token_pool = None  # "Auto": tactic -> fleet -> strategy (user decision 2026-11-30)
    if token_pool is not None and token_pool not in TOKEN_POOLS:
        raise RetreatRefusedError("That command token pool is not known.")

    player = state.players.get(player_id)
    faction = player.faction if player is not None else None
    techs = player.technologies if player is not None else []
    src0 = state.systems[position]

    # O5: statki z wartością ruchu wycofują się same; myśliwce bez ruchu i siły naziemne
    # w przestrzeni to ładunek; statki bez ruchu zostają w systemie. Myśliwiec z własnym ruchem
    # (Fighter II) może zamiast tego jechać jako ładunek - wybór gracza (R_gravity_rift notes/8.1).
    movers = movable_ships(state, registry, position, player_id)
    space_cargo: dict[str, int] = {
        base_type: count
        for base_type, count in sorted(src0.space_units.get(player_id, {}).items())
        if count > 0 and base_type in _CARGO_BASE_TYPES and base_type not in movers
    }

    # The destination list needs the actual movers: an all-anomaly-immune fleet may retreat into a
    # supernova/asteroid field, a mixed one may not (Tyrant's Lament, T-0176).
    allowed = (
        destinations
        if destinations is not None
        else retreat_destinations(state, grid, position, player_id, movers)
    )
    if destination not in allowed:
        raise RetreatRefusedError(f"Your ships cannot retreat to system {destination}.")

    def capacity_of(ships_of: dict[str, int]) -> int:
        return sum(
            _capacity_provided(
                registry, faction, techs, bt,
                *breakthrough_flags(player),
            ) * n
            for bt, n in ships_of.items()
        )

    capacity = capacity_of(movers)
    cost = {
        bt: _capacity_used(
            registry, faction, techs, bt,
            *breakthrough_flags(player),
        )
        for bt in _CARGO_BASE_TYPES
    }

    if carry_all:
        chosen = [CargoPickup(bt, n) for bt, n in sorted(space_cargo.items())] if movers else []
    elif cargo is None:
        chosen = _auto_cargo(space_cargo, capacity, cost) if movers else []
    else:
        chosen = [c for c in cargo if c.count > 0]
        if chosen and not movers:
            raise RetreatRefusedError("Cargo needs a retreating ship to carry it.")
        need: dict[tuple[str, str], int] = {}
        for item in chosen:
            if item.base_type not in _CARGO_BASE_TYPES:
                raise RetreatRefusedError(f"{item.base_type} cannot be transported.")
            if item.from_zone != "space":
                if item.base_type not in _GROUND_FORCES:
                    raise RetreatRefusedError("Only ground forces can be picked up from a planet.")
                if item.base_type in planet_cargo_forbidden(state, player_id):
                    raise RetreatRefusedError(
                        f"{item.base_type} cannot be transported while it is on a planet."
                    )
                if src0.planet_owners.get(item.from_zone) != player_id:
                    raise RetreatRefusedError(
                        "You can only take ground forces from planets you control "
                        f"({item.from_zone})."
                    )
            key = (item.base_type, item.from_zone)
            need[key] = need.get(key, 0) + item.count
        for (base_type, zone), count in need.items():
            if zone == "space":
                # A Fighter II declared as cargo is taken from the fighters that would move
                # on their own (notes/8.1).
                have = space_cargo.get(base_type, 0) + movers.get(base_type, 0)
            else:
                have = src0.planet_units.get(zone, {}).get(player_id, {}).get(base_type, 0)
            if count > have:
                raise RetreatRefusedError(f"Not enough {base_type} in {zone} to transport.")
        # Fighters that now ride a ship do not move on their own any more: their capacity goes.
        carried_fighters = need.get(("fighter", "space"), 0) - space_cargo.get("fighter", 0)
        if carried_fighters > 0:
            movers["fighter"] -= carried_fighters
            if movers["fighter"] <= 0:
                del movers["fighter"]
            capacity = capacity_of(movers)

    used = sum(cost.get(c.base_type, 1) * c.count for c in chosen)
    if used > capacity and not carry_all:
        raise RetreatRefusedError(
            f"The retreating ships can carry {capacity}, but the cargo needs {used}."
        )
    taken_space: dict[str, int] = {}
    for item in chosen:
        if item.from_zone == "space":
            taken_space[item.base_type] = taken_space.get(item.base_type, 0) + item.count
    left_behind = {
        bt: n - taken_space.get(bt, 0)
        for bt, n in space_cargo.items()
        if n - taken_space.get(bt, 0) > 0
    }
    free = capacity - used
    if not carry_all and any(cost.get(bt, 1) <= free for bt in left_behind):
        raise RetreatRefusedError(
            "Fighters and ground forces in space cannot be left behind while the "
            "retreating ships still have free capacity."
        )

    return movers, chosen, left_behind, token_pool


def validate_retreat(
    state: GameState,
    grid: HexGrid,
    registry: StaticDataRegistry,
    position: str,
    player_id: str,
    destination: str,
    cargo: list[CargoPickup] | None = None,
    token_pool: str | None = None,
    *,
    destinations: list[str] | None = None,
) -> None:
    """Would ``retreat_in_place`` refuse this destination, cargo or pool? (read-only)

    Raises :class:`RetreatRefusedError` (a ``ValueError``) only for refusals about the
    destination, the cargo or the token pool. ``destinations`` is the caller's already
    computed legal list, so the destination search (and its hooks) is not repeated per
    candidate. Execution-time steps that are not part of that question - firing
    ships-moved effects, dice, and the Ion Storm wormhole choice
    (``ion_storm.note_move``) - are not run here, so their errors (and hook errors in
    general, which stay plain ``ValueError``) can never masquerade as an illegal
    cargo/pool/destination.

    Stricter than ``retreat_in_place`` in one case: retreating out of a gravity rift. No dice
    are rolled here, so an empty named pool is always refused, while ``retreat_in_place``
    checks the pool only when it places the token - if the rift destroys every ship, nothing
    arrives, no token is needed and the same retreat succeeds.
    """
    movers, _chosen, _left, pool = _retreat_plan(
        state, grid, registry, position, player_id, destination, cargo, token_pool,
        destinations=destinations,
    )
    if pool is not None and movers:
        dest = state.systems.get(destination)
        already = dest is not None and player_id in dest.command_tokens
        if not already and command_tokens.reinforcements(state, player_id) <= 0:
            _require_pool_token(state, player_id, pool)


def retreat_in_place(
    state: GameState,
    grid: HexGrid,
    registry: StaticDataRegistry,
    position: str,
    player_id: str,
    destination: str,
    cargo: list[CargoPickup] | None = None,
    token_pool: str | None = None,
    *,
    destinations: list[str] | None = None,
    token_pools: bool = True,
    carry_all: bool = False,
) -> RetreatResult:
    """Wycofuje jednostki gracza z ``position`` do ``destination`` (O5/O6) - MUTUJE ``state``.

    ``cargo`` = jawny ładunek (strefa ``"space"`` albo planeta kontrolowana w aktywnym
    systemie); ``None`` = ładunek domyślny (``_auto_cargo``). ``token_pool`` = pula na arkuszu,
    z której idzie żeton, gdy rezerwa jest pusta (``TOKEN_POOLS``; ``None`` = kolejność domyślna).
    ``destinations`` nadpisuje listę dozwolonych celów (Skilled Retreat);
    ``token_pools=False`` = żeton tylko z rezerwy (bez sięgania do puli arkusza).
    ``carry_all=True`` = cały ładunek z przestrzeni jedzie razem ze statkami, także ponad
    pojemność (Skilled Retreat, C_action_cards skilled-retreat/8); nadwyżkę usuwa potem
    sprawdzenie pojemności w systemie docelowym (skilled-retreat/5).

    Raises:
        ValueError: Niedozwolony cel, zły ładunek (przekroczona pojemność, porzucanie ładunku
            przy wolnej pojemności, planeta nie gracza), zła pula żetonów.
    """
    movers, chosen, left_behind, token_pool = _retreat_plan(
        state, grid, registry, position, player_id, destination, cargo, token_pool,
        destinations=destinations, carry_all=carry_all,
    )

    new_state = state  # mutacja w miejscu: walidacja powyżej poprzedza każdą zmianę
    src = new_state.systems[position]
    result = RetreatResult()
    # R_gravity_rift notes/8: retreating OUT of a gravity rift rolls for removal - one die for
    # every non-fighter ship and every Fighter II moving itself; a transported unit leaves the
    # board with its ship. The dice come before anything arrives (notes/5).
    galvanized: dict[str, int] = {}
    if movers:
        movers, chosen, result.lost, galvanized = rift_exit_losses(
            new_state, grid, registry, position, destination, movers, chosen, player_id
        )
        for loss in result.lost:
            result.removed[loss.base_type] = result.removed.get(loss.base_type, 0) + loss.count
    dest = new_state.systems.get(destination)
    if dest is None:  # pusty system (Dark Energy Tap) - jeszcze bez wpisu w stanie
        system_id = grid.system_id_at(destination) if destination in grid.positions else ""
        dest = SystemState(position=destination, system_id=system_id)
        new_state.systems[destination] = dest
    # Uszkodzenia jadą razem z jednostkami do PRZESTRZENI systemu docelowego.
    for base_type, count in movers.items():
        unit_ops.transfer_units(
            new_state, src, "space", dest, "space", player_id, base_type, count,
            galvanized=galvanized.get(base_type),
        )
        result.moved[base_type] = result.moved.get(base_type, 0) + count
    for item in chosen:
        unit_ops.transfer_units(
            new_state, src, item.from_zone, dest, "space", player_id, item.base_type, item.count,
            galvanized=item.galvanized,
        )
        result.moved[item.base_type] = result.moved.get(item.base_type, 0) + item.count
    # O5: ładunek z przestrzeni, którego nie dało się zabrać, jest usuwany.
    for base_type, count in left_behind.items():
        unit_ops.remove_units(
            new_state, src, "space", player_id, base_type, count, UnitCause.REMOVED
        )
        result.removed[base_type] = result.removed.get(base_type, 0) + count

    # O6: żeton dowodzenia w systemie docelowym (tylko gdy coś się wycofało, bez duplikatu).
    if result.moved and player_id not in dest.command_tokens:
        owner = new_state.players.get(player_id)
        if owner is not None:
            if command_tokens.reinforcements(new_state, player_id) > 0:
                command_tokens.take_from_reinforcements(new_state, player_id)
                result.token_from = "reinforcements"
            elif token_pools:
                pools = [token_pool] if token_pool is not None else list(TOKEN_POOLS)
                if token_pool is not None:
                    _require_pool_token(new_state, player_id, token_pool)
                for pool in pools:
                    sheet_pool = TOKEN_POOLS[pool]
                    if command_tokens.pool_count(new_state, player_id, sheet_pool) > 0:
                        command_tokens.spend_from_pool(new_state, player_id, sheet_pool)
                        result.token_from = pool
                        break
            if result.token_from is not None:
                command_tokens.place_token(new_state, dest, player_id)
                result.token_placed = True
    return result
