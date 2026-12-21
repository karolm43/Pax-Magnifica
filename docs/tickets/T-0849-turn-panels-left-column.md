---
id: T-0849
title: Strategy card zone and turn action panel move to the left column for good
status: done
owner: designer
scope: frontend
created: 2026-12-21
---

## Goal

The player's strategy card(s) and the turn action panel (end turn, pass, strategic action ...) always live on
the left side of the screen. The right side is left to the Decisions column and the Events (Activity) rail, so
opening Events no longer squeezes the turn controls. The left side stays tidy: clock, game state, chat and the
two turn panels share it without overlapping at any supported screen size.

## Context

- Spec: `docs/plans/ui-sound-and-dock.md` (decision D4). The user left the left-column arrangement (including
  whether chat moves, e.g. to the right foot) to the designer.
- Needs T-0847 (dock formulas in `BottomHandDock.module.css` / `cardZoneLayering.test.ts` changed there).
- Panels: `TurnControls.tsx:476-489` (`cardZone`, `data-window-slot="turn-cards"`), `:531-538` (`actionZone`,
  `data-window-slot="turn-actions"`); CSS `TurnControls.module.css:17-29`, `:367-384`; metrics produced at
  `TurnControls.tsx:181-190` (`--hud-right-w`, `--hud-action-top`, `--hud-card-top`) - rename / re-point if the
  meaning changes and fix every consumer: `BottomHandDock.module.css` (dock clear), `HoldControls.module.css:67-70`,
  `domains/strategy/StrategyPrompt.module.css:633,693`, `CapacityModal.module.css:23`,
  `domains/strategy/cards/layout.test.ts:20` (`SIDE_HUD_CLEAR`), `TableRoll.layout.test.ts:37-53`.
- Slots: `frontend/src/styles/windowSlots.css` - left column `--slot-left-w: 300px` (:44), clock (:124-132),
  game-state (:134-147), chat (:153-160), right column `decisions-column` (:215-224), `turn-cards` (:232-237),
  `turn-actions` (:239-244), right inset (:58); slot ids `frontend/src/shared/layout/windowSlots.ts:12-37`.
  Pins: `frontend/src/styles/windowSlots.test.ts` (:52-53 owners, :64-148), `frontend/src/pages/DevSlotsPage.test.tsx`,
  `frontend/src/shared/layout/windowSlots.test.ts:173`.
- Geometric guard: `frontend/e2e/window-slots.e2e.ts` (T-0741, 4 viewports, `?activity=1` included), verdicts
  `frontend/e2e/audit/windowChecks.ts`. Gate row E is red today on "turn-actions covers-hand-dock" at 1920x1080
  with Activity open - this ticket should turn it green.
- Constraints: `docs/UI_DECISIONS.md` (e) window layout (update its column sentence), (f) no jumping,
  (i) viewports 2560x1440 / 1920x1080 / 1366x768; z-index only from `zIndexVariables.css`; nothing covers the top
  bar or the banner slot; the action-column window (`action` / `response`, `--slot-action-x`) still opens right
  of the left column.

## Steps

1. Baseline shots at the three viewports, Activity closed and open, during the action phase (strategy card
   held, turn panel visible) and with the chat open.
2. Layout change in `windowSlots.css` / `TurnControls.module.css` (and the chat slot if the designer moves it);
   re-point the HUD metrics and their consumers.
3. Update the CSS pins and slot tests listed in Context; `docs/UI_DECISIONS.md` (e) column sentence
   ("left = clock, game state, chat, turn cards, turn panel ..." as decided).
4. Run the slot sweep and fix any overlap; verification shots; list checks in `## Result`.

## Done when

