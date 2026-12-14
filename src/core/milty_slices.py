"""Milty slice geometry, slice value and slice generation (R44 44.5d).

Pure core code: no game state is mutated and no global randomness is used -
callers pass a ``random.Random``. Tile ids are system ids in the active
``StaticDataRegistry``; the blue/red pool excludes Mecatol Rex, Fracture and
home systems, so Discordant Stars tiles (``d100``-``d123``, R67 67.15) are
only ever drawn when the caller's registry actually contains them (PAX).

Slice values are OPTIMAL value (44.5d): per planet the higher of resources
and influence counts and the other counts 0; equal values count as flex.
"""

from __future__ import annotations

import json
import math
import random
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from functools import cache, lru_cache
from itertools import combinations, permutations
from pathlib import Path
from typing import Any

from src import config
from src.core.home_slots import HOME_SLOT_COLORS_6P
from src.core.map_string import is_mecatol_system
from src.core.models import PlanetDef, SystemDef
from src.core.positions import load_positions
from src.core.registry import StaticDataRegistry

SLICE_SIZE = 5

NO_VALID_SLICES_MESSAGE = "No valid slices with these settings - loosen the limits."

_GENERATION_ATTEMPTS = 80
_SLICE_TRIES = 200
_REROLL_TRIES = 600
_PLACEMENT_SEARCH_BUDGET = 20_000

_TIER_NAMES = ("high", "medium", "low", "red")
_TRADE_STATION_TYPE = "SPACESTATION"

# Legendary bonus planets by id (R44 44.5d): the bonus *amounts* are host
# settings; these ids only say which setting applies to which planet.
_HOPES_END_ID = "hopesend"
_EMELPAR_ID = "emelpar"
_INDUSTREX_ID = "industrex"


# --- Slice geometry --------------------------------------------------------


@cache
def slice_positions(home: str) -> tuple[str, ...]:
    """The five board positions of the slice around ``home``, in R44 slot order.

    Slot 0 is the ring-2 system on the line from the home to Mecatol Rex,
    slot 1 the ring-1 system on that line, slot 2 the ring-3 neighbour
    clockwise, slot 3 the ring-3 neighbour counter-clockwise and slot 4 the
    nearest ring-2 system equidistant to this home and the next home
    clockwise (the equidistant system between the two homes, e.g. ``202``
    for home ``301``). Everything is computed from hex geometry.

    Raises:
        ValueError: When ``home`` is not one of the six 6-player home slots.
    """
    homes = list(HOME_SLOT_COLORS_6P)
    if home not in homes:
        raise ValueError(f"Unknown 6-player home position: {home!r}")
    positions = load_positions()
    centre = positions["000"]
    home_hex = positions[home]
    next_home = homes[(homes.index(home) + 1) % len(homes)]
    next_hex = positions[next_home]

    def ring_of(position: str) -> int:
        return positions[position].distance(centre)

    def on_line_to_centre(position: str) -> bool:
        return (
            home_hex.distance(positions[position])
            + positions[position].distance(centre)
            == home_hex.distance(centre)
        )

    slot0_candidates = [
        pos
        for pos in positions
        if ring_of(pos) == 2
        and home_hex.distance(positions[pos]) == 1
        and on_line_to_centre(pos)
    ]
    if len(slot0_candidates) != 1:
        raise ValueError(f"Cannot derive the path to Mecatol for home {home!r}")
    slot1_candidates = [
        pos
        for pos in positions
        if ring_of(pos) == 1
        and on_line_to_centre(pos)
        and positions[pos].distance(positions[slot0_candidates[0]]) == 1
    ]
    if len(slot1_candidates) != 1:
        raise ValueError(f"Cannot derive the path to Mecatol for home {home!r}")

    # Ring-3 positions are numbered clockwise (core.positions), so the next
    # position after the home along the ring is its clockwise neighbour.
    ring3 = sorted(
        (pos for pos in positions if ring_of(pos) == 3), key=lambda pos: int(pos)
    )
    home_index = ring3.index(home)
    slot2 = ring3[(home_index + 1) % len(ring3)]
    slot3 = ring3[(home_index - 1) % len(ring3)]

    equidistant = sorted(
        (home_hex.distance(positions[pos]), pos)
        for pos in positions
        if ring_of(pos) == 2
        and home_hex.distance(positions[pos]) == next_hex.distance(positions[pos])
    )
    if not equidistant:
        raise ValueError(f"Cannot derive the equidistant system for home {home!r}")
    slot4 = equidistant[0][1]

    return (slot0_candidates[0], slot1_candidates[0], slot2, slot3, slot4)


@lru_cache(maxsize=1)
def slice_adjacency() -> tuple[tuple[int, int], ...]:
    """Pairs of slice slots whose board positions are geometric neighbours."""
    positions = load_positions()
    slots = slice_positions("301")
    pairs: list[tuple[int, int]] = []
    for i, first in enumerate(slots):
        for j, second in enumerate(slots):
            if j > i and positions[first].distance(positions[second]) == 1:
                pairs.append((i, j))
    return tuple(pairs)


# --- Slice settings ----------------------------------------------------------

# (python attribute, camelCase dict key) in display order.
_SETTING_KEYS: tuple[tuple[str, str], ...] = (
    ("use_tiers", "useTiers"),
    ("value_min", "valueMin"),
    ("value_max", "valueMax"),
    ("min_optimal_resources", "minOptimalResources"),
    ("min_optimal_influence", "minOptimalInfluence"),
    ("min_alpha_wormholes", "minAlphaWormholes"),
    ("min_beta_wormholes", "minBetaWormholes"),
    ("min_legendary_planets", "minLegendaryPlanets"),
    ("max_legendary_planets", "maxLegendaryPlanets"),
    ("safe_path_to_mecatol", "safePathToMecatol"),
    ("high_quality_adjacent", "highQualityAdjacent"),
    ("safe_centre_tile", "safeCentreTile"),
    ("tech_specialty_value", "techSpecialtyValue"),
    ("trade_station_value", "tradeStationValue"),
    ("entropic_scar_value", "entropicScarValue"),
    ("equidistant_multiplier", "equidistantMultiplier"),
    ("hopes_end_bonus", "hopesEndBonus"),
    ("emelpar_bonus", "emelparBonus"),
    ("industrex_bonus", "industrexBonus"),
    ("other_legendary_bonus", "otherLegendaryBonus"),
    ("supernova_on_path", "supernovaOnPath"),
    ("nebula_on_path", "nebulaOnPath"),
)


