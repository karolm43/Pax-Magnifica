---
id: T-0761
title: Window contact sheets show only shots from saves that loaded
status: open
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
