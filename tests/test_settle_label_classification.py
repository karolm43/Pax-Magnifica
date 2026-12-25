"""Every literal history label in ``src/api`` is classified for rules settlement.

H3 (audit 2026-12-01): ``step_settle.settle_step`` switches the whole post-step rule set by label
PREFIX (``LIMITS_EXEMPT_LABELS``). A new route used to inherit whichever classification someone
remembered. This guard walks every literal label and makes the author decide:

- ``EXEMPT``  - the label matches a documented prefix of ``LIMITS_EXEMPT_LABELS`` (no limits,
  elimination, leader unlocks, reaction pause after the step);
- ``SETTLED`` - the label gets the full settlement.

A label in neither table (or one whose f-string prefix is too short to decide) fails the test.
Labels passed through a variable (``label=label``) are decided by the caller's own literal.

Walked calls: ``replace_state`` / ``start_new_save`` (label keyword), the shared router helpers
``commit_state`` / ``commit_map`` (third positional argument) and ``commit_many`` /
``replace_store_with`` (``(state, label)`` pairs of the committed step list).
"""

from __future__ import annotations

import ast
from collections.abc import Iterator
from pathlib import Path

from src.api.routers.tactical import MOVE_LABEL_PREFIX
from src.core.hold_rewind import REWIND_LABEL_PREFIX
from src.core.settle_labels import SEAT_COVERED_PREFIX, SEAT_RETURNED_PREFIX
from src.core.step_settle import LIMITS_EXEMPT_LABELS

API = Path(__file__).resolve().parents[1] / "src" / "api"
ENGINE = Path(__file__).resolve().parents[1] / "src" / "engine"
LABEL_BUILDERS = Path(__file__).resolve().parents[1] / "src" / "core" / "settle_labels.py"

# Literal label (or f-string prefix) -> reason it skips settlement.
EXEMPT: dict[str, str] = {
    # Board / God-Mode edits bypass validation on purpose (``LIMITS_EXEMPT_LABELS``).
    "cc:add:": "command token placed by hand",
    "cc:remove:": "command token removed by hand",
    "edit:": "unit edit by hand",
    "god-mode-patch": "God-Mode bypasses validation on purpose",
    "god-mode-patch:fracture:": "God-Mode edit of The Fracture",
    "move-units": "unit move by hand",
    "planet:": "planet units edited by hand",
    "space:": "space units edited by hand",
    # Clock bookkeeping never changes board state.
    "clock:configure": "clock bookkeeping",
    "clock:disable": "clock bookkeeping",
    "clock:pause": "clock bookkeeping",
    "clock:pause-restart": "clock bookkeeping on server start",
    "clock:resume": "clock bookkeeping",
    # Setup steps run before limits/leaders exist.
    "setup:": "game setup",
    "setup:home:": "setup step",
    "setup:secret:": "setup step",
    "setup:skip": "setup step",
}

