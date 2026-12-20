---
id: T-0749
title: Gate row E is measured by the geometric slot test and the visual approval run, not by a screenshot sweep
status: open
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
