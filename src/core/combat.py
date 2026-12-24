"""Walka — pomoce liczbowe i wykrycie uczestników (czyste funkcje, bez mutacji stanu).

Etap E3. **Decyzja projektowa:** aplikacja NIE rozstrzyga walki (nie rzuca kośćmi,
nie przypisuje trafień) — gracze robią to fizycznie na stole. Ten moduł dostarcza
WYŁĄCZNIE pomoce liczbowe (ile kości rzuca gracz, na ile trafia, oczekiwana liczba
trafień) oraz wykrywa, kto i jakimi jednostkami bierze udział w walce w danym miejscu.
Faktyczne usunięcie zniszczonych jednostek robi operator przez God-Mode (``board_edit``).

Statystyki jednostek czytamy z ``UnitDef`` przez ``StaticDataRegistry`` (zero statystyk
z pamięci). Dobór wariantu jednostki gracza (ulepszony/frakcyjny) wg posiadanych
technologii i frakcji — reguła spisana w ``docs/RULES.md`` 20.

Funkcje są czyste i nie mutują stanu.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from src.core.game_state import GameState
from src.core.hex_grid import HexGrid
from src.core.models import UnitDef
from src.core.registry import StaticDataRegistry
from src.core.unit_catalog import is_space_unit

# Jednostki przyznawane przez przełom (breakthrough) frakcji — Thunder's Edge.
BREAKTHROUGH_UNIT_IDS: frozenset[str] = frozenset({"mentak_cruiser3", "naaz_voltron"})
# Jednostki z przełomu, które działają dopiero po ODWRÓCENIU karty przełomu (Absolute Synergy:
# „flip this card and place it on top of your mech card” - RULES.md 62.15).
FLIPPED_BREAKTHROUGH_UNIT_IDS: frozenset[str] = frozenset({"naaz_voltron"})
# Rewersy kart jednostek (Z-Grav Eidolon): nigdy nie są wariantem bazowym - obowiązują tylko
# tam, gdzie mówi o tym zdolność awersu (hook ``combat.space_ground_variant``, RULES.md 62.15).
# ``absol_naaz_mech_space``: błąd danych AsyncTI4 - wpis modułu Absol (``homebrewReplacesID``) z
# polem ``source: pok``, więc ładuje się jak oficjalny; jako rewers też nie jest wariantem.
FLIP_SIDE_UNIT_IDS: frozenset[str] = frozenset({"naaz_mech_space", "absol_naaz_mech_space"})


@dataclass(frozen=True)
class UnitCombat:
    """Pomoc liczbowa dla jednego typu jednostki gracza w walce."""

    base_type: str
    unit_id: str  # konkretny wariant (np. "sol_flagship", "cruiser")
    name: str
    count: int
    combat_hits_on: int  # trafia na X+ (rzut kością X lub więcej)
    combat_die_count: int  # ile kości na jednostkę
    # Oczekiwana liczba trafień całej grupy: count * dice * (11 - hitsOn) / 10.
    expected_hits: float


@dataclass(frozen=True)
class PlayerCombat:
    """Siły jednego gracza w walce (lista typów + sumaryczne oczekiwane trafienia)."""

    player_id: str
    units: list[UnitCombat]
    total_dice: int
    expected_hits: float


def resolve_unit_variant(
    registry: StaticDataRegistry,
    faction_id: str | None,
    technologies: list[str],
    base_type: str,
    breakthrough_unlocked: bool = False,
    breakthrough_flipped: bool = False,
) -> UnitDef | None:
    """Wybiera wariant jednostki gracza dla danego ``base_type`` (RULES.md 20).

    Jednostki z przełomu Thunder's Edge (``BREAKTHROUGH_UNIT_IDS``: Corsair Mentaka,
    Eidolon Maximum Naaz-Rokha) wchodzą w grę dopiero przy ``breakthrough_unlocked``
    — nie są częścią startowej floty/zestawu frakcji. Eidolon Maximum wymaga też odwróconej
    karty przełomu (``breakthrough_flipped``, ``FLIPPED_BREAKTHROUGH_UNIT_IDS``). Rewersy kart
    (``FLIP_SIDE_UNIT_IDS``) nie są wybierane nigdy.

    Priorytet (jak w ``web_data._units_owned_for_faction``): frakcyjny-ulepszony >
    generyczny-ulepszony > frakcyjny-bazowy > generyczny-bazowy; przy remisie wariant z listy
    jednostek frakcji w danych. Ulepszenie liczy się
    tylko, gdy gracz ma wymaganą technologię (``required_tech_id``). Zwraca ``None``,
    gdy brak jednostki tego ``base_type`` w rejestrze.
    """
    techs = {t.lower() for t in technologies}
    faction = registry.factions.get(faction_id) if faction_id else None
    faction_unit_ids = set(faction.units) if faction is not None else set()

    def has_tech(unit: UnitDef) -> bool:
        req = unit.required_tech_id
        return req is None or req.lower() in techs

    def belongs(unit: UnitDef) -> bool:
        if unit.id in faction_unit_ids:
            return True
        if unit.upgrades_from_unit_id in faction_unit_ids:
            return True
        if unit.faction is not None and unit.faction == faction_id:
            return True
        # Another faction's unit upgrade whose technology the player holds: only a Valefar
        # Assimilator copy puts it there (no tech id is shared with a generic upgrade -
        # RULES.md 62.24), and the copied faction upgrade beats the generic one (F_nekro 6).
        req = unit.required_tech_id
        return (
            unit.upgrades_from_unit_id is not None and req is not None and req.lower() in techs
        )

    best: UnitDef | None = None
    best_rank: tuple[int, bool, bool] = (-1, False, False)
    for unit in registry.units.values():
        if unit.base_type != base_type:
            continue
        if not has_tech(unit) or unit.id in FLIP_SIDE_UNIT_IDS:
            continue
        if unit.id in BREAKTHROUGH_UNIT_IDS:
            if not breakthrough_unlocked:
                continue  # jednostka z przełomu — dopiero po jego odblokowaniu
            if unit.id in FLIPPED_BREAKTHROUGH_UNIT_IDS and not breakthrough_flipped:
                continue  # karta przełomu leży awersem - mech zostaje zwykłym mechem
            # Corsair kładzie się NA Cruiser II (The Table's Grace, RULES.md 62.8): wymaga też
            # technologii jednostki, którą ulepsza (``upgradesFromUnitId``).
            below = registry.units.get(unit.upgrades_from_unit_id or "")
            if below is not None and not has_tech(below):
                continue
        is_faction = unit.faction is not None
        if is_faction and not belongs(unit):
            continue  # cudzy wariant frakcyjny
        is_upgrade = unit.upgrades_from_unit_id is not None
        mine = belongs(unit)
        # Ranking: frakcyjny-ulepszony(3) > generyczny-ulepszony(2) >
        # frakcyjny-bazowy(1) > generyczny-bazowy(0).
        rank = 2 * (
            3 if mine and is_upgrade else 2 if is_upgrade else 1 if mine else 0
        )
        # Jednostka odblokowana technologią (np. War Sun, ``ws``) wygrywa z
        # placeholderem bez statystyk (``nowarsun``) o tym samym ranku.
        if unit.required_tech_id is not None:
            rank += 1
        # Jednostka z przełomu położona NA karcie jednostki (Corsair na Cruiser II, Eidolon
        # Maximum na karcie mecha) wygrywa z nią.
        if unit.id in BREAKTHROUGH_UNIT_IDS:
            rank += 2
        # Remis rangi (kilka wersji jednostki frakcji, np. Iconoclast / Iconoclast TE): wygrywa
        # wariant wymieniony w danych frakcji (``faction.units``), nie kolejność rejestru.
        # A faction-specific unit beats a generic one of the same rank (a Valefar copy of a
        # faction upgrade next to the generic upgrade - F_nekro valefar-assimilator 6).
        key = (rank, unit.faction is not None, unit.id in faction_unit_ids)
        if key > best_rank:
            best_rank = key
            best = unit
    return best


def breakthrough_flags(player: Any | None) -> tuple[bool, bool]:
    """The ``(breakthrough_unlocked, breakthrough_flipped)`` pair of a player (``(False,
    False)`` without one) - the ONE place that unpacks the two flags for helpers that take
    faction/technologies instead of a ``PlayerState``."""
    if player is None:
        return False, False
    return bool(player.breakthrough_unlocked), bool(player.breakthrough_flipped)


def player_variant(
    registry: StaticDataRegistry, player: Any | None, base_type: str
) -> UnitDef | None:
    """Wariant jednostki ``base_type`` gracza ze WSZYSTKIMI jego przełącznikami (technologie,
    przełom odblokowany i odwrócony) - jedno miejsce dla kodu, który ma ``PlayerState``.
    ``player=None`` (no player at the site) resolves the generic variant."""
    if player is None:
        return resolve_unit_variant(registry, None, [], base_type, False, False)
    return resolve_unit_variant(
        registry, player.faction, list(player.technologies), base_type,
        *breakthrough_flags(player),
    )


def cost_variant_for(
    registry: StaticDataRegistry,
    faction_id: str | None,
    technologies: list[str],
    base_type: str,
) -> UnitDef | None:
    """The variant whose COST a player pays/gets (Q-1, T-0914 attempt 2): resolved WITHOUT
    the breakthrough flags, i.e. exactly the unit under the breakthrough card - Eidolon
    Maximum costs what the mech under it costs (2), a Corsair what Cruiser II costs (2).
    No ruling decides the breakthrough units' own cost (``naaz_voltron`` prints none); until
    one does, every cost/production-offer reader keeps this HEAD result through here.
    Sites that already resolved WITH the flags at HEAD keep their own reader."""
    return resolve_unit_variant(registry, faction_id, technologies, base_type, False, False)


def cost_variant(
    registry: StaticDataRegistry, player: Any | None, base_type: str
) -> UnitDef | None:
    """``cost_variant_for`` for a site that holds the ``PlayerState`` (or ``None``)."""
    if player is None:
        return cost_variant_for(registry, None, [], base_type)
    return cost_variant_for(registry, player.faction, list(player.technologies), base_type)


def _player_combat(
    registry: StaticDataRegistry,
    state: GameState,
    grid: HexGrid | None,
    *,
    kind: str,
    position: str,
    planet: str | None,
    player_id: str,
    defender: bool,
) -> PlayerCombat:
    """The help numbers of one side, taken from ``battle_units.combat_units`` - the SAME groups
    (variant, hooks, terrain, extra dice) the real fight rolls (audit 2026-12-01, section 4)."""
    from src.core import battle_units  # local: battle_units imports this module

    groups = battle_units.combat_units(
        state, grid, registry, kind=kind, position=position, planet=planet,
        player_id=player_id, defender=defender,
    )
    units = [
        UnitCombat(
            base_type=g.base_type,
            unit_id=g.unit_id,
            name=g.name,
            count=g.count,
            combat_hits_on=g.hits_on,
            combat_die_count=g.dice_per_unit,
            expected_hits=g.expected_hits,
        )
        for g in groups
        if g.count > 0 and not g.shield
    ]
    return PlayerCombat(
        player_id=player_id,
        units=units,
        total_dice=sum(g.total_dice for g in groups if not g.shield),
        expected_hits=round(sum(g.expected_hits for g in groups if not g.shield), 2),
    )


def _participants(
    registry: StaticDataRegistry,
    state: GameState,
    grid: HexGrid | None,
    position: str,
    *,
    kind: str,
    planet: str | None,
    present: list[str],
) -> list[PlayerCombat]:
    from src.core import combat_odds  # local: combat_odds imports battle_units -> this module

    if len(present) < 2:
        return []
    attacker = combat_odds.pick_attacker(state, position, planet or "space", present)
    result = [
        _player_combat(
            registry, state, grid, kind=kind, position=position, planet=planet,
            player_id=pid, defender=pid != attacker,
        )
        for pid in present
    ]
    result = [r for r in result if r.units]
    return result if len(result) >= 2 else []


def space_combat_participants(
    registry: StaticDataRegistry, state: GameState, position: str,
    grid: HexGrid | None = None,
) -> list[PlayerCombat]:
    """Uczestnicy walki KOSMICZNEJ w systemie: gracze maj?cy statki w przestrzeni.

    Zwraca list? ``PlayerCombat`` (po jednym na gracza obecnego statkami), tylko gdy
    walcz?cych jest ?2 (inaczej pusta lista ? nie ma walki). Liczby pochodz? z
    ``battle_units.combat_units`` (te same ko?ci co w prawdziwej walce); ``grid`` w??cza
    modyfikator terenu (mg?awica).
    """
    system = state.systems.get(position)
    if system is None:
        return []
    present = [
        pid for pid, by_type in sorted(system.space_units.items())
        if any(is_space_unit(bt) and c > 0 for bt, c in by_type.items())
    ]
    return _participants(
        registry, state, grid, position, kind="space", planet=None, present=present
    )


def ground_combat_participants(
    registry: StaticDataRegistry, state: GameState, position: str, planet: str,
    grid: HexGrid | None = None,
) -> list[PlayerCombat]:
    """Uczestnicy walki NAZIEMNEJ na planecie: gracze maj?cy tam jednostki naziemne.

    Analogicznie do ``space_combat_participants``, ale dla jednostek na planecie
    (piechota, mechy). Zwraca list? tylko gdy walcz?cych ?2.
    """
    system = state.systems.get(position)
    if system is None:
        return []
    by_player = system.planet_units.get(planet, {})
    present = [
        pid for pid, by_type in sorted(by_player.items())
        if any(not is_space_unit(bt) and c > 0 for bt, c in by_type.items())
    ]
    return _participants(
        registry, state, grid, position, kind="ground", planet=planet, present=present
    )
