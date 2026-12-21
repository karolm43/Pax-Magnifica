"""Release gate scoreboard (T-0321): six readiness rows in one generated table.

One command shows how far the application is from "tested, every card matches
its text and can be played": rows A-F, official (v1) and PAX (v1.1,
informational) side by side, each with a target of zero, the date it was last
measured, and - for a red row - its top offenders (capped at 20). Only the
release sets (``RELEASE_SETS``, official content for v1 - user decision
2026-12-19) decide a row's state; PAX offenders stay listed but informational.
The director writes the next fix tickets from the red rows of
``docs/audit/GATE.md``.

Rows:
A Content - disabled-source action-card aliases outside ``assets/``
  (:func:`src.audit.card_sources.find_leaks` minus ``ALLOWED``).
B Card does what the text says - compliance sweep ``broken`` / ``untested`` and
  ``text_pins`` ``unverified`` / ``text_changed`` / ``stale_pin`` (T-0828). Text pins
  cover catalog components only (leaders, technologies, units, abilities, breakthroughs,
  planets and attachments are not pinned - T-0827 follow-up); a missing or corrupt pins
  file counts as unpinned (all catalog components ``unverified``), never an abort. A
  ``not-used`` row (outside the reachable universe) is not a row B pin offender.
C Playable before the window closes - ``slips`` / ``unreachable`` window classes.
D Game never stalls - existing fuzz/arena artefacts only; the gate never starts
  a fuzz, arena or Playwright run. Fuzz JSONs are failure dumps (the runner
  writes one only on failure), never games; games played/failed come only from
  arena/run-summary artefacts, and a dump older than the newest such artefact
  in its folder is stale and ignored (without one it counts as undated).
E Decision windows look right - the geometric window slot summary (T-0741,
  ``fuzz_reports/window_slots/summary.json``) and the visual approval summary
  (T-0748, ``fuzz_reports/visual/summary.json``); existing artefacts only.
F Human playtest - manual row from ``docs/audit/gate_manual.json``
  (``null`` = not run).

The "generated on" date is injected into :func:`render_markdown` so tests are
deterministic; audit modules may read files and mtimes.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Any, TypeGuard, get_args

from src.audit import action_card_windows, component_windows
from src.audit.card_sources import ALLOWED, find_leaks
from src.audit.compliance_sweep import (
    BROKEN,
    UNTESTED,
    UNUSED,
    Sweep,
)
from src.audit.compliance_sweep import Row as SweepRow
from src.audit.compliance_sweep import collect as sweep_collect
from src.audit.text_pins import PinKind
from src.core import variants
from src.core.registry import StaticDataRegistry

ROOT = Path(__file__).resolve().parents[2]
GATE_MD = ROOT / "docs/audit/GATE.md"
MANUAL_JSON = ROOT / "docs/audit/gate_manual.json"
MAX_OFFENDERS = 20
_FUZZ_SOURCE = (
    "fuzz_reports/official, fuzz_reports/pax, fuzz_reports/greedy "
    "(existing artefacts only)"
)

_BAD_WINDOW_CLASSES = ("slips", "unreachable")

# v1 ships the official content only (user decision 2026-12-19): only these
# content sets decide the state of rows B, C and D; PAX 1.1 stays visible as
# an informational column for v1.1.
RELEASE_SETS: tuple[str, ...] = (variants.OFFICIAL,)
PAX_INFO_PREFIX = "PAX (v1.1, informational):"

# Pin issue spellings come from text_pins.PinKind (T-0827): unverified, text_changed, stale_pin.
_PIN_KIND_NAMES: tuple[str, ...] = tuple(str(name) for name in get_args(PinKind))
_PIN_UNVERIFIED, _PIN_TEXT_CHANGED, _PIN_STALE = _PIN_KIND_NAMES


def _set_label(content_set: str) -> str:
    return "official" if content_set == variants.OFFICIAL else PAX_INFO_PREFIX


@dataclass(frozen=True)
class Row:
    """One gate row (A-F): official / PAX numbers, target, date, red flag, offenders."""

    letter: str
    title: str
    official: str
    pax: str
    target: str
    source: str
    measured: str | None
    red: bool
    offenders: tuple[str, ...] = ()
    offender_total: int = 0
    not_run: bool = False


@dataclass(frozen=True)
class Gate:
    """The six gate rows, always A-F in order."""

    rows: tuple[Row, ...]


def _capped(offenders: list[str]) -> tuple[tuple[str, ...], int]:
    return tuple(offenders[:MAX_OFFENDERS]), len(offenders)


def _cell(text: str) -> str:
    return " ".join(text.split()).replace("|", r"\|")


def _snip(text: str, limit: int = 120) -> str:
    flat = " ".join(text.split())
    return flat if len(flat) <= limit else flat[: limit - 1] + "…"


def _read_summary(path: Path) -> dict[str, Any] | None:
    """Read a JSON object artefact; unreadable or non-object files are ``None``."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return None
    return data if isinstance(data, dict) else None


