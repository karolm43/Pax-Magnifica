---
id: T-0879
title: Fly sends the ships it names - picked units are never lost, a drop goes straight into the flight plan
status: done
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

## Result

Steps 1-6 are done. An open pick with units is never replaced: when another leg opens, a complete one is staged and an unfinished one
waits (`waitingDrafts` in `appStore.ts`) and comes back when the open leg closes. Units whose leg is not ready count in the "Fly" button, which
stays disabled with the reason, so the skip button cannot take their place.

Files:

- Backend: `src/core/tactical.py` (`skipping_movement_ends_action`, a dry run of `advance_skipping_empty`), `src/api/web_game.py`
  (`skippingMovementEndsAction`), `tests/test_web_data.py`.
- Movement: `MoveUnitPicker.tsx`, `MoveRouteBox.tsx`, `useFlightPlan.ts`, `useLegEditor.ts`, `flightPlan.ts`, `routeTypes.ts`, `FlightPlanList.tsx` + css,
  `appStore.ts`, `useUnitDrag.ts` (comments only, the drops go through the store).
- Tactical panel: `TacticalActionPanel.tsx`, `tacticalSteps.ts`.
- Tests: the files named in step 5, new `frontend/e2e/move-ships.e2e.ts`, new `frontend/src/domains/movement/MoveRouteBox.test.tsx`.
- Texts: `coachHint.ts`, `tourSteps.ts`, `guides/tacticalAction.ts`, `docs/UI_DECISIONS.md` (a), `monkey.playtest.ts`.
- Not in the ticket's list: `frontend/src/entities/data/types.ts` (type of the new field), `MovementStepPanel.tsx` (one comment).

Behaviour to know in review:

- Too little capacity, cargo without a ship and ships that cannot reach now block a leg in the client. Before, capacity was refused only by the server
  and ships out of reach were silently taken off the pick.
- The dry run sees the viewer's projected state, so the label never reveals a hidden reaction. If one holds the action, the button can say
  "End action without moving" while a reaction window still opens.

### QA

| Command | Outcome |
|---|---|
| `uv run pytest -q tests/test_web_data.py tests/test_tactical.py` | 95 passed |
| `uv run ruff check` (3 files) | no issues |
| `uv run mypy` (3 files) | no issues |
| `npx tsc --noEmit -p tsconfig.app.json` | no errors |
| `npx eslint` (ticket folders + e2e) | exit 0 |
| `npx vitest --run` (5 folders) | 193 files, 1495 passed |
| `npx playwright test e2e/move-ships.e2e.ts e2e/tactical-flow.e2e.ts` | 7 passed, `flowBudget.json` unchanged |

### Anti-vacuity

Each change was undone by editing, run, and put back; the green run is the QA table above.

| Undone | Failing tests |
|---|---|
| Step 1 (click away spares only the old frame) | `MoveUnitPicker.test.tsx` "a click on the tactical panel / hand keeps the pick": `expected [] to have a length of 1`; e2e "the controls of the docked panel...": "Fly 1 ship from 1 system" not found |
| Step 2 (`openMoveDraftWith` replaces the draft) | 7 cases of `MoveRouteBox.test.tsx`, e.g. `expected [ [ '212', 2 ] ] to deeply equal [ [ '201', 1 ], [ '212', 2 ] ]`; `useUnitDrag.test.tsx` "drops from two systems..."; e2e "drops from two systems fly together": "Fly 4 ships from 2 systems" not found |
| Step 3 (`key` and `active` check) | `TacticalActionWindow.test.tsx`: `expected "spy" to not be called at all, but actually been called 1 times`, `expect(element).not.toBeInTheDocument()`; e2e "Undo activation...": `/bot/tactical/step/next` was sent |
| Step 4 (server field, emphasis) | `test_web_data_says_whether_skipping_movement_ends_the_action[False]`: `assert False is not False`; `tacticalSteps.test.ts` "gold only when...": `expected undefined to be 'secondary'` |

### Skipped checks

