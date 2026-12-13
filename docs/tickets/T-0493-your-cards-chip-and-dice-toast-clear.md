---
id: T-0493
title: "Your cards" chip and the dice roll toast stop covering the turn panel and the hand
status: open
owner: designer
scope: frontend
created: 2026-12-13
---

## Goal

The floating "Your cards" chip never covers the turn/phase panel's title or last row (PT-05), and the table-roll
result toast ("rolled 7") never covers the hand cards (PT-06).

## Context

- Findings: `docs/audit/playtest_2026-12-13/REPORT.md` PT-05 (`official-4p/000644.png`, every official-6p frame),
  PT-06 (`official-4p/000807.png`).
- Chip: `frontend/src/domains/game-shell/components/FloatingMapToolbar/FloatingMapToolbar.tsx:101-109`, `:246-253`
  (`style={{right: rightOffset}}`); `FloatingMapToolbar.module.css:56-68` (`.hand` fixed, `bottom: 16px`,
  `z-index: var(--z-floating-toolbar)`). No test in the folder.
- Toast: `frontend/src/domains/dice/TableRollWatcher.tsx:111-116` (portal), `frontend/src/domains/dice/TableRoll.module.css:2-18`
  (`bottom: 96px`, z `--z-table-roll` 3150 above the dock 3050).
- Helpers: `--hand-dock-clear` (`BottomHandDock/useHandDockClear.ts:4,31-32`), `--hud-*` metrics
  (`frontend/src/hooks/useHudMetric.ts`). Layers only from `frontend/src/styles/zIndexVariables.css`.

## Steps

1. `FloatingMapToolbar.tsx` / `.module.css` - the chip stacks below the turn panel (or the panel reserves the chip's
   height) so neither covers the other.
2. `TableRoll.module.css` (and `TableRollWatcher.tsx` only if needed) - toast anchored above the dock:
   `bottom: calc(var(--hand-dock-clear) + gap)`.
3. `+frontend/src/domains/game-shell/components/FloatingMapToolbar/FloatingMapToolbar.test.tsx` - the chip renders
   with the offset the shell passes (a regression guard for the layout contract).
4. Visual check at 1366x768 and 1920x1080 (turn panel + chip; a table roll with a full hand); shot paths in
   `## Result`.

## Done when

- No overlap in the step-4 shots; test of step 3 green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components/FloatingMapToolbar src/domains/dice
npx vitest --run src/domains/game-shell/components/FloatingMapToolbar src/domains/dice
```

## Out of scope

- The hand dock itself (T-0492); the 3D dice stage.