_FLOAT_SETTING_ATTRS = frozenset(
    {
        "value_min",
        "value_max",
        "tech_specialty_value",
        "trade_station_value",
        "entropic_scar_value",
        "equidistant_multiplier",
        "hopes_end_bonus",
        "emelpar_bonus",
        "industrex_bonus",
        "other_legendary_bonus",
        "supernova_on_path",
        "nebula_on_path",
    }
)


def _checked_int(name: str, value: Any) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name} must be an integer")
    return value


def _checked_number(name: str, value: Any) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a number")
    number = float(value)
    if not math.isfinite(number):
        raise ValueError(f"{name} must be a finite number")
    return number


@dataclass(frozen=True)
class SliceSettings:
    """Host slice settings (R44 44.5d) with the Milty defaults.

    ``min_optimal_resources`` / ``min_optimal_influence`` are counted as
    R + F and I + F; a limit below 1 is off. ``supernova_on_path`` and
    ``nebula_on_path`` are added amounts (negative by default). The dict form
    uses the camelCase keys of ``_SETTING_KEYS``; unknown keys are refused.
    """

    use_tiers: bool = True
    value_min: float = 9.0
    value_max: float = 13.0
    min_optimal_resources: int = 3
    min_optimal_influence: int = 4
    min_alpha_wormholes: int = 2
    min_beta_wormholes: int = 2
    min_legendary_planets: int = 1
    max_legendary_planets: int = 3
    safe_path_to_mecatol: int = 0
    high_quality_adjacent: int = 0
    safe_centre_tile: int = 0
    tech_specialty_value: float = 0.5
    trade_station_value: float = 1.0
    entropic_scar_value: float = 2.0
    equidistant_multiplier: float = 0.5
    hopes_end_bonus: float = 2.0
    emelpar_bonus: float = 3.0
    industrex_bonus: float = 2.0
    other_legendary_bonus: float = 1.0
    supernova_on_path: float = -2.0
    nebula_on_path: float = -1.0

    def __post_init__(self) -> None:
        if not isinstance(self.use_tiers, bool):
            raise ValueError("useTiers must be a boolean")
        for attr, key in _SETTING_KEYS:
            if attr == "use_tiers":
                continue
            raw = getattr(self, attr)
            if attr in _FLOAT_SETTING_ATTRS:
                object.__setattr__(self, attr, _checked_number(key, raw))
            else:
                _checked_int(key, raw)
        if self.value_min > self.value_max:
            raise ValueError("valueMin must not exceed valueMax")
        if not 0.0 <= self.equidistant_multiplier <= 1.0:
            raise ValueError("equidistantMultiplier must be between 0 and 1")
        for attr, key in (
            ("min_optimal_resources", "minOptimalResources"),
            ("min_optimal_influence", "minOptimalInfluence"),
        ):
            if getattr(self, attr) < 0:
                raise ValueError(f"{key} must not be negative")
        for attr, key in (
            ("min_alpha_wormholes", "minAlphaWormholes"),
            ("min_beta_wormholes", "minBetaWormholes"),
            ("min_legendary_planets", "minLegendaryPlanets"),
            ("max_legendary_planets", "maxLegendaryPlanets"),
            ("safe_path_to_mecatol", "safePathToMecatol"),
            ("high_quality_adjacent", "highQualityAdjacent"),
            ("safe_centre_tile", "safeCentreTile"),
        ):
            if getattr(self, attr) < 0:
                raise ValueError(f"{key} must not be negative")
        if self.min_legendary_planets > self.max_legendary_planets:
            raise ValueError("minLegendaryPlanets must not exceed maxLegendaryPlanets")

    def to_dict(self) -> dict[str, Any]:
        """All settings under their camelCase keys."""
        return {key: getattr(self, attr) for attr, key in _SETTING_KEYS}

    @classmethod
    def from_dict(cls, raw: Mapping[str, Any]) -> SliceSettings:
        """Build from camelCase keys; missing keys keep the defaults.

        Raises:
            ValueError: On an unknown key or an invalid value/range.
        """
        known = {key: attr for attr, key in _SETTING_KEYS}
        unknown = sorted(set(raw) - set(known))
        if unknown:
            raise ValueError(f"Unknown slice setting(s): {', '.join(unknown)}")
        kwargs: dict[str, Any] = {
            known[key]: value for key, value in raw.items()
        }
        return cls(**kwargs)

    @property
    def quality_targets(self) -> tuple[int, int, int]:
        """Required counts: (safe path, high-quality adjacent, safe centre)."""
        return (
            self.safe_path_to_mecatol,
            self.high_quality_adjacent,
            self.safe_centre_tile,
        )


# --- Tile pool and tiers -----------------------------------------------------


def tile_pool(registry: StaticDataRegistry) -> dict[str, tuple[str, ...]]:
    """Active blue/red tile ids by ``tile_back``, sorted.

    Mecatol Rex, Fracture tiles and home systems are excluded (R44 44.5d), so
    the pool is exactly what the caller's registry contains: Discordant
    Stars tiles only appear in a registry that carries them.
    """
    home_systems = {
        faction.home_system
        for faction in registry.factions.values()
        if faction.home_system
    }
    pool: dict[str, list[str]] = {"blue": [], "red": []}
    for tile_id in sorted(registry.systems):
        system = registry.systems[tile_id]
        if system.tile_back not in pool:
            continue
        if is_mecatol_system(tile_id) or system.is_fracture:
            continue
        if tile_id in home_systems:
            continue
        pool[system.tile_back].append(tile_id)
    return {"blue": tuple(pool["blue"]), "red": tuple(pool["red"])}


