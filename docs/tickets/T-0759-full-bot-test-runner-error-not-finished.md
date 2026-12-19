---
id: T-0759
title: Full bot test - a runner crash is retried on resume, SUMMARY counts say what they count
status: done
owner: builder
scope: backend
created: 2026-12-19
---

## Goal

If the full bot test runner itself crashes during a phase, `--resume` runs that phase again instead of
skipping it as finished, and the summary's finding numbers match the table below them.

## Context

- T-0737 review NITs (`docs/handoff/ACTIVE.md:19`).
- `scripts/full_bot_test.py:1461-1480` - on an exception from `run_phase` the runner calls
  `write_finished_marker(...)` with `status="failed"`; `phases_to_run` / `has_finished_marker` (`:122-131`)
  then skip the phase on `--resume`. Skipped phases use `write_skipped_record` (`:1444`), which is not a marker.
- `scripts/full_bot_test.py:587-590` - the line says `{len(findings)} finding(s)` while the table's Count column
  is `sum(item.occurrences ...)` (`:506`); the two numbers disagree.

## Steps

1. `scripts/full_bot_test.py` - on a runner exception, record the phase as failed (in the summary) without the
   finished marker (same kind of record as `write_skipped_record`), so `--resume` retries it. A phase that ran
   and failed its own checks keeps its marker as today.
2. `scripts/full_bot_test.py` - the header line names both numbers consistently, e.g.
   "N occurrence(s) in M distinct finding(s)", using the same sum as the Count column.
3. `tests/test_full_bot_test.py` - runner exception -> no marker, phase listed by `phases_to_run(...,
   resume=True)`, summary shows it failed; header total equals the sum of the Count column.

## Done when

- New tests pass; reverting step 1 or 2 makes the matching test fail (anti-vacuity).

## QA

```bash
uv run pytest -q tests/test_full_bot_test.py tests/test_tickets.py
uv run ruff check scripts/full_bot_test.py tests/test_full_bot_test.py
uv run mypy scripts/full_bot_test.py tests/test_full_bot_test.py
```

## Out of scope

- Running the real full test (that is T-0737 / T-0257); phase commands and caps.

## Result

Changed files:
- `scripts/full_bot_test.py` - runner-exception handler now writes `write_skipped_record` instead of
  `write_finished_marker` (status stays `failed` in the summary, no marker so `--resume` retries the phase);
  distinct-findings header now reads `N occurrence(s) in M distinct finding(s), by signature ...` with
  `N = sum(group.count for group in groups)` (same sum as the Count column).
- `tests/test_full_bot_test.py` - `test_runner_error_is_retried_on_resume` (monkeypatched `run_phase`
  raising; asserts no finished marker, phase returned by `phases_to_run(..., resume=True)`, summary shows
  `failed` + runner error), `test_summary_header_occurrences_match_count_column` (occurrences > distinct
  count; asserts Count column sum equals header total), existing header assertion updated.

QA:
- `uv run pytest -q tests/test_full_bot_test.py tests/test_tickets.py` -> 14 passed
- `uv run ruff check scripts/full_bot_test.py tests/test_full_bot_test.py` -> No issues found
- `uv run mypy scripts/full_bot_test.py tests/test_full_bot_test.py` -> No issues found

Skipped: real full bot test / e2e / fuzz / arena (out of scope, CPU in use).

### Anti-vacuity

- Step 1 (reverted handler call to `write_finished_marker`):
  `uv run pytest -q tests/test_full_bot_test.py -k runner_error_is_retried` ->
  `tests/test_full_bot_test.py:340: AssertionError: assert not True` (marker existed);
  restored -> green (14 passed full run).
- Step 2 (reverted header to `len(findings) finding(s)`):
  `uv run pytest -q tests/test_full_bot_test.py -k "occurrences_match_count_column or summary_rendering"` ->
  2 failed: `tests/test_full_bot_test.py:312` and `:395`, `AssertionError: assert '...occurrence(s) in ...' in ...`;
  restored -> green (14 passed full run).

Open questions: none.

### Attempt 2

Ponytail Must fix: `write_skipped_record` now also unlinks `finished.json` (symmetric to
`write_finished_marker`), so a phase whose runner wrote its finished marker and then raised is shown as
`failed`, returns rc 1, and is retried by `--resume` instead of being skipped forever.

Changed files:
- `scripts/full_bot_test.py` - `write_skipped_record` adds `finished_marker_path(phase_path).unlink(missing_ok=True)`.
- `tests/test_full_bot_test.py` - `test_runner_error_after_finished_marker_is_retried_on_resume` (fake
  `run_phase` writes a `finished.json`, then raises; asserts main rc 1, no finished marker, phase returned
  by `phases_to_run(..., resume=True)`, summary row `| api | failed |`).

QA:
- `uv run pytest -q tests/test_full_bot_test.py tests/test_tickets.py` -> 15 passed
- `uv run ruff check scripts/full_bot_test.py tests/test_full_bot_test.py` -> No issues found
- `uv run mypy scripts/full_bot_test.py tests/test_full_bot_test.py` -> No issues found

Anti-vacuity: reverted the `unlink` line ->
`uv run pytest -q tests/test_full_bot_test.py -k after_finished_marker` failed at
`tests/test_full_bot_test.py:383: AssertionError: assert 0 == 1` (stale marker made the phase load as
`done`); restored -> green (15 passed full run).

Nit noted, out of scope: dry-run branch (`scripts/full_bot_test.py:1429-1433`) does not wrap
`run_phase` in the runner-exception handler.
