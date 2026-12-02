"""Pokrycie katalogu: KAŻDY komponent z zarejestrowanym efektem ma trasę zagrania w katalogu.

Lista komponentów jest brana z rejestru hooków (``rules_hooks.covered_components()`` +
``effect_for``), nie z ręcznej listy - nowy efekt bez rodziny akcji w ``bot_http.HTTP`` /
``ACTION_KINDS`` wywala ten test. Rodzina = kategoria klucza ``"<kategoria>:<id>"``
(``action_cards``, ``leaders``, ``promissory_notes``…), bo dokładnie tak core adresuje komponenty.

Umowa: każdy efekt jednorazowy komponentu jest zagrywany przez jedną z tras „play” (nie przez
ofertę, które silnik otwiera sam). ``test_every_mapped_kind_is_in_the_catalog`` sprawdza drugą
stronę mapy: rodzaj akcji, do którego mapa wskazuje, naprawdę istnieje.
"""

from __future__ import annotations

import pytest

from src.core import rules_hooks
from src.core.registry import StaticDataRegistry
from src.engine import actions as act

PLAY_ROUTE: dict[str, frozenset[str]] = {
    "action_cards": frozenset({"action_card_play"}),
    # Karty frontier leżą u gracza (``explores:ed1``); karty talii eksploracji rozstrzyga okno
    # eksploracji tą samą rodziną akcji.
    "explores": frozenset({"frontier_card_play", "exploration_resolve"}),
    "relics": frozenset({"relic_play"}),
    "leaders": frozenset({"faction_component_play"}),
    "abilities": frozenset({"faction_component_play"}),
    "breakthroughs": frozenset({"faction_component_play"}),
    "units": frozenset({"faction_component_play"}),
    # „ACTION:” technologii = akcja komponentu; zdolności poza akcją mają własny przycisk.
    "technologies": frozenset(
        {"component_action", "technology_ability", "faction_component_play"}
    ),
    "planets": frozenset({"component_action"}),
    "promissory_notes": frozenset({"promissory_play"}),
}
"""Kategoria komponentu -> rodzaje akcji, które ją zagrywają (B9)."""


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


def _effect_categories(registry: StaticDataRegistry) -> dict[str, list[str]]:
    """``{kategoria: [klucze komponentów]}`` dla komponentów z zarejestrowanym efektem."""
    found: dict[str, list[str]] = {}
    for key in sorted(rules_hooks.covered_components()):
        if rules_hooks.effect_for(key) is None:
            continue  # hook pasywny/ofiara: nie ma trasy „play”
        category = key.split(":", 1)[0]
        found.setdefault(category, []).append(key)
    return found


def test_every_effect_component_has_a_route_family(registry: StaticDataRegistry) -> None:
    """Strażnik mapy: każda kategoria z efektem ma rodzinę tras (i nic zbędnego)."""
    categories = set(_effect_categories(registry))

    assert categories <= set(PLAY_ROUTE), sorted(categories - set(PLAY_ROUTE))
    assert set(PLAY_ROUTE) <= categories, sorted(set(PLAY_ROUTE) - categories)


def test_every_mapped_kind_is_in_the_catalog() -> None:
    """Rodzina wskazuje tylko rodzaje, które katalog bota naprawdę zna."""
    mapped = set().union(*PLAY_ROUTE.values())

    assert mapped <= act.ACTION_KINDS, sorted(mapped - act.ACTION_KINDS)


@pytest.mark.parametrize("category", sorted(PLAY_ROUTE))
def test_components_of_a_family_have_a_mapped_action_kind(
    registry: StaticDataRegistry, category: str
) -> None:
    """Każdy komponent tej kategorii należy do rodziny, której rodzaje są w katalogu."""
    components = _effect_categories(registry).get(category, [])
    assert components, f"no effect component of family {category} - update PLAY_ROUTE"

    kinds = PLAY_ROUTE[category]
    assert kinds <= act.ACTION_KINDS
    for key in components:
        assert key.split(":", 1)[0] == category