@lru_cache(maxsize=1)
def _load_tier_data() -> tuple[tuple[str, tuple[str, ...]], ...]:
    path: Path = config.DATA_DIR / "milty" / "tile_tiers.json"
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError(f"Invalid Milty tier data in {path}")
    tiers: list[tuple[str, tuple[str, ...]]] = []
    for tier in _TIER_NAMES:
        entries = raw.get(tier)
        if not isinstance(entries, list) or not all(
            isinstance(entry, str) for entry in entries
        ):
            raise ValueError(f"Invalid Milty tier list {tier!r} in {path}")
        tiers.append((tier, tuple(entries)))
    return tuple(tiers)


def tile_tiers(registry: StaticDataRegistry) -> dict[str, str]:
    """Tier per tile: ``high`` / ``medium`` / ``low`` for blue, ``red`` for red.

    Tier ids that are not in the registry pool (e.g. Discordant Stars tiles
    in an official game, or the green tile ``118``) are ignored.

    Raises:
        ValueError: When an active blue/red pool tile has no tier in the
            data file - such a tile is never silently dropped (add its tier
            to ``assets/data/milty/tile_tiers.json`` first, per R44 44.5d).
    """
    pool = tile_pool(registry)
    pool_tiles = set(pool["blue"]) | set(pool["red"])
    result: dict[str, str] = {}
    for tier, tile_ids in _load_tier_data():
        for tile_id in tile_ids:
            if tile_id in pool_tiles:
                result[tile_id] = tier
    missing = sorted(pool_tiles - set(result))
    if missing:
        raise ValueError(
            "Active blue/red tile(s) without a Milty tier: "
            + ", ".join(missing)
            + " (add the tier to assets/data/milty/tile_tiers.json)"
        )
    return result


