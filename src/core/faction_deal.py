"""Lobby faction pool and the "draw two, pick one" deal (R28 lobby house options).

Pure ``state -> state`` helpers: the host may limit the random faction pool to a
subset of the playable factions, and may turn on "draw two, pick one" — each seat
is dealt ``per_seat`` different factions from the pool and picks one. The deal
comes from a seedable RNG injected by the caller (``core`` never reads system
entropy itself and never imports ``random`` state beyond the given instance).

Constraints (R28.1 / R62.25, data-driven):
- offers are distinct up to faction FAMILY (``registry.faction_family``), so two
  Keleres variants can never be dealt to two seats;
- a faction VARIANT is never dealt together with its mentor faction (the mentor
  of a variant is named in its catalog ``name``, via
  ``setup_service.variant_mentor``): the mentor of a dealt variant must stay
  unused by every seat;
- families are drawn with equal weight (one entry per family, not per variant
  id), so a multi-variant family is not dealt more often than any other; the
  specific variant within a dealt family is then chosen uniformly from the
  pool's ids of that family.

Numbers/names come only from the registry catalog — no faction id is hardcoded.
"""

from __future__ import annotations

import random
from collections.abc import Sequence

from src.core.registry import StaticDataRegistry
from src.core.setup_service import variant_mentor

DRAW_TWO_OFFERS_PER_SEAT = 2
"""Offers per seat when "draw two, pick one" is on (R28 house option)."""


def playable_faction_ids(registry: StaticDataRegistry) -> list[str]:
    """Every playable faction id in the catalog, sorted (the ``null`` pool).

    The ids of one family (e.g. three Keleres variants) all stay in the pool;
    ``deal_offers`` weights families equally, so the family is not favoured.
    """
    return sorted(fid for fid, faction in registry.factions.items() if faction.is_playable)


def _family(registry: StaticDataRegistry | None, faction_id: str) -> str:
    if registry is None:
        return faction_id
    faction = registry.factions.get(faction_id)
    return registry.faction_family(faction) if faction is not None else faction_id


def _mentor(registry: StaticDataRegistry | None, faction_id: str) -> str | None:
    if registry is None:
        return None
    return variant_mentor(registry, faction_id)


def _distinct_ids(pool: Sequence[str]) -> list[str]:
    return list(dict.fromkeys(pool))


def validate_pool(
    pool: Sequence[str],
    registry: StaticDataRegistry,
    seats: int,
    per_seat: int,
) -> None:
    """Check that ``pool`` can deal ``seats * per_seat`` offers. Raises: ``ValueError``.

    - seat/offer counts must be positive;
    - every id must be a playable faction in the catalog;
    - the pool must hold at least ``seats * per_seat`` DISTINCT families;
    - when the pool holds exactly that many families every family would have to
      be dealt, so a variant whose mentor is also in the pool (Keleres with all
      of Argent / Mentak / Xxcha present is the R28 case) makes the deal
      impossible — the mentor must stay unused for a Keleres seat.
    """
    if seats < 1 or per_seat < 1:
        raise ValueError("A faction deal needs at least one seat and one offer per seat.")
    need = seats * per_seat
    ids = _distinct_ids(pool)
    for faction_id in ids:
        faction = registry.factions.get(faction_id)
        if faction is None or not faction.is_playable:
            raise ValueError(f"Faction pool contains {faction_id!r}, which is not playable.")
    families = {_family(registry, faction_id) for faction_id in ids}
    if len(families) < need:
        raise ValueError(
            f"The faction pool has only {len(families)} distinct faction "
            f"families, but {seats} seats dealt {per_seat} each need at least {need}."
        )
    if len(families) == need:
        # Every family must be dealt, so no variant may have its mentor in the pool.
        for faction_id in ids:
            mentor = _mentor(registry, faction_id)
            if mentor is not None and _family(registry, mentor) in families:
                variant_name = registry.factions[faction_id].name
                mentor_faction = registry.factions.get(mentor)
                mentor_name = mentor_faction.name if mentor_faction is not None else mentor
                raise ValueError(
                    f"The faction pool contains {variant_name!r} ({faction_id!r}) and "
                    f"its mentor {mentor_name!r} ({mentor!r}) with no faction to spare: "
                    "the mentor must stay unused for a variant seat, so this pool "
                    "cannot be dealt. Add another faction or remove the mentor."
                )


def deal_offers(
    pool: Sequence[str],
    seat_count: int,
    per_seat: int,
    rng: random.Random,
    registry: StaticDataRegistry | None = None,
) -> list[list[str]]:
    """Deal ``per_seat`` offers to each of ``seat_count`` seats from ``pool``.

    Distinct families across all offers; a variant is offered only with its
    mentor not offered to anyone. Draws only from the injected ``rng``, so the
    same seed gives the same deal. With ``registry=None`` every id is its own
    family and no mentors exist (the lobby always passes the catalog).

    Raises:
        ValueError: the pool cannot produce such a deal (see ``validate_pool``).
    """
    if registry is not None:
        validate_pool(pool, registry, seat_count, per_seat)
    elif seat_count < 1 or per_seat < 1 or len(_distinct_ids(pool)) < seat_count * per_seat:
        raise ValueError("The faction pool is too small for this deal.")
    need = seat_count * per_seat
    candidates = _distinct_ids(pool)

    def greedy(source: Sequence[str]) -> list[str]:
        # One shuffle entry per FAMILY (fair weight: a multi-variant family such
        # as Keleres is not dealt three times as often as a single-id faction);
        # within a dealt family, a variant is picked uniformly from the pool ids.
        by_family: dict[str, list[str]] = {}
        for faction_id in source:
            by_family.setdefault(_family(registry, faction_id), []).append(faction_id)
        families = list(by_family.values())
        rng.shuffle(families)
        chosen: list[str] = []
        used_families: set[str] = set()
        mentor_families: set[str] = set()
        for variants in families:
            family = _family(registry, variants[0])
            if family in used_families or family in mentor_families:
                continue  # family dealt already, or mentor of a dealt variant
            shuffled_variants = list(variants)
            rng.shuffle(shuffled_variants)
            picked: str | None = None
            picked_mentor: str | None = None
            for faction_id in shuffled_variants:
                mentor = _mentor(registry, faction_id)
                if mentor is not None and _family(registry, mentor) in used_families:
                    continue  # its mentor is already dealt
                picked = faction_id
                picked_mentor = mentor
                break
            if picked is None:
                continue
            chosen.append(picked)
            used_families.add(family)
            if picked_mentor is not None:
                mentor_families.add(_family(registry, picked_mentor))
            if len(chosen) == need:
                break
        return chosen

    chosen = greedy(candidates)
    if len(chosen) < need:
        # A dealt variant blocked its mentor and left the pool short; dealing
        # without any variant always fits when the pool has a faction to spare.
        chosen = greedy([fid for fid in candidates if _mentor(registry, fid) is None])
    if len(chosen) < need:
        raise ValueError(
            "The faction pool cannot be dealt without repeating a family or "
            "dealing a variant together with its mentor."
        )
    return [chosen[i * per_seat : (i + 1) * per_seat] for i in range(seat_count)]