# Literal label (or f-string prefix) -> full settlement applies.
SETTLED: set[str] = {
    # Shared tails and service-level bookkeeping.
    "action-card:held-release",
    "boost:expire",
    "determinize",  # bot determinization settles riders after a foreign offer (T-0780)
    "game:new",
    "reaction-pause:release",
    # Action cards / held-play window.
    "action-card:",
    "action-card:discard-excess:",
    "action-card:held-pass",
    "action-card:reveal",
    "reaction-pause:pass",  # public form of the pass/queued-play label (settle_labels)
    "reaction-wait",
    # Board edits that DO settle (units/CC slots changed through a legal core call).
    "capacity:",
    "captured:return-own:",
    "capture:",
    "fleet-pool:",
    "ground-ship-pool:",
    "station:convert:",
    "tactical:activate:",
    "tactical:produce:",
    MOVE_LABEL_PREFIX,
    # Agenda phase.
    "agenda:abstain:",
    "agenda:confirm",
    "agenda:continue",
    "agenda:decide:",
    "agenda:discard",
    "agenda:law-token:",
    "agenda:reveal",
    "agenda:rider:",
    "agenda:vote:",
    # Combat / invasion.
    "battle:afb",
    "battle:afb-extra-dice",
    "battle:assign:",
    "battle:assign:sustain:",
    "battle:close",
    "battle:relic-adjust:",
    "battle:relic-reroll:",
    "battle:retreat-",
    "battle:retreat:",
    "battle:roll",
    "battle:start:",
    "component-action:",
    "component-use:",
    "hold-rewind:",
    "invasion:begin",
    "invasion:bombard",
    "invasion:bombard-assign:",
    "invasion:commit",
    "invasion:custodians",
    "invasion:custodians-return",
    "invasion:declare:",
    "invasion:defense-assign:",
    "invasion:defense-fire:",
    "invasion:defense-pass:",
    "invasion:next",
    "invasion:skip",
    "space-cannon:assign:",
    "space-cannon:fire:",
    "space-cannon:pass:",
    # Turn / phase flow.
    "phase:next",
    "phase:skip",
    "round:next",
    SEAT_COVERED_PREFIX,  # a bot takes / gives back a seat (RULES 65.10): an ordinary step
    SEAT_RETURNED_PREFIX,
    "speaker:",
    "turn:end",
    "turn:end-blocked",
    "turn:next-player",
    "turn:pass",
    "turn:phase-step",
    "turn:skip-player",
    "window:close",
    "window:open:",
    # Player bookkeeping (God-Mode edits go through the label prefix above).
    "hand:",
    "planet-exhaust:",
    "tech-exhaust:",
    # Exploration / The Fracture / Thunder's Edge.
    "expedition:",
    "exploration:choose:",
    "exploration:draw:",
    "exploration:finish",
    "exploration:resolve:",
    "fracture:ingress:",
    "thunders-edge:place:",
    # Strategy cards.
    "strategy:pick:",
    "strategy:play:",
    "strategy:primary-step:",
    "strategy:queue:",
    "strategy:secondary:",
    "strategy:unqueue:",
    # Status phase / objectives.
    "objective:claim:",
    "status:finish-scoring",
    "status:redistribute:",
    "status:reveal",
    "status:score:",
    # Offers, deals, components and reaction settings.
    "boost:request:",
    "boost:withdraw:",
    "debt:give:",
    "debt:return:",
    "offer:accept:",
    "offer:decline:",
    "decks:move:",
    "epilogue:open",
    "epilogue:vote:",
    "frontier-card:",
    "leader:",
    "player:",
    "promissory:",
    "production:skip-grant",
    "reaction-pause:pass:",
    "promise:",
    "proposal:",
    "transaction:",
    "transaction-table:",
    "reaction-settings:auto-pass",
    "reaction-settings:boosts",
    "reaction-settings:prefs",
    "reaction-settings:watch",
    "relic:",
    "relic:forge:",
    "tactical:end",
    "tactical:set-step",
    "technology:ability:",
}

_NAMES = {
    "MOVE_LABEL_PREFIX": MOVE_LABEL_PREFIX,
    "hold_rewind.REWIND_LABEL_PREFIX": f"{REWIND_LABEL_PREFIX}:",
    "REWIND_LABEL_PREFIX": f"{REWIND_LABEL_PREFIX}:",
    "SEAT_COVERED_PREFIX": SEAT_COVERED_PREFIX,
    "SEAT_RETURNED_PREFIX": SEAT_RETURNED_PREFIX,
}

# Calls whose ``label`` keyword names a history step (single-snapshot commits).
_LABEL_CALLS = {"replace_state", "start_new_save"}
# Calls that commit a LIST of ``(state, label)`` steps in one transaction.
_STEP_CALLS = {"commit_many", "replace_store_with"}
# Shared router helpers: ``commit_state(ctx, state, label)`` / ``commit_map(...)``.
_POSITIONAL_LABEL_CALLS = {"commit_state", "commit_map"}
# Engine settlement calls: ``settle_step(state, registry, now, label, ...)`` and
# ``_settled(after, before, ctx, label)`` — label is the 4th positional argument.
_SETTLE_LABEL_CALLS = {"settle_step", "_settled"}


