---
id: T-0520
title: HUD bottom stack fits at 1280 px - hand, strategy slot, turn panel, chip and toast never overlap
status: open
owner: designer
scope: frontend
created: 2026-12-14
---

## Goal

T-0491..T-0493 cleared most overlaps around the hand dock, but their reviewers measured what is left: at 1280 px with the
tactical dock and two strategy cards the hand still overlaps the slot by about 124 px; the "Your cards" chip still covers
the turn panel by about 6 px because it is measured before the panel finishes rising; a tall turn panel can push the hand
panel above the top of the screen; the dice toast uses a different fallback offset from everything else and can reach the
strategy slot. After this ticket the bottom of the screen reads cleanly at 1280, 1366 and 1920 px.

## Context

- T-0492 nits (`docs/tickets/QUEUE.md` T-0492 row): 1280 px + tactical dock + two cards overlap ~124 px; slot hide keyed on
  the table `aria-label`, also while minimised; tour step rings a hidden slot; `--hand-dock-clear` one frame late; "+N" not
  re-measured on tab switch. Files `TurnControls/{TurnControls.tsx,TurnControls.module.css}`, `BottomHandDock/*`.
- T-0493 nits (`docs/tickets/T-0493-*.md:85-91`): chip ~6 px overlap - `useHudMetric` (`frontend/src/hooks/useHudMetric.ts:64`)
  never re-measures after the 18 px zoneRise (re-measure on `transitionend`/`animationend` or keep an 18 px gap); hand
  panel `max(240px, ...)` (`TurnControls.module.css:362`) can leave the viewport top; toast fallback 84 px vs 54 px
  elsewhere; toast right edge can reach the strategy slot (`frontend/src/domains/dice/{TableRollWatcher.tsx,TableRoll.module.css}`).
- T-0491 nit: Council rule `top: 62px` ignores `--banner-slot-h` (`Notifications/**`).
- Layout rules: `AGENTS.md` "Window layout"; layers only from `frontend/src/styles/zIndexVariables.css`.
- Runs after the designer chain T-0494 -> T-0499 (one designer at a time).

## Steps

1. Fix each item above in its file; one shared bottom-stack variable set (`--hand-dock-clear`, `--hud-*`) instead of
   per-component fallbacks.
2. Slot hide keyed on a state flag, not an `aria-label`; tour step skips a hidden slot.
3. Tests: `cardZoneLayering.test.ts`, `useHudMetric.test.tsx` (re-measure after transition), dice toast offset test.
4. Visual check at 1280x720, 1366x768 and 1920x1080 with the playtest saves (`fuzz_reports/playtest/`), shots listed in
   `## Result`.

## Done when

- No overlap among hand, slot, turn panel, chip, toast at the three widths (shots); tests green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components/TurnControls src/domains/game-shell/components/BottomHandDock src/domains/game-shell/components/FloatingMapToolbar src/domains/dice src/hooks
npx vitest --run src/domains/game-shell/components src/domains/dice src/hooks
```

## Out of scope

- Decision windows, battle, Technology overlay; backend.