# ------------------------------------------------------------------------------------- row A


def _content_row(root: Path) -> Row:
    """A: disabled-only action-card aliases outside ``assets/``, minus ``ALLOWED``."""
    leaks = [leak for leak in find_leaks(root) if (leak.path, leak.alias) not in ALLOWED]
    offenders, total = _capped([f"{leak.path}:{leak.line} {leak.alias}" for leak in leaks])
    count = str(len(leaks))
    return Row(
        letter="A",
        title="Content",
        official=count,
        pax=count,
        target="0",
        source="src/audit/card_sources.find_leaks minus ALLOWED (single whole-tree count)",
        measured=None,
        red=bool(leaks),
        offenders=offenders,
        offender_total=total,
    )


# ------------------------------------------------------------------------------------- row B


def _pin_issue_rows(sweep: Sweep) -> tuple[SweepRow, ...]:
    """Rows with an ``unverified`` or ``text_changed`` pin that count for row B (T-0828).

    ``not-used`` rows are skipped: they are outside the reachable universe (no faction or
    deck of the content set uses them), so their text is never in play and cannot turn row B
    red; the pin state stays on the sweep row for the compliance report. Stale pins have no
    row and are carried in ``Sweep.stale_pins``.
    """
    return tuple(
        row
        for row in sweep.rows
        if row.pin_state in (_PIN_UNVERIFIED, _PIN_TEXT_CHANGED)
        and row.severity != UNUSED
    )


def _compliance_row(sweeps: dict[str, Sweep]) -> Row:
    """B: compliance ``broken``/``untested`` plus pin ``unverified``/``text_changed``/``stale_pin``.

    One offender line per component combining its severity and pin state; ``not-used`` rows
    never become pin offenders (see :func:`_pin_issue_rows`).
    """

    def numbers(sweep: Sweep) -> tuple[int, int, int, int, int]:
        pin_rows = _pin_issue_rows(sweep)
        return (
            len(sweep.of(BROKEN)),
            len(sweep.of(UNTESTED)),
            sum(1 for row in pin_rows if row.pin_state == _PIN_UNVERIFIED),
            sum(1 for row in pin_rows if row.pin_state == _PIN_TEXT_CHANGED),
            len(sweep.stale_pins),
        )

    def display(counts: tuple[int, int, int, int, int]) -> str:
        broken, untested, unverified, text_changed, stale_pin = counts
        return (
            f"broken {broken}, untested {untested}, unverified {unverified}, "
            f"text_changed {text_changed}, stale_pin {stale_pin}"
        )

    def offenders(sweep: Sweep, label: str) -> list[str]:
        pin_rows = {id(row) for row in _pin_issue_rows(sweep)}
        lines: list[str] = []
        for row in sweep.rows:
            reasons: list[str] = []
            if row.severity in (BROKEN, UNTESTED):
                reasons.append(row.severity)
            if id(row) in pin_rows:
                reasons.append(row.pin_state)
            if not reasons:
                continue
            ident = row.key or row.component_id
            lines.append(f"{label} {ident} - {' + '.join(reasons)}")
        lines.extend(f"{label} {key} - {_PIN_STALE}" for key in sweep.stale_pins)
        return lines

    per_set = {
        content_set: numbers(sweeps[content_set]) for content_set in variants.CONTENT_SETS
    }
    offenders_by_set = {
        content_set: offenders(sweeps[content_set], _set_label(content_set))
        for content_set in variants.CONTENT_SETS
    }
    all_offenders = [
        text
        for content_set in variants.CONTENT_SETS
        for text in offenders_by_set[content_set]
    ]
    capped, total = _capped(all_offenders)
    return Row(
        letter="B",
        title="Card does what the text says",
        official=display(per_set[variants.OFFICIAL]),
        pax=display(per_set[variants.PAX]),
        target=(
            "0 broken, 0 untested, 0 unverified, 0 text_changed, 0 stale_pin "
            "(catalog text pins only)"
        ),
        source=(
            "src/audit/compliance_sweep.collect(registry) + src/audit/text_pins.check per "
            "content set; text pins cover catalog components only (leaders, technologies, "
            "units, abilities, breakthroughs, planets, attachments are not pinned - T-0827 "
            "follow-up)"
        ),
        measured=None,
        red=any(
            any(per_set[content_set]) for content_set in RELEASE_SETS
        ),
        offenders=capped,
        offender_total=total,
    )


