"""T-0283: bug reports carry history, can be listed/loaded back and promoted to a fixture.

The capture itself is covered by ``tests/test_bug_report.py``; here we test the regression loop:
a new report records the last 20 steps, the host can reopen the exact state, and
``scripts/bug_case.py`` turns a report into a committed case without its screenshot.
"""

from __future__ import annotations

import importlib.util
import json
from collections.abc import Callable
from pathlib import Path
from types import ModuleType
from typing import cast

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from scripts import bug_case as bug_case_script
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
from src.core.game_state import (
    GameState,
    Phase,
    PlayerState,
    TimingWindow,
    WindowType,
)
from src.core.registry import StaticDataRegistry
from tests.bug_cases import harness
from tests.bug_cases.test_bug_cases import run_generic_guard

HOST = "host-token-for-tests"
REMOTE = {"X-Forwarded-For": "10.147.17.5"}


def _state(
    *, round_number: int = 3, active: str = "p1", commodities: int = 0
) -> GameState:
    return GameState(
        round_number=round_number,
        phase=Phase.ACTION,
        active_player_id=active,
        speaker_id="p2",
        players={
            "p1": PlayerState(
                player_id="p1", faction="arborec", color="green", commodities=commodities
            ),
            "p2": PlayerState(player_id="p2", faction="sol", color="blue"),
        },
    )


def _stalled_state() -> GameState:
    """A started game whose REACTION window has no responder and nobody is active (T-0745)."""
    return GameState(
        round_number=3,
        phase=Phase.ACTION,
        active_player_id=None,
        speaker_id=None,
        seating_order=["p1", "p2"],
        pending_window=TimingWindow(window_type=WindowType.REACTION, queue=[]),
        players={
            "p1": PlayerState(player_id="p1", faction="arborec", color="green"),
            "p2": PlayerState(player_id="p2", faction="sol", color="blue"),
        },
    )


def _auto_report(
    tmp_path: Path,
    *,
    kind: str,
    state: GameState,
    before: GameState | None = None,
    now: float = 1_700_000_000,
) -> Path:
    """Writes an automatic playtest report folder (T-0745 shape) under ``tmp_path/reports``."""
    report = write_bug_report(
        tmp_path / "reports",
        state=state,
        actor=None,
        report=BugReportInput(
            description=f"auto: {kind}",
            screenshot=None,
            client={"auto": True, "kind": kind},
        ),
        now=now,
    )
    if before is not None:
        (report / "state_before.json").write_text(
            before.model_dump_json(indent=2), encoding="utf-8"
        )
    return report


