"""Contract guard for the Activity feed (T-0810).

Every ``action`` the backend can emit lives in ``ACTIVITY_ACTIONS`` (``core/activity.py``),
and every one of them must have its own ``case`` in ``headlineFor``
(``describeActivity.tsx``). The frontend's ``default:`` branch prettifies the raw key, so an
unlisted action would reach players as "Tactical produce" instead of a real sentence.

Both sides are read from source: the backend is AST-walked for action positions (the
``action=`` keyword of ``Activity(...)`` and the action slot of the ``_parse_*`` helpers),
the frontend is sliced to the ``headlineFor`` switch so other switches' cases never count.
Unclassifiable action positions fail loudly instead of being skipped.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

from src.core.activity import ACTIVITY_ACTIONS

ROOT = Path(__file__).resolve().parents[1]
_ACTIVITY = ROOT / "src" / "core" / "activity.py"
_DESCRIBE = (
    ROOT
    / "frontend"
    / "src"
    / "domains"
    / "game-shell"
    / "components"
    / "ActivityPanel"
    / "describeActivity.tsx"
)

# Retired actions: listed in ``ACTIVITY_ACTIONS`` (and with a headline case) but no longer
# emitted by ``core/activity.py``. They stay listed because older saves hold such entries and
# must still render as they are (``tests/test_reaction_prefs.py`` stores a ``reactions.quick``
# entry); emitting one again, or dropping one from ``ACTIVITY_ACTIONS``, fails the guard.
_RETIRED_ACTIONS: frozenset[str] = frozenset({"reactions.quick", "reactions.window"})

# Explicit allow-list of recognised action positions the walk cannot classify, keyed by
# ``(line, source expression)`` with a one-line reason. Empty today: every position resolves
# to literals/families/locals or is the checked ``_parse`` tuple pass-through.
_UNRESOLVED_ALLOWLIST: dict[tuple[int, str], str] = {}

# The two dynamic families are module-level `dict[str, ActivityAction]` literals; `_resolve`
# reads their values from the source AST instead of importing private names.
_CASE_RE = re.compile(r'^\s*case\s+"([^"]+)":', re.MULTILINE)

_FunctionNode = ast.FunctionDef | ast.AsyncFunctionDef


def _module_dict_env(tree: ast.Module) -> dict[str, set[str]]:
    """Top-level name -> string values of its dict literal (action-family lookups)."""
    env: dict[str, set[str]] = {}
    for node in tree.body:
        targets: list[str]
        value: ast.expr | None
        if isinstance(node, ast.Assign):
            targets = [t.id for t in node.targets if isinstance(t, ast.Name)]
            value = node.value
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            targets = [node.target.id]
            value = node.value
        else:
            continue
        if not isinstance(value, ast.Dict) or not value.values:
            continue
        values: set[str] = set()
        ok = True
        for item in value.values:
            if isinstance(item, ast.Constant) and isinstance(item.value, str):
                values.add(item.value)
            else:
                ok = False
                break
        if ok:
            for target in targets:
                env[target] = values
    return env


def _resolve(
    expr: ast.expr, env: dict[str, set[str]], module_env: dict[str, set[str]]
) -> set[str] | None:
    """String values an action expression can evaluate to, or None when not classifiable."""
    if isinstance(expr, ast.Constant) and isinstance(expr.value, str):
        return {expr.value}
    if isinstance(expr, ast.IfExp):
        body = _resolve(expr.body, env, module_env)
        orelse = _resolve(expr.orelse, env, module_env)
        if body is None or orelse is None:
            return None
        return body | orelse
    if isinstance(expr, ast.Name):
        values = env.get(expr.id)
        return set(values) if values else None
    if isinstance(expr, ast.Subscript) and isinstance(expr.value, ast.Name):
        values = module_env.get(expr.value.id)
        return set(values) if values else None
    return None


def _own_nodes(func: _FunctionNode) -> list[ast.AST]:
    """Nodes inside ``func`` in source order, excluding nested functions/lambdas/classes."""
    nodes: list[ast.AST] = []

    def visit(node: ast.AST) -> None:
        nodes.append(node)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)):
            return
        for child in ast.iter_child_nodes(node):
            visit(child)

    for stmt in func.body:
        visit(stmt)
    return nodes


def _local_env(
    nodes: list[ast.AST], module_env: dict[str, set[str]]
) -> tuple[dict[str, set[str]], set[str]]:
    """Local name -> string values, plus names assigned something unclassifiable."""
    env: dict[str, set[str]] = {}
    blocked: set[str] = set()
    for node in nodes:
        if isinstance(node, ast.Assign):
            names = [target.id for target in node.targets if isinstance(target, ast.Name)]
            values = _resolve(node.value, env, module_env)
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            if node.value is None:
                continue
            names = [node.target.id]
            values = _resolve(node.value, env, module_env)
        else:
            continue
        if values is None:
            for name in names:
                blocked.add(name)
                env.pop(name, None)
        else:
            for name in names:
                if name not in blocked:
                    env.setdefault(name, set()).update(values)
    return env, blocked


def _returns_parsed(func: _FunctionNode) -> bool:
    returns = func.returns
    return returns is not None and any(
        isinstance(node, ast.Name) and node.id == "_Parsed"
        for node in ast.walk(returns)
    )


def _passthrough_names(nodes: list[ast.AST]) -> set[str]:
    """Names bound to the action slot by unpacking a local assigned from ``_parse(...)``."""
    parsed_sources = {
        target.id
        for node in nodes
        if isinstance(node, ast.Assign)
        and isinstance(node.value, ast.Call)
        and isinstance(node.value.func, ast.Name)
        and node.value.func.id == "_parse"
        for target in node.targets
        if isinstance(target, ast.Name)
    }
    names: set[str] = set()
    for node in nodes:
        if (
            isinstance(node, ast.Assign)
            and isinstance(node.value, ast.Name)
            and node.value.id in parsed_sources
        ):
            for target in node.targets:
                if isinstance(target, ast.Tuple) and len(target.elts) > 1:
                    second = target.elts[1]
                    if isinstance(second, ast.Name):
                        names.add(second.id)
    return names


def _is_none_literal(expr: ast.expr) -> bool:
    return isinstance(expr, ast.Constant) and expr.value is None


def _scan_activity(source: str) -> tuple[set[str], set[tuple[int, str]]]:
    """Every action value source emits, plus every action position that cannot be resolved."""
    tree = ast.parse(source)
    module_env = _module_dict_env(tree)
    functions = [
        node
        for node in ast.walk(tree)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    ]
    own_nodes = {id(func): _own_nodes(func) for func in functions}
    emitted: set[str] = set()
    unresolved: set[tuple[int, str]] = set()

    # Phase 1: action slot (index 1) of every ``_Parsed`` tuple return.
    parsed_actions: set[str] = set()
    for func in functions:
        if not _returns_parsed(func):
            continue
        env, blocked = _local_env(own_nodes[id(func)], module_env)
        for node in own_nodes[id(func)]:
            if not isinstance(node, ast.Return):
                continue
            value = node.value
            if value is None or _is_none_literal(value):
                continue
            if func.name == "_parse" and isinstance(value, ast.Name):
                continue  # the dispatcher returns one helper's already-walked tuple
            if isinstance(value, ast.Tuple) and len(value.elts) > 1:
                action_expr = value.elts[1]
                values = _resolve(action_expr, env, module_env)
            else:
                action_expr = value
                values = None
            if values is None:
                unresolved.add((action_expr.lineno, ast.unparse(action_expr)))
            else:
                parsed_actions |= values
    emitted |= parsed_actions

    # Phase 2: ``action=`` keywords of every ``Activity(...)`` call inside a function scope.
    all_calls = {
        id(node): node
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "Activity"
    }
    visited_calls: set[int] = set()
    for func in functions:
        nodes = own_nodes[id(func)]
        env, blocked = _local_env(nodes, module_env)
        passthrough = _passthrough_names(nodes)
        for node in nodes:
            if id(node) not in all_calls:
                continue
            visited_calls.add(id(node))
            assert isinstance(node, ast.Call)
            for keyword in node.keywords:
                if keyword.arg != "action":
                    continue
                action_expr = keyword.value
                values = _resolve(action_expr, env, module_env)
                if (
                    values is None
                    and isinstance(action_expr, ast.Name)
                    and action_expr.id in passthrough
                    and action_expr.id not in blocked
                ):
                    values = set(parsed_actions)
                if values is None:
                    unresolved.add((action_expr.lineno, ast.unparse(action_expr)))
                else:
                    emitted |= values
    for call_id, call in all_calls.items():
        if call_id not in visited_calls:
            unresolved.add((call.lineno, "Activity(...) outside a walked function scope"))
    return emitted, unresolved


def _headline_switch(source: str) -> str:
    """Body of ``headlineFor``'s ``switch (a.action)``, found by brace-matching."""
    start = source.index("function headlineFor(")
    marker = "switch (a.action) {"
    open_at = source.index(marker, start)
    i = open_at + len(marker)
    depth = 1
    while i < len(source) and depth:
        ch = source[i]
        if ch == "/" and i + 1 < len(source) and source[i + 1] == "/":
            newline = source.find("\n", i)
            i = len(source) if newline == -1 else newline
            continue
        if ch == "/" and i + 1 < len(source) and source[i + 1] == "*":
            end = source.find("*/", i + 2)
            i = len(source) if end == -1 else end + 2
            continue
        if ch in "\"'`":
            quote = ch
            i += 1
            while i < len(source):
                if source[i] == "\\":
                    i += 2
                    continue
                if source[i] == quote:
                    i += 1
                    break
                i += 1
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
        i += 1
    assert depth == 0, "unbalanced braces in headlineFor's switch (a.action)"
    return source[open_at + len(marker) : i - 1]


