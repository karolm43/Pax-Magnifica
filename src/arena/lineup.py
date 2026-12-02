"""Random faction line-ups for the arena (T-0010 step 2: fair seating).

The same rules as the fuzzer's line-up (``tests/engine/fuzz.py::sample_factions``): only
factions with a hook module (``core/faction_support``), at most one variant per family
(Council Keleres, RULES.md 62.25) and no mentor sitting next to its own Keleres variant.
The arena may not import ``tests``, so the helper lives here; the fuzzer can switch to it
later (it is the same algorithm).
"""

from __future__ import annotations

import random

from src.core import faction_support
from src.core.registry import StaticDataRegistry
from src.core.setup_service import variant_mentor


def playable_factions(registry: StaticDataRegistry) -> list[str]:
    """Faction ids the setup accepts (the same pool the new-game screen offers)."""
    return sorted(fid for fid, faction in registry.factions.items() if faction.is_playable)


def implemented_factions(registry: StaticDataRegistry) -> list[str]:
    """Playable factions with their own hook module (``core/faction_support``)."""
    return [fid for fid in playable_factions(registry) if faction_support.is_implemented(fid)]


def sample_factions(
    registry: StaticDataRegistry, rng: random.Random, count: int
) -> list[str]:
    """``count`` implemented factions, one per family, mentor-safe (raises if impossible)."""
    families: dict[str, list[str]] = {}
    for faction_id in implemented_factions(registry):
        family = registry.faction_family(registry.factions[faction_id])
        families.setdefault(family, []).append(faction_id)
    if len(families) < count:
        raise ValueError(
            f"Only {len(families)} implemented faction families; cannot fill {count} seats."
        )
    chosen = rng.sample(sorted(families), count)
    picked = [rng.choice(families[family]) for family in chosen]
    return mentor_safe(registry, picked)


def mentor_safe(
    registry: StaticDataRegistry, factions: list[str]
) -> list[str]:
    """Swaps Keleres variants whose mentor is also seated (The Tribunii, RULES.md 62.25).

    A sibling Keleres variant with a free mentor is preferred; otherwise the seat gets a
    faction from a family nobody uses. The pool is every implemented faction.
    """
    pool = implemented_factions(registry)
    result = list(factions)
    for _ in range(len(result) * 2 + 1):
        used = set(result)
        conflict = next(
            (
                (index, fid)
                for index, fid in enumerate(result)
                if (variant_mentor(registry, fid) or "") in used
            ),
            None,
        )
        if conflict is None:
            return result
        index, fid = conflict
        family = registry.faction_family(registry.factions[fid])
        others = used - {fid}
        sibling = next(
            (
                candidate
                for candidate in sorted(pool)
                if candidate not in used
                and registry.faction_family(registry.factions[candidate]) == family
                and (variant_mentor(registry, candidate) or "") not in others
            ),
            None,
        )
        if sibling is not None:
            result[index] = sibling
            continue
        used_families = {
            registry.faction_family(registry.factions[member])
            for member in used
            if member != fid
        }
        replacement = next(
            (
                candidate
                for candidate in sorted(pool)
                if candidate not in used
                and registry.faction_family(registry.factions[candidate]) not in used_families
                and (variant_mentor(registry, candidate) or "") not in others
            ),
            None,
        )
        if replacement is None:
            raise ValueError("No mentor-safe faction left for the arena line-up.")
        result[index] = replacement
    raise ValueError("Could not build a mentor-safe faction line-up.")


__all__ = [
    "implemented_factions",
    "mentor_safe",
    "playable_factions",
    "sample_factions",
]