def _collect_sweeps() -> dict[str, Sweep]:
    official = StaticDataRegistry(content_set=variants.OFFICIAL)
    return {
        content_set: sweep_collect(
            official
            if content_set == variants.OFFICIAL
            else StaticDataRegistry(content_set=content_set)
        )
        for content_set in variants.CONTENT_SETS
    }


# ------------------------------------------------------------------------------------- row C


def _windows_row(
    action_windows: dict[str, list[action_card_windows.Window]],
    component_w: dict[str, list[component_windows.Window]],
) -> Row:
    """C: ``slips`` + ``unreachable`` counts, counted inline from ``analyse_all()``."""

    def counts(rows: list[Any]) -> Counter[str]:
        return Counter(row.klass for row in rows if row.klass in _BAD_WINDOW_CLASSES)

    per_set: dict[str, Counter[str]] = {}
    offenders_by_set: dict[str, list[str]] = {
        content_set: [] for content_set in variants.CONTENT_SETS
    }
    for content_set in variants.CONTENT_SETS:
        label = _set_label(content_set)
        combined: Counter[str] = Counter()
        for rows in (action_windows[content_set], component_w[content_set]):
            combined.update(counts(rows))
            for row in rows:
                if row.klass in _BAD_WINDOW_CLASSES:
                    ident = getattr(row, "card_id", None) or getattr(row, "component_id", "")
                    offenders_by_set[content_set].append(f"{label} {ident} - {row.klass}")
        per_set[content_set] = combined
    all_offenders = [
        text
        for content_set in variants.CONTENT_SETS
        for text in offenders_by_set[content_set]
    ]
    capped, total = _capped(all_offenders)
    return Row(
        letter="C",
        title="Playable before the window closes",
        official=(
            f"slips {per_set[variants.OFFICIAL]['slips']}, "
            f"unreachable {per_set[variants.OFFICIAL]['unreachable']}"
        ),
        pax=(
            f"slips {per_set[variants.PAX]['slips']}, "
            f"unreachable {per_set[variants.PAX]['unreachable']}"
        ),
        target="0 slips, 0 unreachable",
        source="src/audit/action_card_windows.analyse_all + component_windows.analyse_all",
        measured=None,
        red=any(offenders_by_set[content_set] for content_set in RELEASE_SETS),
        offenders=capped,
        offender_total=total,
    )


# ------------------------------------------------------------------------------------- row D


@dataclass
class _SetStats:
    """Per-set row D counters: arena games/failures plus dated and undated dumps."""

    games: int = 0
    failures: int = 0
    arena_seen: bool = False
    dumps: int = 0
    dump_stalls: int = 0
    undated_dumps: int = 0
    undated_stalls: int = 0
    full_game: bool = False
    mid_game: bool = False


