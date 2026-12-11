"""Release gate (T-0321): six always-present rows, read-only artefacts, manual rows."""

from __future__ import annotations

import json
import os
from datetime import date, datetime
from pathlib import Path

import pytest

from src.audit import gate
from src.audit.card_sources import Leak

REPO: Path = Path(__file__).resolve().parent.parent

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
    assert len(row_b.offenders) <= gate.MAX_OFFENDERS
    assert all(" - " in offender for offender in row_b.offenders)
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


def _write_bundle(directory: Path, name: str, payload: dict[str, object]) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / name
    path.write_text(json.dumps(payload), encoding="utf-8")
    stamp = datetime(2026, 12, 1, 12, 0, 0).timestamp()
    os.utime(path, (stamp, stamp))
    return path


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
    assert row.official == "1 games, 1 failures, 1 stalls"
    assert row.measured == "2026-12-01"
    assert any("seed 7" in offender for offender in row.offenders)


def test_fixture_fuzz_bundles_covering_targets_is_green(tmp_path: Path) -> None:
    fuzz_dir = tmp_path / "fuzz_reports"
    _write_bundle(
        fuzz_dir / "pax",
        "fuzz_mixed_seed3.json",
        {
            "seed": 3,
            "scenario": "mixed",
            "content_set": "pax-1.0",
            "factions": ["a", "b", "c"],
            "failure": None,
        },
    )

    row = gate._fuzz_row(fuzz_dir)

    assert not row.red
    assert row.pax == "1 games, 0 failures, 0 stalls"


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
                "windows": {
                    "date": "2026-12-10",
                    "open_findings": 0,
                    "report": "docs/audit/2026-12-10/WINDOWS.md",
                },
                "playtest": None,
            }
        ),
        encoding="utf-8",
    )

    row_e = gate._manual_row(tmp_path, "E", "Decision windows look right", "windows")
    row_f = gate._manual_row(tmp_path, "F", "Human playtest", "playtest")

    assert not row_e.red
    assert not row_e.not_run
    assert row_e.official == "0 open findings"
    assert row_e.measured == "2026-12-10"
    assert row_f.not_run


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
