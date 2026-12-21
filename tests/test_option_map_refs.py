"""Guard (T-0862): an option whose value starts with a planet-carrying literal prefix
(``"planet:<id>"``, ``"mech:<planet>"``) must carry ``ref=("planet", ...)`` on the same
option call, or the frontend classifier cannot see the planet target and renders a tile
list of planets instead of a map pick.

Planet intent is read from the literal prefix, never from a variable name. There is no
allow-list: if a site ever proves exempt (it reaches the map another way), add the
exemption here with a reason in the same change that introduces it.

Scans ``src/core/hooks/**`` with the AST (no execution).
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
HOOKS = REPO / "src" / "core" / "hooks"

# Literal value prefixes that carry a planet id after the colon. Extend this set (with
# the ref at the new site) when a new planet-carrying value format appears.
PLANET_PREFIXES = frozenset({"planet", "mech"})

_PREFIX_RE = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*):")


def _option_calls(tree: ast.AST) -> list[ast.Call]:
    calls: list[ast.Call] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call) or not node.args:
            continue
        fname = ""
        if isinstance(node.func, ast.Name):
            fname = node.func.id
        elif isinstance(node.func, ast.Attribute):
            fname = node.func.attr
        if fname in {"option", "_option"} and isinstance(node.args[0], ast.JoinedStr):
            calls.append(node)
    return calls


def _planet_prefix(node: ast.Call) -> str | None:
    """The literal ``"<word>:"`` prefix of the option value, if it is a planet prefix."""
    joined = node.args[0]
    assert isinstance(joined, ast.JoinedStr)
    if not joined.values or not isinstance(joined.values[0], ast.Constant):
        return None
    first = joined.values[0].value
    if not isinstance(first, str):
        return None
    match = _PREFIX_RE.match(first)
    if match is None or match.group(1) not in PLANET_PREFIXES:
        return None
    return match.group(1)


def _has_planet_ref(node: ast.Call) -> bool:
    """A ``ref=`` keyword with a real value (``ref=None`` does not count)."""
    for kw in node.keywords:
        if kw.arg != "ref":
            continue
        if isinstance(kw.value, ast.Constant) and kw.value.value is None:
            return False
        return True
    return False


def _violations_in(text: str, rel: str) -> list[str]:
    found: list[str] = []
    for node in _option_calls(ast.parse(text)):
        prefix = _planet_prefix(node)
        if prefix is None or _has_planet_ref(node):
            continue
        found.append(
            f"{rel}:{node.lineno}: option value prefix {prefix!r} carries a planet "
            f"but the option has no ref= (add ref=(\"planet\", <id>) so the pick is on the map)"
        )
    return found


def _violations() -> list[str]:
    found: list[str] = []
    for path in sorted(HOOKS.rglob("*.py")):
        rel = str(path.relative_to(REPO)).replace("\\", "/")
        found.extend(_violations_in(path.read_text(encoding="utf-8-sig"), rel))
    return found


def test_planet_prefixed_options_carry_a_planet_ref() -> None:
    violations = _violations()
    assert violations == [], "\n" + "\n".join(violations)


def test_guard_catches_a_synthetic_unrefd_planet_option() -> None:
    """Positive self-test: intent comes from the literal prefix, so a variable named
    anything but ``planet`` is still caught, and ``ref=None`` is not a ref."""
    bad = "option(f'planet:{target}', 'Place on target')\n"
    violations = _violations_in(bad, "synthetic.py")
    assert len(violations) == 1 and "synthetic.py:1" in violations[0]

    bad_ref_none = "option(f'mech:{zone}', 'Place mech', ref=None)\n"
    violations = _violations_in(bad_ref_none, "synthetic.py")
    assert len(violations) == 1 and "synthetic.py:1" in violations[0]

    good = "option(f'planet:{target}', 'Place', ref=('planet', target))\n"
    assert _violations_in(good, "synthetic.py") == []

    not_planet = "option(f'cc:{pool}', 'Pool')\n"
    assert _violations_in(not_planet, "synthetic.py") == []
