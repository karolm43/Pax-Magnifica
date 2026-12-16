---
id: T-0639
title: No click without a decision in the tactical action - movement ends after "Fly", battle close continues, empty steps never ask "Next step"
status: done
owner: builder
scope: frontend
created: 2026-12-16
---

## Goal

During my tactical action I only click when I decide something. After "Fly N ships" the action moves on by itself
(as soon as any "after ships moved" reaction pause has closed); when no ship can reach the system the movement step
does not wait for "No movement - next step"; after I close the space battle the action continues into the invasion
without a "Next step" click; the step box never shows "Next step" for a step in which nothing is left to decide.
The undo controls stay. Reaction windows keep opening exactly as today.

## Context

- User decisions 2026-12-16: fluid flow, steps with nothing to decide skipped automatically
  (`docs/UI_DECISIONS.md` (g) after T-0637).
- Rulings check (director 2026-12-16, `rulings` agent): movement is one simultaneous move
  (`docs/rules_tirules/R_movement.md:24,36`, `docs/rules/R32.md:119-132`) - no second movement decision exists after
  the batch; the only thing that must hold the step after flying is the `SHIPS_MOVED/AFTER` pause
  (`src/core/reaction_pause.py:183`; leaving Movement waits for it, `src/core/tactical.py:385`, `end_action` `:360`).
  Auto-ending movement is a UI decision of the user (no rules source needed). Space combat is explicitly skippable
  (`R_tactical_action.md:19`). The backend already skips empty steps after movement (`tactical.py:408-461`
  `_step_is_empty` / `advance_skipping_empty`) and opens combat/invasion on entry (`auto_open_step` `:467-494`).
- Today's extra clicks (explore, 2026-12-16):
  - movement: "Add to flight plan" (`MoveRouteBox.tsx:502-513`) -> "Fly N ships" (`tacticalSteps.ts:152-158`,
    `TacticalActionPanel.tsx:175-192`, `/tactical/move-batch` via `useFlightPlan.ts:85`) -> "Next step"
    (`tacticalSteps.ts:90-91,173-175`); "No movement - next step" (`tacticalSteps.ts:165-167`) even when
    "No ships can reach this system" (`MovementStepPanel.tsx:171-172`);
  - battle end: "Close battle" (`BattleCenter.tsx:710-722`) -> step box "No opposing fleet here. Go on to the next
    step." + "Next step" (`tacticalSteps.ts:99-101`).
  - Invasion and production clicks are T-0640 / T-0641 - do not touch `InvasionStepPanel.tsx`, `InvasionOverlay.tsx`,
    `ProductionOverlay.tsx` here.
- Mechanism: one place decides "nothing left to decide in this step and no reaction pause / held play / offer is
  open" (`tacticalSteps.ts` already builds the footer per step) and then calls the same "next step" action the
  button calls - once per step entry (guard against double calls under React StrictMode and re-renders; the backend
  answers 422 on a second advance). Pause / held-play / offer state: read what the step box and `ReactionPauseBanner`
  already read; no new web-data field.
- Spectators and other players' turns: never auto-advance (only the active player's own client acts; check the
  existing `useIsSpectator` and the turn-player check in `TacticalActionPanel.tsx`).
- Bots are unaffected (they call the API directly).
- T-0638 e2e test measures it: lower the movement and combat budget.

## Steps

1. `tacticalSteps.ts` - per step, a pure `autoContinue` flag: true after a successful move batch, when no ship can
   reach the system, and after the space combat has ended; false while any pause / held play / own offer is open or a
   decision remains. Hide the "Next step" button whenever `autoContinue` is true.
2. `TacticalActionPanel.tsx` (or a `+frontend/src/domains/game-shell/components/TacticalActionWindow/useAutoContinue.ts`
   hook) - fire the next-step action once when `autoContinue` turns true for the active player's own client.
3. Tests: `+.../TacticalActionWindow/useAutoContinue.test.ts` and `TacticalActionWindow.test.tsx` - after the move
   batch the next-step action is called once (also under StrictMode double mount); not called while a pause is open,
   then called when it closes; not called for a spectator / another player's turn; no "Next step" button rendered
   in those states.
4. `frontend/e2e/flowBudget.json` - lower movement and space-combat counts; `npm run e2e:flow` green; numbers before
   / after in `## Result`.

## Done when

- A move + combat in `e2e:flow` needs no "Next step" click; reaction pauses after movement still open and hold the
  flow until they close; tests above green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components/TacticalActionWindow src/domains/movement src/domains/battle
