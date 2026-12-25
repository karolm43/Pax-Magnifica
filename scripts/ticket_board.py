"""Live Ticket & Queue Board server for Custodian Engine.

Reads ``docs/tickets/QUEUE.md``, ``docs/tickets/T-*.md``, and
``docs/handoff/ACTIVE.md`` on demand and serves an interactive web dashboard
showing active queue order, ticket goals, statuses, dependencies, and
remaining counts.

Run:
    uv run python -m scripts.ticket_board
    # or via tickets.cmd on Windows
"""

from __future__ import annotations

import argparse
import json
import re
import socket
import subprocess
import tempfile
import threading
import webbrowser
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass
from datetime import datetime
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

REPO_ROOT = Path(__file__).resolve().parents[1]
TICKETS_DIR = REPO_ROOT / "docs" / "tickets"
QUEUE_FILE = TICKETS_DIR / "QUEUE.md"
HANDOFF_FILE = REPO_ROOT / "docs" / "handoff" / "ACTIVE.md"
UI_FILE = Path(__file__).resolve().with_name("ticket_board_ui.html")

TICKET_ID_RE = re.compile(r"\b(T-\d{4})\b")
TICKET_RANGE_RE = re.compile(r"\bT-(\d{4})\.\.T-(\d{4})\b")
LEADING_TICKET_RE = re.compile(r"^(T-\d{4}(?:\.\.T-\d{4})?)\b(.*)$")
BEFORE_CLAUSE_RE = re.compile(r"\bbefore\s+T-\d{4}(?:\.\.T-\d{4})?\b", re.IGNORECASE)
STATUS_TOKEN_RE = re.compile(r"^(open|in-progress|review|blocked|done)\b(.*)$", re.IGNORECASE)
BLOCK_HEADING_RE = re.compile(r"^(Block\s+\d+\s+notes.*)$")

STATUS_PRIORITY: dict[str, int] = {
    "in-progress": 0,
    "blocked": 1,
    "review": 2,
    "open": 3,
    "done": 4,
}

STATUS_PROGRESSION: dict[str, int] = {
    "open": 0,
    "in-progress": 1,
    "blocked": 2,
    "review": 3,
    "done": 4,
}

PATH_ALIASES: dict[str, str] = {
    "GS/": "frontend/src/domains/game-shell/components/GameScreen/",
    "BHD/": "frontend/src/domains/game-shell/components/BottomHandDock/",
    "TC/": "frontend/src/domains/game-shell/components/TurnControls/",
    "AP/": "frontend/src/domains/game-shell/components/ActivityPanel/",
    "KeyMoments/": "frontend/src/domains/game-shell/components/KeyMoments/",
    "offers/": "frontend/src/domains/offers/",
    "strategy/": "frontend/src/domains/strategy/",
}

ROOT_PREFIXES: tuple[str, ...] = (
    "src/",
    "tests/",
    "frontend/",
    "docs/",
    "scripts/",
    "assets/",
)

IGNORED_WORKTREE_FILES: frozenset[str] = frozenset({"scripts/ui_refactor_dev.mjs"})
BACKTICK_TOKEN_RE = re.compile(r"`([^`]+)`")
BRACE_GROUP_RE = re.compile(r"\{([^{}]+)\}")


@dataclass(frozen=True)
class WorktreeSnapshot:
    """Live git status and branch diff snapshot for a named-branch worktree."""

    path: Path
    name: str
    branch: str
    head: str
    is_main: bool
    dirty_files: tuple[str, ...] = ()
    ahead_files: tuple[str, ...] = ()
    latest_mtime: float | None = None


@dataclass(frozen=True)
class QueueEntry:
    """One parsed row from ``## Active Queue`` in ``QUEUE.md``."""

    ticket_id: str
    queue_index: int
    queue_summary: str
    queue_owner: str
    depends_raw: str
    depends_ids: tuple[str, ...]
    owns_raw: str
    queue_status: str
    queue_note: str


