"""Turn text-vs-code result tables into the summary report (T-0327).

After a review run (T-0285 v1, T-0328 v2) the verdicts live in one markdown table per
packet under ``<results>/<content-set>/*.md``::

    | key | verdict | text clause | code (file:line) | note |

This module parses those tables and generates the summary - counts per content set and
verdict, every ``mismatch`` / ``missing`` suspect ranked (action cards, generic
technologies, promissory notes and agendas first, faction components after, per T-0285
step 2), every ``unclear`` row carrying a ``need:`` request, the official-vs-PAX
conflicts for identical components, and the ``--keys`` file a narrowed follow-up pass
consumes - so nobody copies numbers by hand any more. The v1 ``SUMMARY.md`` was
hand-written and its ``unclear`` column was off by 3 (official) + 2 (PAX) rows; the
generated counts are the ground truth (user decision 2026-12-11, option A in T-0327).

Parsing tolerates mojibake (files are read as UTF-8 with replacement, never decoded
strictly), extra spaces around cells, a missing note column, and unescaped pipes inside
the note. A line that cannot be read as a row is returned as a malformed ``Row`` and
listed in the report - never dropped silently. The ``superseded`` verdict (a component
replaced by a newer printing, with no own effect to compare - T-0352) is counted apart
from ``match``; regenerating a summary preserves any hand-written tail below the
generated block.

CLI: ``uv run python -m src.audit.text_vs_code_results <dir> [--write <SUMMARY.md>]
[--keys-out <file>]`` prints the report, or writes it with ``--write``;
``--keys-out`` writes the sorted unique keys of the ``unclear`` rows, one per line,
ready for ``text_vs_code --v2 --keys``.
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path

VERDICTS: tuple[str, ...] = ("match", "mismatch", "missing", "unclear", "superseded")
#: Summary column labels per verdict; ``superseded`` rows have no own effect to compare
#: (T-0352: ``technologies:md_base`` / ``md_c1`` are replaced by a newer printing), so
#: they are counted apart, never as ``match``.
VERDICT_LABELS: dict[str, str] = {
    **{verdict: verdict for verdict in VERDICTS},
    "superseded": "superseded - no own effect",
}
SUSPECT_VERDICTS: tuple[str, ...] = ("mismatch", "missing")

#: Ranking order of suspect categories (T-0285 step 2): played-most categories first.
CATEGORY_RANK: dict[str, int] = {
    "action_cards": 0,
    "technologies": 1,
    "promissory_notes": 2,
    "agendas": 3,
}
DEFAULT_RANK = 4

_NEED_RE = re.compile(r"need:\s*(.+?)\s*$")
_VERDICT_RE = re.compile(r"(" + "|".join(re.escape(v) for v in VERDICTS) + r")\b")
_UNESCAPED_PIPE_RE = re.compile(r"(?<!\\)\|")
_CATEGORY_RE = re.compile(r"[A-Za-z][A-Za-z0-9_-]*\Z")
_MD_PREFIX_RE = re.compile(r"^\S+\.md\s*-\s*")
_TRAILING_PAREN_RE = re.compile(r"\s*\([^()]*\)\s*$")
_SEPARATOR_CELL_RE = re.compile(r":?-{2,}:?\Z")
_BACKTICKED_RE = re.compile(r"`([^`]+)`")


def _component_key(raw_key: str) -> str:
    """The component a row is about, normalised across reader styles.

    `` `action_cards:abs` `` -> ``action_cards:abs``; a backticked key with a
    parenthetical suffix keeps the backticked part; ``F_keleres.md - The Tribunii``
    -> ``The Tribunii``; ``"Core Mining" (ruling section, no component)`` ->
    ``Core Mining``; a bare parenthetical (``(rulings without a component - 1
    section)``) -> ``""`` (no component).
    """
    text = raw_key.strip()
    backticked = _BACKTICKED_RE.search(text)
    if backticked is not None:
        return backticked.group(1).strip()
    text = _MD_PREFIX_RE.sub("", text)
    text = _TRAILING_PAREN_RE.sub("", text)
    return text.strip().strip('"').strip()


def _category_of(component_key: str) -> str:
    head, sep, _ = component_key.partition(":")
    if sep and _CATEGORY_RE.match(head):
        return head
    return ""


def category_rank(category: str) -> int:
    """Rank of a component category in the suspect ordering (lower plays first)."""
    return CATEGORY_RANK.get(category, DEFAULT_RANK)


@dataclass(frozen=True)
class Row:
    """One result-table row; a malformed line keeps its text with ``error`` set."""

    key: str
    verdict: str
    text: str
    code: str
    note: str
    content_set: str
    source: Path
    lineno: int
    error: str | None = None

    @property
    def is_malformed(self) -> bool:
        return self.error is not None

    @property
    def component_key(self) -> str:
        return _component_key(self.key)

    @property
    def category(self) -> str:
        return _category_of(self.component_key)

    @property
    def need(self) -> str | None:
        """The ``need:`` request of an unclear row's note (v2), else ``None``."""
        match = _NEED_RE.search(self.note)
        return match.group(1).strip() if match is not None else None

    @property
    def location(self) -> str:
        return f"{self.source}:{self.lineno}"


