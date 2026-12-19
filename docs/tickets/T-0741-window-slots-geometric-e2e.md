---
id: T-0741
title: Geometric e2e - window slots never overlap, never cover the bar, banner or dock
status: open
owner: builder
scope: frontend
created: 2026-12-19
---

## Goal

A fast Playwright test locks the slot layout of T-0740 in: it opens `/dev/slots` at the four supported viewports with
and without the banner and the Activity rail and fails, with the names of the two slots, as soon as any change makes
two windows that can coexist overlap or makes a window cover the top bar, the banner slot or the hand dock. No
screenshots are looked at; the check is rectangles only, so layout regressions are caught without a window sweep.

## Context

- User decision 2026-12-19 (Polish): "rozumiem że screeny są ważne, ale robimy je chyba 5 raz" - the layout should be
  enforced by the skeleton, not re-checked by eye. Depends on T-0740 (defaults fixed) and T-0739 (`/dev/slots`).
- Reuse the pure geometry helpers in `frontend/e2e/audit/windowChecks.ts`: `isRectInside` (`:42`),
  `rectsIntersect` (`:52`), `GEOMETRY_EPS_PX` (`:36`), `parseViewportTopPx` (`:67`); they are unit-tested in
  `frontend/e2e/audit/windowChecks.test.ts`.
- Slot ids and allowed overlaps: `WINDOW_SLOTS`, `EXCLUSIVE_SLOT_PAIRS` in
  `frontend/src/shared/layout/windowSlots.ts` (T-0738). Boxes carry `data-window-slot="<id>"` (T-0739).
- Main e2e config: `frontend/playwright.config.ts` (run by `npm run e2e`, own backend :8100 / frontend :5273; leaves
  :8000/:5173 and `saves/` untouched). Existing specs live in `frontend/e2e/*.e2e.ts`.
- Never run together with T-0736 or T-0257 (CPU / e2e ports).

## Steps

1. `+frontend/e2e/window-slots.e2e.ts` - for each viewport 2560x1440, 1920x1080, 1366x768, 1280x720 and each of
   `/dev/slots`, `?banner=1`, `?activity=1`, `?banner=1&activity=1`: collect the rects of every
   `[data-window-slot]` and of the top bar / banner slot / hand dock clearance (read `--map-viewport-top`,
   `--banner-slot-h`, `--hand-dock-clear` from `document.documentElement`); assert (a) every slot box is inside the
   viewport, (b) its top is at or below `--map-viewport-top` + `--banner-slot-h`, (c) its bottom is at or above the
   hand-dock clearance, (d) no two boxes intersect unless the pair is in `EXCLUSIVE_SLOT_PAIRS`; a failure message
   names the viewport, the query and the slot ids. Also assert the page renders one box per `WINDOW_SLOTS` id, so a
   new slot cannot be skipped.
2. Drag check in the same file: drag the `decision` box by its header 200 px, reload, it stays; press Settings >
   Display > "Reset window positions" (or call it through the page), it is back at the default rect.
3. Write `fuzz_reports/window_slots/summary.json` after the run (`{date, viewports, failures: [{viewport, query,
   slots: [a, b] | [a], rule}]}`) - gate row E reads it (T-0749).
4. `docs/UI_DECISIONS.md` section (e) - one line: the slot layout is guarded by `frontend/e2e/window-slots.e2e.ts`.

## Done when

- `npx playwright test window-slots.e2e.ts` is green on the T-0740 layout.
- `### Anti-vacuity`: move one slot's default onto another (temporary CSS edit) and the test fails naming both ids;
  revert, green.
- The test runs in under 2 minutes.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint e2e/window-slots.e2e.ts
npx vitest --run e2e/audit/windowChecks.test.ts
npx playwright test window-slots.e2e.ts
```

## Out of scope

- Changing the release gate row E or `docs/audit/gate_manual.json` in this ticket. User decision 2026-12-19
  (orchestrator session, Polish: "tak, niech zastąpi"): this geometric test REPLACES the screenshot sweep in gate
  row E. The gate change (`src/audit/gate.py` row E source, `gate_manual.json`, `docs/audit/GATE.md` regenerated) is
  T-0749, which reads this ticket's `fuzz_reports/window_slots/summary.json`.
- `frontend/src/**` except reading it; `frontend/e2e/fixtures.ts` (T-0736 owns it); `frontend/e2e/audit/**` helpers
  (read only).
