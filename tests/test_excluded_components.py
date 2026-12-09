"""Components the user excluded from the game (T-0260, decision 2026-12-09).

``assets/excluded_components.json`` is the ONE list: the loader drops every entry on it on
both content sets, so no offer, UI payload or reference can see the component. The guards
here fail if the list drifts away from the data (stale id), if the newest replacement is
gone, or if anything still in play - a faction, a deck, a content-set replacement - points
at an excluded id.
"""

from __future__ import annotations

import json
from typing import cast

import pytest

from src.core import rules_hooks, variants
from src.core.component_loader import (
    EXCLUDED_ALL,
    Exclusion,
    excluded_entry,
    load_exclusions,
    parse_exclusions,
)
from src.core.components import ComponentCategory, DeckDef
from src.core.game_state import GameState, PlayerState, SystemState
from src.core.registry import StaticDataRegistry
from src.core.save_migrations import CURRENT_SAVE_VERSION, load_state

EXCLUSIONS: tuple[Exclusion, ...] = load_exclusions()

# Registry dictionaries that live outside ``ComponentCatalog``.
_LEGACY_ATTR: dict[ComponentCategory, str] = {
    ComponentCategory.FACTION: "factions",
    ComponentCategory.PLANET: "planets",
    ComponentCategory.LEADER: "leaders",
    ComponentCategory.ABILITY: "abilities",
    ComponentCategory.TECHNOLOGY: "technologies",
    ComponentCategory.BREAKTHROUGH: "breakthroughs",
    ComponentCategory.STRATEGY_CARD: "strategy_cards",
    ComponentCategory.UNIT: "units",
}

# What each faction list of ``FactionDef`` points at.
_FACTION_LISTS: dict[str, ComponentCategory] = {
    "leaders": ComponentCategory.LEADER,
    "abilities": ComponentCategory.ABILITY,
    "faction_tech": ComponentCategory.TECHNOLOGY,
    "promissory_notes": ComponentCategory.PROMISSORY_NOTE,
    "units": ComponentCategory.UNIT,
}

# The newest version each exclusion was replaced by (T-0260 "always the newest version").
REPLACEMENTS: tuple[tuple[ComponentCategory, str], ...] = (
    (ComponentCategory.UNIT, "naalu_mech_te"),
    (ComponentCategory.LEADER, "naaluagent-te"),
    (ComponentCategory.LEADER, "bastionhero"),
    (ComponentCategory.TECHNOLOGY, "vax"),
    (ComponentCategory.TECHNOLOGY, "vay"),
    (ComponentCategory.PROMISSORY_NOTE, "riderm"),
)


@pytest.fixture(scope="module")
def official() -> StaticDataRegistry:
    return StaticDataRegistry()


@pytest.fixture(scope="module")
def unfiltered() -> StaticDataRegistry:
    """The official registry built with the exclusion list switched off (data presence only)."""
    return StaticDataRegistry(excluded=())


def _component(
    registry: StaticDataRegistry, category: ComponentCategory, component_id: str
) -> object | None:
    attr = _LEGACY_ATTR.get(category)
    if attr is not None:
        return cast("object | None", getattr(registry, attr).get(component_id))
    return registry.catalog.get(category, component_id)


def _is_excluded(category: ComponentCategory, component_id: str) -> bool:
    return any(
        exclusion.category == category
        and (exclusion.id == EXCLUDED_ALL or exclusion.id == component_id)
        for exclusion in EXCLUSIONS
    )


# --- The list itself --------------------------------------------------------------------------


def test_the_exclusion_list_has_entries_with_a_reason() -> None:
    assert EXCLUSIONS, "assets/excluded_components.json lists nothing"
    for exclusion in EXCLUSIONS:
        assert exclusion.reason.strip(), f"{exclusion.category}:{exclusion.id} has no reason"


def test_whole_galactic_events_category_is_excluded() -> None:
    assert any(
        exclusion.category is ComponentCategory.GALACTIC_EVENT
        and exclusion.id == EXCLUDED_ALL
        for exclusion in EXCLUSIONS
    )


