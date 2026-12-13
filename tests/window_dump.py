"""Decision-window snapshots for the crafted suites (T-0258).

The window KEY, the save format and the index format are the fuzzer's
(``tests/engine/fuzz.py``, ``--dump-windows``, T-0252). This module adds only what a pytest
suite needs on top of them and never derives a key of its own: it imports ``decision_window``,
``window_stem`` and ``write_window_save`` from the fuzzer, plus ``GameResult`` and
``write_window_index`` for the merge.

With ``CUSTODIAN_DUMP_WINDOWS=<dir>`` a scenario saves the game the first time it shows a
decision-window key as ``<dir>/flows/<window-stem>__<test-node>-<digest>-<worker>-<n>.db`` — a save
``POST /saves/load`` reads — and keeps its index entry in a sidecar under ``<dir>/flows/_windows/``.
The digest is taken from the FULL node id (the slug is cut at 60 characters and two tests can share
a prefix), ``worker`` is the xdist worker and ``n`` tells apart the several ``Flow``s a seeded retry
loop may build for one test, so no two sinks ever write the same file.

``python -m tests.window_dump <dir>`` merges the sidecars into ``<dir>/flows/index.json`` (the
``--dump-windows`` format, two saves per key, older snapshots of the directory folded in), reports
unreadable sidecars and snapshot failures into ``<dir>/flows/dump_errors.json`` and removes the
sidecars. Variable unset (or ``0``): nothing here reads or writes a file.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import sys
import time
from itertools import count
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

from fastapi import FastAPI

from src.core.game_state import GameState
from src.core.registry import StaticDataRegistry

ENV_VAR = "CUSTODIAN_DUMP_WINDOWS"
"""Environment variable naming the snapshot directory; unset (or ``0``) = dumping off."""

CONTENT = "flows"
"""Folder under the snapshot directory: the flows sit next to the fuzz content sets."""

META_DIR = "_windows"
"""Subfolder of index entries and errors (a sidecar per sink); the merge deletes it."""

ERRORS_FILE = "dump_errors.json"
"""Report of snapshot failures and unreadable sidecars, written by the merge."""

NODE_MAX = 60
"""Longest test-node slug in a file name; a digest of the FULL id keeps cut slugs apart."""

DIGEST_MAX = 8
"""Hex digits of the node-id digest in a file name (unique across a test session)."""

_SERIAL = count(1)
"""Per-process sink counter: several ``Flow``s can share one test node id (seeded retry loops)."""


def repo_root() -> Path:
    """Repository root (``tests/window_dump.py`` -> ``parents[1]``)."""
    return Path(__file__).resolve().parents[1]


def root_from_env() -> Path | None:
    """Snapshot directory from :data:`ENV_VAR`; a relative path is resolved against the repo.

    Only a real directory name enables dumping: empty and ``0`` keep the harness off.
    """
    raw = os.environ.get(ENV_VAR, "").strip()
    if not raw or raw == "0":
        return None
    path = Path(raw)
    return path if path.is_absolute() else repo_root() / path


def current_node() -> str:
    """The running test's full node id (pytest exports ``PYTEST_CURRENT_TEST``)."""
    node = os.environ.get("PYTEST_CURRENT_TEST", "")
    for phase in (" (call)", " (setup)", " (teardown)"):
        node = node.removesuffix(phase)
    return node or "scenario"


def node_slug(node: str) -> str:
    """Readable, filesystem-safe prefix of a node id (cut at :data:`NODE_MAX`)."""
    return re.sub(r"[^A-Za-z0-9._-]+", "-", node).strip("-")[:NODE_MAX] or "scenario"


def node_digest(node: str) -> str:
    """Digest of the FULL node id: two ids with the same 60-character slug stay distinct."""
    return hashlib.sha1(node.encode("utf-8")).hexdigest()[:DIGEST_MAX]


def _replace(staged: Path, target: Path, attempts: int = 20) -> None:
    """``os.replace`` with a short retry.

    Windows answers ``PermissionError`` while a scanner/antivirus still holds the freshly written
    file open (seen as 5 red scenarios in one run); the rename succeeds again within a few ms.
    """
    for attempt in range(attempts):
        try:
            os.replace(staged, target)
            return
        except PermissionError:
            if attempt == attempts - 1:
                raise
            time.sleep(0.02)