def _expand_ticket_ids(text: str, *, exclude: str | None = None) -> tuple[str, ...]:
    """Extract ordered, unique ``T-xxxx`` IDs from prose, expanding ``T-a..T-b`` ranges."""
    found: list[str] = []
    seen: set[str] = set()

    def _add(tid: str) -> None:
        if tid != exclude and tid not in seen:
            seen.add(tid)
            found.append(tid)

    # First expand explicit ranges like T-0563..T-0573 so order stays intact.
    range_spans: list[tuple[int, int]] = []
    for match in TICKET_RANGE_RE.finditer(text):
        range_spans.append((match.start(), match.end()))
        start_num = int(match.group(1))
        end_num = int(match.group(2))
        if start_num <= end_num and (end_num - start_num) <= 200:
            for num in range(start_num, end_num + 1):
                _add(f"T-{num:04d}")

    for match in TICKET_ID_RE.finditer(text):
        inside_range = any(s <= match.start() and match.end() <= e for s, e in range_spans)
        if not inside_range:
            _add(match.group(1))

    return tuple(found)


def _split_table_cells(line: str) -> list[str]:
    stripped = line.strip()
    if stripped.startswith("|"):
        stripped = stripped[1:]
    if stripped.endswith("|"):
        stripped = stripped[:-1]
    return [cell.strip() for cell in stripped.split("|")]


def _is_separator_row(cells: list[str]) -> bool:
    return bool(cells) and all(re.fullmatch(r":?-{3,}:?", cell) is not None for cell in cells)


def _parse_queue_status(raw: str) -> tuple[str, str]:
    text = raw.strip()
    match = STATUS_TOKEN_RE.match(text)
    if not match:
        return ("unknown", text)
    status = match.group(1).lower()
    note = match.group(2).strip()
    if note.startswith("(") and note.endswith(")"):
        note = note[1:-1].strip()
    return (status, note)


def _parse_depends_ids(depends_cell: str, *, exclude: str | None = None) -> tuple[str, ...]:
    """Extract prerequisite ticket IDs from the ``Depends on`` column."""
    stripped = depends_cell.strip()
    if not stripped or stripped == "-" or re.match(r"^-\s*[;(]", stripped):
        return ()
    cleaned = BEFORE_CLAUSE_RE.sub("", stripped)
    return _expand_ticket_ids(cleaned, exclude=exclude)


def parse_queue_markdown(
    text: str,
) -> tuple[dict[str, QueueEntry], dict[str, str], list[dict[str, str]]]:
    """Parse Active Queue entries, Parked reasons, and recent Block notes from ``QUEUE.md``."""
    active_entries: dict[str, QueueEntry] = {}
    parked: dict[str, str] = {}
    block_notes: list[dict[str, str]] = []

    section: str | None = None
    in_active_table = False
    in_parked_table = False
    queue_idx = 0

    current_note_title: str | None = None
    current_note_lines: list[str] = []

    def _flush_note() -> None:
        nonlocal current_note_title, current_note_lines
        if current_note_title is not None:
            body = "\n".join(current_note_lines).strip()
            if body:
                block_notes.append({"title": current_note_title, "body": body})
        current_note_title = None
        current_note_lines = []

    for raw_line in text.splitlines():
        line = raw_line.rstrip()
        stripped = line.strip()

        if stripped.startswith("## "):
            _flush_note()
            heading = stripped[3:].strip()
            in_active_table = False
            in_parked_table = False
            if heading.startswith("Active Queue"):
                section = "active"
            elif heading.startswith("Parked"):
                section = "parked"
            else:
                section = "other"
            continue

        if stripped.startswith("# "):
            _flush_note()
            section = "other"
            in_active_table = False
            in_parked_table = False
            continue

        if section == "active":
            if stripped.startswith("|"):
                _flush_note()
                cells = _split_table_cells(stripped)
                if _is_separator_row(cells):
                    continue
                if cells and cells[0].lower() == "ticket":
                    in_active_table = True
                    continue
                if in_active_table and len(cells) >= 5:
                    ticket_cell = cells[0]
                    owner_cell = cells[1]
                    depends_cell = cells[2]
                    owns_cell = cells[3]
                    # Some rows in QUEUE.md accidentally include an empty extra cell before status.
                    status_cell = cells[-1]
                    q_status, q_note = _parse_queue_status(status_cell)
                    lead_match = LEADING_TICKET_RE.match(ticket_cell.strip())
                    if not lead_match:
                        continue
                    ids = _expand_ticket_ids(lead_match.group(1))
                    if not ids:
                        continue
                    summary = lead_match.group(2).strip(" -:–—")
                    for tid in ids:
                        queue_idx += 1
                        deps = _parse_depends_ids(depends_cell, exclude=tid)
                        active_entries[tid] = QueueEntry(
                            ticket_id=tid,
                            queue_index=queue_idx,
                            queue_summary=summary,
                            queue_owner=owner_cell,
                            depends_raw=depends_cell,
                            depends_ids=deps,
                            owns_raw=owns_cell,
                            queue_status=q_status,
                            queue_note=q_note,
                        )
                continue

            in_active_table = False
            note_match = BLOCK_HEADING_RE.match(stripped)
            if note_match:
                _flush_note()
                current_note_title = note_match.group(1)
                current_note_lines = []
            elif current_note_title is not None:
                current_note_lines.append(line)

        elif section == "parked" and stripped.startswith("|"):
            cells = _split_table_cells(stripped)
            if _is_separator_row(cells):
                continue
            if cells and cells[0].lower() == "ticket":
                in_parked_table = True
                continue
            if in_parked_table and len(cells) >= 2:
                reason = cells[1]
                for tid in _expand_ticket_ids(cells[0]):
                    parked[tid] = reason

    _flush_note()
    return active_entries, parked, block_notes[:4]


