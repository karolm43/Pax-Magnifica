"""PAX games show the card's own text, never the mod it comes from (T-0249).

A player in a PAX game must not read "Absol", "Black Spectrum", "BSP", "ABS" or "Sigma"
in an error, an Activity line or an offer label: the card keeps its official name and
the only marker is the PAX badge. Comments, docstrings and the lowercase data ``source``
ids may still name the mod; only strings a player can read may not.

The guard walks the AST, so comments are out of reach and docstrings are excluded
explicitly; every other string literal in ``src/core`` and ``src/api`` is scanned.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

from src.core import variants
from src.core.components import ComponentCategory
from src.core.registry import StaticDataRegistry

ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIRS = (ROOT / "src" / "core", ROOT / "src" / "api")

# The display names of the mods behind PAX 1.0. Case-sensitive and word-bounded, so the
# lowercase ``source`` ids (``absol``, ``black_spectrum``, ``sigma``) never match.
MOD_NAME = re.compile(r"\b(Absol|Black Spectrum|BSP|ABS|Sigma)\b")

_DOCSTRING_OWNERS = (
    ast.Module,
    ast.ClassDef,
    ast.FunctionDef,
    ast.AsyncFunctionDef,
)


def _docstring_nodes(tree: ast.AST) -> set[int]:
    """Ids of the string constants that are docstrings (never player-facing)."""
    found: set[int] = set()
    for node in ast.walk(tree):
        if not isinstance(node, _DOCSTRING_OWNERS):
            continue
        body = getattr(node, "body", [])
        if (
            body
            and isinstance(body[0], ast.Expr)
            and isinstance(body[0].value, ast.Constant)
            and isinstance(body[0].value.value, str)
        ):
            found.add(id(body[0].value))
    return found


def _player_facing_strings(path: Path) -> list[tuple[int, str]]:
    """(line, literal) of every string literal in ``path`` that is not a docstring."""
    text = path.read_text(encoding="utf-8-sig")
    tree = ast.parse(text, filename=str(path))
    docstrings = _docstring_nodes(tree)
    return [
        (node.lineno, node.value)
        for node in ast.walk(tree)
        if isinstance(node, ast.Constant)
        and isinstance(node.value, str)
        and id(node) not in docstrings
    ]


def test_no_mod_name_in_a_player_facing_backend_string() -> None:
    leaks: list[str] = []
    for base in BACKEND_DIRS:
        for path in sorted(base.rglob("*.py")):
            for line, value in _player_facing_strings(path):
                if MOD_NAME.search(value):
                    leaks.append(f"{path.relative_to(ROOT)}:{line}: {value!r}")
    assert leaks == []


_NAME_FIELDS = ("name", "title", "tfName", "tfTitle", "abilityName")


def test_no_mod_name_in_a_pax_component_name() -> None:
    """The variant payload the UI renders names the card itself, not the mod it came from."""
    pax = StaticDataRegistry(content_set=variants.PAX)
    entries = variants.ui_payload(pax)["entries"]
    assert isinstance(entries, dict)
    leaks: list[str] = []
    for category, by_id in entries.items():
        for component_id, entry in by_id.items():
            for field in _NAME_FIELDS:
                value = entry.get(field)
                if isinstance(value, str) and MOD_NAME.search(value):
                    leaks.append(f"{category}:{component_id}.{field}: {value!r}")
    assert leaks == []


def test_every_pax_source_carries_the_pax_badge() -> None:
    manifest = variants.pax_manifest()
    assert manifest is not None
    assert set(manifest.badges) == set(manifest.sources())
    assert set(manifest.badges.values()) == {"PAX"}
    # The payload the UI receives for a PAX game advertises the same badges.
    pax = StaticDataRegistry(content_set=variants.PAX)
    assert set(variants.source_badges(pax).values()) == {"PAX"}


def test_pax_political_secret_keeps_the_official_name() -> None:
    pax = StaticDataRegistry(content_set=variants.PAX)
    note = pax.catalog.get(ComponentCategory.PROMISSORY_NOTE, "<color>_ps")
    assert note is not None
    assert note.name == "Political Secret"
    # Still the Absol errata (own effect), only the displayed name is the official one.
    assert pax.variant_replaced["promissory_notes:<color>_ps"] == "absol"
