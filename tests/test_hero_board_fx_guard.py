"""Guard (RULES.md 64.4): every hero the engine implements has a board effect in the frontend.

The table in ``heroBoardFx.test.ts`` is written by hand, so a new hero (e.g. Xxekir Grom) could
pass without a recipe in ``HERO_BOARD_FX`` - the player would see the scene with no board
reaction. Leaders the hook registry marks as replaced by errata (``declare_superseded``, e.g. the
Codex 4 previews) are not played, so they need no recipe.
"""

from __future__ import annotations

import re
from pathlib import Path

from src.core import rules_hooks
from src.core.registry import StaticDataRegistry

_FX = Path("frontend/src/domains/game-shell/components/KeyMoments/heroBoardFx.ts")


def _hero_ids(keys: set[str] | frozenset[str], registry: StaticDataRegistry) -> set[str]:
    """Ids of the leaders in `keys` whose registry entry is a hero."""
    return {
        key.removeprefix("leaders:")
        for key in keys
        if key.startswith("leaders:")
        and getattr(registry.leaders.get(key.removeprefix("leaders:")), "type", None) == "hero"
    }


def _engine_heroes() -> set[str]:
    """Heroes the engine implements, minus the versions `declare_superseded` replaced."""
    registry = StaticDataRegistry()
    rules_hooks.bind_registry(registry)
    implemented = rules_hooks.covered_components() - rules_hooks.superseded_components()
    return _hero_ids(implemented, registry)


def _recipes(source: str) -> set[str]:
    """Keys of the recipes in `heroBoardFx.ts` (one line or spread over several)."""
    return set(re.findall(r'^\s*"?([a-z0-9-]+)"?: \{(?: |$)', source, flags=re.MULTILINE))


def _missing_heroes(heroes: set[str], source: str) -> list[str]:
    return sorted(heroes - _recipes(source))


def test_kazdy_bohater_silnika_ma_efekt_na_planszy() -> None:
    heroes = _engine_heroes()
    assert heroes, "brak bohaterów w silniku - zmienił się rejestr efektów?"
    source = _FX.read_text(encoding="utf-8")
    assert _missing_heroes(heroes, source) == []


def test_zastepiony_bohater_nie_wymaga_przepisu() -> None:
    """A leader replaced by errata is not in play: the guard must not demand a board recipe."""
    registry = StaticDataRegistry()
    rules_hooks.bind_registry(registry)
    superseded_heroes = _hero_ids(rules_hooks.superseded_components(), registry)
    assert superseded_heroes, "brak zastąpionego bohatera - zmieniły się deklaracje rejestru?"
    assert superseded_heroes.isdisjoint(_engine_heroes())


def test_zwykly_bohater_nadal_wymaga_przepisu() -> None:
    """Dropping the recipes must still report every hero the engine keeps in play."""
    heroes = _engine_heroes()
    assert heroes, "brak bohaterów w silniku - zmienił się rejestr efektów?"
    assert _missing_heroes(heroes, "") == sorted(heroes)
