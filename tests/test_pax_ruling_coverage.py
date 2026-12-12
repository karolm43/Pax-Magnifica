"""Guard: every in-force ``docs/rules_pax`` point has a test or an explicit status (T-0209).

Like the tirules guard (``tests/test_ruling_coverage.py``), but for our own PAX corpus: every
point of class ``[A]``, ``[B]``, ``[C]`` or ``[U]`` must be cited by a test or listed with a
status, and every ``src`` token must resolve. ``[C?]`` points are not in force and are skipped.

Point ID: ``<file stem>/<heading slug>/<index>``, e.g. ``C_relics/dominus-orb/2``.

- the heading slug is the tirules one (``tests.rulings._slug``): trailing type parenthesis
  dropped, ASCII, so ``## Dominus Orb`` -> ``dominus-orb`` and ``## o Plots Within Plots`` ->
  ``o-plots-within-plots``;
- the index counts every point of the section in file order, ``[C?]`` included, so promoting a
  ``[C?]`` to ``[C]``/``[U]`` keeps its ID and inserting a point renumbers the ones after it
  (the guard then fails until their statuses follow - that is the point);
- only ``##`` starts a section. ``## Open questions`` and ``## Implementation gaps`` hold no
  points. A ``⚠️ ASSUMPTION`` bullet is an open question, not a point (``tests/rulings_status.json``
  has no entry for it); any other bullet without a class tag is a parse error.

A test cites points with ``@pax_ruling("<id>", ...)`` imported from this module::

    from tests.test_pax_ruling_coverage import pax_ruling

    @pax_ruling("C_relics/dominus-orb/2")
    def test_dominus_orb_move_bonus() -> None: ...

Every in-force point without a citation needs an entry in ``tests/pax_rulings_status.json``::

    "C_relics/dominus-orb/2": {"status": "todo", "reason": "no test yet"}

statuses: ``covered-by-flow`` (a flow scenario covers it, names the test), ``not-engine`` (the
corpus point has no engine path to prove), ``todo`` (no test yet). ``covered-by-flow`` must name
its ``test`` (``"module::function"``), which has to resolve. A ``todo`` entry for a point a test
already cites with ``@pax_ruling`` is stale and fails the guard (T-0417); ``covered-by-flow`` and
``not-engine`` entries are not affected by that check.

Every ``src`` token of an in-force point must resolve (``docs/rules_pax/README.md`` lists the
kinds): ``card <category>/<id>`` (an entry ``id``/``alias`` in ``assets/data/<category>/*.json``),
``tirules <file>#<heading>``, ``rules R<NN>.md §<section>``, ``ticket T-<nnnn>``,
``absol-faq <heading>`` (a heading of ``SOURCE_absol_faq.md``) and ``user <YYYY-MM-DD>``.
A tirules heading may drop the type parenthesis (``Inheritance Systems`` for ``Inheritance
Systems (Technology)``) and the ``o ``/``x `` half marker of ``F_firmament``; an ``absol-faq``
heading may be followed by a finer LRR paragraph reference (``5 Active System 5.2a``).
"""

from __future__ import annotations

import importlib
import json
import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from functools import cache
from pathlib import Path
from typing import Any, TypeVar

from tests.rulings import _slug

REPO = Path(__file__).resolve().parent.parent
PAX_DIR = REPO / "docs" / "rules_pax"
TIRULES_DIR = REPO / "docs" / "rules_tirules"
RULES_DIR = REPO / "docs" / "rules"
TICKETS_DIR = REPO / "docs" / "tickets"
ASSETS_DIR = REPO / "assets" / "data"
TESTS_DIR = Path(__file__).resolve().parent
STATUS_FILE = TESTS_DIR / "pax_rulings_status.json"

PAX_RULING_ATTR = "__pax_rulings__"
MARKER = "@pax_ruling("

IN_FORCE: frozenset[str] = frozenset({"A", "B", "C", "U"})
PROPOSED = "C?"
CLASSES: frozenset[str] = IN_FORCE | frozenset({PROPOSED})
SKIPPED_SECTIONS = frozenset({"open questions", "implementation gaps"})
STATUS_VALUES = frozenset({"covered-by-flow", "not-engine", "todo"})

_BULLET = re.compile(r"^- \[(?P<cls>[^\]]+)\] (?P<text>.+)$")
_SRC_LINE = re.compile(r"^\s*src:\s*(?P<src>.+)$")
_RULES_TOKEN = re.compile(r"^(R\d{2})\.md §(?P<section>[A-Za-z0-9.]+)$")
_USER_TOKEN = re.compile(r"^\d{4}-\d{2}-\d{2}$")

TestFn = TypeVar("TestFn", bound=Callable[..., object])


@dataclass(frozen=True)
class PaxPoint:
    id: str
    cls: str
    text: str
    src: str
    path: str
    line: int


