"""Tests for the Ticket & Queue Board server and markdown parsers."""

from __future__ import annotations

import json
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.request import urlopen

from scripts.ticket_board import (
    WorktreeSnapshot,
    _parse_worktree_porcelain,
    build_board_payload,
    make_handler,
    parse_queue_markdown,
)


def _write_ticket(
    tickets_dir: Path,
    tid: str,
    slug: str,
    *,
    status: str,
    owner: str = "builder",
    scope: str = "backend",
    goal: str = "Deliver feature.",
    question: str = "",
) -> None:
    q_section = f"\n## Question\n\n{question}\n" if question else ""
    (tickets_dir / f"{tid}-{slug}.md").write_text(
        f"""---
id: {tid}
title: Ticket {tid} title
status: {status}
owner: {owner}
scope: {scope}
created: 2026-12-16
---

## Goal

{goal}

## Context

Read `src/core/example.py`.

## Steps

1. Edit something.

## Done when

- Works.

## QA

```bash
uv run pytest -q tests/test_ticket_board.py
```

## Out of scope

- Nothing.
{q_section}""",
        encoding="utf-8",
    )


def test_parse_queue_handles_ranges_extra_pipes_and_parked() -> None:
    md = """## Active Queue

| Ticket | Owner | Depends on | Owns (files) | Status |
|---|---|---|---|---|
| T-0001 first item | builder | - | `src/a.py` | done |
| T-0002..T-0004 range batch | builder | T-0001 | `src/b.py` | | done (note) |
| T-0005 ready item | designer | T-0002..T-0003, before T-0009 | `src/c.tsx` | open |
| T-0008 mention T-0005 in title | scribe | - ; runs BEFORE T-0005 | `docs/x.md` | done |

Block 1 notes (director):
- Keep lanes separate.

## Parked (user decision)

| Ticket | Why parked |
|---|---|
| T-0006, T-0007 polish | later |
"""
    active, parked, notes = parse_queue_markdown(md)

    assert active["T-0001"].queue_status == "done"
    assert active["T-0003"].queue_status == "done"
    assert active["T-0003"].queue_note == "note"
    assert active["T-0005"].queue_status == "open"
    assert active["T-0005"].depends_ids == ("T-0002", "T-0003")
    assert active["T-0008"].depends_ids == ()
    assert parked == {"T-0006": "later", "T-0007": "later"}
    assert len(notes) == 1
    assert "Keep lanes separate." in notes[0]["body"]


def test_build_board_payload_computes_runnable_and_blocked(tmp_path: Path) -> None:
    tickets_dir = tmp_path / "docs" / "tickets"
    handoff_file = tmp_path / "docs" / "handoff" / "ACTIVE.md"
    tickets_dir.mkdir(parents=True)
    handoff_file.parent.mkdir(parents=True)
    handoff_file.write_text("## Stan\nAll good.\n", encoding="utf-8")

    _write_ticket(tickets_dir, "T-0001", "done-one", status="done")
    _write_ticket(
        tickets_dir,
        "T-0002",
        "ready-one",
        status="open",
        owner="designer",
        scope="frontend",
        goal="Restyle panel.",
    )
    _write_ticket(
        tickets_dir,
        "T-0003",
        "blocked-one",
        status="blocked",
        question="Pick option A or B?",
    )
    _write_ticket(tickets_dir, "T-0004", "waiting-one", status="open")
    _write_ticket(tickets_dir, "T-0005", "parked-one", status="open")

    queue_file = tickets_dir / "QUEUE.md"
    queue_file.write_text(
        """## Active Queue

| Ticket | Owner | Depends on | Owns (files) | Status |
|---|---|---|---|---|
| T-0001 done item | builder | - | `a.py` | done |
| T-0002 ready item | designer | T-0001 | `b.tsx` | open |
| T-0003 blocked item | builder | T-0001 | `c.py` | blocked |
| T-0004 waiting item | builder | T-0002 | `d.py` | open |

## Parked

| Ticket | Why parked |
|---|---|
| T-0005 parked item | deferred |
""",
        encoding="utf-8",
    )

    payload = build_board_payload(
        tickets_dir=tickets_dir,
        queue_file=queue_file,
        handoff_file=handoff_file,
    )

    summary = payload["summary"]
    assert summary["total_tickets"] == 5
    assert summary["active_total"] == 4
    assert summary["active_done"] == 1
    assert summary["active_remaining"] == 3
    assert summary["runnable"] == 1
    assert summary["waiting_deps"] == 1
    assert summary["active_blocked"] == 1
    assert summary["parked"] == 1
    assert summary["by_owner_remaining"] == {"builder": 2, "designer": 1}

    by_id = {item["id"]: item for item in payload["tickets"]}
    assert by_id["T-0002"]["runnable"] is True
    assert by_id["T-0002"]["goal"] == "Restyle panel."
    assert by_id["T-0004"]["runnable"] is False
    assert by_id["T-0003"]["question"] == "Pick option A or B?"
    assert by_id["T-0005"]["parked"] is True