def max_slice_count(
    registry: StaticDataRegistry, settings: SliceSettings | None = None
) -> int:
    """How many slices the active pool can supply under ``settings``."""
    effective = settings if settings is not None else SliceSettings()
    pool = tile_pool(registry)
    if effective.use_tiers:
        tiers = tile_tiers(registry)
        counts = {tier: 0 for tier in _TIER_NAMES}
        for tile_id in tiers:
            counts[tiers[tile_id]] += 1
        return min(
            counts["high"],
            counts["medium"],
            counts["low"],
            counts["red"] // 2,
        )
    return min(len(pool["blue"]) // 3, len(pool["red"]) // 2)


# --- Optimal value, slice value and features ---------------------------------


def planet_optimal(planet: PlanetDef) -> tuple[int, int, int]:
    """Optimal (R, I, F) of one planet: the higher value counts, equal is flex."""
    if planet.resources > planet.influence:
        return (planet.resources, 0, 0)
    if planet.influence > planet.resources:
        return (0, planet.influence, 0)
    return (0, 0, planet.resources)


def _system_or_raise(tile_id: str, registry: StaticDataRegistry) -> SystemDef:
    system = registry.systems.get(tile_id)
    if system is None:
        raise ValueError(f"Unknown tile: {tile_id!r}")
    return system


def slice_optimal(
    tiles: Sequence[str], registry: StaticDataRegistry
) -> tuple[int, int, int]:
    """Summed optimal (R, I, F) over the planets of ``tiles``."""
    resources = influence = flex = 0
    for tile_id in tiles:
        system = _system_or_raise(tile_id, registry)
        for planet_id in system.planets:
            planet = registry.planets.get(planet_id)
            if planet is None:
                continue
            r, i, f = planet_optimal(planet)
            resources += r
            influence += i
            flex += f
    return (resources, influence, flex)


def _is_trade_station(planet: PlanetDef) -> bool:
    types = {planet.planet_type} if planet.planet_type else set()
    if planet.planet_types:
        types.update(planet.planet_types)
    return _TRADE_STATION_TYPE in {t.upper() for t in types if t}


def _legendary_bonus(planet: PlanetDef, settings: SliceSettings) -> float:
    if not planet.legendary_ability_name:
        return 0.0
    if planet.id == _HOPES_END_ID:
        return settings.hopes_end_bonus
    if planet.id == _EMELPAR_ID:
        return settings.emelpar_bonus
    if planet.id == _INDUSTREX_ID:
        return settings.industrex_bonus
    return settings.other_legendary_bonus


@dataclass(frozen=True)
class _TileStats:
    """Everything one tile contributes to a slice under given settings."""

    tile_id: str
    tier: str | None
    tile_back: str | None
    optimal: tuple[int, int, int]
    tech_count: int
    legendary_bonus: float
    legendary_count: int
    trade_station_count: int
    is_scar: bool
    is_supernova: bool
    is_nebula: bool
    anomalies: frozenset[str]
    has_alpha: bool
    has_beta: bool
    has_planet: bool

    def subtotal(self, settings: SliceSettings) -> float:
        """Value before path penalties and the equidistant multiplier."""
        return (
            float(sum(self.optimal))
            + self.tech_count * settings.tech_specialty_value
            + self.legendary_bonus
            + self.trade_station_count * settings.trade_station_value
            + (settings.entropic_scar_value if self.is_scar else 0.0)
        )

    def path_amount(self, settings: SliceSettings) -> float:
        amount = 0.0
        if self.is_supernova:
            amount += settings.supernova_on_path
        if self.is_nebula:
            amount += settings.nebula_on_path
        return amount


def _stats_for_tile(
    tile_id: str,
    registry: StaticDataRegistry,
    settings: SliceSettings,
    tier: str | None,
) -> _TileStats:
    system = _system_or_raise(tile_id, registry)
    resources = influence = flex = 0
    tech_count = 0
    legendary_bonus = 0.0
    legendary_count = 0
    trade_station_count = 0
    has_planet = False
    for planet_id in system.planets:
        planet = registry.planets.get(planet_id)
        if planet is None:
            continue
        has_planet = True
        r, i, f = planet_optimal(planet)
        resources += r
        influence += i
        flex += f
        tech_count += len(planet.tech_specialties or [])
        if planet.legendary_ability_name:
            legendary_count += 1
            legendary_bonus += _legendary_bonus(planet, settings)
        if _is_trade_station(planet):
            trade_station_count += 1
    wormholes = {wormhole.upper() for wormhole in system.wormholes}
    return _TileStats(
        tile_id=tile_id,
        tier=tier,
        tile_back=system.tile_back,
        optimal=(resources, influence, flex),
        tech_count=tech_count,
        legendary_bonus=legendary_bonus,
        legendary_count=legendary_count,
        trade_station_count=trade_station_count,
        is_scar=system.is_scar,
        is_supernova=system.is_supernova,
        is_nebula=system.is_nebula,
        anomalies=frozenset(system.anomalies),
        has_alpha="ALPHA" in wormholes,
        has_beta="BETA" in wormholes,
        has_planet=has_planet,
    )


@dataclass(frozen=True)
class SliceValue:
    """Value of one ordered slice: a total plus its breakdown rows.

    ``breakdown`` rows are ``(label, amount)`` in a stable order and sum to
    ``total``; ``equidistantAdjustment`` is the (negative) effect of counting
    slot 4 at the equidistant multiplier, the other rows are the raw bonuses
    before that adjustment.
    """

    total: float
    optimal: tuple[int, int, int]
    breakdown: tuple[tuple[str, float], ...]
    tech_bonus: float
    legendary_bonus: float
    trade_station_bonus: float
    scar_bonus: float
    supernova_penalty: float
    nebula_penalty: float
    equidistant_adjustment: float

    @property
    def optimal_value(self) -> float:
        return float(sum(self.optimal))

    def to_dict(self) -> dict[str, Any]:
        resources, influence, flex = self.optimal
        return {
            "total": self.total,
            "optimal": {
                "resources": resources,
                "influence": influence,
                "flex": flex,
            },
            "breakdown": [
                {"label": label, "amount": amount}
                for label, amount in self.breakdown
            ],
            "techBonus": self.tech_bonus,
            "legendaryBonus": self.legendary_bonus,
            "tradeStationBonus": self.trade_station_bonus,
            "scarBonus": self.scar_bonus,
            "supernovaPenalty": self.supernova_penalty,
            "nebulaPenalty": self.nebula_penalty,
            "equidistantAdjustment": self.equidistant_adjustment,
        }


def slice_value(
    tiles: Sequence[str],
    registry: StaticDataRegistry,
    settings: SliceSettings | None = None,
) -> SliceValue:
    """Value of ``tiles`` in slot order (exactly ``SLICE_SIZE`` tiles)."""
    effective = settings if settings is not None else SliceSettings()
    if len(tiles) != SLICE_SIZE:
        raise ValueError(f"A slice has exactly {SLICE_SIZE} tiles")
    stats = [
        _stats_for_tile(tile_id, registry, effective, None) for tile_id in tiles
    ]
    optimal = (
        sum(item.optimal[0] for item in stats),
        sum(item.optimal[1] for item in stats),
        sum(item.optimal[2] for item in stats),
    )
    tech_bonus = sum(
        item.tech_count * effective.tech_specialty_value for item in stats
    )
    legendary_bonus = sum(item.legendary_bonus for item in stats)
    trade_bonus = sum(
        item.trade_station_count * effective.trade_station_value for item in stats
    )
    scar_bonus = sum(
        effective.entropic_scar_value for item in stats if item.is_scar
    )
    supernova_penalty = sum(
        effective.supernova_on_path
        for item in stats[:2]
        if item.is_supernova
    )
    nebula_penalty = sum(
        effective.nebula_on_path for item in stats[:2] if item.is_nebula
    )
    slot4 = stats[4]
    slot4_subtotal = slot4.subtotal(effective)
    equidistant_adjustment = slot4_subtotal * (effective.equidistant_multiplier - 1.0)
    breakdown = (
        ("optimal", float(sum(optimal))),
        ("techSpecialties", float(tech_bonus)),
        ("legendaries", float(legendary_bonus)),
        ("tradeStations", float(trade_bonus)),
        ("entropicScars", float(scar_bonus)),
        ("supernovaOnPath", float(supernova_penalty)),
        ("nebulaOnPath", float(nebula_penalty)),
        ("equidistant", float(equidistant_adjustment)),
    )
    total = float(sum(amount for _, amount in breakdown))
    return SliceValue(
        total=total,
        optimal=optimal,
        breakdown=breakdown,
        tech_bonus=float(tech_bonus),
        legendary_bonus=float(legendary_bonus),
        trade_station_bonus=float(trade_bonus),
        scar_bonus=float(scar_bonus),
        supernova_penalty=float(supernova_penalty),
        nebula_penalty=float(nebula_penalty),
        equidistant_adjustment=float(equidistant_adjustment),
    )


@dataclass(frozen=True)
class SliceFeatures:
    """Display features of a slice: wormholes, legendaries, tech, anomalies."""

    alpha: int
    beta: int
    other_wormholes: tuple[str, ...]
    legendary: tuple[str, ...]
    tech_specialties: tuple[str, ...]
    anomalies: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "alpha": self.alpha,
            "beta": self.beta,
            "otherWormholes": list(self.other_wormholes),
            "legendary": list(self.legendary),
            "techSpecialties": list(self.tech_specialties),
            "anomalies": list(self.anomalies),
        }


