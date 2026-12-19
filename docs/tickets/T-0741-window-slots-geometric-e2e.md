---
id: T-0741
title: Geometric e2e - window slots never overlap, never cover the bar, banner or dock
status: done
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

- User decision 2026-12-19 (Polish): "rozumiem ĹĽe screeny sÄ… waĹĽne, ale robimy je chyba 5 raz" - the layout should be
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
  (orchestrator session, Polish: "tak, niech zastÄ…pi"): this geometric test REPLACES the screenshot sweep in gate
  row E. The gate change (`src/audit/gate.py` row E source, `gate_manual.json`, `docs/audit/GATE.md` regenerated) is
  T-0749, which reads this ticket's `fuzz_reports/window_slots/summary.json`.
- `frontend/src/**` except reading it; `frontend/e2e/fixtures.ts` (T-0736 owns it); `frontend/e2e/audit/**` helpers
  (read only).

## Result

Owns: `frontend/e2e/window-slots.e2e.ts`, `frontend/src/utils/keepOnScreen.ts`,
`frontend/src/utils/keepOnScreen.test.ts` (scope extended by the Decision below).

### Decision

2026-12-19 (orchestrator answer to the builder's question): fix the DOMRect bug in this ticket. The drag check
exposed that `frontend/src/utils/keepOnScreen.ts:33` spread a `DOMRect` (`{ ...rect }`): Chromium's
`getBoundingClientRect()` returns prototype getters, the spread keeps none of them, `layoutRect` becomes `NaN`
and `clampDragDelta` returns `NaN` (drag call `overlays.tsx:187`, mount `refit` `overlays.tsx:211`,
`StrategyCardTable.tsx:75,102` uses the same helper). Scope extended to `frontend/src/utils/keepOnScreen.ts`
plus its unit test: read `left/top/right/bottom/width/height` explicitly; add a vitest with a real `DOMRect`
or prototype getters that fails on the old spread.

Changed files:
- `+frontend/e2e/window-slots.e2e.ts` - geometry sweep over 4 viewports x 4 `/dev/slots` queries:
  reads `WINDOW_SLOTS`, `EXCLUSIVE_SLOT_PAIRS`, `DECISION_MAY_COVER` from
  `frontend/src/shared/layout/windowSlots.ts`; uses `isRectInside`, `rectsIntersect`, `GEOMETRY_EPS_PX`,
  `parseViewportTopPx` from `frontend/e2e/audit/windowChecks.ts`; measures in layout px (UI scale divided out)
  with CSS-variable probes; asserts one box per `WINDOW_SLOTS` id, inside viewport, top at or below
  `max(--map-viewport-top, --banner-slot-h)`, bottom at or above the hand-dock clearance, and no intersection
  except `EXCLUSIVE_SLOT_PAIRS` + `decision` over `DECISION_MAY_COVER`; writes
  `fuzz_reports/window_slots/summary.json` (`{date, viewports, failures: [{viewport, query, slots, rule}]}`);
  failure message names viewport, query and slot ids. Same file: drag `decision` by header 200 px at 1920x1080,
  reload keeps it, then `resetAllWindowPositions()` called through the page (settings reset path) returns it to
  the default rect.
- `frontend/src/utils/keepOnScreen.ts` - `clampDragDelta` reads `left/top/right/bottom` explicitly instead of
  spreading the `DOMRect`; no other production `{ ...rect }` / `...getBoundingClientRect()` spreads found by grep
  in `frontend/src` (test-only spreads of plain mock rects remain in `src/hooks/useDecisionZone.test.tsx:16`,
  `src/domains/tutorial/TutorialTour.test.tsx:48`, `src/domains/tutorial/MilestoneTips.test.tsx:84`,
  `src/domains/strategy/PromptDock.test.tsx:244` - not live DOMRects, not changed).
- `+frontend/src/utils/keepOnScreen.test.ts` - 4 tests: real `new DOMRect(...)` finite/correct drag, prototype
  getter object, huge-drag viewport clamp finite/correct, and `layoutDragDelta` through the UI scale; the old
  spread fails 3 of them with `{ dx: NaN, dy: NaN }`.
- `docs/tickets/T-0741-window-slots-geometric-e2e.md` - Decision + Result.
- `fuzz_reports/window_slots/summary.json` (git-ignored, produced by the green sweep) - 4 viewports,
  `failures: []`.

QA (run in `frontend/` unless noted):
- `npx tsc --noEmit -p tsconfig.app.json` - No errors found.
- `npx tsc --noEmit -p tsconfig.node.json` - only the two pre-existing `e2e/audit/shell.audit.ts:611,702` errors.
- `npx eslint src/utils/keepOnScreen.ts src/utils/keepOnScreen.test.ts e2e/window-slots.e2e.ts` - No issues found.
- `npx vitest --run src/utils src/ds src/shared/layout` - 12 files, 67 tests passed.
- `npx vitest --run e2e/audit/windowChecks.test.ts` - 1 file, 59 tests passed.
- `npx playwright test window-slots.e2e.ts` - 2 passed (30.7s): geometry sweep green on all 16 combinations and
  the decision drag/reload/reset test green.
- `uv run pytest -q tests/test_tickets.py` (repo root) - 6 passed.

### Anti-vacuity

- Sweep: temporarily edited `frontend/src/styles/windowSlots.css` `[data-window-slot="chat"]` to
  `top: calc(var(--slot-top) + var(--slot-clock-reserve) + 80px); bottom: auto;`; the sweep failed in all 16
  combinations naming the pair, e.g.
  `2560x1440 /dev/slots [game-state, chat] overlap: game-state (x=16 y=264 w=290.8 h=480) intersects chat (x=16 y=344 w=300 h=400)`.
  Restored the rule; `git status --short frontend/src` clean; sweep green again (`1 passed (27.0s)`), summary
  `failures: []`.
- Drag fix: temporarily restored the old `{ ...rect }` spread in `keepOnScreen.ts`; `keepOnScreen.test.ts`
  failed 3 tests (`expected { dx: NaN, dy: NaN } to deeply equal { dx: 120, dy: 80 }`,
  `expected { dx: NaN, dy: NaN } to deeply equal { dx: -60, dy: 30 }`, `expected false to be true` on the finite
  huge drag). Restored the explicit fields; 4/4 tests green.

For the user:
- `docs/UI_DECISIONS.md` was not edited (permission denied for agents). The user already applied the T-0740 (e)
  entry (commit e0b6632a); proposed extra line kept here only: "The slot layout is guarded by
  `frontend/e2e/window-slots.e2e.ts`."
- No `package.json` script added (the ticket does not ask for one).

### Attempt 2

Reviewer CHANGES_REQUESTED (SHOULD_FIX + NITs), code changed in `frontend/e2e/window-slots.e2e.ts` only:
- Decision minimum: probes `--slot-decision-min`, `--slot-edge` and `--slot-centre-end` live; asserts the
  decision window width >= `--slot-decision-min - GEOMETRY_EPS_PX` with rule `decision-below-minimum`. The width
  is measured on the floating frame (`[data-floating]`), because the `[data-window-slot="decision"]` marker sits
  inside the modal's 1px border (it is consistently `min - 2` px). The exception is derived from live geometry:
  `availableWidth = --slot-centre-end - --slot-edge`; when that is below the minimum the viewport edge clamp wins
  and the combo is recorded in summary `decisionMinEdgeClamp` and printed as
  `decision-minimum edge-clamp exception used by: ...` (expected two combos: 1280x720 `/dev/slots?activity=1`
  and `?banner=1&activity=1`, where available â‰ 668 < 720 - EPS; not yet measured - see pending below).
  Unresolved probes fail with `unresolved-decision-minimum`.
- Activity rail clearance: probes `--activity-w` live; in `?activity=1` combos every slot's right edge must be
  `<= viewport.width - --activity-w + GEOMETRY_EPS_PX` with rule `covers-activity-rail` (unresolved probe:
  `unresolved-activity-clearance`).
- NIT summary: sweep loop is wrapped in try/catch/finally; `writeSummary` always runs and writes an `error` field
  when the sweep throws, so gate row E cannot read a stale green file. Summary now also carries
  `decisionMinEdgeClamp`. NIT drag test: box located with
  `getByRole("region", { name: "decision", exact: true })`.

QA (static only this attempt, no Playwright/vitest as instructed while the CPU-heavy arena run is active):
- `npx eslint e2e/window-slots.e2e.ts` - No issues found.
- `npx tsc --noEmit -p tsconfig.node.json` - only the two pre-existing `e2e/audit/shell.audit.ts:611,702` errors.

Pending: Playwright (`npx playwright test window-slots.e2e.ts`) and anti-vacuity for both new rules are NOT run yet;
`fuzz_reports/window_slots/summary.json` on disk is still from the Attempt 1 green run. Re-run both after the
orchestrator clears the arena run, and prove `git status --short frontend/src` clean after restoring the temporary
CSS edits.

### Attempt 3

Playwright and both anti-vacuity runs executed after the arena run cleared (CPU free, ports :8100/:5273 free).
QA (in `frontend/`):
- `npx tsc --noEmit -p tsconfig.app.json` - No errors found.
- `npx eslint e2e/window-slots.e2e.ts src/utils/keepOnScreen.ts src/utils/keepOnScreen.test.ts` - No issues found.
- `npx vitest --run src/utils e2e/audit/windowChecks.test.ts` - 3 files, 69 tests passed (windowChecks 59,
  layoutViewport 6, keepOnScreen 4).
- `npx playwright test window-slots.e2e.ts` - 2 passed (28.8s, geometry sweep 21.7s + drag 2.4s). Printed
  `decision-minimum edge-clamp exception used by: 1280x720 /dev/slots?activity=1, 1280x720 /dev/slots?banner=1&activity=1`
  - exactly the two expected combos. `fuzz_reports/window_slots/summary.json` now has `failures: []` and the same
  two `decisionMinEdgeClamp` entries.

Anti-vacuity (each temporary edit in `frontend/src/styles/windowSlots.css`, restored with the edit tool, never git):
- (a) decision minimum: appended `.window-slot-decision [data-floating] { max-width: 500px !important; }`. Sweep
  failed (1 failed, 1 passed): `decision-below-minimum` in all 14 non-edge-clamp combos, e.g.
  `2560x1440 /dev/slots [decision] decision-below-minimum: decision frame width 500 is below --slot-decision-min 720 (available width 1855.1 = --slot-centre-end 1871.1 - --slot-edge 16)`;
  the two 1280x720 activity combos were skipped as edge-clamped, as designed.
- (b) Activity rail: replaced the temp rule with `[data-window-slot="turn-actions"] { right: calc(var(--activity-w, 0px) - 40px); }`.
  Sweep failed (1 failed, 1 passed): `covers-activity-rail` in all 8 `?activity=1` combos, e.g.
  `1920x1080 /dev/slots?activity=1 [turn-actions] covers-activity-rail: turn-actions right 1595.2 exceeds the Activity rail clearance 1555.2 (viewport width 1920 - --activity-w 364.8)`
  (non-activity combos also reported `outside-viewport` for the same push, as expected).
- Restored `windowSlots.css`: `git status --short frontend/src` shows only ` M frontend/src/utils/keepOnScreen.ts`
  and `?? frontend/src/utils/keepOnScreen.test.ts` (same as before), `git diff --stat frontend/src/styles/windowSlots.css`
  empty. Re-ran `npx playwright test window-slots.e2e.ts`: 2 passed (30.4s), summary `failures: []`.

No pending checks; no real layout failures found.

### Attempt 4

Ponytail CHANGES_REQUESTED rework (last allowed round). Scope extended by the orchestrator to
`frontend/e2e/audit/windowChecks.ts` and `frontend/e2e/audit/windowChecks.test.ts`.
- Must 1: `collectSlotFacts` probes `var(--activity-w)` without a fallback; `evaluateSlotFacts` fails
  `unresolved-activity-clearance` when the rail is open and the value is unresolved or not `> 0` (the old `0px`
  fallback never reached the unresolved branch and let a regressed rail pass).
- Must 2: the edge-clamp exception is bounded. The sweep asserts the collected `decisionMinEdgeClamp` set equals
  `EXPECTED_DECISION_MIN_EDGE_CLAMP` exactly (`1280x720 /dev/slots?activity=1`,
  `1280x720 /dev/slots?banner=1&activity=1`); in an edge-clamped combo `evaluateSlotFacts` still fails
  `decision-below-minimum` when `decisionFrameWidth < availableWidth - GEOMETRY_EPS_PX`.
- Should 3: `evaluateSlotFacts` and its types (`SlotBoxFact`, `SlotPageFacts`, `SlotLayoutFailure`,
  `SlotLayoutVerdict`) moved into `windowChecks.ts` next to `evaluateBannerTopSlot`; the spec imports them.
  `windowChecks.test.ts` gains 10 cases covering every rule: missing/duplicate/unknown slot, outside viewport,
  top bar (+ banner limit, EPS edge, unresolved), hand dock (+ EPS edge, unresolved), covers-activity-rail
  (+ EPS edge, closed rail ignored, unresolved/zero width), overlap + allowed pairs, decision-below-minimum
  (+ EPS edge, unresolved), edge clamp incl. threshold and available-width boundaries.
- Nits: (4) `waitForSlotsReady` waits for `> 0` boxes and lets `evaluateSlotFacts` name missing/duplicate;
  (5) `var(--hand-dock-clear)` probe has no `54px` fallback; (7) the drag test uses `slotStorageKey("decision")`;
  (8) `GettersRect` and its test removed from `keepOnScreen.test.ts` (real `DOMRect` cases kept).

QA (in `frontend/`):
- `npx tsc --noEmit -p tsconfig.app.json` - No errors found.
- `npx eslint e2e/window-slots.e2e.ts e2e/audit/windowChecks.ts e2e/audit/windowChecks.test.ts src/utils/keepOnScreen.ts src/utils/keepOnScreen.test.ts` - No issues found.
- `npx vitest --run src/utils e2e/audit/windowChecks.test.ts` - 3 files, 77 tests passed (windowChecks 68,
  layoutViewport 6, keepOnScreen 3).
- `npx playwright test window-slots.e2e.ts` - 2 passed (26.5s baseline; 26.3s final re-run, 19.9s sweep + 2.1s
  drag). Printed `decision-minimum edge-clamp exception used by: 1280x720 /dev/slots?activity=1,
  1280x720 /dev/slots?banner=1&activity=1`; the bounded expected-set assertion passed.
  `fuzz_reports/window_slots/summary.json` has `failures: []` and the same two `decisionMinEdgeClamp` entries.

Anti-vacuity (each temporary edit in `frontend/src/styles/windowSlots.css`, restored with the edit tool, never git):
- Must 1: appended `:root { --activity-w: 0px !important; }` (rail width regressed to 0). Sweep failed (1 failed,
  1 passed) with `unresolved-activity-clearance` in all 8 `?activity=1` combos, e.g.
  `2560x1440 /dev/slots?activity=1 [action] unresolved-activity-clearance: could not resolve a positive --activity-w (0px)`.
- Must 2 (set bound): replaced the temp rule with `:root { --slot-centre-end: 700px; }` so every combo edge-clamps.
  Slot failures were empty, so the bounded-set assertion failed:
  `decision-minimum edge-clamp exception combos drifted from the expected set (got: <all 16 combos>)`.
- Must 2 (edge-clamped available width): replaced with `.window-slot-decision [data-floating] { max-width: 500px !important; }`.
  Sweep failed in all 16 combos with `decision-below-minimum`, including the two formerly exempt edge-clamp combos:
  `1280x720 /dev/slots?activity=1 [decision] decision-below-minimum: decision frame width 500 is below the available width 668.2 (--slot-centre-end 684.2 - --slot-edge 16) under the viewport edge clamp (--slot-decision-min 720)`.
- Restored `windowSlots.css`: `git status --short frontend/src` shows only ` M frontend/src/utils/keepOnScreen.ts`
  and `?? frontend/src/utils/keepOnScreen.test.ts` (unchanged from before),
  `git diff --stat -- frontend/src/styles/windowSlots.css` empty. Final `npx playwright test window-slots.e2e.ts`:
  2 passed (26.3s), summary `failures: []`.

### Attempt 5

Code Review SHOULD_FIX (T-0741 round 3): edge-clamp drift was only an `expect` after the sweep, while `writeSummary`
runs in `finally` before it, so a drifted run wrote `failures: []` into `summary.json` (gate row E reads a false
green). Fixed:
- `frontend/e2e/audit/windowChecks.ts`: new exported `EXPECTED_DECISION_MIN_EDGE_CLAMP` (the two 1280x720 activity
  combos) and pure `evaluateDecisionEdgeClampDrift(actual, expected?)` returning `{ ok, drifted }` - one entry per
  drifted combo (kind `unexpected`/`missing`, viewport and query split out, detail naming the combo).
- `frontend/e2e/window-slots.e2e.ts`: after the viewport/query loops, still inside the `try` and before `finally`
  writes the summary, each drift entry is pushed to `failures` with rule `decision-edge-clamp-drift`, slots
  `["decision"]`, so `summary.json` records it and the run fails; the original set `expect` stays as belt-and-braces
  (uses the imported expected list). Optional NIT: drag header located by
  `decision.getByTitle("Drag to move Â· double-click resets position")` instead of `locator("header").first()`
  (the title is already on the `/dev/slots` placeholder header, no `frontend/src` change).
- `frontend/e2e/audit/windowChecks.test.ts`: 3 cases for `evaluateDecisionEdgeClampDrift` - exact expected match
  (order-independent) + expected constant value, unexpected combo split into viewport/query, missing combo plus
  both kinds at once and empty-set default drift.

QA (in `frontend/`; Playwright intentionally NOT run - T-0748 owns the e2e lane right now):
- `npx tsc --noEmit -p tsconfig.app.json` - No errors found.
- `npx eslint e2e/window-slots.e2e.ts e2e/audit/windowChecks.ts e2e/audit/windowChecks.test.ts` - No issues found.
- `npx vitest --run e2e/audit/windowChecks.test.ts src/utils` - 3 files, 80 tests passed (windowChecks 71,
  layoutViewport 6, keepOnScreen 3).

Playwright (run after T-0748 freed the e2e lane; inside `frontend/`):
- `npx playwright test window-slots.e2e.ts` - 2 passed (33.6s; sweep 24.6s, drag 3.0s with the `getByTitle`
  header lookup). Printed
  `decision-minimum edge-clamp exception used by: 1280x720 /dev/slots?activity=1, 1280x720 /dev/slots?banner=1&activity=1`.
- Anti-vacuity: appended `:root { --slot-centre-end: 700px; }` to `frontend/src/styles/windowSlots.css` (all 16
  combos edge-clamp). Sweep failed (1 failed, 1 passed) with one `decision-edge-clamp-drift` failure per drifted
  combo naming the combo, e.g.
  `2560x1440 /dev/slots [decision] decision-edge-clamp-drift: 2560x1440 /dev/slots used the decision-minimum viewport edge-clamp exception but is not in the expected set (1280x720 /dev/slots?activity=1, 1280x720 /dev/slots?banner=1&activity=1)`;
  `fuzz_reports/window_slots/summary.json` from that run contains all 16 drift entries with slots `["decision"]`
  (the finally-block bug is fixed - gate row E would see the failure).
- Restored `windowSlots.css` with the edit tool: `git status --short frontend/src` shows only the pre-existing
  `M frontend/src/domains/setup/HomeSetupPanel.module.css` (other ticket), `M frontend/src/utils/keepOnScreen.ts`,
  `?? frontend/src/utils/keepOnScreen.test.ts`; `git diff --stat -- frontend/src/styles/windowSlots.css` empty.
- Final `npx playwright test window-slots.e2e.ts` after restore: 2 passed (30.5s, sweep 21.5s, drag 3.5s);
  `fuzz_reports/window_slots/summary.json` is the fresh green file (`failures: []`, same two
  `decisionMinEdgeClamp` entries).

No pending checks; no real layout failures found.
