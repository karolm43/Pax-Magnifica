---
id: T-0495
title: A floating window taller than the free space scrolls inside instead of overflowing the nav bar
status: done
owner: designer
scope: frontend
created: 2026-12-13
---

## Goal

A floating decision window (Politics primary, Imperial, a strategy secondary under a two-row reaction banner) never
grows over the top nav bar or under the banner: its height is bound to the free space between the banner slot / top
bar and the hand dock, it is top-aligned in that space, and its body scrolls with a "more below" cue (C, N11).

## Context

- Findings: `docs/audit/2026-12-13/WINDOWS_VERIFY.md` C and old items 2, N11 (`official/pendingStrategy-agenda_order-0065e5b0__official-mixed-seed2__1366.png`,
  `pax/heldPlay-pendingWindow-STRATEGY_SECONDARY-reactionPause-strategy.action.when-2f883233__pax-agenda-seed67__1366.png`);
  playtest recurrences official-4p 733 (Imperial over nav, no Done), official-6p 816.
- `frontend/src/ds/ds.module.css:118` `.modalInner` (fixed inset 0, `overflow-y: auto`), `:124` `.modalInnerFloating`
  (`overflow: visible` - kills the inner scroll), `:127` `.modalFloating` max-height, `:140` `.modal` max-height.
- `frontend/src/shared/ui/AppModal.tsx:47-51` `bannerClearTop()`, `:243-248` (`paddingTop` + `--ds-modal-top`,
  non-fullscreen). Drag refit: `frontend/src/ds/overlays.tsx:271-287` `useFloatingDrag().refit`.
- Bottom bound: `--hand-dock-clear` (`BottomHandDock/useHandDockClear.ts`). Top bound: max(`--map-viewport-top`,
  `--banner-slot-h`) + gap.
- Helpers: `frontend/src/shared/ui/MoreBelow/` (`useMoreBelow`, `MoreBelowCue`).
- Tests: `frontend/src/shared/ui/AppModal.test.tsx`, `frontend/src/ds/` tests.

## Steps

1. `frontend/src/ds/ds.module.css` - floating modal: `max-height` = free space (top bound to dock clear), the body
   region scrolls (`min-height: 0` chain), header and footer stay visible.
2. `frontend/src/shared/ui/AppModal.tsx` - top alignment uses the same bound; body gets `useMoreBelow` +
   `MoreBelowCue` when it overflows.
3. `AppModal.test.tsx` - a floating window taller than the viewport: its root stays within the bounds (style /
   CSS var asserted) and the cue renders.
4. Visual check with the two C saves above at 1366 and 1920; shot paths in `## Result`.

## Done when

