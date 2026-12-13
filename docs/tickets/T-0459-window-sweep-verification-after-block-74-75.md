---
id: T-0459
title: Verification window sweep after the window fixes of blocks 74-75, with a targeted eye review
status: done
owner: orchestrator
scope: docs
created: 2026-12-13
---

## Goal

Confirm on committed code that the 22 open window findings of `docs/audit/2026-12-09/WINDOWS_REVIEW.md` are
gone, that the new automatic checks (banner top slot, stacked windows, clipped buttons) are green on every save,
and that no fix of blocks 74-75 introduced a new overlap. Gate row E becomes a true number.

## Context

- Previous run and its fixes: `docs/tickets/T-0294-window-sweep-rerun-and-visual-review.md` (`## Result`: 534 saves,
  55.9 min, 22 open findings), mapping of findings to fix tickets in `docs/tickets/QUEUE.md` "Block 74 notes"
  (T-0434..T-0442), plus T-0444 (token piles) and T-0456..T-0458 (dock stack, pills, Trade table).
  Deferred visual checks this run must close: T-0435, T-0436, T-0437, T-0438, T-0440, T-0444, T-0456, T-0457, T-0458.
- Sweep: `cd frontend && npm run e2e:windows` (`frontend/e2e/audit/windows.audit.ts`, own servers :8100/:5273,
  `saves/` untouched); automatic checks added by T-0443 (`banner-top-slot`, `stacked`, `no-clipped-button`).
  Sheets: `uv run python scripts/window_sheets.py`.
- New state: the heavy-token key from T-0455 (`|board=heavy-tokens` or the key it chose).
- CPU alone: no pytest batch, fuzz or playtest at the same time.
- Eye review split (user decision 2026-12-13, cheaper than T-0294): Muse Ember (`explore`,
  `opencode-go/muse-ember-1.1-free#high`, ~15 sheets per worker) reads every sheet; ONE Opus worker (`explore`,
  `claude-agent/opus#high`) verifies only (a) every Ember finding, (b) the 22 old items on their keys, (c) every key
  whose automatic check is red, (d) the deferred-check keys above. No random re-read of clean sheets.
- Never touch trailer files (`frontend/trailer/**`, `docs/trailer/**`).

## Steps

1. Keep the previous run for comparison: rename `fuzz_reports/windows/shots/` and `sheets/` with a date suffix
   (git-ignored; nothing deleted).
2. Rebuild the flows index (so T-0447, T-0454, T-0455 saves are in):
   `$env:CUSTODIAN_DUMP_WINDOWS = "fuzz_reports/windows"; uv run pytest -q -n 4 tests/factions;
   uv run python -m tests.window_dump fuzz_reports/windows; Remove-Item Env:CUSTODIAN_DUMP_WINDOWS`.
3. `cd frontend && npm run e2e:windows`; then `uv run python scripts/window_sheets.py`.
4. Eye review as in `## Context`.
5. `+docs/audit/2026-12-13/WINDOWS_VERIFY.md` - run facts (saves, failed loads, duration, automatic check counts
   per check), a table of the 22 old items (gone / still present / not reached, key + shot path), one row per
   deferred check, and new findings with key, shot path and the rendering component `file:line`. One line of fix
   hint at most.
6. `docs/audit/gate_manual.json` key `windows` = `{"date", "report": "docs/audit/2026-12-13/WINDOWS_VERIFY.md",
   "open_findings": <confirmed count>}`; regenerate `uv run python -m src.audit.gate --write`.

## Done when

- Every save photographed (failed loads listed); every old item and deferred check has a status.
- `WINDOWS_VERIFY.md`, `gate_manual.json` and `GATE.md` updated; no change in `src/`, `frontend/src/`, `tests/`,
  `scripts/`.

## QA

```bash
cd frontend
npm run e2e:windows
cd ..
uv run python scripts/window_sheets.py
uv run python -m src.audit.gate --write
uv run pytest -q tests/test_tickets.py tests/test_gate.py
```

## Out of scope

- Fixing any window (the director tickets confirmed findings), the playtest (T-0345), the greedy games (T-0257).

## Result

- Run 2026-12-13 on `e51b85c6`: 537/537 saves loaded, 0 failed loads, 1.1 h; flows index rebuilt first.
- Eye review: 3 Muse Ember workers (34 sheets, 49 rows) + one Opus verifier. Report:
  `docs/audit/2026-12-13/WINDOWS_VERIFY.md`.
- Old items: 14 gone, 7 still present, 1 not reached (N1). Deferred checks: T-0440, T-0444, T-0456 pass;
  T-0435, T-0438 fail; T-0436, T-0437 partial; T-0457, T-0458 not reached.
- 13 confirmed open findings (groups A-K + S1, S2); `gate_manual.json` windows = 13, `GATE.md` regenerated.
- Sweep artifact for the director: flows saves keep quick reaction windows and a fake-clock `opened_at`, so ~25
  flows reaction keys photograph with the pause already released.
