---
id: T-0893
title: Heart of Ixth is used by clicking a die on the 3D table
status: open
owner: builder
scope: frontend
created: 2026-12-23
---

## Goal

The dice lie on the table, the ones that matter glow. The owner of Heart of Ixth clicks one, reads what +1 or -1 would do, and confirms. The others see who the game waits for.

## Context

- Spec: `docs/plans/reaction-windows.md` section 6, points 3 to 6. Backend and the plain decision window: T-0892.
- The table: `frontend/src/domains/dice/` (`useDiceStage`). Every die is a physical d10; no new dice animation (AGENTS.md). Changing a result turns the die to its new face by the way the stage already has, or shows the new number beside it.
- `BattleRelicTools.tsx:229` holds the present Heart buttons in a battle; they are replaced by the same way as everywhere, not kept beside it.
- Combat dice are drawn in the battle scene, other rolls on the table stage: the way of choosing is the same component in both.
- Only dice for which the backend sends an outcome are highlighted and can be clicked. The outcome text comes from the backend.
- "Not now", and in a battle "Don't ask until the end of this combat". The remaining time is shown in network, nothing in solo.
- Keyboard: every meaningful die is a button with a name ("Die 3, Cruiser: 3"). Reduced motion respected. Layers from `zIndexVariables.css`.

## Steps

1. Baseline shots of a gravity rift, The Silver Flame and a space combat with the T-0892 window.
2. Picking on the stage, in `frontend/src/domains/dice/`, with the outcome line and +1 / -1; the same in the battle scene.
3. The waiting line for the other players. The plain window stays only as a way out when the stage cannot be shown.
4. Tests by role; shots of the same states for the user to judge in the running game.

## Done when

- In a rift with four ships only the dice that matter glow; clicking one shows "3 to 4: your Cruiser survives"; confirming changes the die and the ship stays.
- The same clicks work for a combat die, a Space Cannon die and The Silver Flame.
- Another player sees "Waiting for <player>: Heart of Ixth" and cannot click.
- Nothing is asked twice and no old Heart button is left.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/dice src/domains/battle src/domains/offers
npx vitest --run src/domains/dice src/domains/battle src/domains/offers src/styles
npm run build
```

## Out of scope

- Backend changes; the look of dice; other relics.
