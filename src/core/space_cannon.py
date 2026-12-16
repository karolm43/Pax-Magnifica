"""Space Cannon Offense: strzelcy, zasięg (deep), kolejka okna, rzuty, straty (RULES.md 38).

Krok SPACE_CANNON akcji taktycznej. Po ruchu KAŻDY gracz mający jednostki z Space Cannon w
aktywnym systemie (albo ``deepSpaceCannon`` w systemie sąsiednim) może strzelić — nie tylko
aktywny gracz. Kolejka: od aktywnego gracza zgodnie z zegarem, bez graczy pozbawionych celu.
Okno to ``WindowType.SPACE_CANNON`` z ``core/timing.py`` (RULES.md 29.2).

Wszystkie parametry (``hitsOn``, kości, deep) pochodzą z WARIANTU jednostki gracza
(``combat.resolve_unit_variant``), więc ulepszenie (PDS II) samo zmienia zasięg. Funkcje CZYSTE
(``state -> state``); rzuty przez ``core/dice.py`` (seedowalne, w stanie gry).

Stan okna w ``TimingWindow.context`` (tylko str/int):
- ``position`` — aktywny system, ``log`` — JSON listy wpisów (kto, w kogo, trafienia, rzuty,
  straty);
- gdy trwa przypisywanie strat: ``roller``, ``target``, ``hits``, ``rolls`` (JSON).
"""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping
from dataclasses import asdict, dataclass, replace
from typing import Any, cast

from src.core import (
    active_effects,
    battle,
    board_graph,
    capacity,
    chronicle_log,
    destruction,
    entropic_scar,
    exhaust,
    extra_dice,
    galvanize,
    legendary_planets,
    messages,
    planet_stats,
    rules_hooks,
    timing,
    triggers,
    unit_abilities,
    unit_immunity,
    variants,
)
from src.core.combat import resolve_unit_variant
from src.core.dice import DIE_SIDES, count_hits, next_rng, record_table_roll, roll_dice
from src.core.game_events import Duration, GameEvent, Moment
from src.core.game_state import GameState, TacticalStep, TimingWindow, WindowType
from src.core.hex_grid import HexGrid
from src.core.neutral import NEUTRAL_PLAYER_ID, decision_maker
from src.core.registry import StaticDataRegistry
from src.core.unit_catalog import is_space_unit, space_dock_base_types

# Klucze kontekstu okna dotyczące trwającego przypisywania strat.
_PENDING_KEYS = ("roller", "target", "hits", "rolls", "gls")
# Graviton Laser System (RULES.md 57): trafienia strzelca, który go wyczerpał, idą w statki
# niemyśliwskie, o ile są.
GLS = "gls"
# Experimental Battlestation: a space dock chosen in the Movement step fires in the Space Cannon
# Offense step of the same tactical action (C_action_cards/experimental-battlestation/1).
# ``data`` = the ``SpaceCannonShooter`` fields.
EXPERIMENTAL_DOCK = "action_cards:experimental"


def _gls_official(registry: StaticDataRegistry | None) -> bool:
    """Is the official Graviton Laser System in play (R67 §67.8 point 7)?

    In a content set that replaced ``technologies:gls`` the official assignment rule must not
    run under the PAX text; the PAX version gets its own registration (stage work). ``registry``
    ``None`` (trusted-mode call) falls back to the registry bound by the game.
    """
    reg = registry if registry is not None else rules_hooks.bound_registry()
    if reg is None:
        return True
    return bool(variants.official_active(reg, f"technologies:{GLS}"))


def _gls_pax(registry: StaticDataRegistry | None) -> bool:
    """Is the PAX Graviton Laser System in play (its replacement source registered it)?"""
    reg = registry if registry is not None else rules_hooks.bound_registry()
    if reg is None:
        return False
    key = f"technologies:{GLS}"
    source = reg.variant_replaced.get(key)
    return (
        source is not None
        and variants.entry_active(reg, f"technologies:{GLS}", source)
        and rules_hooks.variant_registered(f"technologies:{GLS}", source)
    )


def _gls_active(registry: StaticDataRegistry | None) -> bool:
    """Either version of Graviton Laser System is in play (both can exhaust before firing)."""
    return _gls_official(registry) or _gls_pax(registry)


def gls_exhaust_available(
    state: GameState, registry: StaticDataRegistry | None, player_id: str
) -> bool:
    """Can this player exhaust a Graviton Laser System before firing?

    Official: the assignment rule only. PAX: +1 to every die and the same assignment rule.
    False when the content set replaced the technology with no PAX registration (no rule under
    the new text, no toggle in the panel - R67 §67.8 point 7), when the player does not have it,
    or when it is already exhausted. The web-data flag of the Space Cannon step is this function.
    """
    player = state.players.get(player_id)
    if player is None or GLS not in player.technologies:
        return False
    if GLS in player.exhausted_technologies:
        return False
    return _gls_active(registry)


@dataclass(frozen=True)
class SpaceCannonShooter:
    """Grupa jednostek gracza z Space Cannon w jednym miejscu (statki / planeta)."""

    player_id: str
    base_type: str
    unit_id: str
    name: str
    count: int
    hits_on: int
    dice_per_unit: int
    position: str  # system, w którym stoją
    zone: str  # "space" albo id planety
    deep: bool  # wariant ma deepSpaceCannon (może strzelać z systemu sąsiedniego)
    remote: bool = False  # strzela z systemu SĄSIEDNIEGO do aktywnego
    galvanized: int = 0  # galvanized units: 1 additional die each (RULES.md 62.27)
    # Ships using the SPACE CANNON of a structure (Linkship, RULES.md 62.29): that structure's type.
    borrowed: str = ""

    @property
    def key(self) -> str:
        """Identyfikator grupy (właściciel|system|strefa|typ) - wybór jednostki Plasma Scoring."""
        key = f"{self.player_id}|{self.position}|{self.zone}|{self.base_type}"
        return f"{key}@{self.borrowed}" if self.borrowed else key

    @property
    def total_dice(self) -> int:
        return self.count * self.dice_per_unit + max(0, min(self.galvanized, self.count))

    @property
    def expected_hits(self) -> float:
        """Oczekiwane trafienia grupy: kości × (11 − hitsOn)/10 (d10, wynik ≥ hitsOn)."""
        chance = max(0, min(DIE_SIDES, DIE_SIDES + 1 - self.hits_on)) / DIE_SIDES
        return round(self.total_dice * chance, 2)


@dataclass(frozen=True)
class PendingHits:
    """Trafienia czekające na przypisanie strat przez gracza-cel."""

    roller: str
    target: str
    hits: int
    rolls: list[dict[str, Any]]


# --------------------------------------------------------------------------- strzelcy


def pds_disabled(state: GameState, owner_id: str) -> bool:
    """Czy PDS gracza ``owner_id`` są wyłączone (Disable: tracą PLANETARY SHIELD i SPACE CANNON).

    Efekt jest własnością gracza, który go zagrał, więc pytamy KAŻDEGO gracza przy stole, czy
    wyłącza PDS ``owner_id`` (hook PERMIT ``POINT_PDS_DISABLED``, ctx ``victim``).
    """
    return any(
        rules_hooks.permits(rules_hooks.POINT_PDS_DISABLED, state, pid, {"victim": owner_id})
        for pid in state.players
    )