@pytest.mark.parametrize(
    "entry",
    [
        {"category": "units", "id": "x"},
        {"category": "not_a_category", "id": "x", "reason": "r"},
        {"category": "units", "id": "", "reason": "r"},
        {"category": "units", "id": "x", "reason": "  "},
    ],
    ids=["no-reason", "unknown-category", "empty-id", "blank-reason"],
)
def test_a_malformed_entry_is_refused(entry: dict[str, str]) -> None:
    with pytest.raises(ValueError):
        parse_exclusions([entry])


def test_a_duplicate_entry_is_refused() -> None:
    entry = {"category": "units", "id": "x", "reason": "r"}
    with pytest.raises(ValueError):
        parse_exclusions([entry, entry])


def test_excluded_entry_matches_id_and_whole_category() -> None:
    leader = ComponentCategory.LEADER
    assert excluded_entry(leader, {"id": "naaluagent"}, EXCLUSIONS)
    assert excluded_entry(leader, {"alias": "naaluagent"}, EXCLUSIONS)
    assert not excluded_entry(leader, {"id": "naaluagent-te"}, EXCLUSIONS)
    assert excluded_entry(
        ComponentCategory.GALACTIC_EVENT, {"alias": "anything"}, EXCLUSIONS
    )
    assert not excluded_entry(None, {"id": "naaluagent"}, EXCLUSIONS)


# --- Both content sets leave them out ---------------------------------------------------------


@pytest.mark.parametrize("content_set", list(variants.CONTENT_SETS))
def test_every_excluded_component_is_absent(content_set: str) -> None:
    registry = StaticDataRegistry(content_set=content_set)
    for exclusion in EXCLUSIONS:
        if exclusion.id == EXCLUDED_ALL:
            assert registry.catalog.all(exclusion.category) == {}, (
                f"{content_set}: {exclusion.category.value} should be empty"
            )
        else:
            assert _component(registry, exclusion.category, exclusion.id) is None, (
                f"{content_set}: {exclusion.category.value}:{exclusion.id} still in the registry"
            )


@pytest.mark.parametrize("content_set", list(variants.CONTENT_SETS))
def test_the_newest_version_of_each_replacement_is_present(content_set: str) -> None:
    registry = StaticDataRegistry(content_set=content_set)
    for category, component_id in REPLACEMENTS:
        assert _component(registry, category, component_id) is not None, (
            f"{content_set}: replacement {category.value}:{component_id} is missing"
        )


def test_excluded_components_are_not_reported_as_covered() -> None:
    """Hook coverage (and the audit built on it) must not claim a card outside the game."""
    still_covered: set[str] = set()
    for key in rules_hooks.covered_components():
        category_name, _, component_id = key.partition(":")
        try:
            category = ComponentCategory(category_name)
        except ValueError:
            continue  # not a component key (``unlocks:<leader>``)
        if _is_excluded(category, component_id):
            still_covered.add(key)
    assert not still_covered, f"covered but excluded: {sorted(still_covered)}"


# --- Guards: the list never removes something that is still in play ---------------------------


def test_every_exclusion_still_exists_in_the_data() -> None:
    """A stale entry would quietly exclude nothing - the list must track the data."""
    registry = StaticDataRegistry(excluded=())
    for exclusion in EXCLUSIONS:
        if exclusion.id == EXCLUDED_ALL:
            assert registry.catalog.all(exclusion.category), (
                f"{exclusion.category.value} is empty in the data, drop the whole-category entry"
            )
        else:
            assert _component(registry, exclusion.category, exclusion.id) is not None, (
                f"{exclusion.category.value}:{exclusion.id} no longer exists in the data"
            )


def test_a_reference_replaced_at_load_time_is_not_a_remaining_user() -> None:
    """The exclusion drops ``technologies:iihq`` only after the TE breakthrough replaced it."""
    registry = StaticDataRegistry()
    for variant in ("keleresm", "keleresx", "keleresa"):
        assert "iihq" not in registry.factions[variant].faction_tech
        assert "executiveorder" in registry.factions[variant].faction_tech