def slice_features(
    tiles: Sequence[str], registry: StaticDataRegistry
) -> SliceFeatures:
    """Wormhole / legendary / tech / anomaly features of ``tiles``."""
    alpha = 0
    beta = 0
    other: set[str] = set()
    legendary: list[str] = []
    tech_specialties: list[str] = []
    anomalies: set[str] = set()
    for tile_id in tiles:
        system = _system_or_raise(tile_id, registry)
        for wormhole in system.wormholes:
            kind = wormhole.upper()
            if kind == "ALPHA":
                alpha += 1
            elif kind == "BETA":
                beta += 1
            else:
                other.add(kind)
        anomalies.update(system.anomalies)
        for planet_id in system.planets:
            planet = registry.planets.get(planet_id)
            if planet is None:
                continue
            if planet.legendary_ability_name:
                legendary.append(planet.name)
            tech_specialties.extend(planet.tech_specialties or [])
    return SliceFeatures(
        alpha=alpha,
        beta=beta,
        other_wormholes=tuple(sorted(other)),
        legendary=tuple(legendary),
        tech_specialties=tuple(tech_specialties),
        anomalies=tuple(sorted(anomalies)),
    )


# --- Generation ---------------------------------------------------------------


@dataclass(frozen=True)
class _Candidate:
    tiles: tuple[str, ...]
    anomaly_pairs: int
    qualities: tuple[bool, bool, bool]
    value: float


def _build_stats(
    registry: StaticDataRegistry,
    settings: SliceSettings,
    tile_ids: Iterable[str],
) -> dict[str, _TileStats]:
    tiers = tile_tiers(registry)
    return {
        tile_id: _stats_for_tile(tile_id, registry, settings, tiers.get(tile_id))
        for tile_id in tile_ids
    }


def _draw_counts(settings: SliceSettings) -> dict[str, int]:
    if settings.use_tiers:
        return {"high": 1, "medium": 1, "low": 1, "red": 2}
    return {"blue": 3, "red": 2}


def _category_pools(
    registry: StaticDataRegistry, settings: SliceSettings
) -> dict[str, list[str]]:
    pool = tile_pool(registry)
    if not settings.use_tiers:
        return {"blue": list(pool["blue"]), "red": list(pool["red"])}
    tiers = tile_tiers(registry)
    pools: dict[str, list[str]] = {tier: [] for tier in _TIER_NAMES}
    for tile_id in sorted(tiers):
        pools[tiers[tile_id]].append(tile_id)
    return pools


def _draw_once(
    rng: random.Random,
    remaining: Mapping[str, Sequence[str]],
    draw_counts: Mapping[str, int],
) -> tuple[str, ...] | None:
    drawn: list[str] = []
    for category, count in draw_counts.items():
        available = remaining.get(category, ())
        if len(available) < count:
            return None
        drawn.extend(rng.sample(list(available), count))
    return tuple(drawn)


def _optimal_ok(stats: Sequence[_TileStats], settings: SliceSettings) -> bool:
    resources = sum(item.optimal[0] for item in stats)
    influence = sum(item.optimal[1] for item in stats)
    flex = sum(item.optimal[2] for item in stats)
    if settings.min_optimal_resources >= 1 and resources + flex < settings.min_optimal_resources:
        return False
    if settings.min_optimal_influence >= 1 and influence + flex < settings.min_optimal_influence:
        return False
    return True


TupleOfStats = tuple[_TileStats, ...]


def _set_ok(stats: TupleOfStats, settings: SliceSettings) -> bool:
    if sum(1 for item in stats if item.has_alpha) > 1:
        return False
    if sum(1 for item in stats if item.has_beta) > 1:
        return False
    if sum(item.legendary_count for item in stats) > 1:
        return False
    return _optimal_ok(stats, settings)


def _value_of_ordered(
    ordered: Sequence[_TileStats], settings: SliceSettings
) -> float:
    total = sum(item.subtotal(settings) for item in ordered)
    total += ordered[0].path_amount(settings) + ordered[1].path_amount(settings)
    total += ordered[4].subtotal(settings) * (settings.equidistant_multiplier - 1.0)
    return total


def _value_exists(stats: Sequence[_TileStats], settings: SliceSettings) -> bool:
    """Whether some placement of these five tiles lands in the value range.

    The value depends only on the slot-4 tile (equidistant multiplier) and
    the two tiles on the path (slots 0-1), so 5 x 6 combinations decide it.
    """
    total_subtotal = sum(item.subtotal(settings) for item in stats)
    for slot4_index, slot4 in enumerate(stats):
        base = total_subtotal + slot4.subtotal(settings) * (
            settings.equidistant_multiplier - 1.0
        )
        rest = [item for i, item in enumerate(stats) if i != slot4_index]
        for path_pair in combinations(rest, 2):
            value = base + sum(item.path_amount(settings) for item in path_pair)
            if settings.value_min <= value <= settings.value_max:
                return True
    return False


def _qualities_of(ordered: Sequence[_TileStats]) -> tuple[bool, bool, bool]:
    safe_path = not ordered[0].anomalies and not ordered[1].anomalies
    high_adjacent = any(ordered[i].tier == "high" for i in (0, 2, 3))
    safe_centre = ordered[0].has_planet and not ordered[0].anomalies
    return (safe_path, high_adjacent, safe_centre)


def _candidates_for(
    stats: Sequence[_TileStats], settings: SliceSettings
) -> list[_Candidate]:
    candidates: list[_Candidate] = []
    adjacency = slice_adjacency()
    for perm in permutations(stats):
        value = _value_of_ordered(perm, settings)
        if not settings.value_min <= value <= settings.value_max:
            continue
        anomaly_pairs = sum(
            1 for i, j in adjacency if perm[i].anomalies and perm[j].anomalies
        )
        candidates.append(
            _Candidate(
                tiles=tuple(item.tile_id for item in perm),
                anomaly_pairs=anomaly_pairs,
                qualities=_qualities_of(perm),
                value=value,
            )
        )
    return candidates