@dataclass(frozen=True)
class Suspect:
    """A deduped ``mismatch`` / ``missing`` component, ranked for review."""

    key: str
    verdict: str
    content_sets: tuple[str, ...]
    rows: tuple[Row, ...]
    representative: Row

    @property
    def rank(self) -> int:
        return category_rank(_category_of(self.key))


@dataclass(frozen=True)
class NeedEntry:
    """One ``unclear`` row's ``need:`` request."""

    key: str
    content_set: str
    need: str
    source: Path
    lineno: int

    @property
    def location(self) -> str:
        return f"{self.source}:{self.lineno}"


@dataclass(frozen=True)
class Conflict:
    """A component whose verdicts disagree between content sets."""

    key: str
    verdicts: tuple[tuple[str, tuple[str, ...]], ...]


@dataclass(frozen=True)
class Results:
    """Everything parsed from a result tree, aggregated for the report."""

    root: Path
    file_count: int
    rows: tuple[Row, ...]
    malformed: tuple[Row, ...]
    counts: dict[str, dict[str, int]]
    suspects: tuple[Suspect, ...]
    needs: tuple[NeedEntry, ...]
    conflicts: tuple[Conflict, ...]
    unclear_keys: tuple[str, ...]

    @property
    def total_rows(self) -> int:
        return len(self.rows)

    def count(self, content_set: str, verdict: str) -> int:
        return self.counts.get(content_set, {}).get(verdict, 0)


# -------------------------------------------------------------------------------------- parse


def _split_cells(line: str) -> list[str]:
    cells = [cell.strip() for cell in _UNESCAPED_PIPE_RE.split(line.strip())]
    if cells and cells[0] == "":
        cells = cells[1:]
    if cells and cells[-1] == "":
        cells = cells[:-1]
    return [cell.replace("\\|", "|") for cell in cells]


def _is_header(cells: list[str]) -> bool:
    return (
        len(cells) >= 2
        and cells[0].strip("` ").lower() == "key"
        and cells[1].strip("` ").lower() == "verdict"
    )


def _is_separator(cells: list[str]) -> bool:
    return bool(cells) and all(_SEPARATOR_CELL_RE.match(cell) for cell in cells if cell)


def _clean_key(cell: str) -> str:
    text = cell.strip()
    if len(text) >= 2 and text.startswith("`") and text.endswith("`"):
        text = text[1:-1].strip()
    return text