def _players(data: dict[str, Any]) -> int:
    # Arena reports carry an authoritative player count in the summary; their
    # top-level ``factions`` list is standings rows, not seats of one game.
    summary = data.get("summary")
    if isinstance(summary, dict):
        players = summary.get("players")
        if isinstance(players, int):
            return players
    factions = data.get("factions")
    if isinstance(factions, list) and factions:
        return len(factions)
    resolved = data.get("resolved")
    if isinstance(resolved, dict):
        controls = resolved.get("controls")
        if isinstance(controls, list) and controls:
            return len(controls)
    return 0


def _is_run_artefact(data: dict[str, Any]) -> bool:
    """Arena / run-summary JSON: the only artefacts that report games played."""
    if data.get("kind") == "arena_report":
        return True
    summary = data.get("summary")
    return isinstance(summary, dict) and isinstance(summary.get("matches"), int)


def _fuzz_row(fuzz_dir: Path) -> Row:
    """D: existing fuzz/arena artefacts only - this row never runs a game."""
    stats: dict[str, _SetStats] = {variants.OFFICIAL: _SetStats(), variants.PAX: _SetStats()}
    offenders_by_set: dict[str, list[str]] = {
        content_set: [] for content_set in variants.CONTENT_SETS
    }
    newest: str | None = None
    artefacts = 0

    def note_mtime(path: Path) -> None:
        nonlocal newest, artefacts
        artefacts += 1
        try:
            day = datetime.fromtimestamp(path.stat().st_mtime).date().isoformat()
        except OSError:
            return
        if newest is None or day > newest:
            newest = day

    def add_arena(data: dict[str, Any], path: Path, fallback_set: str) -> None:
        summary = data.get("summary")
        if not isinstance(summary, dict):
            return
        matches = summary.get("matches")
        invalid = summary.get("invalid")
        valid = summary.get("valid")
        if not isinstance(matches, int):
            return
        invalid = invalid if isinstance(invalid, int) else 0
        valid = valid if isinstance(valid, int) else matches - invalid
        sections = data.get("content_sets")
        attributed: list[tuple[str, int, int]] = []
        if isinstance(sections, list):
            for section in sections:
                if isinstance(section, dict) and isinstance(section.get("matches"), int):
                    sec_invalid = section.get("invalid")
                    attributed.append(
                        (
                            str(section.get("content_set", fallback_set)),
                            section["matches"],
                            sec_invalid if isinstance(sec_invalid, int) else 0,
                        )
                    )
        if not attributed:
            content = str(summary.get("content", ""))
            attributed = [(variants.PAX if "pax" in content else fallback_set, matches, invalid)]
        players = _players(data)
        for content_set_value, sec_matches, sec_invalid in attributed:
            key = variants.PAX if content_set_value == variants.PAX else variants.OFFICIAL
            stats[key].arena_seen = True
            stats[key].games += sec_matches
            stats[key].failures += sec_invalid
            sec_valid = sec_matches - sec_invalid
            if sec_valid > 0:
                stats[key].full_game = True
            if 3 <= players <= 4:
                stats[key].mid_game = True
            if sec_invalid:
                offenders_by_set[key].append(
                    f"{_set_label(key)} {path.name} - arena invalid {sec_invalid}"
                )

    json_paths: list[Path] = []
    for dirname in ("official", "pax"):
        base = fuzz_dir / dirname
        if base.is_dir():
            json_paths.extend(sorted(path for path in base.rglob("*.json")))
            for extra in sorted(base.rglob("*")):
                if extra.is_file() and extra.suffix != ".json":
                    note_mtime(extra)
    greedy = fuzz_dir / "greedy"
    if greedy.is_dir():
        json_paths.extend(sorted(path for path in greedy.rglob("*.json")))
        for extra in sorted(greedy.rglob("*")):
            if extra.is_file() and extra.suffix != ".json":
                note_mtime(extra)

    def mtime_of(path: Path) -> float | None:
        try:
            return path.stat().st_mtime
        except OSError:
            return None

    # First pass: parse every JSON once and find, per folder, the newest
    # arena/run-summary artefact. A failure dump older than that artefact is
    # stale (superseded by a later run) and is ignored below.
    parsed: list[tuple[Path, dict[str, Any] | None, float | None]] = []
    newest_run: dict[Path, float] = {}
    for path in json_paths:
        note_mtime(path)
        stamp = mtime_of(path)
        data = _read_summary(path)
        if data is None:
            parsed.append((path, None, stamp))
            continue
        parsed.append((path, data, stamp))
        if stamp is not None and _is_run_artefact(data):
            folder_stamp = newest_run.get(path.parent)
            if folder_stamp is None or stamp > folder_stamp:
                newest_run[path.parent] = stamp

    for path, data, stamp in parsed:
        if data is None:
            continue
        if _is_run_artefact(data):
            fallback = variants.PAX if "pax" in path.parts else variants.OFFICIAL
            add_arena(data, path, fallback)
            continue
        failure = data.get("failure")
        if not failure:
            # The fuzz runner writes a file only on failure, so a JSON without
            # a failure is neither a dump nor a record of games played.
            continue
        run_stamp = newest_run.get(path.parent)
        undated = run_stamp is None or stamp is None
        if not undated and run_stamp is not None and stamp is not None and stamp < run_stamp:
            continue
        folder = path.parent.name
        key = (
            variants.PAX
            if folder == "pax" or str(data.get("content_set", "")) == variants.PAX
            else variants.OFFICIAL
        )
        text = str(failure)
        stalled = "stall" in text.lower()
        if undated:
            stats[key].undated_dumps += 1
            if stalled:
                stats[key].undated_stalls += 1
        else:
            stats[key].dumps += 1
            if stalled:
                stats[key].dump_stalls += 1
        seed = data.get("seed")
        offenders_by_set[key].append(
            f"{_set_label(key)} seed {seed} ({path.name}) - {_snip(text)}"
        )

    def display(key: str) -> str:
        item = stats[key]
        parts: list[str] = []
        if item.arena_seen:
            parts.append(f"{item.games} games, {item.failures} failures")
        if item.dumps:
            parts.append(f"{item.dumps} failure dumps ({item.dump_stalls} stalls)")
        if item.undated_dumps:
            parts.append(
                f"{item.undated_dumps} undated failure dumps ({item.undated_stalls} stalls)"
            )
        if not parts:
            parts.append("0 failure dumps (0 stalls)")
        return "; ".join(parts)

    if artefacts == 0:
        return Row(
            letter="D",
            title="Game never stalls",
            official="not run",
            pax="not run",
            target="0 failures; at least one full official game and one 3-4 player game",
            source=_FUZZ_SOURCE,
            measured=None,
            red=True,
            not_run=True,
        )
    coverage: list[str] = []
    if not stats[variants.OFFICIAL].full_game:
        coverage.append("no full official game on record")
    if not stats[variants.OFFICIAL].mid_game:
        coverage.append("no 3-4 player game on record")
    all_offenders = [
        text
        for content_set in variants.CONTENT_SETS
        for text in offenders_by_set[content_set]
    ]
    all_offenders.extend(coverage)
    capped, total = _capped(all_offenders)
    return Row(
        letter="D",
        title="Game never stalls",
        official=display(variants.OFFICIAL),
        pax=display(variants.PAX),
        target="0 failures; at least one full official game and one 3-4 player game",
        source=_FUZZ_SOURCE,
        measured=newest,
        red=bool(coverage)
        or any(offenders_by_set[content_set] for content_set in RELEASE_SETS),
        offenders=capped,
        offender_total=total,
    )