def _pick_candidate(
    rng: random.Random, options: Sequence[_Candidate]
) -> _Candidate:
    fewest = min(item.anomaly_pairs for item in options)
    best = [item for item in options if item.anomaly_pairs == fewest]
    return rng.choice(best)


def _place_slices(
    tile_sets: Sequence[TupleOfStats],
    rng: random.Random,
    settings: SliceSettings,
) -> list[tuple[str, ...]] | None:
    """Order each drawn set into slots, meeting the quality counts if possible.

    Placements honour the value range and prefer zero adjacent anomaly
    pairs (R44: no two anomalies adjacent inside a slice, when possible).
    The quality counts are met as a COMBINATION: for every slice its
    value-valid permutations are grouped by the set of qualities they meet
    (at most eight patterns), and a small backtracking search picks one
    pattern per slice so every count is reached - locking a slice for one
    quality greedily can make a feasible combination unreachable.
    """
    all_candidates = [_candidates_for(item, settings) for item in tile_sets]
    if any(not candidates for candidates in all_candidates):
        return None
    pattern_type = tuple[bool, bool, bool]
    options_by_slice: list[
        list[tuple[pattern_type, int, tuple[_Candidate, ...]]]
    ] = []
    for candidates in all_candidates:
        by_pattern: dict[pattern_type, list[_Candidate]] = {}
        for candidate in candidates:
            by_pattern.setdefault(candidate.qualities, []).append(candidate)
        options = [
            (
                pattern,
                min(item.anomaly_pairs for item in group),
                tuple(group),
            )
            for pattern, group in by_pattern.items()
        ]
        rng.shuffle(options)
        options_by_slice.append(options)

    slice_count = len(tile_sets)
    # Most-constrained slices first; suffix_potential[pos][q] bounds how many
    # of the remaining slices can still meet quality q (pruning test).
    order = sorted(
        range(slice_count), key=lambda index: (len(options_by_slice[index]), index)
    )
    suffix_potential: list[tuple[int, ...]] = [(0, 0, 0)] * (slice_count + 1)
    for position in range(slice_count - 1, -1, -1):
        options = options_by_slice[order[position]]
        suffix_potential[position] = tuple(
            suffix_potential[position + 1][quality]
            + (1 if any(pattern[quality] for pattern, _, _ in options) else 0)
            for quality in range(3)
        )
    chosen_pattern: list[pattern_type | None] = [None] * slice_count
    nodes = [0]

    def search(position: int, needed: list[int]) -> bool:
        if position == slice_count:
            return all(value <= 0 for value in needed)
        nodes[0] += 1
        if nodes[0] > _PLACEMENT_SEARCH_BUDGET:
            return False
        if any(
            needed[quality] > suffix_potential[position][quality]
            for quality in range(3)
        ):
            return False
        slice_index = order[position]

        def option_key(
            option: tuple[pattern_type, int, tuple[_Candidate, ...]],
        ) -> tuple[int, int]:
            pattern, best_anomaly_pairs, _group = option
            meets_needed = sum(
                1
                for quality in range(3)
                if pattern[quality] and needed[quality] > 0
            )
            return (-meets_needed, best_anomaly_pairs)

        for pattern, _best, _group in sorted(
            options_by_slice[slice_index], key=option_key
        ):
            chosen_pattern[slice_index] = pattern
            remaining = [
                max(0, needed[quality] - (1 if pattern[quality] else 0))
                for quality in range(3)
            ]
            if search(position + 1, remaining):
                return True
            chosen_pattern[slice_index] = None
        return False

    if not search(0, list(settings.quality_targets)):
        return None
    result: list[tuple[str, ...]] = []
    for slice_index, candidates in enumerate(all_candidates):
        pattern = chosen_pattern[slice_index]
        if pattern is None:
            return None
        pattern_options = [item for item in candidates if item.qualities == pattern]
        result.append(_pick_candidate(rng, pattern_options).tiles)
    return result


def _whole_draft_ok(
    slices: Sequence[Sequence[str]],
    stats_by_tile: Mapping[str, _TileStats],
    settings: SliceSettings,
) -> bool:
    alpha_total = 0
    beta_total = 0
    legendary_total = 0
    quality_counts = [0, 0, 0]
    for tiles in slices:
        if len(tiles) != SLICE_SIZE:
            return False
        ordered = [stats_by_tile[tile_id] for tile_id in tiles]
        if not _set_ok(tuple(ordered), settings):
            return False
        value = _value_of_ordered(ordered, settings)
        if not settings.value_min <= value <= settings.value_max:
            return False
        alpha_total += sum(1 for item in ordered if item.has_alpha)
        beta_total += sum(1 for item in ordered if item.has_beta)
        legendary_total += sum(item.legendary_count for item in ordered)
        for quality_index, flag in enumerate(_qualities_of(ordered)):
            if flag:
                quality_counts[quality_index] += 1
    if alpha_total < settings.min_alpha_wormholes:
        return False
    if beta_total < settings.min_beta_wormholes:
        return False
    if not settings.min_legendary_planets <= legendary_total <= settings.max_legendary_planets:
        return False
    return all(
        count >= target
        for count, target in zip(quality_counts, settings.quality_targets, strict=True)
    )


