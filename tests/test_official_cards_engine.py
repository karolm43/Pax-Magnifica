"""No manual fallback for official cards (user decision 2026-11-30, RULES.md 43, 51.6, 53).

Every action card and agenda of the official decks of the enabled sources must be resolved by
the engine. Fan variant decks (``assets/config/variants.json``) are not covered here.
"""

from __future__ import annotations

import pytest

from src.core import agenda_phase, reaction_cards, rules_hooks, variants
from src.core.action_cards import effect_key
from src.core.components import ActionCardDef, AgendaDef, ComponentCategory, ComponentRef
from src.core.registry import StaticDataRegistry
from src.core.timing_spec import TriggerKind


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


def test_every_official_action_card_has_an_engine_effect(registry: StaticDataRegistry) -> None:
    rules_hooks.covered_components()  # loads the hook modules
    cards = variants.official_deck_ids(registry, "action_card")
    assert cards
    missing = [c for c in cards if rules_hooks.effect_for(effect_key(c)) is None]
    assert missing == []  # such a card would be discarded for the operator to resolve


def test_every_official_reaction_card_has_a_window(registry: StaticDataRegistry) -> None:
    """A "when/after/..." card without a window could never be played."""
    unplayable = []
    for card_id in variants.official_deck_ids(registry, "action_card"):
        assert isinstance(
            registry.catalog.get(ComponentCategory.ACTION_CARD, card_id), ActionCardDef
        )
        timing = registry.catalog.timing_spec(
            ComponentRef(ComponentCategory.ACTION_CARD, card_id)
        )
        assert timing is not None, card_id
        if timing.trigger is TriggerKind.ACTION:
            continue
        spec = reaction_cards.spec_for(registry, card_id)
        if spec is None or not spec.points:
            unplayable.append(card_id)
    assert unplayable == []


def test_every_official_agenda_is_resolved_by_the_engine(
    registry: StaticDataRegistry,
) -> None:
    covered = rules_hooks.covered_components()
    cards = variants.official_deck_ids(registry, "agenda")
    assert cards
    manual, uncovered = [], []
    for card_id in cards:
        definition = registry.catalog.get(ComponentCategory.AGENDA, card_id)
        assert isinstance(definition, AgendaDef), card_id
        if f"agendas:{card_id}" not in covered:
            uncovered.append(card_id)
        # Covert Legislation takes its outcomes from the hidden card it draws.
        if card_id != agenda_phase.COVERT_LEGISLATION and (
            agenda_phase.classify_target(definition.target) == "manual"
        ):
            manual.append(card_id)
    assert uncovered == []
    assert manual == []