def granted_space_cannon(
    state: GameState, player_id: str, base_type: str
) -> tuple[int, int] | None:
    """Space Cannon nadany jednostce przez komponent: ``(próg trafienia, kości)`` albo ``None``.

    Hook FORBID punktu ``space_cannon.granted`` jako zbiór napisów ``"<typ>:<próg>:<kości>"``
    (jak ``bombardment.granted_hits_on``); przy wielu bierzemy najniższy próg.
    """
    # A unit that counts as a space dock ("countsAs" in the unit data - the PAX Plenary
    # Orbital) also receives a cannon granted to "spacedock" (Lightrail Ordnance,
    # C_relics "Lightrail Ordnance").
    accepted = {base_type}
    registry = rules_hooks.bound_registry()
    if registry is not None and base_type in space_dock_base_types(registry):
        accepted.add("spacedock")
    best: tuple[int, int] | None = None
    for item in rules_hooks.forbidden(rules_hooks.POINT_SPACE_CANNON_GRANTED, state, player_id):
        unit_type, hits_on, dice = item.split(":")
        if unit_type in accepted and (best is None or int(hits_on) < best[0]):
            best = (int(hits_on), int(dice))
    return best


def _system_shooters(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    position: str,
) -> list[SpaceCannonShooter]:
    """Wszystkie grupy z Space Cannon gracza w systemie ``position`` (statki + planety)."""
    system = state.systems.get(position)
    player = state.players.get(player_id)
    if system is None or player is None:
        return []
    groups: list[tuple[str, dict[str, int]]] = [
        ("space", system.space_units.get(player_id, {}))
    ]
    for planet_id in sorted(system.planet_units):
        groups.append((planet_id, system.planet_units[planet_id].get(player_id, {})))

    shooters: list[SpaceCannonShooter] = []
    pds_off: bool | None = None  # liczone leniwie: tylko gdy gracz w ogóle ma PDS
    for zone, by_type in groups:
        for base_type in sorted(by_type):
            count = by_type[base_type]
            if count <= 0:
                continue
            if unit_abilities.blocked_for(
                state, player_id, base_type, position, registry
            ):
                continue  # Entropic Scar (RULES.md 1.5) or Quietus (62.28)
            if unit_abilities.zone_lost(state, player_id, base_type, zone):
                continue  # Miniaturization: a structure in a space area (RULES.md 62.29)
            if base_type == "pds":
                if pds_off is None:
                    pds_off = pds_disabled(state, player_id)
                if pds_off:
                    continue
            unit = resolve_unit_variant(
                registry,
                player.faction,
                player.technologies,
                base_type,
                player.breakthrough_unlocked, player.breakthrough_flipped,
            )
            unit = rules_hooks.effective_unit(state, player_id, unit)  # Articles of War
            if unit is None:
                continue
            hits_on = unit.space_cannon_hits_on
            dice_per_unit = unit.space_cannon_die_count or 1
            deep = unit.deep_space_cannon
            if hits_on is None:
                # Hook: jednostka bez własnego Space Cannon dostaje go z komponentu (Lightrail
                # Ordnance: stocznia ma SPACE CANNON 5 (x2) także na sąsiednie systemy).
                granted = granted_space_cannon(state, player_id, base_type)
                if granted is None:
                    continue
                hits_on, dice_per_unit = granted
                deep = True
            shooters.append(
                SpaceCannonShooter(
                    player_id=player_id,
                    base_type=base_type,
                    unit_id=unit.id,
                    name=unit.name,
                    count=count,
                    hits_on=hits_on,
                    dice_per_unit=dice_per_unit,
                    position=position,
                    zone=zone,
                    deep=deep,
                    galvanized=galvanize.count(system, zone, player_id, base_type),
                )
            )
    # Attachment z SPACE CANNON „as if it were a unit” (Geoform Titans, RULES.md 62.18): strzela
    # kontroler planety (F_ul geoform 1); grupa jak Custodian's Favour - id attachmentu w roli typu.
    if not unit_abilities.blocked(state, player_id, position, registry):
        for planet_id, owner in sorted(system.planet_owners.items()):
            if owner != player_id:
                continue
            for attachment in planet_stats.attachment_defs(state, registry, planet_id):
                if attachment.space_cannon_hits_on is None:
                    continue
                shooters.append(
                    SpaceCannonShooter(
                        player_id=player_id,
                        base_type=attachment.id,
                        unit_id=attachment.id,
                        name=attachment.name or attachment.id,
                        count=1,
                        hits_on=attachment.space_cannon_hits_on,
                        dice_per_unit=attachment.space_cannon_die_count or 1,
                        position=position,
                        zone=planet_id,
                        deep=False,
                    )
                )
    # Custodian's Favour (Custodia Vigilia): kontrolowany Mecatol Rex sam dostaje SPACE CANNON.
    # To nie jednostka, więc strzelec to „grupa" z id planety w roli typu i strefy.
    mecatol = legendary_planets.mecatol_grants_planet(state, player_id, position)
    cannon = legendary_planets.favour_space_cannon(registry)
    # An effect that USES a unit ability is shut down like a unit's (R_abilities notes/12.1).
    if mecatol is not None and cannon is not None and not unit_abilities.lost(
        state, player_id, position
    ):
        favour = registry.planets[legendary_planets.CUSTODIAN_FAVOUR_PLANET]
        shooters.append(
            SpaceCannonShooter(
                player_id=player_id,
                base_type=mecatol,
                unit_id=favour.id,
                name=favour.legendary_ability_name or favour.name,
                count=1,
                hits_on=cannon[0],
                dice_per_unit=cannon[1],
                position=position,
                zone=mecatol,
                deep=False,
            )
        )
    return shooters


def zone_shooters(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    position: str,
    zone: str,
) -> list[SpaceCannonShooter]:
    """Grupy z Space Cannon gracza w JEDNEJ strefie systemu (np. planeta — Space Cannon Defense)."""
    return [
        s for s in _system_shooters(state, registry, player_id, position) if s.zone == zone
    ]


def fires_remotely(
    state: GameState,
    player_id: str,
    active: str,
    position: str,
    shooter: SpaceCannonShooter,
    grid: HexGrid | None = None,
) -> bool:
    """May ``shooter`` in ``position`` use SPACE CANNON against the ``active`` system?

    DEEP SPACE CANNON does it on its own (RULES.md 38.2); a PERMIT hook adds groups without it
    (PAX Trrakan: units in systems with the owner's command tokens adjacent to the active
    system). ONE reader for ``offense_shooters`` and the range lens ``coverage``.
    """
    if shooter.deep:
        return True
    return rules_hooks.permits(
        rules_hooks.POINT_SPACE_CANNON_REMOTE, state, player_id,
        {"position": position, "active": active, "grid": grid},
    )


def offense_shooters(
    state: GameState,
    grid: HexGrid,
    registry: StaticDataRegistry,
    player_id: str,
) -> list[SpaceCannonShooter]:
    """Strzelcy gracza w Space Cannon Offense aktywnego systemu (S4–S6).

    Jednostki w aktywnym systemie (statki + planety) ORAZ jednostki z ``deepSpaceCannon``
    w systemach sąsiednich (``remote=True``). Pusta lista, gdy brak aktywnego systemu.
    """
    active = state.active_system
    if active is None or entropic_scar.unit_abilities_blocked(state, active, registry):
        # Entropic Scar: SPACE CANNON nie strzela w jednostki w bliźnie (RULES.md 1.5).
        return []
    result = _system_shooters(state, registry, player_id, active)
    # Tactical-action adjacency (SCC, Lazax Gate Folding) works for Deep Space Cannon too; the
    # SHOOTER's own adjacency counts, never the target's (RULES.md 61.7, F_creuss).
    for neighbor in sorted(board_graph.neighbors_for_player(state, grid, player_id, active)):
        result.extend(
            replace(s, remote=True)
            for s in _system_shooters(state, registry, player_id, neighbor)
            if fires_remotely(state, player_id, active, neighbor, s, grid)
        )
    deferred = deferred_dock_shooters(state, registry, player_id)
    result.extend(
        s for s in deferred if not unit_abilities.zone_lost(state, player_id, s.base_type, s.zone)
    )
    result.extend(borrowed_shooters(state, registry, player_id, active, deferred))
    return result


