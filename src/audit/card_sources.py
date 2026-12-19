"""Audit helper: non-official action-card aliases must not leak outside ``assets/``.

The game uses only officially enabled content (see ``assets/enabled_sources.json``)
or PAX. Action-card entries that exist solely in disabled homebrew decks are kept
in ``assets/`` but are not part of any game the player can start, so no code, test
or script may reference them by alias. This module derives that disabled-only set
from the data itself and scans the tree for exact-match occurrences.

Allowlist rule: an ordinary vocabulary word that happens to collide with a
disabled-only alias is allowed once, by alias, in :data:`VOCABULARY` (with a
reason); a card-like id is allowed only per file, in :data:`ALLOWED`, also with
a reason. Never add a per-file entry for a vocabulary word.

Known gaps (accepted; documented by the 2026-12-11 review, T-0351 - do not
redesign without a ticket):

- The frontend scan (:data:`_TS_STRING_RE`) only matches quoted literals
  (``'...'``, ``"..."`` and backtick strings). An unquoted TypeScript object key
  equal to a disabled-only alias (e.g. ``{ some_disabled_alias: ... }``) is
  therefore missed.
- :data:`VOCABULARY` skips the words ``invasion`` and ``reinforcements``
  everywhere (they are ordinary game vocabulary that collides with
  disabled-only aliases). A genuine action-card reference using one of those
  exact aliases would likewise be missed - the false-positive cost of flagging
  every vocabulary use is accepted instead.
"""

from __future__ import annotations

import ast
import re
from bisect import bisect_right
from collections.abc import Mapping
from functools import cache
from pathlib import Path
from typing import NamedTuple

from src.core import variants
from src.core.component_loader import iter_entries_with_origin
from src.core.components import CATEGORY_SPECS, ComponentCategory
from src.core.registry import StaticDataRegistry

EXCLUDED_FILES: tuple[str, ...] = ()

# This module and its guard test necessarily name disabled aliases (the allowlist
# below, the planted-leak fixtures), so the scan skips both files.
_SELF_FILES: frozenset[str] = frozenset(
    {"src/audit/card_sources.py", "tests/test_card_source_guard.py"}
)

_PYTHON_ROOTS: tuple[str, ...] = ("src", "tests", "scripts")
_FRONTEND_ROOTS: tuple[str, ...] = ("frontend/src", "frontend/e2e")
_FRONTEND_SUFFIXES: frozenset[str] = frozenset({".ts", ".tsx", ".mjs"})
_SKIP_DIR_NAMES: frozenset[str] = frozenset({"node_modules", "__pycache__"})

# A single/double/backtick quoted literal (backtick literals may span lines).
_TS_STRING_RE = re.compile(r"""'(?:[^'\\\n]|\\.)*'|"(?:[^"\\\n]|\\.)*"|`(?:[^`\\]|\\.)*`""")


class Leak(NamedTuple):
    """One disabled-only alias occurrence: POSIX path, 1-based line, alias."""

    path: str
    line: int
    alias: str


# Ordinary game/UI vocabulary that happens to be the alias of a disabled-only
# action card. Allowed once, by alias, everywhere: ``find_leaks`` skips these
# words. A word belongs here only if it is plain vocabulary (no digit, no deck
# suffix) -- a card-like id must stay a per-file :data:`ALLOWED` special case.
VOCABULARY: dict[str, str] = {
    "audit": "'audit' directory / sweep vocabulary, not an action-card reference",
    "breakthrough": "breakthrough component-kind vocabulary, not an action-card reference",
    "cache": "Schemathesis config key / API cache vocabulary, not an action-card reference",
    "invasion": "invasion step/event vocabulary, not an action-card reference",
    "reinforcements": "reinforcements token-origin vocabulary, not an action-card reference",
}

# (POSIX path, alias) -> reason, for occurrences that match a disabled-only alias
# but are not action-card references (same string, different domain) and are not
# generic vocabulary above: chronicle keys, absence assertions, frontend data
# mirror ids (faction / planet / ability) and a JSDoc word. A card-like id is
# allowed only here, per file, with a reason.
ALLOWED: dict[tuple[str, str], str] = {
    (
        "frontend/src/entities/data/dsCodex.ts",
        "contagion",
    ): "DS ability id in the read-only frontend data mirror, not an action-card reference",
    (
        "frontend/src/entities/lore/dsCardLore.ts",
        "contagion",
    ): "DS ability id in the DS lore map, not an action-card reference",
    (
        "frontend/src/entities/data/systems.ts",
        "syndicate",
    ): "faction id in frontend data mirrors, not an action-card reference",
    (
        "frontend/src/entities/geometry/tilePositioning.ts",
        "pivot",
    ): "word in a JSDoc comment, not an action-card reference",
    (
        "frontend/src/entities/lore/cardLore.ts",
        "war_machinell",
    ): "absence assertion / lore-mirror key, not a hand or deck reference",
    ("src/core/chronicle.py", "betrayal"): "chronicle key, not an action-card reference",
    (
        "src/core/chronicle_feats.py",
        "tactical_retreat",
    ): "chronicle feat key, not an action-card reference",
    ("tests/test_chronicle.py", "betrayal"): "chronicle key, not an action-card reference",
    (
        "tests/test_chronicle_feats.py",
        "tactical_retreat",
    ): "chronicle feat key, not an action-card reference",
    (
        "tests/test_components_real_data.py",
        "unchart_space",
    ): "test asserts this alias is absent from the catalog",
    (
        "tests/test_components_real_data.py",
        "war_machinell",
    ): "absence assertion / lore-mirror key, not a hand or deck reference",
    (
        "tests/test_variants.py",
        "bsp_special_session",
    ): "absence assertion, not a hand or deck reference",
}


