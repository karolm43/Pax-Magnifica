"""Milty slice geometry, value and generation (docs/rules/R44.md 44.5d).

Geometry is anchored on home 301 -> [201, 101, 302, 318, 202]; generation is
checked for seeds 1..20 at 6, 7 and 11 slices (the pool maximum today),
with tiers on and off, plus quality counts, reroll and impossible settings.
"""

from __future__ import annotations

import json
import random
import time
from collections import Counter
from pathlib import Path

import pytest

from src.core.home_slots import HOME_SLOT_COLORS_6P
from src.core.milty_slices import (
    SLICE_SIZE,
    SliceSettings,
    generate_slices,
    max_slice_count,
    planet_optimal,
    reroll_slice,
    slice_adjacency,
    slice_features,
    slice_optimal,
    slice_positions,
    slice_value,
    tile_pool,
    tile_tiers,
    validate_slices,
)
from src.core.models import PlanetDef, SystemDef
from src.core.positions import load_positions
from src.core.registry import StaticDataRegistry

HOMES = list(HOME_SLOT_COLORS_6P)


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


@pytest.fixture(scope="module")
def pax_registry() -> StaticDataRegistry:
    return StaticDataRegistry(content_set="pax-1.0")


def _planet(resources: int, influence: int) -> PlanetDef:
    return PlanetDef.model_validate(
        {
            "id": f"test{resources}x{influence}",
            "name": "Test",
            "source": "base",
            "resources": resources,
            "influence": influence,
        }
    )


def _breakdown(value: object, label: str) -> float:
    rows = dict(value.breakdown)  # type: ignore[attr-defined]
    return float(rows[label])


def _assert_valid_draft(
    registry: StaticDataRegistry,
    slices: list[tuple[str, ...]],
    settings: SliceSettings,
) -> None:
    tiers = tile_tiers(registry)
    pool = tile_pool(registry)
    seen: list[str] = []
    alpha_total = beta_total = legendary_total = 0
    safe_path = high_adjacent = safe_centre = 0
    for tiles in slices:
        assert len(tiles) == SLICE_SIZE
        seen.extend(tiles)
        if settings.use_tiers:
            assert Counter(tiers[tile] for tile in tiles) == Counter(
                {"high": 1, "medium": 1, "low": 1, "red": 2}
            )
        else:
            assert Counter(registry.systems[tile].tile_back for tile in tiles) == Counter(
                {"blue": 3, "red": 2}
            )
            assert all(tile in pool["blue"] + pool["red"] for tile in tiles)
        features = slice_features(tiles, registry)
        assert features.alpha <= 1
        assert features.beta <= 1
        assert len(features.legendary) <= 1
        alpha_total += features.alpha
        beta_total += features.beta
        legendary_total += len(features.legendary)
        resources, influence, flex = slice_optimal(tiles, registry)
        if settings.min_optimal_resources >= 1:
            assert resources + flex >= settings.min_optimal_resources
        if settings.min_optimal_influence >= 1:
            assert influence + flex >= settings.min_optimal_influence
        value = slice_value(tiles, registry, settings)
        assert settings.value_min <= value.total <= settings.value_max
        if not registry.systems[tiles[0]].anomalies and not registry.systems[
            tiles[1]
        ].anomalies:
            safe_path += 1
        if any(tiers.get(tiles[i]) == "high" for i in (0, 2, 3)):
            high_adjacent += 1
        if registry.systems[tiles[0]].planets and not registry.systems[
            tiles[0]
        ].anomalies:
            safe_centre += 1
    assert len(seen) == len(set(seen)), "a tile was used twice"
    assert alpha_total >= settings.min_alpha_wormholes
    assert beta_total >= settings.min_beta_wormholes
    assert settings.min_legendary_planets <= legendary_total <= settings.max_legendary_planets
    assert safe_path >= settings.safe_path_to_mecatol
    assert high_adjacent >= settings.high_quality_adjacent
    assert safe_centre >= settings.safe_centre_tile


# --- Geometry ------------------------------------------------------------------


def test_slice_positions_301_anchor() -> None:
    assert slice_positions("301") == ("201", "101", "302", "318", "202")


def test_slice_positions_unknown_home() -> None:
    with pytest.raises(ValueError):
        slice_positions("101")