def _parse_ticket_file(path: Path) -> dict[str, Any]:
    """Parse one ``T-xxxx-*.md`` ticket file into frontmatter fields and sections."""
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    fields: dict[str, str] = {}
    body_lines = lines

    if lines and lines[0].strip() == "---":
        try:
            end_idx = lines.index("---", 1)
            for line in lines[1:end_idx]:
                key, sep, value = line.partition(":")
                if sep:
                    fields[key.strip()] = value.strip()
            body_lines = lines[end_idx + 1 :]
        except ValueError:
            pass

    sections: dict[str, str] = {}
    current_heading: str | None = None
    buffer: list[str] = []

    def _commit() -> None:
        if current_heading is not None:
            sections[current_heading] = "\n".join(buffer).strip()

    for line in body_lines:
        if line.startswith("## "):
            _commit()
            current_heading = line[3:].strip()
            buffer = []
        elif current_heading is not None:
            buffer.append(line)
    _commit()

    file_id = fields.get("id", "")
    if not file_id:
        match = TICKET_ID_RE.search(path.name)
        file_id = match.group(1) if match else path.stem

    return {
        "id": file_id,
        "filename": path.name,
        "path": f"docs/tickets/{path.name}",
        "title": fields.get("title", path.stem),
        "file_status": fields.get("status", "unknown").lower(),
        "owner": fields.get("owner", "unknown"),
        "scope": fields.get("scope", "unknown"),
        "created": fields.get("created", ""),
        "goal": sections.get("Goal", ""),
        "context": sections.get("Context", ""),
        "steps": sections.get("Steps", ""),
        "done_when": sections.get("Done when", ""),
        "qa": sections.get("QA", ""),
        "out_of_scope": sections.get("Out of scope", ""),
        "question": sections.get("Question", ""),
        "result": sections.get("Result", ""),
        "progress": sections.get("Progress", ""),
    }


def _normalize_git_path(raw: str) -> str:
    text = raw.strip()
    if " -> " in text:
        text = text.split(" -> ", 1)[1].strip()
    if len(text) >= 2 and text[0] == '"' and text[-1] == '"':
        text = text[1:-1]
    return text.replace("\\", "/")