def pax_ruling(*ids: str) -> Callable[[TestFn], TestFn]:
    """Marks a test: it checks these PAX ruling points (IDs as in the module docstring)."""

    def decorate(fn: TestFn) -> TestFn:
        existing = getattr(fn, PAX_RULING_ATTR, ())
        setattr(fn, PAX_RULING_ATTR, tuple(existing) + ids)
        return fn

    return decorate


# ======================================================================= the corpus


def pax_files() -> list[Path]:
    """Ruling corpus files (``C_``/``F_``/``R_``), without the README and the Absol transcript."""
    return sorted(
        path
        for path in PAX_DIR.glob("*.md")
        if re.match(r"[CFR]_", path.name) and path.name != "SOURCE_absol_faq.md"
    )


def parse_corpus() -> tuple[list[PaxPoint], list[str]]:
    """All points of the corpus plus a list of parse problems (empty when the corpus is clean)."""
    points: list[PaxPoint] = []
    problems: list[str] = []
    for path in pax_files():
        file_points, file_problems = _parse_file(path)
        points.extend(file_points)
        problems.extend(file_problems)
    return points, problems


def _parse_file(path: Path) -> tuple[list[PaxPoint], list[str]]:
    points: list[PaxPoint] = []
    problems: list[str] = []
    lines = path.read_text(encoding="utf-8").splitlines()
    section = ""
    heading = ""
    skip = False
    counters: dict[str, int] = {}
    seen: dict[str, int] = {}

    index = 0
    while index < len(lines):
        line = lines[index]
        if line.startswith("## "):
            heading = line[3:].strip()
            skip = heading.lower() in SKIPPED_SECTIONS
            slug = _slug(heading)
            seen[slug] = seen.get(slug, 0) + 1
            if seen[slug] > 1:
                slug = f"{slug}-{seen[slug]}"
            section = slug
            counters.setdefault(section, 0)
            index += 1
            continue

        match = _BULLET.match(line)
        if match is None:
            if line.strip().startswith("src:"):
                problems.append(f"{path.name}:{index + 1}: src line without a point")
                index += 1
            elif line.startswith("- "):
                if not skip and not line.startswith("- ⚠️"):
                    problems.append(
                        f"{path.name}:{index + 1}: bullet without a point class - {line[:70]}"
                    )
                index = _after_bullet(lines, index)
            else:
                index += 1
            continue

        line_no = index + 1
        cls = match.group("cls").strip()
        if not section:
            problems.append(f"{path.name}:{line_no}: point before the first ## heading")
        elif skip:
            problems.append(
                f"{path.name}:{line_no}: ruling point in the non-ruling section {heading!r}"
            )
        if cls not in CLASSES:
            problems.append(f"{path.name}:{line_no}: unknown point class [{cls}]")

        text_parts = [match.group("text").strip()]
        src = ""
        cursor = index + 1
        while cursor < len(lines):
            candidate = lines[cursor]
            src_match = _SRC_LINE.match(candidate)
            if src_match is not None:
                src = src_match.group("src").strip()
                cursor += 1
                break
            if (
                candidate.startswith("## ")
                or _BULLET.match(candidate) is not None
                or candidate.strip().startswith("- ")
            ):
                break
            if candidate.strip():
                text_parts.append(candidate.strip())
            cursor += 1

        if not src:
            problems.append(f"{path.name}:{line_no}: point without a src line")
        elif section and not skip:
            counters[section] += 1
            points.append(
                PaxPoint(
                    id=f"{path.stem}/{section}/{counters[section]}",
                    cls=cls,
                    text=" ".join(text_parts),
                    src=src,
                    path=path.name,
                    line=line_no,
                )
            )
        index = cursor

    return points, problems


def _after_bullet(lines: list[str], index: int) -> int:
    """Index after a non-ruling bullet: its continuation lines and its ``src`` line."""
    cursor = index + 1
    while cursor < len(lines):
        candidate = lines[cursor]
        if _SRC_LINE.match(candidate) is not None:
            return cursor + 1
        if (
            candidate.startswith("## ")
            or _BULLET.match(candidate) is not None
            or candidate.strip().startswith("- ")
        ):
            return cursor
        cursor += 1
    return cursor


# ======================================================================= src tokens


@cache
def _asset_ids(category: str) -> frozenset[str] | None:
    """Every ``id``/``alias`` of ``assets/data/<category>/*.json``; ``None`` for an unknown dir."""
    directory = ASSETS_DIR / category
    if not directory.is_dir():
        return None
    ids: set[str] = set()
    for path in directory.glob("*.json"):
        pending: list[Any] = [json.loads(path.read_text(encoding="utf-8"))]
        while pending:
            item = pending.pop()
            if isinstance(item, dict):
                for key in ("id", "alias"):
                    value = item.get(key)
                    if isinstance(value, str):
                        ids.add(value)
                pending.extend(item.values())
            elif isinstance(item, list):
                pending.extend(item)
    return frozenset(ids)


