---
id: T-0495
title: A floating window taller than the free space scrolls inside instead of overflowing the nav bar
status: open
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