def _row_from_cells(
    cells: list[str], content_set: str, source: Path, lineno: int
) -> Row:
    if len(cells) > 5:
        # An unescaped pipe inside the note: the surplus belongs to the last column.
        cells = [*cells[:4], " | ".join(cells[4:])]
    padded = [*cells, "", "", "", ""][:5]
    key = _clean_key(padded[0])
    verdict_match = _VERDICT_RE.match(padded[1].strip("` ").lower())
    error: str | None = None
    if len(cells) < 4:
        error = f"expected at least 4 cells, got {len(cells)}"
    elif not key:
        error = "empty key"
    elif verdict_match is None:
        error = f"unknown verdict {padded[1]!r}"
    return Row(
        key=key,
        verdict=verdict_match.group(1) if verdict_match is not None and error is None else "",
        text=padded[2],
        code=padded[3],
        note=padded[4],
        content_set=content_set,
        source=source,
        lineno=lineno,
        error=error,
    )


def _parse_file(path: Path, content_set: str) -> list[Row]:
    rows: list[Row] = []
    in_table = False
    text = path.read_text(encoding="utf-8-sig", errors="replace")
    for lineno, line in enumerate(text.splitlines(), start=1):
        if not line.strip().startswith("|"):
            in_table = False
            continue
        cells = _split_cells(line)
        if _is_header(cells):
            in_table = True
            continue
        if not in_table or _is_separator(cells):
            continue
        rows.append(_row_from_cells(cells, content_set, path, lineno))
    return rows


def _result_files(root: Path) -> list[Path]:
    if root.is_file():
        return [root]
    if not root.is_dir():
        return []
    return sorted(root.rglob("*.md"))


def _content_set(root: Path, path: Path) -> str:
    if root.is_file():
        return root.parent.name
    try:
        relative = path.relative_to(root)
    except ValueError:
        return path.parent.name
    return relative.parts[0] if len(relative.parts) > 1 else root.name


def parse(root: Path) -> list[Row]:
    """Parse every result table under ``root`` (a directory, or one file).

    The content set of a row is its first directory below ``root`` (``official`` /
    ``pax`` for the v1 tree). Only tables headed ``| key | verdict | ...`` are read, so
    a hand-written summary living in the same directory is ignored. Malformed lines
    come back as rows with ``error`` set - reported, never dropped.
    """
    rows: list[Row] = []
    for path in _result_files(root):
        rows.extend(_parse_file(path, _content_set(root, path)))
    return rows


# ------------------------------------------------------------------------------------ collect


def _suspects(rows: list[Row]) -> tuple[Suspect, ...]:
    grouped: dict[str, list[Row]] = {}
    for row in rows:
        if row.verdict in SUSPECT_VERDICTS:
            grouped.setdefault(row.component_key or row.key, []).append(row)
    suspects: list[Suspect] = []
    for key, group in grouped.items():
        ordered = sorted(group, key=lambda r: (str(r.source), r.lineno))
        chosen = "missing" if any(r.verdict == "missing" for r in ordered) else "mismatch"
        representative = next(r for r in ordered if r.verdict == chosen)
        suspects.append(
            Suspect(
                key=key,
                verdict=chosen,
                content_sets=tuple(sorted({r.content_set for r in ordered})),
                rows=tuple(ordered),
                representative=representative,
            )
        )
    suspects.sort(key=lambda s: (s.rank, s.key))
    return tuple(suspects)


def _needs(rows: list[Row]) -> tuple[NeedEntry, ...]:
    entries = [
        NeedEntry(
            key=row.component_key or row.key,
            content_set=row.content_set,
            need=need,
            source=row.source,
            lineno=row.lineno,
        )
        for row in rows
        if row.verdict == "unclear" and (need := row.need) is not None
    ]
    entries.sort(
        key=lambda e: (
            category_rank(_category_of(e.key)),
            e.key,
            e.content_set,
            str(e.source),
            e.lineno,
        )
    )
    return tuple(entries)