def test_six_home_slices_partition_ring_1_to_3() -> None:
    positions = load_positions()
    covered: list[str] = []
    for home in HOMES:
        covered.extend(slice_positions(home))
    expected = {
        pos
        for pos in positions
        if pos != "000" and pos[0] in "123" and pos not in HOME_SLOT_COLORS_6P
    }
    assert len(covered) == 30
    assert set(covered) == expected


def test_slice_adjacency_pairs_are_real_neighbours() -> None:
    positions = load_positions()
    adjacency = slice_adjacency()
    assert (0, 1) in adjacency
    for home in HOMES:
        slots = slice_positions(home)
        for first, second in adjacency:
            assert positions[slots[first]].distance(positions[slots[second]]) == 1
        # And every geometric neighbour pair inside the slice is listed.
        geometric = {
            (i, j)
            for i in range(SLICE_SIZE)
            for j in range(i + 1, SLICE_SIZE)
            if positions[slots[i]].distance(positions[slots[j]]) == 1
        }
        assert geometric == set(adjacency)


def test_equidistant_slot4_is_between_this_and_next_clockwise_home() -> None:
    positions = load_positions()
    for index, home in enumerate(HOMES):
        next_home = HOMES[(index + 1) % len(HOMES)]
        slot4 = slice_positions(home)[4]
        assert slot4.startswith("2")
        assert positions[slot4].distance(positions[home]) == positions[
            slot4
        ].distance(positions[next_home]) == 2


# --- Optimal and slice value -----------------------------------------------------


def test_planet_optimal() -> None:
    assert planet_optimal(_planet(3, 1)) == (3, 0, 0)
    assert planet_optimal(_planet(1, 2)) == (0, 2, 0)
    assert planet_optimal(_planet(1, 1)) == (0, 0, 1)
    assert planet_optimal(_planet(0, 0)) == (0, 0, 0)


def test_slice_optimal_sums_planets(registry: StaticDataRegistry) -> None:
    # 111: Tarana 1/2 -> I2, Oluz Station 1/1 -> F1.
    assert slice_optimal(("111",), registry) == (0, 2, 1)
    # 26: Lodor 3/1 -> R3 (alpha tile, irrelevant here).
    assert slice_optimal(("26", "111"), registry) == (3, 2, 1)


def test_nebula_on_path_loses_one(registry: StaticDataRegistry) -> None:
    # 42 is an empty nebula system; 46 is an empty system with no anomaly.
    on_path = ("19", "42", "20", "21", "46")
    off_path = ("19", "20", "42", "21", "46")
    difference = slice_value(on_path, registry).total - slice_value(
        off_path, registry
    ).total
    assert difference == pytest.approx(-1.0)
    assert _breakdown(slice_value(on_path, registry), "nebulaOnPath") == -1.0


def test_equidistant_system_counts_half(registry: StaticDataRegistry) -> None:
    # 115 (Industrex): optimal 2 + tech 0.5 + legendary 2 = 4.5 by itself.
    at_slot4 = ("46", "44", "45", "47", "115")
    at_slot2 = ("46", "44", "115", "47", "48")
    slot4_value = slice_value(at_slot4, registry)
    slot2_value = slice_value(at_slot2, registry)
    assert slot2_value.total - slot4_value.total == pytest.approx(2.25)
    assert _breakdown(slot4_value, "equidistant") == pytest.approx(-2.25)


def test_tech_skip_and_industrex_and_trade_station(registry: StaticDataRegistry) -> None:
    # Andeara (102) is 1/1 with a propulsion specialty: F1 + 0.5 tech.
    tech_slice = slice_value(("102", "46", "44", "45", "48"), registry)
    assert tech_slice.optimal == (0, 0, 1)
    assert _breakdown(tech_slice, "techSpecialties") == pytest.approx(0.5)

    industrex = slice_value(("115", "46", "44", "45", "48"), registry)
    assert _breakdown(industrex, "legendaries") == pytest.approx(2.0)

    oluz = slice_value(("111", "46", "44", "45", "48"), registry)
    assert _breakdown(oluz, "tradeStations") == pytest.approx(1.0)


