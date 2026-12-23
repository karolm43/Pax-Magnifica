---
id: T-0879
title: Fly sends the ships it names - picked units are never lost, a drop goes straight into the flight plan
status: open
owner: builder
scope: mixed
created: 2026-12-23
---

## Goal

The player drags ships onto the active system, from one system or several, presses "Fly" once and they fly. Today the press
throws the picked ships away, the button under the pointer turns into "No movement - next step" and takes the click, and
the whole action ends without a move. No picked unit may ever disappear without the player removing it.

## Context

User decisions 86-87 in `docs/plans/ui-refactor.md`. Broken in the user's real game on 2026-12-23. Rules: `docs/rules/R32.md` (32.4: ships
are declared, then fly together). No rule changes here.

Reproduced by the director in the running game (2560x1440, copy of the user's save, plain drag and Ctrl + drag alike):

| Steps | Result today |
|---|---|
| drop a carrier, press "Fly 1 ship from 1 system" | no `/tactical/move-batch`; `POST /bot/tactical/step/next`; the action is over |
| drop a carrier, press "Add to flight plan" in the right panel | the pick is gone, nothing was added |
| drop from 201, then drop from 212 | the footer still says 1 ship: the second draft replaced the first |
| drop, press "Add" in the picker on the map, press "Fly" | works |

- **Cause 1 (regression of T-0867).** `frontend/src/domains/movement/MoveUnitPicker.tsx:66-90` closes the draft on a click away, on `pointerup`,
  before `click`. It spares `[data-route-pick], [data-draggable-panel], [role='dialog']`. The old tactical window had `data-draggable-panel`; the docked
  one (`TacticalActionWindow.tsx`, `<div data-docked>`) has not. So every control of that panel is affected: Fly, Add to flight plan, Clear,
  the route choices, the Gravity Drive switch.
- **Cause 2.** One footer button serves every `primary.kind` (`TacticalActionPanel.tsx`, `showPrimary` block), so a press begun on "Fly" ends as a
  click on "next".
- **Cause 3.** `openMoveDraft` and `openMoveDraftWith` (`frontend/src/state/appStore.ts:774-778`) replace an open draft that has picks.
- `useFlightPlan.ts` already flies the open draft too; keep that. The route of a draft arrives later, from `MoveRouteBox` (`useMoveRoute` ->
  `setMoveDraftRoute`), and a leg can be staged only with it (`draftAsLeg`, `useLegEditor.canStage`).
- Drops in the Move Ships step end in `useUnitDrag.ts`, twice: the Ctrl group and the single stack, both through `openMoveDraftWith`.
- One leg per source system: a source that already has a staged leg is reopened by `editStagedLeg`.
- **Surplus request.** After "Undo activation" the client sends another `/tactical/step/next` by itself. Probable cause, from the code:
  `noShipsCanReach` (`TacticalActionPanel.tsx`) trusts an empty `move-range` although it answers for another state (`"active": null`). The answer
  carries `active`; it counts only when that equals the active system.
- Why the tests missed it: `frontend/e2e/tactical-flow.e2e.ts:280-296` picks by clicking and always presses "Add" on the map first.

## Steps

1. `frontend/src/domains/movement/MoveUnitPicker.tsx` - only a click on the board itself, away from a route target, drops the draft. Clicks in the
   tactical panel, the hand, Activity, the top bar or a window do not.
2. `frontend/src/domains/map/components/hooks/useUnitDrag.ts`, `frontend/src/state/appStore.ts`, `frontend/src/domains/movement/useLegEditor.ts` - units dropped on the active
   system go into the flight plan by themselves as soon as their route is known and the leg is legal.
   - A second drop from the same system joins its leg; a drop from another system adds a leg. Fast drops one after another lose nothing.
   - A leg that needs the player (Ion Storm wormhole, too little capacity, a boost that is off, no route) stays open in the editor
     with its reason and blocks "Fly" as today.
   - Opening another source by click stages a complete open draft first; an incomplete one with picks is kept, not thrown away.
   - A staged leg with free cargo space says so in its row, and a click on the row or its system opens it for loading.
3. `frontend/src/domains/game-shell/components/TacticalActionWindow/TacticalActionPanel.tsx` - a press that starts on one primary action never fires another (for example a
   `key` per kind). `noShipsCanReach` checks `active`.
4. Skipping movement, in `tacticalSteps.ts`: when ships can reach the system the button is the quiet `secondary` one, not gold.
   Its text is true: "End action without moving" when nothing else is left to resolve, otherwise "Continue without moving". The server
   says which: a field beside `invasionPossible` in `src/api/web_game.py`, computed by the empty-step rule of `src/core/tactical.py`
   (`advance_skipping_empty`), not by a second copy of it. Update `frontend/e2e/audit/monkey.playtest.ts:56-66`, which knows the old label.
5. Tests: `MoveUnitPicker.test.tsx`, `flightPlan.test.ts`, `useUnitDrag.test.tsx`, `tacticalSteps.test.ts`, `TacticalActionWindow.test.tsx`, `tests/test_web_data.py`, and
   `+frontend/e2e/move-ships.e2e.ts` with real pointer input for the four rows of the table and Undo activation.
6. Texts that describe the flow: `frontend/src/domains/tutorial/{coachHint,tourSteps}.ts`, `frontend/src/domains/tutorial/guides/tacticalAction.ts`, `docs/UI_DECISIONS.md` (a).

## Done when

- Drop and "Fly", plain or with Ctrl: one `move-batch` with exactly the units the button named, and the ships are in the system.
- Drops from two systems, then one "Fly": both groups arrive.
- Every control of the docked panel works with a draft open; a click on empty board still drops an unfinished pick.
- The button for skipping movement is gold only when no ship can reach the system, and its text matches what happens.
- "Undo activation" sends no `/tactical/step/next`.
- The phone layout and the click budget (`frontend/e2e/flowBudget.json`) are not worse.

### Anti-vacuity

Revert steps 1, 2 and 3 one at a time; the new e2e case or unit test must fail each time. List it in `## Result`.

## QA

```bash
uv run pytest -q tests/test_web_data.py tests/test_tactical.py
uv run ruff check src/api/web_game.py src/core/tactical.py tests/test_web_data.py
uv run mypy src/api/web_game.py src/core/tactical.py tests/test_web_data.py
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/movement src/domains/map src/domains/game-shell src/domains/tutorial src/state e2e
npx vitest --run src/domains/movement src/domains/map src/domains/game-shell src/domains/tutorial src/state
npx playwright test e2e/move-ships.e2e.ts e2e/tactical-flow.e2e.ts
```

## Out of scope

- The end of the turn and its texts (T-0881).
- The look of the tactical panel beyond the emphasis of one button.
- Movement rules and `/tactical/move-batch`.
