---
id: T-0704
title: Window and shell sweeps shoot 2560x1440 (the user's screen) and contact sheets prefer it
status: done
owner: builder
scope: frontend
created: 2026-12-18
---

## Goal

The screenshot sweeps that review every decision window also shoot 2560x1440, the screen the user plays on.
The review sheets show the 2560 shot first, so the eye review looks at what the user actually sees.

## Context

- User 2026-12-18: the user plays and watches at 2560x1440 (primary viewport, T-0702).
- Viewport lists:
  - `frontend/e2e/audit/windows.audit.ts:76-80`: `SIZES = [1920x1080, 1366x768, 1280x720]`. Shots are named
    `fuzz_reports/windows/shots/<content>/<shot>__<width>.png|.json` (lines 1576-1577), and the loop calls
    `page.setViewportSize` (line 1586).
  - `frontend/e2e/audit/shell.audit.ts:53-57`: the same 3 sizes.
  - `frontend/e2e/opening.e2e.ts:6`: `[[1280,720],[1366,768],[1920,1080]]`.
  - `frontend/e2e/playwright.audit.config.ts:39,44`: default 1920x1080. Leave it.
- `scripts/window_sheets.py:10,47`: `PREFERRED_WIDTH = 1366`, docstring "pick 1366 -> 1920". It does not
  enumerate viewports.
- T-0703 adds an automatic UI scale (2560x1440 -> 1.33x). The sweep must run with the slider at its default
  100% (a fresh browser profile has no `ti4_settings`). Do not set it explicitly.
- Sweep cost: one more viewport adds ~33% to `npm run e2e:windows` (~1.1 h today). The user accepted this.
- Do not run `npm run e2e:windows` in this ticket. T-0574 runs it.

## Steps

1. `frontend/e2e/audit/windows.audit.ts`: add `{ width: 2560, height: 1440 }` as the **first** entry of
   `SIZES`.
2. `frontend/e2e/audit/shell.audit.ts`: same.
3. `frontend/e2e/opening.e2e.ts`: add `[2560, 1440]`.
4. `scripts/window_sheets.py`: prefer 2560, then fall back to 1366 -> 1920 for older shot sets, and update the
   docstring. Update its test if one exists (`tests/test_window_sheets*.py`).
5. Run one smoke: `npx playwright test -c e2e/audit/playwright.audit.config.ts e2e/audit/shell.audit.ts` (or the
   project's documented single-spec audit command). Confirm a `__2560` shot is produced and the 12 px
   `no-tiny-font` check still passes at 2560.

## Done when

- The window and shell sweeps produce `__2560.png` shots next to the existing three widths.
- `window_sheets.py` picks the 2560 shot when present.
- The shell audit smoke passes.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint e2e/audit/windows.audit.ts e2e/audit/shell.audit.ts e2e/opening.e2e.ts
npx playwright test -c e2e/audit/playwright.audit.config.ts e2e/audit/shell.audit.ts
cd ..
uv run ruff check scripts/window_sheets.py
uv run pytest -q tests/test_tickets.py
```

## Out of scope

- Running the full window sweep (T-0574).
- Any `frontend/src/**` change.

## Result

Done (builder, 2026-12-18). Changed files:

- `frontend/e2e/audit/windows.audit.ts`: `{ width: 2560, height: 1440 }` is now the first `SIZES`
  entry; header comment lists all four sizes.
- `frontend/e2e/audit/shell.audit.ts`: same first `SIZES` entry; header comment updated.
- `frontend/e2e/opening.e2e.ts`: `[2560, 1440]` added to `sizes`.
- `scripts/window_sheets.py`: `PREFERRED_WIDTH = 1366` replaced by
  `WIDTH_ORDER = (2560, 1366, 1920)`; `_rank` ranks by that order (missing image still last,
  then content official -> pax -> flows). Module docstring and the generated `index.md`
  wording updated to "2560 px shots first, then 1366 px, then 1920 px".
- `tests/test_window_sheets.py` (new; none existed): 2560 wins over 1366/1920/1280, fallback
  without 2560 picks 1366 then 1920, a missing screenshot ranks last.

No `frontend/src/**` touched, `fuzz_reports/windows/**` untouched, `npm run e2e:windows` not run.

### QA

- `npx tsc --noEmit -p tsconfig.app.json` (in `frontend/`): exit 0, no output.
- `npx eslint e2e/audit/windows.audit.ts e2e/audit/shell.audit.ts e2e/opening.e2e.ts`: exit 0.
- Shell smoke: the ticket's `-c e2e/audit/playwright.audit.config.ts` path does not exist; the real
  config is `e2e/audit/playwright.audit.config.ts` (per `frontend/package.json` `e2e:shell`), so
  ran `npx playwright test -c e2e/audit/playwright.audit.config.ts shell.audit.ts`:
  **22 passed (15.2 m)**, exit 0. 25 `__2560.png` shots produced under
  `fuzz_reports/shell/shots/` (git-ignored), incl. `menu__2560`, `faction-picker__2560`,
  `codex__2560`. No tiny-font (`no-tiny-font` / `tinyText`) failures in any of the 22 `__2560`
  sidecars at 2560. One recorded finding (findings never fail the run): `centred` on
  `faction-picker__2560` (`dy -52px`, panel 2347x1325) - reported, not fixed: T-0703 is editing
  `frontend/src` live (its UI-scale work; the run also logged a transient Vite pre-transform
  error in `StatusPhasePanel.tsx` from those in-progress edits, tests still passed).
- `uv run ruff check scripts/window_sheets.py`: no issues (also clean with the new test).
- `uv run mypy scripts/window_sheets.py tests/test_window_sheets.py`: no issues.
- `uv run pytest -q tests/test_tickets.py tests/test_window_sheets.py` (re-run after this Result
  was appended): **9 passed**.

### Anti-vacuity

New tests in `tests/test_window_sheets.py`. Temporarily reverted the production change by
editing only `scripts/window_sheets.py` (`WIDTH_ORDER = (1366, 1920, 2560)`), then:

- `uv run pytest -q tests/test_window_sheets.py` -> **1 failed, 2 passed**:
  `test_width_order_prefers_2560_then_1366_then_1920` failed at
  `assert WIDTH_ORDER == (2560, 1366, 1920)` (`assert (1366, 1920, 2560) == (2560, 1366, 1920)`).
- Restored `WIDTH_ORDER = (2560, 1366, 1920)` -> `uv run pytest -q tests/test_window_sheets.py`
  -> **3 passed**.

### Open questions

- None. Note for the orchestrator: the ticket QA config path (`e2e/playwright.audit.config.ts`)
  is stale; the working path is `e2e/audit/playwright.audit.config.ts`.
