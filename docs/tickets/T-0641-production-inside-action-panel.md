---
id: T-0641
title: Production lives in the action panel - same place as the rest of the tactical action, one finish button
status: done
owner: builder
scope: frontend
created: 2026-12-16
---

## Goal

When my tactical action reaches production, the action panel (already on screen since activation) shows the
production body - unit grid, cost, payment - instead of a fullscreen production window. One button ("Produce and
end action", or "End action" when I build nothing) finishes; there is no second "Finish action" next to a step-box
"End action now". Productions granted outside a tactical action (strategy secondaries, abilities) open the same
panel frame in the same place, so production always looks the same.

## Context

- User decision 2026-12-16: "one panel that changes" (`docs/UI_DECISIONS.md` (a) after T-0637); fluid flow (g).
- Today: fullscreen `frontend/src/domains/production/ProductionOverlay.tsx` (`GameMapPage.tsx:325`,
  `ProductionOverlay.tsx:395`, `:956-997`), header `:413-419` repeating the step name, own selection state `:93`
  (`manual` / `setManual`), payment `:171-173`, planet cards `:645-668`, "Skip production" / "Finish production"
  `:899`, "Finish action" `:903-912`; the step box shows no body for `PRODUCTION` (`TacticalActionPanel.tsx:209-213`)
  but still has "End action now" (`:257-270`). Hide-to-pill: `:940-972` ("Open production", `usePillTray`).
- The private ds import (`@/ds/FullscreenWindow.module.css`, HOOK-CANDIDATE, T-0631) disappears from production
  once it no longer is a fullscreen scene - say so in `## Result`; T-0631 keeps only technology.
- Planet payment from the hand dock (T-0589) will register the production selection - keep the selection state and
  its toggle function in one place so T-0589 can hook it (`paymentBridge`).
- Backend unchanged: same production routes and payloads; reuse the existing hooks.
- Panel host: `TacticalActionWindow.tsx` / `TacticalActionPanel.tsx`; the panel keeps its anchor corner (T-0638
  position rule) and may grow for the unit grid. Granted productions mount the same frame component, not a second
  frame.
- Runs after T-0640 (same panel files) and T-0565 (done).

## Steps

1. Split `ProductionOverlay.tsx` into a `+frontend/src/domains/production/ProductionPanelBody.tsx` (grid, cost,
   payment, one finish button) and a thin host for granted productions that renders the body inside the action
   panel frame.
2. `TacticalActionPanel.tsx` - render `ProductionPanelBody` for `PRODUCTION`; remove "End action now" while the
   production body owns the step (its finish button ends the action).
3. `GameMapPage.tsx` - no fullscreen production mount for tactical production; granted productions use the panel
   frame. The hide-to-pill behaviour stays only if the panel can be minimised as a whole (keep the pill key).
4. Tests in `frontend/src/domains/production/` migrated to the body (same roles and names where the control is
   the same); one test: tactical production shows one finish control.
5. Lower the T-0638 budget for production; enable the position assertion for production; `npm run e2e:flow` green.

## Done when

- Tactical and granted productions run in the action panel frame at a fixed anchor; one finish control; production
  clicks lower than the T-0638 baseline (both numbers in `## Result`).
- Existing production tests green after migration; `e2e:flow` green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/production src/domains/game-shell/components/TacticalActionWindow src/pages
npx vitest --run src/domains/production src/domains/game-shell/components/TacticalActionWindow
npm run e2e:flow
npm run build
```

## Out of scope

- Backend, production rules, payment from the hand (T-0589), the panel look (T-0642), the battle scene.

## Result

Changed files:
- `+frontend/src/domains/production/ProductionPanelBody.tsx` - production body split out of the old
  fullscreen window: capacity/producers, unit grid, funds (planets/TG/Auto), order, discounts, one
  finish control (`End action` / `Produce N for C and end action` in tactical production; granted
  production uses the same control as `Skip production` or `Produce N for C`; standalone
  strategy-card production produces then the same control becomes `Finish production`). The
  selection state (`manual`/`setManual`, effective `payment`, `togglePlanet`) stays in one place
  for T-0589 (`paymentBridge`). Also exports `TacticalProductionStep` (fetch + `useAfterDice` +
  producing-seat gate + loading/waiting notes) and `ProducerIcon`. No `time`/rule logic new; engine
  validation unchanged.
- `+frontend/src/domains/production/ProductionPanelBody.module.css` - body styles adapted from the
  old fullscreen skin to the narrow panel (sticky order dock, one-column sections, unit grid
  minmax(240px), planet tile floor unchanged 44px). The fullscreen shell/backdrop/More-below CSS
  is gone.
- `frontend/src/domains/production/ProductionOverlay.tsx` - now only the thin granted-production
  host: mounts the public `ProductionPanelBody` inside the same `ActionPanelFrame`, stays out
  while `TacticalActionWindow` owns the PRODUCTION step, keeps `productionHidden`/Hide ->
  "Open production" pill tray, `data-grant-window` layer over battle, seat gate
  `canActAs(view.playerId)`, spectator hidden.
- `frontend/src/domains/production/ProductionOverlay.module.css` - reduced to the granted
  production layer hook `.overlay[data-grant-window]` (zIndex test) and `.returnPill`; no
  fullscreen skin. Body imports updated in `IntegratedEconomy.tsx` and `TradeConvoysPrompt.tsx`.
- `frontend/src/domains/game-shell/components/TacticalActionWindow/ActionPanelFrame.tsx` (new) -
  the shared action-panel frame (aside + header + body + optional after slot) used by both
  `TacticalActionWindow` and the granted-production host ("same frame component").
- `frontend/src/domains/game-shell/components/TacticalActionWindow/TacticalActionWindow.tsx` -
  renders `ActionPanelFrame`; sets `data-production` while `tacticalStep === "PRODUCTION"` so the
  panel grows to 620px for the unit grid without moving its top-left anchor.
- `frontend/src/domains/game-shell/components/TacticalActionWindow/TacticalActionPanel.tsx` -
  renders `TacticalProductionStep` for PRODUCTION; hides footer primary and "End action now" while
  the production body owns the step; drops the old `setProductionHidden(false)` step effect.
- `frontend/src/domains/game-shell/components/TacticalActionWindow/TacticalActionWindow.module.css`
  - `.window[data-production] { width: 620px; }` (anchor left/top unchanged).
- `frontend/src/pages/GameMapPage.tsx` - comment updated only (`ProductionOverlay` mount remains
  for granted productions; tactical production lives in the action panel).
- `frontend/src/domains/production/ProductionPanelBody.test.tsx` (new, from migrated shell/grant
  coverage + new behaviour): one finish control in tactical production, produce + end action in
  one click under StrictMode, empty End action, granted Skip/Produce, standalone Produce then
  Finish production, planet toggle/Auto/exhausted payment, TacticalProductionStep seat gate and
  loading note, CSS floor checks.
- `frontend/src/domains/production/ProductionOverlay.grantLayer.test.tsx` - rewritten for the
  granted host: same frame class + `data-grant-window` above mounted battle, no host mount while
  tactical production owns the step (with or without grant), Hide -> pill tray (shared with a
  minimized AppModal), cannot-act hidden, network seats (foreign grant shows only on the grant
  owner's seat; turn player and Speaker see nothing; spectator sees nothing).
- `frontend/src/domains/production/ProducerIcon.test.tsx` - import moved to `ProductionPanelBody`.
- Removed `frontend/src/domains/production/ProductionOverlay.shell.test.tsx` (the fullscreen scene
  shell / backdrop / More-below tests no longer apply after production left the fullscreen; its
  body checks were migrated above). Production no longer imports `FullscreenWindow`,
  `MoreBelowCue`, `useMoreBelow` or any private `@/ds/*.module.css` (T-0631 keeps only technology).
- `frontend/e2e/tactical-flow.e2e.ts` - production clicks: add Spec Ops + the one
  "Produce ... and end action" button; waits for the Production trail; comment updated so the
  position assertion now explicitly covers production in the panel.
- `frontend/e2e/flowBudget.json` - `PRODUCTION`: 3 -> 2.

Clicks before -> after (`npm run e2e:flow`): `PRODUCTION` **3 -> 2** (all other steps unchanged:
ACTIVATION 2, MOVE_SHIPS 6, SPACE_CANNON_OFFENSE 2, SPACE_COMBAT 8, INVASION_BOMBARDMENT 3,
INVASION_COMMIT 5, INVASION_SPACE_CANNON_DEFENSE 1, INVASION_GROUND_COMBAT 6,
INVASION_ESTABLISH 1, INVASION_CLOSE 1).

QA (in `frontend/`):
- `npx tsc --noEmit -p tsconfig.app.json` - passed (no errors).
- `npx eslint src/domains/production src/domains/game-shell/components/TacticalActionWindow
  src/pages/GameMapPage.tsx e2e/tactical-flow.e2e.ts` - passed (no issues). Ticket QA listed
  `src/pages`; the broader-scope path including the touched page and e2e was run.
- `npx vitest --run src/domains/production src/domains/game-shell/components/TacticalActionWindow
  src/domains/offers src/styles` - 33 files / 232 tests passed.
- `npm run build` - passed (2m49s; only the usual large-chunk warning).
- `npm run e2e:flow` - 2x green after restore (ports :8100/:5273 free before each run, never
  killed): all steps at budget (slack 0), `PRODUCTION 2/2`, panel box `(20,164)` constant for
  every non-battle step (dx=dy=0 on INVASION_CLOSE -> PRODUCTION too; position assertion enabled,
  `PANEL_POSITION_FIXME = false`).
- Skipped: full backend QA (frontend-only scope); full `npm run e2e` suite (other specs untouched).

### Anti-vacuity

Temporarily disabled three production hunks (edit tool only) and ran
`npx vitest --run src/domains/production src/domains/game-shell/components/TacticalActionWindow`:
commented out `await tacticalNextStep()` after tactical produce in `ProductionPanelBody.tsx`, set
`productionOwns = false` in `TacticalActionPanel.tsx`, set `tacticalOwned = false` in
`ProductionOverlay.tsx`. Failures captured:
- `ProductionPanelBody.test.tsx:239` - "produces the order and ends the tactical action in one
  click (StrictMode-safe)": `expected "spy" to be called 1 times, but got 0 times` (`tacticalNextStep`).
- `TacticalActionWindow.test.tsx:245` - "lets the production body own its step: one finish
  control, no footer Finish action or End action now": `expected <button ...>...</button> to be
  null` (footer `Finish action` rendered again).
- `ProductionOverlay.grantLayer.test.tsx:184` - "stays out of the action panel's way during a
  tactical production even with a grant open": `expected <aside ...>...</aside> to be null`
  (the granted host mounted a second frame).
Restored the three hunks, then re-ran: tsc + eslint clean; vitest 33 files / 232 tests passed;
`npm run e2e:flow` passed twice in a row on the restored code.

Open questions / follow-ups for the orchestrator:
- `frontend/e2e/audit/windows.audit.ts:775` still selects
  `[data-fullscreen-overlay][aria-label^='Production in ']` (previously the fullscreen production
  window). It was outside this ticket's ownership and is not in the QA list; the granted
  production frame is now an `aside` with the same `Production in ...` label, no fullscreen
  attribute. The e2e `production_bg.jpg` route stub in `tactical-flow.e2e.ts:429-436` is now
  unused (left untouched per the e2e edit scope).
- `T-0642` owns the visual restyle of the widened production body inside the panel; functional
  layout (sticky order dock, unit grid, planet tile floor) is in place.

### Attempt 2 (reviewer CHANGES_REQUESTED rework - no blocker)

Addressed:
1. SHOULD_FIX - footer while `TacticalProductionStep` waits on a foreign grant: checked the
   backend. `tactical.end_action` calls `_check_can_leave` (`src/core/tactical.py:366`), and
   `_check_can_leave` refuses leaving/ending while a foreign production grant is open through
   `production.foreign_grant_reason` (`src/core/tactical.py:296`; `next_step` does the same at
   `:388`). So the footer primary and "End action now" stay hidden in the waiting state (there is
   no legal footer action), with a comment naming the backend lines in `TacticalActionPanel.tsx`
   and a combined test asserting A's waiting panel has neither button and only the waiting note.
2. SHOULD_FIX - combined-seat tests (`+frontend/src/domains/production/ProductionSeats.test.tsx`,
   mounts `TacticalActionWindow` + `ProductionOverlay` together):
   - (a) grant owner B during A's PRODUCTION: A's turn-player panel shows the waiting note and no
     footer `Finish action` / `End action now`; B (non-turn grant owner) sees exactly one
     `Production in ...` frame with the single `Skip production` control.
   - (b) own grant during own PRODUCTION: served once through `TacticalProductionStep` inside
     the action panel; the grant host stays out (one complementary, no `Production in` frame).
   - (c) host without a seat paying a foreign grant during PRODUCTION: renders the body once in
     the panel, adds a unit and calls `produce` for the foreign faction with the payment; no
     second frame, no `next`/`skip`.
3. SHOULD_FIX - `e2e/audit/windows.audit.ts:773-775`: the production marker now points at the
   new frames (`[data-production][aria-label^='Production in '],
   [data-production][aria-label='Tactical action']`) for both `productionGrant` and
   `tacticalStep`. Removed the now-unused `production_bg.jpg` route stub/comments from
   `e2e/tactical-flow.e2e.ts`. While verifying, the granted-production body had no scroll
   wrapper (unlike the tactical panel): added `grantBody` overflow scroll on the granted frame
   (`ProductionOverlay.tsx` bodyClassName + `ProductionOverlay.module.css`), so controls are
   reachable inside the panel max-height.
4. NIT - `ProductionPanelBody.tsx` comment now says the selection state is *prepared* for the
   T-0589 payment bridge, not wired.
5. NIT - `productionViewKey(view)` includes the grant/standalone mode
   (`playerId@position@grant|standalone|tactical`), used by both the grant host and
   `TacticalProductionStep`; test: grant -> tactical flip at the same position clears the cart
   and returns the body to `End action`.
6. NIT - `run()` now uses a synchronous `busyRef` guard (like `TacticalActionPanel`); test
   dispatches two finish clicks in one `act` batch and asserts one `produce` + one
   `tacticalNextStep`.

Changed files (Attempt 2 additions/changes):
- `frontend/src/domains/production/ProductionPanelBody.tsx` - `busyRef` guard, prepared-not-wired
  comment, exported `productionViewKey` with grant flag, uses it for the body key.
- `frontend/src/domains/production/ProductionOverlay.tsx` - uses `productionViewKey`; granted
  frame body class adds `.grantBody` scroll so its content is reachable.
- `frontend/src/domains/production/ProductionOverlay.module.css` - `.grantBody` scroll rule.
- `frontend/src/domains/game-shell/components/TacticalActionWindow/TacticalActionPanel.tsx` -
  comment citing `src/core/tactical.py:296,366,388` for keeping the footer hidden while waiting.
- `+frontend/src/domains/production/ProductionSeats.test.tsx` - combined panel + grant host
  seat tests (a), (b), (c).
- `frontend/src/domains/production/ProductionPanelBody.test.tsx` - double-click-once test, key
  flip reset test.
- `frontend/e2e/audit/windows.audit.ts` - production marker selectors point at
  `[data-production]` action-panel/grant frames.
- `frontend/e2e/tactical-flow.e2e.ts` - removed unused `production_bg.jpg` route stub.

QA (in `frontend/`):
- `npx tsc --noEmit -p tsconfig.app.json` - passed (no errors).
- `npx eslint src/domains/production src/domains/game-shell/components/TacticalActionWindow
  src/pages/GameMapPage.tsx e2e/tactical-flow.e2e.ts e2e/audit/windows.audit.ts` - passed.
- `npx vitest --run src/domains/production src/domains/game-shell/components/TacticalActionWindow
  src/domains/offers src/domains/invasion src/styles` - 41 files / 272 tests passed.
- `npm run build` - passed (2m06s; only the usual large-chunk warning).
- `npm run e2e:flow` - passed once on final code (ports :8100/:5273 free before the run, never
  killed): all steps at budget, `PRODUCTION 2/2`, panel box `(20,164)` constant with dx=dy=0.
- Windows audit filtered to production (`AUDIT_ONLY=productionGrant-8f01e9bc__official-random-seed1,tacticalStep-PRODUCTION-65d1a5d7__official-random-seed1
  npx playwright test -c e2e/audit/playwright.audit.config.ts windows.audit.ts`, ports free):
  2 passed; sidecar JSON `expected_seen = true` for both shots at 1366 and 1920 (granted
  `Production in Nestphar - Arborec` at 1366/1920 and `Tactical action` production step at
  1366/1920). Recorded layout findings on the granted frame (not run-failing; for the look /
  window-audit lane): 1366 `no-clipped-button` on the tall `Nestphar` planet card and sticky
  `Finish production` inside the 58px scroll viewport (the frame sits at y606 in this save);
  1920 `not-covered` primary action by the GameStatePanel div. `tacticalStep=PRODUCTION` has no
  findings.
- Skipped: full backend QA (frontend-only scope); full `npm run e2e`/`e2e:windows` sweeps.

### Anti-vacuity (Attempt 2)

Temporarily disabled four rework hunks (edit tool only) and ran
`npx vitest --run src/domains/production src/domains/game-shell/components/TacticalActionWindow`:
reverted `busyRef` guard to `if (busy) return`, removed the grant/standalone mode from
`productionViewKey`, set `productionOwns = false` in `TacticalActionPanel`, set
`tacticalOwned = false` in `ProductionOverlay`. Captured 7 failures:
- `ProductionPanelBody.test.tsx:265` - same-tick double click: `expected "spy" to be called 1
  times, but got 2 times` (`produce`).
- `ProductionPanelBody.test.tsx:424` - grant -> tactical key flip: `Unable to find an accessible
  element with the role "button" and name "End action"` (cart survived the flip).
- `ProductionSeats.test.tsx:279` - (a) A's waiting panel showed a footer button again (`expected
  <button ...> to be null`).
- `ProductionSeats.test.tsx:313` - (b) grant host mounted a second aside (`expected <aside ...>
  to be null`).
- `ProductionSeats.test.tsx:339` - (c) grant host mounted a second aside (`expected <aside ...>
  to be null`).
- `ProductionOverlay.grantLayer.test.tsx:184` - host out during tactical production (`expected
  <aside ...> to be null`).
- `TacticalActionWindow.test.tsx:245` - footer `Finish action` reappeared (`expected <button
  ...> to be null`).
Restored the four hunks, then re-ran: tsc + eslint clean; vitest 41 files / 272 tests passed;
build passed; `npm run e2e:flow` passed; production-filtered windows audit 2 passed with
`expected_seen=true`.

Open questions:
- The two windows-audit findings on the granted-production frame (`Nestphar` tall planet card /
  sticky `Finish production` clipped in the short 1366 scroll viewport; `not-covered` at 1920)
  belong to the visual/panel-anchor look work (T-0642 / window-audit follow-up); the audit now
  reaches and shoots production, and the frame scrolls so every control remains reachable.

Orchestrator: reviewer (Muse Ember) attempt 1 CHANGES_REQUESTED (no blocker; waiting-state End action, combined-seat tests, stale audit selector), attempt 2 fixes verified by builder QA (vitest 272, e2e:flow green: PRODUCTION 3 -> 2, panel fixed at (20,164)). Opus shot check FAILED at 1366 and committed anyway by user decision 2026-12-16 (fix moves to T-0642): (1) `fuzz_reports/windows/shots/official/tacticalStep-PRODUCTION-65d1a5d7__official-random-seed1__1366.png` - the wide production panel squeezes the hand dock into a narrow vertical strip mid-screen and the order box overlaps the fleet-pool section; (2) `productionGrant-8f01e9bc__official-random-seed1__1366.png` - granted production shows as an ~80 px strip bottom-left under the hand dock, finish controls out of sight. Known regression until T-0642.
