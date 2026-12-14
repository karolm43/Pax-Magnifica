"""PAX loads the Discordant Stars map tiles; the official game never does (R67 67.15, T-0550).

The 24 tiles ``d100``-``d123`` (source ``uncharted_space``) and their 27 planets are part of
PAX only. DS faction homes ``d01``-``d36`` (source ``ds``) stay out of both content sets.
"""

from __future__ import annotations

import random

import pytest

from src.core import variants
from src.core.components import ComponentCategory
from src.core.game_state import GameState
from src.core.map_string import (
    build_grid_from_map_string,
    parse_map_string,
    random_map_string,
    resolve_tile_id,
    unknown_tiles,
)
from src.core.milty_slices import tile_pool, tile_tiers
from src.core.registry import StaticDataRegistry

DS_SYSTEMS = {f"d{number}" for number in range(100, 124)}
DS_PLANETS = {
    "silence",
    "echo",
    "tarrock",
    "prism",
    "domna",
    "inan",
    "swog",
    "troac",
    "etirv",
    "vioss",
    "fakrenn",
    "sanvit",
    "lodran",
    "dorvok",
    "debrbrae",
    "rysaa",
    "moln",
    "salin",
    "gwiyun",
    "detic",
    "lliot",
    "qaak",
    "larred",
    "nairb",
    "sierpen",
    "mandle",
    "regnem",
}
DS_HOMES = {f"d{number:02d}" for number in range(1, 37)} | {"d35a", "d35b"}
LEGENDARY_PLANETS = {"silence", "echo", "tarrock", "prism", "domna"}


@pytest.fixture(scope="module")
def official() -> StaticDataRegistry:
    return StaticDataRegistry()


@pytest.fixture(scope="module")
def pax() -> StaticDataRegistry:
    return StaticDataRegistry(content_set=variants.PAX)


# --- Manifest ---------------------------------------------------------------------------------


def test_pax_manifest_selects_ds_tiles_and_planets_from_uncharted_space(
    official: StaticDataRegistry,
) -> None:
    manifest = variants.pax_manifest()
    assert manifest is not None
    systems = manifest.cards[ComponentCategory.SYSTEM]
    planets = manifest.cards[ComponentCategory.PLANET]
    assert set(systems) == DS_SYSTEMS
    assert set(systems.values()) == {"uncharted_space"}
    assert set(planets) == DS_PLANETS
    assert set(planets.values()) == {"uncharted_space"}
    # Neither source is enabled globally (enabled_sources.json semantics unchanged).
    assert "uncharted_space" not in official.enabled_sources
    assert "ds" not in official.enabled_sources


# --- Registries --------------------------------------------------------------------------------


def test_pax_registry_has_exactly_the_ds_tiles_and_their_planets(pax: StaticDataRegistry) -> None:
    assert {sid for sid in pax.systems if sid in DS_SYSTEMS} == DS_SYSTEMS
    assert all(pax.systems[sid].source == "uncharted_space" for sid in DS_SYSTEMS)
    on_tiles = {pid for sid in DS_SYSTEMS for pid in pax.systems[sid].planets}
    assert on_tiles == DS_PLANETS
    assert {pid for pid in DS_PLANETS if pid in pax.planets} == DS_PLANETS
    assert all(pax.planets[pid].source == "uncharted_space" for pid in DS_PLANETS)
    # Every planet a DS tile names is loaded (no dangling references).
    missing = pax.missing_planet_references()
    assert all(sid not in missing for sid in DS_SYSTEMS)
    # The DS files write "wormholes": null; the model reads it as the empty list.
    assert pax.systems["d100"].wormholes == []
    assert pax.systems["d110"].planets == ["sanvit", "lodran"]


def test_official_registry_has_no_ds_tiles_or_planets(
    official: StaticDataRegistry,
) -> None:
    assert not (DS_SYSTEMS & set(official.systems))
    assert not (DS_HOMES & set(official.systems))
    assert not (DS_PLANETS & set(official.planets))
    assert not [s for s in official.systems.values() if s.source == "uncharted_space"]
    assert not [p for p in official.planets.values() if p.source == "uncharted_space"]


