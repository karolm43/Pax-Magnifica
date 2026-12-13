---
id: T-0493
title: "Your cards" chip and the dice roll toast stop covering the turn panel and the hand
status: done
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

## Progress

- Done: steps 1-3 and QA (see Result). Step 4 (visual) deferred by the orchestrator.

## Result

Files:
- `frontend/src/domains/game-shell/components/FloatingMapToolbar/FloatingMapToolbar.module.css` - `.hand`/`.handPanel`
  share `--hand-chip-bottom: max(16px, calc(100vh - var(--hud-action-top, 100vh) + 12px))`: the chip stands 12 px
  above the turn panel's published top edge (TurnControls `useHudMetric(actionDrag.el, "--hud-action-top")`), and
  falls back to the corner when the panel is moved/folded (slot released). The hand panel opens at
  `chip-bottom + 54px`, height `min(520px, max(240px, 100vh - top bar - chip-bottom - 80px))`.
  No TSX change was needed (`rightOffset` stays the shell's prop).
- `frontend/src/domains/dice/TableRoll.module.css` - toast `bottom: calc(var(--hand-dock-clear, 84px) + 12px)`;
  layer unchanged (`--z-table-roll`). `TableRollWatcher.tsx` untouched.
- `+FloatingMapToolbar/FloatingMapToolbar.test.tsx` - chip found by role renders at the shell's `rightOffset`
  with the counts; CSS contract: chip bottom derives from `--hud-action-top`, hand panel from the chip.
- `+frontend/src/domains/dice/TableRoll.layout.test.ts` - toast bottom derives from `--hand-dock-clear`, layer
  from `zIndexVariables.css`.

QA (in `frontend/`): `tsc --noEmit -p tsconfig.app.json` - no errors; `eslint` on both folders - no issues;
`vitest --run FloatingMapToolbar dice` - 4 files, 10 tests passed.

Anti-vacuity: with the old values put back (`.hand { bottom: 16px }`, `.toast { bottom: 96px }`) the run gave
2 failed / 8 passed (one test in each new file); restored, 10/10 green.

Skipped: step 4 visual check at 1366x768 / 1920x1080 - deferred by the orchestrator to the narrowed sweep after
T-0500 (no Playwright run). Backend QA - frontend-only change.

For the orchestrator:
- `--hud-action-top` is measured while `.actionZone` plays `zoneRise` (`translateY(18px)` at start,
  `TurnControls.module.css:362`), and `useHudMetric` re-measures only on resize, so the published top can be up to
  ~18 px too low until the panel next changes size; the 12 px gap may then leave a ~6 px overlap. Fix belongs in
  `hooks/useHudMetric.ts` (re-schedule on `animationend`) or TurnControls - outside this ticket's scope. The same
  lag affects `AbilityPrompts.module.css:23`.
- The toast stays centred on the window (`left: 50%`); at 1366 its right edge can reach the strategy-card slot
  (`TurnControls .cardZone`, right 306px) when the dock is tall. Not in PT-06; check in the sweep.
