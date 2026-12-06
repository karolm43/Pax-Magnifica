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


# --- agenda / promissory-note numbers (PAX Absol ministers, T-0124) --------------------------
# The PAX ministers, Imperial Arbiter and Absol's Political Secret state their numbers in the
# card text; these parsers keep the Python hooks free of card constants (R41.5).

_AGENDA_INDUSTRY = re.compile(
    r"PRODUCTION value of their space docks by (\d+)", re.IGNORECASE
)
_AGENDA_ARBITER_TOKEN = re.compile(
    r"spend (\d+) command token from their strategy pool", re.IGNORECASE
)
_AGENDA_ARBITER_INFLUENCE = re.compile(r"up to (\d+) influence", re.IGNORECASE)
_POLITICAL_SECRET_PLANETS = re.compile(
    r"exhaust up to (\d+) of the .*? player's planets", re.IGNORECASE
)


def _card_text(
    registry: StaticDataRegistry, category: ComponentCategory, card_id: str
) -> str:
    card = registry.catalog.get(category, card_id)
    texts = getattr(card, "texts", None)
    return " ".join(str(v) for v in texts.values()) if texts else ""


def _one_number(
    text: str, pattern: re.Pattern[str], card_id: str, what: str
) -> int:
    match = pattern.search(text)
    if match is None:
        raise ValueError(f"Cannot read the {what} of card {card_id!r} from its text.")
    return int(match.group(1))


def industry_production_bonus(
    registry: StaticDataRegistry, agenda_id: str
) -> int:
    """PRODUCTION bonus the Minister of Industry law gives its owner's space docks.

    Raises:
        ValueError: The agenda text does not state the bonus (bad data / wrong card).
    """
    return _one_number(
        _card_text(registry, ComponentCategory.AGENDA, agenda_id),
        _AGENDA_INDUSTRY,
        agenda_id,
        "PRODUCTION bonus",
    )


def arbiter_swap_amounts(
    registry: StaticDataRegistry, agenda_id: str
) -> tuple[int, int]:
    """``(command token cost, maximum influence)`` of the Imperial Arbiter swap.

    Raises:
        ValueError: The agenda text does not state both numbers (bad data / wrong card).
    """
    text = _card_text(registry, ComponentCategory.AGENDA, agenda_id)
    return (
        _one_number(text, _AGENDA_ARBITER_TOKEN, agenda_id, "command token cost"),
        _one_number(text, _AGENDA_ARBITER_INFLUENCE, agenda_id, "influence cap"),
    )


def political_secret_planets(
    registry: StaticDataRegistry, template: str
) -> int:
    """How many of the giver's planets Absol's Political Secret lets the holder exhaust.

    Raises:
        ValueError: The note text does not state the number (bad data / wrong card).
    """
    return _one_number(
        _card_text(registry, ComponentCategory.PROMISSORY_NOTE, template),
        _POLITICAL_SECRET_PLANETS,
        template,
        "planet cap",
    )


# --- Absol law numbers (PAX laws with control tokens, T-0125) --------------------------------
# The laws state their token counts, hand/fleet limits, draws, extra votes and influence in
# their text; these parsers keep the hooks free of card constants (R41.5, the T-0124 lesson).

_LAW_TOKENS = re.compile(r"places (\d+) of their control tokens", re.IGNORECASE)
_LAW_HAND = re.compile(r"maximum of (\d+) action cards", re.IGNORECASE)
_LAW_FLEET = re.compile(r"maximum of (\d+) of their command tokens", re.IGNORECASE)
_LAW_COMMAND_TOKENS = re.compile(r"places (\d+) command tokens", re.IGNORECASE)
_LAW_DRAWS = re.compile(r"draws (\d+) action cards", re.IGNORECASE)
_LAW_INFLUENCE = re.compile(r"spend (\d+) influence", re.IGNORECASE)
_LAW_EXTRA_VOTES = re.compile(r"casts (\d+) additional vote", re.IGNORECASE)
_LAW_SECRETS = re.compile(r"draws (\d+) secret objectives", re.IGNORECASE)