def validate_slices(
    registry: StaticDataRegistry,
    slices: Sequence[Sequence[str]],
    settings: SliceSettings | None = None,
) -> list[str]:
    """Every Milty rule a slice set breaks under ``settings`` (empty = valid).

    This is the accept-side twin of generation: the same per-slice checks
    (``_set_ok`` gates: at most one alpha/beta/legendary per slice, minimum
    optimal R/I as R+F / I+F), the ordered slice value range, the tier
    composition (1 high / 1 medium / 1 low / 2 red, or 3 blue + 2 red with
    tiers off) and the whole-draft limits (``_whole_draft_ok``: wormhole and
    legendary totals and the quality counts), plus pool membership and tile
    uniqueness. Messages name the first offending slice/rule so an API layer
    can refuse with 422 and a clear reason.
    """
    effective = settings if settings is not None else SliceSettings()
    problems: list[str] = []
    if not slices:
        return ["At least one slice is required."]
    pool = tile_pool(registry)
    pool_tiles = set(pool["blue"]) | set(pool["red"])
    stats_by_tile = _build_stats(registry, effective, sorted(pool_tiles))
    seen: set[str] = set()
    ordered_slices: list[tuple[_TileStats, ...]] = []
    normalised: list[tuple[str, ...]] = []
    for index, tiles in enumerate(slices, start=1):
        label = f"Slice {index}"
        if len(tiles) != SLICE_SIZE:
            problems.append(f"{label} has {len(tiles)} tiles, expected {SLICE_SIZE}.")
            continue
        unknown = [tile for tile in tiles if tile not in pool_tiles]
        if unknown:
            problems.append(f"{label} tile {unknown[0]!r} is not in the Milty tile pool.")
        for tile in tiles:
            if tile in seen:
                problems.append(f"Tile {tile!r} appears in more than one slice.")
            seen.add(tile)
        if unknown:
            continue
        ordered = tuple(stats_by_tile[tile] for tile in tiles)
        ordered_slices.append(ordered)
        normalised.append(tuple(tiles))
        if effective.use_tiers:
            counts = Counter(item.tier for item in ordered)
            if counts != Counter({"high": 1, "medium": 1, "low": 1, "red": 2}):
                problems.append(
                    f"{label} must hold one high, one medium, one low and two red "
                    f"tiles (got {dict(sorted(counts.items(), key=lambda kv: str(kv[0])))})."
                )
        else:
            backs = Counter(item.tile_back for item in ordered)
            if backs != Counter({"blue": 3, "red": 2}):
                problems.append(
                    f"{label} must hold three blue and two red tiles "
                    f"(got {dict(sorted(backs.items(), key=lambda kv: str(kv[0])))})."
                )
        if not _set_ok(ordered, effective):
            alpha_count = sum(1 for item in ordered if item.has_alpha)
            beta_count = sum(1 for item in ordered if item.has_beta)
            legendary_count = sum(item.legendary_count for item in ordered)
            if alpha_count > 1:
                problems.append(f"{label} holds more than one alpha wormhole.")
            if beta_count > 1:
                problems.append(f"{label} holds more than one beta wormhole.")
            if legendary_count > 1:
                problems.append(f"{label} holds more than one legendary planet.")
            if not _optimal_ok(ordered, effective):
                resources = sum(item.optimal[0] for item in ordered)
                influence = sum(item.optimal[1] for item in ordered)
                flex = sum(item.optimal[2] for item in ordered)
                if (
                    effective.min_optimal_resources >= 1
                    and resources + flex < effective.min_optimal_resources
                ):
                    problems.append(
                        f"{label} optimal resources (R+F) are {resources + flex}, "
                        f"below the minimum {effective.min_optimal_resources}."
                    )
                if (
                    effective.min_optimal_influence >= 1
                    and influence + flex < effective.min_optimal_influence
                ):
                    problems.append(
                        f"{label} optimal influence (I+F) are {influence + flex}, "
                        f"below the minimum {effective.min_optimal_influence}."
                    )
        value = _value_of_ordered(ordered, effective)
        if not effective.value_min <= value <= effective.value_max:
            problems.append(
                f"{label} value {value:g} is outside the slice value range "
                f"{effective.value_min:g}..{effective.value_max:g}."
            )
    if len(ordered_slices) == len(slices):
        alpha_total = sum(
            sum(1 for item in ordered if item.has_alpha) for ordered in ordered_slices
        )
        beta_total = sum(
            sum(1 for item in ordered if item.has_beta) for ordered in ordered_slices
        )
        legendary_total = sum(
            sum(item.legendary_count for item in ordered) for ordered in ordered_slices
        )
        quality_counts = [0, 0, 0]
        for ordered in ordered_slices:
            for quality_index, flag in enumerate(_qualities_of(ordered)):
                if flag:
                    quality_counts[quality_index] += 1
        if alpha_total < effective.min_alpha_wormholes:
            problems.append(
                f"The draft holds {alpha_total} alpha wormhole(s), at least "
                f"{effective.min_alpha_wormholes} required."
            )
        if beta_total < effective.min_beta_wormholes:
            problems.append(
                f"The draft holds {beta_total} beta wormhole(s), at least "
                f"{effective.min_beta_wormholes} required."
            )
        if not (
            effective.min_legendary_planets <= legendary_total <= effective.max_legendary_planets
        ):
            problems.append(
                f"The draft holds {legendary_total} legendary planet(s), between "
                f"{effective.min_legendary_planets} and {effective.max_legendary_planets} required."
            )
        quality_labels = ("safe path to Mecatol", "high-quality adjacent", "safe centre tile")
        for count, target, label in zip(
            quality_counts, effective.quality_targets, quality_labels, strict=True
        ):
            if count < target:
                problems.append(
                    f"Only {count} slice(s) have a {label}, {target} required."
                )
        if not problems and not _whole_draft_ok(normalised, stats_by_tile, effective):
            # Safety net: the specific messages above mirror _whole_draft_ok,
            # so this only fires if the two ever drift apart.
            problems.append("The slices do not meet the Milty slice settings.")
    return problems


def _check_count_feasible(count: int, settings: SliceSettings) -> None:
    # At most one alpha / beta / legendary per slice bounds the whole-draft
    # minima, and a quality count cannot exceed the number of slices.
    if settings.min_alpha_wormholes > count or settings.min_beta_wormholes > count:
        raise ValueError(NO_VALID_SLICES_MESSAGE)
    if settings.min_legendary_planets > count:
        raise ValueError(NO_VALID_SLICES_MESSAGE)
    if any(target > count for target in settings.quality_targets):
        raise ValueError(NO_VALID_SLICES_MESSAGE)