def test_build_board_payload_merges_worktrees_and_queue_in_progress(tmp_path: Path) -> None:
    tickets_dir = tmp_path / "docs" / "tickets"
    handoff_file = tmp_path / "docs" / "handoff" / "ACTIVE.md"
    tickets_dir.mkdir(parents=True)
    handoff_file.parent.mkdir(parents=True)
    handoff_file.write_text("", encoding="utf-8")

    _write_ticket(tickets_dir, "T-0001", "explicit-wt", status="open")
    _write_ticket(
        tickets_dir,
        "T-0002",
        "inferred-wt",
        status="open",
        owner="designer",
        scope="frontend",
    )
    _write_ticket(tickets_dir, "T-0003", "queue-progress", status="open")
    _write_ticket(tickets_dir, "T-0004", "idle-wt", status="open")

    queue_file = tickets_dir / "QUEUE.md"
    queue_file.write_text(
        """## Active Queue

| Ticket | Owner | Depends on | Owns (files) | Status |
|---|---|---|---|---|
| T-0001 explicit worktree | builder | - | `src/api/{app,seats}.py` | open |
| T-0002 inferred worktree | designer | - | `GS/Log*`, `frontend/src/domains/player/**` | open |
| T-0003 queue progress | builder | - | `src/core/foo.py` | in-progress |
| T-0004 untouched idle | builder | - | `src/core/bar.py` | open |
""",
        encoding="utf-8",
    )

    wt_explicit = tmp_path / "pax-explicit"
    (wt_explicit / "docs" / "tickets").mkdir(parents=True)
    _write_ticket(
        wt_explicit / "docs" / "tickets",
        "T-0001",
        "explicit-wt",
        status="blocked",
        question="Pick A or B?",
    )

    wt_inferred = tmp_path / "pax-inferred"
    wt_inferred.mkdir(parents=True)
    wt_idle = tmp_path / "pax-idle"
    wt_idle.mkdir(parents=True)

    snapshots = [
        WorktreeSnapshot(
            path=wt_explicit,
            name="pax-explicit",
            branch="explicit-lane",
            head="abc123",
            is_main=False,
            dirty_files=(
                "docs/tickets/T-0001-explicit-wt.md",
                "src/api/app.py",
            ),
            latest_mtime=1_700_000_100.0,
        ),
        WorktreeSnapshot(
            path=wt_inferred,
            name="pax-inferred",
            branch="ui-refactor",
            head="def456",
            is_main=False,
            dirty_files=(
                "frontend/src/domains/game-shell/components/GameScreen/LogPanel.tsx",
                "frontend/src/domains/player/PlayerTab.tsx",
            ),
            latest_mtime=1_700_000_200.0,
        ),
        WorktreeSnapshot(
            path=wt_idle,
            name="pax-idle",
            branch="idle-lane",
            head="999999",
            is_main=False,
            dirty_files=("scripts/ui_refactor_dev.mjs",),
            latest_mtime=1_700_000_300.0,
        ),
    ]

    payload = build_board_payload(
        tickets_dir=tickets_dir,
        queue_file=queue_file,
        handoff_file=handoff_file,
        worktree_snapshots=snapshots,
    )

    by_id = {item["id"]: item for item in payload["tickets"]}
    assert by_id["T-0001"]["status"] == "blocked"
    assert by_id["T-0001"]["question"] == "Pick A or B?"
    assert by_id["T-0001"]["inferred_in_progress"] is False
    assert by_id["T-0001"]["worktrees"][0]["name"] == "pax-explicit"

    assert by_id["T-0002"]["status"] == "in-progress"
    assert by_id["T-0002"]["inferred_in_progress"] is True
    assert by_id["T-0002"]["worktrees"][0]["dirty_count"] == 2

    assert by_id["T-0003"]["status"] == "in-progress"
    assert by_id["T-0004"]["status"] == "open"
    assert by_id["T-0004"]["worktrees"] == []

    assert payload["summary"]["active_blocked"] == 1
    assert payload["summary"]["active_in_progress"] == 2
    assert payload["summary"]["active_open"] == 1
    assert len(payload["active_worktrees"]) == 2


def test_parse_worktree_porcelain_identifies_main_and_detached(tmp_path: Path) -> None:
    repo_root = tmp_path / "Pax Magnifica"
    repo_root.mkdir()
    porcelain = (
        f"worktree {repo_root}\n"
        "HEAD 111111\n"
        "branch refs/heads/main\n\n"
        f"worktree {tmp_path / 'pax-lane'}\n"
        "HEAD 222222\n"
        "branch refs/heads/lane\n\n"
        f"worktree {tmp_path / 'scratch'}\n"
        "HEAD 333333\n"
        "detached\n"
    )
    entries = _parse_worktree_porcelain(porcelain, repo_root)
    assert len(entries) == 3
    assert entries[0]["is_main"] is True
    assert entries[1]["is_main"] is False
    assert entries[1]["branch"] == "lane"
    assert entries[2].get("detached") is True


def test_real_repo_board_payload_and_http_server() -> None:
    payload = build_board_payload()
    summary = payload["summary"]
    assert summary["total_tickets"] > 0
    assert summary["active_remaining"] >= 0
    assert payload["tickets"]

    handler = make_handler()
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        with urlopen(f"http://127.0.0.1:{port}/", timeout=5) as resp:
            assert resp.status == 200
            html = resp.read().decode("utf-8")
            assert "Custodian Engine" in html

        with urlopen(f"http://127.0.0.1:{port}/api/board", timeout=5) as resp:
            assert resp.status == 200
            data = json.loads(resp.read().decode("utf-8"))
            assert data["summary"]["total_tickets"] == summary["total_tickets"]
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)
