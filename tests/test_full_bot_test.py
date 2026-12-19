"""Unit tests of the pure parts of scripts/full_bot_test.py (T-0737).

No real subprocess runs: phase selection, resume markers, cap accounting, the dedupe key parsed
from sample failure bundles, and SUMMARY.md rendering.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from scripts import full_bot_test as fbt

FUZZ_FAILURE = (
    "KeyError: 'neutral'\n"
    "Traceback (most recent call last):\n"
    '  File "C:\\repo\\tests\\engine\\fuzz.py", line 10, in run_game\n'
    "    table.run()\n"
    '  File "C:\\repo\\src\\core\\battle.py", line 916, in resolve_afb\n'
    "    firmament.assail_modifier()\n"
    '  File "C:\\repo\\src\\core\\hooks\\factions\\firmament.py", line 388, in puppeted\n'
    "    return 0\n"
    "KeyError: 'neutral'\n"
    "\n"
    "waiting: phase ACTION, round 8"
)


def test_select_phases_canonical_order_and_ui_gate() -> None:
    assert fbt.select_phases(None, ui=False) == ["saves", "deep", "fresh", "api"]
    assert fbt.select_phases(None, ui=True) == ["saves", "deep", "fresh", "api", "ui"]
    assert fbt.select_phases("api,fresh", ui=False) == ["fresh", "api"]
    assert fbt.select_phases("ui", ui=True) == ["ui"]
    with pytest.raises(ValueError, match="off unless --ui"):
        fbt.select_phases("ui", ui=False)
    with pytest.raises(ValueError, match="unknown phase"):
        fbt.select_phases("bogus", ui=False)
    with pytest.raises(ValueError, match="at least one"):
        fbt.select_phases(" , ", ui=False)


def test_cap_accounting_shares_minutes_total() -> None:
    assert fbt.remaining_minutes(None, 123.0) is None
    assert fbt.remaining_minutes(10.0, 120.0) == pytest.approx(8.0)
    assert fbt.remaining_minutes(5.0, 999.0) == 0.0
    assert fbt.effective_cap_seconds(5.0, None) == 300.0
    assert fbt.effective_cap_seconds(5.0, 2.0) == 120.0
    assert fbt.effective_cap_seconds(5.0, 10.0) == 300.0
    assert fbt.effective_cap_seconds(5.0, 0.0) == 0.0
    assert fbt.command_timeout_seconds(90.0, 3) == pytest.approx(30.0)
    assert fbt.command_timeout_seconds(90.0, 1) == pytest.approx(90.0)
    assert fbt.command_timeout_seconds(0.0, 2) == 0.0
    assert fbt.command_timeout_seconds(30.0, 0) == 0.0


def test_resume_markers_skip_finished_only(tmp_path: Path) -> None:
    run_dir = tmp_path / "run"
    assert fbt.phases_to_run(["saves", "api"], run_dir, resume=True) == ["saves", "api"]

    saves_dir = fbt.phase_dir(run_dir, "saves")
    saves_dir.mkdir(parents=True)
    finished = fbt.PhaseRecord(
        phase="saves",
        status="done",
        exit_code=0,
        wall_seconds=1.5,
        started="t1",
        ended="t2",
        report_path="saves",
        games=4,
        steps=100,
        new_seen=7,
    )
    fbt.write_finished_marker(saves_dir, finished)
    assert fbt.has_finished_marker(saves_dir)
    assert fbt.phases_to_run(["saves", "fresh", "api"], run_dir, resume=True) == [
        "fresh",
        "api",
    ]
    assert fbt.phases_to_run(["saves", "fresh", "api"], run_dir, resume=False) == [
        "saves",
        "fresh",
        "api",
    ]
    assert fbt.load_phase_record(saves_dir) == finished

    fresh_dir = fbt.phase_dir(run_dir, "fresh")
    fresh_dir.mkdir(parents=True)
    skipped = fbt.PhaseRecord(
        phase="fresh",
        status="skipped",
        exit_code=None,
        wall_seconds=0.0,
        started="t1",
        ended="t1",
        report_path=None,
        games=None,
        steps=None,
        new_seen=None,
        reason="minutes-total exhausted",
    )
    fbt.write_skipped_record(fresh_dir, skipped)
    assert not fbt.has_finished_marker(fresh_dir)
    assert fbt.phases_to_run(["fresh"], run_dir, resume=True) == ["fresh"]
    assert fbt.load_phase_record(fresh_dir) == skipped


def test_dedupe_key_from_sample_fuzz_bundles() -> None:
    document = {
        "seed": 53,
        "scenario": "agenda",
        "failure": FUZZ_FAILURE,
        "params": {"scenario": "agenda"},
    }
    findings = fbt.findings_from_document(
        document,
        bundle="deep/dumps/fuzz_agenda_seed53.json",
        repro_path="fuzz_reports/full/stamp/deep/dumps/fuzz_agenda_seed53.json",
        phase="deep",
    )
    assert len(findings) == 1
    finding = findings[0]
    assert finding.kind == "exception"
    assert finding.exception_type == "KeyError"
    assert finding.src_frame == "src/core/hooks/factions/firmament.py:puppeted"
    assert finding.window_key == "-"
    assert "--replay-file fuzz_reports/full/stamp/deep/dumps/fuzz_agenda_seed53.json" in (
        finding.reproducer
    )

    # Same cause in another phase/bundle produces the same stable key.
    other = fbt.findings_from_document(
        {"seed": 99, "failure": FUZZ_FAILURE},
        bundle="fresh/official/fuzz_cards_seed99.json",
        phase="fresh",
    )[0]
    assert fbt.finding_dedupe_key(other) == fbt.finding_dedupe_key(finding)

    # A decision window key, when present, is part of the signature.
    windowed = fbt.findings_from_document(
        {"seed": 53, "failure": FUZZ_FAILURE, "window_key": "pendingWindow|COMBAT_RETREAT"},
        bundle="deep/dumps/fuzz_agenda_seed53.json",
    )[0]
    assert windowed.window_key == "pendingWindow|COMBAT_RETREAT"
    assert fbt.finding_dedupe_key(windowed) != fbt.finding_dedupe_key(finding)


def test_dedupe_key_failure_kinds_and_other_bundle_types() -> None:
    for failure, kind in (
        ("AssertionError: illegal action (x): core rejected", "illegal-probe"),
        ("AssertionError: web-data[p1] differs after JSON round-trip: a", "web-data"),
        ("AssertionError: save/load changes GameState fields: x", "save/load"),
        ("AssertionError: JSON round-trip changed web-data: x", "json-roundtrip"),
        ("AssertionError: invariant broken", "invariant"),
        ("stalled: round 3", "stalled"),
        ("mismatch: x", "mismatch"),
        ("load failure: bad.db: ValueError: x", "load-failure"),
    ):
        finding = fbt.findings_from_document(
            {"seed": 1, "failure": failure}, bundle="bundle.json"
        )[0]
        assert finding.kind == kind

    arena = fbt.findings_from_document(
        {
            "kind": "arena_failure",
            "reason": "error",
            "detail": "TypeError: boom",
            "traceback": (
                "Traceback (most recent call last):\n"
                '  File "C:\\repo\\src\\core\\economy.py", line 5, in pay\n'
                "TypeError: boom\n"
            ),
            "window_key": "window:REACTION",
        },
        bundle="saves/official_3p/failures/match_x.json",
    )[0]
    assert arena.kind == "arena:error"
    assert arena.exception_type == "TypeError"
    assert arena.src_frame == "src/core/economy.py:pay"
    assert arena.window_key == "window:REACTION"
    assert arena.reproducer == (
        "uv run python -m src.arena --replay saves/official_3p/failures/match_x.json"
    )

    api = fbt.findings_from_document(
        {
            "seed": 12345,
            "routes": {},
            "findings": [
                {
                    "route": "/lobby/watch",
                    "method": "POST",
                    "exception_type": "TypeError",
                    "traceback_tail": (
                        '  File "C:\\repo\\src\\api\\app.py", line 9, in _seat\n'
                        "TypeError: x"
                    ),
                    "occurrences": 2,
                }
            ],
        },
        bundle="../../api_schema/x/report.json",
    )[0]
    assert api.kind == "api-5xx"
    assert api.exception_type == "TypeError"
    assert api.src_frame == "src/api/app.py:_seat"
    assert api.occurrences == 2
    assert "scripts/api_schema_fuzz.py --minutes 2 --seed 12345" in api.reproducer

    monkey = fbt.findings_from_document(
        {
            "game": "official-4p",
            "gameSeed": 360401,
            "reason": "page-error",
            "message": "boom",
            "need": {"key": "turn:taking a turn", "label": "turn"},
            "webData": {},
        },
        bundle="monkey/official-4p/failure.json",
    )[0]
    assert monkey.kind == "ui:page-error"
    assert monkey.window_key == "turn:taking a turn"
    assert "MONKEY_GAMES=official-4p" in monkey.reproducer

    assert fbt.findings_from_document({"unrelated": True}, bundle="x.json") == []


def test_summary_rendering_dedupes_findings_and_lists_components() -> None:
    saves = fbt.PhaseRecord(
        phase="saves",
        status="done",
        exit_code=0,
        wall_seconds=12.5,
        started="t1",
        ended="t2",
        report_path="saves",
        games=4,
        steps=400,
        new_seen=30,
        commands=[
            fbt.CommandRecord(
                name="arena-official-3p",
                argv=["uv", "run", "python", "-m", "src.arena", "--games", "1"],
                cwd=".",
                env={},
                exit_code=0,
                wall_seconds=12.5,
                capped=False,
                log_path="saves/00_arena-official-3p.log",
                report_path="saves/official_3p/arena_report.json",
            )
        ],
        bundles=["saves/official_3p/failures/match_a.json"],
    )
    deep = fbt.PhaseRecord(
        phase="deep",
        status="capped",
        exit_code=None,
        wall_seconds=60.0,
        started="t3",
        ended="t4",
        report_path="deep/dumps",
        games=3,
        steps=900,
        new_seen=5,
        bundles=["deep/dumps/fuzz_mixed_seed1.json"],
        components_never=["hook:example_hook", "effect:example_effect"],
        components_reported=True,
        reason="time cap",
    )
    shared_repro = "uv run python -m src.arena --replay saves/official_3p/failures/match_a.json"
    findings = [
        fbt.Finding(
            kind="exception",
            exception_type="KeyError",
            src_frame="src/core/x.py:y",
            window_key="-",
            bundle="saves/official_3p/failures/match_a.json",
            reproducer=shared_repro,
            phase="saves",
        ),
        fbt.Finding(
            kind="exception",
            exception_type="KeyError",
            src_frame="src/core/x.py:y",
            window_key="-",
            bundle="deep/dumps/fuzz_mixed_seed1.json",
            reproducer="uv run python -m tests.engine.fuzz --replay-file x.json",
            phase="deep",
        ),
        fbt.Finding(
            kind="ui:page-error",
            exception_type="-",
            src_frame="-",
            window_key="turn:taking a turn",
            bundle="monkey/official-4p/failure.json",
            reproducer="cd frontend && MONKEY_GAMES=official-4p npx playwright test",
            phase="ui",
        ),
    ]
    groups = fbt.aggregate_findings(findings, phase_order=("saves", "deep", "ui"))
    assert len(groups) == 2
    assert groups[0].count == 2
    assert groups[0].phases == ["saves", "deep"]
    assert groups[0].first.bundle == "saves/official_3p/failures/match_a.json"

    summary = fbt.render_summary([saves, deep], findings)
    assert "| saves | done | 0 | 12.5s | 4 | 400 | 30 | [`saves`](saves) |" in summary
    assert "| deep | capped | - | 60.0s | 3 | 900 | 5 |" in summary
    assert "3 occurrence(s) in 2 distinct finding(s)" in summary
    assert "saves, deep" in summary
    assert shared_repro in summary
    assert "2 component(s) never fired: `effect:example_effect`, `hook:example_hook`" in (
        summary
    )
    assert "uv run python -m src.arena" in summary

    assert "No findings." in fbt.render_summary([saves], [])
    no_components = fbt.render_summary([saves], [])
    assert "No `--components` phase ran to completion in this run." in no_components


def test_runner_error_is_retried_on_resume(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    run_root = tmp_path / "full"
    monkeypatch.setattr(fbt, "RUN_ROOT", run_root)

    def boom(*args: object, **kwargs: object) -> fbt.PhaseRecord:
        raise RuntimeError("boom")

    monkeypatch.setattr(fbt, "run_phase", boom)
    assert fbt.main(["--phases", "api"]) == 1

    run_dir = fbt.latest_run_dir(run_root)
    assert run_dir is not None
    api_dir = fbt.phase_dir(run_dir, "api")
    assert not fbt.has_finished_marker(api_dir)
    assert fbt.phases_to_run(["api"], run_dir, resume=True) == ["api"]
    record = fbt.load_phase_record(api_dir)
    assert record is not None
    assert record.status == "failed"
    assert record.reason == "runner error: RuntimeError: boom"
    summary = (run_dir / fbt.SUMMARY_FILE).read_text(encoding="utf-8")
    assert "| api | failed |" in summary
    assert "runner error: RuntimeError: boom" in summary


def test_runner_error_after_finished_marker_is_retried_on_resume(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    run_root = tmp_path / "full"
    monkeypatch.setattr(fbt, "RUN_ROOT", run_root)

    def fake_run_phase(
        phase: str,
        run_dir: Path,
        *,
        jobs: int,
        cap_seconds: float,
        dry_run: bool = False,
    ) -> fbt.PhaseRecord:
        path = fbt.phase_dir(run_dir, phase)
        path.mkdir(parents=True, exist_ok=True)
        record = fbt.PhaseRecord(
            phase=phase,
            status="done",
            exit_code=0,
            wall_seconds=0.0,
            started="t1",
            ended="t2",
            report_path=None,
            games=None,
            steps=None,
            new_seen=None,
        )
        fbt.write_finished_marker(path, record)
        raise RuntimeError("after marker")

    monkeypatch.setattr(fbt, "run_phase", fake_run_phase)
    assert fbt.main(["--phases", "api"]) == 1

    run_dir = fbt.latest_run_dir(run_root)
    assert run_dir is not None
    api_dir = fbt.phase_dir(run_dir, "api")
    assert not fbt.has_finished_marker(api_dir)
    assert fbt.phases_to_run(["api"], run_dir, resume=True) == ["api"]
    record = fbt.load_phase_record(api_dir)
    assert record is not None
    assert record.status == "failed"
    summary = (run_dir / fbt.SUMMARY_FILE).read_text(encoding="utf-8")
    assert "| api | failed |" in summary


def test_summary_header_occurrences_match_count_column() -> None:
    findings = [
        fbt.Finding(
            kind="exception",
            exception_type="KeyError",
            src_frame="src/core/a.py:b",
            window_key="-",
            bundle="a.json",
            reproducer="repro a",
            phase="api",
            occurrences=2,
        ),
        fbt.Finding(
            kind="exception",
            exception_type="KeyError",
            src_frame="src/core/a.py:b",
            window_key="-",
            bundle="b.json",
            reproducer="repro b",
            phase="api",
            occurrences=3,
        ),
        fbt.Finding(
            kind="exception",
            exception_type="ValueError",
            src_frame="src/core/c.py:d",
            window_key="-",
            bundle="c.json",
            reproducer="repro c",
            phase="api",
            occurrences=4,
        ),
    ]
    summary = fbt.render_summary([], findings)
    lines = summary.splitlines()
    header = next(line for line in lines if line.startswith("| Failure kind |"))
    table_start = lines.index(header)
    counts: list[int] = []
    for line in lines[table_start + 2 :]:
        if not line.startswith("|"):
            break
        counts.append(int(line.split("|")[5].strip()))
    assert counts == [5, 4]
    assert sum(counts) == 9
    assert "9 occurrence(s) in 2 distinct finding(s)" in summary
