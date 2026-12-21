"""Guard: a reaction timing override that differs from the card's text cites a ruling (T-0825).

The card text (``card.window`` -> ``classify_window``) is the default playable window. An override
may move it to a different moment, but then it must say why (``reason``) and cite the ruling that
says so (``ruling``); the verdicts and paste-ready ids live in
``docs/audit/2026-12-20/TIMING_OVERRIDES.md`` (T-0824). A justification that outlives its
mismatch (override points now equal the derived ones) fails too. ``reaction_cards._ensure_loaded``
carries the same reason/ruling check as a runtime guard; these tests cover the stale, corpus and
merge rules on top of it.
"""

from __future__ import annotations

from dataclasses import replace
from functools import cache

import pytest

from src.core import reaction_cards, rules_hooks, variants
from src.core.components import ActionCardDef, ComponentCategory
from src.core.game_events import classify_window
from src.core.reaction_cards import Point, ReactionSpec
from src.core.registry import StaticDataRegistry
from tests import rulings
from tests.test_pax_ruling_coverage import parse_corpus


def _registers(
    content_set: str, official: StaticDataRegistry, pax: StaticDataRegistry
) -> StaticDataRegistry:
    return {variants.OFFICIAL: official, variants.PAX: pax}[content_set]


def _derived_points(registry: StaticDataRegistry, card_id: str) -> set[Point]:
    card = registry.catalog.get(ComponentCategory.ACTION_CARD, card_id)
    assert isinstance(card, ActionCardDef), card_id
    ref = classify_window(card.window or "")
    return {(ref.event, ref.moment)} if ref is not None else set()


def _active_overrides(registry: StaticDataRegistry) -> dict[tuple[str | None, str], ReactionSpec]:
    reaction_cards._ensure_loaded()
    return {
        key: spec
        for key, spec in reaction_cards._OVERRIDES.items()
        if reaction_cards.card_version(registry, key[1]) == key[0]
    }


def _declared_points(spec: ReactionSpec, derived: set[Point]) -> set[Point]:
    # An override without explicit points is addressed from the card text only.
    return set(spec.points) if spec.points else derived


def _module(spec: ReactionSpec) -> str:
    assert spec.module is not None, "declare_reaction must record its declaring module"
    return spec.module


def _override_problems(registry: StaticDataRegistry, content_set: str) -> list[str]:
    problems: list[str] = []
    for (variant, card_id), spec in _active_overrides(registry).items():
        derived = _derived_points(registry, card_id)
        declared = _declared_points(spec, derived)
        where = (
            f"{content_set}: card {card_id!r} (variant {variant!r}, override in "
            f"{_module(spec)})"
        )
        if declared != derived and not (spec.reason and spec.ruling):
            problems.append(f"{where} declares {declared} but card text gives {derived}")
        if (spec.reason or spec.ruling) and declared == derived:
            problems.append(f"{where} carries a justification but matches the card text {derived}")
    return problems


