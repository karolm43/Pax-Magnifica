"""One command runs the full bot test in capped phases and writes a deduplicated SUMMARY.md.

This script only orchestrates the existing tools through subprocesses; it never re-implements
their logic and never writes into the repository's ``saves/`` directory. Every phase gets its own
wall-clock cap (``--cap-<phase> MIN``) and writes under ``fuzz_reports/full/<stamp>/<phase>/``.
A failed or capped phase never aborts the remaining phases. ``--resume`` reuses the latest run
directory and skips phases that already have a ``finished.json`` marker. All phases run strictly
one after another (one subprocess at a time), so the e2e/monkey phase never runs in parallel with
another e2e phase or with any other phase.

Phases:

* ``saves`` - greedy arena games (official + pax, 3p + 4p) with ``--save-games`` and a short
  round cap; their mid/late saves feed ``deep``.
* ``deep`` - the fuzzer from those saves (``--from-saves``/``--from-round 3``), mixed seats,
  every oracle (round-trip, save/load, illegal probes), ``--components``, ``--dump-windows`` and
  the shared seen file with ``--stop-when-stale 3``.
* ``fresh`` - short fuzzer games from round 1, ``--scenario all``, catalog + random seats,
  ``--illegal 0.1``, official and pax.
* ``api`` - ``tests/test_api_double_submit.py`` and ``scripts/api_schema_fuzz.py``.
* ``ui`` (off unless ``--ui``) - the monkey Playwright spec.

``SUMMARY.md`` in the run directory lists every phase (status, exit code, wall time, games,
steps, new seen entries, report path), the DISTINCT findings deduped by
``failure kind | exception type | innermost src/ frame (file:function) | decision window key``
with count, bundle link and first reproducer command, and the components never used.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import signal
import subprocess
import time
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
RUN_ROOT = REPO_ROOT / "fuzz_reports" / "full"

ALL_PHASES: tuple[str, ...] = ("saves", "deep", "fresh", "api", "ui")
BOT_PHASES: frozenset[str] = frozenset({"saves", "deep", "fresh"})
E2E_PHASES: frozenset[str] = frozenset({"ui"})
DEFAULT_CAPS: dict[str, float] = {
    "saves": 20.0,
    "deep": 40.0,
    "fresh": 20.0,
    "api": 10.0,
    "ui": 30.0,
}
DEFAULT_JOBS = 4
FINISHED_MARKER = "finished.json"
SKIPPED_MARKER = "skipped.json"
SEEN_FILE = "seen.json"
SUMMARY_FILE = "SUMMARY.md"


# --- Pure scheduling and cap accounting ------------------------------------------------------


def select_phases(requested: str | None, *, ui: bool) -> list[str]:
    """Selected phases in canonical order; ``ui`` is off unless ``--ui`` is passed."""
    if requested is None:
        return [phase for phase in ALL_PHASES if phase != "ui" or ui]
    tokens = [token.strip() for token in requested.split(",") if token.strip()]
    if not tokens:
        raise ValueError("--phases needs at least one phase name")
    unknown = sorted(set(tokens) - set(ALL_PHASES))
    if unknown:
        raise ValueError(
            f"unknown phase(s): {', '.join(unknown)}; known: {', '.join(ALL_PHASES)}"
        )
    if "ui" in tokens and not ui:
        raise ValueError("phase 'ui' is off unless --ui is passed")
    wanted = set(tokens)
    return [phase for phase in ALL_PHASES if phase in wanted]


def remaining_minutes(minutes_total: float | None, elapsed_seconds: float) -> float | None:
    """Minutes left of ``--minutes-total`` (``None`` when no total was given)."""
    if minutes_total is None:
        return None
    return max(0.0, minutes_total - max(0.0, elapsed_seconds) / 60.0)


def effective_cap_seconds(cap_minutes: float, remaining: float | None) -> float:
    """This phase's cap in seconds, clipped to the minutes still left in the run."""
    cap_minutes = max(0.0, cap_minutes)
    if remaining is not None:
        cap_minutes = min(cap_minutes, max(0.0, remaining))
    return cap_minutes * 60.0


def command_timeout_seconds(phase_remaining_seconds: float, commands_left: int) -> float:
    """A command's fair share of the phase time left (early commands cannot starve later ones)."""
    if commands_left < 1 or phase_remaining_seconds <= 0.0:
        return 0.0
    return phase_remaining_seconds / commands_left


# --- Markers and records ---------------------------------------------------------------------


def phase_dir(run_dir: Path, phase: str) -> Path:
    return run_dir / phase


def finished_marker_path(phase_path: Path) -> Path:
    return phase_path / FINISHED_MARKER


def skipped_marker_path(phase_path: Path) -> Path:
    return phase_path / SKIPPED_MARKER


def has_finished_marker(phase_path: Path) -> bool:
    """Whether a phase reached a terminal run state (done/failed/capped)."""
    return finished_marker_path(phase_path).is_file()


def phases_to_run(phases: Sequence[str], run_dir: Path, *, resume: bool) -> list[str]:
    """Phases still to execute; ``--resume`` skips phases with a finished marker."""
    if not resume:
        return list(phases)
    return [phase for phase in phases if not has_finished_marker(phase_dir(run_dir, phase))]