_PAREN = re.compile(r"\s*\([^)]*\)\s*$")
_HALF_MARKER = re.compile(r"^[ox] ")


def _heading_variants(heading: str) -> set[str]:
    """Spellings a ``tirules`` src may use: exact, no type parenthesis, no ``o ``/``x `` half."""
    variants = {heading, _PAREN.sub("", heading).strip()}
    for base in tuple(variants):
        variants.add(_HALF_MARKER.sub("", base))
    return variants


@cache
def _tirules_headings() -> dict[str, frozenset[str]]:
    """``{file name: accepted heading spellings}`` of ``docs/rules_tirules``."""
    found: dict[str, frozenset[str]] = {}
    for path in TIRULES_DIR.glob("*.md"):
        headings: set[str] = set()
        for line in path.read_text(encoding="utf-8").splitlines():
            match = re.match(r"^#{1,6}\s+(.+)$", line)
            if match is not None:
                headings |= _heading_variants(match.group(1).strip())
        found[path.name] = frozenset(headings)
    return found


@cache
def _absol_faq_headings() -> frozenset[str]:
    headings: set[str] = set()
    for line in (PAX_DIR / "SOURCE_absol_faq.md").read_text(encoding="utf-8").splitlines():
        match = re.match(r"^#{1,6}\s+(.+)$", line)
        if match is not None:
            headings.add(match.group(1).strip())
    return frozenset(headings)


@cache
def _ticket_ids() -> frozenset[str]:
    return frozenset(
        match.group(1)
        for path in TICKETS_DIR.glob("T-*.md")
        if (match := re.match(r"(T-\d{4})", path.name)) is not None
    )


@cache
def _rules_text(stem: str) -> str | None:
    path = RULES_DIR / f"{stem}.md"
    return path.read_text(encoding="utf-8") if path.exists() else None


def _card_resolves(argument: str) -> bool:
    category, sep, component_id = argument.partition("/")
    if not sep or not category or not component_id:
        return False
    ids = _asset_ids(category)
    return ids is not None and component_id in ids


def _tirules_resolves(argument: str) -> bool:
    file_name, sep, heading = argument.partition("#")
    if not sep or not heading:
        return False
    return heading.strip() in _tirules_headings().get(file_name, frozenset())


def _absol_faq_resolves(argument: str) -> bool:
    """A heading of the transcript, optionally followed by a finer LRR paragraph reference."""
    headings = _absol_faq_headings()
    return argument in headings or any(
        argument.startswith(f"{heading} ") for heading in headings
    )


def _rules_resolves(argument: str) -> bool:
    match = _RULES_TOKEN.match(argument)
    if match is None:
        return False
    stem, section = match.group(1), match.group("section")
    number = stem[1:]
    if section != number and not section.startswith(f"{number}."):
        return False
    text = _rules_text(stem)
    if text is None:
        return False
    marker = re.compile(rf"(?m)^(?:#{{1,6}}\s+|\*\*){re.escape(section)}(?:\b|$)")
    return marker.search(text) is not None


def _user_resolves(argument: str) -> bool:
    if _USER_TOKEN.match(argument) is None:
        return False
    try:
        date.fromisoformat(argument)
    except ValueError:
        return False
    return True


def token_problem(token: str) -> str | None:
    """``None`` when a single ``src`` token resolves, else the reason it does not."""
    kind, _, argument = token.partition(" ")
    argument = argument.strip()
    if kind == "card":
        ok = _card_resolves(argument)
    elif kind == "tirules":
        ok = _tirules_resolves(argument)
    elif kind == "rules":
        ok = _rules_resolves(argument)
    elif kind == "ticket":
        ok = argument in _ticket_ids()
    elif kind == "absol-faq":
        ok = _absol_faq_resolves(argument)
    elif kind == "user":
        ok = _user_resolves(argument)
    else:
        return f"unknown src kind {kind!r}"
    return None if ok else "does not resolve"


def src_problems(point: PaxPoint) -> list[str]:
    problems: list[str] = []
    tokens = [token.strip() for token in point.src.split(";")]
    if not any(tokens):
        problems.append(f"{point.id}: empty src")
    for token in tokens:
        if not token:
            problems.append(f"{point.id}: empty src token")
            continue
        problem = token_problem(token)
        if problem is not None:
            problems.append(f"{point.id}: {token!r} {problem}")
    return problems


# ======================================================================= citations