# ------------------------------------------------------------------------------------- rows E/F


def _summary_day(data: dict[str, Any]) -> str | None:
    """Return the ISO day of ``date``, or ``None`` when it is not a real ISO datetime."""
    raw = data.get("date")
    if not isinstance(raw, str):
        return None
    try:
        return datetime.fromisoformat(raw.replace("Z", "+00:00")).date().isoformat()
    except ValueError:
        return None


def _is_int(value: object) -> TypeGuard[int]:
    return isinstance(value, int) and not isinstance(value, bool)


def _windows_auto_row(fuzz_dir: Path) -> Row:
    """E: T-0741 slot geometry + T-0748 visual approval summaries only."""
    slots = _read_summary(fuzz_dir / "window_slots" / "summary.json")
    visual = _read_summary(fuzz_dir / "visual" / "summary.json")
    source = (
        "fuzz_reports/window_slots/summary.json (T-0741 geometric slot test) + "
        "fuzz_reports/visual/summary.json (T-0748 visual approval); existing artefacts only"
    )
    target = "0 slot failures, 0 changed or failed windows"
    if slots is None or visual is None:
        return Row(
            letter="E",
            title="Decision windows look right",
            official="not run",
            pax="not run",
            target=target,
            source=source,
            measured=None,
            red=True,
            not_run=True,
        )
    offenders: list[str] = []
    slot_day = _summary_day(slots)
    visual_day = _summary_day(visual)
    if slot_day is None:
        offenders.append("slots summary: missing or invalid date")
    if visual_day is None:
        offenders.append("visual summary: missing or invalid date")
    raw_failures = slots.get("failures")
    if not isinstance(raw_failures, list):
        offenders.append("slots summary: failures is not a list")
        raw_failures = []
    for failure in raw_failures:
        if not isinstance(failure, dict):
            offenders.append(f"slots failure: {_snip(str(failure))}")
            continue
        raw_slots = failure.get("slots")
        pair = (
            "+".join(str(slot) for slot in raw_slots)
            if isinstance(raw_slots, list)
            else str(raw_slots or "")
        )
        offenders.append(
            f"slots {failure.get('viewport', '')} {failure.get('query', '')} "
            f"{pair} - {failure.get('rule', '')}".strip()
        )
    if slots.get("error"):
        offenders.append(f"slots error: {_snip(str(slots['error']))}")
    raw_changed = visual.get("changed")
    if not isinstance(raw_changed, list):
        offenders.append("visual summary: changed is not a list")
        raw_changed = []
    for kind in raw_changed:
        offenders.append(f"visual changed: {kind}")
    raw_failed = visual.get("failed")
    if not isinstance(raw_failed, list):
        offenders.append("visual summary: failed is not a list")
        raw_failed = []
    for kind in raw_failed:
        offenders.append(f"visual failed: {kind}")
    status = visual.get("status")
    status_label = status if isinstance(status, str) and status else "missing"
    if status != "passed":
        offenders.append(f"visual status: {status_label}")
    visual_total = visual.get("total")
    visual_expected = visual.get("expected")
    if not _is_int(visual_total):
        offenders.append("visual summary: missing or invalid total")
    if not _is_int(visual_expected):
        offenders.append("visual summary: missing or invalid expected")
    if _is_int(visual_expected) and visual_expected <= 0:
        offenders.append("visual summary: expected must be positive")
    if (
        _is_int(visual_total)
        and _is_int(visual_expected)
        and visual_total != visual_expected
    ):
        offenders.append(
            f"visual summary: total {visual_total} != expected {visual_expected}"
        )
    capped, offender_total = _capped(offenders)
    display = (
        f"slots {len(raw_failures)} failures, "
        f"visual {visual_total}/{visual_expected} {status_label}"
    )
    measured = (
        min(slot_day, visual_day)
        if slot_day is not None and visual_day is not None
        else "unknown"
    )
    return Row(
        letter="E",
        title="Decision windows look right",
        official=display,
        pax=display,
        target=target,
        source=source,
        measured=measured,
        red=bool(offenders),
        offenders=capped,
        offender_total=offender_total,
    )


