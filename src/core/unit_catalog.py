"""Katalog jednostek — jawne tabele reguł (umiejscowienie, kody, asyncId).

Źródło prawdy klasyfikacji jednostek wg docs/RULES.md 2b/2c. Celowo NIE opiera się
na flagach ``isShip``/``isStructure`` z danych AsyncTI4 — są one błędne dla ``mech``
(oznaczony jako statek) i ``warsun`` (oznaczony jako nie-statek). Umiejscowienie
(przestrzeń vs planeta) oraz mapowania kodów trzymamy tutaj, w jawnej tabeli.
"""

from __future__ import annotations

from enum import StrEnum
from functools import cache
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from src.core.game_state import GameState
    from src.core.registry import StaticDataRegistry


class Placement(StrEnum):
    """Gdzie fizycznie stoi jednostka w systemie."""

    SPACE = "SPACE"  # statki w przestrzeni systemu
    PLANET = "PLANET"  # siły naziemne i struktury na planecie


# baseType -> umiejscowienie (wg RULES.md 2b, zweryfikowane w LRR/TI Wiki).
PLACEMENT_BY_BASE_TYPE: dict[str, Placement] = {
    "fighter": Placement.SPACE,
    "destroyer": Placement.SPACE,
    "cruiser": Placement.SPACE,
    "carrier": Placement.SPACE,
    "dreadnought": Placement.SPACE,
    "flagship": Placement.SPACE,
    "warsun": Placement.SPACE,
    "tyrantslament": Placement.SPACE,
    "infantry": Placement.PLANET,
    "mech": Placement.PLANET,
    "pds": Placement.PLANET,
    "spacedock": Placement.PLANET,
    "plenaryorbital": Placement.PLANET,
}

# Oficjalne asyncId AsyncTI4 (zgodne z nazwami grafik assets/units/<kolor>_<asyncId>.png).
ASYNC_ID_BY_BASE_TYPE: dict[str, str] = {
    "fighter": "ff",
    "destroyer": "dd",
    "cruiser": "ca",
    "carrier": "cv",
    "dreadnought": "dn",
    "flagship": "fs",
    "warsun": "ws",
    "tyrantslament": "tyrantslament",
    "infantry": "gf",
    "mech": "mf",
    "pds": "pd",
    "spacedock": "sd",
    "plenaryorbital": "plenaryorbital",
}

# Odwrotne mapowanie: asyncId -> baseType (do edytora God-Mode, który operuje
# w terminach asyncId jak frontend).
BASE_TYPE_BY_ASYNC_ID: dict[str, str] = {
    async_id: base_type for base_type, async_id in ASYNC_ID_BY_BASE_TYPE.items()
}

# Kody używane w polu startingFleet frakcji (INNY zestaw niż asyncId!) -> baseType.
# Patrz RULES.md 2c. Dane AsyncTI4 są miejscami niespójne: większość frakcji używa
# "cr" dla cruisera, ale Keleres używa "ca" (asyncId cruisera). The alias is
# normalized to "cr" when FactionDef is loaded (``models.normalize_starting_fleet``),
# so "ca" is intentionally NOT accepted here.
FLEET_CODE_TO_BASE_TYPE: dict[str, str] = {
    "cr": "cruiser",
    "cv": "carrier",
    "dd": "destroyer",
    "dn": "dreadnought",
    "ff": "fighter",
    "fs": "flagship",
    "ws": "warsun",
    "inf": "infantry",
    "mech": "mech",
    "pds": "pds",
    "sd": "spacedock",
}


# Limity sztuk (supply/plastik) per typ jednostki — ile gracz ma w rezerwie.
# ŹRÓDŁO (nie z pamięci): AsyncTI4 bot, plik
# ``TI4_map_generator_bot/src/main/resources/positions/reinforcements.properties``
# — liczba par współrzędnych na danej jednostce = limit sztuk. Kluczowane przez
# ``asyncId``. UWAGA: celowo BEZ "monument" — monument nie jest standardową
# jednostką z asyncId w naszym katalogu (``ASYNC_ID_BY_BASE_TYPE``); jego obecność
# tutaj tworzyła "widmowy" wiersz w panelu rezerwy (Bug 6).
UNIT_CAP_BY_ASYNC_ID: dict[str, int] = {
    "gf": 12,  # infantry
    "ff": 10,  # fighter
    "mf": 4,  # mech
    "dd": 8,  # destroyer
    "ca": 8,  # cruiser
    "cv": 4,  # carrier
    "dn": 5,  # dreadnought
    "fs": 1,  # flagship
    "ws": 2,  # warsun
    "pd": 6,  # pds
    "sd": 3,  # spacedock
    "tyrantslament": 1,  # Tyrant's Lament (PAX relic, one physical copy)
    "plenaryorbital": 1,  # Plenary Orbital (PAX relic, one physical copy)
}


