---
id: T-0638
title: E2E tactical flow test - one full tactical action, clicks counted per step, panel position checked, shot per step
status: done
owner: builder
scope: frontend
created: 2026-12-16
---

## Goal

One Playwright test plays a full tactical action as a human player in the real UI: activate a system, move ships
in, Space Cannon Offense, space combat, invasion with bombardment and landing on two planets, ground combat,
establish control, production, end of action. It counts every click the player needs per step, records the
action panel's position on screen after each step, and takes one shot per step. The test fails when the clicks go
over the budget or the panel moves between steps. This makes "the flow is fluid" measurable (user decision
2026-12-16).

## Context

- User decision 2026-12-16: click budget + no jumping windows, checked by a test; shots go to the Opus check.
- Today's flow and its extra clicks are mapped in the director's notes (QUEUE block 89 notes): "Add to flight plan"
  -> "Fly N ships" -> "Next step" (`MoveRouteBox.tsx:502-513`, `tacticalSteps.ts:152-175`); "Close battle"
  (`BattleCenter.tsx:710-722`) -> step box "Next step" (`tacticalSteps.ts:99-101`); invasion window footer
  "Skip bombardment" / "Land N units" -> "Continue to Space Cannon Defense" -> "Continue to ground combat" ->
  "Finish invasion" (`InvasionOverlay.tsx:280-306`, `:584-610`); production "Finish production" + "Finish action"
  (`ProductionOverlay.tsx:899-912`) next to the step box "End action now" (`TacticalActionPanel.tsx:257-270`).
- E2E stack: `frontend/e2e/fixtures.ts` (`test`, `startSoloGame` `:112`, `closeFactionBriefing` `:66`),
  `npm run e2e` starts its own backend :8100 + frontend :5273 (`scripts/e2e_server.py`), leaves `saves/` alone.
- Board state for the scenario: build it in the test through the backend - God-Mode `/god-mode/patch`
  (`core/board_edit.*`; allowed in tests, forbidden in bot logic) or a lab save (`src/api/routers/lab.py`,
  `tests/lab_build.py`, T-0281). Needed: my fleet with carriers + ground forces one system away from an enemy system
  with ships, two enemy planets (one with a PDS, one with ground forces), my space dock in reach for production.
  Seed the RNG so combat ends the same way each run (`create_app` / seedable dice, see `scripts/e2e_server.py`).
  Every roll is a physical d10 on the 3D stage - the test waits for the dice like `solo-game.e2e.ts` does, it
  never fakes the stage.
- Reaction windows: start the game with quick windows on and bots only as opponents (solo), so pauses close at once
  (R54 54.13, T-0421).
- Click counting: wrap the test's own `click`/`dragTo` calls in a helper that tags the current step; the trail's
  `nav "Turn steps"` (`TacticalTrail.tsx`) tells the current step. Panel position: `boundingBox()` of the action
  panel dialog (today `TacticalActionWindow` - find it by role and accessible name) after each step; battle scene
  steps are excluded from the position check.

## Steps

1. `+frontend/e2e/tactical-flow.e2e.ts` - the scenario above, with a `+frontend/e2e/flowBudget.ts` helper
   (`clickStep(page, step, locator)`, per-step counters, panel box log, one shot per step into
   `fuzz_reports/flow/` (git-ignored)).
2. `+frontend/e2e/flowBudget.json` - budget per step. First run: record today's counts as the baseline and write
   them into `## Result`; set the budget to the baseline so the test is green on HEAD. T-0639..T-0641 lower it.
3. Position rule: the panel's top-left may not move more than 4 px between two non-battle steps; record today's
   moves in `## Result` (expected to fail on HEAD where invasion/production are fullscreen - then mark the position
   assertion `test.fixme` with a comment naming T-0640/T-0641, and keep the counts running).
4. `frontend/package.json` - script `"e2e:flow": "playwright test tactical-flow.e2e.ts"` (keep it in the normal
   `npm run e2e` glob too).

## Done when

