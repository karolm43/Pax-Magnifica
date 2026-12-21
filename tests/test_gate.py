"""Release gate (T-0321): six always-present rows, read-only artefacts, manual rows."""

from __future__ import annotations

import json
import os
from collections import Counter
from datetime import date, datetime
from pathlib import Path
from typing import Literal, cast, get_args

import pytest

from src.audit import action_card_windows, component_windows, gate
from src.audit.card_sources import Leak
from src.audit.compliance_sweep import (
    BROKEN,
    PIN_OK,
    UNTESTED,
    UNUSED,
    Sweep,
)
from src.audit.compliance_sweep import Row as SweepRow
from src.audit.text_pins import PinKind
from src.core import variants

REPO: Path = Path(__file__).resolve().parent.parent

_PIN_UNVERIFIED = cast(PinKind, get_args(PinKind)[0])
_PIN_TEXT_CHANGED = cast(PinKind, get_args(PinKind)[1])

# Built by concatenation on purpose: the whole alias must not appear as one
# string literal in this file, or the leak guard would flag this test itself.
_PLANTED_ALIAS = "bou" + "nty"


@pytest.fixture(scope="module")
def real_gate() -> gate.Gate:
    """One full collection for the module (B/C registries are the slow part)."""
    return gate.collect(REPO, REPO / "fuzz_reports")


def test_six_rows_always_present(real_gate: gate.Gate) -> None:
    assert [row.letter for row in real_gate.rows] == ["A", "B", "C", "D", "E", "F"]
    assert all("0" in row.target for row in real_gate.rows)
    assert all(row.official and row.pax for row in real_gate.rows)


def test_row_b_and_c_shapes(real_gate: gate.Gate) -> None:
    row_b = real_gate.rows[1]
    assert row_b.official.startswith("broken ")
    assert "untested" in row_b.official and "untested" in row_b.pax
    assert "unverified" in row_b.official and "text_changed" in row_b.official
    assert "unverified" in row_b.pax and "text_changed" in row_b.pax
    assert len(row_b.offenders) <= gate.MAX_OFFENDERS
    assert all(" - " in offender for offender in row_b.offenders)
    assert all(
        offender.startswith(("official ", gate.PAX_INFO_PREFIX))
        for offender in row_b.offenders
    )
    row_c = real_gate.rows[2]
    assert "slips" in row_c.official and "unreachable" in row_c.pax
    assert len(row_c.offenders) <= gate.MAX_OFFENDERS
    assert all(
        offender.endswith(" - slips") or offender.endswith(" - unreachable")
        for offender in row_c.offenders
    )


def test_row_a_shape(real_gate: gate.Gate) -> None:
    row_a = real_gate.rows[0]
    assert row_a.official == row_a.pax
    assert int(row_a.official) == row_a.offender_total
    assert len(row_a.offenders) <= gate.MAX_OFFENDERS


def test_missing_fuzz_dir_is_not_run(tmp_path: Path) -> None:
    row = gate._fuzz_row(tmp_path / "absent")

    assert row.not_run
    assert row.official == "not run"
    assert row.pax == "not run"


def _write_bundle(
    directory: Path,
    name: str,
    payload: dict[str, object],
    when: datetime | None = None,
) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / name
    path.write_text(json.dumps(payload), encoding="utf-8")
    stamp = (when or datetime(2026, 12, 1, 12, 0, 0)).timestamp()
    os.utime(path, (stamp, stamp))
    return path


def _arena_payload(players: int, content: str, matches: int = 2) -> dict[str, object]:
    return {
        "kind": "arena_report",
        "summary": {
            "matches": matches,
            "invalid": 0,
            "valid": matches,
            "players": players,
            "content": content,
        },
    }


def test_fixture_fuzz_bundle_one_failure_is_red(tmp_path: Path) -> None:
    fuzz_dir = tmp_path / "fuzz_reports"
    _write_bundle(
        fuzz_dir / "official",
        "fuzz_cards_seed7.json",
        {
            "seed": 7,
            "scenario": "cards",
            "content_set": "official",
            "factions": ["a", "b", "c", "d"],
            "failure": "stalled: round 2",
        },
    )

    row = gate._fuzz_row(fuzz_dir)

    assert not row.not_run
    assert row.red
    # A lone fuzz JSON is a failure dump, never a played game; with no
    # arena/run-summary artefact in the folder it stays undated.
    assert row.official == "1 undated failure dumps (1 stalls)"
    assert "failure dumps" in row.official
    assert "games" not in row.official
    assert row.measured == "2026-12-01"
    assert any("seed 7" in offender for offender in row.offenders)