npx vitest --run src/domains/game-shell/components/TacticalActionWindow src/domains/movement src/domains/battle
npm run e2e:flow
```

## Out of scope

- Backend; invasion and production (T-0640, T-0641); the panel look (T-0642); "Add to flight plan" + "Fly" stay two
  clicks (the plan is a real decision; merging them is not decided).

## Result

Changed files:
- `frontend/src/domains/game-shell/components/TacticalActionWindow/tacticalSteps.ts` - `StepContext` gains
  `reactionPause` / `heldPlay` / `ownOffer` / `noShipsCanReach`; pure `autoContinue(step, ctx)` is true for
  MOVEMENT after a move batch (no staged plan) or with no reachable ships, and for SPACE_COMBAT after the battle
  ended (`!inCombat && !combatOwed`); false while a reaction pause, held play, own offer, open window or lock holds
  it. `lockReason` phrases those waits as locks on the footer.
- `frontend/src/domains/game-shell/components/TacticalActionWindow/useAutoContinue.ts` (new) - `useOwnActiveTurn`
  (spectator / seat colour / `/network/me` loaded) and `useAutoContinue` (ref guard per `system:step` key, set
  before the async call so StrictMode double mount fires once; clears on a rejected call so closing a pause lets
  it fire; waits for a new step key).
- `frontend/src/domains/game-shell/components/TacticalActionWindow/TacticalActionPanel.tsx` - shares the
  `useMoveRange` query (same toggles as `MovementStepPanel`; only while MOVEMENT and not fetching) to detect
  `noShipsCanReach`, reads reaction pause / held play / own offer (`pendingOffers[].playerId === seat discordId`),
  fires `useAutoContinue` with `flight.discard(); await tacticalNextStep()`, and hides the primary "Next step"
  button whenever `autoContinue` is true. Undo / Map / End action now stay.
- `frontend/src/domains/game-shell/components/TacticalActionWindow/tacticalSteps.test.ts` - `autoContinue` matrix,
  lock wording, ctx defaults.
- `frontend/src/domains/game-shell/components/TacticalActionWindow/useAutoContinue.test.ts` (new) - fires once
  (including StrictMode wrapper), waits then fires when enabled closes, new step entry, spectator, other seat,
  `/network/me` loading.
- `frontend/src/domains/game-shell/components/TacticalActionWindow/TacticalActionWindow.test.tsx` - component tests
  for post-move StrictMode (called once, no Next step button, Undo stays), no-reach auto skip, reaction pause
  holds then auto-continues, own offer holds, battle open waits / battle ended auto-continues, other seat hidden.
- `frontend/e2e/flowBudget.json` - `MOVE_SHIPS` 7 -> 6, `SPACE_COMBAT` 9 -> 8.
- `frontend/e2e/tactical-flow.e2e.ts` - removed the "Next step" click after Fly and after Close battle (movement
  and space combat now continue by themselves); MOVE_SHIPS shot now taken before clicking Fly (the step leaves
  immediately after). Note: outside the ticket's listed file ownership, but the flow spec must stop clicking the
  removed buttons to run green.
- `frontend/src/domains/game-shell/components/TacticalActionWindow/*` only; no other src files touched.

Clicks before -> after (from `npm run e2e:flow`):
| step | old | new |
|---|---:|---:|
| ACTIVATION | 2 | 2 |
| MOVE_SHIPS | 7 | 6 |
| SPACE_CANNON_OFFENSE | 2 | 2 |
| SPACE_COMBAT | 9 | 8 |
| INVASION_BOMBARDMENT | 4 | 4 |
| INVASION_COMMIT | 6 | 6 |
| INVASION_SPACE_CANNON_DEFENSE | 2 | 2 |
| INVASION_GROUND_COMBAT | 7 | 7 |
| INVASION_ESTABLISH | 1 | 1 |
| INVASION_CLOSE | 1 | 1 |
| PRODUCTION | 3 | 3 |

QA (in `frontend/`):
- `npx tsc --noEmit -p tsconfig.app.json` - passed (no errors).
- `npx eslint src/domains/game-shell/components/TacticalActionWindow` - passed (no issues); `e2e/tactical-flow.e2e.ts`
  also eslint-clean.
- `npx vitest --run src/domains/game-shell/components/TacticalActionWindow src/styles` - 7 files / 58 tests passed
  (incl. new `useAutoContinue.test.ts` 7 tests, component 15 tests, tacticalSteps 15 tests).
- `npx vitest --run src/domains/movement src/domains/battle` - 50 files / 468 tests passed (ticket QA extra).
- `npm run e2e:flow` - passed twice in a row after restoring the anti-vacuity edit (1.6m, 1.5m); `MOVE_SHIPS`
  6/6, `SPACE_COMBAT` 8/8, all steps slack 0; ports :8100/:5273 free before/after (servers stopped).
- Skipped: full backend QA (frontend-only change); full `npm run e2e` suite; `npx tsc -p tsconfig.node.json`
  (existing unrelated e2e audit errors, untouched).

### Anti-vacuity

Temporarily reverted the production change (`autoContinue` short-circuited to `return false; // ANTI-VACUITY TEMP`
in `tacticalSteps.ts`) and restored the two removed "Next step" clicks in `tactical-flow.e2e.ts`:
- `npx vitest --run src/domains/game-shell/components/TacticalActionWindow` failed: 8 tests failed
  (`tacticalSteps.test.ts` 3 failed with `expected false to be true`; `TacticalActionWindow.test.tsx` 5 failed with
  `expected "spy" to be called 1 times, but got 0 times`).
- `npm run e2e:flow` failed at `e2e/flowBudget.ts:308`:
  `Error: click budget exceeded for MOVE_SHIPS: 7 > 6 (see frontend/e2e/flowBudget.json)` /
  `Expected: <= 6` / `Received: 7` (SPACE_COMBAT also recorded 9 vs budget 8).
Restored the production code and the spec, then re-ran: vitest 58/58 passed and `npm run e2e:flow` passed twice
in a row (`MOVE_SHIPS` 6/6, `SPACE_COMBAT` 8/8).

Open questions:
- `frontend/e2e/tactical-flow.e2e.ts` needed a small edit (outside the listed ownership) to drop the clicks the
  flow no longer has; flagged above for the orchestrator.

### Attempt 2

Reviewer rework addressed (CHANGES_REQUESTED):
1. BLOCKER - no dead end: `useAutoContinue.ts` now returns `AutoContinueStatus` (`idle | firing | failed`). A
   rejected call, or a call that resolved while the step key stayed the same (backend kept the step: CAPACITY /
   FLEET_POOL window, or an unmodelled 422 blocker), moves to `failed`; the guard is never auto-retried. A step
   change resets the guard/status to `idle`. `TacticalActionPanel.tsx` shows the primary Next step button when
   `!auto || autoStatus === "failed"`, so a window opening and closing on the same step falls back to the manual
   button instead of stranding the panel. Success settlement waits one task (`setTimeout(..., 0)`) so the refreshed
   web-data can render the new step before deciding the advance stuck.
2. SHOULD_FIX - busy coordination: moved `run` above the hook, made it a synchronous `busyRef` guard returning
   `Promise<boolean>` (catching the 422 notice and returning `false`), and the auto `onNext` now runs through
   `run(...)` and rethrows when it fails. Undo / End action now are disabled while the auto advance is in flight.
3. NIT - `tacticalSteps.ts` extracted `flowWaitReason(ctx)` (reaction pause / held play / own offer) and uses it
   in both `stepPrompt` and `lockReason`; during a SHIPS_MOVED pause the prompt says to wait, not "Go on to the
   next step".

Tests updated/added:
- `useAutoContinue.test.ts` (10 tests): removed the old dead-end assertion; added reject -> `failed` with no retry
  loop, resolve with unchanged step -> `failed`, step changed after resolve -> `idle` (no false failure), StrictMode
  once, wait-then-fire, new step entry, spectator / other seat / `/network/me` loading.
- `TacticalActionWindow.test.tsx` (18 tests): post-move StrictMode once + next button hidden + Undo/End disabled
  while firing; reject -> manual Next button visible and clickable; resolved with unchanged step -> manual Next
  button visible with no auto retry; window opens (CAPACITY) and closes on same step -> manual Next button enabled
  again (not stranded); reaction pause prompt + wait then auto-continue; battle waits / ends; no-reach; own offer.
- `tacticalSteps.test.ts` (16 tests): prompt branches for reaction pause / held play / own offer, no "Go on to
  the next step" during a pause.

QA (in `frontend/`):
- `npx tsc --noEmit -p tsconfig.app.json` - passed (no errors).
- `npx eslint src/domains/game-shell/components/TacticalActionWindow e2e/tactical-flow.e2e.ts` - passed.
- `npx vitest --run src/domains/game-shell/components/TacticalActionWindow src/domains/movement src/domains/battle src/styles`
  - 57 files / 533 tests passed (TacticalActionWindow folder: 65 tests incl. 10 hook + 18 component + 16 steps).
- `npm run e2e:flow` - ran once after the ports check showed :8100/:5273 free (no listening process); passed
  (1.5m), `MOVE_SHIPS` 6/6, `SPACE_COMBAT` 8/8, all steps slack 0; ports left free.

### Anti-vacuity (Attempt 2)

Temporarily reverted the rework in `TacticalActionPanel.tsx` (`showPrimary = !auto`, auto `onNext` bypassing `run`
and `busy`) and disabled the `stepPrompt` wait branch in `tacticalSteps.ts`:
- `npx vitest --run src/domains/game-shell/components/TacticalActionWindow` failed: 6 failed -
  `TacticalActionWindow.test.tsx` 5 failed (busy test: Undo/End not disabled; reject -> manual button, resolved
  unchanged -> manual button, window opens/closes -> not stranded, own-offer manual fallback) and
  `tacticalSteps.test.ts` 1 failed: `expected 'Your fleet has arrived. Go on to the …' to match /reaction window/`.
Restored the code, then re-ran: tsc + eslint clean, vitest 533/533 passed, and `npm run e2e:flow` passed (1.5m).

Orchestrator: reviewer (Muse Ember) APPROVE on attempt 2 (attempt 1 blocker: a blocked or failed auto-advance left the panel with no Next button). vitest 533 green, e2e:flow green: MOVE_SHIPS 7->6, SPACE_COMBAT 9->8. NIT: the setTimeout(0) success check can flash the manual button on a slow refresh (self-corrects).
