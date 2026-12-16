---
id: T-0640
title: Invasion lives in the action panel - one invasion body for simple and full invasions, planets on the map, units as chips, one confirm per decision
status: done
owner: builder
scope: frontend
created: 2026-12-16
---

## Goal

When my tactical action reaches the invasion, the same action panel that showed movement now shows the invasion -
no fullscreen invasion window opens. I pick the target planet by clicking it on the map, choose the landing ground
forces as large unit chips (with +/- and "All here"), and one button lands them. Bombardment, Space Cannon Defense
and establishing control run in the same panel; ground combat opens the battle scene and comes back to the panel.
Simple invasions (no defenders, no PDS) and full invasions use the same body, so the player always sees the same
thing. Each decision has exactly one confirm; nothing asks "Continue" after a decision that already settled.

## Context

- User decision 2026-12-16: "one panel that changes" (`docs/UI_DECISIONS.md` (a) after T-0637); fluid flow (g).
- Today there are two invasion UIs:
  - simple path in the step box: `frontend/src/domains/invasion/InvasionStepPanel.tsx` - planet by map click
    (`:87-97`), type chips (`:223-239`), +/- and "All here" (`:242-307`), one button that stages + commits +
    advances (`landing` `:154-175`), "Finish without landing" (`:316-318`), "Close invasion" (`:187-194`), "Start
    invasion" fallback (`:115-122`); rendered by `TacticalActionPanel.tsx:213`;
  - full path: fullscreen `frontend/src/domains/invasion/InvasionOverlay.tsx` (`GameMapPage.tsx:328`,
    `:326-334`, phases `:69-75`, its own 5-phase pill row `:348-360` that duplicates the trail's invasion
    sub-steps `trailSteps.ts:55-81`), drag cargo chips onto planet cards (`:518-544`,
    `InvasionPlanetCard.tsx:378,396,434`), bombardment Roll `:558-583`, "Land N units" `:584-598` followed by a
    second "Continue to Space Cannon Defense" / "No landing - skip" `:599-610`, footer advance buttons
    `:280-306`, "Fight for X" `InvasionPlanetCard.tsx:806-817` opening the ground battle, "Finish invasion"
    `:305-306`; closes itself on the simple path `:705`.
  - In a full invasion the step box at the same time offers "Skip invasion (land nothing)"
    (`InvasionStepPanel.tsx:131-150`) - a second competing control.
- Backend already opens the invasion on step entry (`src/core/tactical.py:487-491`, `auto_open_step`) and skips it
  when nothing can invade (`tactical.py:419-425`, `invasion.py:178-181`). No backend change in this ticket; the
  routes and payloads the two UIs call today stay the same (reuse their hooks).
- Planets are selected only by clicking the map (AGENTS.md); unavoidable lists = large clickable chips; reuse
  the unit chip component the simple path uses (same object = same component). Invasion planet card art
  (`InvasionPlanetCard.tsx`, `InvasionFx.tsx`) may stay as a compact "target" header inside the panel - the
  designer decides its look in T-0642.
- Dice: bombardment and Space Cannon Defense rolls stay physical d10 throws on the 3D stage
  (`useDiceStage().throwDice`, `HoldRollButton`, see how `InvasionOverlay.tsx:558-583` rolls today) - move the
  call, do not change it.
- Activity feed: no new event kinds (backend unchanged), so `tests/test_activity.py` is untouched.
- Panel host: `TacticalActionWindow.tsx` / `TacticalActionPanel.tsx`; the panel must keep its anchor between steps
  (T-0638 position rule). It may grow in width/height for the invasion body, never move its anchor corner.
- Runs after T-0639 (same `TacticalActionPanel.tsx`, `tacticalSteps.ts`).

## Steps

1. `+frontend/src/domains/invasion/InvasionPanelBody.tsx` - one body for every invasion phase (bombard, commit,
   Space Cannon Defense, ground combat hand-off, establish), built from `InvasionStepPanel.tsx` (map pick + chips)
   and the phase logic of `InvasionOverlay.tsx`. "Land N units" commits and moves on in one click; a phase in which
   I have nothing to decide shows no button (the engine advances it).