def _headline_cases(source: str) -> set[str]:
    """Case labels of ``headlineFor``'s ``switch (a.action)``, not of other switches."""
    return set(_CASE_RE.findall(_headline_switch(source)))


def test_activity_actions_match_what_the_module_emits() -> None:
    source = _ACTIVITY.read_text(encoding="utf-8")
    emitted, unresolved = _scan_activity(source)
    unexpected = sorted(
        f"line {line}: {expr}"
        for line, expr in unresolved
        if (line, expr) not in _UNRESOLVED_ALLOWLIST
    )
    assert unexpected == [], (
        "unclassified action position(s) in src/core/activity.py: "
        f"{unexpected}; write a literal/f-string family/local action or allow-list with a reason"
    )
    assert emitted, "the AST walk collected no actions - did the action shapes change?"
    listed = set(ACTIVITY_ACTIONS)
    assert _RETIRED_ACTIONS <= listed, (
        f"retired actions missing from ACTIVITY_ACTIONS: "
        f"{sorted(_RETIRED_ACTIONS - listed)} (old saves may still hold them)"
    )
    assert not (_RETIRED_ACTIONS & emitted), (
        f"retired action(s) emitted again: {sorted(_RETIRED_ACTIONS & emitted)}"
    )
    assert emitted == listed - _RETIRED_ACTIONS, (
        "ACTIVITY_ACTIONS drifted from src/core/activity.py: "
        f"emitted but not listed: {sorted(emitted - listed)}; "
        f"listed but not emitted: {sorted(listed - _RETIRED_ACTIONS - emitted)}"
    )


def test_every_activity_action_has_its_own_headline_case() -> None:
    cases = _headline_cases(_DESCRIBE.read_text(encoding="utf-8"))
    missing = sorted(set(ACTIVITY_ACTIONS) - cases)
    assert missing == [], (
        f"missing headline cases for actions {missing}: "
        "add a headline case in describeActivity.tsx"
    )
    stale = sorted(cases - set(ACTIVITY_ACTIONS))
    assert stale == [], f"stale headline cases not in ACTIVITY_ACTIONS: {stale}"
