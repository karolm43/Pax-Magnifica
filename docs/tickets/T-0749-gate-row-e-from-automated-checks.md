---
id: T-0749
title: Gate row E is measured by the geometric slot test and the visual approval run, not by a screenshot sweep
status: done
owner: builder
scope: mixed
created: 2026-12-19
---

## Goal

Release gate row E ("Decision windows look right") turns green or red from two automatic runs: the geometric window
slot test (T-0741: nothing overlaps, nothing covers the bar, banner or dock) and the visual approval run (T-0748: every
official window matches its approved shot). The manual screenshot sweep and model eye review (T-0574 / T-0721) are no
longer part of the gate.

## Context

- User decision 2026-12-19 (Polish): "tak" to replacing the screenshot sweep in row E with the geometric test and
  approved baselines. T-0721 was already cancelled by the user (commit `639fa2fe`). Confirmed 2026-12-20: T-0748 is
  finished before the night run, so both sources stay.
- `src/audit/gate.py`: row E is `_manual_row(root, "E", ..., "windows")` (`:509`, function `:460-495`, reads
  `docs/audit/gate_manual.json` key `windows` via `_manual_entry` `:448-457`). After T-0742 only the official column
  decides the state.
- Artefacts: `fuzz_reports/window_slots/summary.json` (T-0741) and `fuzz_reports/visual/summary.json` (T-0748). Read
  their real shapes first (T-0741's bounded edge-clamp set is NOT a failure; T-0748's summary has red error/status
  markers). The gate reads artefacts only; it never starts Playwright (`docs/audit/GATE.md:5`).
- The code and tests can land before T-0748 is committed (use fixture summaries in tests); step 5 needs both real
  summaries.
- Tests: `tests/test_gate.py`.

## Steps

1. `src/audit/gate.py` - new `_windows_auto_row(fuzz_dir)` for row E: reads both summaries; `not run` when either is
   missing; red when the slot test has failures or the visual run has `changed` / `failed` entries or an error status;
   offenders name the slot pair or the window kind; `measured` = the older of the two dates. Drop the `windows` key
   from row E (row F keeps `gate_manual.json` key `playtest`).
2. `docs/audit/gate_manual.json` - remove the `windows` entry.
3. `tests/test_gate.py` - both summaries clean -> green; a changed visual -> red naming the kind; a slot failure -> red
   naming the pair; edge-clamp entries only -> still green; a missing summary -> not run.
4. `docs/tickets/QUEUE.md` - T-0574 row / notes: the window sweep is retired from the gate (user decision 2026-12-19);
   `AGENTS.md` Release gate bullet: row E sources.
5. `uv run python -m src.audit.gate --write`.

## Done when

- `docs/audit/GATE.md` row E shows the two automatic sources; tests of step 3 pass.
- `### Anti-vacuity`: make the row ignore `changed` and the "changed visual" test fails.

## QA

```bash
uv run pytest -q tests/test_gate.py
uv run ruff check src/audit/gate.py tests/test_gate.py
uv run mypy src/audit/gate.py tests/test_gate.py
uv run python -m src.audit.gate --write
uv run pytest -q tests/test_tickets.py
```

## Out of scope

- Running the e2e suites (their own tickets produce the summaries); rows A-D and F logic beyond T-0742.

## Result

Changed files:
- `src/audit/gate.py` - `_windows_auto_row(fuzz_dir)` reads `fuzz_reports/window_slots/summary.json` (T-0741) and
  `fuzz_reports/visual/summary.json` (T-0748); `not run` if either is missing/unreadable; red on slot failures,
  slot `error`, visual `changed` / `failed` entries or `status != "passed"`; offenders name the slot pair/rule or the
  window kind; `measured` is the older of the two dates; `decisionMinEdgeClamp` alone stays green. Row E uses it;
  row F still uses `gate_manual.json` key `playtest`.
- `docs/audit/gate_manual.json` - `windows` entry removed.
- `tests/test_gate.py` - 6 new row E tests (clean green + older date, changed visual red naming kind, failed/error
  status red, slot failure red naming pair, edge-clamp-only green, missing summary not run parametrized) plus the
  manual-row test moved off the retired `windows` key.
- `docs/tickets/QUEUE.md` - step 10 T-0574 row notes the window sweep is retired (user decision 2026-12-19).
- `AGENTS.md` - Release gate bullet names row E sources.
- `docs/audit/GATE.md` - regenerated with `uv run python -m src.audit.gate --write`.