- No floating window reaches above the top bar or under the banner; Done/Confirm always reachable.
- Tests green; `### Anti-vacuity`: the cue test fails with step 2 reverted.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/ds src/shared/ui
npx vitest --run src/ds src/shared/ui src/domains/strategy src/domains/game-shell/components
```

## Out of scope

- Strategy-card table and Decisions column (T-0496); PromptDock position (T-0497); pill tray.

## Progress

- Root cause: `ds.module.css` `:where(.modalFloating)` max-height sat BEFORE `:where(.modal)` (both zero specificity), so `.modal`'s `100dvh - 2*md` won and a centred window overflowed its padded box by half, upward over the nav bar.
- Done: CSS (bound moved after `.modal`, adds `--hand-dock-clear`, top-aligned), `AppModal.tsx` `FloatingBodyCue`, 3 new tests. QA, anti-vacuity and visual check done (see Result).


## Result

Root cause: in `frontend/src/ds/ds.module.css` the floating bound `:where(.modalFloating)` came before
`:where(.modal)`. Both have zero specificity, so `.modal`'s `max-height: calc(100dvh - 2 * md)` won. A centred
window taller than its padded box then overflowed by half its excess upward, over the nav bar (Politics at y 86).

Files:
- `frontend/src/ds/ds.module.css`: `.modalInnerFloating` is top-aligned (`align-items: flex-start`). The
  `.modalFloating` max-height now comes after `.modal` and equals
  `100dvh - --ds-modal-top - --hand-dock-clear - md` (floor 120 px). `.modalBody` already has
  `overflow-y: auto; min-height: 0`, so the header stays and the body scrolls.
- `frontend/src/shared/ui/AppModal.tsx`: `FloatingBodyCue` is a zero-height sticky anchor and the last child
  of the body of every floating, non-fullscreen window. It uses the shared `useMoreBelow` + `MoreBelowCue` and
  re-measures through a ResizeObserver on the body's children. It adds no z-index and no new font size (the
  ds sm button).
- `frontend/src/shared/ui/AppModal.test.tsx`: 3 new tests. (1) Top-aligned, and the bound uses
  `--ds-modal-top` + `--hand-dock-clear`, sits after `.modal` and the body scrolls. (2) A tall floating
  window shows "More below", the cue scrolls the window, and it goes at the end. (3) A window that fits
  shows no cue.

QA (frontend/):
- `npx tsc --noEmit -p tsconfig.app.json`: 1 error, not mine:
  `BottomHandDock/HeldPlayBanner.tsx(7,1) TS6133 'RecentActivity' unused` (parallel builder's in-progress edit).
- `npx eslint src/ds src/shared/ui`: clean.
- `npx vitest --run src/ds src/shared/ui src/domains/strategy src/domains/game-shell/components`: 857 passed,
  15 failed. All 15 are in `shared/ui/StrategyCardPicker/StrategyCardPicker.test.tsx`: `No "useNetworkMe"
  export is defined on the mock`. The cause is the builder's in-progress `DecisionFrame.tsx:14`, which now imports
  `RecentActivity`. Not fixed, as instructed. `AppModal.test.tsx` 14/14 green.

### Anti-vacuity

I disabled the `<FloatingBodyCue />` render (step 2 reverted), then ran `npx vitest --run src/shared/ui/AppModal.test.tsx`:
1 failed / 13 passed. The failure was "a floating window taller than its space shows the 'More below' cue":
`Unable to find an accessible element with the role "button" and name "More below"`. After restoring the
render: 14/14 green.

### Visual check

`AUDIT_ONLY=official-mixed-seed2,pax-agenda-seed67 npx playwright test -c e2e/audit/playwright.audit.config.ts`
(56 passed). This overwrote those keys in `fuzz_reports/windows/shots/`. Copies of the before shots are in the
session scratchpad.
- `fuzz_reports/windows/shots/official/pendingStrategy-agenda_order-0065e5b0__official-mixed-seed2__1366.png`:
  Politics starts below the nav bar (y ~122, was 86) and ends above the hand dock. "More below" shows over the
  scrolled body.
- `fuzz_reports/windows/shots/official/pendingStrategy-agenda_order-0065e5b0__official-mixed-seed2__1920.png`:
  fits whole and "Place the cards" is visible. No cue.
- `fuzz_reports/windows/shots/pax/heldPlay-pendingWindow-STRATEGY_SECONDARY-reactionPause-strategy.action.when-2f883233__pax-agenda-seed67__1366.png`:
  Secondary sits under the two-row banner and above the dock, with "More below" (Don't follow / Follow are
  below the cue).
- `fuzz_reports/windows/shots/pax/heldPlay-pendingWindow-STRATEGY_SECONDARY-reactionPause-strategy.action.when-2f883233__pax-agenda-seed67__1920.png`:
  fits whole, buttons visible.

For the orchestrator:
- Every floating AppModal is now top-aligned rather than vertically centred (the ticket asks for this). Small
  windows ("Action cards drawn"...) now open just under the top bar.
- At 1366 the hand dock now stays unfolded under the window, because the window no longer covers it.
- Not covered: the drag refit in `ds/overlays.tsx:186` `refit` / `clampDragDelta` clamps to the viewport, not to
  the top bar. A window dragged up can still sit over the nav bar. That file is out of scope.
- PromptDock (`StrategyPrompt.module.css` `.topDock`) is not changed (T-0497).
- `npm run build` was not run (no asset or Vite changes; `MoreBelow` is an existing import).