2. `TacticalActionPanel.tsx` - render `InvasionPanelBody` for `INVASION`; remove the competing "Skip invasion" /
   "Next step" controls while the invasion body owns the step (one end control: "Land nothing" in the commit phase).
3. `GameMapPage.tsx` - stop mounting `InvasionOverlay` for tactical invasions. If another flow still needs it
   (grep its callers: invasions outside a tactical action, e.g. abilities that commit ground forces), keep it for
   that caller only and list it in `## Result`; otherwise delete `InvasionOverlay.tsx`, its module CSS and
   `InvasionStepPanel.tsx`, moving the tests.
4. Tests (`frontend/src/domains/invasion/`): `+InvasionPanelBody.test.tsx` - planet chosen by a map-pick callback,
   chips + "All here", one "Land" button calls the same hook as today; a phase with nothing to decide renders no
   button; bombardment shows the roll button only when a unit can bombard. Existing invasion tests migrated, not
   deleted.
5. Lower the T-0638 budget for the invasion steps to the new count (`frontend/e2e/flowBudget.json`) and enable the
   position assertion for invasion; `npm run e2e:flow` green.

## Done when

- A full invasion (bombardment, two planets, PDS, ground combat) runs in the action panel at a fixed anchor; ground
  combat opens the battle scene and returns to the panel; simple and full invasions look the same.
- One confirm per decision; no "Continue" after "Land"; invasion clicks in `e2e:flow` lower than the T-0638
  baseline (both numbers in `## Result`).
