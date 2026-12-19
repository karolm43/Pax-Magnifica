---
id: T-0761
title: Window contact sheets show only shots from saves that loaded
status: done
owner: builder
scope: backend
created: 2026-12-19
---

## Goal

The window contact sheets never show a leftover screenshot from a save that failed to load in the current
sweep, so a reviewer does not judge stale pictures as current.

## Context

- Backlog 2026-12-18 (T-0574 run 1: 14 stale Ember rows).
- `scripts/window_sheets.py:277-308` `collect_shots` reads every `*.json` sidecar under `fuzz_reports/windows/shots`
  (`:46`, `:291`); `_read_sidecar` (`:183-204`) already parses `load_error` into `Shot.load_error` (`:80`,
  `:192`, `:202`) but nothing filters on it. `_filter_stale` (`:251-264`, `:258`) keeps `run >= last_full_run`
  (from `catalogue.json`, `:234-248`).
- The sweep writes per-shot `load_error` in `frontend/e2e/audit/windows.audit.ts:1610-1624`.

## Steps

1. `scripts/window_sheets.py` - drop shots whose `load_error` is set (next to the `run` check at `:258`); print
   how many were dropped.
2. The existing test of the script (`rg -ln "window_sheets" tests`; if none, `+tests/test_window_sheets.py`) - a
   shot with `load_error` set is not on the sheet; a loaded shot still is.

## Done when

- The new test passes; reverting step 1 makes it fail (anti-vacuity).

## QA

```bash
uv run pytest -q tests/test_tickets.py
uv run pytest -q -k window_sheets tests
uv run ruff check scripts/window_sheets.py
uv run mypy scripts/window_sheets.py
```

## Out of scope

- `frontend/e2e/audit/windows.audit.ts`; running a sweep.

## Result

Changed files:

- `scripts/window_sheets.py` - `_filter_stale` drops shots whose `load_error` is set and returns the count;
  `_report_dropped` prints `dropped N load-error sidecar(s)`; module docstring updated.
- `tests/test_window_sheets.py` - `_write_sidecar` accepts `load_error`; new
  `test_load_error_sidecar_dropped_while_loaded_shot_kept`.

QA:

- `uv run pytest -q tests/test_tickets.py` - 6 passed.
- `uv run pytest -q -k window_sheets tests` - 9 passed.
- `uv run ruff check scripts/window_sheets.py tests/test_window_sheets.py` - clean.
- `uv run mypy scripts/window_sheets.py` - clean.

Skipped: e2e `e2e:windows` (out of scope per ticket), full suite, fuzz/arena (not requested).

### Anti-vacuity

- Disabled the `load_error` check in `_filter_stale`, ran `uv run pytest -q tests/test_window_sheets.py -k load_error`:
  failed at `tests/test_window_sheets.py:120` (`assert set(by_key) == {"fresh-key"}` - got
  `{'broken-key', 'fresh-key'}`, and output said `dropped 0 load-error sidecar(s)`).
- Restored the check; `uv run pytest -q tests/test_window_sheets.py` - 9 passed.

Open questions: none.

### Attempt 2

- `scripts/window_sheets.py` - load-error shots dropped in `collect_shots` right after grouping, before
  every branch (`--include-stale`, no-run-anywhere, missing/unreadable catalogue); `_filter_stale` is
  stale-only again; `_report_dropped` takes a required `unloaded` count and every path passes the real one;
  module docstring, `collect_shots` docstring and `--include-stale` help now say it skips only the run filter.
- `tests/test_window_sheets.py` - `_write_sidecar` can write explicit `load_error` (null / empty string);
  new tests `test_load_error_shot_dropped_when_catalogue_missing`,
  `test_include_stale_still_drops_load_error_shot`, `test_null_and_empty_load_error_treated_as_loaded`.
- QA: `uv run pytest -q tests/test_window_sheets.py tests/test_tickets.py` - 18 passed;
  `uv run ruff check scripts/window_sheets.py tests/test_window_sheets.py` - clean;
  `uv run mypy scripts/window_sheets.py tests/test_window_sheets.py` - clean.
- Anti-vacuity: disabled the load-error filter in `collect_shots` (`loaded_shots = list(shots)`), ran
  `uv run pytest -q tests/test_window_sheets.py -k "load_error or include_stale"` - 3 failed
  (`test_load_error_sidecar_dropped_while_loaded_shot_kept` at `:123`,
  `test_load_error_shot_dropped_when_catalogue_missing` at `:146`,
  `test_include_stale_still_drops_load_error_shot` at `:169`; stdout showed
  `dropped 0 load-error sidecar(s)`). Restored the filter; all 18 passed.
