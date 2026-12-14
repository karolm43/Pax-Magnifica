"""Lobby faction pool + "draw two" deal (R28 house options, T-0469)."""

from __future__ import annotations

import random
from pathlib import Path

import pytest

from src.core import faction_deal
from src.core.registry import StaticDataRegistry
from src.core.setup_service import variant_mentor


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


def _families(registry: StaticDataRegistry, faction_ids: list[str]) -> list[str]:
    return [registry.faction_family(registry.factions[fid]) for fid in faction_ids]


def test_pool_too_small_for_the_seats_is_rejected(registry: StaticDataRegistry) -> None:
    pool = faction_deal.playable_faction_ids(registry)[:3]
    with pytest.raises(ValueError, match="distinct faction"):
        faction_deal.validate_pool(pool, registry, seats=3, per_seat=2)
    with pytest.raises(ValueError, match="distinct faction"):
        faction_deal.deal_offers(pool, 3, 2, random.Random(0), registry)


def test_pool_counts_families_not_ids(registry: StaticDataRegistry) -> None:
    """Three Keleres variants are one family, so they cannot fill three offers."""
    pool = ["keleresa", "keleresm", "keleresx", "sol", "hacan"]
    with pytest.raises(ValueError, match="distinct faction"):
        faction_deal.validate_pool(pool, registry, seats=3, per_seat=2)


def test_pool_with_unknown_or_unplayable_faction_is_rejected(
    registry: StaticDataRegistry,
) -> None:
    with pytest.raises(ValueError, match="not playable"):
        faction_deal.validate_pool(["sol", "hacan", "arborec", "nope"], registry, 2, 2)
    with pytest.raises(ValueError, match="not playable"):
        faction_deal.validate_pool(["sol", "hacan", "arborec", "neutral"], registry, 2, 2)


@pytest.mark.parametrize("seed", range(20))
def test_six_seats_get_two_distinct_families_each(
    registry: StaticDataRegistry, seed: int
) -> None:
    pool = faction_deal.playable_faction_ids(registry)
    offers = faction_deal.deal_offers(pool, 6, 2, random.Random(seed), registry)
    assert len(offers) == 6
    assert all(len(seat) == 2 for seat in offers)
    flat = [fid for seat in offers for fid in seat]
    assert len(set(flat)) == len(flat)
    families = _families(registry, flat)
    assert len(set(families)) == len(families)  # no family repeats, Keleres included


def test_keleres_is_never_dealt_together_with_its_mentor(
    registry: StaticDataRegistry,
) -> None:
    """The Tribunii (R62.25): a dealt variant's mentor is dealt to nobody."""
    pool = faction_deal.playable_faction_ids(registry)
    assert {"keleresa", "keleresm", "keleresx"} <= set(pool)  # sanity: variants are in the pool
    for seed in range(200):
        offers = faction_deal.deal_offers(pool, 6, 2, random.Random(seed), registry)
        flat = [fid for seat in offers for fid in seat]
        for fid in flat:
            assert variant_mentor(registry, fid) not in flat, (seed, flat)


def test_same_seed_gives_the_same_deal(registry: StaticDataRegistry) -> None:
    pool = faction_deal.playable_faction_ids(registry)
    first = faction_deal.deal_offers(pool, 6, 2, random.Random(7), registry)
    second = faction_deal.deal_offers(pool, 6, 2, random.Random(7), registry)
    assert first == second


def test_tight_pool_with_keleres_and_every_mentor_cannot_be_dealt(
    registry: StaticDataRegistry,
) -> None:
    """R28: the pool cannot contain all of Keleres + Argent + Mentak + Xxcha
    when every faction in it must be dealt."""
    pool = ["keleresm", "mentak", "argent", "xxcha"]
    with pytest.raises(ValueError, match="mentor"):
        faction_deal.validate_pool(pool, registry, seats=1, per_seat=4)
    with pytest.raises(ValueError, match="mentor"):
        faction_deal.deal_offers(pool, 1, 4, random.Random(0), registry)


def test_keleres_family_weight_is_one_not_three(registry: StaticDataRegistry) -> None:
    """T-0511: the default pool must not favour the Keleres family — with three
    variant ids in the pool it would be dealt ~3x as often as a single-faction
    family. One seat dealt two offers: a fair family draw hits Keleres in
    2/30 of deals (~133/2000); id-weighted dealing would hit ~360/2000."""
    pool = faction_deal.playable_faction_ids(registry)
    hits = 0
    for seed in range(2000):
        offers = faction_deal.deal_offers(pool, 1, 2, random.Random(seed), registry)
        if "keleres" in _families(registry, offers[0]):
            hits += 1
    assert hits < 200, hits


def test_tight_pool_error_names_factions_from_the_catalog(
    registry: StaticDataRegistry,
) -> None:
    """T-0511: error messages name factions from the registry catalog, never a
    hardcoded display literal."""
    pool = ["keleresm", "mentak", "argent", "xxcha"]
    with pytest.raises(ValueError) as excinfo:
        faction_deal.validate_pool(pool, registry, seats=1, per_seat=4)
    message = str(excinfo.value)
    assert registry.factions["keleresm"].name in message
    assert registry.factions["mentak"].name in message
    assert "Tribunii" not in message
    source = Path(faction_deal.__file__).read_text(encoding="utf-8")
    assert "Tribunii" not in source


def test_pool_with_a_faction_to_spare_deals_around_the_mentor(
    registry: StaticDataRegistry,
) -> None:
    pool = ["keleresm", "mentak", "argent", "xxcha", "sol", "hacan"]
    faction_deal.validate_pool(pool, registry, seats=2, per_seat=2)
    for seed in range(50):
        offers = faction_deal.deal_offers(pool, 2, 2, random.Random(seed), registry)
        flat = [fid for seat in offers for fid in seat]
        assert "keleresm" not in flat or "mentak" not in flat
        assert len(set(_families(registry, flat))) == 4