- Every rule-visible behaviour unchanged (same API calls); vitest + `e2e:flow` green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/invasion src/domains/game-shell/components/TacticalActionWindow src/pages
npx vitest --run src/domains/invasion src/domains/game-shell/components/TacticalActionWindow
npm run e2e:flow
npm run build
```

## Out of scope

- Backend, invasion rules, the battle scene (T-0567), the look of the panel (T-0642), production (T-0641).

## Result

Changed files:
- `frontend/src/domains/invasion/InvasionPanelBody.tsx` (new) - one body for simple + full invasions
  inside the action panel, built from `InvasionStepPanel` (map pick + armed unit chips) and
  `InvasionOverlay` (bombardment plan/extra dice, dice stage throw, `useDiceHold`, `CustodiansClaim`,
  `InvasionPlanetCard`, `battleStart` hand-off). Phases: BOMBARDMENT (Roll only when `canBombard`;
  Skip bombardment is the explicit decline), COMMIT (map pick stages one armed unit; `+ / -` and
  "All here" stay on the planet card; one `Land N units` / `Land nothing` commits + calls
  `next()`), SPACE_CANNON_DEFENSE (card Fire/Don't fire + pending assignment), GROUND_COMBAT
  (Fight / Start combat vs opens the battle and returns; optional coexistence gets one explicit
  continue), ESTABLISH (one explicit `Finish invasion`, disabled while exploration is open).
  Settled phases (`bombard.done` + no pending, all defense resolved, ground combat finished with
  no contested/optional planets) show no button and auto-call `actions.next()` through
  `useAutoContinue` (StrictMode-safe, gated by reaction pause / held play / open window / own
  offer / active combat / dice hold / busy); failed auto advance shows the manual fallback.
- `frontend/src/domains/invasion/InvasionPanelBody.module.css` (new) - landing chips + panel
  layout (planet cards stacked full width; T-0642 restyles).
- `frontend/src/domains/invasion/InvasionPanelBody.test.tsx` (new) - map pick, chips + All here,
  one Land click calls commit + next, no button + one auto advance in a settled phase, reaction
  pause holds auto, Roll bombardment only when a unit can bombard, one Finish invasion + exploration
  wait, Fight opens the battle and combat note.
- `frontend/src/domains/invasion/InvasionStepPanel.tsx` + `.module.css` - deleted (simple-only step
  box replaced by the unified body).
- `frontend/src/domains/invasion/InvasionOverlay.tsx` - kept for component invasions only (outside
  a tactical INVASION step: Quantum Dissemination / Lazax Gate Folding PAX / forced ground combat
  via `start_component_invasion`); returns null while `gameState.tacticalStep === "INVASION"`.
  Shared hold helpers moved to `invasionUi.tsx` (`invasionHoldMs`, `freezeInvasionForces`).
- `frontend/src/domains/invasion/useInvasion.ts` - `refresh()` awaits the `playerData` and
  `invasion` invalidations so the phase is current when an action resolves (auto-advance checks
  the new phase right after `next()`).
- `frontend/src/domains/game-shell/components/TacticalActionWindow/TacticalActionPanel.tsx` -
  renders `InvasionPanelBody` for INVASION; hides the footer `Next step` while an active invasion
  owns the step ("Return to battle" stays in combat).
- `frontend/src/domains/game-shell/components/TacticalActionWindow/TacticalActionWindow.module.css` -
  panel anchored at its top-left corner under the phase plate (`top` from `--map-viewport-top` /
  `--hud-gsp-bottom`), max-height to the bottom strip; it grows down/right between steps and
  never moves its anchor corner (T-0638 position rule); mobile still bottom-docked.
- `frontend/src/domains/game-shell/components/TacticalActionWindow/TacticalActionWindow.test.tsx` -
  new test: no competing Next step while the invasion body owns the step, Return to battle stays
  in ground combat, Next step returns after the invasion is resolved.
- `frontend/src/pages/GameMapPage.tsx` - comment/mount note only (`InvasionOverlay` remains for
  component invasions; tactical invasions live in the panel).
- `frontend/e2e/flowBudget.json` - invasion budgets lowered (table below).
- `frontend/e2e/tactical-flow.e2e.ts` - panel instead of the fullscreen invasion dialog, map-click
  landing, removed the four Continue/Finish-after-Land clicks; waits for the trail label between
  the asynchronous phase changes; `PANEL_POSITION_FIXME = false` (position assertion enabled).

Clicks before -> after (`npm run e2e:flow`):
| step | old | new |
|---|---:|---:|
| ACTIVATION | 2 | 2 |
| MOVE_SHIPS | 6 | 6 |
| SPACE_CANNON_OFFENSE | 2 | 2 |
| SPACE_COMBAT | 8 | 8 |
| INVASION_BOMBARDMENT | 4 | 3 |
| INVASION_COMMIT | 6 | 5 |
| INVASION_SPACE_CANNON_DEFENSE | 2 | 1 |
| INVASION_GROUND_COMBAT | 7 | 6 |
| INVASION_ESTABLISH | 1 | 1 |
| INVASION_CLOSE | 1 | 1 |
| PRODUCTION | 3 | 3 |

Per invasion step removed clicks: "Continue to commit" (bombardment settled -> auto), "Continue
to Space Cannon Defense" (Land N units commits + advances in one click), "Continue to ground
combat" (defense settled -> auto), "Continue to establish control" (ground battle closed ->
auto). The remaining invasion steps keep their one explicit confirm (Roll bombardment, Land N
units / Land nothing, Don't fire / Fire, Fight for X, Finish invasion).

QA (in `frontend/`):
- `npx tsc --noEmit -p tsconfig.app.json` - passed (no errors).
- `npx eslint src/domains/invasion src/domains/game-shell/components/TacticalActionWindow src/pages/GameMapPage.tsx e2e/tactical-flow.e2e.ts` - passed (no issues).
- `npx vitest --run src/domains/invasion src/domains/game-shell/components/TacticalActionWindow src/domains/battle src/styles` - 534 passed.
- `npm run e2e:flow` - green once on the final code (1.8m): all steps at budget (slack 0), panel
  box `(20,164)` constant for every non-battle step (dx=dy=0, position assertion enabled).
  The second run was blocked because ports :8100/:5273 were taken by another session (PIDs
  11912/24488 listening; never killed) -> **waiting for ports** for the 2x confirmation.
- `npm run build` - passed (2m28s; only the usual missing external asset/build-size warnings).
- Skipped: full backend QA (frontend-only scope); full `npm run e2e` suite (other specs untouched).

### Anti-vacuity

Temporarily disabled three production hunks in `InvasionPanelBody.tsx` (edit tool only):
`canBombard = true`, map-pick staging callback emptied, `nothingToDecide = false`.
- `npx vitest --run src/domains/invasion/InvasionPanelBody.test.tsx` failed 4/7:
  - map pick/land test: `Unable to find an accessible element with the role "button" and name /^Land 1 unit$/` (button read `Land nothing`, `InvasionPanelBody.test.tsx:256`).
  - settled-phase auto test: `AssertionError: expected "spy" to be called 1 times, but got 0 times` (`next`, `InvasionPanelBody.test.tsx:333`).
  - reaction-pause auto test: `AssertionError: expected "spy" to be called 1 times, but got 0 times` (`next`, `InvasionPanelBody.test.tsx:361`).
  - bombardment roll test: `AssertionError: expected <button type="button">…</button> to be null` (`Roll bombardment` still rendered when nothing can bombard, `InvasionPanelBody.test.tsx:410`).
- `npm run e2e:flow` failed at `frontend/e2e/tactical-flow.e2e.ts:520`:
  `expect(unitChips).toBeVisible` - `Locator: getByRole('complementary', { name: 'Tactical action' }).getByRole('group', { name: 'Unit to land' }) ... element(s) not found` (bombardment no longer auto-advances to Commit).
Restored the three hunks, then re-ran: `InvasionPanelBody.test.tsx` 7/7 passed, full vitest 534 passed, tsc/eslint clean, `npm run e2e:flow` passed once on the restored final code (second run blocked by busy ports, see QA).

Open questions:
- `InvasionOverlay` is kept for component invasions outside the tactical INVASION step (listed
  above). In a networked tactical invasion the action panel renders for the turn player's client
  only; a remote defender's bombardment-hit assignment / Space Cannon Defense controls used to be
  reachable through the old overlay (local play still drives every seat in the panel). Flagged for
  the orchestrator.

### Attempt 2 (reviewer CHANGES_REQUESTED rework)

Addressed:
1. BLOCKER - remote defender / Speaker decisions restored. New
   `frontend/src/domains/invasion/InvasionDefenderPanel.tsx`: in a networked tactical invasion
   (`tacticalStep === "INVASION"`, active invasion) every involved non-turn seat gets the same
   `InvasionPanelBody` at the same anchor (`aside aria-label="Invasion"`, fixed left/top under the
   phase plate, `InvasionPanelBody.module.css` `.defenderWindow`), mounted in `GameMapPage.tsx`.
   Visibility uses the shared `invasionInvolved` predicate moved to `invasionUi.tsx` (attacker,
   planet owner, force/structure owners, Space Cannon shooters, bombard-pending defenders, plus the
   Speaker when neutral units are involved via `useSpeakerKey`/`NEUTRAL_KEY`), gated by
   `canActAsFaction`; spectators, bystanders and the turn player's own client render nothing from
   this mount (the turn player keeps the action-panel body). `InvasionOverlay` also uses the
   shared predicate (so component invasions now include the neutral Speaker too).
2. Seat gating inside `InvasionPanelBody.tsx` / `InvasionPlanetCard.tsx`: `useCanActAsFaction`
   gives `isAttacker`; attacker-only controls (bombardment plan + Roll/Skip, Custodians claim,
   landing map pick / armed chips / Land, card landing steppers + All here, bombardment target
   picks, Fight / Start combat vs, coexistence continue, Finish invasion, auto-advance fallback)
   are hidden for the defender seat with explicit "Waiting for the attacker ..." notes. Defender
   controls stay available: `AssignPanel` uses the existing `useHitDecider` `mine` gate (defender
   owner and Speaker for neutral hits), Space Cannon Defense Fire / Don't fire stay rendered on the
   planet card; auto-continue stays turn-player-only through `useAutoContinue`/`useOwnActiveTurn`.
3. SHOULD_FIX tests:
   - `+frontend/src/domains/invasion/InvasionDefenderPanel.test.tsx` (5 tests): remote defender
     sees and uses bombardment casualty assignment (`Auto` + `Confirm` -> `assignBombard`), Speaker
     for neutral units does the same (`assignBombard` with `"neutral"`), remote defender sees and
     uses Space Cannon Defense `Fire` and `Don't fire` (`defenseFire` / `defensePass`), defender
     hides attacker-only Roll bombardment with the waiting note, spectators + bystanders render
     nothing, turn player gets no defender mount and keeps attacker controls.
   - `+frontend/src/domains/invasion/InvasionOverlay.test.tsx` (3 tests): component invasion
     (non-tactical step) still shows the window, tactical INVASION step stays hidden (panel owns
     it), trivial component invasion hides and advances once under StrictMode.
