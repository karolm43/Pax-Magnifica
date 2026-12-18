---
id: T-0709
title: Window contact sheets show only shots from the latest sweep run
status: done
owner: builder
scope: mixed
created: 2026-12-18
---

## Goal

The contact sheets used for the eye review show only screenshots the latest sweep actually took. In T-0574 run 1,
14 review rows were based on leftover PNGs, and in run 2 there were 5. Reviewers wasted time and filed false
findings on them.

## Context

- `scripts/window_sheets.py:211-222` (`collect_shots`) globs every `*.json` sidecar under
  `fuzz_reports/windows/shots/<content>/`; `_read_sidecar` `:175-194`; `Shot` `:63-74` has no run id.
- Sidecar writer: `frontend/e2e/audit/windows.audit.ts:1608-1634` (no timestamp or run id); filename `:1578-1579`.
  `catalogue.json` is written in `afterAll` `:1643-1671` with `generated` (end time) `:1655`; it does not list the
  saves of this run.
- Narrowed runs (`AUDIT_ONLY`, `:1231-1238`) are used by fix tickets; a narrowed run must not hide the rest of the
  last full run from the sheets.
- Tests: `tests/test_window_sheets.py` (`:25,31,39`).

## Steps

1. `frontend/e2e/audit/windows.audit.ts` - one run id (ISO start time) per sweep process; write it into every
   sidecar (`run`) and into `catalogue.json` (`run`, plus `only` = the `AUDIT_ONLY` tokens or `[]`), only for a full
   run (`only` empty) update a `last_full_run` field.
2. `scripts/window_sheets.py` - by default keep a shot when its sidecar `run` equals the catalogue's
   `last_full_run` or is newer (narrowed re-shoots after it); drop sidecars without `run` or older, and print how
   many were dropped per content. Flag `--include-stale` restores today's behaviour.
3. `tests/test_window_sheets.py` - cases: stale sidecar dropped; newer narrowed shot kept over the full-run shot of
   the same key; `--include-stale` keeps all; missing catalogue -> today's behaviour with a warning.

## Done when

- `uv run python scripts/window_sheets.py` on today's folder prints the dropped count (the 5 stale PAX 1.0 keys
  once sidecars carry `run`; with no `run` anywhere it warns and keeps everything).
- New tests fail with the filter reverted.

## QA

```bash
uv run pytest -q tests/test_window_sheets.py
uv run ruff check scripts/window_sheets.py tests/test_window_sheets.py
uv run mypy scripts/window_sheets.py tests/test_window_sheets.py
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint e2e/audit/windows.audit.ts
```

## Out of scope

- Re-running the full sweep.
- Window checks themselves.
- Deleting files from `fuzz_reports/windows/shots/`.

## Result

Changed files:
- `frontend/e2e/audit/windows.audit.ts` - `RUN_ID` (ISO start time per process) written as `run`
  into every sidecar; `catalogue.json` now carries `run`, `only` and `last_full_run` (full runs set
  it to `RUN_ID`, narrowed runs preserve the previous catalogue's `last_full_run`).
- `scripts/window_sheets.py` - sidecar `run` read into `Shot`; `_rank` prefers the newer run;
  `collect_shots` keeps only shots with `run >= last_full_run` by default, drops sidecars without
  `run` or older, prints dropped counts per content, warns and keeps everything when the catalogue
  is missing/unreadable/has no `last_full_run` or when no sidecar has a `run`; `--include-stale`
  restores the old unfiltered behaviour.
- `tests/test_window_sheets.py` - added cases for stale drop, newer narrowed shot over full-run
  shot of the same key, `--include-stale`, missing catalogue warning (keep all), and no-run-anywhere
  warning (keep all).

QA (all run in this session):
- `uv run pytest -q tests/test_window_sheets.py` - 8 passed.
- `uv run ruff check scripts/window_sheets.py tests/test_window_sheets.py` - no issues.
- `uv run mypy scripts/window_sheets.py tests/test_window_sheets.py` - no issues.
- `cd frontend && npx tsc --noEmit -p tsconfig.app.json` - no errors.
- `cd frontend && npx eslint e2e/audit/windows.audit.ts` - no issues.
- `uv run python scripts/window_sheets.py --help` - shows `--include-stale`.
- Dry check on today's folder (no committed sheets overwritten; output in temp):
  `uv run python scripts/window_sheets.py --out C:/Users/Karol/AppData/Local/Temp/opencode/t0709 --only phase=strategy`
  printed `dropped 0 stale sidecar(s)`, `warning: no sidecar carries a run id - keeping every shot`
  (stderr), rendered 1 sheet in temp.

Skipped checks: none. Full sweep not re-run (out of scope); committed sheets/shots untouched.

### Anti-vacuity

Temporarily disabled the filter in `scripts/window_sheets.py` (early `return by_key` + old `_rank`
tuple), ran `uv run pytest -q tests/test_window_sheets.py`: 3 passed, 5 failed -
- `test_stale_sidecar_dropped` (`tests/test_window_sheets.py:82`) `assert {'fresh-key', 'stale-key'} == {'fresh-key'}`
- `test_newer_narrowed_shot_kept_over_full_run_shot_of_same_key` (`tests/test_window_sheets.py:98`) `assert 'full__2560.json' == 'narrowed__2560.json'`
- `test_include_stale_keeps_all` (`tests/test_window_sheets.py:112`) default call kept `stale-key`/`norun-key`
- `test_missing_catalogue_warns_and_keeps_all` (`tests/test_window_sheets.py:129`) `assert 'dropped 0 stale sidecar(s)' in ''`
- `test_no_run_anywhere_warns_and_keeps_everything` (`tests/test_window_sheets.py:145`) `assert 'dropped 0 stale sidecar(s)' in ''`

Restored the change: `uv run pytest -q tests/test_window_sheets.py` - 8 passed.

Open questions: none.