def _walk(scope: ast.AST, skip_nested: bool) -> Iterator[ast.AST]:
    stack = [scope]
    while stack:
        node = stack.pop()
        yield node
        for child in ast.iter_child_nodes(node):
            if (
                skip_nested
                and child is not scope
                and isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef))
            ):
                continue
            stack.append(child)


def _collect_labels(
    scope: ast.AST,
    path: Path,
    found: set[tuple[str, bool, str]],
    skip_nested: bool = False,
) -> None:
    # Attempt 9/fix 2: local ``label = ...`` assignments in THIS scope - every assigned
    # expression (all branches) is a candidate label for a variable use.
    assigned: dict[str, list[ast.expr]] = {}
    for node in _walk(scope, skip_nested):
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    assigned.setdefault(target.id, []).append(node.value)
    for node in _walk(scope, skip_nested):
        if not isinstance(node, ast.Call):
            continue
        name = getattr(node.func, "attr", "") or getattr(node.func, "id", "")
        if name in _POSITIONAL_LABEL_CALLS and len(node.args) >= 3:
            found.update(_classify(node.args[2], path, node.lineno, assigned))
            continue
        if name in _SETTLE_LABEL_CALLS and len(node.args) >= 4:
            found.update(_classify(node.args[3], path, node.lineno, assigned))
            continue
        if name in _STEP_CALLS:
            # ``commit_many([(state, label), ...])`` / ``replace_store_with(store, [...])``
            for arg in node.args:
                for label in _step_labels(arg):
                    found.update(_classify(label, path, node.lineno, assigned))
            continue
        if name not in _LABEL_CALLS:
            continue
        for kw in node.keywords:
            if kw.arg == "label":
                found.update(_classify(kw.value, path, node.lineno, assigned))