def _manual_entry(root: Path, key: str) -> dict[str, Any] | None:
    data = _read_summary(root / "docs/audit/gate_manual.json")
    if data is None:
        return None
    entry = data.get(key)
    return entry if isinstance(entry, dict) else None


def _manual_row(root: Path, letter: str, title: str, key: str) -> Row:
    entry = _manual_entry(root, key)
    source = f"docs/audit/gate_manual.json ({key})"
    target = "0 open findings"
    open_findings = entry.get("open_findings") if entry is not None else None
    if entry is None or not isinstance(open_findings, int):
        return Row(
            letter=letter,
            title=title,
            official="not run",
            pax="not run",
            target=target,
            source=source,
            measured=None,
            red=True,
            not_run=True,
        )
    day = entry.get("date")
    report = entry.get("report")
    offenders: tuple[str, ...] = ()
    if open_findings > 0:
        where = f"{report} - " if isinstance(report, str) and report else ""
        offenders = (f"{where}{open_findings} open findings",)
    display = f"{open_findings} open findings"
    return Row(
        letter=letter,
        title=title,
        official=display,
        pax=display,
        target=target,
        source=source,
        measured=str(day) if day else "unknown",
        red=open_findings > 0,
        offenders=offenders,
        offender_total=len(offenders),
    )