- The phone layout was not opened in a browser; it uses the same components and its frame keeps `data-draggable-panel`.
- `monkey.playtest.ts` was only linted, not run (long audit run, not in the QA list).

### Open questions

None. The running backend needs a restart to send the new field; until then the button says "Continue without moving".

### Attempt 2

Must fix:

1. `movement_route._ships` passes `state` and `player_id`, so the preview counts the `capacity.bonus` hook like `move_fleet`.
2. "Fly" takes the sent legs out of the plan at once (`flyingLegs` in `appStore.ts`: `launchLegs`, `landLegs`, `settleFlight`). Drops made during
   the request start anew and stay for the next Fly. When the request ends they ask for their route again on the new board, which trims units
   that have just flown. A refused leg returns, together with later drops from its system. The open leg closes only if it was the one sent.
3. `neededBoosts` takes the first combination with every boost switched on, else names the first one. Problems, conflicts, the plan row and the
   request all call it with the same switches. New: a staged leg whose boost was switched off again also blocks "Fly" with its reason.

Should fix:

4. `setAside` keeps the draft's own `auto` flag.
5. `MoveRouteBox` takes a route only when the query is idle, not a placeholder and not failed.
6. `skipping_movement_ends_action`: `tactical_moved`, an open window and a pause are tested through web-data (False, state unchanged, still builds).
   For the pause case the test stubs `reaction_pause.sync`, because the bare test board has no window that could hold a pause.
7. Undo, next step (by hand and automatic) and "End action now" discard the plan only after the server accepted.
8. Tests added for three source systems in a row and for merged cargo above what stands there.
9. `draft.from !== route.active` deleted: `legal_move_sources` never offers the active system, and `route_report` gives no route from it, so the
   leg is blocked before that check. A drag from a planet to space inside the active system opens such a leg; it blocks "Fly" with "The ships
   are already in the active system." until it is closed. `move_fleet` could load those units, but this panel never sent such a leg.

Accepted by the orchestrator: the skip label comes from the viewer's projected state, so a hidden reaction may still open a window after "End
action without moving". Showing it would reveal hidden cards. Also in the docstring of `skipping_movement_ends_action`.

Files added in this round: `src/core/movement_route.py`, `tests/test_movement_route.py`, `MoveRouteLayer.tsx` (draws the flying legs too),
`MovementStepPanel.tsx` (lists them), `DraftGalvanized.test.tsx` (new signature), new `MoveRouteBox.route.test.tsx`.
One older assertion changed: "after the move batch..." in `TacticalActionWindow.test.tsx` expected the discard before the server answered.

QA:

| Command | Outcome |
|---|---|
| `uv run pytest -q` test_web_data, test_tactical, test_movement_route, test_pax_leaders_b | 204 passed |
| `uv run ruff check` / `uv run mypy` (5 files) | no issues / no issues |
| `npx tsc --noEmit -p tsconfig.app.json` | no errors |
| `npx eslint` (ticket folders + e2e) | exit 0, after fixing one `require-await` in `MoveRouteBox.test.tsx` |
| `npx vitest --run` (5 folders) | 194 files, 1514 passed |
| `npx playwright test e2e/move-ships.e2e.ts e2e/tactical-flow.e2e.ts` | 7 passed |

After the lint fix (test mock only) eslint, tsc and `src/domains/movement` were run again; the other rows ran just before it.

Reverts (each undone by editing, run, put back):

| Undone | Failing tests |
|---|---|
| 1 | `test_route_capacity_counts_the_bonus_the_move_counts`: `assert 6 == (6 + 1)` |
| 2 (`clearMovePlan` when the request ends) | 5 of the 6 cases of "drops made while a flight request is running", e.g. `expected [] to deeply equal [ [ '201', '1 carrier' ], ... ]`, incl. the two-batch case. The sixth ("nothing is left open") expects an empty plan, so it passes both ways |
| 3 | 3 cases of "which one-ship bonus a leg spends": needed `gravity_drive` instead of `imperator` |
| 4 | "a hand-picked leg that was set aside...": `expected undefined to be '201'` |
| 5 (only "not fetching") | `MoveRouteBox.route.test.tsx`: "a failed refresh...", "a paused (offline) request...": the draft got a route. The first-request failure and the late answer pass both ways |
| 7 | "a refused %s keeps the flight plan": `expected "spy" to not be called at all`, for Undo, next step and End action |