def test_legendary_bonuses_by_planet(registry: StaticDataRegistry) -> None:
    base = ("46", "44", "45", "48", "47")
    hopes_end = slice_value(("66",) + base[:4], registry)
    emelpar = slice_value(("99",) + base[:4], registry)
    assert _breakdown(hopes_end, "legendaries") == pytest.approx(2.0)
    assert _breakdown(emelpar, "legendaries") == pytest.approx(3.0)


def test_slice_features(registry: StaticDataRegistry) -> None:
    features = slice_features(("102", "115", "42", "66", "111"), registry)
    assert features.alpha == 1
    assert features.beta == 0
    assert "Hope's End" in features.legendary
    assert "Industrex" in features.legendary
    assert "PROPULSION" in features.tech_specialties
    assert "WARFARE" in features.tech_specialties
    assert "NEBULA" in features.anomalies


def test_slice_value_rejects_wrong_size_and_unknown_tile(
    registry: StaticDataRegistry,
) -> None:
    with pytest.raises(ValueError):
        slice_value(("19", "20"), registry)
    with pytest.raises(ValueError):
        slice_value(("19", "20", "21", "22", "999"), registry)


def test_breakdown_rows_sum_to_total(registry: StaticDataRegistry) -> None:
    value = slice_value(("111", "42", "115", "66", "102"), registry)
    assert sum(amount for _, amount in value.breakdown) == pytest.approx(value.total)
    as_dict = value.to_dict()
    assert as_dict["total"] == value.total
    assert as_dict["optimal"] == {"resources": 5, "influence": 2, "flex": 2}


# --- Settings ----------------------------------------------------------------------


def test_slice_settings_defaults_round_trip() -> None:
    settings = SliceSettings()
    assert settings.use_tiers is True
    assert settings.to_dict()["valueMin"] == 9.0
    assert settings.to_dict()["valueMax"] == 13.0
    assert SliceSettings.from_dict(settings.to_dict()) == settings
    custom = SliceSettings.from_dict({"useTiers": False, "safePathToMecatol": 6})
    assert custom.use_tiers is False
    assert custom.safe_path_to_mecatol == 6
    assert custom.value_min == 9.0  # missing keys keep the defaults
    assert SliceSettings.from_dict(custom.to_dict()) == custom


def test_slice_settings_refuse_unknown_key_and_bad_ranges() -> None:
    with pytest.raises(ValueError, match="Unknown slice setting"):
        SliceSettings.from_dict({"useTier": True})
    with pytest.raises(ValueError):
        SliceSettings.from_dict({"valueMin": 13, "valueMax": 9})
    with pytest.raises(ValueError):
        SliceSettings.from_dict({"minLegendaryPlanets": 4, "maxLegendaryPlanets": 3})
    with pytest.raises(ValueError):
        SliceSettings.from_dict({"safePathToMecatol": -1})
    with pytest.raises(ValueError):
        SliceSettings.from_dict({"equidistantMultiplier": 1.5})
    with pytest.raises(ValueError):
        SliceSettings(value_min=20, value_max=20, min_alpha_wormholes=-1)


# --- Pool, tiers and maximum -------------------------------------------------------


def test_tile_pool_and_tiers_for_official_registry(
    registry: StaticDataRegistry,
) -> None:
    pool = tile_pool(registry)
    assert len(pool["blue"]) == 51
    assert len(pool["red"]) == 23
    assert "18" not in pool["blue"] + pool["red"]  # Mecatol Rex
    assert not any(registry.systems[tile].is_fracture for tile in pool["blue"] + pool["red"])
    assert not any(tile.startswith("d") for tile in pool["blue"] + pool["red"])
    tiers = tile_tiers(registry)
    for tile in pool["blue"]:
        assert tiers[tile] in {"high", "medium", "low"}
    for tile in pool["red"]:
        assert tiers[tile] == "red"
    # 118 is tiered red in the source list but a green real-world tile here.
    assert "118" not in tiers


def test_every_pax_registry_tile_has_a_tier(pax_registry: StaticDataRegistry) -> None:
    pool = tile_pool(pax_registry)
    tiers = tile_tiers(pax_registry)
    missing = [tile for tile in pool["blue"] + pool["red"] if tile not in tiers]
    assert missing == []