def write_json_atomic(path: Path, document: Mapping[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(document, indent=1, ensure_ascii=False) + "\n"
    temp = path.with_name(path.name + ".tmp")
    temp.write_text(text, encoding="utf-8", newline="\n")
    os.replace(temp, path)


@dataclass
class CommandRecord:
    name: str
    argv: list[str]
    cwd: str
    env: dict[str, str]
    exit_code: int | None
    wall_seconds: float
    capped: bool
    log_path: str | None = None
    report_path: str | None = None
    error: str | None = None


@dataclass
class PhaseRecord:
    phase: str
    status: str
    exit_code: int | None
    wall_seconds: float
    started: str
    ended: str
    report_path: str | None
    games: int | None
    steps: int | None
    new_seen: int | None
    commands: list[CommandRecord] = field(default_factory=list)
    bundles: list[str] = field(default_factory=list)
    components_never: list[str] = field(default_factory=list)
    components_reported: bool = False
    reason: str | None = None


def command_record_from_dict(doc: Mapping[str, Any]) -> CommandRecord:
    argv_raw = doc.get("argv")
    env_raw = doc.get("env")
    log_raw = doc.get("log_path")
    report_raw = doc.get("report_path")
    error_raw = doc.get("error")
    exit_raw = doc.get("exit_code")
    return CommandRecord(
        name=str(doc.get("name") or ""),
        argv=[str(item) for item in argv_raw] if isinstance(argv_raw, list) else [],
        cwd=str(doc.get("cwd") or "."),
        env=(
            {str(key): str(value) for key, value in env_raw.items()}
            if isinstance(env_raw, dict)
            else {}
        ),
        exit_code=int(exit_raw) if isinstance(exit_raw, (int, float)) else None,
        wall_seconds=float(doc.get("wall_seconds") or 0.0),
        capped=bool(doc.get("capped")),
        log_path=str(log_raw) if isinstance(log_raw, str) else None,
        report_path=str(report_raw) if isinstance(report_raw, str) else None,
        error=str(error_raw) if isinstance(error_raw, str) else None,
    )


def phase_record_from_dict(doc: Mapping[str, Any]) -> PhaseRecord:
    commands_raw = doc.get("commands")
    commands: list[CommandRecord] = []
    if isinstance(commands_raw, list):
        for item in commands_raw:
            if isinstance(item, Mapping):
                commands.append(command_record_from_dict(item))
    bundles_raw = doc.get("bundles")
    never_raw = doc.get("components_never")
    games_raw = doc.get("games")
    steps_raw = doc.get("steps")
    seen_raw = doc.get("new_seen")
    exit_raw = doc.get("exit_code")
    report_raw = doc.get("report_path")
    reason_raw = doc.get("reason")
    return PhaseRecord(
        phase=str(doc.get("phase") or ""),
        status=str(doc.get("status") or ""),
        exit_code=int(exit_raw) if isinstance(exit_raw, (int, float)) else None,
        wall_seconds=float(doc.get("wall_seconds") or 0.0),
        started=str(doc.get("started") or ""),
        ended=str(doc.get("ended") or ""),
        report_path=str(report_raw) if isinstance(report_raw, str) else None,
        games=int(games_raw) if isinstance(games_raw, int) else None,
        steps=int(steps_raw) if isinstance(steps_raw, int) else None,
        new_seen=int(seen_raw) if isinstance(seen_raw, int) else None,
        commands=commands,
        bundles=(
            [str(item) for item in bundles_raw] if isinstance(bundles_raw, list) else []
        ),
        components_never=(
            [str(item) for item in never_raw] if isinstance(never_raw, list) else []
        ),
        components_reported=bool(doc.get("components_reported")),
        reason=str(reason_raw) if isinstance(reason_raw, str) else None,
    )


def write_finished_marker(phase_path: Path, record: PhaseRecord) -> None:
    write_json_atomic(finished_marker_path(phase_path), asdict(record))
    skipped_marker_path(phase_path).unlink(missing_ok=True)


def write_skipped_record(phase_path: Path, record: PhaseRecord) -> None:
    write_json_atomic(skipped_marker_path(phase_path), asdict(record))
    finished_marker_path(phase_path).unlink(missing_ok=True)


def load_phase_record(phase_path: Path) -> PhaseRecord | None:
    """Read the phase's terminal record (finished marker first, then a skipped/dry-run record)."""
    for path in (finished_marker_path(phase_path), skipped_marker_path(phase_path)):
        if not path.is_file():
            continue
        try:
            raw: Any = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(raw, dict):
            return phase_record_from_dict(raw)
    return None


# --- Failure bundle parsing (pure dedupe key) ------------------------------------------------


@dataclass
class Finding:
    kind: str
    exception_type: str
    src_frame: str
    window_key: str
    bundle: str
    reproducer: str
    phase: str = ""
    occurrences: int = 1


def finding_dedupe_key(finding: Finding) -> str:
    """Stable signature: failure kind + exception type + innermost src/ frame + window key."""
    return "|".join(
        (finding.kind, finding.exception_type, finding.src_frame, finding.window_key)
    )


def innermost_src_frame(text: str) -> str:
    """Innermost ``src/...py:function`` traceback frame (the last frame inside ``src/``)."""
    frames: list[str] = []
    pattern = re.compile(r'File "([^"]+)", line \d+, in ([^\s,]+)')
    for match in pattern.finditer(text):
        raw_path = match.group(1).replace("\\", "/")
        marker = "/src/"
        index = raw_path.rfind(marker)
        if index >= 0:
            relative = "src/" + raw_path[index + len(marker) :]
        elif raw_path.startswith("src/"):
            relative = raw_path
        else:
            continue
        frames.append(f"{relative}:{match.group(2)}")
    return frames[-1] if frames else "-"


def _exception_type_from_detail(text: str) -> str:
    match = re.match(r"^([A-Za-z_][A-Za-z0-9_.]*)\s*:", text.strip())
    return match.group(1) if match else "-"


def _exception_type_from_traceback(text: str) -> str:
    for line in reversed([item.strip() for item in text.splitlines() if item.strip()]):
        match = re.match(r"^([A-Za-z_][A-Za-z0-9_.]*)\s*:", line)
        if match and match.group(1) not in {"File", "Traceback"}:
            return match.group(1)
    return "-"


def extract_window_key(doc: Mapping[str, Any]) -> str:
    """The decision window key when the bundle carries one, else ``-``."""
    for key in ("window_key", "decision_window", "window"):
        value = doc.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    need = doc.get("need")
    if isinstance(need, Mapping):
        value = need.get("key")
        if isinstance(value, str) and value.strip():
            return value.strip()
    return "-"


def classify_fuzz_failure(failure: str) -> tuple[str, str]:
    """``(failure kind, exception type)`` of a fuzzer failure string."""
    first = failure.splitlines()[0].strip() if failure.strip() else ""
    if first.startswith("stalled:"):
        return "stalled", "-"
    if first.startswith("mismatch:"):
        return "mismatch", "-"
    if first.startswith("load failure:"):
        return "load-failure", "-"
    match = re.match(r"^([A-Za-z_][A-Za-z0-9_.]*)\s*:", first)
    exception_type = match.group(1) if match else "-"
    if exception_type == "AssertionError":
        rest = first.split(":", 1)[1].strip().lower() if ":" in first else ""
        if rest.startswith("illegal "):
            return "illegal-probe", exception_type
        if rest.startswith("web-data"):
            return "web-data", exception_type
        if rest.startswith("save/load"):
            return "save/load", exception_type
        if rest.startswith("json round-trip"):
            return "json-roundtrip", exception_type
        return "invariant", exception_type
    if exception_type == "-":
        return "unknown", "-"
    return "exception", exception_type


def _quote_arg(text: str) -> str:
    return f'"{text}"' if any(char.isspace() for char in text) else text


def findings_from_document(
    doc: Mapping[str, Any],
    *,
    bundle: str,
    repro_path: str | None = None,
    phase: str = "",
) -> list[Finding]:
    """Extract findings (one per distinct cause) from a failure bundle or report document."""
    command_path = repro_path or bundle
    findings: list[Finding] = []

    findings_raw = doc.get("findings")
    if isinstance(findings_raw, list) and "routes" in doc and "seed" in doc:
        seed = doc.get("seed")
        for item in findings_raw:
            if not isinstance(item, Mapping):
                continue
            exception_type = str(item.get("exception_type") or "-")
            traceback_text = str(item.get("traceback_tail") or item.get("traceback_head") or "")
            frame = innermost_src_frame(traceback_text) if traceback_text else "-"
            method = str(item.get("method") or "?")
            route = str(item.get("route") or item.get("path") or "?")
            occurrences_raw = item.get("occurrences")
            occurrences = (
                int(occurrences_raw)
                if isinstance(occurrences_raw, int) and occurrences_raw > 0
                else 1
            )
            findings.append(
                Finding(
                    kind="api-5xx",
                    exception_type=exception_type,
                    src_frame=frame,
                    window_key="-",
                    bundle=bundle,
                    reproducer=(
                        f"uv run python scripts/api_schema_fuzz.py --minutes 2 "
                        f"--seed {seed}  # {method} {route}"
                    ),
                    phase=phase,
                    occurrences=occurrences,
                )
            )
        return findings

    if doc.get("kind") == "arena_failure":
        reason = str(doc.get("reason") or "failure")
        traceback_text = str(doc.get("traceback") or "")
        detail = str(doc.get("detail") or "")
        exception_type = _exception_type_from_detail(detail)
        if exception_type == "-":
            exception_type = _exception_type_from_traceback(traceback_text)
        findings.append(
            Finding(
                kind=f"arena:{reason}",
                exception_type=exception_type,
                src_frame=innermost_src_frame(traceback_text),
                window_key=extract_window_key(doc),
                bundle=bundle,
                reproducer=(
                    f"uv run python -m src.arena --replay {_quote_arg(command_path)}"
                ),
                phase=phase,
            )
        )
        return findings

    if (
        isinstance(doc.get("reason"), str)
        and "game" in doc
        and ("gameSeed" in doc or "need" in doc or "webData" in doc)
    ):
        game = str(doc.get("game") or "official-4p")
        findings.append(
            Finding(
                kind=f"ui:{doc.get('reason')}",
                exception_type="-",
                src_frame="-",
                window_key=extract_window_key(doc),
                bundle=bundle,
                reproducer=(
                    f"cd frontend && MONKEY_GAMES={game} npx playwright test "
                    "-c e2e/audit/playwright.playtest.config.ts "
                    "e2e/audit/monkey.playtest.ts"
                ),
                phase=phase,
            )
        )
        return findings

    if "failure" in doc and "seed" in doc:
        failure = str(doc.get("failure") or "")
        kind, exception_type = classify_fuzz_failure(failure)
        findings.append(
            Finding(
                kind=kind,
                exception_type=exception_type,
                src_frame=innermost_src_frame(failure),
                window_key=extract_window_key(doc),
                bundle=bundle,
                reproducer=(
                    f"uv run python -m tests.engine.fuzz --replay-file "
                    f"{_quote_arg(command_path)}"
                ),
                phase=phase,
            )
        )
    return findings


@dataclass
class FindingGroup:
    dedupe_key: str
    kind: str
    exception_type: str
    src_frame: str
    window_key: str
    count: int
    phases: list[str]
    first: Finding


def aggregate_findings(
    findings: Sequence[Finding], phase_order: Sequence[str] = ALL_PHASES
) -> list[FindingGroup]:
    """Group findings by stable dedupe key; order by count desc then key."""
    rank = {phase: index for index, phase in enumerate(phase_order)}
    grouped: dict[str, list[Finding]] = {}
    for finding in findings:
        grouped.setdefault(finding_dedupe_key(finding), []).append(finding)
    groups: list[FindingGroup] = []
    for key, items in grouped.items():
        ordered = sorted(
            items, key=lambda item: (rank.get(item.phase, len(rank)), item.bundle)
        )
        first = ordered[0]
        phases: list[str] = []
        for item in ordered:
            if item.phase and item.phase not in phases:
                phases.append(item.phase)
        groups.append(
            FindingGroup(
                dedupe_key=key,
                kind=first.kind,
                exception_type=first.exception_type,
                src_frame=first.src_frame,
                window_key=first.window_key,
                count=sum(item.occurrences for item in items),
                phases=phases,
                first=first,
            )
        )
    groups.sort(key=lambda group: (-group.count, group.dedupe_key))
    return groups


# --- Summary rendering -----------------------------------------------------------------------


def _md_cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ").strip() or "-"


def _md_link(path: str) -> str:
    target = path.replace("\\", "/")
    if any(char.isspace() for char in target):
        target = f"<{target}>"
    return f"[`{path}`]({target})"


def _format_argv(argv: Sequence[str]) -> str:
    return " ".join(_quote_arg(part) if any(ch.isspace() for ch in part) else part for part in argv)


def _format_command(command: CommandRecord) -> str:
    prefix = ""
    if command.cwd and command.cwd != ".":
        prefix += f"cd {command.cwd} && "
    env_bits = [f"{key}={value}" for key, value in command.env.items()]
    if env_bits:
        prefix += " ".join(env_bits) + " "
    return prefix + _format_argv(command.argv)


def render_summary(
    records: Sequence[PhaseRecord],
    findings: Sequence[Finding],
    *,
    title: str = "Full bot test",
) -> str:
    """Renders SUMMARY.md: phase table, distinct findings table, components, commands."""
    lines: list[str] = [f"# {title}", ""]

    lines += [
        "## Phases",
        "",
        "| Phase | Status | Exit | Wall | Games | Steps | New seen | Report | Note |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for record in records:
        exit_text = "-" if record.exit_code is None else str(record.exit_code)
        games = "-" if record.games is None else str(record.games)
        steps = "-" if record.steps is None else str(record.steps)
        seen = "-" if record.new_seen is None else str(record.new_seen)
        report = _md_link(record.report_path) if record.report_path else "-"
        lines.append(
            "| "
            + " | ".join(
                (
                    record.phase,
                    record.status,
                    exit_text,
                    f"{record.wall_seconds:.1f}s",
                    games,
                    steps,
                    seen,
                    report,
                    _md_cell(record.reason or "-"),
                )
            )
            + " |"
        )

    groups = aggregate_findings(findings)
    lines += ["", "## Distinct findings", ""]
    if not groups:
        lines.append("No findings.")
    else:
        occurrences = sum(group.count for group in groups)
        lines.append(
            f"{occurrences} occurrence(s) in {len(groups)} distinct finding(s), by signature "
            "(failure kind + exception type + innermost `src/` frame + decision window key)."
        )
        lines.append("")
        lines += [
            "| Failure kind | Exception | Innermost src frame | Window key | Count "
            "| Phases | First bundle | Reproducer |",
            "| --- | --- | --- | --- | --- | --- | --- | --- |",
        ]
        for group in groups:
            first = group.first
            bundle = _md_link(first.bundle) if first.bundle else "-"
            reproducer = f"`{first.reproducer}`" if first.reproducer else "-"
            lines.append(
                "| "
                + " | ".join(
                    _md_cell(cell)
                    for cell in (
                        group.kind,
                        group.exception_type,
                        group.src_frame,
                        group.window_key,
                        str(group.count),
                        ", ".join(group.phases) or "-",
                        bundle,
                        reproducer,
                    )
                )
                + " |"
            )

    lines += ["", "## Components never used", ""]
    reported = [record for record in records if record.components_reported]
    if not reported:
        lines.append("No `--components` phase ran to completion in this run.")
    else:
        never = sorted({name for record in reported for name in record.components_never})
        if never:
            lines.append(
                f"{len(never)} component(s) never fired: "
                + ", ".join(f"`{name}`" for name in never)
            )
        else:
            lines.append("None - every component fired.")

    lines += ["", "## Commands", ""]
    if not records:
        lines.append("No phases.")
    for record in records:
        lines.append(f"### {record.phase} ({record.status})")
        lines.append("")
        if not record.commands:
            lines.append("(no commands)")
            lines.append("")
            continue
        for command in record.commands:
            exit_text = "not run" if command.exit_code is None else f"exit {command.exit_code}"
            if command.capped:
                exit_text += ", capped"
            bits = [exit_text, f"{command.wall_seconds:.1f}s"]
            if command.log_path:
                bits.append(f"log: `{command.log_path}`")
            if command.report_path:
                bits.append(f"report: `{command.report_path}`")
            if command.error:
                bits.append(f"error: {command.error}")
            lines.append(f"- `{_format_command(command)}` - " + "; ".join(bits))
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


# --- Command planning ------------------------------------------------------------------------


@dataclass(frozen=True)
class PlannedCommand:
    name: str
    argv: list[str]
    cwd: Path
    env: dict[str, str]
    budget: str | None
    report_dir: Path | None


def _command_path(path: Path) -> str:
    """A path argument relative to the repo root when possible, else absolute POSIX."""
    resolved = path.resolve()
    try:
        relative = resolved.relative_to(REPO_ROOT.resolve())
    except ValueError:
        return resolved.as_posix()
    return relative.as_posix()


def _record_path(path: Path, run_dir: Path) -> str:
    """A path stored in a marker relative to the run directory (POSIX), when possible."""
    try:
        relative = os.path.relpath(path.resolve(), run_dir.resolve())
    except ValueError:
        return path.resolve().as_posix()
    return Path(relative).as_posix()


def _resolve_record_path(run_dir: Path, stored: str) -> Path:
    candidate = Path(stored)
    return candidate if candidate.is_absolute() else run_dir / candidate


def _display_cwd(cwd: Path) -> str:
    try:
        relative = cwd.resolve().relative_to(REPO_ROOT.resolve())
    except ValueError:
        return cwd.resolve().as_posix()
    text = relative.as_posix()
    return text if text else "."


def phase_commands(phase: str, run_dir: Path, *, jobs: int) -> list[PlannedCommand]:
    """The subprocess commands of one phase (paths under the run directory; never ``saves/``)."""
    resolved_run = run_dir.resolve()
    seen_file = resolved_run / SEEN_FILE
    repo = REPO_ROOT.resolve()
    if phase == "saves":
        commands: list[PlannedCommand] = []
        for content in ("official", "pax"):
            for players, seed in ((3, 101), (4, 201)):
                out = resolved_run / "saves" / f"{content}_{players}p"
                commands.append(
                    PlannedCommand(
                        name=f"arena-{content}-{players}p",
                        argv=[
                            "uv",
                            "run",
                            "python",
                            "-m",
                            "src.arena",
                            "--bots",
                            "greedy;novelty=greedy:explore=0.3,novelty=1",
                            "--content",
                            content,
                            "--players",
                            str(players),
                            "--games",
                            "1",
                            "--seed",
                            str(seed),
                            "--vp",
                            "10",
                            "--max-rounds",
                            "4",
                            "--jobs",
                            str(jobs),
                            "--save-games",
                            "--out",
                            _command_path(out),
                            "--seen-file",
                            _command_path(seen_file),
                        ],
                        cwd=repo,
                        env={},
                        budget=None,
                        report_dir=out,
                    )
                )
        return commands
    if phase == "deep":
        out = resolved_run / "deep" / "dumps"
        windows = resolved_run / "deep" / "windows"
        return [
            PlannedCommand(
                name="fuzz-deep",
                argv=[
                    "uv",
                    "run",
                    "python",
                    "-m",
                    "tests.engine.fuzz",
                    "--from-saves",
                    _command_path(resolved_run / "saves"),
                    "--from-round",
                    "3",
                    "--seats",
                    "greedy,greedy:explore=0.3,novelty=1,random,catalog",
                    "--roundtrip-every",
                    "5",
                    "--reload-every",
                    "25",
                    "--illegal",
                    "0.05",
                    "--components",
                    "--dump-windows",
                    _command_path(windows),
                    "--seen-file",
                    _command_path(seen_file),
                    "--stop-when-stale",
                    "3",
                    "--jobs",
                    str(jobs),
                    "--out",
                    _command_path(out),
                ],
                cwd=repo,
                env={},
                budget=None,
                report_dir=out,
            )
        ]
    if phase == "fresh":
        commands = []
        for content, seed in (("official", 1001), ("pax", 2001)):
            out = resolved_run / "fresh" / content
            commands.append(
                PlannedCommand(
                    name=f"fuzz-fresh-{content}",
                    argv=[
                        "uv",
                        "run",
                        "python",
                        "-m",
                        "tests.engine.fuzz",
                        "--content",
                        content,
                        "--scenario",
                        "all",
                        "--games",
                        "20",
                        "--seed",
                        str(seed),
                        "--rounds",
                        "4",
                        "--illegal",
                        "0.1",
                        "--seats",
                        "catalog,random",
                        "--jobs",
                        str(jobs),
                        "--out",
                        _command_path(out),
                        "--seen-file",
                        _command_path(seen_file),
                        "--stop-when-stale",
                        "3",
                    ],
                    cwd=repo,
                    env={},
                    budget=None,
                    report_dir=out,
                )
            )
        return commands
    if phase == "api":
        return [
            PlannedCommand(
                name="api-double-submit",
                argv=["uv", "run", "pytest", "-q", "tests/test_api_double_submit.py"],
                cwd=repo,
                env={},
                budget=None,
                report_dir=None,
            ),
            PlannedCommand(
                name="api-schema-fuzz",
                argv=[
                    "uv",
                    "run",
                    "python",
                    "scripts/api_schema_fuzz.py",
                    "--minutes",
                    "<auto>",
                ],
                cwd=repo,
                env={},
                budget="minutes-flag",
                report_dir=None,
            ),
        ]
    if phase == "ui":
        return [
            PlannedCommand(
                name="ui-monkey",
                argv=[
                    "npx",
                    "playwright",
                    "test",
                    "-c",
                    "e2e/audit/playwright.playtest.config.ts",
                    "e2e/audit/monkey.playtest.ts",
                ],
                cwd=repo / "frontend",
                env={"MONKEY_MINUTES": "<auto>"},
                budget="monkey-minutes",
                report_dir=repo / "fuzz_reports" / "monkey",
            )
        ]
    raise ValueError(f"unknown phase: {phase}")


def _apply_budget(
    argv: Sequence[str],
    env: Mapping[str, str],
    budget: str | None,
    *,
    timeout_seconds: float,
) -> tuple[list[str], dict[str, str]]:
    """Fills a command's internal budget from the timeout the runner allocated it."""
    new_argv = list(argv)
    new_env = dict(env)
    if budget == "minutes-flag":
        minutes = max(0.05, (timeout_seconds - 2.0) / 60.0)
        if "--minutes" in new_argv:
            index = new_argv.index("--minutes")
            if index + 1 < len(new_argv):
                new_argv[index + 1] = f"{minutes:.2f}"
    elif budget == "monkey-minutes":
        minutes_text = max(1, int(round((timeout_seconds / 60.0) / 2.0)))
        new_env["MONKEY_MINUTES"] = str(minutes_text)
    return new_argv, new_env


# --- Execution -------------------------------------------------------------------------------


def _is_within(path: Path, parent: Path) -> bool:
    try:
        path.resolve().relative_to(parent.resolve())
        return True
    except ValueError:
        return False


def _terminate_process(proc: subprocess.Popen[bytes]) -> None:
    """Kills a timed-out subprocess and its children (a worker pool must not linger)."""
    if os.name == "nt":
        subprocess.run(
            ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
    else:
        killpg = getattr(os, "killpg", None)
        getpgid = getattr(os, "getpgid", None)
        try:
            if callable(killpg) and callable(getpgid):
                killpg(getpgid(proc.pid), getattr(signal, "SIGKILL", 9))
            else:
                proc.kill()
        except (ProcessLookupError, PermissionError):
            proc.kill()
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait(timeout=5)


def _now_text() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def read_seen_entries(path: Path) -> set[str]:
    """Entries of the versioned seen file (empty when absent or unreadable)."""
    if not path.is_file():
        return set()
    try:
        raw: Any = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return set()
    if not isinstance(raw, dict):
        return set()
    entries = raw.get("entries")
    if not isinstance(entries, list):
        return set()
    return {item for item in entries if isinstance(item, str)}


_FUZZ_LINE = re.compile(r"\bseed=\s*\d+\b.*?\bsteps=\s*(\d+)\b")
_ARENA_LINE = re.compile(r"^\[\s*\d+/\d+\] seed \d+ .*?\b(\d+) steps\b", re.MULTILINE)


def parse_log_metrics(phase: str, text: str) -> tuple[int | None, int | None]:
    """``(games, steps)`` parsed from a phase command's log (the tools' own progress lines)."""
    if phase == "saves":
        values = [int(match.group(1)) for match in _ARENA_LINE.finditer(text)]
        return len(values), sum(values)
    if phase in ("deep", "fresh"):
        values = []
        for line in text.splitlines():
            if not line.startswith(("OK ", "ERR ")):
                continue
            match = _FUZZ_LINE.search(line)
            if match:
                values.append(int(match.group(1)))
        return len(values), sum(values)
    return None, None


_SCHEMA_REPORT_LINE = re.compile(r"^Report:\s*(.+?)\s*$", re.MULTILINE)


def parse_schema_report_path(text: str) -> str | None:
    found: str | None = None
    for match in _SCHEMA_REPORT_LINE.finditer(text):
        found = match.group(1)
    return found


def _command_report_path(
    planned: PlannedCommand, log_text: str, run_dir: Path
) -> str | None:
    if planned.name == "api-schema-fuzz":
        reported = parse_schema_report_path(log_text)
        if reported is None:
            return None
        path = Path(reported)
        if not path.is_absolute():
            path = REPO_ROOT / path
        return _record_path(path, run_dir)
    if planned.report_dir is None:
        return None
    if planned.name.startswith("arena-"):
        reports = sorted(planned.report_dir.glob("arena_*.json"))
        if reports:
            return _record_path(reports[-1], run_dir)
    return _record_path(planned.report_dir, run_dir)


def _discover_phase_bundles(
    phase: str,
    run_dir: Path,
    phase_path: Path,
    started_epoch: float,
    command_records: Sequence[CommandRecord],
) -> list[str]:
    paths: list[Path] = []
    if phase == "saves":
        paths = sorted(phase_path.glob("**/failures/*.json"))
    elif phase in ("deep", "fresh"):
        paths = sorted(phase_path.rglob("fuzz_*.json"))
    elif phase == "api":
        for command in command_records:
            if command.name == "api-schema-fuzz" and command.report_path:
                resolved = _resolve_record_path(run_dir, command.report_path)
                if resolved.is_file():
                    paths.append(resolved)
    elif phase == "ui":
        monkey_root = REPO_ROOT / "fuzz_reports" / "monkey"
        if monkey_root.is_dir():
            for candidate in sorted(monkey_root.glob("*/failure.json")):
                try:
                    if candidate.stat().st_mtime >= started_epoch - 1.0:
                        paths.append(candidate)
                except OSError:
                    continue
    seen: set[str] = set()
    bundles: list[str] = []
    for path in paths:
        if not path.is_file():
            continue
        stored = _record_path(path, run_dir)
        if stored not in seen:
            seen.add(stored)
            bundles.append(stored)
    return bundles


def run_phase(
    phase: str, run_dir: Path, *, jobs: int, cap_seconds: float, dry_run: bool = False
) -> PhaseRecord:
    """Executes one phase sequentially and records its marker; one failure never aborts a run."""
    resolved_run = run_dir.resolve()
    path = phase_dir(resolved_run, phase)
    if not dry_run:
        shutil.rmtree(path, ignore_errors=True)
    path.mkdir(parents=True, exist_ok=True)
    started_text = _now_text()
    started_epoch = time.time()
    started_mono = time.monotonic()
    planned_commands = phase_commands(phase, resolved_run, jobs=jobs)

    if dry_run:
        dry_commands = [
            CommandRecord(
                name=planned.name,
                argv=list(planned.argv),
                cwd=_display_cwd(planned.cwd),
                env=dict(planned.env),
                exit_code=None,
                wall_seconds=0.0,
                capped=False,
            )
            for planned in planned_commands
        ]
        ended_text = _now_text()
        record = PhaseRecord(
            phase=phase,
            status="dry-run",
            exit_code=None,
            wall_seconds=0.0,
            started=started_text,
            ended=ended_text,
            report_path=None,
            games=None,
            steps=None,
            new_seen=None,
            commands=dry_commands,
            reason="dry-run: commands not executed",
        )
        write_skipped_record(path, record)
        return record

    if phase == "deep" and not any((resolved_run / "saves").rglob("*.db")):
        ended_text = _now_text()
        record = PhaseRecord(
            phase=phase,
            status="skipped",
            exit_code=None,
            wall_seconds=0.0,
            started=started_text,
            ended=ended_text,
            report_path=None,
            games=None,
            steps=None,
            new_seen=None,
            reason="no saved games from the saves phase",
        )
        write_skipped_record(path, record)
        return record

    for planned in planned_commands:
        if planned.report_dir is not None and _is_within(planned.report_dir, resolved_run):
            planned.report_dir.mkdir(parents=True, exist_ok=True)

    seen_before = read_seen_entries(resolved_run / SEEN_FILE)
    deadline = started_mono + max(0.0, cap_seconds)
    command_records: list[CommandRecord] = []
    log_paths: list[Path | None] = []
    total_commands = len(planned_commands)

    for index, planned in enumerate(planned_commands):
        phase_remaining = deadline - time.monotonic()
        remaining_commands = total_commands - index
        timeout = command_timeout_seconds(phase_remaining, remaining_commands)
        argv, env = _apply_budget(
            planned.argv, planned.env, planned.budget, timeout_seconds=timeout
        )
        if timeout <= 0.0:
            command_records.append(
                CommandRecord(
                    name=planned.name,
                    argv=argv,
                    cwd=_display_cwd(planned.cwd),
                    env=env,
                    exit_code=None,
                    wall_seconds=0.0,
                    capped=True,
                    error="not started: phase cap exhausted",
                )
            )
            log_paths.append(None)
            continue

        log_path = path / f"{index:02d}_{planned.name}.log"
        log_paths.append(log_path)
        started_command = time.monotonic()
        exit_code: int | None = None
        capped = False
        error: str | None = None
        full_env = {**os.environ, **env}
        try:
            with log_path.open("wb") as log_file:
                if os.name == "nt":
                    proc = subprocess.Popen(
                        argv,
                        cwd=str(planned.cwd),
                        env=full_env,
                        stdin=subprocess.DEVNULL,
                        stdout=log_file,
                        stderr=subprocess.STDOUT,
                        creationflags=int(getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)),
                    )
                else:
                    proc = subprocess.Popen(
                        argv,
                        cwd=str(planned.cwd),
                        env=full_env,
                        stdin=subprocess.DEVNULL,
                        stdout=log_file,
                        stderr=subprocess.STDOUT,
                        start_new_session=True,
                    )
                try:
                    exit_code = proc.wait(timeout=timeout)
                except subprocess.TimeoutExpired:
                    capped = True
                    _terminate_process(proc)
                    exit_code = proc.returncode
        except OSError as exc:
            error = f"{type(exc).__name__}: {exc}"
            exit_code = None
            log_path.write_text(f"launch failed: {error}\n", encoding="utf-8")
        wall_seconds = time.monotonic() - started_command
        log_text = (
            log_path.read_text(encoding="utf-8", errors="replace")
            if log_path.is_file()
            else ""
        )
        report_path = _command_report_path(planned, log_text, resolved_run)
        command_records.append(
            CommandRecord(
                name=planned.name,
                argv=argv,
                cwd=_display_cwd(planned.cwd),
                env=env,
                exit_code=exit_code,
                wall_seconds=round(wall_seconds, 3),
                capped=capped,
                log_path=_record_path(log_path, resolved_run),
                report_path=report_path,
                error=error,
            )
        )

    failed = any(
        record.error is not None and not record.capped
        or (not record.capped and record.exit_code not in (0, None))
        for record in command_records
    )
    any_capped = any(record.capped for record in command_records)
    status = "failed" if failed else "capped" if any_capped else "done"
    if status == "done":
        phase_exit: int | None = 0
    else:
        phase_exit = next(
            (
                record.exit_code
                for record in command_records
                if record.exit_code not in (0, None)
            ),
            None,
        )

    games: int | None = None
    steps: int | None = None
    if phase in BOT_PHASES:
        games = 0
        steps = 0
        for log_file_path in log_paths:
            if log_file_path is None or not log_file_path.is_file():
                continue
            text = log_file_path.read_text(encoding="utf-8", errors="replace")
            parsed_games, parsed_steps = parse_log_metrics(phase, text)
            games += parsed_games or 0
            steps += parsed_steps or 0

    new_seen: int | None = None
    if phase in BOT_PHASES:
        seen_after = read_seen_entries(resolved_run / SEEN_FILE)
        new_seen = len(seen_after - seen_before)

    components_never: list[str] = []
    components_reported = False
    if phase == "deep":
        component_files = sorted(path.rglob("components_never.txt"))
        if component_files:
            components_reported = True
            names: list[str] = []
            for component_file in component_files:
                names.extend(
                    line.strip()
                    for line in component_file.read_text(encoding="utf-8").splitlines()
                    if line.strip()
                )
            components_never = sorted(set(names))
        elif status == "done":
            components_reported = True

    if phase == "api":
        schema_report = next(
            (
                record.report_path
                for record in command_records
                if record.name == "api-schema-fuzz" and record.report_path
            ),
            None,
        )
        report_path_text = schema_report or _record_path(path, resolved_run)
    elif phase == "ui":
        report_path_text = _record_path(REPO_ROOT / "fuzz_reports" / "monkey", resolved_run)
    elif phase == "deep":
        report_path_text = _record_path(path / "dumps", resolved_run)
    else:
        report_path_text = _record_path(path, resolved_run)

    bundles = _discover_phase_bundles(
        phase, resolved_run, path, started_epoch, command_records
    )
    ended_text = _now_text()
    record = PhaseRecord(
        phase=phase,
        status=status,
        exit_code=phase_exit,
        wall_seconds=round(time.monotonic() - started_mono, 3),
        started=started_text,
        ended=ended_text,
        report_path=report_path_text,
        games=games,
        steps=steps,
        new_seen=new_seen,
        commands=command_records,
        bundles=bundles,
        components_never=components_never,
        components_reported=components_reported,
    )
    write_finished_marker(path, record)
    return record


def collect_findings(records: Sequence[PhaseRecord], run_dir: Path) -> list[Finding]:
    """Loads every recorded bundle of the phases and extracts its findings."""
    findings: list[Finding] = []
    for record in records:
        for stored in record.bundles:
            path = _resolve_record_path(run_dir, stored)
            try:
                raw: Any = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if not isinstance(raw, dict):
                continue
            findings.extend(
                findings_from_document(
                    raw,
                    bundle=stored,
                    repro_path=_command_path(path),
                    phase=record.phase,
                )
            )
    return findings


def latest_run_dir(run_root: Path) -> Path | None:
    if not run_root.is_dir():
        return None
    directories = sorted(
        (item for item in run_root.iterdir() if item.is_dir()), key=lambda item: item.name
    )
    return directories[-1] if directories else None


def new_run_dir(run_root: Path) -> Path:
    base = time.strftime("%Y-%m-%dT%H-%M-%S")
    candidate = run_root / base
    counter = 2
    while candidate.exists():
        candidate = run_root / f"{base}-{counter}"
        counter += 1
    candidate.mkdir(parents=True, exist_ok=True)
    return candidate


# --- CLI -------------------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="scripts/full_bot_test.py",
        description=(
            "Run the full bot test in capped phases and write a deduplicated SUMMARY.md "
            "(orchestrates the existing arena/fuzz/pytest/schema-fuzz/monkey tools)."
        ),
    )
    parser.add_argument(
        "--phases",
        default=None,
        help="comma list of phases to run (saves,deep,fresh,api,ui); default: all but ui",
    )
    parser.add_argument(
        "--ui",
        action="store_true",
        help="enable the ui (monkey Playwright) phase - off by default",
    )
    parser.add_argument(
        "--resume",
        action="store_true",
        help="reuse the latest run directory and skip phases with a finished marker",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="write SUMMARY.md with the planned commands without running any subprocess",
    )
    parser.add_argument("--jobs", type=int, default=DEFAULT_JOBS, help="worker processes")
    parser.add_argument(
        "--minutes-total",
        type=float,
        default=None,
        metavar="MIN",
        help="total wall-clock budget shared by all phases (default: each phase keeps its cap)",
    )
    for phase in ALL_PHASES:
        parser.add_argument(
            f"--cap-{phase}",
            type=float,
            default=DEFAULT_CAPS[phase],
            metavar="MIN",
            help=(
                f"wall-clock cap of the {phase} phase in minutes "
                f"(default {DEFAULT_CAPS[phase]:g})"
            ),
        )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        phases = select_phases(args.phases, ui=bool(args.ui))
    except ValueError as exc:
        parser.error(str(exc))
    if args.jobs < 1:
        parser.error("--jobs must be >= 1")
    if args.minutes_total is not None and args.minutes_total <= 0:
        parser.error("--minutes-total must be positive")
    caps: dict[str, float] = {}
    for phase in ALL_PHASES:
        value = float(getattr(args, f"cap_{phase}"))
        if value <= 0:
            parser.error(f"--cap-{phase} must be positive")
        caps[phase] = value

    if args.resume:
        existing = latest_run_dir(RUN_ROOT)
        run_dir = existing if existing is not None else new_run_dir(RUN_ROOT)
    else:
        run_dir = new_run_dir(RUN_ROOT)
    run_dir = run_dir.resolve()
    run_dir.mkdir(parents=True, exist_ok=True)

    if args.dry_run:
        for phase in phases:
            if args.resume and has_finished_marker(phase_dir(run_dir, phase)):
                continue
            run_phase(phase, run_dir, jobs=args.jobs, cap_seconds=0.0, dry_run=True)
    else:
        run_started = time.monotonic()
        for phase in phases_to_run(phases, run_dir, resume=bool(args.resume)):
            remaining = remaining_minutes(
                args.minutes_total, time.monotonic() - run_started
            )
            cap_seconds = effective_cap_seconds(caps[phase], remaining)
            if cap_seconds <= 0.0:
                path = phase_dir(run_dir, phase)
                path.mkdir(parents=True, exist_ok=True)
                now = _now_text()
                write_skipped_record(
                    path,
                    PhaseRecord(
                        phase=phase,
                        status="skipped",
                        exit_code=None,
                        wall_seconds=0.0,
                        started=now,
                        ended=now,
                        report_path=None,
                        games=None,
                        steps=None,
                        new_seen=None,
                        reason="minutes-total exhausted",
                    ),
                )
                continue
            try:
                run_phase(phase, run_dir, jobs=args.jobs, cap_seconds=cap_seconds)
            except Exception as exc:  # noqa: BLE001 - one phase must never abort the rest
                path = phase_dir(run_dir, phase)
                path.mkdir(parents=True, exist_ok=True)
                now = _now_text()
                write_skipped_record(
                    path,
                    PhaseRecord(
                        phase=phase,
                        status="failed",
                        exit_code=None,
                        wall_seconds=0.0,
                        started=now,
                        ended=now,
                        report_path=None,
                        games=None,
                        steps=None,
                        new_seen=None,
                        reason=f"runner error: {type(exc).__name__}: {exc}",
                    ),
                )

    records: list[PhaseRecord] = []
    for phase in phases:
        record = load_phase_record(phase_dir(run_dir, phase))
        if record is not None:
            records.append(record)
    findings = collect_findings(records, run_dir)
    summary = render_summary(records, findings)
    (run_dir / SUMMARY_FILE).write_text(summary, encoding="utf-8", newline="\n")
    print(f"Summary: {run_dir / SUMMARY_FILE}")
    return 1 if any(record.status == "failed" for record in records) else 0


if __name__ == "__main__":
    raise SystemExit(main())