- `npm run e2e:flow` passes on HEAD, prints a per-step click table and writes shots per step.
- `## Result` holds the baseline click table and the panel moves.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint e2e/tactical-flow.e2e.ts e2e/flowBudget.ts
npm run e2e:flow
```

## Out of scope

- Any change in `frontend/src/` or `src/`; the windows audit and playtest harness.

## Result

Changed files:
- `frontend/e2e/tactical-flow.e2e.ts` - full tactical action in the real UI (Sol vs Hacan, fixed map string / seed 12345, board built through `POST /bot/game/new` + `/bot/setup/skip` + `PUT /bot/state`; leaders locked and no action cards so no reaction offer blocks the flow).
- `frontend/e2e/flowBudget.ts` - `clickStep` / `clickStepAt`, per-step counters, trail reader (`nav "Turn steps"`), action-panel bounding box, one shot per step, budget + panel-position report.
- `frontend/e2e/flowBudget.json` - baseline click budget (set to today's counts).
- `frontend/package.json` - `"e2e:flow": "playwright test tactical-flow.e2e.ts"`; the spec is still matched by `npm run e2e` (`**/*.e2e.ts`).
- Shots: `fuzz_reports/flow/` (relative to `frontend/`, git-ignored): `01-activation.png`, `02-move-ships.png`, `03-space-cannon-offense.png`, `04-space-combat.png`, `05-invasion-bombardment.png`, `06-invasion-commit.png`, `07-invasion-space-cannon-defense.png`, `08-invasion-ground-combat.png`, `09-invasion-establish.png`, `10-invasion-close.png`, `11-production.png`, plus extra `12-action-ended.png`.

Baseline click table (green on HEAD, 2 consecutive runs):
| step | trail at shot | clicks | baseline budget |
|---|---:|---:|---:|
| ACTIVATION | substep:Move ships | 2 | 2 |
| MOVE_SHIPS | substep:Move ships | 7 | 7 |
| SPACE_CANNON_OFFENSE | substep:Space cannon offense | 2 | 2 |
| SPACE_COMBAT | step:Space combat | 9 | 9 |
| INVASION_BOMBARDMENT | substep:Bombardment | 4 | 4 |
| INVASION_COMMIT | substep:Commit ground forces | 6 | 6 |
| INVASION_SPACE_CANNON_DEFENSE | substep:Space cannon defense | 2 | 2 |
| INVASION_GROUND_COMBAT | substep:Ground combat | 7 | 7 |
| INVASION_ESTABLISH | substep:Establish control | 1 | 1 |
| INVASION_CLOSE | step:Invasion | 1 | 1 |
| PRODUCTION | step:Production | 3 | 3 |

Panel moves today (top-left, limit 4 px, battle scenes excluded):
- ACTIVATION -> MOVE_SHIPS: dx=0, dy=19 (panel height changes)
- MOVE_SHIPS -> SPACE_CANNON_OFFENSE: dx=0, dy=-199
- SPACE_CANNON_OFFENSE -> INVASION_BOMBARDMENT: dx=0, dy=281
- INVASION_BOMBARDMENT -> INVASION_COMMIT: dx=0, dy=0
- INVASION_COMMIT -> INVASION_SPACE_CANNON_DEFENSE: dx=0, dy=40
- INVASION_SPACE_CANNON_DEFENSE -> INVASION_ESTABLISH: dx=0, dy=55
- INVASION_ESTABLISH -> INVASION_CLOSE: dx=0, dy=19
- INVASION_CLOSE -> PRODUCTION: dx=0, dy=0

The position rule fails on HEAD as expected (the panel is bottom-anchored and changes height; invasion/production are still fullscreen), so the position assertion is gated by the `PANEL_POSITION_FIXME` flag in the spec, passed to `finishFlow` as `checkPanelPosition` (comment names T-0640/T-0641), while the moves are still recorded and printed and the click counts keep running. Set `PANEL_POSITION_FIXME = false` in T-0640/T-0641.

Notes:
- The production window's optional `/static/extra/production_bg.jpg` is an asset outside the repo; the test routes that 404 to an empty 200 so the console-error fixture does not fail on expected missing graphics.
- Both sides' decisions in the scenario are driven through the real UI in local mode (the operator controls all seats); the test only reads `/bot/tactical/battle` to know which battle control to click next.

QA (in `frontend/`):
- `npx tsc --noEmit -p tsconfig.app.json` - passed (no errors).
- `npx eslint e2e/tactical-flow.e2e.ts e2e/flowBudget.ts` - passed (no issues).
- `npm run e2e:flow` - passed twice in a row (1.4m, 1.5m); also passed again after restoring the anti-vacuity edit. Ports :8100/:5273 were free before and are free after; `:8000`/`:5173` and `saves/` untouched.
- Skipped: `npx tsc -p tsconfig.node.json` still reports pre-existing errors in `e2e/audit/shell.audit.ts` (untouched); full `npm run e2e` and backend QA were not run (frontend-only scope).

### Anti-vacuity

Temporarily lowered `MOVE_SHIPS` in `frontend/e2e/flowBudget.json` from 7 to 6, ran `npm run e2e:flow`:
- Failed at `e2e/flowBudget.ts:263`: `Error: click budget exceeded for MOVE_SHIPS: 7 > 6 (see frontend/e2e/flowBudget.json)` / `Expected: <= 6` / `Received: 7`.
Restored `MOVE_SHIPS` to 7 and ran `npm run e2e:flow` again: `1 passed (1.6m)`.

### Attempt 2

Reviewer rework addressed:
- `flowBudget.ts` printed table now has `clicks / budget / slack / panel(x,y) / trail / shot` columns; every step with clicks below budget logs `UNDER BUDGET <STEP>: <clicks>/<budget> - tighten flowBudget.json` (log only). Panel moves now print absolute `(x,y)` before and after each transition (and per step in the table).
- Trail assertion in `flowBudget.ts`: `EXPECTED_TRAIL` maps every step to the visible trail label read from the trail component (`Move ships`, `Space cannon offense`, `Space combat`, `Bombardment`, `Commit ground forces`, `Space cannon defense`, `Ground combat`, `Establish control`, `Invasion`, `Production`); `stepShot` asserts the current trail label equals it.
- Setup chrome clicks (`Skip`, briefing `Close`) go through a non-counting `setupClick` wrapper; the instantaneous `isVisible` checks were replaced with `waitFor({ state: "visible", timeout: 2500 })` and the loading wait no longer swallows its timeout. (In the direct `/game` route both overlays are optional/absent; their absence wait is the only caught timeout and is commented.)
- FIXME wording updated in the spec comment and Result: the position assertion is gated by the `PANEL_POSITION_FIXME` flag passed to `finishFlow` as `checkPanelPosition` (not a Playwright `test.fixme`).
- Battle race fix found while re-running: roll clicks now target the unrolled side's region by faction display name (from `/bot/factions/{id}`) and assignment waits for the UI group to name the assigning side, so a stale previous assignment group cannot be clicked.
- Absolute panel top-left positions today: ACTIVATION `(20,344)`, MOVE_SHIPS `(20,363)`, SPACE_CANNON_OFFENSE `(20,164)`, SPACE_COMBAT `(20,577)`, INVASION_BOMBARDMENT `(20,445)`, INVASION_COMMIT `(20,445)`, INVASION_SPACE_CANNON_DEFENSE `(20,485)`, INVASION_GROUND_COMBAT `(20,559)`, INVASION_ESTABLISH `(20,540)`, INVASION_CLOSE `(20,559)`, PRODUCTION `(20,559)`.

QA (Attempt 2, in `frontend/`):
- `npx tsc --noEmit -p tsconfig.app.json` - passed.
- `npx eslint e2e/tactical-flow.e2e.ts e2e/flowBudget.ts` - passed.
- `npm run e2e:flow` - passed twice in a row after the fix (1.5m, 1.6m), both with slack 0 on every step (no UNDER BUDGET lines). Ports :8100/:5273 free before/after; stopped.

Anti-vacuity (trail assert): temporarily renamed `EXPECTED_TRAIL.MOVE_SHIPS` from `"Move ships"` to `"Move ships WRONG"` in `flowBudget.ts`, ran `npm run e2e:flow`:
- Failed at `e2e/flowBudget.ts:189`: `Error: top-bar trail label at MOVE_SHIPS (got "substep:Move ships", expected "Move ships WRONG")` / `Expected: "Move ships WRONG"` / `Received: "Move ships"`.
Restored `"Move ships"` and ran `npm run e2e:flow` twice in a row: both `1 passed` (1.5m, 1.6m).

Orchestrator: reviewer (Muse Ember) APPROVE on attempt 2 (attempt 1: no under-budget report, trail never asserted). tsc + eslint green; e2e:flow 2x green per builder. Baseline clicks ACTIVATION 2, MOVE_SHIPS 7, SPACE_CANNON_OFFENSE 2, SPACE_COMBAT 9, INVASION_BOMBARDMENT 4, INVASION_COMMIT 6, INVASION_SPACE_CANNON_DEFENSE 2, INVASION_GROUND_COMBAT 7, INVASION_ESTABLISH 1, INVASION_CLOSE 1, PRODUCTION 3; panel position gated by PANEL_POSITION_FIXME until T-0640/T-0641.
