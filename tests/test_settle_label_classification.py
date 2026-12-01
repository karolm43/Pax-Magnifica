"""Every literal ``replace_state(label=...)`` in ``src/api`` is classified for rules settlement.

H3 (audit 2026-12-01): ``step_settle.settle_step`` switches the whole post-step rule set by label
PREFIX (``LIMITS_EXEMPT_LABELS``). A new route used to inherit whichever classification someone
remembered. This guard walks every literal label and makes the author decide:

- ``EXEMPT``  - the label matches a documented prefix of ``LIMITS_EXEMPT_LABELS`` (no limits,
  elimination, leader unlocks, reaction pause after the step);
- ``SETTLED`` - the label gets the full settlement.

A label in neither table (or one whose f-string prefix is too short to decide) fails the test.
Labels passed through a variable (``label=label``) are decided by the caller's own literal, which
is also walked when it is a ``replace_state`` / commit call in ``src/api``.
"""

from __future__ import annotations

import ast
from pathlib import Path

from src.api.routers.tactical import MOVE_LABEL_PREFIX
from src.core.reaction_prefs import PRESENCE_LABEL
from src.core.step_settle import LIMITS_EXEMPT_LABELS

API = Path(__file__).resolve().parents[1] / "src" / "api"

# Literal label (or f-string prefix) -> reason it skips settlement.
EXEMPT: dict[str, str] = {
    "clock:configure": "clock bookkeeping",
    "clock:disable": "clock bookkeeping",
    "clock:pause": "clock bookkeeping",
    "clock:pause-restart": "clock bookkeeping on server start",
    "clock:resume": "clock bookkeeping",
    "god-mode-patch": "God-Mode bypasses validation on purpose",
    "setup:": "game setup",
}

# Literal label (or f-string prefix) -> full settlement applies.
SETTLED: set[str] = {
    "action-card:held-release",
    "boost:expire",
    "capacity:",
    "captured:return-own:",
    "decks:move:",
    "fleet-pool:",
    "frontier-card:",
    "game:new",
    "ground-ship-pool:",
    "leader:",
    "player:",
    "production:skip-grant",
    "reaction-pause:release",
    "relic:",
    "relic:forge:",
    "station:convert:",
    "technology:ability:",
    MOVE_LABEL_PREFIX,
    PRESENCE_LABEL,
}

_NAMES = {"MOVE_LABEL_PREFIX": MOVE_LABEL_PREFIX, "reaction_prefs.PRESENCE_LABEL": PRESENCE_LABEL}


def _literal_labels() -> set[tuple[str, bool, str]]:
    """``{(text, is_prefix, where)}`` for every constant / f-string / known-name label."""
    found: set[tuple[str, bool, str]] = set()
    for path in sorted(API.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8-sig"))
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            if getattr(node.func, "attr", "") != "replace_state":
                continue
            for kw in node.keywords:
                if kw.arg != "label":
                    continue
                where = f"{path.name}:{node.lineno}"
                value = kw.value
                if isinstance(value, ast.Constant) and isinstance(value.value, str):
                    found.add((value.value, False, where))
                elif isinstance(value, ast.JoinedStr):
                    head = value.values[0]
                    if isinstance(head, ast.Constant):
                        found.add((str(head.value), True, where))
                    elif isinstance(head, ast.FormattedValue):
                        rest = ast.unparse(head.value)
                        found.add((_NAMES.get(rest, f"<{rest}>"), True, where))
                elif ast.unparse(value) in _NAMES:
                    found.add((_NAMES[ast.unparse(value)], False, where))
    return found


def test_every_literal_label_is_classified() -> None:
    problems: list[str] = []
    for text, is_prefix, where in sorted(_literal_labels()):
        exempt_by_core = text.startswith(LIMITS_EXEMPT_LABELS)
        ambiguous = any(e.startswith(text) for e in LIMITS_EXEMPT_LABELS)
        if is_prefix and not exempt_by_core and ambiguous:
            problems.append(f"{where}: f-string prefix {text!r} is too short to classify")
            continue
        if exempt_by_core and text not in EXEMPT:
            problems.append(f"{where}: {text!r} is exempt in step_settle but not in EXEMPT here")
        elif not exempt_by_core and text not in SETTLED:
            problems.append(f"{where}: {text!r} is not classified (add it to SETTLED or EXEMPT)")
    assert not problems, "\n".join(problems)


def test_classification_tables_do_not_overlap_or_rot() -> None:
    assert not (set(EXEMPT) & SETTLED)
    seen = {text for text, _, _ in _literal_labels()}
    for label in (*EXEMPT, *SETTLED):
        assert label in seen, f"{label!r} no longer appears as a replace_state label - drop it"
    for label in EXEMPT:
        assert label.startswith(LIMITS_EXEMPT_LABELS), f"{label!r} is not exempt in step_settle"
    for label in SETTLED:
        assert not label.startswith(LIMITS_EXEMPT_LABELS), f"{label!r} is exempt in step_settle"