4. NIT - updated the `PANEL_POSITION_FIXME` comment in `tactical-flow.e2e.ts` to say production
   is still the fullscreen dialog until T-0641, so the position check currently proves only the
   hidden action panel anchor did not move entering production.

Changed files (Attempt 2 additions/changes):
- `+frontend/src/domains/invasion/InvasionDefenderPanel.tsx` - defender-side mount.
- `frontend/src/domains/invasion/InvasionPanelBody.tsx` - `isAttacker` seat gate and waiting notes.
- `frontend/src/domains/invasion/InvasionPanelBody.module.css` - `.defenderWindow` anchor styles.
- `frontend/src/domains/invasion/InvasionPlanetCard.tsx` - `canAct` prop hides attacker-only
  landing/fight/target controls and drop targets for the defender seat.
- `frontend/src/domains/invasion/invasionUi.tsx` - shared `invasionInvolved` (incl. neutral Speaker).
- `frontend/src/domains/invasion/InvasionOverlay.tsx` - uses `invasionInvolved` + `useSpeakerKey`.
- `frontend/src/domains/invasion/InvasionPanelBody.test.tsx` - mock exports `useCanActAsFaction`.
- `+frontend/src/domains/invasion/InvasionDefenderPanel.test.tsx`,
  `+frontend/src/domains/invasion/InvasionOverlay.test.tsx`.
