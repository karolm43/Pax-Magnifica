---
id: T-0665
title: Tactical invasion opens the fullscreen invasion scene again; ground combat follows as the battle scene and returns
status: done
owner: builder
scope: frontend
created: 2026-12-16
---

## Goal

When my tactical action reaches the invasion, a fullscreen invasion scene opens with the planets of the system:
bombardment, landing, Space Cannon Defense and establishing control all happen in that one scene, its content
changing per sub-step. When ground combat starts, the battle scene follows; when it ends I am back in the invasion
scene, and after the invasion the action panel continues with production. Simple invasions use the same scene.
Defenders and other involved players see the same scene for their decisions. Behaviour only - the look is T-0666.

## Context

- User decision 2026-12-16 (see T-0664): "first the scene with the planets, then a new scene for the ground battle -
  2 windows, one after the other, smooth transition"; not the old one 1:1, done properly. Supersedes T-0640 for
  the invasion.
- User decisions 2026-12-17 (director session): (1) the landing target is picked inside the scene (click / drag onto
  the planet card) - the map is not needed during the invasion; (2) while a scene (invasion or battle) is open the
  action panel is hidden completely (no pill) and comes back in its fixed place when the scene ends (production);
  (3) Space Cannon Offense stays in the action panel; the battle scene opens only for space combat.
- Today (explore 2026-12-16): the tactical invasion renders `InvasionPanelBody` inside the action panel
  (`frontend/src/domains/game-shell/components/TacticalActionWindow/TacticalActionPanel.tsx:281`, footer suppression
  `:224-234`, `:343`). The fullscreen `InvasionOverlay` (`frontend/src/domains/invasion/InvasionOverlay.tsx`) survives
  only for component invasions: guard `:676-679` (`inTacticalStep` returns null), mount
  `frontend/src/pages/GameMapPage.tsx:329-331`, `data-fullscreen-overlay` `:336`, its own 5-phase pill row
  `:75,354-355` (duplicates the trail - drop it, the trail shows position, UI_DECISIONS (g)).
- Last commit where the fullscreen overlay was the tactical UI: `50f20a0d` (reference for what "before" looked like;
  `git show 50f20a0d:frontend/src/domains/invasion/InvasionOverlay.tsx`).
- One body of logic: `frontend/src/domains/invasion/InvasionPanelBody.tsx` (phases, map pick, landing, auto-continue
  `:450-463`, ground combat hand-off `onFight` `:341-350` -> `battleStart`) and `InvasionPlanetCard.tsx`. Reuse it
  inside the scene; do not fork logic between tactical and component invasions.
- Network seats: `frontend/src/domains/invasion/InvasionDefenderPanel.tsx:25-66` mounts the same body in an aside;
  involved seats get the scene instead, spectators/bystanders nothing (keep `InvasionDefenderPanel.test.tsx:420`).
- Battle: `frontend/src/domains/battle/BattleOverlay.tsx`; after ground combat closes, the invasion scene is in front
  again (no extra click - UI_DECISIONS (g)).
- Map picks in landing (`useMapPick`, `InvasionPanelBody.tsx:385`): the scene must offer an in-scene way to pick the
  target planet (planet cards / drag, `InvasionPlanetCard.tsx:381-427,641-720`) since the map is covered; map click
  stays valid only if the map is visible.
- Hand dock: the invasion scene keeps the hand (`KEEPS_HAND`, `frontend/src/hooks/useDecisionZone.ts:29-32`) like the
  battle; T-0662 fixes stacking.
- Depends on T-0661 (landing fix in the same body) and T-0662 (scene layer under the dock).
- Click budget: `frontend/e2e/flowBudget.json:6-11` (invasion 3/5/1/6/1/1) must not rise (UI_DECISIONS (g)); flow
  test `frontend/e2e/tactical-flow.e2e.ts:486-556` (`:487` asserts "no fullscreen invasion window" - invert it).