def _law_numbers(
    registry: StaticDataRegistry,
    agenda_id: str,
    pattern: re.Pattern[str],
    count: int,
    what: str,
) -> tuple[int, ...]:
    # The printed text only (``text1`` ...): ``mapText`` rewords the same clauses and would double
    # every number.
    card = registry.catalog.get(ComponentCategory.AGENDA, agenda_id)
    texts = getattr(card, "texts", None) or {}
    printed = " ".join(str(v) for k, v in texts.items() if str(k).startswith("text"))
    numbers = tuple(int(match) for match in pattern.findall(printed))
    if len(numbers) != count:
        raise ValueError(
            f"Cannot read the {what} of law {agenda_id!r} from its text "
            f"(expected {count} number(s), got {numbers})."
        )
    return numbers


def law_control_token_count(registry: StaticDataRegistry, agenda_id: str) -> int:
    """Control tokens a law's winning voter places on it (``3`` Articles / Travel, ``1`` …)."""
    return _law_numbers(registry, agenda_id, _LAW_TOKENS, 1, "control token count")[0]


def law_hand_limits(registry: StaticDataRegistry, agenda_id: str) -> tuple[int, int]:
    """``(holder limit, other players' limit)`` of Executive Sanctions (``5`` / ``3``)."""
    holder, others = _law_numbers(registry, agenda_id, _LAW_HAND, 2, "hand limits")
    return holder, others


def law_fleet_limits(registry: StaticDataRegistry, agenda_id: str) -> tuple[int, int]:
    """``(holder cap, other players' cap)`` of Fleet Regulations (``5`` / ``4``)."""
    holder, others = _law_numbers(registry, agenda_id, _LAW_FLEET, 2, "fleet pool limits")
    return holder, others


def law_command_tokens(registry: StaticDataRegistry, agenda_id: str) -> int:
    """Command tokens a law's winning voter places from reinforcements (Fleet Regulations ``2``)."""
    return _law_numbers(registry, agenda_id, _LAW_COMMAND_TOKENS, 1, "command tokens gained")[0]


# Aliases covering the names a caller may use for the same printed number.
law_command_token_gain = law_command_tokens
law_command_token_amount = law_command_tokens
law_fleet_tokens = law_command_tokens
law_fleet_gain = law_command_tokens
law_fleet_pool_gain = law_command_tokens
law_fleet_pool_tokens = law_command_tokens
law_reinforcement_tokens = law_command_tokens


def law_draw_amount(registry: StaticDataRegistry, agenda_id: str) -> int:
    """Action cards a law's winning voter draws (Executive Sanctions ``5``, Term Limits ``2``)."""
    return _law_numbers(registry, agenda_id, _LAW_DRAWS, 1, "draw amount")[0]


def law_influence_cost(registry: StaticDataRegistry, agenda_id: str) -> int:
    """Influence a law's "at any time" clause costs (Nexus Sovereignty ``1``)."""
    return _law_numbers(registry, agenda_id, _LAW_INFLUENCE, 1, "influence cost")[0]


def law_extra_votes(registry: StaticDataRegistry, agenda_id: str) -> int:
    """Extra votes an exhausted Mecatol Rex gives under Representative Government (``1``)."""
    return _law_numbers(registry, agenda_id, _LAW_EXTRA_VOTES, 1, "extra votes")[0]


def law_secret_objectives(registry: StaticDataRegistry, agenda_id: str) -> int:
    """Secret objectives a law's elected player draws (Search Warrant ``2``)."""
    return _law_numbers(registry, agenda_id, _LAW_SECRETS, 1, "secret objective count")[0]