def test_fixture_fuzz_bundles_covering_targets_is_green(tmp_path: Path) -> None:
    fuzz_dir = tmp_path / "fuzz_reports"
    _write_bundle(
        fuzz_dir / "official",
        "arena_report.json",
        _arena_payload(players=3, content="official", matches=1),
    )

    row = gate._fuzz_row(fuzz_dir)

    assert not row.red
    assert row.official == "1 games, 0 failures"
    assert row.pax == "0 failure dumps (0 stalls)"


def test_stale_dump_older_than_run_summary_is_ignored(tmp_path: Path) -> None:
    fuzz_dir = tmp_path / "fuzz_reports"
    _write_bundle(
        fuzz_dir / "official",
        "fuzz_cards_seed7.json",
        {
            "seed": 7,
            "scenario": "cards",
            "content_set": "official",
            "factions": ["a", "b", "c", "d"],
            "failure": "stalled: round 2",
        },
        when=datetime(2026, 12, 1, 12, 0, 0),
    )
    _write_bundle(
        fuzz_dir / "official",
        "arena_report.json",
        _arena_payload(players=4, content="official"),
        when=datetime(2026, 12, 2, 12, 0, 0),
    )

    row = gate._fuzz_row(fuzz_dir)

    assert row.official == "2 games, 0 failures"
    assert "failure dumps" not in row.official
    assert not any("seed 7" in offender for offender in row.offenders)


def _failure_dump(seed: int, content_set: str) -> dict[str, object]:
    return {
        "seed": seed,
        "scenario": "cards",
        "content_set": content_set,
        "factions": ["a", "b", "c", "d"],
        "failure": "stalled: round 2",
    }


def test_pax_only_failure_dump_keeps_row_d_green(tmp_path: Path) -> None:
    fuzz_dir = tmp_path / "fuzz_reports"
    _write_bundle(
        fuzz_dir / "official",
        "arena_report.json",
        _arena_payload(players=4, content="official"),
        when=datetime(2026, 12, 1, 12, 0, 0),
    )
    _write_bundle(
        fuzz_dir / "pax",
        "fuzz_cards_seed60.json",
        _failure_dump(60, variants.PAX),
        when=datetime(2026, 12, 2, 12, 0, 0),
    )

    row = gate._fuzz_row(fuzz_dir)

    assert not row.red
    assert any(
        offender.startswith(gate.PAX_INFO_PREFIX) and "seed 60" in offender
        for offender in row.offenders
    )


def test_official_dump_turns_row_d_red(tmp_path: Path) -> None:
    fuzz_dir = tmp_path / "fuzz_reports"
    _write_bundle(
        fuzz_dir / "official",
        "arena_report.json",
        _arena_payload(players=4, content="official"),
        when=datetime(2026, 12, 1, 12, 0, 0),
    )
    _write_bundle(
        fuzz_dir / "official",
        "fuzz_cards_seed7.json",
        _failure_dump(7, variants.OFFICIAL),
        when=datetime(2026, 12, 2, 12, 0, 0),
    )

    row = gate._fuzz_row(fuzz_dir)

    assert row.red
    assert any(
        offender.startswith("official ") and "seed 7" in offender
        for offender in row.offenders
    )


def test_coverage_offender_names_full_official_game(tmp_path: Path) -> None:
    fuzz_dir = tmp_path / "fuzz_reports"
    _write_bundle(
        fuzz_dir / "pax",
        "arena_report.json",
        _arena_payload(players=3, content=variants.PAX, matches=1),
    )

    row = gate._fuzz_row(fuzz_dir)

    assert row.red
    assert "no full official game on record" in row.offenders
    assert "no 3-4 player game on record" in row.offenders
    assert all("full PAX" not in offender for offender in row.offenders)
    assert row.target == (
        "0 failures; at least one full official game and one 3-4 player game"
    )