- Strategy card zone and turn action panel render in the left column at every viewport, Activity open or not.
- Slot sweep reports no overlap and no cover of the hand dock (row E case above green).
- vitest and tsc green; `UI_DECISIONS.md` (e) matches the new columns.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/styles src/domains/game-shell/components/TurnControls src/shared/layout
npx vitest --run src/styles src/shared/layout src/domains/game-shell src/domains/dice src/domains/strategy src/pages
npx playwright test window-slots.e2e.ts
```

## Out of scope

- Turn panel content or behaviour (buttons, flow).
- Hand card look (T-0848), dock tabs (T-0847), the Activity rail itself.

## Progress

- Located the rail-dependent measurement (`TurnControls.tsx:181`) and the independent tactical clearance (`TacticalActionWindow.tsx:64`). Next: capture a seeded Sol action turn using `tactical-flow.e2e.ts:170` and measure the hand.
- First capture hit the first-action guide over Events (`t0849.audit.ts:31`); dismissing the guide for the baseline. Edit permission denied for `docs/UI_DECISIONS.md:51-52`; orchestrator must apply the column sentence.
- Six images generated but setup reactions and guides obscured the hand. Next: clear setup-only offers and use the tips-off flag (`tactical-flow.e2e.ts:481`).
- Rail starts open (`FloatingMapToolbar.tsx:165`); check aria-expanded before toggling. The API deck was redacted, so use known card IDs for actual playable tiles. 1366 initial fan client width 333, 3 whole tiles visible.
- Baseline passed, six PNGs (`fuzz_reports/T-0849/before`), 3/7/7 whole actions at 1366/1920/2560 in both rail states. Implemented the left stack and right chat clearance (`windowSlots.css:63`), updated consumers and CSS pins. Next: geometric sweep, live verification and static QA.
- Initial sweep summary had zero geometry failures, but `window-slots.e2e.ts:260` separately required the chat launcher on the left. Updated that check to measure the right column in client pixels. Next: real-game captures and final QA.
- Verification stopped in the lobby (`fixtures.ts:177`, start screen instead of Start game); retrying solo capture.
- Passed real-table audit. Inspected `fuzz_reports/T-0849/after.png` and measured 7/7 whole actions at 1366 in both states (fan 821 layout px). No visible overlaps; `windowSlots.css:149` caps the game-state scroller, not the inner panel. Next: type, lint, Vitest, final sweep and build (import removed).
- TypeScript and ESLint passed, Vitest 1252/1252 including HUD and AppModal tests. Next: final sweep (`window-slots.e2e.ts:260`) then build.
- Sweep passed (2/2; `fuzz_reports/window_slots/summary.json:9` empty failures) and build passed. Ready for review; column documentation remains for the orchestrator.
- Attempt 2: compact laptop cards to 96px with a side grip, tighten action spacing and add the shared More below scroll cue (`TurnControls.tsx:830`, `windowSlots.css:110`). Next: verify current/next rows, tools, hint and dock via live browser geometry.
- Attempt 2 captures passed six geometry checks, inspected contact sheet and `fuzz_reports/T-0849/left.png`. At 1366 the next row ends at y323 inside the frame ending y345, controls y445–709 with tools through y667 and hint through y688, overflow 0. Next: QA including new scroll test (`TurnControls.test.tsx:175`).
- Attempt 2 TypeScript and lint clean; 1261/1261 Vitest tests passed including scroll cue. Next: `window-slots.e2e.ts:172` and build for the new DS import.
- Attempt 3: `FoldTab.module.css:23` has only two corner positions plus the tactical upper row. Plan: put the phase and turn tabs side by side under that row. First verify both regression tests fail with the prior behaviour (`TurnControls.tsx:830`, `windowSlots.css:166`).
- Both focused tests failed as expected without the cue and with the old right edge. Restored both; changed fold slots, enabled three-card shrinking (`TurnControls.module.css:86`), updated placeholders (`DevSlotsPage.tsx:85`) and removed dead markers. Next: measure three-card bounds, areas tabs and decision budget, then QA.
- Two Chromium capture checks passed. Verified three-card slots inside the column and the phase/turn tabs at x16–194 and 198–376 (`FoldTab.module.css:24`). Measured decision height 606.5 vs 151.4 client px (`/dev/slots?activity=1` at 1366). Next: static checks and expanded Vitest, then slot sweep.
- TypeScript and ESLint clean, Vitest 1403/1403 including the two previously failing tests and three-card pin. Next: final sweep with updated `DevSlotsPage.tsx:85` and build.
- Build and diff passed. Sweep caught the entrance 2px into the reserved band at 2560 with Activity. Bounded the 18px rise by the slot gap (`TurnControls.module.css:679`) and added a regression pin; no guard or wait changes. Next: focused checks and rerun sweep.

## Result

- `windowSlots.css` and `TurnControls.{tsx,module.css}`: left clock, scrolling game state, strategy cards and turn actions; right Decisions above chat, beside Events. The action column still starts at `--slot-action-x`. Narrow decisions stop above the turn stack. No changes to slot IDs, saved positions, or overlap exceptions.
- Repointed `useHudMetric`, BottomHandDock, HoldControls, FloatingMapToolbar, TableRoll, StrategyPrompt, strategy/cards/index and CapacityModal; updated ChatPanel and AbilityPrompts comments. Updated windowSlots, cardZoneLayering, TableRoll.layout, FloatingMapToolbar, useHudMetric and strategy layout tests plus `e2e/window-slots.e2e.ts` (launcher now in the right column).
- Real Chromium Sol action turn, two strategy cards, chat and hand open: at 1366 the fan grew from 333 to 821 layout px, **3 to 7 complete action cards** in both Events states. Seven visible at both larger sizes. Dock remains centred, 300 px floor, 176 px tray and original 78×146 tile rules.
- Before: `fuzz_reports/T-0849/before/1366x768-closed.png`, `fuzz_reports/T-0849/before/1366x768-open.png`, `fuzz_reports/T-0849/before/1920x1080-closed.png`, `fuzz_reports/T-0849/before/1920x1080-open.png`, `fuzz_reports/T-0849/before/2560x1440-closed.png`, `fuzz_reports/T-0849/before/2560x1440-open.png`.
- After: `fuzz_reports/T-0849/after/1366x768-closed.png`, `fuzz_reports/T-0849/after/1366x768-open.png`, `fuzz_reports/T-0849/after/1920x1080-closed.png`, `fuzz_reports/T-0849/after/1920x1080-open.png`, `fuzz_reports/T-0849/after/2560x1440-closed.png`, `fuzz_reports/T-0849/after/2560x1440-open.png`. Contact sheets: `fuzz_reports/T-0849/before.png`, `fuzz_reports/T-0849/after.png`.
- QA: `tsc --noEmit -p tsconfig.app.json`, ESLint and `git diff --check` clean; Vitest 165 files / 1252 tests passed; Playwright `window-slots.e2e.ts` 2 passed (8149/5349, 24 combinations, zero geometry failures, only expected 1280 clamps); `npm run build` passed with chunk-size warning. Backend and unrelated e2e skipped (frontend layout only).
- **Orchestrator action required**: edit permission denied for `docs/UI_DECISIONS.md:51-52`. Replace the column sentence with “2026-12-19, T-0740; updated T-0849): left = clock, game state, strategy cards and turn actions; next = action / response with the route box at its foot; centre = decision and status panel; right = Decisions column above chat, beside the Events rail.”

### Attempt 2

- `windowSlots.css`, `TurnControls.module.css`, `TurnControls.tsx` and `TurnControls.test.tsx`: compact cards with side grip on short screens, tighter action rows, shared DS More below affordance for overflow and an ARIA scroll test.
- Replaced all six after PNGs listed above. Inspected `fuzz_reports/T-0849/after.png` and the native-scale crop `fuzz_reports/T-0849/left.png`. Both Events states at 1366: game-state frame y133–345 (next player ends y323), cards y359–440, actions y445–709 (Skip row ends y667, hint y688), 59 px to viewport bottom. At 1920 and 2560 the panel ends at y1010 and y1364. Browser assertions passed for all six: ordered bounds, zero turn-panel scroll overflow, chat and actions clear of hand, 7 whole action cards.
- TypeScript, ESLint and diff check passed. Vitest 1261/1261 (165 files); Playwright slot sweep 2/2 on 8149/5349; production build passed with chunk-size warning. No backend or unrelated e2e. Orchestrator owns the UI_DECISIONS update.

### Attempt 3

- `FoldTab.tsx` / `.module.css`, GameStatePanel, TacticalActionWindow and TurnControls: phase and turn share the left foot (x16–194 and 198–376 at 1920), tactical sits above them. Verified the tab opens its stack. Screenshots: `fuzz_reports/T-0849/areas-1920x1080.png`, `fuzz_reports/T-0849/areas-open-1920x1080.png`.
- Three held cards now shrink inside the same 300px column. Checked all three bounds in Chromium at 1366 and 1920, including the compact grip (`fuzz_reports/T-0849/three-1366.png`, `fuzz_reports/T-0849/three-1920.png`). Added CSS pin and fold-slot assertion. Updated DevSlotsPage fixtures, removed the unused transaction marker and refreshed layout comments.
- Height trade-off: at 1366×768 `/dev/slots` the decision box measures 606.5 client px high without Events and 151.4 with `?activity=1` (455.1 px less); it clears the clock and turn stack by scrolling internally.
- QA: TypeScript, ESLint, diff and build passed (chunk-size warning). Expanded Vitest 1403/1403; after the sweep exposed a transient 2px incursion at 2560, capped `zoneRise` at the slot gap and reran focused lint and Vitest (11/11 including the new entrance pin). Final Playwright `window-slots.e2e.ts` 2/2, no geometry failures, ports 8149/5349. Two additional Chromium capture tests passed. No backend or unrelated e2e.

### Anti-vacuity

- Removed `MoreBelowAnchor` temporarily: `TurnControls.test.tsx` failed to find the accessible “More below” button. Restoring it passed the cue, scroll and dismissal checks.
- Restored `right: var(--slot-right-inset)` temporarily for turn-cards: `windowSlots.test.ts` failed on the missing `left: var(--slot-left-x)`. Both focused tests were red together and green after restoring the implementation.

### Orchestrator close

- `docs/UI_DECISIONS.md` (e) column sentence applied by the orchestrator (the 'Orchestrator action required' notes above are resolved).
- Opus shot check: OK (fuzz_reports/T-0849/after/1366x768-open.png, 1366x768-closed.png, 1920x1080-closed.png, areas-1920x1080.png) - left column fits 768 px, 7 hand cards at 1366, chat right, fold tabs left foot.