def test_discordant_stars_tiles_are_tiered_in_the_data_file() -> None:
    root = Path(__file__).resolve().parent.parent
    data = json.loads(
        (root / "assets/data/milty/tile_tiers.json").read_text(encoding="utf-8")
    )
    assert "miltyTileTiers" in data["source"]
    # The exact R44 44.5d DS tiers are pinned: moving one tile between tiers
    # (or dropping/adding one) fails here even before any registry carries DS.
    expected_ds_tiers = {
        "high": {"d110", "d111", "d112", "d113", "d114", "d116"},
        "medium": {
            "d100", "d101", "d102", "d103", "d106", "d107", "d108", "d109", "d115",
        },
        "low": {"d105"},
        "red": {"d104", *(f"d{number}" for number in range(117, 124))},
    }
    for tier, expected in expected_ds_tiers.items():
        assert {tile_id for tile_id in data[tier] if tile_id.startswith("d")} == expected
    tier_of = {
        tile_id: tier
        for tier in ("high", "medium", "low", "red")
        for tile_id in data[tier]
    }
    assert len(tier_of) == sum(len(ids) for ids in data.values() if isinstance(ids, list))
    for number in range(100, 124):
        system = json.loads(
            (root / f"assets/systems/d{number}.json").read_text(encoding="utf-8")
        )
        tier = tier_of[f"d{number}"]
        if system["tileBack"] == "red":
            assert tier == "red"
        else:
            assert tier in {"high", "medium", "low"}


def test_tile_tiers_rejects_pool_tile_without_a_tier() -> None:
    registry = StaticDataRegistry()
    registry.systems["999"] = SystemDef.model_validate(
        {
            "id": "999",
            "source": "base",
            "tileBack": "blue",
            "planets": [],
            "wormholes": [],
        }
    )
    with pytest.raises(ValueError, match="without a Milty tier: 999"):
        tile_tiers(registry)


def _registry_with_ds_tiles() -> StaticDataRegistry:
    """An official registry plus the DS systems/planets injected by hand.

    The DS asset files carry ``"wormholes": null``, which ``SystemDef``
    refuses, so the stub loader normalises that one field (T-0550 is what
    would make a real registry carry these tiles).
    """
    registry = StaticDataRegistry()
    root = Path(__file__).resolve().parent.parent
    for number in range(100, 124):
        raw = json.loads(
            (root / f"assets/systems/d{number}.json").read_text(encoding="utf-8")
        )
        if raw.get("wormholes") is None:
            raw["wormholes"] = []
        registry.systems[str(raw["id"])] = SystemDef.model_validate(raw)
        for planet_id in raw.get("planets") or []:
            planet_path = root / f"assets/planets/{planet_id}.json"
            if planet_path.is_file() and planet_id not in registry.planets:
                registry.planets[str(planet_id)] = PlanetDef.model_validate(
                    json.loads(planet_path.read_text(encoding="utf-8"))
                )
    return registry


def test_max_slice_count(registry: StaticDataRegistry) -> None:
    assert max_slice_count(registry, SliceSettings()) == 11
    assert max_slice_count(registry, SliceSettings(use_tiers=False)) == 11


# --- Generation ----------------------------------------------------------------------


@pytest.mark.parametrize("count", [6, 7, 11])
def test_generate_slices_seeds_1_to_20(
    registry: StaticDataRegistry, count: int
) -> None:
    settings = SliceSettings()
    for seed in range(1, 21):
        slices = generate_slices(registry, random.Random(seed), count, settings)
        assert len(slices) == count
        _assert_valid_draft(registry, slices, settings)


def test_generate_is_deterministic(registry: StaticDataRegistry) -> None:
    first = generate_slices(registry, random.Random(42), 6, SliceSettings())
    second = generate_slices(registry, random.Random(42), 6, SliceSettings())
    assert first == second


def test_generate_count_11_is_fast(registry: StaticDataRegistry) -> None:
    started = time.perf_counter()
    slices = generate_slices(registry, random.Random(1), 11, SliceSettings())
    elapsed = time.perf_counter() - started
    assert len(slices) == 11
    assert elapsed < 2.0


def test_generate_tiers_off_seeds_1_to_20(registry: StaticDataRegistry) -> None:
    settings = SliceSettings(use_tiers=False)
    tiers = tile_tiers(registry)
    breaks_pattern = False
    for seed in range(1, 21):
        slices = generate_slices(registry, random.Random(seed), 6, settings)
        _assert_valid_draft(registry, slices, settings)
        for tiles in slices:
            if Counter(tiers[tile] for tile in tiles) != Counter(
                {"high": 1, "medium": 1, "low": 1, "red": 2}
            ):
                breaks_pattern = True
    assert breaks_pattern, "tiers-off generation never broke the tier pattern"