def _conflicts(rows: list[Row]) -> tuple[Conflict, ...]:
    grouped: dict[str, dict[str, set[str]]] = {}
    for row in rows:
        key = row.component_key
        if not key:
            continue
        grouped.setdefault(key, {}).setdefault(row.content_set, set()).add(row.verdict)
    conflicts: list[Conflict] = []
    for key, by_set in grouped.items():
        if len(by_set) < 2:
            continue
        verdicts = tuple(
            (label, tuple(sorted(found))) for label, found in sorted(by_set.items())
        )
        if len({found for _, found in verdicts}) > 1:
            conflicts.append(Conflict(key=key, verdicts=verdicts))
    conflicts.sort(key=lambda c: (category_rank(_category_of(c.key)), c.key))
    return tuple(conflicts)


def collect(root: Path) -> Results:
    """Parse ``root`` and aggregate counts, suspects, needs and conflicts."""
    all_rows = parse(root)
    rows = [row for row in all_rows if not row.is_malformed]
    counts: dict[str, dict[str, int]] = {}
    for row in rows:
        per_set = counts.setdefault(row.content_set, dict.fromkeys(VERDICTS, 0))
        per_set[row.verdict] = per_set.get(row.verdict, 0) + 1
    unclear_keys = tuple(
        sorted(
            {
                row.component_key or row.key
                for row in rows
                if row.verdict == "unclear" and (row.component_key or row.key)
            }
        )
    )
    return Results(
        root=root,
        # Files that actually held a result table (a summary dropped in the same
        # directory yields no rows and is not a result file).
        file_count=len({row.source for row in all_rows}),
        rows=tuple(rows),
        malformed=tuple(row for row in all_rows if row.is_malformed),
        counts=counts,
        suspects=_suspects(rows),
        needs=_needs(rows),
        conflicts=_conflicts(rows),
        unclear_keys=unclear_keys,
    )


def keys_text(results: Results) -> str:
    """The ``--keys`` file body: sorted unique ``unclear`` keys, one per line."""
    return "".join(f"{key}\n" for key in results.unclear_keys)


# ------------------------------------------------------------------------------------- report


def _cell(text: str) -> str:
    return text.replace("|", r"\|")


def _snip(text: str, limit: int = 120) -> str:
    text = " ".join(text.split())
    return text if len(text) <= limit else text[: limit - 1] + "…"


def _table(headers: list[str], rows: list[list[str]]) -> list[str]:
    if not rows:
        return ["_None._", ""]
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join("---" for _ in headers) + " |",
    ]
    lines.extend("| " + " | ".join(_cell(value) for value in row) + " |" for row in rows)
    lines.append("")
    return lines


def render_markdown(results: Results, title: str) -> str:
    """The summary report: counts, ranked suspects, needs, conflicts, malformed lines."""
    lines = [
        f"# {title}",
        "",
        f"Built from {results.file_count} result file(s): {results.total_rows} rows "
        f"({len(results.malformed)} malformed). These are generated counts over the "
        "result tables - suspects, not findings.",
        "",
        "## Counts",
        "",
    ]
    count_rows: list[list[str]] = []
    totals = dict.fromkeys(VERDICTS, 0)
    for label in sorted(results.counts):
        per_set = results.counts[label]
        row = [label, *[str(per_set.get(v, 0)) for v in VERDICTS]]
        row.append(str(sum(per_set.get(v, 0) for v in VERDICTS)))
        count_rows.append(row)
        for verdict in VERDICTS:
            totals[verdict] = totals.get(verdict, 0) + per_set.get(verdict, 0)
    if count_rows:
        count_rows.append(
            ["total", *[str(totals[v]) for v in VERDICTS], str(sum(totals.values()))]
        )
    lines.extend(
        _table(
            ["content set", *[VERDICT_LABELS[v] for v in VERDICTS], "total"], count_rows
        )
    )
    lines.extend(["## Ranked suspects", ""])
    lines.extend(
        _table(
            ["key", "verdict", "content set", "rows", "text clause", "code (file:line)"],
            [
                [
                    suspect.key,
                    suspect.verdict,
                    ", ".join(suspect.content_sets),
                    str(len(suspect.rows)),
                    _snip(suspect.representative.text),
                    _snip(suspect.representative.code, 80),
                ]
                for suspect in results.suspects
            ],
        )
    )
    lines.extend(["## Unclear rows with a need:", ""])
    lines.extend(
        _table(
            ["key", "content set", "need:", "location"],
            [
                [entry.key, entry.content_set, _snip(entry.need), entry.location]
                for entry in results.needs
            ],
        )
    )
    lines.extend(["## Conflicting reads", ""])
    labels = sorted({label for conflict in results.conflicts for label, _ in conflict.verdicts})
    lines.extend(
        _table(
            ["key", *labels],
            [
                [
                    conflict.key,
                    *[
                        ", ".join(dict(conflict.verdicts).get(label, ()))
                        for label in labels
                    ],
                ]
                for conflict in results.conflicts
            ],
        )
    )
    lines.extend(["## Malformed lines", ""])
    if results.malformed:
        lines.extend(
            f"- `{row.location}`: {row.error}" for row in results.malformed
        )
        lines.append("")
    else:
        lines.extend(["_None._", ""])
    return "\n".join(lines).rstrip() + "\n"