- `frontend/src/pages/GameMapPage.tsx` - mounts `InvasionDefenderPanel`.
- `frontend/e2e/tactical-flow.e2e.ts` - comment nit only.

QA (in `frontend/`):
- `npx tsc --noEmit -p tsconfig.app.json` - passed.
- `npx eslint src/domains/invasion src/domains/game-shell/components/TacticalActionWindow src/pages/GameMapPage.tsx e2e/tactical-flow.e2e.ts` - passed.
- `npx vitest --run src/domains/invasion src/domains/game-shell/components/TacticalActionWindow src/domains/battle src/styles` - 542 passed (was 534; +8 new tests).
- `npm run build` - passed (3m07s; usual missing external asset/build-size warnings only).
- `npm run e2e:flow` - not run in Attempt 2: ports :8100/:5273 are held by another session
  (PIDs 11912 / 24488 listening, never killed) -> **waiting for ports** for the 2x green run.
  (Production changes in Attempt 2 are network-seat gating + mount predicates; the local turn
  player path is unchanged from the Attempt 1 green run; comment-only e2e edit.)

### Anti-vacuity (Attempt 2 defender fix)

Temporarily changed `InvasionDefenderPanel.tsx` line `if (!show) return null;` to
`if (show || !show) return null; // ANTI-VACUITY TEMP` (edit tool only), then ran
`npx vitest --run src/domains/invasion/InvasionDefenderPanel.test.tsx` - 4/5 failed:
- remote defender bombardment assignment: `Unable to find an accessible element with the role "complementary" and name "Invasion"` (`InvasionDefenderPanel.test.tsx:280`).
- Speaker neutral assignment: `Unable to find an accessible element with the role "group" and name "Bombardment"` (`:330`).
- Space Cannon Defense Fire/Don't fire: `Unable to find an accessible element with the role "button" and name "Fire"` (`:381`).
- defender hides attacker-only controls: `Unable to find an element with the text: /Waiting for the attacker to bombard/` (`:417`).
Restored the line and re-ran: defender test file 5/5 passed, full vitest 542 passed, tsc + eslint clean, build passed.

Orchestrator: reviewer (Muse Ember) APPROVE on attempt 2 (attempt 1 blocker: the remote defender and the Speaker lost bombardment assignment and Space Cannon Defense in networked play). vitest 542 green; `npm run e2e:flow` re-run by the orchestrator: green, panel fixed at (20,164) on every non-battle step, invasion clicks 4/6/2/7 -> 3/5/1/6. NITs: attacker phase hints shown on the defender panel; no explicit 'defender never calls next' assertion.
