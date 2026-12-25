"""Guard for RULES.md 64.5: the faction signature table equals the `SIGNATURE_FX` registry.

A signature animation is two edits - a row in ``docs/rules/R64.md`` section 64.5 and an entry in
``frontend/src/domains/game-shell/components/KeyMoments/signatureFx.ts``. This test checks both
directions: a recipe without a row (invisible in the docs) and a row without a recipe (the player
sees nothing) both fail.
"""

from __future__ import annotations

import re
from pathlib import Path

_RULES = Path("docs/rules/R64.md")
_FX = Path("frontend/src/domains/game-shell/components/KeyMoments/signatureFx.ts")

# Component ids the engine can put in an `ability_used` note, written as `code` in the table.
_COMPONENT = re.compile(
    r"`((?:abilities|units|technologies|breakthroughs|promissory_notes|leaders|relics):[a-z0-9_-]+)`"
)
_ENTRY = re.compile(r'^\s*"([a-z_]+:[a-z0-9_-]+)":\s*\{', flags=re.MULTILINE)


def _rules_text() -> str:
    return _RULES.read_text(encoding="utf-8")


def _section() -> str:
    text = _rules_text()
    start = text.index("### 64.5")
    return text[start:]


def _documented() -> set[str]:
    return set(_COMPONENT.findall(_section()))


def _recipes() -> set[str]:
    source = _FX.read_text(encoding="utf-8")
    body = source[source.index("export const SIGNATURE_FX"):]
    return set(_ENTRY.findall(body))


def test_section_64_5_exists_with_the_table() -> None:
    assert "### 64.5" in _rules_text(), "RULES.md 64.5 is gone - the mechanism left the docs"
    assert "| Component id |" in _section(), "RULES.md 64.5 lost its recipe table"


def test_every_recipe_has_a_row() -> None:
    assert sorted(_recipes() - _documented()) == [], "recipe without a row in RULES.md 64.5"


def test_every_row_has_a_recipe() -> None:
    assert sorted(_documented() - _recipes()) == [], "row in 64.5 without a recipe"