# ------------------------------------------------------------------------------------- collect


def collect(root: Path, fuzz_dir: Path) -> Gate:
    """Measure all six rows. Pure data collection: reads artefacts, runs no games."""
    return Gate(
        rows=(
            _content_row(root),
            _compliance_row(_collect_sweeps()),
            _windows_row(action_card_windows.analyse_all(), component_windows.analyse_all()),
            _fuzz_row(fuzz_dir),
            _windows_auto_row(fuzz_dir),
            _manual_row(root, "F", "Human playtest", "playtest"),
        )
    )


def render_markdown(gate: Gate, generated_on: date) -> str:
    """Render the scoreboard. Deterministic for a given gate and ``generated_on``."""
    lines = [
        "# Release gate",
        "",
        f"Generated on {generated_on.isoformat()} by `uv run python -m src.audit.gate --write`.",
        "Regenerate instead of editing: `uv run python -m src.audit.gate --write`.",
        "Only the Official (v1) column decides each row's state; the PAX (v1.1, info) "
        "column is informational.",
        "The gate reads existing artefacts only - it never starts a fuzz, arena or "
        "Playwright run. Slow rows (D, E, F) are refreshed by their own runs.",
        "A red row lists its top offenders below the table (capped at 20); PAX (v1.1) "
        "findings are informational.",
        "",
        "| Row | Official (v1) | PAX (v1.1, info) | Target | Source | Measured | State |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for row in gate.rows:
        measured = "not run" if row.not_run else (row.measured or generated_on.isoformat())
        state = "not run" if row.not_run else ("RED" if row.red else "GREEN")
        lines.append(
            "| "
            + " | ".join(
                _cell(value)
                for value in (
                    f"{row.letter} {row.title}",
                    row.official,
                    row.pax,
                    row.target,
                    row.source,
                    measured,
                    state,
                )
            )
            + " |"
        )
    lines.append("")
    for row in gate.rows:
        if row.red and row.offenders:
            lines.append(f"## {row.letter} {row.title} - top offenders")
            lines.append("")
            lines.extend(f"- {_cell(offender)}" for offender in row.offenders)
            if row.offender_total > len(row.offenders):
                lines.append(f"- … and {row.offender_total - len(row.offenders)} more")
            lines.append("")
            continue
        if row.red:
            continue
        info = [offender for offender in row.offenders if offender.startswith(PAX_INFO_PREFIX)]
        if not info:
            continue
        lines.append(f"## {row.letter} {row.title} - PAX (v1.1, informational)")
        lines.append("")
        lines.extend(f"- {_cell(offender)}" for offender in info)
        if row.offender_total > len(info):
            lines.append(f"- … and {row.offender_total - len(info)} more")
        lines.append("")
    return "\n".join(lines) + ("\n" if not lines[-1] else "")


def main(argv: list[str] | None = None) -> int:
    """CLI: prints the scoreboard, or writes ``docs/audit/GATE.md`` with ``--write``."""
    parser = argparse.ArgumentParser(description="Release gate scoreboard (T-0321).")
    parser.add_argument(
        "--write",
        action="store_true",
        help="write docs/audit/GATE.md instead of printing",
    )
    args = parser.parse_args(argv)
    gate = collect(ROOT, ROOT / "fuzz_reports")
    text = render_markdown(gate, date.today())
    if args.write:
        GATE_MD.parent.mkdir(parents=True, exist_ok=True)
        GATE_MD.write_text(text, encoding="utf-8", newline="\n")
        print(f"Wrote {GATE_MD}")
        return 0
    print(text, end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