def marked_ids() -> dict[str, list[str]]:
    """``{point ID: [tests]}`` from every test module using ``@pax_ruling``."""
    found: dict[str, list[str]] = {}
    for path in sorted(TESTS_DIR.rglob("test_*.py")):
        if MARKER not in path.read_text(encoding="utf-8"):
            continue
        module_name = ".".join(path.relative_to(TESTS_DIR.parent).with_suffix("").parts)
        module = importlib.import_module(module_name)
        for name, value in vars(module).items():
            for point_id in getattr(value, PAX_RULING_ATTR, ()):
                found.setdefault(point_id, []).append(f"{module_name}::{name}")
    return found


def statuses() -> dict[str, dict[str, object]]:
    raw = json.loads(STATUS_FILE.read_text(encoding="utf-8"))
    return {key: value for key, value in raw.items() if not key.startswith("_")}


def _test_ref_exists(ref: str) -> bool:
    module_name, _, name = ref.partition("::")
    if not module_name or not name:
        return False
    try:
        module = importlib.import_module(module_name)
    except ImportError:
        return False
    return callable(getattr(module, name, None))


# ======================================================================= the guard


def test_corpus_parses() -> None:
    """Every file parses; each corpus file contributes points (an empty read is a broken guard)."""
    points, problems = parse_corpus()
    assert not problems, "docs/rules_pax parse problems:\n" + "\n".join(problems)
    in_force = [point for point in points if point.cls in IN_FORCE]
    assert len(in_force) >= 1000, f"only {len(in_force)} in-force points parsed"
    files = {point.path for point in points}
    missing = sorted({path.name for path in pax_files()} - files)
    assert not missing, "corpus files that parsed no point:\n" + "\n".join(missing)


def test_every_in_force_point_has_a_test_or_status() -> None:
    """Every ``[A]``/``[B]``/``[C]``/``[U]`` point is cited by a test or has a status entry."""
    points, _ = parse_corpus()
    marks = marked_ids()
    table = statuses()
    missing = [
        f"{point.id}  - {point.text[:90]}"
        for point in points
        if point.cls in IN_FORCE and point.id not in marks and point.id not in table
    ]
    assert not missing, (
        "PAX points without a test (add @pax_ruling) or a status in "
        "tests/pax_rulings_status.json:\n" + "\n".join(missing)
    )


def test_statuses_are_valid() -> None:
    """Each status is one of the three values, carries a reason, and a named test resolves."""
    problems: list[str] = []
    for key, entry in statuses().items():
        if not isinstance(entry, dict):
            problems.append(f"{key}: entry must be an object")
            continue
        status = entry.get("status")
        if status not in STATUS_VALUES:
            problems.append(f"{key}: status {status!r} not in {sorted(STATUS_VALUES)}")
        reason = entry.get("reason")
        if not isinstance(reason, str) or not reason.strip():
            problems.append(f"{key}: 'reason' must be a non-empty string")
        test_ref = entry.get("test")
        if status == "covered-by-flow" and test_ref is None:
            problems.append(f"{key}: 'covered-by-flow' must name its 'test'")
        if test_ref is not None and not _test_ref_exists(str(test_ref)):
            problems.append(f"{key}: test ref {test_ref!r} does not resolve to a test function")
    assert not problems, "\n".join(problems)


def test_todo_entries_are_not_cited_by_a_test() -> None:
    """A ``todo`` entry whose point a test already cites (``@pax_ruling``) is stale (T-0417)."""
    marks = marked_ids()
    problems = [
        f"{key}: 'todo' but cited by {', '.join(marks[key])} - remove the stale status entry"
        for key, entry in statuses().items()
        if isinstance(entry, dict) and entry.get("status") == "todo" and key in marks
    ]
    assert not problems, (
        "Stale 'todo' status entries for points a test already cites:\n" + "\n".join(problems)
    )


def test_marked_and_status_ids_exist() -> None:
    """Every ``@pax_ruling`` and status key is a real in-force point (typo/stale ID = error)."""
    points, _ = parse_corpus()
    known = {point.id for point in points if point.cls in IN_FORCE}
    proposed = {point.id for point in points if point.cls == PROPOSED}
    problems: list[str] = []
    for point_id, tests in marked_ids().items():
        if point_id in proposed:
            problems.append(f"@pax_ruling {point_id} is [C?] (not in force) - {', '.join(tests)}")
        elif point_id not in known:
            problems.append(f"@pax_ruling {point_id} is not a point ({', '.join(tests)})")
    for key in statuses():
        if key in proposed:
            problems.append(f"status {key} is [C?] (not in force)")
        elif key not in known:
            problems.append(f"status {key} is not an in-force point")
    assert not problems, "Unknown PAX ruling IDs:\n" + "\n".join(problems)


def test_every_src_token_resolves() -> None:
    """Every ``src`` token of an in-force point names a card, heading, section, ticket or date."""
    points, _ = parse_corpus()
    failures = [
        problem for point in points if point.cls in IN_FORCE for problem in src_problems(point)
    ]
    assert not failures, "Unresolved src tokens:\n" + "\n".join(failures)