def test_dump_newer_than_run_summary_is_current(tmp_path: Path) -> None:
    fuzz_dir = tmp_path / "fuzz_reports"
    _write_bundle(
        fuzz_dir / "official",
        "arena_report.json",
        _arena_payload(players=4, content="official"),
        when=datetime(2026, 12, 1, 12, 0, 0),
    )
    _write_bundle(
        fuzz_dir / "official",
        "fuzz_cards_seed7.json",
        {
            "seed": 7,
            "scenario": "cards",
            "content_set": "official",
            "factions": ["a", "b", "c", "d"],
            "failure": "stalled: round 2",
        },
        when=datetime(2026, 12, 2, 12, 0, 0),
    )

    row = gate._fuzz_row(fuzz_dir)

    assert row.red
    assert row.official == "2 games, 0 failures; 1 failure dumps (1 stalls)"
    assert "undated" not in row.official
    assert any("seed 7" in offender for offender in row.offenders)


def _sweep_row(
    component_id: str,
    severity: str,
    *,
    key: str = "",
    pin_state: PinKind | Literal["ok"] = PIN_OK,
) -> SweepRow:
    return SweepRow(
        key=key,
        category="",
        component_id=component_id,
        name="",
        source="",
        body="",
        effect=False,
        inputs=False,
        provider="",
        channels=(),
        action=False,
        dead=False,
        flow=False,
        rulings_tested=False,
        gaps=0,
        requires=0,
        pax_status=None,
        severity=severity,
        reason="",
        pin_state=pin_state,
    )


def _fake_sweep(
    content_set: str,
    rows: tuple[SweepRow, ...],
    *,
    stale_pins: tuple[str, ...] = (),
) -> Sweep:
    return Sweep(
        content_set=content_set,
        rows=rows,
        severity=Counter(row.severity for row in rows),
        by_category={},
        reachable=0,
        dead_hooks=(),
        dead_hand=(),
        dead_effects=(),
        windows=0,
        timed_windows=0,
        engine_keys=0,
        coverage_keys=0,
        pax_statuses=Counter(),
        pax_cards=Counter(),
        pax_points=0,
        pax_points_cited=0,
        pax_point_statuses=Counter(),
        stale_pins=stale_pins,
    )


def test_row_b_offenders_carry_content_set_prefix() -> None:
    row = gate._compliance_row(
        {
            variants.OFFICIAL: _fake_sweep(
                variants.OFFICIAL, (_sweep_row("blitz", UNTESTED),)
            ),
            variants.PAX: _fake_sweep(variants.PAX, (_sweep_row("paxonly", BROKEN),)),
        }
    )

    assert row.red
    assert row.offenders == (
        "official blitz - untested",
        f"{gate.PAX_INFO_PREFIX} paxonly - broken",
    )


def _card_window(content_set: str, card_id: str, klass: str) -> action_card_windows.Window:
    return action_card_windows.Window(
        content_set=content_set,
        card_id=card_id,
        name="",
        source="",
        timing="",
        reaction=False,
        points=(),
        providers=(),
        contexts=(),
        klass=klass,
        basis="",
        closes="",
        block=None,
        rewindable=False,
    )


def _windows_row(
    official_cards: list[action_card_windows.Window],
    pax_cards: list[action_card_windows.Window],
) -> gate.Row:
    cards: dict[str, list[action_card_windows.Window]] = {
        variants.OFFICIAL: official_cards,
        variants.PAX: pax_cards,
    }
    components: dict[str, list[component_windows.Window]] = {
        variants.OFFICIAL: [],
        variants.PAX: [],
    }
    return gate._windows_row(cards, components)


def test_row_c_official_slip_turns_red() -> None:
    row = _windows_row(
        [_card_window(variants.OFFICIAL, "blitz", action_card_windows.SLIPS)],
        [],
    )

    assert row.red
    assert row.offenders == ("official blitz - slips",)


def test_pax_only_slip_keeps_row_c_green() -> None:
    row = _windows_row(
        [],
        [_card_window(variants.PAX, "paxslide", action_card_windows.SLIPS)],
    )

    assert not row.red
    assert row.official == "slips 0, unreachable 0"
    assert row.pax == "slips 1, unreachable 0"
    assert row.offenders == (f"{gate.PAX_INFO_PREFIX} paxslide - slips",)


