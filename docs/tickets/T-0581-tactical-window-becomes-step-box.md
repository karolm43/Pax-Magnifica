---
id: T-0581
title: Tactical wizard becomes a small step box - no stepper, title is the current step
status: open
owner: builder
scope: frontend
created: 2026-12-14
---

## Goal

During my tactical action I no longer see a big wizard window with a 5-step list. The trail in the top bar (T-0580)
says where I am; on the map there is one small box for the current step only - e.g. "Movement · NE3c Saudor" with the
existing ship-move controls (unchanged, the user likes them), then "Space cannon" with fire/pass, "Invasion" with the
invasion controls, "Production" with the finish button. Space combat and production keep their own windows; the box
then shows only its one button ("Return to battle", "Finish action"). The step's primary button, "Undo" and "End
action now" stay in the box.

## Context

- User decision 2026-12-14: "throw the whole panel out; just say somewhere that it is Movement now, keep our move, then
  Space cannon etc., combat - no whole panel, just boxes like on other things". Recorded by T-0578.
- `frontend/src/domains/game-shell/components/TacticalActionWindow/TacticalActionWindow.tsx` (167 lines): draggable
  `hud.plate` shell (`:43-49`, `:97-115`), title "Tactical action" (`:126`), progress `n/5 · label` (`:79`, used by
  the FoldTab `:94` and the minimized bar `:130`), min size `340x260` (`:44-49`).
- `TacticalActionPanel.tsx` (364 lines): stepper `<ol aria-label="Tactical action steps">` `:245-260`; step bodies
  `:269-285` (`MovementStepPanel`, `SpaceCannonStepPanel`, inline battle button `:274-282`, `InvasionStepPanel`,
  `ProductionStepBody` `:74-90`); primary button from `tacticalSteps.ts:150-177` wired `:211-228`; Undo `:296-317`;
  "End action now" `:328-341`; activation starter `:160-171`.
- `TacticalActionPanel` is also embedded in the GameStatePanel action picker (`GameStatePanel.tsx:1066-1073`) - it
  loses the stepper there too; that is intended.
- `tacticalSteps.ts` exports stay used by the trail (T-0580): keep `TACTICAL_STEPS`, `stepIndex`, `stepStatus`.
- Space Cannon panel bug T-0575 must land first (its file is `components/SpaceCannonStepPanel.tsx`; the ticket text
  names the old folder).

## Steps

1. `TacticalActionPanel.tsx` - remove the stepper block `:245-260` and anything only it used; keep bodies, primary
   button, Undo, End action now, the activation starter.
2. `TacticalActionWindow.tsx` - header title = current step label + system (`Movement · NE3c Saudor`; before a step
   is known: the system label); the FoldTab and minimized bar show the same string (drop `n/5`); min size
   `300x140`, default height fits the content (no forced empty space).
3. `TacticalActionWindow.module.css` - drop the stepper rules only.
4. Tests: `TacticalActionWindow.test.tsx` - no list named "Tactical action steps"; the window's accessible name stays
   "Tactical action" and its heading text shows the step label; `tacticalSteps.test.ts` stays green.

## Done when

- No stepper list anywhere; the box title follows the step; Undo / End action / primary button still work (tests).

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components/TacticalActionWindow src/domains/game-shell/components/GameStatePanel*
npx vitest --run src/domains/game-shell/components/TacticalActionWindow GameStatePanel
```

## Out of scope

- Movement controls (`domains/movement/**`, `MovementStepPanel.tsx`), step body logic, battle/production/invasion
  windows, the trail (T-0580), styling polish (T-0582).
