---
id: T-0849
title: Strategy card zone and turn action panel move to the left column for good
status: open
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