def test_generate_safe_path_quality_count(registry: StaticDataRegistry) -> None:
    settings = SliceSettings(safe_path_to_mecatol=6)
    for seed in (1, 2, 3):
        slices = generate_slices(registry, random.Random(seed), 6, settings)
        _assert_valid_draft(registry, slices, settings)
        for tiles in slices:
            assert not registry.systems[tiles[0]].anomalies
            assert not registry.systems[tiles[1]].anomalies


@pytest.mark.parametrize(
    "settings",
    [
        SliceSettings(high_quality_adjacent=6),
        SliceSettings(safe_centre_tile=6),
    ],
)
def test_generate_other_quality_counts(
    registry: StaticDataRegistry, settings: SliceSettings
) -> None:
    slices = generate_slices(registry, random.Random(7), 6, settings)
    _assert_valid_draft(registry, slices, settings)


@pytest.mark.parametrize(
    "settings,highest_seed",
    [
        (SliceSettings(safe_path_to_mecatol=6, high_quality_adjacent=6), 20),
        (SliceSettings(safe_path_to_mecatol=6, safe_centre_tile=6), 5),
        (SliceSettings(high_quality_adjacent=6, safe_centre_tile=6), 5),
        (
            SliceSettings(
                safe_path_to_mecatol=6,
                high_quality_adjacent=6,
                safe_centre_tile=6,
            ),
            20,
        ),
        (
            SliceSettings(
                safe_path_to_mecatol=3,
                high_quality_adjacent=4,
                safe_centre_tile=2,
            ),
            5,
        ),
    ],
)
def test_generate_combined_quality_counts(
    registry: StaticDataRegistry, settings: SliceSettings, highest_seed: int
) -> None:
    # Every slice must be placeable to meet the COMBINATION of qualities at
    # once (a greedy per-quality placement locks slices too early and fails).
    for seed in range(1, highest_seed + 1):
        slices = generate_slices(registry, random.Random(seed), 6, settings)
        _assert_valid_draft(registry, slices, settings)


def test_generate_draws_ds_tiles_only_when_the_registry_supplies_them(
    registry: StaticDataRegistry,
) -> None:
    settings = SliceSettings()
    for seed in (1, 2, 3):
        official = generate_slices(registry, random.Random(seed), 6, settings)
        assert all(not tile.startswith("d") for slice_ in official for tile in slice_)

    ds_registry = _registry_with_ds_tiles()
    tiers = tile_tiers(ds_registry)
    assert tiers["d110"] == "high"
    assert tiers["d100"] == "medium"
    assert tiers["d105"] == "low"
    assert tiers["d104"] == "red"
    assert tiers["d123"] == "red"
    drawn_ds: list[str] = []
    for seed in (1, 2, 3):
        slices = generate_slices(ds_registry, random.Random(seed), 6, settings)
        _assert_valid_draft(ds_registry, slices, settings)
        drawn_ds.extend(tile for slice_ in slices for tile in slice_ if tile.startswith("d"))
    assert drawn_ds, "a registry carrying DS tiles never drew one"
    assert all(100 <= int(tile[1:]) <= 123 for tile in drawn_ds)


def test_generate_count_above_maximum_raises(registry: StaticDataRegistry) -> None:
    with pytest.raises(ValueError):
        generate_slices(registry, random.Random(1), 12, SliceSettings())


def test_generate_impossible_settings_raise_and_change_nothing(
    registry: StaticDataRegistry,
) -> None:
    settings = SliceSettings(value_min=20, value_max=20)
    with pytest.raises(ValueError, match="No valid slices with these settings"):
        generate_slices(registry, random.Random(1), 6, settings)


# --- Reroll ---------------------------------------------------------------------------