@pytest.mark.parametrize("content_set", list(variants.CONTENT_SETS))
def test_the_reference_report_ignores_excluded_ids(content_set: str) -> None:
    """A deck may still list an excluded card (pok tech deck: ``iihq``); it is not a defect."""
    registry = StaticDataRegistry(content_set=content_set)
    excluded_ids = {e.id for e in EXCLUSIONS if e.id != EXCLUDED_ALL}
    offenders = [
        reference
        for reference in registry.reference_report.unresolved
        if reference.missing_id in excluded_ids
    ]
    assert not offenders, f"{content_set}: unresolved references to excluded ids: {offenders}"


@pytest.mark.parametrize("content_set", list(variants.CONTENT_SETS))
def test_no_faction_deck_or_replacement_uses_an_excluded_component(
    content_set: str,
) -> None:
    registry = StaticDataRegistry(content_set=content_set)
    problems: list[str] = []

    for faction in registry.factions.values():
        for attr, category in _FACTION_LISTS.items():
            for component_id in getattr(faction, attr):
                if _is_excluded(category, component_id):
                    problems.append(
                        f"faction {faction.id}.{attr} -> {category.value}:{component_id}"
                    )

    for deck_id, deck in registry.catalog.all(ComponentCategory.DECK).items():
        if not isinstance(deck, DeckDef):
            continue
        deck_category = variants.DECK_TYPE_CATEGORY.get(deck.deck_type or "")
        if deck_category is None:
            continue
        for card_id in deck.card_ids:
            if _is_excluded(deck_category, card_id):
                problems.append(f"deck {deck_id} -> {deck_category.value}:{card_id}")
    for deck_type, deck_category in variants.DECK_TYPE_CATEGORY.items():
        for card_id in variants.game_deck_ids(registry, deck_type):
            if _is_excluded(deck_category, card_id):
                problems.append(f"game deck {deck_type} -> {deck_category.value}:{card_id}")

    plan = registry.variant_plan
    for card_category, by_entry in plan.selected.items():
        for entry_id in by_entry:
            if _is_excluded(card_category, entry_id):
                problems.append(f"content-set card {card_category.value}:{entry_id}")
    for replace_category, by_target in plan.replaces.items():
        for entry_id, target in by_target.items():
            if _is_excluded(replace_category, entry_id) or _is_excluded(
                replace_category, target
            ):
                problems.append(
                    f"content-set replacement {replace_category.value}:{entry_id} -> {target}"
                )
    for entry_id, target in plan.id_map.items():
        owner = next(
            (
                card_category
                for card_category, by_id in plan.selected.items()
                if entry_id in by_id
            ),
            None,
        )
        if owner is not None and _is_excluded(owner, target):
            problems.append(
                f"content-set replacement {owner.value}:{entry_id} -> {target}"
            )
    for key in registry.variant_entries:
        category_name, _, component_id = key.partition(":")
        entry_category = ComponentCategory(category_name)
        if _is_excluded(entry_category, component_id):
            problems.append(f"content-set entry {key}")

    assert not problems, f"{content_set}: still in play:\n" + "\n".join(problems)


# --- An old save that mentions an excluded id still loads -------------------------------------


def test_an_old_save_with_an_excluded_id_loads() -> None:
    """Exclusion is a catalog decision, not a schema change: saved ids stay readable."""
    state = GameState(
        players={
            "p1": PlayerState(
                player_id="p1",
                color="red",
                technologies=["nekroc4r"],
                leader_states={"naaluagent": "readied"},
            )
        },
        systems={
            "101": SystemState(
                position="101",
                system_id="18",
                space_units={"p1": {"naalu_mech_omega": 1}},
            )
        },
    )
    restored = load_state(json.dumps(state.model_dump(mode="json")), CURRENT_SAVE_VERSION)
    assert restored.players["p1"].technologies == ["nekroc4r"]
    assert restored.players["p1"].leader_states == {"naaluagent": "readied"}
    assert restored.systems["101"].space_units == {"p1": {"naalu_mech_omega": 1}}
