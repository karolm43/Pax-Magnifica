"""Numbers read from card text of the active content set (R41.5, R62).

The eleven "Spend…"/"Control N…" public objectives that PAX 1.0 changes only in their
numbers (``docs/PAX_COVERAGE.md``: numbers-only) and E-Res Siphons take their amounts from
the card text in the catalog, so a numbers-only errata needs no Python table. The official
registry yields exactly the old constants (guard: ``tests/test_objective_progress.py``).

The parser lives here, in one place, and is shared by ``core/objective_progress`` (threshold),
``core/objective_payment`` (the spent part) and ``core/hooks/factions/jolnar`` (E-Res Siphons).
"""

from __future__ import annotations

import re

from src.core.components import ComponentCategory, ObjectiveDef
from src.core.registry import StaticDataRegistry

# Official ids of the "spend/control" objectives whose amount is a number in the card text.
# PAX errata replace the same ids in place, so one lookup serves both content sets.
TEXT_AMOUNT_OBJECTIVES: frozenset[str] = frozenset({
    "amass_wealth",
    "ancient_monuments",
    "centralize_trade",
    "galvanize",
    "golden_age",
    "lead",
    "manipulate_law",
    "monument",
    "sway_council",
    "trade_routes",
    "vast_reserves",
})

# Objectives whose text lists the amount three times ("X influence, X resources, X trade goods").
MIXED_OBJECTIVES: frozenset[str] = frozenset({"amass_wealth", "vast_reserves"})

ERS = "ers"  # E-Res Siphons (Jol-Nar faction technology)
_NUMBER = re.compile(r"\d+")
_ERS_GAIN = re.compile(r"gain\s+(\d+)\s+trade goods", re.IGNORECASE)


def _text_of(card: ObjectiveDef) -> str:
    return " ".join(card.texts.values())


def objective_text(registry: StaticDataRegistry, objective_id: str) -> str:
    """Card text of a public/secret objective in the given registry (``""`` when unknown)."""
    for category in (ComponentCategory.PUBLIC_OBJECTIVE, ComponentCategory.SECRET_OBJECTIVE):
        card = registry.catalog.get(category, objective_id)
        if isinstance(card, ObjectiveDef):
            return _text_of(card)
    return ""


def objective_amounts(
    registry: StaticDataRegistry, objective_id: str
) -> tuple[int, ...]:
    """Every number in the card text of a text-driven objective (``()`` for other ids).

    Validates the expected shape: a single objective has exactly one number; a mixed objective
    ("X influence, X resources, and X trade goods") has three equal numbers.

    Raises:
        ValueError: The card text has no number or does not match the objective's shape (bad data).
    """
    if objective_id not in TEXT_AMOUNT_OBJECTIVES:
        return ()
    amounts = tuple(int(match) for match in _NUMBER.findall(objective_text(registry, objective_id)))
    if not amounts:
        raise ValueError(
            f"Cannot read the amount of objective {objective_id!r} from its card text."
        )
    if objective_id in MIXED_OBJECTIVES:
        if len(amounts) != 3 or len(set(amounts)) != 1:
            raise ValueError(
                f"Objective {objective_id!r} must list one amount for influence, resources and "
                f"trade goods; its card text has {amounts}."
            )
    elif len(amounts) != 1:
        raise ValueError(
            f"Objective {objective_id!r} must have exactly one number in its card text; "
            f"got {amounts}."
        )
    return amounts


def single_number_from_text(registry: StaticDataRegistry, objective_id: str) -> int:
    """The one number in an objective's card text (a PAX objective whose goal is that number).

    Unlike :func:`objective_amounts` this is not restricted to the numbers-only family: the 16
    text-only PAX public objectives include cards whose threshold is their only number
    ("Have units in 5 non-home systems …") and cards that must stay on a table (several numbers,
    or a comparison whose goal is not a number). The caller decides which cards use it.

    Raises:
        ValueError: The card text has no number or more than one (bad data / wrong card).
    """
    amounts = tuple(
        int(match) for match in _NUMBER.findall(objective_text(registry, objective_id))
    )
    if len(amounts) != 1:
        raise ValueError(
            f"Objective {objective_id!r} must have exactly one number in its card text to "
            f"read a threshold from it; got {amounts}."
        )
    return amounts[0]


def spend_amount(registry: StaticDataRegistry, objective_id: str) -> int:
    """The amount one part of the objective costs; a mixed text repeats that number three times.

    Raises:
        ValueError: The objective is not text-driven or its text has the wrong shape.
    """
    amounts = objective_amounts(registry, objective_id)
    if not amounts:
        raise ValueError(f"Objective {objective_id!r} does not take its amount from the text.")
    return amounts[0]


def threshold_from_text(registry: StaticDataRegistry, objective_id: str) -> int:
    """Objective threshold from the text: the sum of the parts (Amass Wealth 3+3+3 = 9).

    A single-number objective sums to that number.

    Raises:
        ValueError: The objective is not text-driven or its text has the wrong shape.
    """
    return sum(objective_amounts(registry, objective_id))


def ers_trade_goods(registry: StaticDataRegistry) -> int:
    """Trade goods E-Res Siphons grants, from the technology text of the given registry.

    Raises:
        ValueError: The technology or its "gain N trade goods" text is missing (bad data).
    """
    tech = registry.technologies.get(ERS)
    if tech is None:
        raise ValueError("Unknown technology: ers")
    match = _ERS_GAIN.search(tech.text or "")
    if match is None:
        raise ValueError("Cannot read the E-Res Siphons amount from its card text.")
    return int(match.group(1))