def _literal_labels() -> set[tuple[str, bool, str]]:
    """``{(text, is_prefix, where)}`` for every constant / f-string / known-name label."""
    found: set[tuple[str, bool, str]] = set()
    for path in sorted(API.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8-sig"))
        _collect_labels(tree, path, found, skip_nested=True)
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                _collect_labels(node, path, found)
    # T-0577: routers and the engine build shared labels through core/settle_labels.py
    # (the call sites now pass a helper call, not a literal). Walk its return expressions
    # with the same classifier; the engine's settle calls are scanned too.
    for path in sorted(ENGINE.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8-sig"))
        _collect_labels(tree, path, found, skip_nested=True)
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                _collect_labels(node, path, found)
    if LABEL_BUILDERS.is_file():
        tree = ast.parse(LABEL_BUILDERS.read_text(encoding="utf-8-sig"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Return) and node.value is not None:
                found |= _classify(node.value, LABEL_BUILDERS, node.lineno)
    return found


def _step_labels(arg: ast.expr) -> list[ast.expr]:
    """Label expressions of one ``(state, label)`` step list (literal or comprehension)."""
    if isinstance(arg, (ast.List, ast.Tuple)):
        items: list[ast.expr] = list(arg.elts)
    elif isinstance(arg, (ast.ListComp, ast.GeneratorExp)):
        items = [arg.elt]
    else:
        return []
    return [
        item.elts[1]
        for item in items
        if isinstance(item, ast.Tuple) and len(item.elts) == 2
    ]


def _classify(
    value: ast.expr,
    path: Path,
    lineno: int,
    assigned: dict[str, list[ast.expr]] | None = None,
    _seen: frozenset[str] = frozenset(),
) -> set[tuple[str, bool, str]]:
    """``{(text, is_prefix, where)}`` for the literal label(s) in one expression.

    Conditional labels (``label = pass_label if queued else play_label``, T-0353 attempt 2)
    contribute EVERY branch - each branch is a real commit label that must be classified;
    a plain variable is decided by its caller's literal (walked too). For a concatenation
    only the left head matters (suffix constants like ``":held"`` are not labels)."""
    where = f"{path.name}:{lineno}"
    if isinstance(value, ast.Constant) and isinstance(value.value, str):
        return {(value.value, False, where)}
    if isinstance(value, ast.JoinedStr):
        head = value.values[0] if value.values else None
        if isinstance(head, ast.Constant):
            return {(str(head.value), True, where)}
        if isinstance(head, ast.FormattedValue):
            text = _NAMES.get(ast.unparse(head.value), f"<{ast.unparse(head.value)}>")
            return {(text, True, where)}
        return set()
    if isinstance(value, ast.IfExp):
        return _classify(value.body, path, lineno, assigned, _seen) | _classify(
            value.orelse, path, lineno, assigned, _seen
        )
    if isinstance(value, ast.BinOp):
        # Attempt 8/nit: a concatenation's head is a PREFIX even when it is a plain
        # constant (``"action-card:" + card_id``); walk the right side too, but plain
        # suffix constants (``":held"``) are fragments, not labels - only its
        # prefix-classified pieces count.
        left = {
            (text, True, where)
            for text, _is_prefix, where in _classify(value.left, path, lineno, assigned, _seen)
        }
        right = {
            item
            for item in _classify(value.right, path, lineno, assigned, _seen)
            if item[1]
        }
        return left | right
    named = _NAMES.get(ast.unparse(value))
    if named is not None:
        return {(named, False, where)}
    # Attempt 9/fix 2: a local variable (``label=label``) resolves through its assignments
    # in the same file - every assigned expression contributes its labels.
    if (
        assigned is not None
        and isinstance(value, ast.Name)
        and value.id in assigned
        and value.id not in _seen
    ):
        out: set[tuple[str, bool, str]] = set()
        for expr in assigned[value.id]:
            out |= _classify(expr, path, lineno, assigned, _seen | {value.id})
        return out
    return set()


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


def test_variable_label_resolves_through_local_assignments() -> None:
    """Attempt 9/fix 2: a ``label=label`` variable resolves through its assignments in the
    same scope (all branches), so JoinedStr heads in hold.py are classified as prefixes."""
    expr = ast.parse("label", mode="eval").body
    assigned = {
        "label": [
            ast.parse('f"reaction-pause:pass:{pid}"', mode="eval").body,
            ast.parse('f"{hold_rewind.REWIND_LABEL_PREFIX}:{card}"', mode="eval").body,
        ]
    }
    out = _classify(expr, Path("hold.py"), 3, assigned)
    assert ("reaction-pause:pass:", True, "hold.py:3") in out
    assert ("hold-rewind:", True, "hold.py:3") in out


def test_binop_head_is_a_prefix_not_a_plain_label() -> None:
    """Attempt 8/nit: ``"prefix" + suffix`` classifies the head as a prefix, and a plain
    suffix constant is not walked as a label of its own."""
    expr = ast.parse('"action-card:" + (":held" if held else "")', mode="eval").body
    assert _classify(expr, Path("x.py"), 7) == {("action-card:", True, "x.py:7")}


def test_classification_tables_do_not_overlap_or_rot() -> None:
    assert not (set(EXEMPT) & SETTLED)
    seen = {text for text, _, _ in _literal_labels()}
    for label in (*EXEMPT, *SETTLED):
        assert label in seen, f"{label!r} no longer appears as a replace_state label - drop it"
    for label in EXEMPT:
        assert label.startswith(LIMITS_EXEMPT_LABELS), f"{label!r} is not exempt in step_settle"
    for label in SETTLED:
        assert not label.startswith(LIMITS_EXEMPT_LABELS), f"{label!r} is exempt in step_settle"