QA (all run this session):
- `uv run pytest -q tests/test_gate.py tests/test_tickets.py` -> 35 passed.
- `uv run ruff check src/audit/gate.py tests/test_gate.py` -> no issues.
- `uv run mypy src/audit/gate.py tests/test_gate.py` -> no issues.
- `uv run python -m src.audit.gate --write` -> wrote GATE.md. Row E:
  `| E Decision windows look right | slots 1 failures, visual 91/91 passed | slots 1 failures, visual 91/91 passed | 0 slot failures, 0 changed or failed windows | fuzz_reports/window_slots/summary.json (T-0741 geometric slot test) + fuzz_reports/visual/summary.json (T-0748 visual approval); existing artefacts only | 2026-12-20 | RED |`
  with offender `slots 1920x1080 /dev/slots?activity=1 turn-actions - covers-hand-dock` (the real T-0741 summary's
  recorded pre-existing failure, QUEUE line 110 - not a gate bug).
- Skipped: e2e suites (out of scope; gate reads existing summaries only).

### Anti-vacuity

- Targeted `test_windows_auto_row_changed_visual_is_red_naming_kind`: temporarily commented out the `for kind in
  raw_changed` offender loop in `gate.py`. Red run: 0 passed, 1 failed at `tests/test_gate.py:533`
  (`assert row.red` -> `AssertionError: assert False`). Restored the loop; test passes in the green run above
  (35 passed).

### Attempt 2

Review fixes:
- `src/audit/gate.py` - row E now turns red with named offenders on missing/non-int visual `total`/`expected`,
  `total != expected`, and missing/invalid ISO `date` on either summary (validated with `datetime.fromisoformat`).
  With either date invalid, `measured` is `None`; `render_markdown` renders an unmeasured date as `unknown`
  instead of falling back to the generation date. `_read_summary` moved up as the single JSON-object reader used by
  row D, row E and `_manual_entry` (no behaviour change). Malformed JSON still yields `not run` (red).
- `tests/test_gate.py` - split failed / in-progress tests; added tests for missing counts, `total != expected`
  with `status: passed` and empty lists, invalid date (red, `measured is None`, rendered `unknown`, not today) and
  malformed JSON file (`not run`).
- `docs/audit/GATE.md` - regenerated; row E stays RED on the real slot failure
  `slots 1920x1080 /dev/slots?activity=1 turn-actions - covers-hand-dock`.

QA: `uv run pytest -q tests/test_gate.py tests/test_tickets.py` -> 40 passed; ruff and mypy clean on
`src/audit/gate.py` + `tests/test_gate.py`.

#### Anti-vacuity

- `test_windows_auto_row_total_not_expected_is_red`: temporarily commented out the `total != expected` check in
  `gate.py`; red run 0 passed, 1 failed at `tests/test_gate.py:585` (`assert row.red` -> `AssertionError: assert
  False`). Restored; 40 passed in the green run above.

### Attempt 3

Ponytail fixes:
- `src/audit/gate.py` - `render_markdown` restores the `generated_on` fallback for live rows with `measured=None`
  (rows A-C show today's date again). Unknown dates are explicit: row E sets `measured="unknown"` when a summary
  date is invalid; `_manual_row` sets `"unknown"` when the manual entry has no date. Row E GREEN also requires
  `visual_expected > 0` (`expected must be positive` offender); `_is_int` is a `TypeGuard[int]`.
- `tests/test_gate.py` - `test_render_live_row_without_date_uses_generation_date`, updated invalid-date test to
  assert `measured == "unknown"` and rendered `unknown`, `test_manual_row_without_date_is_unknown`,
  `test_windows_auto_row_zero_expected_is_red`.
- `docs/audit/GATE.md` - regenerated: rows A-C show 2026-12-20 again, row E stays RED on the real slot failure.

QA: `uv run pytest -q tests/test_gate.py tests/test_tickets.py` -> 43 passed; ruff clean; mypy clean after the
`TypeGuard` annotation.

#### Anti-vacuity

- `test_render_live_row_without_date_uses_generation_date`: temporarily put back the `"unknown"` fallback in
  `render_markdown`; red run 0 passed, 1 failed at `tests/test_gate.py:649` (`assert "| 2026-12-25 | GREEN |" in
  text`). Restored; 3 targeted tests passed (43 in the full run above).