def _checked_count(count: Any) -> int:
    value = _checked_int("count", count)
    if value < 1:
        raise ValueError("count must be at least 1")
    return value


def generate_slices(
    registry: StaticDataRegistry,
    rng: random.Random,
    count: int,
    settings: SliceSettings | None = None,
) -> list[tuple[str, ...]]:
    """Draw ``count`` valid slices (tile ids in slot order) from the pool.

    Raises:
        ValueError: ``count`` above ``max_slice_count``, or no valid set
            within the bounded number of tries (nothing is returned then).
    """
    effective = settings if settings is not None else SliceSettings()
    slice_count = _checked_count(count)
    maximum = max_slice_count(registry, effective)
    if slice_count > maximum:
        raise ValueError(
            f"Cannot generate {slice_count} slices from the active tile pool "
            f"(maximum {maximum})."
        )
    _check_count_feasible(slice_count, effective)
    pool = tile_pool(registry)
    all_tiles = pool["blue"] + pool["red"]
    stats_by_tile = _build_stats(registry, effective, all_tiles)
    draw_counts = _draw_counts(effective)

    for _attempt in range(_GENERATION_ATTEMPTS):
        remaining = _category_pools(registry, effective)
        tile_sets: list[TupleOfStats] = []
        complete = True
        for _slice in range(slice_count):
            drawn: TupleOfStats | None = None
            for _try in range(_SLICE_TRIES):
                candidate_ids = _draw_once(rng, remaining, draw_counts)
                if candidate_ids is None:
                    break
                candidate = tuple(stats_by_tile[tile_id] for tile_id in candidate_ids)
                if _set_ok(candidate, effective) and _value_exists(
                    candidate, effective
                ):
                    drawn = candidate
                    for category in draw_counts:
                        remaining[category] = [
                            tile_id
                            for tile_id in remaining[category]
                            if tile_id not in candidate_ids
                        ]
                    break
            if drawn is None:
                complete = False
                break
            tile_sets.append(drawn)
        if not complete:
            continue
        alpha_total = sum(
            sum(1 for item in tile_set if item.has_alpha) for tile_set in tile_sets
        )
        beta_total = sum(
            sum(1 for item in tile_set if item.has_beta) for tile_set in tile_sets
        )
        legendary_total = sum(
            sum(item.legendary_count for item in tile_set) for tile_set in tile_sets
        )
        if alpha_total < effective.min_alpha_wormholes:
            continue
        if beta_total < effective.min_beta_wormholes:
            continue
        if not (
            effective.min_legendary_planets
            <= legendary_total
            <= effective.max_legendary_planets
        ):
            continue
        placed = _place_slices(tile_sets, rng, effective)
        if placed is None:
            continue
        if _whole_draft_ok(placed, stats_by_tile, effective):
            return placed
    raise ValueError(NO_VALID_SLICES_MESSAGE)


def reroll_slice(
    registry: StaticDataRegistry,
    rng: random.Random,
    slices: Sequence[Sequence[str]],
    index: int,
    settings: SliceSettings | None = None,
) -> list[tuple[str, ...]]:
    """Replace slice ``index`` with a new slice drawn from the unused tiles.

    Unused means unused by ANY current slice, the replaced one's own tiles
    included (R44 44.5d). The other slices are kept exactly as given; the
    whole draft (wormhole and legendary limits, quality counts included)
    must still hold. The input is never mutated.

    Raises:
        ValueError: Bad index / duplicate or unknown tiles, a slice count
            above the pool maximum, or no valid replacement within the
            bounded tries.
    """
    effective = settings if settings is not None else SliceSettings()
    checked_index = _checked_int("index", index)
    if not 0 <= checked_index < len(slices):
        raise ValueError(f"Slice index out of range: {checked_index}")
    maximum = max_slice_count(registry, effective)
    if len(slices) > maximum:
        raise ValueError(
            f"Cannot reroll within {len(slices)} slices from the active tile "
            f"pool (maximum {maximum})."
        )
    pool = tile_pool(registry)
    pool_tiles = set(pool["blue"]) | set(pool["red"])
    seen: set[str] = set()
    normalised: list[tuple[str, ...]] = []
    for tiles in slices:
        if len(tiles) != SLICE_SIZE:
            raise ValueError(f"A slice has exactly {SLICE_SIZE} tiles")
        for tile_id in tiles:
            if tile_id not in pool_tiles:
                raise ValueError(f"Unknown tile: {tile_id!r}")
            if tile_id in seen:
                raise ValueError(f"Duplicate tile in slices: {tile_id!r}")
            seen.add(tile_id)
        normalised.append(tuple(tiles))
    _check_count_feasible(len(normalised), effective)

    stats_by_tile = _build_stats(
        registry, effective, sorted(pool_tiles)
    )
    draw_counts = _draw_counts(effective)
    # Tiles unused by any slice, the replaced slice's own included.
    remaining = {
        category: [tile_id for tile_id in tiles if tile_id not in seen]
        for category, tiles in _category_pools(registry, effective).items()
    }
    tried: set[frozenset[str]] = set()
    for _try in range(_REROLL_TRIES):
        candidate_ids = _draw_once(rng, remaining, draw_counts)
        if candidate_ids is None:
            break
        key = frozenset(candidate_ids)
        if key in tried:
            continue
        tried.add(key)
        candidate = tuple(stats_by_tile[tile_id] for tile_id in candidate_ids)
        if not _set_ok(candidate, effective) or not _value_exists(
            candidate, effective
        ):
            continue
        candidates = _candidates_for(candidate, effective)
        rng.shuffle(candidates)
        candidates.sort(key=lambda item: item.anomaly_pairs)
        for picked in candidates:
            trial = list(normalised)
            trial[checked_index] = picked.tiles
            if _whole_draft_ok(trial, stats_by_tile, effective):
                return trial
    raise ValueError(NO_VALID_SLICES_MESSAGE)