def _parse_key_suffix(key_suffix: str) -> list[tuple[str, str]]:
    """Parses a snapshot key suffix into ``(field, value)`` segments (T-0455, Attempt 2).

    A suffix is one or more ``field=value`` segments joined by ``|`` (leading/trailing
    pipes are tolerated); every segment is parsed fully into the key and the entry's
    ``segments``. Anything malformed - a segment without ``=``, an empty field or value,
    a second ``=``, whitespace, an empty segment, or a repeated field - raises
    ``ValueError`` before anything is written, so a typo can never silently produce a
    key that does not match its segments. The empty suffix parses to no segments.
    """
    cleaned = key_suffix.strip().strip("|").strip()
    if not cleaned:
        return []
    parts: list[tuple[str, str]] = []
    seen: set[str] = set()
    for raw in cleaned.split("|"):
        field, sep, value = raw.partition("=")
        if (
            not sep
            or not field
            or not value
            or "=" in value
            or any(char.isspace() for char in raw)
            or field in seen
        ):
            raise ValueError(
                f"malformed window key suffix segment {raw!r} in {key_suffix!r}: "
                "expected non-empty field=value segments joined by '|'"
            )
        seen.add(field)
        parts.append((field, value))
    return parts


class FlowWindows:
    """One ``Flow``'s window snapshots: first save per key, plus its index entries and errors.

    ``node`` is the FULL pytest node id (it goes into the index as ``scenario``); the file tag adds
    its digest, the xdist worker and a per-process serial, so no two sinks - in one test or in two
    workers - ever write the same save or sidecar.
    """

    def __init__(self, root: Path, node: str | None = None) -> None:
        self.root = root
        self.node = node if node is not None else current_node()
        self.serial = next(_SERIAL)
        worker = os.environ.get("PYTEST_XDIST_WORKER") or "local"
        self.tag = f"{node_slug(self.node)}-{node_digest(self.node)}-{worker}-{self.serial}"
        self.entries: dict[str, dict[str, Any]] = {}
        self.errors: list[dict[str, Any]] = []

    def snapshot(
        self, state: GameState, registry: StaticDataRegistry, *, step: int, app: FastAPI,
        key_suffix: str = "",
    ) -> None:
        """Saves ``state`` the first time this scenario shows its decision-window key.

        ``key_suffix`` (e.g. ``board=heavy-tokens``) appends its ``field=value``
        segment(s) - parsed and validated by :func:`_parse_key_suffix`, every segment
        landing in the key and in ``segments`` - giving this save a key of its own: the
        merge keeps the first two saves per key, so a special board state photographed
        under an ordinary key could be pruned in favour of two normal saves of the same
        window (T-0455). A suffix field that already names one of the window's own
        segments is rejected too. The default (empty) suffix leaves the key - and every
        existing caller's behaviour - unchanged.
        """
        from tests.engine.driver import BotTable
        from tests.engine.fuzz import decision_window, window_stem, write_window_save

        suffix_parts = _parse_key_suffix(key_suffix)
        window = decision_window(state, registry)
        if window is None:
            return
        clash = [field for field, _ in suffix_parts if field in window.segment]
        if clash:
            raise ValueError(
                f"window key suffix field(s) {clash} already in the window key {window.key!r}"
            )
        key = window.key + "".join(f"|{field}={value}" for field, value in suffix_parts)
        if key in self.entries:
            return
        segments = dict(window.segment)
        segments.update(suffix_parts)
        folder = self.root / CONTENT
        folder.mkdir(parents=True, exist_ok=True)
        name = f"{window_stem(key)}__{self.tag}.db"
        staged = folder / f".{name}.{os.getpid()}.tmp"
        try:
            # ``write_window_save`` reads the map meta off the table only when no ``meta`` is
            # given; a flow owns the app instead of a ``BotTable``, so a minimal holder reuses
            # that path. Written to a temp file and renamed: a reader never sees a partial save.
            write_window_save(
                staged, state, cast(BotTable, SimpleNamespace(app=app)),
                label=f"flow:window:{key}",
            )
            _replace(staged, folder / name)
        finally:
            staged.unlink(missing_ok=True)
        self.entries[key] = {
            "file": name,
            "seed": 0,
            "scenario": self.node,
            "factions": sorted(player.faction for player in state.players.values()),
            "seat": window.seats[0] if window.seats else None,
            "seats": list(window.seats),
            "step": step,
            "round": state.round_number,
            "phase": state.phase.value,
            "segments": segments,
            # ``content`` is the FOLDER the save lives in (the fuzzer groups its index by it), so
            # a flow row must name the flows folder - never the game's content set, or the merge
            # would write into (and prune) the official/PAX fuzz index.
            "content": CONTENT,
            "game_content": state.decks.content_set,
        }
        self.flush()

    def record_error(self, *, step: int, error: str) -> None:
        """Keeps a failed snapshot for the report; the scenario itself must stay green."""
        self.errors.append({
            "scenario": self.node,
            "step": step,
            "error": error[:500],
        })
        try:
            self.flush()
        except OSError:
            pass  # a lost error report may not fail the scenario it was meant to audit

    def flush(self) -> None:
        """Writes this sink's sidecar (entries + errors); rewritten per key, atomically."""
        folder = self.root / CONTENT / META_DIR
        folder.mkdir(parents=True, exist_ok=True)
        rows = [{"key": key, **entry} for key, entry in sorted(self.entries.items())]
        payload = {"scenario": self.node, "windows": rows, "errors": list(self.errors)}
        target = folder / f"{self.tag}.json"
        staged = folder / f".{self.tag}.json.{os.getpid()}.tmp"
        try:
            staged.write_text(
                json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
            )
            _replace(staged, target)
        finally:
            staged.unlink(missing_ok=True)