def test_ds_factions_and_homes_stay_out_of_both_sets(
    official: StaticDataRegistry, pax: StaticDataRegistry
) -> None:
    for registry in (official, pax):
        assert not (DS_HOMES & set(registry.systems))
        assert not [f for f in registry.factions.values() if f.source == "ds"]
        assert not [
            f for f in registry.factions.values() if f.home_system in DS_HOMES
        ]


def test_the_five_legendary_planets_load_only_in_pax(
    official: StaticDataRegistry, pax: StaticDataRegistry
) -> None:
    for planet_id in LEGENDARY_PLANETS:
        assert pax.planets[planet_id].legendary_ability_name
        assert planet_id not in official.planets


# --- Milty pool / tiers (T-0531 data, exercised through the PAX registry) ----------------------


def test_pax_milty_pool_and_tiers_cover_every_ds_tile(pax: StaticDataRegistry) -> None:
    pool = tile_pool(pax)
    assert DS_SYSTEMS <= set(pool["blue"]) | set(pool["red"])
    assert {sid for sid in DS_SYSTEMS if pax.systems[sid].tile_back == "blue"} <= set(
        pool["blue"]
    )
    assert {sid for sid in DS_SYSTEMS if pax.systems[sid].tile_back == "red"} <= set(
        pool["red"]
    )
    # Must not raise: every active pool tile (DS included) has a tier in the data file.
    tiers = tile_tiers(pax)
    assert all(sid in tiers for sid in DS_SYSTEMS)
    assert tiers["d110"] == "high"
    assert tiers["d100"] == "medium"
    assert tiers["d105"] == "low"
    assert tiers["d104"] == "red"
    assert tiers["d123"] == "red"


def test_official_milty_pool_has_no_ds_tiles(official: StaticDataRegistry) -> None:
    pool = tile_pool(official)
    assert not (DS_SYSTEMS & set(pool["blue"]) & set(pool["red"]))
    assert not any(sid.startswith("d") for sid in pool["blue"] + pool["red"])


# --- Map strings --------------------------------------------------------------------------------


def test_map_string_alias_4261_resolves_to_d110_only_in_pax(
    official: StaticDataRegistry, pax: StaticDataRegistry
) -> None:
    placed = parse_map_string("4261", include_center=False)
    assert placed[0].tile_id == "4261"
    assert resolve_tile_id("4261", pax) == "d110"
    assert unknown_tiles("4261", pax) == []
    grid = build_grid_from_map_string("4261", pax, include_center=False)
    assert grid.system_id_at("101") == "d110"

    assert resolve_tile_id("4261", official) is None
    assert unknown_tiles("4261", official) == ["4261"]  # reported unknown, not silently placed
    official_grid = build_grid_from_map_string("4261", official, include_center=False)
    assert "101" not in official_grid.positions


def test_random_map_string_draws_ds_tiles_only_in_pax(
    official: StaticDataRegistry, pax: StaticDataRegistry
) -> None:
    drawn = random_map_string(pax, random.Random(0)).split()
    assert any(token in DS_SYSTEMS for token in drawn)
    # And every drawn d-tile is a real DS tile of the PAX registry.
    assert all(token in pax.systems for token in drawn if token.startswith("d"))

    official_drawn = random_map_string(official, random.Random(0)).split()
    assert not any(token.startswith("d") for token in official_drawn)


# --- Backwards compatibility --------------------------------------------------------------------


def test_a_save_without_ds_tiles_still_loads() -> None:
    """An old save (no DS tile anywhere in it) round-trips through the state schema."""
    saved = GameState().model_dump_json()
    loaded = GameState.model_validate_json(saved)
    assert loaded.decks.content_set == variants.OFFICIAL
