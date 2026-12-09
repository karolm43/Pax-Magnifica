"""Testy katalogu komponentów na REALNYCH danych assetów AsyncTI4.

Weryfikują, że po załadowaniu ``StaticDataRegistry`` z domyślnym
``enabled_sources.json`` katalog komponentów:

* ma niepustą każdą kategorię z ``CATEGORY_SPECS`` (poza potwierdzonymi lukami
  z ``audit/expected_gaps.json``),
* zawiera wyłącznie komponenty ze źródeł aktywnych (filtr po polu ``source``),
* ładuje wpis ``codex1`` ukryty w pliku homebrew ``theodisi.json`` (decyzja D6:
  filtr działa po polu ``source``, nie po nazwie pliku).

Wymagania: 4.5, 5.1, 5.4.
"""

from __future__ import annotations

import pytest

from src.audit.diffs import load_expected_gaps
from src.core.component_loader import EXCLUDED_ALL
from src.core.components import CATEGORY_SPECS, ComponentCategory
from src.core.registry import StaticDataRegistry


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    """Rejestr z domyślnym manifestem aktywnych źródeł (base, pok, codex1-4, TE)."""
    return StaticDataRegistry()


def test_kazda_kategoria_niepusta_poza_wyjatkami(registry: StaticDataRegistry) -> None:
    """Każda kategoria z ``CATEGORY_SPECS`` jest niepusta, poza ``expected_gaps``.

    _Requirements: 5.1, 5.4_
    """
    # Kategorie, dla których potwierdzono (w ``audit/expected_gaps.json``) brak
    # wpisów z aktywnego źródła — tylko one mogą być puste.
    gap_categories = {category for category, _source in load_expected_gaps()}
    # Cała kategoria wykluczona przez użytkownika (``assets/excluded_components.json``, T-0260)
    # jest pusta Z ZAMIAREM: to decyzja o grze, nie brak danych.
    excluded_categories = {
        exclusion.category.value
        for exclusion in registry.exclusions
        if exclusion.id == EXCLUDED_ALL
    }
    empty = [
        category.value
        for category in CATEGORY_SPECS
        if not registry.catalog.all(category)
        and category.value not in gap_categories
        and category.value not in excluded_categories
    ]
    assert empty == [], f"Puste kategorie bez potwierdzonego wyjątku: {empty}"


def test_wszystkie_source_naleza_do_aktywnych(registry: StaticDataRegistry) -> None:
    """Żaden załadowany komponent nie ma źródła spoza aktywnego manifestu.

    _Requirements: 5.1_
    """
    enabled = set(registry.report().enabled_sources)
    # Wyjątek: zestaw treści PAX (assets/config/pax.json) - loader dociąga z jego źródeł
    # WYŁĄCZNIE to, co przewiduje plan ładowania (core/variants.pax_plan).
    plan = registry.variant_plan
    offending: dict[str, set[str]] = {}
    for category in CATEGORY_SPECS:
        for component in registry.catalog.all(category).values():
            if component.source in enabled:
                continue
            if component.source in plan.sources_for(category) and plan.admits(
                category, component.raw
            ):
                continue
            offending.setdefault(category.value, set()).add(component.source)
    assert offending == {}, f"Komponenty ze źródeł nieaktywnych: {offending}"


def test_codex1_entry_in_a_fan_file_is_excluded(registry: StaticDataRegistry) -> None:
    """A ``codex1`` entry inside the fan file ``theodisi.json`` is homebrew (RULES.md 37.3,
    user decision 2026-11-30): it is not loaded, the official War Machine copies are.
    """
    assert registry.catalog.get(ComponentCategory.ACTION_CARD, "war_machinell") is None
    for alias in ("war_machine1", "war_machine2", "war_machine3", "war_machine4"):
        assert registry.catalog.get(ComponentCategory.ACTION_CARD, alias) is not None
    assert registry.catalog.get(ComponentCategory.ACTION_CARD, "unchart_space") is None