def _structure_cannons(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    position: str,
    deferred: list[SpaceCannonShooter],
) -> list[tuple[int, int, str, str]]:
    """``(hit value, dice, structure type, name)`` of each of the player's structures in the space
    area of ``position`` that has a SPACE CANNON ability a ship may use (Linkship, RULES.md 62.29):
    the unit's own (data / Articles of War), a granted one (Lightrail Ordnance) or an Experimental
    Battlestation choice there (F_ral_nel linkship/2). A disabled PDS gives none (Disable)."""
    system = state.systems.get(position)
    player = state.players.get(player_id)
    if system is None or player is None:
        return []
    found: list[tuple[int, int, str, str]] = []
    chosen = {s.base_type: s for s in deferred if s.position == position and s.zone == "space"}
    for base_type, count in sorted(system.space_units.get(player_id, {}).items()):
        if count <= 0 or is_space_unit(base_type):
            continue
        if base_type == "pds" and pds_disabled(state, player_id):
            continue
        unit = rules_hooks.effective_unit(state, player_id, resolve_unit_variant(
            registry, player.faction, player.technologies, base_type,
            player.breakthrough_unlocked, player.breakthrough_flipped,
        ))
        if unit is None:
            continue
        cannon: tuple[int, int] | None = None
        if unit.space_cannon_hits_on is not None:
            cannon = (unit.space_cannon_hits_on, unit.space_cannon_die_count or 1)
        else:
            cannon = granted_space_cannon(state, player_id, base_type)
        battlestation = chosen.get(base_type)
        if battlestation is not None:
            dock = (battlestation.hits_on, battlestation.dice_per_unit)
            cannon = dock if cannon is None or dock[0] < cannon[0] else cannon
        if cannon is not None:
            found += [(cannon[0], cannon[1], base_type, unit.name)] * count
    return sorted(found, key=lambda c: (c[0], -c[1]))


def borrowed_shooters(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    position: str,
    deferred: list[SpaceCannonShooter] | None = None,
) -> list[SpaceCannonShooter]:
    """Ships in the active system that use the SPACE CANNON of the player's structures in its space
    area (FORBID ``space_cannon.borrowed`` = ``"<ship type>:<once|each>"`` - Linkship I / II,
    RULES.md 62.29). Only in their own system (never adjacent - F_ral_nel linkship/1); each ship
    rolls the structure's dice (linkship/3). "once": each structure serves one ship; "each": every
    ship may use the same structure. ⚠️ ASSUMPTION: each ship uses the best structure left (lowest
    hit value, then more dice) - a combat roll set-up, no choice asked."""
    system = state.systems.get(position)
    player = state.players.get(player_id)
    if system is None or player is None or unit_abilities.blocked(
        state, player_id, position, registry
    ):
        return []
    modes = rules_hooks.forbidden(rules_hooks.POINT_SPACE_CANNON_BORROWED, state, player_id)
    if not modes:
        return []
    cannons = _structure_cannons(state, registry, player_id, position, deferred or [])
    shooters: list[SpaceCannonShooter] = []
    for item in sorted(modes):
        base_type, _, mode = item.partition(":")
        ships = system.space_units.get(player_id, {}).get(base_type, 0)
        if ships <= 0 or not cannons:
            continue
        uses = cannons[:ships] if mode == "once" else [cannons[0]] * ships
        unit = resolve_unit_variant(
            registry, player.faction, player.technologies, base_type,
            player.breakthrough_unlocked, player.breakthrough_flipped,
        )
        if unit is None:
            continue
        groups: dict[tuple[int, int, str, str], int] = {}
        for cannon in uses:
            groups[cannon] = groups.get(cannon, 0) + 1
        tokens = galvanize.count(system, "space", player_id, base_type)
        for (hits_on, dice, structure, name), count in sorted(groups.items()):
            galvanized = min(tokens, count)
            tokens -= galvanized
            shooters.append(SpaceCannonShooter(
                player_id=player_id, base_type=base_type, unit_id=unit.id,
                name=f"{unit.name} ({name})", count=count, hits_on=hits_on,
                dice_per_unit=dice, position=position, zone="space", deep=False,
                galvanized=galvanized, borrowed=structure,
            ))
    return shooters


def defer_dock_shot(state: GameState, shooter: SpaceCannonShooter) -> None:
    """Experimental Battlestation: ``shooter`` (a space dock) joins its owner's roll in the Space
    Cannon Offense step of the current tactical action (MUTATES ``state``).

    C_action_cards/experimental-battlestation/1: "The selected space dock will use the Space
    Cannon ability during the Space Cannon Offense step of the current tactical action."
    """
    active_effects.add_effect(
        state, EXPERIMENTAL_DOCK, Duration.TACTICAL_ACTION, owner=shooter.player_id,
        data=asdict(shooter),
    )


