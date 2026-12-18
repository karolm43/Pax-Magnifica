---
id: T-0704
title: Window and shell sweeps shoot 2560x1440 (the user's screen) and contact sheets prefer it
status: in-progress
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
5. Run one smoke: `npx playwright test -c e2e/playwright.audit.config.ts e2e/audit/shell.audit.ts` (or the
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
npx playwright test -c e2e/playwright.audit.config.ts e2e/audit/shell.audit.ts
cd ..
uv run ruff check scripts/window_sheets.py
uv run pytest -q tests/test_tickets.py
```

## Out of scope

- Running the full window sweep (T-0574).
- Any `frontend/src/**` change.