- Audit: `frontend/e2e/audit/windows.audit.ts:770-771,893-896` still selects the fullscreen invasion dialog - make it
  match the restored scene.
- Tests: `InvasionOverlay.test.tsx:160-182` ("hidden for tactical action" - invert), `InvasionPanelBody.test.tsx`,
  `TacticalActionWindow.test.tsx:250`, `InvasionDefenderPanel.test.tsx`.
- Attempt 3 scope extended by the orchestrator (recorded here): `src/api/web_game.py` (one additive view field
  `invasionPossible` next to `invasionResolved`, computed from the core empty-step rule) and its web-view test in
  `tests/test_web_data.py`; no state field / old saves unaffected. Frontend type field added in
  `frontend/src/entities/data/types.ts`.

## Steps

1. `frontend/src/domains/invasion/InvasionOverlay.tsx` - render for the tactical INVASION step too, hosting
   `InvasionPanelBody` content (one logic for tactical and component invasions); remove the duplicate phase pill row.
2. `frontend/src/domains/game-shell/components/TacticalActionWindow/TacticalActionPanel.tsx` (+ `TacticalActionWindow.tsx`
   if needed) - the action panel does not show an invasion body; it stays out of the way while the scene is open and
   resumes at production.
3. `frontend/src/domains/invasion/InvasionDefenderPanel.tsx`, `frontend/src/pages/GameMapPage.tsx` - involved network
   seats see the scene; mounts adjusted.
4. `frontend/src/domains/invasion/InvasionPanelBody.tsx`, `InvasionPlanetCard.tsx` - landing target picked inside the
   scene (planet card click / drag) with the same one-confirm flow.
5. Tests: `InvasionOverlay.test.tsx`, `InvasionPanelBody.test.tsx`, `InvasionDefenderPanel.test.tsx`,
   `TacticalActionWindow.test.tsx` updated; new case "tactical invasion opens the scene; ground combat returns to it".
6. `frontend/e2e/tactical-flow.e2e.ts`, `frontend/e2e/flowBudget.ts` (labels only), `frontend/e2e/audit/windows.audit.ts`
   - the flow walks the scene; budget numbers unchanged.

## Done when

- While the invasion or battle scene is open the action panel is not rendered (no pill); it returns at production.
- Full invasion (bombardment, two planets, PDS defense, ground combat) runs in the invasion scene -> battle scene ->
  back to the invasion scene -> finish -> production in the action panel; simple invasion uses the same scene.