def deferred_dock_shooters(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> list[SpaceCannonShooter]:
    """Space docks ``player_id`` chose with Experimental Battlestation that are still there.

    User decision (RULES.md 53.10): a dock destroyed or removed before the Space Cannon Offense
    step does not fire; a dock now in an Entropic Scar does not fire either (RULES.md 1.5).
    """
    found: list[SpaceCannonShooter] = []
    for effect in active_effects.effects_for(state, player_id, EXPERIMENTAL_DOCK):
        if effect.owner != player_id:
            continue
        shooter = SpaceCannonShooter(**effect.data)
        system = state.systems.get(shooter.position)
        if system is None or unit_abilities.blocked(
            state, player_id, shooter.position, registry
        ):
            continue
        if shooter.zone == "space":
            docks = system.space_units.get(player_id, {}).get(shooter.base_type, 0)
        else:
            docks = system.planet_units.get(shooter.zone, {}).get(player_id, {}).get(
                shooter.base_type, 0
            )
        if docks > 0:
            found.append(replace(shooter, remote=shooter.position != state.active_system))
    return found


def coverage(
    state: GameState, grid: HexGrid, registry: StaticDataRegistry
) -> dict[str, dict[str, tuple[int, float]]]:
    """Pokrycie ostrzałem: ``{pozycja: {player_id: (liczba jednostek, oczekiwane trafienia)}}``.

    Dla każdego kafelka sumuje jednostki z Space Cannon stojące w nim oraz jednostki z
    ``deepSpaceCannon`` w sąsiednich (RULES.md 38.2). Tylko kafelki faktycznie pod ostrzałem.
    Zasila soczewkę „Space Cannon range" (web-data ``pds``).
    """
    by_player_pos: dict[str, dict[str, list[SpaceCannonShooter]]] = {}
    for player_id in state.players:
        for position in state.systems:
            found = _system_shooters(state, registry, player_id, position)
            found += borrowed_shooters(state, registry, player_id, position)  # Linkship
            if found:
                by_player_pos.setdefault(player_id, {})[position] = found

    result: dict[str, dict[str, tuple[int, float]]] = {}
    for position in sorted(grid.positions):
        if entropic_scar.unit_abilities_blocked(state, position, registry):
            continue  # Entropic Scar: nikt nie strzela w jednostki w bliźnie (RULES.md 1.5)
        for player_id, positions in by_player_pos.items():
            covering = list(positions.get(position, []))
            # The shooter's adjacency (RULES.md 61.7) - the same layers as ``offense_shooters``.
            neighbors = board_graph.neighbors_for_player(state, grid, player_id, position)
            for neighbor in sorted(neighbors):
                covering.extend(
                    s for s in positions.get(neighbor, [])
                    if fires_remotely(
                        state, player_id, position, neighbor, s, grid
                    )
                )
            if not covering:
                continue
            count = sum(s.count for s in covering)
            expected = round(sum(s.expected_hits for s in covering), 2)
            result.setdefault(position, {})[player_id] = (count, expected)
    return result


@dataclass(frozen=True)
class CannonRoll:
    """Wynik rzutu jednej grupy strzelców: kości, trafienia i dodatkowa kość (Plasma Scoring)."""

    shooter: SpaceCannonShooter
    dice: list[int]
    hits: int
    extra_dice: int = 0
    modifier: int = 0  # modyfikator wyniku kości (Antimass Deflectors celu: -1)


def plasma_extra_dice(state: GameState, shooter: SpaceCannonShooter) -> int:
    """Ile dodatkowych kości dałby Plasma Scoring tej grupie (0 = właściciel nie ma technologii)."""
    return max(
        0,
        rules_hooks.modify(
            rules_hooks.POINT_SPACE_CANNON_EXTRA_DICE, state, shooter.player_id, 0,
            {"base_type": shooter.base_type, "zone": shooter.zone},
            without_owner_unit_sources=unit_immunity.ignores_owner_abilities(
                state, shooter.player_id, shooter.base_type
            ),
        ),
    )


def cannon_extra(
    state: GameState,
    shooters: list[SpaceCannonShooter],
    plasma_unit: str | None = None,
    extra_picks: Mapping[str, str] | None = None,
) -> dict[str, int]:
    """Dodatkowe kości grup strzelców ``{klucz grupy: kości}`` (``core/extra_dice``).

    ``extra_picks`` = ``{źródło: grupa | auto | none}`` (każde źródło osobno - decyzja
    użytkownika 2026-11-18); ``plasma_unit`` (zgodność wsteczna) = wszystkie źródła tej grupie.

    Raises:
        ValueError: Wybór wskazuje grupę, która nie strzela, albo brak źródła kości.
    """
    if plasma_unit and plasma_unit not in {s.key for s in shooters}:
        raise ValueError("Plasma Scoring: choose one of the units that fire.")
    bonus: dict[str, int] = {}
    for owner in sorted({s.player_id for s in shooters}):
        mine = {s.key: s.hits_on for s in shooters if s.player_id == owner}
        immune = {
            s.key for s in shooters
            if unit_immunity.ignores_owner_abilities(state, s.player_id, s.base_type)
        }
        extra = extra_dice.sources(state, owner, rules_hooks.POINT_SPACE_CANNON_EXTRA_DICE)
        if plasma_unit:
            if plasma_unit not in mine:
                continue
            if not extra:
                raise ValueError("Plasma Scoring is not available.")
            picks = {e.key: plasma_unit for e in extra}
        else:
            keys = {e.key for e in extra}
            picks = {
                k: v for k, v in (extra_picks or {}).items()
                if k in keys and (v in mine or v in (extra_dice.AUTO, "none"))
            }
        bonus.update(extra_dice.assign_for_units(extra, mine, picks, immune))
    return bonus


def roll_cannon(
    state: GameState,
    shooters: list[SpaceCannonShooter],
    target_id: str,
    plasma_unit: str | None = None,
    extra_picks: Mapping[str, str] | None = None,
    *,
    gls_bonus: int = 0,
) -> tuple[GameState, list[CannonRoll], int]:
    """Rzuca Space Cannon grupy strzelców w ``target_id`` (Offense i Defense) — jeden punkt rzutu.

    Hooki (RULES.md 55): ``space_cannon.extra_dice`` (Plasma Scoring: „1 z tych jednostek MOŻE
    rzucić 1 dodatkową kością" - gracz wskazuje grupę kluczem ``plasma_unit``, bez wyboru nie ma
    dodatkowej kości), ``space_cannon.roll_modifier`` pytany o właściciela CELU (Antimass
    Deflectors: -1 do wyniku każdej kości) oraz ``space_cannon.shooter_modifier`` pytany o
    STRZELCA (PAX Magen Defense Grid: +1). ``gls_bonus`` = the PAX Graviton Laser System's +1 to
    every die of the firing player (0 for the official version). Zwraca (stan, rzuty, suma
    trafień). Rzut każdej grupy to osobne ``roll_dice`` (kolejność jak w grze bez hooków).

    Raises:
        ValueError: ``plasma_unit`` nie wskazuje strzelającej grupy albo brak Plasma Scoring.
    """
    # HOOK-CANDIDATE (T-0448): Assail's feed note per shooter group (local import: the faction
    # hooks module sits above this layer).
    from src.core.hooks.factions import firmament

    bonus = cannon_extra(state, shooters, plasma_unit, extra_picks)
    rolled = state
    results: list[CannonRoll] = []
    total_hits = 0
    for shooter in shooters:
        extra = bonus.get(shooter.key, 0)
        ignore_owner = unit_immunity.ignores_owner_abilities(
            state, shooter.player_id, shooter.base_type
        )
        # The target's own technology (Antimass Deflectors: -1 to Space Cannon rolls against its
        # units) skips a target fleet made only of units immune to their owner's techs (Tyrant).
        target_system = state.systems.get(state.active_system or "")
        target_units = (
            target_system.space_units.get(target_id, {}) if target_system is not None else {}
        )
        target_ignores = unit_immunity.all_ignore_owner_abilities(
            state, target_id, target_units
        )
        assail_bonus = rules_hooks.roll_vs(
            state, shooter.player_id, target_id, "space_cannon",
            without_owner_unit_sources=ignore_owner,
        )
        modifier = rules_hooks.modify(
            rules_hooks.POINT_SPACE_CANNON_ROLL_MODIFIER, state, target_id, 0,
            {"shooter": shooter.player_id, "base_type": shooter.base_type},
            without_owner_unit_sources=target_ignores,
        ) + rules_hooks.modify(
            rules_hooks.POINT_SPACE_CANNON_SHOOTER_MODIFIER, state, shooter.player_id, 0,
            {
                "position": shooter.position,
                "zone": shooter.zone,
                "base_type": shooter.base_type,
                "target": target_id,
            },
            without_owner_unit_sources=ignore_owner,
        ) + assail_bonus + gls_bonus
        rolled, dice = roll_dice(rolled, shooter.total_dice + extra)
        firmament.note_assail(
            rolled, shooter.player_id, target_id, "space_cannon", len(dice), assail_bonus,
        )
        hits = count_hits([d + modifier for d in dice], shooter.hits_on)
        total_hits += hits
        results.append(CannonRoll(shooter, dice, hits, extra, modifier))
    return rolled, results, total_hits


# ----------------------------------------------------------------------- cele i kolejka


def _table_order(state: GameState) -> list[str]:
    """Kolejność przy stole (zgodnie z zegarem) tylko dla istniejących graczy."""
    order = [pid for pid in state.seating_order if pid in state.players]
    return order or sorted(state.players)


def target_ships(state: GameState, player_id: str) -> dict[str, int]:
    """Statki gracza w aktywnym systemie (``{base_type: liczba}``) — cele i straty (S7)."""
    active = state.active_system
    system = state.systems.get(active) if active is not None else None
    if system is None:
        return {}
    return {
        bt: c
        for bt, c in sorted(system.space_units.get(player_id, {}).items())
        if c > 0 and is_space_unit(bt)
    }


def cannon_immunity(state: GameState, player_id: str) -> set[str]:
    """Ship types of ``player_id`` in the active system Space Cannon Offense cannot touch.

    Asked of the unit's OWNER, per ship type (PERMIT ``space_cannon.offense_immune``): a hook may
    protect the whole fleet (Quetzecoatl, Solar Flare) or only named ships (Myru Vos protects the
    ships that moved, F_firmament myru-vos 2).
    """
    return {
        base_type
        for base_type in target_ships(state, player_id)
        if rules_hooks.permits(
            rules_hooks.POINT_SPACE_CANNON_OFFENSE_IMMUNE, state, player_id,
            {"base_type": base_type, "position": state.active_system},
        )
    }


def offense_ships(state: GameState, player_id: str) -> dict[str, int]:
    """``target_ships`` minus the ships Space Cannon Offense cannot touch (S3/S7)."""
    immune = cannon_immunity(state, player_id)
    return {
        base_type: count
        for base_type, count in target_ships(state, player_id).items()
        if base_type not in immune
    }


def offense_targets(state: GameState, player_id: str) -> list[str]:
    """Players ``player_id`` may aim Space Cannon at (S3).

    The ACTIVE player chooses any player with ships in the active system that an immunity hook
    does not hide from that shot; the neutral group is one of them ("Neutral units are considered
    to be another player's ships", R_neutral_units notes/8) and is listed last (it is not seated).
    """
    active_id = state.active_player_id
    if active_id is None:
        return []
    if player_id == active_id:
        targets = [
            pid
            for pid in _table_order(state)
            if pid != active_id and offense_ships(state, pid)
        ]
        if offense_ships(state, NEUTRAL_PLAYER_ID):
            targets.append(NEUTRAL_PLAYER_ID)
        return targets
    # Solar Flare / Myru Vos: an immunity hook protects the ACTIVE player's ships from Space
    # Cannon Offense (a per-ship immunity leaves the other ships shotable); Space Cannon Defense
    # (the invasion) is not affected.
    return [active_id] if offense_ships(state, active_id) else []


def offense_queue(
    state: GameState, grid: HexGrid, registry: StaticDataRegistry
) -> list[str]:
    """Kolejka strzelających: od AKTYWNEGO gracza zgodnie z zegarem (S2), bez graczy bez celu."""
    order = _table_order(state)
    active_id = state.active_player_id
    if active_id in order:
        start = order.index(active_id)
        order = order[start:] + order[:start]
    return [
        pid
        for pid in order
        if offense_shooters(state, grid, registry, pid) and offense_targets(state, pid)
    ]


# ------------------------------------------------------------------------- okno i stan


def _window(state: GameState) -> TimingWindow:
    window = state.pending_window
    if window is None or window.window_type is not WindowType.SPACE_CANNON:
        raise ValueError("No Space Cannon window is open.")
    return window


def is_open(state: GameState) -> bool:
    """Czy trwa okno Space Cannon Offense."""
    window = state.pending_window
    return window is not None and window.window_type is WindowType.SPACE_CANNON


def offense_step_window(state: GameState) -> bool:
    """Whether the Space Cannon Offense step timing window is open (a shot pending or empty step).

    Source: ``R_tactical_action`` notes/1 (the five steps happen in every tactical action unless
    explicitly skipped; only space combat has an explicit skip, rules-reference/3) and
    ``C_action_cards`` Emergency Repairs item 0 ("during the Space Cannon Offense step of the
    current action", RULES.md 19.1). Besides the live ``is_open`` pending window, an EMPTY step
    (no shooter - ``open_offense`` opens no ``TimingWindow``) still has its start window while
    the step is current and the offense log is empty (every fire/pass appends an entry and closes
    the window; ``activate_system``/``end_tactical_action`` reset the log per action).
    """
    if is_open(state):
        return True
    if state.pending_window is not None or state.suspended_window is not None:
        return False
    return (
        state.tactical_step is TacticalStep.SPACE_CANNON
        and state.active_system is not None
        and state.active_player_id is not None
        and state.space_cannon_log == "[]"
    )


def read_log(state: GameState) -> list[dict[str, Any]]:
    """Dziennik rozstrzygnięć (kto, w kogo, trafienia, rzuty, straty).

    Gdy okno trwa — z jego kontekstu; po zamknięciu — z ``GameState.space_cannon_log``
    (zachowany do końca akcji taktycznej, żeby panel pokazał wynik).
    """
    if state.pending_window is not None and is_open(state):
        raw = state.pending_window.context.get("log", "[]")
    else:
        raw = state.space_cannon_log
    return cast("list[dict[str, Any]]", json.loads(str(raw)))


_ASSIGN_TAG = "space_cannon:assign"


def assignment_paused(state: GameState) -> bool:
    """True while this step's hit assignment is paused at the destruction point (T-0558).

    The hits were assigned in full; the step waits only for the owner's destruction answer.
    Pending-hits reactions answered in between (Agnlan Oln's reroll, Maneuvering Jets' cancel,
    Scramble) would rewrite the hits and ``_advance`` the window out from under the paused
    assignment - the continuation then found no Space Cannon window. So while paused the hits
    are no longer pending: ``pending_hits`` reports ``None`` (every provider keys on it) and
    the cancel/reroll effects refuse explicitly. Every surface that keys on pending hits
    (engine legal actions, the panel payload, wait reasons, Crash Landing) checks this
    predicate instead of re-deriving the pause.
    """
    paused = state.pending_destruction
    return paused is not None and str(paused.resume.get("tag") or "") == _ASSIGN_TAG


def pending_hits(state: GameState) -> PendingHits | None:
    """Trafienia czekające na przypisanie strat (None, gdy brak albo już przypisane — pauza)."""
    if assignment_paused(state):
        return None
    if not is_open(state):
        return None
    assert state.pending_window is not None
    ctx = state.pending_window.context
    hits = int(ctx.get("hits", 0))
    if hits <= 0:
        return None
    return PendingHits(
        roller=str(ctx["roller"]),
        target=str(ctx["target"]),
        hits=hits,
        rolls=cast("list[dict[str, Any]]", json.loads(str(ctx.get("rolls", "[]")))),
    )


def _set_context(state: GameState, **updates: str | int) -> GameState:
    """Zwraca klon stanu z uzupełnionym kontekstem okna."""
    new_state = state.clone()
    assert new_state.pending_window is not None
    new_state.pending_window.context = {**new_state.pending_window.context, **updates}
    return new_state


def _append_log(state: GameState, entry: dict[str, Any]) -> GameState:
    log = read_log(state)
    log.append(entry)
    return _set_context(state, log=json.dumps(log))


def _advance(state: GameState) -> GameState:
    """Kończy turę bieżącego respondenta; po ostatnim zamyka okno."""
    window = _window(state)
    responder = window.current_responder
    assert responder is not None
    log_json = str(window.context.get("log", "[]"))
    new_state = timing.respond_current(state, responder)
    if timing.is_window_complete(new_state):
        new_state = timing.close_window(new_state)
        # Okno znika, wynik zostaje w stanie (panel pokazuje rozstrzygnięcie).
        new_state.space_cannon_log = log_json
    return new_state


def _advance_in_place(state: GameState) -> None:
    """To samo co ``_advance``, ale MUTUJE ``state`` (dla efektów kart pracujących na klonie)."""
    advanced = _advance(state)
    timing.set_pending_window(state, advanced.pending_window)
    state.space_cannon_log = advanced.space_cannon_log


def open_offense(
    state: GameState, grid: HexGrid, registry: StaticDataRegistry
) -> GameState:
    """Otwiera okno Space Cannon Offense dla aktywnego systemu (lub nic, gdy nikt nie strzela).

    Raises:
        ValueError: Gdy brak aktywnego systemu/gracza albo trwa INNE okno czasowe.
    """
    if state.active_system is None or state.active_player_id is None:
        raise ValueError("Space Cannon Offense needs an active system and active player.")
    if state.pending_window is not None:
        raise ValueError(
            "Another timing window is still open - resolve it before Space Cannon."
        )
    queue = offense_queue(state, grid, registry)
    if not queue:
        nothing = state.clone()
        nothing.space_cannon_log = "[]"
        return nothing
    opened = timing.open_window(
        state,
        WindowType.SPACE_CANNON,
        queue,
        context={"position": state.active_system, "log": "[]"},
    )
    opened.space_cannon_log = "[]"
    return opened


def _without_sustain_trace(state: GameState) -> GameState:
    """Kolejny krok Space Cannon zamyka okno Direct Hit po poprzednim przypisaniu (nowy stan)."""
    if not state.sustain_trace:
        return state
    cleared = state.clone()
    cleared.sustain_trace = []
    return cleared


def _require_turn(state: GameState, player_id: str) -> TimingWindow:
    window = _window(state)
    if assignment_paused(state):
        # pending_hits() is None during the pause, but the step is mid-assignment: nobody
        # fires or passes until the destruction answer finishes it (T-0558).
        raise ValueError(
            "The Space Cannon hits are already assigned - answer the destruction offer first."
        )
    if pending_hits(state) is not None:
        raise ValueError("Assign the pending hits before the next player acts.")
    if window.current_responder != player_id:
        who = messages.player_name(state, None, window.current_responder)
        raise ValueError(f"It is {who}'s turn for Space Cannon now.")
    return window


def fire_offense(
    state: GameState,
    grid: HexGrid,
    registry: StaticDataRegistry,
    player_id: str,
    target_id: str | None = None,
    *,
    exhaust_gls: bool = False,
    plasma_unit: str | None = None,
    extra_picks: Mapping[str, str] | None = None,
) -> GameState:
    """Bieżący gracz strzela WSZYSTKIM swoim Space Cannon (S4/S5) w wybranego gracza (S3).

    ``plasma_unit`` = klucz grupy (``SpaceCannonShooter.key``), której jednostka rzuca 1 kością
    więcej dzięki Plasma Scoring (decyzja gracza; ``None`` = bez dodatkowej kości).

    ``exhaust_gls=True`` = gracz ŚWIADOMIE wyczerpuje Graviton Laser System przed strzałem:
    trafienia trzeba wtedy przypisać do statków niemyśliwskich, o ile są (decyzja gracza).
    Wersja PAX dodaje też +1 do wyniku KAŻDEJ kości tego strzału (rejestracja wariantu).

    Rzuca kośćmi dla każdej grupy strzelców. Gdy są trafienia i cel ma statki, okno czeka na
    przypisanie strat (``assign_hits``); inaczej tura od razu przechodzi dalej.

    Raises:
        ValueError: Zła kolejność, brak strzelców/celu, nielegalny cel.
    """
    timing.require_no_reaction_pause(state)  # pauza ochronna (RULES.md 54.10)
    state = _without_sustain_trace(state)
    _require_turn(state, player_id)
    shooters = offense_shooters(state, grid, registry, player_id)
    if not shooters:
        raise ValueError("This player has no Space Cannon units in range.")
    targets = offense_targets(state, player_id)
    if not targets:
        raise ValueError("No legal target for Space Cannon.")
    if target_id is None:
        if len(targets) != 1:
            raise ValueError("Choose which player to shoot at.")
        target_id = targets[0]
    elif target_id not in targets:
        who = messages.player_name(state, registry, target_id)
        raise ValueError(f"You cannot shoot at {who} with Space Cannon.")

    if exhaust_gls:
        if not _gls_active(registry):
            raise ValueError(
                "Graviton Laser System is replaced in this content set; "
                "its official rule does not apply."
            )
        owner = state.players[player_id]
        if GLS not in owner.technologies or GLS in owner.exhausted_technologies:
            raise ValueError("Graviton Laser System is not ready.")
    gls_bonus = 1 if exhaust_gls and _gls_pax(registry) else 0
    rolled, cannon_rolls, total_hits = roll_cannon(
        state, shooters, target_id, plasma_unit, extra_picks, gls_bonus=gls_bonus
    )
    rolled = rolled.clone()
    active_effects.remove_by_key(rolled, EXPERIMENTAL_DOCK, owner=player_id)  # dock has fired
    if exhaust_gls:
        exhaust.exhaust_technology(rolled, player_id, GLS)
    rolls: list[dict[str, Any]] = [
        {
            "baseType": r.shooter.base_type,
            "name": r.shooter.name,
            "hitsOn": r.shooter.hits_on,
            "position": r.shooter.position,
            "zone": r.shooter.zone,
            "dice": r.dice,
            "hits": r.hits,
            "modifier": r.modifier,
            "extraDice": r.extra_dice,
        }
        for r in cannon_rolls
    ]

    entry: dict[str, Any] = {
        "roller": player_id,
        "target": target_id,
        "hits": total_hits,
        "rolls": rolls,
        "destroyed": {},
        "passed": False,
    }
    rolled = _append_log(rolled, entry)
    triggers.fire(
        rolled, GameEvent.UNIT_ABILITY_USED, Moment.AFTER, subject=player_id,
        ctx={"ability": "space_cannon", "player": player_id, "hits": total_hits,
             "target": target_id},
    )
    if total_hits == 0 or not offense_ships(rolled, target_id):
        return _advance(rolled)
    return _set_context(
        rolled,
        roller=player_id,
        target=target_id,
        hits=total_hits,
        rolls=json.dumps(rolls),
        gls=1 if exhaust_gls else 0,
    )


def pass_offense(state: GameState, player_id: str) -> GameState:
    """Bieżący gracz rezygnuje ze strzału (Space Cannon jest opcjonalny — S1)."""
    timing.require_no_reaction_pause(state)  # pauza ochronna (RULES.md 54.10)
    state = _without_sustain_trace(state)
    _require_turn(state, player_id)
    state = state.clone()
    active_effects.remove_by_key(state, EXPERIMENTAL_DOCK, owner=player_id)  # shot forgone
    logged = _append_log(
        state,
        {
            "roller": player_id,
            "target": "",
            "hits": 0,
            "rolls": [],
            "destroyed": {},
            "passed": True,
        },
    )
    return _advance(logged)


def combat_view(
    state: GameState, target_id: str, registry: StaticDataRegistry | None
) -> dict[str, battle.CombatUnit]:
    """Statki celu jako jednostki walki (Sustain Damage, uszkodzenia) — do przypisania strat.

    Ships protected from Space Cannon Offense (an immunity hook: Quetzecoatl, Solar Flare, the
    Myru Vos moving ships) are not targets, so they are left out of the hittable view.
    """
    reg = registry if registry is not None else rules_hooks.bound_registry()
    active = state.active_system
    if reg is None or active is None:
        return {}
    units = battle.combat_units(
        state, None, reg, kind="space", position=active, planet=None, player_id=target_id
    )
    immune = cannon_immunity(state, target_id)
    return {
        u.base_type: u
        for u in battle.ability_hit_targets(state, target_id, units)
        if u.base_type not in immune
    }


def required_hits(
    state: GameState, target_id: str, registry: StaticDataRegistry | None = None
) -> int:
    """Ile trafień cel musi pokryć: min(trafienia, statki + użycia Sustain Damage) — S7.

    ``R_sustain_damage``: Sustain Damage działa przeciw KAŻDEMU trafieniu, także z Space Cannon.
    """
    pending = pending_hits(state)
    if pending is None:
        return 0
    units = combat_view(state, target_id, registry)
    if not units:
        return min(pending.hits, sum(offense_ships(state, target_id).values()))
    cancels = battle.sustain_cancels(state, target_id)
    absorbable = sum(
        u.count + (cancels * u.sustainable if u.sustain else 0) for u in units.values()
    ) + (cancels if any(u.granted > 0 for u in units.values()) else 0)
    return min(pending.hits, absorbable)


def assign_hits(
    state: GameState,
    target_id: str,
    losses: dict[str, int] | None = None,
    *,
    sustain: dict[str, int] | None = None,
    destroy_damaged: dict[str, int] | None = None,
    galvanized: battle.GalvanizedLosses | None = None,
    registry: StaticDataRegistry | None = None,
    decider: str | None = None,
) -> GameState:
    """The targeted player covers the hits (S7): SUSTAIN DAMAGE or destruction, then next shooter.

    ``losses`` = destroyed UNDAMAGED ships ``{base_type: count}``, ``sustain`` = SUSTAIN DAMAGE uses
    (the ship becomes damaged), ``destroy_damaged`` = destroyed damaged ships. The plan is validated
    by ``battle.plan_losses``, shared with combat and Space Cannon Defense; it must cover
    ``required_hits``.

    ``target_id`` = owner of the ships taking the hits (``pending.target``). Neutral ships have no
    owner to make the decision: the SPEAKER chooses which neutral units are hit outside combat
    (R_neutral_units notes/10.1), so ``decider`` (the acting player) may be the speaker instead of
    the owner. ``None`` = trusted mode, no check.

    Raises:
        ValueError: No hits to assign, wrong player, wrong number/type of losses.
    """
    timing.require_no_reaction_pause(state)  # pauza ochronna (RULES.md 54.10)
    if state.pending_destruction is not None:
        raise ValueError(
            "A destruction is waiting for its owner's answer - resolve it first."
        )
    pending = pending_hits(state)
    if pending is None:
        raise ValueError("There are no Space Cannon hits to assign.")
    if target_id != pending.target:
        raise ValueError("Only the targeted player assigns the hits.")
    if decider is not None:
        allowed = decision_maker(state, pending.target)
        if allowed is not None and decider != allowed:
            who = messages.player_name(state, registry, allowed)
            raise ValueError(
                f"Only {who} decides for the neutral units hit by Space Cannon."
                if pending.target == NEUTRAL_PLAYER_ID
                else "Only the targeted player assigns the hits."
            )
    ships = offense_ships(state, target_id)
    destroy = {bt: c for bt, c in (losses or {}).items() if c > 0}
    sustained = {bt: c for bt, c in (sustain or {}).items() if c > 0}
    destroyed_damaged = {bt: c for bt, c in (destroy_damaged or {}).items() if c > 0}
    for base_type in set(destroy) | set(sustained) | set(destroyed_damaged):
        if base_type not in ships:
            raise ValueError(
                f"Cannot assign hits to {base_type}: only 0 in the system that can take them."
            )
    units = combat_view(state, target_id, registry)
    required = required_hits(state, target_id, registry)
    plan = battle.plan_losses(
        units, sustained, destroy, destroyed_damaged, required,
        battle.sustain_cancels(state, target_id),
    )
    if (
        state.pending_window is not None
        and int(state.pending_window.context.get("gls", 0))
        and _gls_active(registry)
    ):
        non_fighters = sum(n for bt, n in ships.items() if bt != "fighter")
        chosen = sum(
            sustained.get(bt, 0) + destroy.get(bt, 0) + destroyed_damaged.get(bt, 0)
            for bt in ships
            if bt != "fighter"
        )
        if chosen < min(required, non_fighters):
            raise ValueError(
                "Graviton Laser System: hits must be assigned to non-fighter ships if able."
            )

    new_state = state.clone()
    assert new_state.active_system is not None
    parts = battle.LossParts(sustained, destroy, destroyed_damaged, galvanized)
    # Ships go through the one destruction point: Metali Void Shielding may cancel ONE ship's
    # destruction after SUSTAIN DAMAGE (the same pause X-89 uses for ground forces).
    ship_plan = {bt: value for bt, value in plan.items() if is_space_unit(bt)}
    other_plan = {bt: value for bt, value in plan.items() if bt not in ship_plan}
    states: dict[str, Any] = battle.apply_sustain(
        new_state, new_state.active_system, "space", target_id, units, ship_plan, parts
    )
    states.update(
        battle.apply_losses(
            new_state, new_state.active_system, "space", target_id, units, other_plan, parts
        )
    )
    destroyed_ships = battle.destroyed_states(units, ship_plan, parts)
    data: dict[str, Any] = {
        "tag": _ASSIGN_TAG,
        "player": target_id,
        "roller": pending.roller,
        "position": new_state.active_system,
        "sustains": {
            bt: {
                "count": used_states.total,
                "states": {
                    "plain": used_states.plain, "damaged": used_states.damaged,
                    "galvanized": used_states.galvanized, "both": used_states.both,
                },
            }
            for bt, used_states in states.items()
        },
        "losses": {
            bt: count for bt, count in battle.losses_of(units, other_plan).items()
        },
    }
    if destroyed_ships and destruction.destroy(
        new_state, new_state.active_system, "space", target_id,
        {bt: lost.total for bt, lost in destroyed_ships.items()},
        exact=destroyed_ships, resume=data, ships=True,
    ):
        return new_state  # the owner answers; the continuation finishes the step
    data[destruction.REMOVED_KEY] = {
        bt: {
            "plain": lost.plain, "damaged": lost.damaged,
            "galvanized": lost.galvanized, "both": lost.both,
        }
        for bt, lost in destroyed_ships.items()
    }
    return _finish_assign(new_state, registry, data)


@destruction.register_continuation(_ASSIGN_TAG)
def _assign_continuation(
    state: GameState,
    _grid: Any,
    registry: StaticDataRegistry,
    resume: Mapping[str, Any],
) -> GameState:
    """Finishes SPACE CANNON hit assignment after the destruction offer (new state)."""
    return _finish_assign(state, registry, resume)


def _finish_assign(
    state: GameState, registry: StaticDataRegistry | None, data: Mapping[str, Any]
) -> GameState:
    """The tail of one SPACE CANNON hit assignment (new state).

    ``data["losses"]`` = the non-ship removals, ``data[destruction.REMOVED_KEY]`` = the ships that
    really left (a purge may have kept one). The SUSTAIN DAMAGE records, the log and the next
    shooter follow exactly as without a pause.
    """
    player = str(data.get("player") or "")
    position = str(data.get("position") or "")
    roller = str(data.get("roller") or "")
    if not player or state.active_system != position:
        return state
    losses: dict[str, int] = {
        str(base_type): int(count)
        for base_type, count in (data.get("losses") or {}).items()
        if int(count) > 0
    }
    for base_type, raw in (data.get(destruction.REMOVED_KEY) or {}).items():
        gone = sum(int(raw.get(key) or 0) for key in ("plain", "damaged", "galvanized", "both"))
        if gone > 0:
            losses[str(base_type)] = losses.get(str(base_type), 0) + gone
    sustained: dict[str, int] = {}
    for base_type, entry in (data.get("sustains") or {}).items():
        count = int(entry.get("count") or 0)
        if count <= 0:
            continue
        sustained[str(base_type)] = count
        triggers.fire(
            state, GameEvent.UNIT_SUSTAIN_DAMAGE, Moment.AFTER, subject=player,
            ctx={"player": player, "base_type": str(base_type), "count": count,
                 "position": position, "zone": "space"},
        )
    # Ślad dla Direct Hit („after another player's ship uses SUSTAIN DAMAGE to cancel a hit
    # produced by your units” - także poza walką, ruling C_action_cards; RULES.md 53.5.c).
    state.sustain_trace = [
        record
        for base_type, entry in (data.get("sustains") or {}).items()
        for record in battle.sustain_records(
            {"player": player, "base_type": str(base_type), "by": roller, "position": position},
            int(entry.get("count") or 0),
            _states_of(entry.get("states")),
        )
        if int(entry.get("count") or 0) > 0
    ]

    chronicle_log.record_fire(state, roller, player, "space_cannon", losses)
    log = read_log(state)
    if log:
        log[-1]["destroyed"] = losses
        log[-1]["sustained"] = sustained
    assert state.pending_window is not None
    context = {k: v for k, v in state.pending_window.context.items() if k not in _PENDING_KEYS}
    context["log"] = json.dumps(log)
    state.pending_window.context = context
    advanced = _advance(state)
    if data.get(destruction.RESUMED_KEY):
        # T-0558 attempt 3 (Crash Landing): the ships left during ``destruction.resume``,
        # where the pause record is already cleared and the window context still carried the
        # stale hits, so ``unit_ops._note_crash_site`` suppressed the fallback there - and the
        # pre-assignment WHEN window (``reactions_stop._cannon_window``) is closed while
        # paused. Now that the hits are stripped, record the crash site the removal left.
        from src.core import unit_ops  # local: a leaf import, avoids a cycle at module load

        system = advanced.systems.get(position)
        if system is not None:
            unit_ops.note_crash_site(advanced, system, player)
    return _capacity_now(advanced, registry, player)


def _states_of(raw: Any) -> Any:
    """A four-count state map read back from a pause's ``resume`` (JSON gives plain dicts)."""
    from src.core import unit_states  # local: a leaf import

    if not isinstance(raw, Mapping):
        return unit_states.States()
    return unit_states.States(
        **{key: int(raw.get(key) or 0) for key in ("plain", "damaged", "galvanized", "both")}
    )


def _capacity_now(
    state: GameState, registry: StaticDataRegistry | None, target_id: str
) -> GameState:
    """Cel stracił nosicieli: nadwyżkę ładunku usuwa NATYCHMIAST, zanim Space Cannon pójdzie dalej.

    F_xxcha (Indomitus): „their ships are removed by another player's space cannon roll, they must
    immediately remove units to meet their capacity limit. They will not resolve the Space Cannon
    abilities of any of their removed mechs" (RULES.md 39.6 C3, 42.1). Okno ``CAPACITY`` zawiesza
    okno Space Cannon (``timing.interrupt``); gracz sam wybiera, co usuwa.
    """
    position = state.active_system
    if registry is None or position is None:
        return state
    if target_id not in capacity.players_with_excess(state, registry, position):
        return state
    return timing.interrupt(
        state, WindowType.CAPACITY, [target_id], context={"position": position}
    )


# ------------------------------------------------- reakcje kart (RULES.md 53.5.d, MUTUJĄ stan)
# Poniższe funkcje wołają efekty kart akcji grane W REAKCJI: pracują na klonie wołającego
# (jak ``register_effect``), więc zmieniają przekazany ``state`` w miejscu.


def cancel_pending_hits(state: GameState, count: int = 1) -> int:
    """Anuluje do ``count`` trafień czekających na przypisanie (Maneuvering Jets).

    Gdy zostaje 0 trafień, nie ma czego przypisywać: tura strzelającego przechodzi dalej tak,
    jak po rzucie bez trafień. Zwraca liczbę faktycznie anulowanych trafień.

    Raises:
        ValueError: Brak trafień Space Cannon do przypisania.
    """
    if assignment_paused(state):
        raise ValueError(
            "The Space Cannon hits are already assigned - answer the destruction offer first."
        )
    pending = pending_hits(state)
    if pending is None:
        raise ValueError("There are no Space Cannon hits to cancel.")
    cancelled = min(max(0, count), pending.hits)
    left = pending.hits - cancelled
    log = read_log(state)
    if log:
        log[-1]["hits"] = left
        log[-1]["cancelled"] = int(log[-1].get("cancelled", 0)) + cancelled
    window = _window(state)
    context = dict(window.context)
    context["log"] = json.dumps(log)
    if left > 0:
        context["hits"] = left
        window.context = context
        return cancelled
    window.context = {k: v for k, v in context.items() if k not in _PENDING_KEYS}
    _advance_in_place(state)
    return cancelled


def reroll_entries(
    state: GameState,
    entries: list[dict[str, Any]],
    *,
    roller: str,
    multiplier: Callable[[dict[str, Any]], int] | None = None,
    picks: set[tuple[int, int]] | None = None,
    source: tuple[str, str] = ("scramble_frequency", "Scramble Frequency"),
) -> tuple[list[dict[str, Any]], int]:
    """Przerzuca WSZYSTKIE kości zapisanych rzutów (Scramble Frequency) - MUTUJE licznik RNG.

    ``entries`` = wpisy rzutów jak w dzienniku (``dice``, ``hitsOn``, ``modifier``). Liczba kości
    zostaje ta sama (łącznie z dodatkową kością Plasma Scoring), trafienia liczone od nowa
    (``multiplier(wpis)`` = mnożnik trafień, np. X-89 ΩΩ; domyślnie 1). Rzut idzie na stół
    (``record_table_roll``). Zwraca (nowe wpisy, suma trafień).

    ``picks`` = przerzuć TYLKO te kości ``(indeks wpisu, indeks kości)`` (Agnlan Oln: „reroll any
    of those dice"); ``source`` = (id, nazwa) źródła przerzutu na stole kości.
    """
    rng = next_rng(state)
    fresh: list[dict[str, Any]] = []
    total = 0
    all_dice: list[int] = []
    for e_index, entry in enumerate(entries):
        old = [int(d) for d in entry.get("dice", [])]
        dice_now = [
            rng.randint(1, DIE_SIDES) if picks is None or (e_index, d_index) in picks else d
            for d_index, d in enumerate(old)
        ]
        modifier = int(entry.get("modifier", 0))
        factor = multiplier(entry) if multiplier is not None else 1
        hits = count_hits([d + modifier for d in dice_now], int(entry["hitsOn"])) * factor
        fresh.append({**entry, "dice": dice_now, "hits": hits})
        total += hits
        all_dice.extend(
            d for d_index, d in enumerate(dice_now)
            if picks is None or (e_index, d_index) in picks
        )
    thresholds = {int(e["hitsOn"]) for e in entries}
    record_table_roll(
        state, roller, source[0], source[1], all_dice,
        hits_on=thresholds.pop() if len(thresholds) == 1 else None,
        summary=f"{total} hit(s) after the reroll",
    )
    return fresh, total


def reroll_pending(
    state: GameState,
    picks: set[tuple[int, int]] | None = None,
    source: tuple[str, str] = ("scramble_frequency", "Scramble Frequency"),
) -> int:
    """Scramble Frequency na Space Cannon Offense: przerzuca kości rzutu czekającego na straty.

    Zwraca nową liczbę trafień. Po przerzucie bez trafień (albo bez celów do trafienia) tura
    strzelającego przechodzi dalej.

    Raises:
        ValueError: Brak rzutu Space Cannon czekającego na przypisanie strat.
    """
    if assignment_paused(state):
        raise ValueError(
            "The Space Cannon hits are already assigned - answer the destruction offer first."
        )
    pending = pending_hits(state)
    if pending is None:
        raise ValueError("There is no Space Cannon roll to reroll.")
    fresh, total = reroll_entries(
        state, pending.rolls, roller=pending.roller, picks=picks, source=source
    )
    log = read_log(state)
    if log:
        log[-1].update({"hits": total, "rolls": fresh, "rerolled": True})
    window = _window(state)
    context = dict(window.context)
    context["log"] = json.dumps(log)
    if total == 0 or not offense_ships(state, pending.target):
        window.context = {k: v for k, v in context.items() if k not in _PENDING_KEYS}
        _advance_in_place(state)
        return total
    context["hits"] = total
    context["rolls"] = json.dumps(fresh)
    window.context = context
    return total