def _run_git(cwd: Path, *args: str) -> str | None:
    create_no_window = int(getattr(subprocess, "CREATE_NO_WINDOW", 0))
    try:
        proc = subprocess.run(
            ["git", "-C", str(cwd), "--no-optional-locks", *args],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=4,
            creationflags=create_no_window,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if proc.returncode != 0:
        return None
    return proc.stdout


def _parse_worktree_porcelain(text: str, repo_root: Path) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    current: dict[str, Any] = {}

    def _flush() -> None:
        if current.get("path"):
            entries.append(dict(current))
        current.clear()

    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            _flush()
            continue
        if stripped.startswith("worktree "):
            current["path"] = Path(stripped[9:].strip())
        elif stripped.startswith("HEAD "):
            current["head"] = stripped[5:].strip()
        elif stripped.startswith("branch "):
            ref = stripped[7:].strip()
            current["branch"] = ref.removeprefix("refs/heads/")
        elif stripped == "detached":
            current["detached"] = True

    _flush()

    resolved_root = repo_root.resolve()
    for idx, entry in enumerate(entries):
        try:
            is_main = entry["path"].resolve() == resolved_root
        except OSError:
            is_main = idx == 0
        entry["is_main"] = is_main
    return entries


def _inspect_single_worktree(
    entry: dict[str, Any],
    *,
    main_head: str,
) -> WorktreeSnapshot | None:
    wt_path: Path = entry["path"]
    if not wt_path.exists():
        return None

    status_out = _run_git(wt_path, "status", "--porcelain", "--untracked-files=normal")
    dirty: list[str] = []
    if status_out:
        for raw_line in status_out.splitlines():
            if len(raw_line) < 4:
                continue
            rel = _normalize_git_path(raw_line[3:])
            if rel:
                dirty.append(rel)

    ahead: list[str] = []
    if main_head and not entry["is_main"]:
        diff_out = _run_git(wt_path, "diff", "--name-only", f"{main_head}...HEAD")
        if diff_out:
            for raw_line in diff_out.splitlines():
                rel = _normalize_git_path(raw_line)
                if rel:
                    ahead.append(rel)

    latest_mtime: float | None = None
    for rel in dirty:
        if rel in IGNORED_WORKTREE_FILES:
            continue
        candidate = wt_path / rel.rstrip("/")
        try:
            mtime = candidate.stat().st_mtime
        except OSError:
            continue
        if latest_mtime is None or mtime > latest_mtime:
            latest_mtime = mtime

    return WorktreeSnapshot(
        path=wt_path,
        name=wt_path.name,
        branch=str(entry.get("branch") or ""),
        head=str(entry.get("head") or ""),
        is_main=bool(entry["is_main"]),
        dirty_files=tuple(dirty),
        ahead_files=tuple(ahead),
        latest_mtime=latest_mtime,
    )


def collect_worktree_snapshots(repo_root: Path = REPO_ROOT) -> list[WorktreeSnapshot]:
    """Discover active named-branch git worktrees and their uncommitted/ahead files."""
    porcelain = _run_git(repo_root, "worktree", "list", "--porcelain")
    if not porcelain:
        return []

    raw_entries = _parse_worktree_porcelain(porcelain, repo_root)
    if not raw_entries:
        return []

    main_head = ""
    for entry in raw_entries:
        if entry["is_main"]:
            main_head = str(entry.get("head") or "")
            break

    temp_root = Path(tempfile.gettempdir()).resolve()
    candidates: list[dict[str, Any]] = []
    for entry in raw_entries:
        if entry["is_main"]:
            continue
        if entry.get("detached") or not entry.get("branch"):
            continue
        wt_path: Path = entry["path"]
        try:
            resolved = wt_path.resolve()
            if resolved == temp_root or temp_root in resolved.parents:
                continue
        except OSError:
            continue
        candidates.append(entry)

    if not candidates:
        return []

    with ThreadPoolExecutor(max_workers=min(8, len(candidates))) as pool:
        results = list(
            pool.map(lambda e: _inspect_single_worktree(e, main_head=main_head), candidates)
        )
    return [snap for snap in results if snap is not None]


def _expand_braces(pattern: str) -> list[str]:
    match = BRACE_GROUP_RE.search(pattern)
    if not match:
        return [pattern]
    prefix = pattern[: match.start()]
    suffix = pattern[match.end() :]
    expanded: list[str] = []
    for part in match.group(1).split(","):
        for tail in _expand_braces(suffix):
            expanded.append(f"{prefix}{part.strip()}{tail}")
    return expanded


def _expand_owns_globs(owns_raw: str) -> list[str]:
    if not owns_raw or owns_raw.strip() == "-":
        return []
    tokens = BACKTICK_TOKEN_RE.findall(owns_raw)
    patterns: list[str] = []
    for raw_tok in tokens:
        tok = raw_tok.strip().lstrip("+").replace("\\", "/")
        if not tok or ("/" not in tok and "*" not in tok and "." not in tok):
            continue
        for alias, target in PATH_ALIASES.items():
            if tok.startswith(alias):
                tok = target + tok[len(alias) :]
                break
        patterns.extend(_expand_braces(tok))
    return patterns


def _glob_to_regex(pattern: str) -> re.Pattern[str]:
    parts: list[str] = []
    i = 0
    n = len(pattern)
    while i < n:
        if pattern[i : i + 2] == "**":
            if i + 2 < n and pattern[i + 2] == "/":
                parts.append("(?:.+/)?")
                i += 3
            else:
                parts.append(".*")
                i += 2
        elif pattern[i] == "*":
            parts.append("[^/]*")
            i += 1
        elif pattern[i] == "?":
            parts.append("[^/]")
            i += 1
        else:
            parts.append(re.escape(pattern[i]))
            i += 1

    body = "".join(parts)
    if pattern.startswith(ROOT_PREFIXES):
        return re.compile(f"^{body}$")
    return re.compile(f"(?:^|/){body}$")


def _count_matching_files(owns_raw: str, files: list[str]) -> int:
    patterns = _expand_owns_globs(owns_raw)
    if not patterns or not files:
        return 0
    regexes = [_glob_to_regex(pat) for pat in patterns]
    matched = 0
    for rel in files:
        probe = rel.rstrip("/")
        if any(rx.match(probe) for rx in regexes):
            matched += 1
    return matched


def _format_mtime(mtime: float | None) -> str:
    if mtime is None:
        return ""
    return datetime.fromtimestamp(mtime).strftime("%Y-%m-%d %H:%M:%S")


def build_board_payload(
    *,
    tickets_dir: Path = TICKETS_DIR,
    queue_file: Path = QUEUE_FILE,
    handoff_file: Path = HANDOFF_FILE,
    worktree_snapshots: list[WorktreeSnapshot] | None = None,
) -> dict[str, Any]:
    """Assemble the complete JSON payload for the Ticket & Queue Board."""
    queue_text = queue_file.read_text(encoding="utf-8-sig") if queue_file.exists() else ""
    active_entries, parked_map, block_notes = parse_queue_markdown(queue_text)

    raw_tickets: dict[str, dict[str, Any]] = {}
    for path in sorted(tickets_dir.glob("T-*.md")):
        if path.is_file():
            parsed = _parse_ticket_file(path)
            raw_tickets[parsed["id"]] = parsed

    if worktree_snapshots is None:
        worktree_snapshots = (
            collect_worktree_snapshots(REPO_ROOT) if tickets_dir == TICKETS_DIR else []
        )

    # Map live worktree activity (explicit ticket edits and file-ownership matches).
    wt_ticket_overrides: dict[str, list[dict[str, Any]]] = {}
    active_worktrees_summary: list[dict[str, Any]] = []

    for snap in worktree_snapshots:
        if snap.is_main:
            continue
        touched_all = list(dict.fromkeys([*snap.dirty_files, *snap.ahead_files]))
        dirty_code = [
            f
            for f in snap.dirty_files
            if not f.startswith("docs/tickets/") and f not in IGNORED_WORKTREE_FILES
        ]
        ahead_code = [
            f
            for f in snap.ahead_files
            if not f.startswith("docs/tickets/") and f not in IGNORED_WORKTREE_FILES
        ]
        touched_ticket_paths = [
            f
            for f in touched_all
            if f.startswith("docs/tickets/T-") and f.endswith(".md")
        ]

        explicit_tids: list[str] = []
        for rel in touched_ticket_paths:
            wt_file = snap.path / rel
            if not wt_file.is_file():
                continue
            parsed_wt = _parse_ticket_file(wt_file)
            tid = parsed_wt["id"]
            explicit_tids.append(tid)
            wt_entry = {
                "name": snap.name,
                "branch": snap.branch,
                "path": str(snap.path),
                "ticket_status": parsed_wt["file_status"],
                "dirty_count": len(dirty_code),
                "ahead_count": len(ahead_code),
                "changed_files": dirty_code[:20] if dirty_code else ahead_code[:20],
                "inferred_from_files": False,
                "last_activity": _format_mtime(snap.latest_mtime),
                "latest_mtime": snap.latest_mtime or 0.0,
                "parsed_ticket": parsed_wt,
            }
            wt_ticket_overrides.setdefault(tid, []).append(wt_entry)

        inferred_tids: list[str] = []
        if not explicit_tids and dirty_code:
            best_score = 0
            best_tids: list[str] = []
            for tid, entry in active_entries.items():
                if tid in parked_map:
                    continue
                base_data = raw_tickets.get(tid)
                base_status = (
                    base_data["file_status"] if base_data is not None else entry.queue_status
                )
                if base_status == "done":
                    continue
                score = _count_matching_files(entry.owns_raw, dirty_code)
                if score > best_score:
                    best_score = score
                    best_tids = [tid]
                elif score > 0 and score == best_score:
                    best_tids.append(tid)

            for tid in best_tids:
                inferred_tids.append(tid)
                wt_entry = {
                    "name": snap.name,
                    "branch": snap.branch,
                    "path": str(snap.path),
                    "ticket_status": "in-progress",
                    "dirty_count": len(dirty_code),
                    "ahead_count": len(ahead_code),
                    "changed_files": dirty_code[:20],
                    "inferred_from_files": True,
                    "last_activity": _format_mtime(snap.latest_mtime),
                    "latest_mtime": snap.latest_mtime or 0.0,
                    "parsed_ticket": None,
                }
                wt_ticket_overrides.setdefault(tid, []).append(wt_entry)

        linked_tids = explicit_tids or inferred_tids
        if linked_tids or dirty_code or ahead_code:
            active_worktrees_summary.append(
                {
                    "name": snap.name,
                    "branch": snap.branch,
                    "path": str(snap.path),
                    "ticket_ids": linked_tids,
                    "dirty_count": len(dirty_code),
                    "ahead_count": len(ahead_code),
                    "last_activity": _format_mtime(snap.latest_mtime),
                    "inferred": bool(inferred_tids and not explicit_tids),
                }
            )

    # Merge queue metadata, main ticket files, and live worktree updates.
    all_ids = sorted(
        set(raw_tickets.keys()) | set(active_entries.keys()) | set(wt_ticket_overrides.keys())
    )
    merged: list[dict[str, Any]] = []
    effective_statuses: dict[str, str] = {}
    titles_by_id: dict[str, str] = {}

    for tid in all_ids:
        file_data = raw_tickets.get(tid)
        q_entry = active_entries.get(tid)
        parked_reason = parked_map.get(tid, "")
        wt_matches = wt_ticket_overrides.get(tid, [])

        primary_wt: dict[str, Any] | None = None
        if wt_matches:
            primary_wt = max(
                wt_matches,
                key=lambda w: (
                    0 if w["inferred_from_files"] else 1,
                    STATUS_PROGRESSION.get(str(w["ticket_status"]), -1),
                    float(w["latest_mtime"]),
                ),
            )
            if primary_wt["parsed_ticket"] is not None:
                file_data = primary_wt["parsed_ticket"]

        inferred_in_progress = False
        if file_data is not None:
            status = file_data["file_status"]
            title = file_data["title"]
            owner = file_data["owner"]
        else:
            status = q_entry.queue_status if q_entry else "unknown"
            title = q_entry.queue_summary if q_entry else tid
            owner = q_entry.queue_owner if q_entry else "unknown"

        q_status = q_entry.queue_status if q_entry else ""
        if status == "open" and q_status in ("in-progress", "review", "blocked", "done"):
            status = q_status

        if status == "open" and primary_wt is not None and primary_wt["inferred_from_files"]:
            status = "in-progress"
            inferred_in_progress = True

        status_mismatch = bool(
            q_entry and file_data and q_status != "unknown" and q_status != status
        )

        effective_statuses[tid] = status
        titles_by_id[tid] = title

        wt_public = [
            {
                "name": w["name"],
                "branch": w["branch"],
                "path": w["path"],
                "ticket_status": w["ticket_status"],
                "dirty_count": w["dirty_count"],
                "ahead_count": w["ahead_count"],
                "changed_files": w["changed_files"],
                "inferred_from_files": w["inferred_from_files"],
                "last_activity": w["last_activity"],
            }
            for w in wt_matches
        ]

        merged.append(
            {
                "id": tid,
                "filename": file_data["filename"] if file_data else "",
                "path": file_data["path"] if file_data else "",
                "title": title,
                "status": status,
                "queue_status": q_status,
                "status_mismatch": status_mismatch,
                "inferred_in_progress": inferred_in_progress,
                "worktrees": wt_public,
                "last_activity": primary_wt["last_activity"] if primary_wt else "",
                "owner": owner,
                "queue_owner": q_entry.queue_owner if q_entry else "",
                "scope": file_data["scope"] if file_data else "unknown",
                "created": file_data["created"] if file_data else "",
                "in_active_queue": q_entry is not None,
                "queue_index": q_entry.queue_index if q_entry else None,
                "queue_summary": q_entry.queue_summary if q_entry else "",
                "queue_note": q_entry.queue_note if q_entry else "",
                "depends_raw": q_entry.depends_raw if q_entry else "",
                "depends_ids": list(q_entry.depends_ids) if q_entry else [],
                "owns_raw": q_entry.owns_raw if q_entry else "",
                "parked": tid in parked_map,
                "parked_reason": parked_reason,
                "goal": file_data["goal"] if file_data else "",
                "context": file_data["context"] if file_data else "",
                "steps": file_data["steps"] if file_data else "",
                "done_when": file_data["done_when"] if file_data else "",
                "qa": file_data["qa"] if file_data else "",
                "out_of_scope": file_data["out_of_scope"] if file_data else "",
                "question": file_data["question"] if file_data else "",
                "result": file_data["result"] if file_data else "",
                "progress": file_data["progress"] if file_data else "",
            }
        )

    # Resolve dependency statuses and runnable readiness.
    for item in merged:
        dep_details: list[dict[str, str]] = []
        all_deps_done = True
        for dep_id in item["depends_ids"]:
            dep_status = effective_statuses.get(dep_id, "unknown")
            if dep_status != "done":
                all_deps_done = False
            dep_details.append(
                {
                    "id": dep_id,
                    "status": dep_status,
                    "title": titles_by_id.get(dep_id, ""),
                }
            )
        item["dependencies"] = dep_details
        item["runnable"] = (
            item["status"] == "open"
            and not item["parked"]
            and item["in_active_queue"]
            and all_deps_done
        )

    # Compute summary statistics.
    by_status: dict[str, int] = {
        "open": 0,
        "in-progress": 0,
        "review": 0,
        "blocked": 0,
        "done": 0,
    }
    by_owner_remaining: dict[str, int] = {}
    by_scope_remaining: dict[str, int] = {}
    active_total = 0
    active_done = 0
    active_remaining = 0
    active_open = 0
    active_in_progress = 0
    active_review = 0
    active_blocked = 0
    runnable_count = 0
    waiting_deps_count = 0
    parked_count = 0

    for item in merged:
        st = item["status"]
        if st in by_status:
            by_status[st] += 1
        if item["parked"]:
            parked_count += 1
        if item["in_active_queue"] and not item["parked"]:
            active_total += 1
            if st == "done":
                active_done += 1
            else:
                active_remaining += 1
                owner = item["owner"]
                scope = item["scope"]
                by_owner_remaining[owner] = by_owner_remaining.get(owner, 0) + 1
                by_scope_remaining[scope] = by_scope_remaining.get(scope, 0) + 1
                if st == "open":
                    active_open += 1
                    if item["runnable"]:
                        runnable_count += 1
                    else:
                        waiting_deps_count += 1
                elif st == "in-progress":
                    active_in_progress += 1
                elif st == "review":
                    active_review += 1
                elif st == "blocked":
                    active_blocked += 1

    handoff_text = handoff_file.read_text(encoding="utf-8-sig") if handoff_file.exists() else ""

    return {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "summary": {
            "total_tickets": len(merged),
            "done": by_status["done"],
            "active_total": active_total,
            "active_done": active_done,
            "active_remaining": active_remaining,
            "active_open": active_open,
            "active_in_progress": active_in_progress,
            "active_review": active_review,
            "active_blocked": active_blocked,
            "runnable": runnable_count,
            "waiting_deps": waiting_deps_count,
            "parked": parked_count,
            "by_status": by_status,
            "by_owner_remaining": dict(
                sorted(by_owner_remaining.items(), key=lambda kv: (-kv[1], kv[0]))
            ),
            "by_scope_remaining": dict(
                sorted(by_scope_remaining.items(), key=lambda kv: (-kv[1], kv[0]))
            ),
        },
        "tickets": merged,
        "active_worktrees": active_worktrees_summary,
        "handoff": {
            "exists": bool(handoff_text.strip()),
            "content": handoff_text,
        },
        "block_notes": block_notes,
        "status_priority": STATUS_PRIORITY,
    }


def make_handler(
    *,
    tickets_dir: Path = TICKETS_DIR,
    queue_file: Path = QUEUE_FILE,
    handoff_file: Path = HANDOFF_FILE,
    ui_file: Path = UI_FILE,
) -> type[BaseHTTPRequestHandler]:
    """Create an HTTP request handler bound to the given repository paths."""

    class TicketBoardHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            # Silence default per-request stderr spam from BaseHTTPRequestHandler.
            return

        def _send_bytes(self, status: HTTPStatus, content_type: str, data: bytes) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            if parsed.path in ("/", "/index.html"):
                if not ui_file.exists():
                    self._send_bytes(
                        HTTPStatus.NOT_FOUND,
                        "text/plain; charset=utf-8",
                        b"ticket_board_ui.html not found",
                    )
                    return
                html = ui_file.read_bytes()
                self._send_bytes(HTTPStatus.OK, "text/html; charset=utf-8", html)
                return

            if parsed.path == "/api/board":
                payload = build_board_payload(
                    tickets_dir=tickets_dir,
                    queue_file=queue_file,
                    handoff_file=handoff_file,
                )
                body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
                self._send_bytes(HTTPStatus.OK, "application/json; charset=utf-8", body)
                return

            if parsed.path == "/api/health":
                body = json.dumps({"ok": True}).encode("utf-8")
                self._send_bytes(HTTPStatus.OK, "application/json; charset=utf-8", body)
                return

            self._send_bytes(HTTPStatus.NOT_FOUND, "text/plain; charset=utf-8", b"Not found")

    return TicketBoardHandler


def _is_port_open(host: str, port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.4)
        return sock.connect_ex((host, port)) == 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Custodian Engine Ticket & Queue Board")
    parser.add_argument("--host", default="127.0.0.1", help="Bind address (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8765, help="Port to listen on (default: 8765)")
    parser.add_argument(
        "--no-open",
        action="store_true",
        help="Do not open the browser automatically",
    )
    args = parser.parse_args(argv)

    url = f"http://{args.host}:{args.port}/"

    if args.port != 0 and _is_port_open(args.host, args.port):
        print(f"Ticket Board already running at {url}")
        if not args.no_open:
            webbrowser.open(url)
        return 0

    handler = make_handler()
    server = ThreadingHTTPServer((args.host, args.port), handler)
    actual_port = server.server_address[1]
    actual_url = f"http://{args.host}:{actual_port}/"

    print(f"Custodian Ticket Board running at {actual_url}")
    print("Press Ctrl+C to stop.")

    if not args.no_open:
        threading.Timer(0.35, lambda: webbrowser.open(actual_url)).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping Ticket Board.")
    finally:
        server.server_close()

    return 0


# Keep exports for type checking / tests.
__all__ = [
    "QueueEntry",
    "WorktreeSnapshot",
    "asdict",
    "build_board_payload",
    "collect_worktree_snapshots",
    "make_handler",
    "parse_queue_markdown",
]

if __name__ == "__main__":
    raise SystemExit(main())