def placement_of(base_type: str) -> Placement:
    """Umiejscowienie jednostki (przestrzeń/planeta) dla danego ``baseType``.

    Raises:
        KeyError: Gdy ``baseType`` jest nieznany.
    """
    return PLACEMENT_BY_BASE_TYPE[base_type]


def async_id_of(base_type: str) -> str:
    """Oficjalne ``asyncId`` (do grafik) dla danego ``baseType``.

    Raises:
        KeyError: Gdy ``baseType`` jest nieznany.
    """
    return ASYNC_ID_BY_BASE_TYPE[base_type]


def is_space_unit(base_type: str) -> bool:
    """Czy jednostka stoi w przestrzeni systemu (statek)."""
    return PLACEMENT_BY_BASE_TYPE.get(base_type) is Placement.SPACE


def zone_is_space(zone: str) -> bool:
    """Czy strefa to przestrzeń/orbita (``"space"``), a nie konkretna planeta."""
    return zone == "space"


def placement_allows_zone(base_type: str, zone: str) -> bool:
    """Czy dana jednostka MOŻE stać w danej strefie (reguła TI4, RULES.md 26).

    Statek (``Placement.SPACE``) stoi TYLKO w przestrzeni (``"space"``) — nigdy na
    planecie. Siła naziemna / struktura (``Placement.PLANET``: piechota, mech, PDS,
    dok) stoi TYLKO na planecie (strefa = id planety) — nigdy w przestrzeni. Nieznany
    ``baseType`` zwraca False (brak uprawnienia — bezpieczny domyślny).

    To reguła świata (egzekwowana w ``board_edit``), nie tylko podpowiedź UI — chroni
    też przyszłego bota, który woła te same funkcje ``core``.
    """
    placement = PLACEMENT_BY_BASE_TYPE.get(base_type)
    if placement is None:
        return False
    if placement is Placement.SPACE:
        return zone_is_space(zone)
    return not zone_is_space(zone)


@cache
def _space_dock_base_types_cached(registry: StaticDataRegistry) -> tuple[str, ...]:
    found: set[str] = {"spacedock"}
    for unit in registry.units.values():
        if unit.counts_as == "spacedock":
            found.add(unit.base_type)
    return tuple(sorted(found))


def space_dock_base_types(registry: StaticDataRegistry) -> list[str]:
    """Base types that count as a space dock in ``registry``.

    Always includes the official ``"spacedock"``; adds any PAX relic base type whose data entry
    carries ``countsAs: "spacedock"``. Memoized per registry.
    """
    return list(_space_dock_base_types_cached(registry))


def is_space_dock(base_type: str, registry: StaticDataRegistry) -> bool:
    """Whether ``base_type`` counts as a space dock in ``registry``."""
    if base_type == "spacedock":
        return True
    return base_type in _space_dock_base_types_cached(registry)


def dock_systems(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> list[str]:
    """Systems with at least one of the player's space docks (planet or space area).

    The ONE scan for "where can this player use a space dock": ``space_dock_base_types`` decides
    which base types count (the data's ``countsAs`` list, so the Plenary Orbital is a dock
    everywhere). Sorted by position.
    """
    dock_types = set(space_dock_base_types(registry))
    found: list[str] = []
    for position, system in sorted(state.systems.items()):
        zones = [
            system.space_units.get(player_id, {}),
            *(by_player.get(player_id, {}) for by_player in system.planet_units.values()),
        ]
        if any(
            base_type in dock_types and count > 0
            for by_type in zones
            for base_type, count in by_type.items()
        ):
            found.append(position)
    return found


def is_structure(base_type: str, registry: StaticDataRegistry) -> bool:
    """Whether ``base_type`` is a structure in ``registry`` (data ``isStructure`` or counts-as
    space dock)."""
    for unit in registry.units.values():
        if unit.base_type == base_type:
            return bool(unit.is_structure) or unit.counts_as == "spacedock"
    return False