def test_pax_only_broken_card_keeps_row_b_green() -> None:
    row = gate._compliance_row(
        {
            variants.OFFICIAL: _fake_sweep(variants.OFFICIAL, ()),
            variants.PAX: _fake_sweep(variants.PAX, (_sweep_row("paxonly", BROKEN),)),
        }
    )

    assert not row.red
    assert row.official == (
        "broken 0, untested 0, unverified 0, text_changed 0, stale_pin 0"
    )
    assert row.pax == "broken 1, untested 0, unverified 0, text_changed 0, stale_pin 0"
    assert row.offenders == (f"{gate.PAX_INFO_PREFIX} paxonly - broken",)


@pytest.mark.parametrize("state", [_PIN_UNVERIFIED, _PIN_TEXT_CHANGED])
def test_official_pin_issue_turns_row_b_red_naming_key_and_state(state: PinKind) -> None:
    official_row = _sweep_row(
        "blitz", UNTESTED, key="action_cards:blitz", pin_state=state
    )
    row = gate._compliance_row(
        {
            variants.OFFICIAL: _fake_sweep(variants.OFFICIAL, (official_row,)),
            variants.PAX: _fake_sweep(variants.PAX, ()),
        }
    )

    assert row.red
    assert f"unverified {int(state == _PIN_UNVERIFIED)}, " in row.official
    assert f"text_changed {int(state == _PIN_TEXT_CHANGED)}, " in row.official
    assert "stale_pin 0" in row.official
    # one offender line combining severity + pin state (no second slot)
    assert row.offenders == (
        f"official action_cards:blitz - untested + {state}",
    )
    assert row.offender_total == 1


def test_pax_only_pin_issue_keeps_row_b_green() -> None:
    pax_row = _sweep_row(
        "paxonly", "ok", key="action_cards:paxonly", pin_state=_PIN_UNVERIFIED
    )
    row = gate._compliance_row(
        {
            variants.OFFICIAL: _fake_sweep(variants.OFFICIAL, ()),
            variants.PAX: _fake_sweep(variants.PAX, (pax_row,)),
        }
    )

    assert not row.red
    assert row.official == (
        "broken 0, untested 0, unverified 0, text_changed 0, stale_pin 0"
    )
    assert row.pax == "broken 0, untested 0, unverified 1, text_changed 0, stale_pin 0"
    assert row.offenders == (
        f"{gate.PAX_INFO_PREFIX} action_cards:paxonly - unverified",
    )


def test_official_stale_pin_turns_row_b_red_and_is_named() -> None:
    row = gate._compliance_row(
        {
            variants.OFFICIAL: _fake_sweep(
                variants.OFFICIAL, (), stale_pins=("action_cards:orphan",)
            ),
            variants.PAX: _fake_sweep(variants.PAX, ()),
        }
    )

    assert row.red
    assert row.official == (
        "broken 0, untested 0, unverified 0, text_changed 0, stale_pin 1"
    )
    assert row.offenders == ("official action_cards:orphan - stale_pin",)


def test_pax_only_stale_pin_keeps_row_b_green() -> None:
    row = gate._compliance_row(
        {
            variants.OFFICIAL: _fake_sweep(variants.OFFICIAL, ()),
            variants.PAX: _fake_sweep(
                variants.PAX, (), stale_pins=("action_cards:orphan",)
            ),
        }
    )

    assert not row.red
    assert row.pax == "broken 0, untested 0, unverified 0, text_changed 0, stale_pin 1"
    assert row.offenders == (
        f"{gate.PAX_INFO_PREFIX} action_cards:orphan - stale_pin",
    )


def test_not_used_row_pin_issue_is_not_a_row_b_offender() -> None:
    unused_row = _sweep_row(
        "old", UNUSED, key="action_cards:old", pin_state=_PIN_UNVERIFIED
    )
    row = gate._compliance_row(
        {
            variants.OFFICIAL: _fake_sweep(variants.OFFICIAL, (unused_row,)),
            variants.PAX: _fake_sweep(variants.PAX, ()),
        }
    )

    assert not row.red
    assert row.official == (
        "broken 0, untested 0, unverified 0, text_changed 0, stale_pin 0"
    )
    assert row.offenders == ()


