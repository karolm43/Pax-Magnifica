---
id: T-0437
title: Clipped panels - Harrow extra-die tiles, Space Cannon rows, agenda card text, "Score nothing" button
status: open
owner: designer
scope: frontend
created: 2026-12-12
---

## Goal

Four small windows show everything they contain: the Harrow "Extra die" pick list has no empty dashed tile cut
by the scroll edge; the Space Cannon panel row under "Your Space Cannon" is full height; the agenda card text is
readable to the end (or shows it scrolls); the "Score nothing" button in the status window is fully visible.

## Context

- Findings (`docs/audit/2026-12-09/WINDOWS_REVIEW.md`): N3 (23.4), N4 (25.1), N5 (27.1, text ends at "Against: All
  players except the player who cast"), N6 (32.4).
- Files: `frontend/src/domains/offers/DecisionTiles.tsx:343`;
  `frontend/src/domains/game-shell/components/SpaceCannonStepPanel.tsx:474`;
  `frontend/src/domains/agenda/AgendaCard.tsx:64`;
  `frontend/src/domains/game-shell/components/StatusPhasePanel/StatusPhasePanel.tsx:687` (+ their CSS modules).
- Clipped-text guard in the sweep: `frontend/e2e/audit/windows.audit.ts:394-418` (`no-clipped-text`).

## Steps

1. `DecisionTiles.tsx` - no placeholder tile when there are no more options; the grid wraps instead of a cut row.
2. `SpaceCannonStepPanel.tsx` - the row keeps its natural height (no fixed height / overflow hidden on the list).
3. `AgendaCard.tsx` - full text: grow the text box or add the same scroll cue as T-0436 step 3.
4. `StatusPhasePanel.tsx` - action row inside the window's padding (sticky footer), never under the bottom edge.
5. One role-based vitest per component where a test file already exists; do not create snapshot tests.

## Done when

- The four states look right at 1280x800 in the dev UI page; vitest green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/offers src/domains/agenda src/domains/game-shell/components
npx vitest --run src/domains/agenda src/domains/game-shell/components/StatusPhasePanel src/domains/offers
```

## Out of scope

- `DecisionColumn.tsx`, `OffersModal.tsx`, `AbilityPrompts.module.css` (T-0435). Backend.