@cache
def legal_ids() -> frozenset[str]:
    """Every component id reachable in an official or a PAX game, all categories."""
    ids: set[str] = set()
    for registry in (
        StaticDataRegistry(),
        StaticDataRegistry(content_set=variants.PAX),
    ):
        for category in ComponentCategory:
            ids.update(registry.catalog.all(category))
        # PAX asset ids (e.g. the ``bsp_*`` action cards) are selected by the variant
        # plan and overlaid onto official ids in the catalog; the asset id itself is
        # still a legal reference (manifest, variant tests, lore mirrors).
        for selected in registry.variant_plan.selected.values():
            ids.update(selected)
        for deck_cards in registry.variant_plan.deck_cards.values():
            ids.update(deck_cards)
        for key in (*registry.variant_replaced, *registry.variant_entries):
            ids.add(key.partition(":")[2])
        legacy_tables: tuple[Mapping[str, object], ...] = (
            registry.factions,
            registry.planets,
            registry.systems,
            registry.units,
            registry.strategy_cards,
            registry.leaders,
            registry.abilities,
            registry.technologies,
            registry.breakthroughs,
        )
        for table in legacy_tables:
            ids.update(table)
    return frozenset(ids)


@cache
def disabled_only_action_card_ids() -> frozenset[str]:
    """Action-card aliases from ``assets/`` that no official or PAX game contains."""
    spec = CATEGORY_SPECS[ComponentCategory.ACTION_CARD]
    aliases: set[str] = set()
    for _origin, entry in iter_entries_with_origin(spec.directory):
        alias = entry.get(spec.id_field)
        if isinstance(alias, str) and alias:
            aliases.add(alias)
    return frozenset(aliases - legal_ids())


def _is_skipped(rel: str) -> bool:
    if rel in EXCLUDED_FILES or rel in _SELF_FILES:
        return True
    parts = rel.split("/")
    if parts[0] == "assets" or rel.startswith("frontend/trailer/"):
        return True
    return any(part in _SKIP_DIR_NAMES for part in parts)


def _relative(root: Path, path: Path) -> str:
    return path.relative_to(root).as_posix()


def _python_candidates(root: Path) -> list[Path]:
    found = False
    paths: list[Path] = []
    for sub in _PYTHON_ROOTS:
        base = root / sub
        if base.is_dir():
            found = True
            paths.extend(base.rglob("*.py"))
    if not found:
        paths.extend(root.rglob("*.py"))
    return sorted(paths)


def _frontend_candidates(root: Path) -> list[Path]:
    found = False
    paths: list[Path] = []
    for sub in _FRONTEND_ROOTS:
        base = root / sub
        if base.is_dir():
            found = True
            paths.extend(path for path in base.rglob("*") if path.suffix in _FRONTEND_SUFFIXES)
    if not found:
        paths.extend(
            path for path in root.rglob("*") if path.is_file() and path.suffix in _FRONTEND_SUFFIXES
        )
    return sorted(paths)


def _python_leaks(root: Path, path: Path, disabled: frozenset[str]) -> list[Leak]:
    rel = _relative(root, path)
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=rel)
    except (OSError, SyntaxError, UnicodeDecodeError):
        return []
    return [
        Leak(rel, node.lineno, node.value)
        for node in ast.walk(tree)
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and node.value in disabled
    ]


def _frontend_leaks(root: Path, path: Path, disabled: frozenset[str]) -> list[Leak]:
    rel = _relative(root, path)
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return []
    newline_at = [index for index, char in enumerate(text) if char == "\n"]
    leaks: list[Leak] = []
    for match in _TS_STRING_RE.finditer(text):
        literal = match.group()
        value = literal[1:-1]
        if "${" in value or value not in disabled:
            continue
        line = bisect_right(newline_at, match.start()) + 1
        leaks.append(Leak(rel, line, value))
    return leaks


def find_leaks(root: Path) -> list[Leak]:
    """Find disabled-only action-card aliases used outside ``assets/`` under ``root``.

    Python files under ``src/``, ``tests/`` and ``scripts/`` are checked by AST
    string constants; ``.ts``/``.tsx``/``.mjs`` files under ``frontend/src/`` and
    ``frontend/e2e/`` by quoted string literals (JSX attributes included). The
    frontend mirror in :data:`EXCLUDED_FILES`, ``frontend/trailer/**``,
    ``node_modules``, ``assets/`` and this module with its guard test are skipped.
    Generic vocabulary in :data:`VOCABULARY` is skipped by alias everywhere.
    """
    disabled = disabled_only_action_card_ids() - VOCABULARY.keys()
    leaks: list[Leak] = []
    for path in _python_candidates(root):
        if not _is_skipped(_relative(root, path)):
            leaks.extend(_python_leaks(root, path, disabled))
    for path in _frontend_candidates(root):
        if not _is_skipped(_relative(root, path)):
            leaks.extend(_frontend_leaks(root, path, disabled))
    return sorted(leaks)