def _sidecars(root: Path) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Index entries and recorded errors from this and earlier flow runs.

    A truncated sidecar (a killed worker) is reported as an error, never raised: one broken file
    may not stop the merge of every other one.
    """
    folder = root / CONTENT
    entries: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = []
    for path in sorted((folder / META_DIR).glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            errors.append({
                "scenario": f"sidecar:{path.name}",
                "step": None,
                "error": f"unreadable sidecar: {exc}",
            })
            continue
        entries.extend(row for row in data.get("windows", []) if isinstance(row, dict))
        errors.extend(row for row in data.get("errors", []) if isinstance(row, dict))
    return entries, errors


def _index_entries(root: Path) -> list[dict[str, Any]]:
    """Entries already in ``<root>/flows/index.json`` (a re-run keeps keys it no longer reaches)."""
    path = root / CONTENT / "index.json"
    if not path.is_file():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    entries: list[dict[str, Any]] = []
    for key, entry in (data.get("keys") or {}).items():
        for variant in entry.get("variants") or []:
            if isinstance(variant, dict):
                entries.append({**variant, "key": key})
    return entries


def _write_errors(root: Path, errors: list[dict[str, Any]]) -> Path | None:
    """Writes (or clears) ``<root>/flows/dump_errors.json``."""
    path = root / CONTENT / ERRORS_FILE
    if not errors:
        path.unlink(missing_ok=True)
        return None
    path.write_text(
        json.dumps({"errors": errors}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )
    return path


def merge(root: Path) -> Path:
    """Builds ``<root>/flows/index.json`` from the sidecars and the previous index (T-0252 format).

    ``write_window_index`` keeps the first two saves per key and deletes the rest, so a key many
    scenarios reach still leaves two loadable games. Only rows of this content folder are merged -
    the fuzzer groups by ``content`` and prunes the folder's files, so a stray row naming
    ``official``/``pax`` would rewrite that run's index. The sidecars are removed afterwards.
    """
    from tests.engine.fuzz import GameResult, write_window_index

    sidecar_rows, errors = _sidecars(root)
    rows = [
        row for row in (*_index_entries(root), *sidecar_rows)
        if str(row.get("content") or CONTENT) == CONTENT
    ]
    results = [
        GameResult(
            seed=int(row.get("seed") or 0),
            factions=list(row.get("factions") or []),
            scenario=str(row.get("scenario") or ""),
            windows={str(row["key"]): {k: v for k, v in row.items() if k != "key"}},
        )
        for row in rows
        if row.get("key") and row.get("file")
    ]
    path = write_window_index(root, CONTENT, results)
    report = _write_errors(root, errors)
    if report is not None:
        print(f"{len(errors)} snapshot problem(s) -> {report}")
    shutil.rmtree(root / CONTENT / META_DIR, ignore_errors=True)
    return path


def main(argv: list[str] | None = None) -> int:
    """``python -m tests.window_dump [DIR]`` - merges the snapshots (DIR defaults to the env)."""
    args = sys.argv[1:] if argv is None else argv
    root = Path(args[0]) if args else root_from_env()
    if root is None:
        print(f"{ENV_VAR} is not set and no directory was given")
        return 2
    if args and not root.is_absolute():
        root = repo_root() / root
    print(merge(root))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