#: Headings of the generated block, in order; the block ends with "Malformed lines".
GENERATED_HEADINGS: frozenset[str] = frozenset(
    {
        "Counts",
        "Ranked suspects",
        "Unclear rows with a need:",
        "Conflicting reads",
        "Malformed lines",
    }
)


def _handwritten_tail(existing_text: str) -> str:
    """The hand-written tail below the generated block of an existing summary.

    The generated block ends at its last heading (``## Malformed lines``); the first
    non-generated ``##`` heading after it starts the hand-written tail (T-0352's
    "Not re-reviewed" section in the v2 summary). Returns ``""`` when there is none.
    """
    lines = existing_text.splitlines()
    in_malformed = False
    for index, line in enumerate(lines):
        stripped = line.strip()
        if stripped == "## Malformed lines":
            in_malformed = True
            continue
        if in_malformed and stripped.startswith("## "):
            if stripped[3:].strip() not in GENERATED_HEADINGS:
                return "\n".join(lines[index:]).rstrip() + "\n"
    return ""


def _with_preserved_tail(report: str, existing_text: str) -> str:
    """Append the hand-written tail of ``existing_text`` to a fresh ``report``."""
    tail = _handwritten_tail(existing_text)
    if not tail:
        return report
    return report.rstrip("\n") + "\n\n" + tail


# ---------------------------------------------------------------------------------------- CLI


def main(argv: list[str] | None = None) -> int:
    """CLI: print the generated summary, or write it / the unclear keys to files."""
    parser = argparse.ArgumentParser(
        description="Generate the text-vs-code summary from the result tables."
    )
    parser.add_argument("directory", type=Path, help="result tree (content-set subdirs)")
    parser.add_argument("--write", type=Path, default=None, help="write SUMMARY.md here")
    parser.add_argument(
        "--keys-out",
        type=Path,
        default=None,
        help="write the unclear keys, one per line, for text_vs_code --v2 --keys",
    )
    args = parser.parse_args(argv)
    if not args.directory.exists():
        print(f"error: no such directory: {args.directory}", file=sys.stderr)
        return 2
    results = collect(args.directory)
    report = render_markdown(results, "Text vs code audit - summary (generated)")
    if args.write is not None:
        args.write.parent.mkdir(parents=True, exist_ok=True)
        if args.write.is_file():
            existing = args.write.read_text(encoding="utf-8", errors="replace")
            report = _with_preserved_tail(report, existing)
        args.write.write_text(report, encoding="utf-8", newline="\n")
        print(f"Wrote {args.write}")
    else:
        # Suspect text clauses carry characters a cp1250 console cannot encode.
        buffer = getattr(sys.stdout, "buffer", None)
        if buffer is not None:
            buffer.write(report.encode("utf-8"))
        else:
            print(report)
    if args.keys_out is not None:
        args.keys_out.parent.mkdir(parents=True, exist_ok=True)
        args.keys_out.write_text(keys_text(results), encoding="utf-8", newline="\n")
        print(f"Wrote {args.keys_out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