- Firmament landing case from T-0661 still works in the scene.
- `flowBudget.json` unchanged and `npm run e2e:flow` green; Vitest green; `### Anti-vacuity` for the new scene test.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/invasion src/domains/game-shell/components/TacticalActionWindow src/pages e2e
npx vitest --run src/domains/invasion src/domains/game-shell/components/TacticalActionWindow src/domains/production
npm run e2e:flow
```

## Out of scope

- Visual design of the scene and the scene-to-battle transition (T-0666); backend; production panel.

## Result

Changed files:
- `frontend/src/domains/invasion/InvasionOverlay.tsx` - now the single fullscreen invasion scene for tactical
  invasions and component invasions: keeps the framed scene shell/header/backdrop/Hide and hosts
  `InvasionPanelBody`; removed the duplicated invasion logic and the duplicate five-phase pill row; gating uses
  the shared `invasionInvolved` predicate (no `inTacticalStep` return), so attackers, involved defenders and the
  Speaker see the same scene while spectators/bystanders see nothing; component-trivial skip kept; invalidation
  effect guarded per game-state object for StrictMode.
- `frontend/src/domains/invasion/InvasionPanelBody.tsx` - one body for tactical, simple and component invasions;
  landing target is picked inside the scene on the planet cards (`onPickPlanet`) with the armed unit chips
  draggable onto cards; removed `useMapPick` and the duplicate body invalidation effect; T-0661 stage-clear /
  server-derived owed-advance logic untouched and still tested.
- `frontend/src/domains/invasion/InvasionPlanetCard.tsx` - click on the planet card lands one armed unit (ignores
  clicks on its buttons); drag/drop, `+ / -` and "All here" unchanged.
- `frontend/src/domains/invasion/InvasionDefenderPanel.tsx` - deleted; the defender aside is replaced by the same
  fullscreen scene in `InvasionOverlay`.
- `frontend/src/domains/game-shell/components/TacticalActionWindow/TacticalActionWindow.tsx` - returns null (no
  panel, no fold pill) while `activeInvasion` or `activeCombat` is open; returns in its fixed place when the scene
  ends.
- `frontend/src/domains/game-shell/components/TacticalActionWindow/TacticalActionPanel.tsx` - no longer renders
  `InvasionPanelBody`; also null while a scene is open; at the resolved INVASION step shows the resolved note so
  the footer Next step leads to production.
- `frontend/src/pages/GameMapPage.tsx` - removed the `InvasionDefenderPanel` mount; `InvasionOverlay` is the one
  invasion scene mount.
- Tests: `InvasionOverlay.test.tsx` (component scene, tactical scene under StrictMode/no duplicate dialog or
  invalidation, ground battle return to scene, trivial component skip), `InvasionDefenderPanel.test.tsx` (now
  drives `InvasionOverlay` for network defender/Speaker/attacker, hiding attacker-only controls, spectator and
  bystander nothing), `InvasionPanelBody.test.tsx` (planet card clicks instead of map pick; all T-0661 cases
  kept), `InvasionPlanetCard.test.tsx` (actions shape), `TacticalActionWindow.test.tsx` (panel hidden in space
  combat / invasion / ground combat with no fold pill, returns with resolved note and Next step).
- `frontend/e2e/tactical-flow.e2e.ts` - walks the fullscreen invasion scene: bombardment, planet-card landing
  clicks, Space Cannon Defense, battle return, Establish Control, close and production; budget numbers unchanged.
- `frontend/e2e/flowBudget.ts` - scene steps (battle + invasion sub-steps) excluded from the panel-position
  check; labels/comment updated, budget file untouched.
- `frontend/e2e/audit/windows.audit.ts` - reviewed: its `activeInvasion` marker
  `[data-fullscreen-overlay][aria-label^='Invasion of ']` already matches the restored scene (no edit needed).

QA (in `frontend/`):
- `npx tsc --noEmit -p tsconfig.app.json` -> TypeScript: No errors found.
- `npx eslint src/domains/invasion src/domains/game-shell/components/TacticalActionWindow src/pages e2e` ->
  ESLint: No issues found.
- `npx vitest --run src/domains/invasion src/domains/game-shell/components/TacticalActionWindow
  src/domains/production` -> PASS (163) FAIL (0).
- `npm run e2e:flow` -> 1 passed (1.6m); all click budgets at slack 0 and `flowBudget.json` unchanged
  (`INVASION_BOMBARDMENT 3`, `INVASION_COMMIT 5`, `INVASION_SPACE_CANNON_DEFENSE 1`,
  `INVASION_GROUND_COMBAT 6`, `INVASION_ESTABLISH 1`, `INVASION_CLOSE 1`); panel `(20,164)` constant on
  `ACTIVATION -> MOVE_SHIPS -> SPACE_CANNON_OFFENSE -> INVASION_CLOSE -> PRODUCTION`, `-` on scene steps.
- Skipped: backend QA (frontend-only scope); full `npm run e2e` suite and windows audit (not in ticket QA).
- Open questions: none.

### Anti-vacuity

1. Restored the old tactical guard (`gameState?.tacticalStep === "INVASION"` -> return null) in
   `InvasionOverlay.tsx` (edit tool only), ran
   `npx vitest --run src/domains/invasion/InvasionOverlay.test.tsx src/domains/invasion/InvasionDefenderPanel.test.tsx`
   -> 7 failed / 2 passed:
   - `InvasionOverlay.test.tsx:195` "opens the fullscreen scene for a tactical-action invasion too":
     `TestingLibraryElementError: Unable to find an accessible element with the role "dialog" and name
     /^Invasion of /`.
   - `InvasionOverlay.test.tsx:215` "returns to the tactical invasion scene after the ground battle closes":
     same missing dialog error.
   - `InvasionDefenderPanel.test.tsx:388`, `:424`, `:472` (remote defender, attacker-only controls, turn
     player scene): `AssertionError: expected null not to be null` at `expect(scene()).not.toBeNull()`.
   Restored the guard and re-ran: both files passed.
2. Disabled the scene-open returns in `TacticalActionWindow.tsx` and `TacticalActionPanel.tsx`
   (`false && (...)` temp) and ran `npx vitest --run
   src/domains/game-shell/components/TacticalActionWindow/TacticalActionWindow.test.tsx` -> 3 failed / 16
   passed, including `TacticalActionWindow.test.tsx:246` (panel still rendered in battle / invasion / ground
   combat instead of `tacticalWindow()` null). Restored both returns and re-ran: green.
3. Emptied `onPickPlanet` staging in `InvasionPanelBody.tsx` (temp no-op) and ran
   `npx vitest --run src/domains/invasion/InvasionPanelBody.test.tsx` -> 5 failed / 7 passed, including
   `InvasionPanelBody.test.tsx:450` `getByRole("button", { name: /^Land 1 unit$/ })` not found after clicking
   the Horizon planet card (no unit staged). Restored the bump hunk and re-ran all final QA green above.

### Attempt 2 (reviewer CHANGES_REQUESTED - manual Start invasion unreachable)

Addressed:
- BLOCKER - manual "Start invasion" restored where the active player can reach it: `TacticalActionPanel.tsx`
  now renders the `Start invasion` button (calling `useInvasionActions().begin`) when
  `tacticalStep === "INVASION"`, `activeInvasion == null` and `invasionResolved !== true` - the blocked-entry
  state from `src/core/tactical.py:494-497` (pending window / reaction pause / held play). It never auto-starts
  (no effect); clicking begins the invasion, `activeInvasion` becomes non-null, the action panel hides and the
  fullscreen scene opens. The footer `Next step` is hidden in that state so it cannot skip a landable/bombardable
  invasion. `tacticalSteps.ts` INVASION prompt no longer says "Nothing to land here" when the invasion is not
  open yet; it says "An invasion can start here. Start it to bombard or land ground forces." (resolved state
  keeps "Invasion resolved. Go on to the next step." and the panel resolved note).
- New `frontend/src/domains/invasion/InvasionStart.test.tsx` mounts the real `TacticalActionWindow` +
  `InvasionOverlay` together (no mocked body, real mount gating):
  - blocked entry (`tacticalStep=INVASION`, `activeInvasion=null`, `invasionResolved=false`) -> Start button
    visible, no `Next step`, no "Nothing to land here", no auto-start (`begin` not called after a tick), click
    -> `begin` called once -> action panel gone and invasion scene dialog open;
  - resolved state (`activeInvasion=null`, `invasionResolved=true`) -> no Start button, resolved note shown,
    no scene.
- NIT - updated the drifted Anti-vacuity line refs in the Attempt 1 record to `InvasionOverlay.test.tsx:195,215`
  and `TacticalActionWindow.test.tsx:246`.

Changed files (Attempt 2):
- `frontend/src/domains/game-shell/components/TacticalActionWindow/TacticalActionPanel.tsx` - `Start invasion`
  control (`begin`), hides footer `Next step` while the manual start is offered.
- `frontend/src/domains/game-shell/components/TacticalActionWindow/tacticalSteps.ts` - blocked-start INVASION
  prompt.
- `+frontend/src/domains/invasion/InvasionStart.test.tsx` - two real-mount gating tests (blocked start ->
  scene opens; resolved case keeps note).
- `docs/tickets/T-0665-tactical-invasion-in-fullscreen-scene.md` - this record.

QA (in `frontend/`):
- `npx tsc --noEmit -p tsconfig.app.json` -> TypeScript: No errors found.
- `npx eslint src/domains/invasion src/domains/game-shell/components/TacticalActionWindow src/pages e2e` ->
  ESLint: No issues found.
- `npx vitest --run src/domains/invasion src/domains/game-shell/components/TacticalActionWindow
  src/domains/production` -> PASS (165) FAIL (0).
- `npm run e2e:flow` -> 1 passed (1.5m); all click budgets at slack 0 and `flowBudget.json` unchanged
  (invasion 3/5/1/6/1/1); panel `(20,164)` constant on
  `ACTIVATION -> MOVE_SHIPS -> SPACE_CANNON_OFFENSE -> INVASION_CLOSE -> PRODUCTION`, `-` on scene steps.
- Skipped: backend QA (frontend-only scope); full `npm run e2e` suite and windows audit (not in ticket QA).
- Open questions: none.

### Anti-vacuity (Attempt 2)

1. Temporarily disabled the manual-start condition in `TacticalActionPanel.tsx`
   (`canStartInvasion = false && ...`, edit tool only), ran
   `npx vitest --run src/domains/invasion/InvasionStart.test.tsx` -> 1 failed / 1 passed:
   - `InvasionStart.test.tsx:251` test failed at `:262` (`within(win).getByRole("button", { name: /Start
     invasion/ })` not found; the panel rendered `Next step` instead).
   Restored the condition and re-ran: `InvasionStart.test.tsx` 2/2 passed.
2. Temporarily restored the old blocked-start prompt `"Nothing to land here. Go on to the next step."` in
   `tacticalSteps.ts` (edit tool only), ran `npx vitest --run src/domains/invasion/InvasionStart.test.tsx` ->
   1 failed / 1 passed:
   - `InvasionStart.test.tsx:251` test failed at `:267`
     `expect(screen.queryByText(/Nothing to land here/)).toBeNull()` -
     `AssertionError: expected <p class="_prompt_b34143" ...>Nothing to land here. Go on to the next step.</p>
     to be null`.
   Restored the new prompt and re-ran: `InvasionStart.test.tsx` 2/2 passed, final QA above green.

### Attempt 3 (reviewer CHANGES_REQUESTED - server `invasionPossible` signal)

Addressed:
- BLOCKER - server signal `invasionPossible` added next to `invasionResolved` in `src/api/web_game.py`
  (`_build_game_state`): true only when `tacticalStep == INVASION`, no invasion object, not resolved, and the
  core `invasion.is_empty_step(state, registry, grid)` says there is landable/bombardable work; false for the
  empty step kept alive by a pause. View-only (no state/save field). Frontend `GameState` type carries the
  optional field. `canStartInvasion` is gated on `invasionPossible === true` (plus `ownTurn` / not resolved);
  empty step keeps `Next step` + the resolved-style note and the "Nothing to land here" prompt; blocked startable
  state keeps the manual `Start invasion` control and never shows "Nothing to land here". `tacticalSteps.ts`
  `StepContext` carries `invasionPossible` so the prompt distinguishes startable vs empty.
- SHOULD_FIX (b) - `TacticalActionPanel` gates the Start control to the active player via `useOwnActiveTurn`
  (same seat helper used by the auto-continue module); test renders the panel directly for a network defender
  and a network spectator seat (Start absent) and the active seat (Start enabled).
- SHOULD_FIX (c) - Start button is disabled while `lockReason(ctx, null)` is non-null (reaction pause, held play,
  own offer, open window) with the lock reason as title; pause-closes test added.
- Tests: `InvasionStart.test.tsx` wraps the Start and pause tests in `StrictMode` (one `begin`), adds the
  pause-set -> disabled -> cleared -> enabled -> click -> one `begin` transition, empty/resolved note/Next
  coverage, and the second-mount network seat gating case. `tests/test_web_data.py` adds
  `test_web_data_invasion_possible_field_is_view_only` (empty false, ground-in-space true, raw `/state` has no
  such field).

Changed files (Attempt 3):
- `src/api/web_game.py` - `invasionPossible` additive view field via `invasion.is_empty_step`.
- `tests/test_web_data.py` - empty/possible web-data test + raw-state view-only assertion.
- `frontend/src/entities/data/types.ts` - optional `invasionPossible` field on `GameState`.
- `frontend/src/domains/game-shell/components/TacticalActionWindow/TacticalActionPanel.tsx` - `invasionPossible`
  gate, `useOwnActiveTurn` seat gate, disabled while `lockReason(ctx, null)`, resolved-style note for
  empty/resolved states.
- `frontend/src/domains/game-shell/components/TacticalActionWindow/tacticalSteps.ts` - `invasionPossible` in
  `StepContext`; INVASION prompt distinguishes startable vs empty.
- `frontend/src/domains/game-shell/components/TacticalActionWindow/tacticalSteps.test.ts` - fixture field.
- `frontend/src/domains/invasion/InvasionStart.test.tsx` - StrictMode, pause transition, empty/resolved note,
  defender/spectator second-mount gate.
- `docs/tickets/T-0665-tactical-invasion-in-fullscreen-scene.md` - scope extension + this record.

QA (frontend/):
- `npx tsc --noEmit -p tsconfig.app.json` -> TypeScript: No errors found.
- `npx eslint src/domains/invasion src/domains/game-shell/components/TacticalActionWindow src/pages e2e` ->
  ESLint: No issues found.
- `npx vitest --run src/domains/invasion src/domains/game-shell/components/TacticalActionWindow
  src/domains/production` -> PASS (167) FAIL (0).
- `npm run e2e:flow` -> 1 passed (1.5m); all click budgets at slack 0 and `flowBudget.json` unchanged
  (invasion 3/5/1/6/1/1); panel `(20,164)` constant on
  `ACTIVATION -> MOVE_SHIPS -> SPACE_CANNON_OFFENSE -> INVASION_CLOSE -> PRODUCTION`, `-` on scene steps.

QA (repo root):
- `uv run pytest -q tests/test_web_data.py tests/test_invasion.py tests/test_invasion_api.py` -> 97 passed.
- `uv run ruff check src/api/web_game.py tests/test_web_data.py` -> No issues found.
- `uv run mypy src/api/web_game.py` -> No issues found.
- Skipped: full backend suite / full e2e suite / windows audit (not in ticket QA).
- Open questions: none.

### Anti-vacuity (Attempt 3)

1. Temporarily replaced `not invasion.is_empty_step(...)` with `and True` in `web_game.py` (edit tool only), ran
   `uv run pytest -q tests/test_web_data.py -k "invasion_possible"` -> 1 failed:
   `tests/test_web_data.py:501: assert gs["invasionPossible"] is False` (`AssertionError: assert True is False`).
   Restored the core predicate and re-ran the full backend QA: 97 passed.
2. Temporarily dropped `ownTurn &&` from `canStartInvasion` in `TacticalActionPanel.tsx`, ran
   `npx vitest --run src/domains/invasion/InvasionStart.test.tsx` -> 1 failed / 3 passed:
   `InvasionStart.test.tsx:403` (defender-seat second mount still rendered `Start invasion`). Restored and
   re-ran: 4/4 passed.
3. Temporarily removed `|| actionLock !== null` from the Start button `disabled`, ran the same file -> 1 failed /
   3 passed: `InvasionStart.test.tsx:328` `expect(start).toBeDisabled()` (button enabled during reaction pause).
   Restored and re-ran: 4/4 passed.
4. Temporarily dropped `gameState?.invasionPossible === true` from `canStartInvasion`, ran the same file -> 1
   failed / 3 passed: `InvasionStart.test.tsx:360` (empty no-work state offered `Start invasion` instead of the
   Next + resolved-style note). Restored and re-ran: 4/4 passed; final frontend + backend QA above green.
