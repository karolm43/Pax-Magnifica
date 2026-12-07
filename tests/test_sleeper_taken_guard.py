"""Parity guard (RULES.md 64.5, T-0172): the Sleeper Cell note marker has ONE value.

The engine writes `marker="sleeper_taken"` on the ships Sleeper Cell takes (`_place_sleepers`,
`core/hooks/factions/mentak.py`) and the frontend routes exactly that value to the battle-only
weld (`KeyMoments/keyMoments.ts`). Neither side can import the other, so the two constants are
kept honest here: a rename on one side that misses the other would silently stop the weld (or,
worse, replay a hero scene for a note nobody recognises).
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

from src.core.hooks.factions import mentak

_TS = Path("frontend/src/domains/game-shell/components/KeyMoments/keyMoments.ts")
_PY = Path("src/core/hooks/factions/mentak.py")
_TS_CONSTANT = re.compile(r'^export const SLEEPER_TAKEN = "([^"]*)";$', flags=re.MULTILINE)


def _ts_values(source: str) -> list[str]:
    return _TS_CONSTANT.findall(source)


def _note_marker_keywords(source: str) -> list[str | None]:
    """The `marker=` argument of every `ability_notes.note(...)` call inside `_place_sleepers`."""
    tree = ast.parse(source)
    found: list[str | None] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.FunctionDef) or node.name != "_place_sleepers":
            continue
        for call in ast.walk(node):
            if (
                isinstance(call, ast.Call)
                and isinstance(call.func, ast.Attribute)
                and call.func.attr == "note"
            ):
                marker = next((kw for kw in call.keywords if kw.arg == "marker"), None)
                if marker is None:
                    found.append(None)
                elif isinstance(marker.value, ast.Name):
                    found.append(marker.value.id)
                else:
                    found.append("<non-name>")
    return found


def test_the_frontend_and_the_engine_agree_on_the_marker() -> None:
    values = _ts_values(_TS.read_text(encoding="utf-8"))
    assert len(values) == 1, f"expected one SLEEPER_TAKEN constant in keyMoments.ts, got {values}"
    assert values[0] == mentak.SLEEPER_TAKEN


def test_the_engine_marks_its_placement_note_with_that_constant() -> None:
    """The batch note (and only a note it writes) carries the marker the frontend routes on."""
    markers = _note_marker_keywords(_PY.read_text(encoding="utf-8"))
    assert markers == ["SLEEPER_TAKEN"], markers


def test_the_frontend_routes_on_the_constant_not_a_literal() -> None:
    source = _TS.read_text(encoding="utf-8")
    # Used in the routing condition, not only defined.
    assert source.count("SLEEPER_TAKEN") >= 2
