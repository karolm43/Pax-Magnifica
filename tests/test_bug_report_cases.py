"""T-0283: bug reports carry history, can be listed/loaded back and promoted to a fixture.

The capture itself is covered by ``tests/test_bug_report.py``; here we test the regression loop:
a new report records the last 20 steps, the host can reopen the exact state, and
``scripts/bug_case.py`` turns a report into a committed case without its screenshot.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from scripts.bug_case import promote
from src.api.app import create_app
from src.api.bug_reports import (
    HISTORY_LIMIT,
    BugReportInput,
    find_report,
    write_bug_report,
)
from src.api.seats import SEAT_TOKEN_HEADER, current_author
from src.core.event_store import EventStore
from src.core.game_state import GameState, Phase, PlayerState
from src.core.registry import StaticDataRegistry

HOST = "host-token-for-tests"
REMOTE = {"X-Forwarded-For": "10.147.17.5"}


def _state(*, round_number: int = 3, active: str = "p1") -> GameState:
    return GameState(
        round_number=round_number,
        phase=Phase.ACTION,
        active_player_id=active,
        speaker_id="p2",
        players={
            "p1": PlayerState(player_id="p1", faction="arborec", color="green"),
            "p2": PlayerState(player_id="p2", faction="sol", color="blue"),
        },
    )


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


def _make(
    registry: StaticDataRegistry,
    reports: Path | None,
    *,
    network: bool = False,
    state: GameState | None = None,
) -> tuple[FastAPI, TestClient]:
    app = create_app(
        registry=registry,
        store=EventStore(":memory:"),
        initial_state=state or _state(),
        network=network,
        host_token=HOST,
        bug_reports_dir=reports,
    )
    return app, TestClient(app)


def _steps(app: FastAPI, count: int, *, author: str = "p2") -> None:
    """Commits ``count`` labelled steps after ``initial`` (as if the table played them)."""
    service = app.state.ctx.service
    token = current_author.set(author)
    try:
        for index in range(count):
            state = service.current_state().model_copy(update={"round_number": index + 2})
            service.replace_state(state, label=f"test:step-{index}", settle=False)
    finally:
        current_author.reset(token)


def test_list_puts_newest_reports_first_with_the_description_head(
    registry: StaticDataRegistry, tmp_path: Path
) -> None:
    write_bug_report(
        tmp_path,
        state=_state(),
        actor="p1",
        report=BugReportInput("First bug", None, {}),
        now=1_700_000_000,
    )
    write_bug_report(
        tmp_path,
        state=_state(),
        actor="p2",
        report=BugReportInput("Second bug\nwith a second line", None, {}),
        now=1_700_000_100,
    )
    _, client = _make(registry, tmp_path)

    body = client.get("/bug-report").json()
    assert [row["report_id"] for row in body] == sorted(
        (row["report_id"] for row in body), reverse=True
    )
    assert len(body) == 2
    assert body[0]["reporter"] == "p2 (sol)"
    assert body[0]["description"] == "Second bug with a second line"
    assert body[1]["description"] == "First bug"


def test_new_report_records_the_last_twenty_steps(
    registry: StaticDataRegistry, tmp_path: Path
) -> None:
    app, client = _make(registry, tmp_path)
    _steps(app, HISTORY_LIMIT + 2)  # initial + 22 steps = 23 snapshots
    res = client.post(
        "/bug-report",
        json={"description": "the card got stuck"},
        headers={"X-Actor-Id": "p1"},
    )
    assert res.status_code == 200, res.text
    folder = tmp_path / res.json()["report_id"]

    report = (folder / "report.md").read_text(encoding="utf-8")
    assert "- **Round / phase / active player:** 23 / ACTION / p1" in report
    assert "- 23: test:step-21 — p2" in report
    assert "- 4: test:step-2 — p2" in report
    assert "- 3: test:step-1 — p2" not in report  # older than the last 20 (seq 4..23)

    rows = json.loads((folder / "history.json").read_text(encoding="utf-8"))
    assert len(rows) == HISTORY_LIMIT
    assert [row["seq"] for row in rows] == list(range(4, 24))
    assert {row["author"] for row in rows} == {"p2"}


def test_load_reproduces_the_reported_state(
    registry: StaticDataRegistry, tmp_path: Path
) -> None:
    app, client = _make(registry, tmp_path, state=_state(round_number=5, active="p2"))
    reported = app.state.ctx.service.current_state()
    created = client.post(
        "/bug-report",
        json={"description": "here, before the crash"},
        headers={"X-Actor-Id": "p2"},
    )
    report_id = created.json()["report_id"]
    folder = tmp_path / report_id

    # The game moves on (another round, another active player) before the fixer loads it.
    app.state.ctx.service.replace_state(
        _state(round_number=9, active="p1"), label="test:later", settle=False
    )
    assert app.state.ctx.service.current_state().round_number == 9

    loaded = client.post(f"/bug-report/{report_id}/load")
    assert loaded.status_code == 200, loaded.text
    assert loaded.json() == {
        "report_id": report_id,
        "round_number": 5,
        "phase": "ACTION",
        "active_player_id": "p2",
    }
    assert app.state.ctx.service.current_state() == reported
    # The readable snapshot and the loadable save live side by side; the save is built once.
    assert (folder / "state.json").is_file()
    save = folder / "state.db"
    assert save.is_file()
    stamp = save.stat().st_mtime_ns
    assert client.post(f"/bug-report/{report_id}/load").status_code == 200
    assert save.stat().st_mtime_ns == stamp


def test_load_rejects_unknown_broken_and_traversing_reports(
    registry: StaticDataRegistry, tmp_path: Path
) -> None:
    _, client = _make(registry, tmp_path)
    assert client.post("/bug-report/no-such-report/load").status_code == 404

    (tmp_path / "capture-only").mkdir()
    assert client.post("/bug-report/capture-only/load").status_code == 404

    broken = tmp_path / "broken-state"
    broken.mkdir()
    (broken / "report.md").write_text("# Bug report\n", encoding="utf-8")
    (broken / "state.json").write_text("not a state", encoding="utf-8")
    assert client.post("/bug-report/broken-state/load").status_code == 422

    with pytest.raises(ValueError):
        find_report(tmp_path, "..")


def test_reports_disabled_is_503(registry: StaticDataRegistry) -> None:
    _, client = _make(registry, None)
    assert client.get("/bug-report").status_code == 503
    assert client.post("/bug-report/anything/load").status_code == 503


def test_load_is_host_only_and_off_in_a_network_game(
    registry: StaticDataRegistry, tmp_path: Path
) -> None:
    _, client = _make(registry, tmp_path, network=True)
    seats = client.post("/network/seats", headers={SEAT_TOKEN_HEADER: HOST}).json()["seats"]
    guest = next(seat["token"] for seat in seats if seat["player_id"] == "p2")
    created = client.post(
        "/bug-report", json={"description": "network bug"}, headers={SEAT_TOKEN_HEADER: HOST}
    )
    report_id = created.json()["report_id"]

    refused = client.post(
        f"/bug-report/{report_id}/load",
        headers={SEAT_TOKEN_HEADER: guest, **REMOTE},
    )
    assert refused.status_code == 403
    # Host-only, but swapping the game file would wipe every guest's seat: do it locally.
    assert client.post(
        f"/bug-report/{report_id}/load", headers={SEAT_TOKEN_HEADER: HOST}
    ).status_code == 409


def test_promote_copies_the_case_without_the_screenshot(tmp_path: Path) -> None:
    report = write_bug_report(
        tmp_path / "reports",
        state=_state(),
        actor="p1",
        report=BugReportInput("warfare card stuck", None, {}),
        now=1_700_000_000,
    )
    (report / "screenshot.png").write_bytes(b"\x89PNG\r\n\x1a\nfake")

    target = promote(report, "warfare-card-stuck", root=tmp_path / "cases")
    assert target == tmp_path / "cases" / "warfare-card-stuck"
    assert {path.name for path in target.iterdir()} == {
        "state.json",
        "history.json",
        "report.md",
    }
    assert GameState.model_validate_json(
        (target / "state.json").read_text(encoding="utf-8")
    ) == _state()
    assert (target / "report.md").read_text(encoding="utf-8").startswith("# Bug report")

    with pytest.raises(ValueError, match="already exists"):
        promote(report, "warfare-card-stuck", root=tmp_path / "cases")
    assert promote(
        report, "warfare-card-stuck", root=tmp_path / "cases", force=True
    ).is_dir()

    with pytest.raises(ValueError, match="Invalid case name"):
        promote(report, "Not A Slug", root=tmp_path / "cases")
    with pytest.raises(ValueError, match="no state.json"):
        promote(tmp_path, "missing-state", root=tmp_path / "cases")