### Attempt 3

1. `settleFlight` leaves one entry per source system: the open draft wins, then a waiting one, then the staged leg. A refused flight from that
   system is merged into it once. Tested for an open and for a waiting edit of a staged leg, each with an accepted and a refused flight.
2. Refused legs come back as drafts without a route, so they ask for it again like later drops. Tested: Hil Colish has flown and the second
   flight is refused, or has no route any more. The first stays flown, the second comes back once.
3. `useUnitDrag.ts`: a single drag from a planet to space inside the active system does nothing in the plan. This replaces the behaviour
   described under Attempt 2, point 9.
4. Done, small change (`orderFor` in `appStore.ts`): the before / after choice is dropped when a flight ends, a staged leg is removed or the open
   leg is closed, and no separately moving leg is left there. A refusal that returns such a leg keeps the choice. Known limit: the
   check does not see a separately moving ship that is only in an open or waiting draft, so the player may be asked once more.
5. Rows that are flying have no Edit / Remove, no "click to load" and no click.

To know in review: when a flight ends, the staged copy behind an open edit is gone (one entry per system). Closing that edit then drops its units
instead of going back to the staged leg.

Files of this round: `appStore.ts`, `useUnitDrag.ts` and its test, `FlightPlanList.tsx` + css, `MoveRouteBox.test.tsx`.

QA:

| Command | Outcome |
|---|---|
| `uv run pytest -q` test_web_data, test_tactical, test_movement_route | 125 passed |
| `uv run ruff check` / `uv run mypy` (5 files) | no issues / no issues |
| `npx tsc --noEmit -p tsconfig.app.json` | no errors |
| `npx eslint` (ticket folders + e2e) | exit 0 |
| `npx vitest --run` (5 folders) | 194 files, 1523 passed |
| `npx playwright test e2e/move-ships.e2e.ts e2e/tactical-flow.e2e.ts` | 7 passed |

The reverts of 1 and 3 were repeated after the Playwright run (the first try overlapped with the restore) and put back; tsc, eslint and vitest in
the table ran after that, Playwright did not run again.

Reverts (undone by editing, run, put back):

| Undone | Failing tests |
|---|---|
| 1 (no "one per system" check) | "a leg reopened during an accepted / refused flight is there once": `expected [ [ '201', 1 ], [ '201', 1 ] ] to deeply equal [ [ '201', 1 ] ]`; "a waiting edit of a staged leg...", both cases |
| 2 (refused legs return with their old route) | "a refused second flight comes back once, with a new route": `expected [ [ '212', '000' ] ] to deeply equal [ [ '212', '105', '000' ] ]`; "a second flight without a route...": `expected undefined to be '212'` |
| 3 | `useUnitDrag.test.tsx` "a planet to space drag inside the active system...": `expected { from: '201', ... } to be null` |

### Orchestrator check

- QA on the final code: pytest 125, whole vitest 525 files / 4380 tests, Playwright `move-ships` and `tactical-flow` 7 passed (click budget unchanged); ruff, mypy, tsc and eslint clean.
- Reviews (Muse Ember 1.1): rounds 1 and 2 CHANGES_REQUESTED, round 3 both APPROVE. In round 2 one reviewer missed the doubled leg that the other found.
- Known limits: closing (x) an editor that was open when a flight ended drops its units from the plan; a leg edited before Fly and set aside can count too many units after a refusal, until its route is asked for again; the "End action without moving" label does not reveal hidden reactions.
- The backend needs a restart (new web-data field `skippingMovementEndsAction`, capacity bonus in the route preview).
