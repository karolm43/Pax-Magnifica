---
id: T-0581
title: Tactical wizard becomes a small step box - no stepper, title is the current step
status: done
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

## Result

Changed files:

- `frontend/src/domains/game-shell/components/TacticalActionWindow/TacticalActionPanel.tsx` - removed the 5-step
  stepper `<ol>`, its `visited` state and stepper-only imports; kept system header, prompt, step bodies, primary
  button, Undo, Minimize, "End action now" and the activation starter.
- `frontend/src/domains/game-shell/components/TacticalActionWindow/TacticalActionWindow.tsx` - header title,
  FoldTab and minimized bar now show `stepTitle(step) · systemLabel` (system label alone before a step is known;
  no `n/5`); header title is an ARIA heading while the aside keeps its accessible name "Tactical action"; resize
  minimum 300x140.
- `frontend/src/domains/game-shell/components/TacticalActionWindow/tacticalSteps.ts` - dropped unused
  `STATUS_LABEL`, added `stepTitle(step)` (MOVEMENT -> "Movement", others TACTICAL_STEPS labels); kept
  `TACTICAL_STEPS`, `stepIndex`, `stepStatuses` for the trail.
- `frontend/src/domains/game-shell/components/TacticalActionWindow/TacticalActionWindow.module.css` - dropped the
  stepper rules; default height auto (mobile max-height instead of fixed 52vh) so the box fits its content.
- `frontend/src/domains/game-shell/components/TacticalActionWindow/TacticalActionWindow.test.tsx` - renders the
  real panel (heavy leaves mocked); asserts no "Tactical action steps" list, title follows step / system fallback,
  StrictMode-safe heading, folded tab text without `1/5`, Undo / primary / End action now wired, spectator hidden.

`GameStatePanel.tsx` was not touched; its embed loses the stepper via the shared `TacticalActionPanel`.

### QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
# TypeScript: No errors found

npx eslint src/domains/game-shell/components/TacticalActionWindow src/domains/game-shell/components/GameStatePanel.tsx src/domains/game-shell/components/GameStatePanel.test.tsx src/domains/game-shell/components/GameStatePanel.eventChip.test.tsx
# ESLint: No issues found

npx vitest --run src/domains/game-shell/components/TacticalActionWindow src/domains/game-shell/components/GameStatePanel src/domains/game-shell/components/TacticalTrail
# PASS (45) FAIL (0)
```

Skipped: e2e (designer holds :8100/:5273), `npm run build` (no imports/assets/Vite change).

### Anti-vacuity

1. Title change reverted (header span rendered literal "Tactical action" instead of `{title}`):
   `TacticalActionWindow.test.tsx:109` and `:118` failed with `Unable to find role "heading", name "Movement · 101"` /
   `"Space Cannon · 101"` (`Tests 2 failed | 4 passed`). Restored -> green.
2. Stepper removal reverted (temporary `<ol aria-label="Tactical action steps" />` before the prompt):
   `TacticalActionWindow.test.tsx:107` failed on `queryByRole("list", { name: "Tactical action steps" })`
   (`Tests 1 failed | 5 passed`). Removed -> green.

Open questions: none.

### Attempt 2

Review fixes:

- `TacticalActionWindow.tsx` - minimized bar no longer repeats the title: one heading span
  (`.windowTitle`, `flex: 1 1 auto; min-width: 0; overflow: hidden; white-space: nowrap;
  text-overflow: ellipsis`) plus the "Open" button. `minH` for `useResizablePanel` is measured from
  the rendered header, body paddings/panel gap and footer (`data-tactical-head` / `-body` / `-foot`,
  ResizeObserver on header+footer; fallback 140 before mount), so the footer incl. a wrapped lock
  callout always fits.
- `TacticalActionPanel.tsx` - dropped the duplicate SPACE_COMBAT "Open the battle window" button
  and the PRODUCTION `ProductionStepBody` button (the footer primary "Return to battle" / "Finish
  action" is the step's one button); dropped the repeated system name / tile id header row (panel
  header keeps HelpPopover + planets, `aria-label` with the system label).
- `tacticalSteps.ts` - single label source: `TACTICAL_STEPS` MOVEMENT label is "Movement",
  `stepTitle(step)` derives from it (no `STEP_TITLE` map).
- `TacticalTrail/trailSteps.ts` - uses `stepTitle` from `tacticalSteps` (`labelOf`), keeps its own
  Movement sub-step names ("Move ships", "Space cannon offense").
- CSS - replaced `.miniStep` with `.windowTitle`; removed now-unused `.systemName`, `.tileId`,
  `.stepBody`.
- Tests - added minimized-bar test (one title by text + heading role, "Open" button), SPACE_COMBAT
  single-button test, PRODUCTION single-button test, and no repeated tile id in the panel header.

#### QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
# TypeScript: No errors found
npx eslint src/domains/game-shell/components/TacticalActionWindow src/domains/game-shell/components/TacticalTrail
# ESLint: No issues found
npx vitest --run src/domains/game-shell/components/TacticalActionWindow src/domains/game-shell/components/GameStatePanel src/domains/game-shell/components/TacticalTrail
# PASS (48) FAIL (0)
```

Skipped: e2e (designer holds :8100/:5273), build (no imports/assets/Vite change).

#### Anti-vacuity

- Added a temporary duplicate `<span>{title}</span>` in the minimized header + temporary combat
  "Open the battle window" and production "Return to production" body buttons:
  `TacticalActionWindow.test.tsx:127` (minimized `getAllByText`), `:143` (combat
  `queryByRole`), `:153` (production `queryByRole`) failed (`Tests 3 failed | 6 passed`).
  Removed -> `PASS (48) FAIL (0)`.
- Shared label source is a refactor with unchanged trail/window labels; `TacticalTrail` and
  `tacticalSteps` suites stay green.