def test_row_b_pin_offenders_are_capped() -> None:
    rows = tuple(
        _sweep_row(
            f"card{index}",
            "ok",
            key=f"action_cards:card{index}",
            pin_state=_PIN_UNVERIFIED,
        )
        for index in range(25)
    )
    row = gate._compliance_row(
        {
            variants.OFFICIAL: _fake_sweep(variants.OFFICIAL, rows),
            variants.PAX: _fake_sweep(variants.PAX, ()),
        }
    )

    assert row.red
    assert row.official == (
        "broken 0, untested 0, unverified 25, text_changed 0, stale_pin 0"
    )
    assert len(row.offenders) == gate.MAX_OFFENDERS
    assert row.offender_total == 25
    assert row.offenders[0] == "official action_cards:card0 - unverified"
    assert all(offender.endswith(" - unverified") for offender in row.offenders)


def test_planted_leak_tree_turns_row_a_red(tmp_path: Path) -> None:
    tests_dir = tmp_path / "tests"
    tests_dir.mkdir()
    (tests_dir / "planted.py").write_text(f'card = "{_PLANTED_ALIAS}"\n', encoding="utf-8")

    row = gate._content_row(tmp_path)

    assert row.red
    assert row.official == "1"
    assert row.offenders == (f"tests/planted.py:1 {_PLANTED_ALIAS}",)