# --- faction technology numbers (PAX faction technologies, T-0114) -----------------------------
# The cards state the numbers; one pattern per (technology, field), so a numbers-only errata of a
# card needs no Python change. Only the PAX texts are read: the hooks using these run under PAX.
_TECH_AMOUNTS: dict[tuple[str, str], re.Pattern[str]] = {
    ("l4", "spent"): re.compile(r"spend (\d+) or more trade goods", re.IGNORECASE),
    ("l4", "gain"): re.compile(r"gain (\d+) trade good", re.IGNORECASE),
    ("pm", "gain"): re.compile(r"gain (\d+) trade goods", re.IGNORECASE),
    ("pm", "other"): re.compile(r"that player gains (\d+) trade goods", re.IGNORECASE),
    ("ic", "ships"): re.compile(r"up to (\d+) of your cruisers", re.IGNORECASE),
    ("lgf", "base"): re.compile(r"place and commit (\d+) infantry", re.IGNORECASE),
    ("lgf", "extra"): re.compile(r"place (\d+) more", re.IGNORECASE),
}


# --- PAX mech / breakthrough numbers (T-0116) ---------------------------------------------------
# One pattern per (component key, field); the text read is the card text of the content set in play
# (a unit's ``ability``, a breakthrough's ``text``), so a numbers-only errata needs no Python
# change.
_WORD_NUMBERS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5}
_NUMBER_OR_WORD = r"(\d+|one|two|three|four|five)"
_CARD_AMOUNTS: dict[tuple[str, str], re.Pattern[str]] = {
    ("units:mentak_mech", "gain"): re.compile(r"gain (\d+) trade goods", re.IGNORECASE),
    ("units:yin_mech", "discount"): re.compile(r"spend (\d+) less influence", re.IGNORECASE),
    ("units:yin_mech", "infantry"): re.compile(
        r"spend (\d+) additional influence to instead replace 1 infantry", re.IGNORECASE
    ),
    ("units:yin_mech", "mech"): re.compile(
        r"spend (\d+) additional influence to instead replace 1 mech", re.IGNORECASE
    ),
    ("units:sardakk_mech", "hits"): re.compile(r"produces (\d+) hit", re.IGNORECASE),
    ("units:sardakk_mech", "bonus"): re.compile(r"apply \+(\d+) to combat rolls", re.IGNORECASE),
    ("breakthroughs:firmamentbt", "placed"): re.compile(
        rf"place up to {_NUMBER_OR_WORD} of your trade goods", re.IGNORECASE
    ),
    ("breakthroughs:firmamentbt", "per_secret"): re.compile(
        r"place (\d+) trade good from the supply", re.IGNORECASE
    ),
    ("breakthroughs:obsidianbt", "per_token"): re.compile(
        r"place (\d+) trade good from the supply", re.IGNORECASE
    ),
}


def card_amount(registry: StaticDataRegistry, component_key: str, field: str) -> int:
    """One number of a PAX mech or breakthrough, read from its card text in ``registry``.

    ``component_key`` is ``"units:<official id>"`` or ``"breakthroughs:<id>"``.

    Raises:
        ValueError: Unknown component/field, or the text does not state the number.
    """
    pattern = _CARD_AMOUNTS.get((component_key, field))
    category, _, card_id = component_key.partition(":")
    if category == "units":
        unit = registry.units.get(card_id)
        text = (unit.ability or "") if unit is not None else ""
    else:
        breakthrough = registry.breakthroughs.get(card_id)
        text = (breakthrough.text or "") if breakthrough is not None else ""
    if pattern is None or not text:
        raise ValueError(f"Cannot read {field!r} of {component_key!r} from its card text.")
    match = pattern.search(text)
    if match is None:
        raise ValueError(f"Cannot read the {field!r} of {component_key!r} from its text.")
    raw = match.group(1).lower()
    return int(raw) if raw.isdigit() else _WORD_NUMBERS[raw]


def technology_amount(registry: StaticDataRegistry, tech_id: str, field: str) -> int:
    """One number of a faction technology from its text in the content set in play.

    Raises:
        ValueError: Unknown technology/missing pattern, or the text does not state the number.
    """
    pattern = _TECH_AMOUNTS.get((tech_id, field))
    tech = registry.technologies.get(tech_id)
    if pattern is None or tech is None:
        raise ValueError(f"Cannot read {field!r} of technology {tech_id!r} from its card text.")
    return _one_number(tech.text or "", pattern, tech_id, field)