def test_reroll_slice_keeps_others_and_meets_limits(
    registry: StaticDataRegistry,
) -> None:
    settings = SliceSettings()
    original = generate_slices(registry, random.Random(3), 6, settings)
    rerolled = reroll_slice(registry, random.Random(99), original, 2, settings)
    assert len(rerolled) == 6
    for index, tiles in enumerate(original):
        if index != 2:
            assert rerolled[index] == tiles
    _assert_valid_draft(registry, rerolled, settings)
    # The caller's list is untouched, and the rerolled slice is drawn from
    # tiles unused by ANY slice - including the replaced slice's own tiles.
    assert set(rerolled[2]).isdisjoint(original[2])
    assert set(rerolled[2]).isdisjoint({tile for slice_ in original for tile in slice_})
    for seed, index in ((100, 0), (101, 5), (102, 1), (103, 3)):
        again = reroll_slice(registry, random.Random(seed), original, index, settings)
        _assert_valid_draft(registry, again, settings)
        assert set(again[index]).isdisjoint(original[index])


def test_reroll_with_safe_path_setting(registry: StaticDataRegistry) -> None:
    settings = SliceSettings(safe_path_to_mecatol=6)
    original = generate_slices(registry, random.Random(4), 6, settings)
    rerolled = reroll_slice(registry, random.Random(5), original, 0, settings)
    _assert_valid_draft(registry, rerolled, settings)
    assert not registry.systems[rerolled[0][0]].anomalies
    assert not registry.systems[rerolled[0][1]].anomalies


def test_validate_slices_accepts_generated_slices(
    registry: StaticDataRegistry,
) -> None:
    generated = generate_slices(registry, random.Random(42), 6, SliceSettings())
    assert validate_slices(registry, generated) == []
    tiers_off = generate_slices(
        registry, random.Random(42), 6, SliceSettings(use_tiers=False)
    )
    assert validate_slices(registry, tiers_off, SliceSettings(use_tiers=False)) == []


def test_validate_slices_reports_value_wormhole_legendary_and_quality_limits(
    registry: StaticDataRegistry,
) -> None:
    generated = generate_slices(registry, random.Random(42), 6, SliceSettings())
    value_problems = validate_slices(
        registry, generated, SliceSettings(value_min=20, value_max=21)
    )
    assert value_problems and all("value range" in p for p in value_problems)
    alpha_problems = validate_slices(
        registry, generated, SliceSettings(min_alpha_wormholes=6)
    )
    assert any("alpha wormhole(s), at least 6 required" in p for p in alpha_problems)
    legendary_problems = validate_slices(
        registry,
        generated,
        SliceSettings(min_legendary_planets=0, max_legendary_planets=0),
    )
    assert any("legendary planet(s), between 0 and 0" in p for p in legendary_problems)
    quality_problems = validate_slices(
        registry, generated, SliceSettings(safe_path_to_mecatol=6)
    )
    assert any("safe path to Mecatol" in p for p in quality_problems)


def test_validate_slices_reports_per_slice_and_tier_violations(
    registry: StaticDataRegistry,
) -> None:
    generated = [list(tiles) for tiles in generate_slices(registry, random.Random(42), 6)]
    tiers = tile_tiers(registry)
    red_index = next(i for i, tile in enumerate(generated[0]) if tiers[tile] == "red")
    blue_index = next(i for i, tile in enumerate(generated[1]) if tiers[tile] != "red")
    generated[0][red_index], generated[1][blue_index] = (
        generated[1][blue_index],
        generated[0][red_index],
    )
    tier_problems = [
        p for p in validate_slices(registry, generated) if "must hold one high" in p
    ]
    assert len(tier_problems) == 2

    pool = tile_pool(registry)
    alpha_tiles = [
        tile
        for tile in pool["blue"] + pool["red"]
        if "ALPHA" in {w.upper() for w in registry.systems[tile].wormholes}
    ][:2]
    others = [t for t in pool["blue"] if t not in alpha_tiles][:3]
    problems = validate_slices(registry, [tuple(alpha_tiles + others)])
    assert any("more than one alpha wormhole" in p for p in problems)


def test_reroll_rejects_bad_index_and_duplicates(
    registry: StaticDataRegistry,
) -> None:
    slices = generate_slices(registry, random.Random(3), 6, SliceSettings())
    with pytest.raises(ValueError):
        reroll_slice(registry, random.Random(1), slices, 6, SliceSettings())
    duplicated = [slices[0], slices[0]] + slices[2:]
    with pytest.raises(ValueError):
        reroll_slice(registry, random.Random(1), duplicated, 0, SliceSettings())