def test_forced_find_leaks_turns_row_a_red(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Anti-vacuity seam: forcing one leak must turn row A red (T-0321 Done)."""
    monkeypatch.setattr(
        gate,
        "find_leaks",
        lambda _root: [Leak("tests/planted.py", 3, _PLANTED_ALIAS)],
    )

    row = gate._content_row(tmp_path)

    assert row.red
    assert row.offenders == (f"tests/planted.py:3 {_PLANTED_ALIAS}",)


def test_manual_zero_findings_is_green(tmp_path: Path) -> None:
    manual_dir = tmp_path / "docs/audit"
    manual_dir.mkdir(parents=True)
    (manual_dir / "gate_manual.json").write_text(
        json.dumps(
            {
                "playtest": {
                    "date": "2026-12-10",
                    "open_findings": 0,
                    "report": "docs/audit/2026-12-10/PLAYTEST.md",
                },
                "playtest_agent": None,
            }
        ),
        encoding="utf-8",
    )

    row_f = gate._manual_row(tmp_path, "F", "Human playtest", "playtest")
    missing = gate._manual_row(tmp_path, "E", "Missing key", "windows")

    assert not row_f.red
    assert not row_f.not_run
    assert row_f.official == "0 open findings"
    assert row_f.measured == "2026-12-10"
    assert missing.not_run


def test_manual_row_without_date_is_unknown(tmp_path: Path) -> None:
    manual_dir = tmp_path / "docs/audit"
    manual_dir.mkdir(parents=True)
    (manual_dir / "gate_manual.json").write_text(
        json.dumps({"playtest": {"open_findings": 0}}), encoding="utf-8"
    )

    row = gate._manual_row(tmp_path, "F", "Human playtest", "playtest")
    text = gate.render_markdown(gate.Gate(rows=(row,)), date(2026, 12, 25))

    assert row.measured == "unknown"
    assert "| unknown | GREEN |" in text


def _slot_summary(
    failures: list[dict[str, object]] | None = None,
    *,
    edge_clamp: list[str] | None = None,
    date: str = "2026-12-20T10:00:00.000Z",
) -> dict[str, object]:
    return {
        "date": date,
        "viewports": ["1920x1080"],
        "failures": failures or [],
        "decisionMinEdgeClamp": edge_clamp or [],
    }


def _visual_summary(
    *,
    changed: list[str] | None = None,
    failed: list[str] | None = None,
    status: str = "passed",
    date: str = "2026-12-20T13:00:00.000Z",
) -> dict[str, object]:
    return {
        "date": date,
        "status": status,
        "result": "passed" if status == "passed" else "failed",
        "total": 91,
        "expected": 91,
        "changed": changed or [],
        "failed": failed or [],
    }


def _write_summaries(
    fuzz_dir: Path,
    slots: dict[str, object] | None = None,
    visual: dict[str, object] | None = None,
) -> None:
    if slots is not None:
        _write_bundle(fuzz_dir / "window_slots", "summary.json", slots)
    if visual is not None:
        _write_bundle(fuzz_dir / "visual", "summary.json", visual)


def test_windows_auto_row_both_clean_is_green(tmp_path: Path) -> None:
    fuzz_dir = tmp_path / "fuzz_reports"
    _write_summaries(
        fuzz_dir,
        _slot_summary(date="2026-12-19T08:00:00.000Z"),
        _visual_summary(date="2026-12-20T13:37:35.830Z"),
    )

    row = gate._windows_auto_row(fuzz_dir)

    assert not row.red
    assert not row.not_run
    assert row.official == "slots 0 failures, visual 91/91 passed"
    assert row.offenders == ()
    assert row.measured == "2026-12-19"


def test_windows_auto_row_changed_visual_is_red_naming_kind(tmp_path: Path) -> None:
    fuzz_dir = tmp_path / "fuzz_reports"
    _write_summaries(
        fuzz_dir,
        _slot_summary(),
        _visual_summary(changed=["agenda"]),
    )

    row = gate._windows_auto_row(fuzz_dir)

    assert row.red
    assert row.offenders == ("visual changed: agenda",)


def test_windows_auto_row_failed_visual_is_red(tmp_path: Path) -> None:
    fuzz_dir = tmp_path / "fuzz_reports"
    _write_summaries(
        fuzz_dir,
        _slot_summary(),
        _visual_summary(failed=["corner"], status="failed"),
    )

    row = gate._windows_auto_row(fuzz_dir)

    assert row.red
    assert row.offenders == ("visual failed: corner", "visual status: failed")


def test_windows_auto_row_in_progress_status_is_red(tmp_path: Path) -> None:
    fuzz_dir = tmp_path / "fuzz_reports"
    _write_summaries(fuzz_dir, _slot_summary(), _visual_summary(status="in-progress"))

    row = gate._windows_auto_row(fuzz_dir)

    assert row.red
    assert row.offenders == ("visual status: in-progress",)


def test_windows_auto_row_missing_counts_is_red(tmp_path: Path) -> None:
    fuzz_dir = tmp_path / "fuzz_reports"
    visual = _visual_summary()
    del visual["total"]
    del visual["expected"]
    _write_summaries(fuzz_dir, _slot_summary(), visual)

    row = gate._windows_auto_row(fuzz_dir)

    assert row.red
    assert row.offenders == (
        "visual summary: missing or invalid total",
        "visual summary: missing or invalid expected",
    )


def test_windows_auto_row_total_not_expected_is_red(tmp_path: Path) -> None:
    fuzz_dir = tmp_path / "fuzz_reports"
    visual = _visual_summary()
    visual["total"] = 90
    _write_summaries(fuzz_dir, _slot_summary(), visual)

    row = gate._windows_auto_row(fuzz_dir)

    assert row.red
    assert row.offenders == ("visual summary: total 90 != expected 91",)


def test_windows_auto_row_invalid_date_is_red_and_not_rendered_as_today(
    tmp_path: Path,
) -> None:
    fuzz_dir = tmp_path / "fuzz_reports"
    _write_summaries(
        fuzz_dir,
        _slot_summary(date="2026-13-99T08:00:00.000Z"),
        _visual_summary(),
    )

    row = gate._windows_auto_row(fuzz_dir)
    text = gate.render_markdown(gate.Gate(rows=(row,)), date(2026, 12, 25))

    assert row.red
    assert row.offenders == ("slots summary: missing or invalid date",)
    assert row.measured == "unknown"
    assert "| unknown | RED |" in text
    assert "| 2026-12-25 | RED |" not in text


def test_windows_auto_row_zero_expected_is_red(tmp_path: Path) -> None:
    fuzz_dir = tmp_path / "fuzz_reports"
    visual = _visual_summary()
    visual["total"] = 0
    visual["expected"] = 0
    _write_summaries(fuzz_dir, _slot_summary(), visual)

    row = gate._windows_auto_row(fuzz_dir)

    assert row.red
    assert row.offenders == ("visual summary: expected must be positive",)


def test_render_live_row_without_date_uses_generation_date() -> None:
    live_row = gate.Row(
        letter="A",
        title="Content",
        official="0",
        pax="0",
        target="0",
        source="test source",
        measured=None,
        red=False,
    )
    text = gate.render_markdown(gate.Gate(rows=(live_row,)), date(2026, 12, 25))

    assert "| 2026-12-25 | GREEN |" in text
    assert "| unknown |" not in text


def test_windows_auto_row_malformed_summary_is_not_run(tmp_path: Path) -> None:
    fuzz_dir = tmp_path / "fuzz_reports"
    slot_path = fuzz_dir / "window_slots" / "summary.json"
    slot_path.parent.mkdir(parents=True)
    slot_path.write_text("{not json", encoding="utf-8")
    _write_summaries(fuzz_dir, None, _visual_summary())

    row = gate._windows_auto_row(fuzz_dir)

    assert row.not_run
    assert row.red
    assert row.official == "not run"
    assert row.measured is None


def test_windows_auto_row_slot_failure_is_red_naming_pair(tmp_path: Path) -> None:
    fuzz_dir = tmp_path / "fuzz_reports"
    _write_summaries(
        fuzz_dir,
        _slot_summary(
            [
                {
                    "viewport": "1920x1080",
                    "query": "/dev/slots?activity=1",
                    "slots": ["turn-actions"],
                    "rule": "covers-hand-dock",
                }
            ]
        ),
        _visual_summary(),
    )

    row = gate._windows_auto_row(fuzz_dir)

    assert row.red
    assert row.offenders == (
        "slots 1920x1080 /dev/slots?activity=1 turn-actions - covers-hand-dock",
    )


def test_windows_auto_row_edge_clamp_only_is_green(tmp_path: Path) -> None:
    fuzz_dir = tmp_path / "fuzz_reports"
    _write_summaries(
        fuzz_dir,
        _slot_summary(
            edge_clamp=[
                "1280x720 /dev/slots?activity=1",
                "1280x720 /dev/slots?banner=1&activity=1",
            ]
        ),
        _visual_summary(),
    )

    row = gate._windows_auto_row(fuzz_dir)

    assert not row.red
    assert row.offenders == ()


@pytest.mark.parametrize("missing", ["slots", "visual", "both"])
def test_windows_auto_row_missing_summary_is_not_run(
    tmp_path: Path, missing: str
) -> None:
    fuzz_dir = tmp_path / "fuzz_reports"
    _write_summaries(
        fuzz_dir,
        _slot_summary() if missing == "visual" else None,
        _visual_summary() if missing == "slots" else None,
    )

    row = gate._windows_auto_row(fuzz_dir)

    assert row.not_run
    assert row.red
    assert row.official == "not run"
    assert row.pax == "not run"
    assert row.measured is None


def test_render_header_names_release_scope() -> None:
    text = gate.render_markdown(gate.Gate(rows=()), date(2026, 12, 19))

    assert (
        "| Row | Official (v1) | PAX (v1.1, info) | Target | Source | Measured | State |"
        in text
    )
    assert (
        "Only the Official (v1) column decides each row's state; "
        "the PAX (v1.1, info) column is informational."
        in text
    )


def test_render_lists_pax_informational_offenders_for_green_row() -> None:
    row = gate._compliance_row(
        {
            variants.OFFICIAL: _fake_sweep(variants.OFFICIAL, ()),
            variants.PAX: _fake_sweep(variants.PAX, (_sweep_row("paxonly", BROKEN),)),
        }
    )
    text = gate.render_markdown(gate.Gate(rows=(row,)), date(2026, 12, 19))

    assert "| GREEN |" in text
    assert "## B Card does what the text says - PAX (v1.1, informational)" in text
    assert f"- {gate.PAX_INFO_PREFIX} paxonly - broken" in text


def test_render_uses_injected_date_and_caps_offenders() -> None:
    capped, total = gate._capped([f"offender {index}" for index in range(25)])
    red_row = gate.Row(
        letter="A",
        title="Content",
        official="25",
        pax="25",
        target="0",
        source="test source",
        measured=None,
        red=True,
        offenders=capped,
        offender_total=total,
    )
    other = gate.Row(
        letter="B",
        title="Card does what the text says",
        official="broken 0, untested 0",
        pax="broken 0, untested 0",
        target="0 broken, 0 untested",
        source="test source",
        measured="2026-12-09",
        red=False,
    )
    text = gate.render_markdown(gate.Gate(rows=(red_row, other)), date(2026, 12, 11))

    assert "Generated on 2026-12-11" in text
    assert "| A Content | 25 | 25 | 0 |" in text
    assert "- offender 0" in text
    assert "- offender 19" in text
    assert "- offender 20" not in text
    assert "and 5 more" in text
    assert "| 2026-12-09 | GREEN |" in text