def _load_generated(path: Path, name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _call(module: ModuleType, name: str) -> None:
    function = cast(Callable[[], None], getattr(module, name))
    function()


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
        "client.json",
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


# --- T-0747: an automatic playtest report becomes a strict-xfail regression test ---


def test_harness_load_state_reads_both_snapshots(tmp_path: Path) -> None:
    broken = _state(round_number=2, commodities=-1)
    healthy = _state(round_number=1)
    report = _auto_report(
        tmp_path, kind="invariant", state=broken, before=healthy
    )
    cases = tmp_path / "cases"
    promote(report, "sample-case", root=cases)

    assert harness.load_state("sample-case", root=cases) == broken
    assert harness.load_state("sample-case", "state_before", root=cases) == healthy
    with pytest.raises(ValueError, match="Unknown snapshot"):
        harness.load_state("sample-case", "nope", root=cases)
    with pytest.raises(FileNotFoundError):
        harness.load_state("missing-case", root=cases)


def test_promote_auto_report_copies_before_and_client(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    broken = _state(round_number=2, commodities=-1)
    healthy = _state(round_number=1)
    report = _auto_report(
        tmp_path, kind="invariant", state=broken, before=healthy
    )
    cases = tmp_path / "cases"
    test_file = tmp_path / "test_auto_cases.py"

    target = promote(
        report,
        "negative-commodities",
        root=cases,
        write_test=True,
        test_file=test_file,
    )
    assert target == cases / "negative-commodities"
    assert {path.name for path in target.iterdir()} == {
        "state.json",
        "state_before.json",
        "client.json",
        "history.json",
        "report.md",
    }
    assert harness.load_state("negative-commodities", root=cases) == broken
    assert (
        harness.load_state("negative-commodities", "state_before", root=cases) == healthy
    )

    source = test_file.read_text(encoding="utf-8")
    assert (
        '@pytest.mark.xfail(strict=True, reason="negative-commodities: open bug")'
        in source
    )
    assert "def test_auto_negative_commodities() -> None:" in source
    assert 'load_state("negative-commodities")' in source
    assert "assert state_violations(state) == []" in source
    assert "keeps ``state_before.json`` but not the move between the snapshots" in source
    assert 'load_state("negative-commodities", "state_before")' in source

    # Re-promoting the same report does not append a second copy of the function.
    promote(
        report,
        "negative-commodities",
        root=cases,
        force=True,
        write_test=True,
        test_file=test_file,
    )
    assert (
        test_file.read_text(encoding="utf-8").count(
            "def test_auto_negative_commodities("
        )
        == 1
    )

    # The generated function fails on the bad state and passes once the state is healthy.
    monkeypatch.setattr(harness, "FIXTURES", cases)
    module = _load_generated(test_file, "generated_invariant_case")
    with pytest.raises(AssertionError):
        _call(module, "test_auto_negative_commodities")
    (target / "state.json").write_text(
        _state(round_number=2).model_dump_json(indent=2), encoding="utf-8"
    )
    _call(module, "test_auto_negative_commodities")


def test_generated_test_xfails_when_bad_and_xpasses_when_healthy(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    report = _auto_report(
        tmp_path, kind="invariant", state=_state(round_number=2, commodities=-1)
    )
    cases = tmp_path / "cases"
    test_file = tmp_path / "test_generated_invariant_cases.py"
    promote(
        report, "negative-commodities", root=cases, write_test=True, test_file=test_file
    )
    monkeypatch.setattr(harness, "FIXTURES", cases)
    args = [str(test_file), "-q", "-p", "no:cacheprovider", "--rootdir", str(tmp_path)]

    assert pytest.main(args) == 0  # the assertion fails on the bad state -> strict xfail

    (cases / "negative-commodities" / "state.json").write_text(
        _state(round_number=2).model_dump_json(indent=2), encoding="utf-8"
    )
    assert pytest.main(args) != 0  # XPASS(strict) turns red until the mark is removed


def test_generated_stall_test_xfails_when_stalled_and_xpasses_when_playable(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    report = _auto_report(
        tmp_path,
        kind="stall",
        state=_stalled_state(),
        before=_state(round_number=2),
    )
    cases = tmp_path / "cases"
    test_file = tmp_path / "test_generated_stall_cases.py"
    promote(report, "stalled-window", root=cases, write_test=True, test_file=test_file)
    monkeypatch.setattr(harness, "FIXTURES", cases)
    args = [str(test_file), "-q", "-p", "no:cacheprovider", "--rootdir", str(tmp_path)]

    assert pytest.main(args) == 0  # no blocking wait reason -> strict xfail

    (cases / "stalled-window" / "state.json").write_text(
        _state(round_number=3).model_dump_json(indent=2), encoding="utf-8"
    )
    assert pytest.main(args) != 0  # playable state -> XPASS(strict) is red


def test_open_auto_promotion_keeps_the_generic_guard_green(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    slug = "-".join(("open", "auto", "case"))
    test_name = "test_auto_" + slug.replace("-", "_")
    report = _auto_report(
        tmp_path,
        kind="invariant",
        state=_state(round_number=2, commodities=-1),
        before=_state(round_number=1),
    )
    cases = tmp_path / "cases"
    test_file = tmp_path / "test_auto_cases.py"
    target = promote(report, slug, root=cases, write_test=True, test_file=test_file)
    generated = test_file.read_text(encoding="utf-8")

    # The generic guard over the tmp root skips the open auto fixture (it is expected to be
    # broken) but still requires it to be named; the generated test provides the name.
    assert run_generic_guard(cases, extra_sources=[generated]) == [slug]

    # Marking it fixed brings the generic checks back, so they catch the still-broken state.
    client_path = target / "client.json"
    client = json.loads(client_path.read_text(encoding="utf-8"))
    client["fixed"] = True
    client_path.write_text(json.dumps(client), encoding="utf-8")
    with pytest.raises(AssertionError, match="broken state"):
        run_generic_guard(cases, extra_sources=[generated])

    # The generated test stands in the bad state: its body fails while the strict xfail marks
    # it as the only expected failure.
    monkeypatch.setattr(harness, "FIXTURES", cases)
    module = _load_generated(test_file, "generated_guard_case")
    with pytest.raises(AssertionError):
        _call(module, test_name)


@pytest.mark.parametrize("kind", ["invariant", "stall"])
def test_only_server_auto_kinds_count_as_open_auto_cases(
    tmp_path: Path, kind: str
) -> None:
    report = _auto_report(tmp_path, kind=kind, state=_state())
    cases = tmp_path / "cases"
    promote(report, "server-auto", root=cases)
    assert harness.is_open_auto_case("server-auto", root=cases)


@pytest.mark.parametrize("kind", ["server-5xx", "ui-crash"])
def test_client_auto_report_stays_under_the_generic_guard(
    tmp_path: Path, kind: str
) -> None:
    report = _auto_report(
        tmp_path, kind=kind, state=_state(round_number=2, commodities=-1)
    )
    cases = tmp_path / "cases"
    promote(report, "client-auto", root=cases)

    # No generated test can cover a client auto report, so the generic guard must run on it.
    assert not harness.is_open_auto_case("client-auto", root=cases)
    with pytest.raises(AssertionError, match="broken state"):
        run_generic_guard(cases, extra_sources=["client-auto"])


@pytest.mark.parametrize("kind", ["server-5xx", "ui-crash"])
def test_write_test_rejects_a_client_auto_report(tmp_path: Path, kind: str) -> None:
    report = _auto_report(tmp_path, kind=kind, state=_state())
    cases = tmp_path / "cases"
    test_file = tmp_path / "test_auto_cases.py"

    with pytest.raises(
        ValueError,
        match="client auto reports have no state predicate; promote without --write-test",
    ):
        promote(
            report,
            "client-auto",
            root=cases,
            write_test=True,
            test_file=test_file,
        )
    assert not (cases / "client-auto").exists()
    assert not test_file.exists()


def test_repromote_with_another_kind_replaces_the_stale_entry(
    tmp_path: Path,
) -> None:
    invariant_report = _auto_report(
        tmp_path,
        kind="invariant",
        state=_state(round_number=2, commodities=-1),
        now=1_700_000_000,
    )
    stall_report = _auto_report(
        tmp_path,
        kind="stall",
        state=_stalled_state(),
        now=1_700_000_100,
    )
    cases = tmp_path / "cases"
    test_file = tmp_path / "test_auto_cases.py"

    promote(
        invariant_report, "kind-switch", root=cases, write_test=True, test_file=test_file
    )
    assert "assert state_violations(state) == []" in test_file.read_text(encoding="utf-8")

    promote(
        stall_report,
        "kind-switch",
        root=cases,
        force=True,
        write_test=True,
        test_file=test_file,
    )
    source = test_file.read_text(encoding="utf-8")
    assert source.count("def test_auto_kind_switch(") == 1
    assert "from src.core.actor import describe_wait_reasons" in source
    assert "state_violations" not in source


def test_promote_stall_report_writes_blocking_wait_reason_test(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    report = _auto_report(
        tmp_path,
        kind="stall",
        state=_stalled_state(),
        before=_state(round_number=2),
    )
    cases = tmp_path / "cases"
    test_file = tmp_path / "test_auto_cases.py"
    promote(report, "stalled-window", root=cases, write_test=True, test_file=test_file)
    assert (cases / "stalled-window" / "state_before.json").is_file()

    source = test_file.read_text(encoding="utf-8")
    assert '@pytest.mark.xfail(strict=True, reason="stalled-window: open bug")' in source
    assert "from src.core.actor import describe_wait_reasons" in source
    assert 'load_state("stalled-window")' in source
    assert "assert any(reason.blocking for reason in reasons)" in source

    monkeypatch.setattr(harness, "FIXTURES", cases)
    module = _load_generated(test_file, "generated_stall_case")
    with pytest.raises(AssertionError):
        _call(module, "test_auto_stalled_window")
    (cases / "stalled-window" / "state.json").write_text(
        _state(round_number=3).model_dump_json(indent=2), encoding="utf-8"
    )
    _call(module, "test_auto_stalled_window")


def test_write_test_rejects_a_hand_made_report(tmp_path: Path) -> None:
    report = write_bug_report(
        tmp_path / "reports",
        state=_state(),
        actor="p1",
        report=BugReportInput("manual bug", None, {}),
        now=1_700_000_000,
    )
    cases = tmp_path / "cases"
    test_file = tmp_path / "test_auto_cases.py"

    with pytest.raises(ValueError, match="not an automatic bug report"):
        promote(
            report,
            "manual-bug",
            root=cases,
            write_test=True,
            test_file=test_file,
        )
    assert not (cases / "manual-bug").exists()
    assert not test_file.exists()


def test_promote_tolerates_old_reports_without_new_files(tmp_path: Path) -> None:
    folder = tmp_path / "old-report"
    folder.mkdir()
    (folder / "state.json").write_text(
        _state().model_dump_json(indent=2), encoding="utf-8"
    )
    (folder / "report.md").write_text("# Bug report\n", encoding="utf-8")

    target = promote(folder, "old-case", root=tmp_path / "cases")
    assert {path.name for path in target.iterdir()} == {"state.json", "report.md"}


def test_promote_rejects_a_broken_state_before(tmp_path: Path) -> None:
    report = _auto_report(
        tmp_path, kind="invariant", state=_state(commodities=-1)
    )
    (report / "state_before.json").write_text("not a state", encoding="utf-8")
    cases = tmp_path / "cases"
    with pytest.raises(ValueError, match="Cannot read"):
        promote(
            report,
            "broken-before",
            root=cases,
            write_test=True,
            test_file=tmp_path / "test_auto_cases.py",
        )
    assert not (cases / "broken-before").exists()


def test_generated_test_includes_the_request_when_present(tmp_path: Path) -> None:
    report = _auto_report(
        tmp_path,
        kind="invariant",
        state=_state(round_number=2, commodities=-1),
        before=_state(round_number=1),
    )
    request = {
        "method": "POST",
        "path": "/god-mode/patch",
        "actor": "p1",
        "body": {"round_number": 2, "players": {"p1": {"commodities": -1}}},
    }
    (report / "request.json").write_text(json.dumps(request), encoding="utf-8")
    cases = tmp_path / "cases"
    test_file = tmp_path / "test_auto_cases.py"

    target = promote(
        report, "with-request", root=cases, write_test=True, test_file=test_file
    )
    assert (target / "request.json").is_file()
    source = test_file.read_text(encoding="utf-8")
    assert "# Reproduce: POST /god-mode/patch (actor p1), body " in source
    assert '"commodities": -1' in source


def test_repromote_with_another_request_replaces_the_stale_entry(
    tmp_path: Path,
) -> None:
    report = _auto_report(
        tmp_path, kind="invariant", state=_state(round_number=2, commodities=-1)
    )
    request_path = report / "request.json"
    request_path.write_text(
        json.dumps(
            {
                "method": "POST",
                "path": "/god-mode/patch",
                "actor": "p1",
                "body": {"round_number": 2, "first": 1},
            }
        ),
        encoding="utf-8",
    )
    cases = tmp_path / "cases"
    test_file = tmp_path / "test_auto_cases.py"
    promote(report, "request-switch", root=cases, write_test=True, test_file=test_file)

    request_path.write_text(
        json.dumps(
            {
                "method": "POST",
                "path": "/god-mode/patch",
                "actor": "p2",
                "body": {"round_number": 3, "second": 2},
            }
        ),
        encoding="utf-8",
    )
    promote(
        report,
        "request-switch",
        root=cases,
        force=True,
        write_test=True,
        test_file=test_file,
    )
    source = test_file.read_text(encoding="utf-8")
    assert source.count("def test_auto_request_switch(") == 1
    assert "# Reproduce: POST /god-mode/patch (actor p2), body " in source
    assert '"second": 2' in source
    assert '"first": 1' not in source


def test_cli_write_test_flag_promotes_and_appends(tmp_path: Path) -> None:
    report = _auto_report(
        tmp_path, kind="invariant", state=_state(round_number=2, commodities=-1)
    )
    cases = tmp_path / "cases"
    test_file = tmp_path / "test_auto_cases.py"
    code = bug_case_script.main(
        [
            str(report),
            "cli-negative",
            "--root",
            str(cases),
            "--write-test",
            "--test-file",
            str(test_file),
        ]
    )
    assert code == 0
    assert (cases / "cli-negative" / "state.json").is_file()
    assert "def test_auto_cli_negative() -> None:" in test_file.read_text(
        encoding="utf-8"
    )
    assert bug_case_script.AUTO_TEST_FILE.name == "test_auto_cases.py"
