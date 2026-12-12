"""Tests for the text-vs-code results summary generator (T-0327).

The v1 counts are the parser's proof: the committed result tables under
``docs/audit/text_vs_code`` must reproduce official 721/4/1/315 and PAX 705/10/2/488
(user decision 2026-12-11, option A - the hand-written SUMMARY.md ``unclear`` column
was off by 3+2). Breaking the verdict-column parse must fail that test.
"""

from pathlib import Path

import pytest

from src.audit.text_vs_code_results import collect, main, parse, render_markdown

REPO = Path(__file__).resolve().parents[1]
V1_RESULTS = REPO / "docs" / "audit" / "text_vs_code"

HEADER = "| key | verdict | text clause | code (file:line) | note |\n|---|---|---|---|---|\n"


def _write(root: Path, content_set: str, name: str, body: str) -> Path:
    path = root / content_set / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("# fixture\n\n" + HEADER + body, encoding="utf-8")
    return path


def test_v1_counts_reproduced() -> None:
    results = collect(V1_RESULTS)
    assert results.counts["official"] == {
        "match": 721,
        "mismatch": 4,
        "missing": 1,
        "unclear": 315,
        "superseded": 0,
    }
    assert results.counts["pax"] == {
        "match": 705,
        "mismatch": 10,
        "missing": 2,
        "unclear": 488,
        "superseded": 0,
    }
    assert results.total_rows == 2246
    assert results.malformed == ()
    assert results.file_count == 180


def test_malformed_line_is_reported_not_dropped(tmp_path: Path) -> None:
    _write(
        tmp_path,
        "official",
        "cards.md",
        "| `action_cards:abs` | match | \"Exhaust.\" | `x.py:1` | fine |\n"
        "| `action_cards:bad` | maybe | \"Oops.\" | `x.py:2` | unknown verdict |\n"
        "| `action_cards:short` | match |\n",
    )
    rows = parse(tmp_path)
    results = collect(tmp_path)
    assert [row.key for row in rows] == [
        "action_cards:abs",
        "action_cards:bad",
        "action_cards:short",
    ]
    assert results.count("official", "match") == 1
    assert [row.key for row in results.malformed] == [
        "action_cards:bad",
        "action_cards:short",
    ]
    assert "unknown verdict" in (results.malformed[0].error or "")
    report = render_markdown(results, "fixture")
    malformed_section = report.split("## Malformed lines", 1)[1]
    assert results.malformed[0].location in malformed_section
    assert "unknown verdict 'maybe'" in malformed_section


def test_missing_note_column_and_extra_spaces_are_tolerated(tmp_path: Path) -> None:
    _write(
        tmp_path,
        "official",
        "cards.md",
        "|  `action_cards:abs`  |  match  | \"Exhaust.\" | `x.py:1` |\n",
    )
    results = collect(tmp_path)
    assert results.count("official", "match") == 1
    assert results.malformed == ()


def test_ranking_puts_action_card_before_faction_ability(tmp_path: Path) -> None:
    _write(
        tmp_path,
        "official",
        "mix.md",
        "| `abilities:the_tribuni` | mismatch | \"choose a hero\" | `k.py:1` | |\n"
        "| `agendas:arbiter` | mismatch | \"swap a card\" | `a.py:1` | |\n"
        "| `action_cards:scramble` | missing | \"reroll\" | `s.py:1` | |\n"
        "| `technologies:foo` | mismatch | \"cost\" | `t.py:1` | |\n"
        "| `promissory_notes:bar` | mismatch | \"gain\" | `p.py:1` | |\n",
    )
    results = collect(tmp_path)
    assert [suspect.key for suspect in results.suspects] == [
        "action_cards:scramble",
        "technologies:foo",
        "promissory_notes:bar",
        "agendas:arbiter",
        "abilities:the_tribuni",
    ]
    report = render_markdown(results, "fixture")
    assert report.index("action_cards:scramble") < report.index("abilities:the_tribuni")