@pytest.mark.parametrize("content_set", variants.CONTENT_SETS)
def test_active_overrides_match_card_text_or_carry_justification(
    content_set: str, registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    reg = _registers(content_set, registry, pax_registry)
    problems = _override_problems(reg, content_set)
    assert not problems, "Timing override guard:\n" + "\n".join(problems)


def test_runtime_guard_keeps_the_bound_registry(pax_registry: StaticDataRegistry) -> None:
    """The runtime guard reads the bound registry and never builds/binds another one."""
    reaction_cards._ensure_loaded()
    rules_hooks.bind_registry(pax_registry)
    reaction_cards._validate_overrides()
    assert rules_hooks.bound_registry() is pax_registry


@cache
def _official_ruling_ids() -> frozenset[str]:
    ids: set[str] = set()
    for stem in rulings.general_files():
        ids.update(rulings.general_rulings(stem))
    for path in rulings.RULINGS_DIR.glob("F_*.md"):
        ids.update(rulings.parse_rulings(path))
    return frozenset(ids)


@cache
def _pax_ruling_ids() -> frozenset[str]:
    points, problems = parse_corpus()
    assert not problems, problems
    return frozenset(point.id for point in points)


def _ruling_problems() -> list[str]:
    reaction_cards._ensure_loaded()
    official = _official_ruling_ids()
    pax = _pax_ruling_ids()
    problems: list[str] = []
    for (variant, card_id), spec in reaction_cards._OVERRIDES.items():
        if not spec.ruling:
            continue
        for ruling_id in (part.strip() for part in spec.ruling.split(",")):
            if variant is None:
                if ruling_id.startswith("pax:"):
                    problems.append(
                        f"{card_id} (variant None): official override cites PAX id {ruling_id!r}"
                    )
                elif ruling_id not in official:
                    problems.append(
                        f"{card_id} (variant None): unknown official ruling id {ruling_id!r}"
                    )
            elif not ruling_id.startswith("pax:"):
                problems.append(
                    f"{card_id} (variant {variant!r}): PAX override must cite a pax: id, "
                    f"got {ruling_id!r}"
                )
            elif ruling_id[4:] not in pax:
                problems.append(
                    f"{card_id} (variant {variant!r}): unknown PAX ruling id {ruling_id!r}"
                )
    return problems


def test_timing_override_ruling_ids_resolve() -> None:
    problems = _ruling_problems()
    assert not problems, "Timing overrides cite unknown rulings:\n" + "\n".join(problems)


def test_pax_override_citing_colliding_official_ruling_id_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Official ``C_action_cards/bribery/3`` collides with the PAX id and must not pass for PAX."""
    reaction_cards._ensure_loaded()
    key = (variants.BLACK_SPECTRUM, "bribery")
    spec = reaction_cards._OVERRIDES[key]
    monkeypatch.setitem(
        reaction_cards._OVERRIDES, key, replace(spec, ruling="C_action_cards/bribery/3")
    )
    problems = _ruling_problems()
    assert any(
        "bribery" in problem and "C_action_cards/bribery/3" in problem for problem in problems
    )


def test_redeclaration_inherits_justification_only_when_points_unchanged() -> None:
    reaction_cards._ensure_loaded()
    key = (None, "emergency")
    saved = dict(reaction_cards._OVERRIDES)
    try:
        original = reaction_cards._OVERRIDES[key]
        reaction_cards.declare_reaction("emergency", points=original.points)
        same = reaction_cards._OVERRIDES[key]
        assert (same.reason, same.ruling) == (original.reason, original.ruling)

        reduced = original.points[:1]
        reaction_cards.declare_reaction("emergency", points=reduced)
        changed = reaction_cards._OVERRIDES[key]
        assert changed.points == reduced
        assert changed.reason is None and changed.ruling is None

        reaction_cards.declare_reaction(
            "emergency",
            points=reduced,
            reason="new reason",
            ruling="C_action_cards/emergency-repairs/1",
        )
        explicit = reaction_cards._OVERRIDES[key]
        assert (explicit.reason, explicit.ruling) == (
            "new reason",
            "C_action_cards/emergency-repairs/1",
        )
    finally:
        reaction_cards._OVERRIDES.clear()
        reaction_cards._OVERRIDES.update(saved)


def test_four_timing_overrides_are_justified() -> None:
    """The four cards of T-0824 (Emergency Repairs, PAX Salvage/Bribery/Confusing Legal Text)."""
    reaction_cards._ensure_loaded()
    justified = {
        key for key, spec in reaction_cards._OVERRIDES.items() if spec.reason and spec.ruling
    }
    assert justified == {
        (None, "emergency"),
        (variants.BLACK_SPECTRUM, "salvage"),
        (variants.BLACK_SPECTRUM, "bribery"),
        (variants.BLACK_SPECTRUM, "confusing"),
    }