def test_keys_out_lists_exactly_the_unclear_keys(tmp_path: Path) -> None:
    _write(
        tmp_path,
        "official",
        "cards.md",
        "| `action_cards:zeta` | unclear | \"x\" | `x.py:1` | need: `y.py:2` |\n"
        "| `action_cards:abs` | match | \"x\" | `x.py:1` | |\n"
        "| `agendas:arbiter` | unclear | \"x\" | - | |\n"
        "| `action_cards:zeta` | unclear | \"x again\" | `x.py:9` | duplicate shard |\n",
    )
    keys_out = tmp_path / "keys.txt"
    assert main([str(tmp_path), "--keys-out", str(keys_out)]) == 0
    assert keys_out.read_text(encoding="utf-8").splitlines() == [
        "action_cards:zeta",
        "agendas:arbiter",
    ]


def test_needs_and_conflicts_are_collected(tmp_path: Path) -> None:
    _write(
        tmp_path,
        "official",
        "cards.md",
        "| `action_cards:abs` | unclear | \"x\" | `x.py:1` | need: `_ABS_HELPER` body |\n",
    )
    _write(
        tmp_path,
        "pax",
        "cards.md",
        "| `action_cards:abs` | match | \"x\" | `x.py:1` | |\n",
    )
    results = collect(tmp_path)
    assert [(entry.key, entry.need) for entry in results.needs] == [
        ("action_cards:abs", "`_ABS_HELPER` body")
    ]
    assert [conflict.key for conflict in results.conflicts] == ["action_cards:abs"]
    assert dict(results.conflicts[0].verdicts) == {
        "official": ("unclear",),
        "pax": ("match",),
    }


def test_superseded_row_parses_and_is_counted_apart(tmp_path: Path) -> None:
    _write(
        tmp_path,
        "official",
        "technologies.md",
        "| technologies:md_base | superseded (no own effect) | \"exhaust\" "
        "| `technologies_combat.py:49` | declare_superseded |\n"
        "| technologies:md | match | \"produce 1 hit\" | `technologies_combat.py:46` | |\n",
    )
    results = collect(tmp_path)
    assert results.malformed == ()
    assert [row.verdict for row in results.rows] == ["superseded", "match"]
    assert results.count("official", "superseded") == 1
    assert results.count("official", "match") == 1
    assert [suspect.key for suspect in results.suspects] == []
    assert results.unclear_keys == ()
    report = render_markdown(results, "fixture")
    assert "superseded - no own effect" in report
    assert "| official | 1 | 0 | 0 | 0 | 1 | 2 |" in report


def test_write_preserves_handwritten_tail_below_generated_block(tmp_path: Path) -> None:
    _write(
        tmp_path,
        "official",
        "technologies.md",
        "| `technologies:md_base` | superseded (no own effect) | \"x\" | `x.py:1` | |\n",
    )
    summary = tmp_path / "SUMMARY.md"
    tail = "## Spot-check\n\nHand-written notes.\n\n## Not re-reviewed in v2\n\nKeep me.\n"
    summary.write_text(
        "# Text vs code audit - summary (generated)\n\n## Malformed lines\n\n_None._\n\n" + tail,
        encoding="utf-8",
    )
    assert main([str(tmp_path), "--write", str(summary)]) == 0
    first = summary.read_text(encoding="utf-8")
    assert first.count("## Not re-reviewed in v2") == 1
    assert tail.rstrip() in first
    assert "| official | 0 | 0 | 0 | 0 | 1 | 1 |" in first
    # Regenerating again is idempotent: the tail is not duplicated or dropped.
    assert main([str(tmp_path), "--write", str(summary)]) == 0
    assert summary.read_text(encoding="utf-8") == first


def test_cli_on_missing_directory_fails(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main([str(tmp_path / "nope")]) == 2
    assert "no such directory" in capsys.readouterr().err
