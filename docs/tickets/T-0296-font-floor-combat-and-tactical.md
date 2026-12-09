---
id: T-0296
title: No text under 12 px in combat, invasion, movement, exploration and the game shell
status: open
owner: designer
scope: frontend
created: 2026-12-09
---

## Goal

Battle, invasion, Space Cannon, movement and exploration windows, the hand dock, turn controls and the other
game-shell panels show no text under 12 px, and nothing overflows or gets clipped because the text grew.

## Context

- User decision 2026-12-09: minimum 12 px for UI text everywhere. Tokens are raised by T-0295 (this ticket starts
  after it); this ticket fixes the hard-coded sizes.
- Exempt (same rule in T-0295..T-0299): text in the zoomable map world, `pages/Dev*`, text baked into an image.
  A kept literal carries `/* font-floor-exempt: <reason> */` on the same line - T-0299's guard reads that marker.
- Hard-coded sizes under 12 px (`file:line`, 2026-12-09):
  - `frontend/src/domains/battle/BattleOverlay.module.css:131,276,877,1365,1936,1960,2045,2806,2891,2912,3999,4089,4369`
  - `frontend/src/domains/battle/BattleRelicTools.module.css:37,43,69`
  - `frontend/src/domains/invasion/InvasionOverlay.module.css:107,121,251,294,321,564,674,717,1496,1514`
  - `frontend/src/domains/invasion/InvasionStepPanel.module.css:9,32`; `CustodiansClaim.module.css:35`
  - `frontend/src/domains/movement/MoveRouteBox.module.css:148,157,218,230,237,261`; `MoveUnitPicker.module.css:105,188`;
    `FlightPlanList.module.css:40,128`; `RouteUnitChip.module.css:66`
  - `frontend/src/domains/exploration/ExplorationOverlay.module.css:100,210,287`
  - `frontend/src/domains/game-shell/components/SpaceCannonStepPanel.module.css:34,85,128,145,161,192,213,275,321,353,403,422,442,551,588,634`
  - `.../game-shell/components/TacticalActionWindow/TacticalActionWindow.module.css:135,196,203,211`
  - `.../game-shell/components/BottomHandDock/BottomHandDock.module.css:114,279,380`; `BoostsButton.module.css:7,46,65`;
    `HoldControls.module.css:133`
  - `.../game-shell/components/TurnControls/ReactionSettings.module.css:13,64,101,115`; `TurnControls.module.css:415,521`;
    `TransactionModal.module.css:593`
  - `.../game-shell/components/ResourceBar/ResourceBar.module.css:58,124`; `HistoryPanel.module.css:74`;
    `StatusPhasePanel/StatusPhasePanel.module.css:106`; `TryUnitDecalsSidebar/parts/DiscordCommands.tsx:13`
  - Also look for `em`/`rem` sizes that compute under 12 px (the sweep measured 10.83 px "Waiting for
    reactions...", 11.5 px production counters) and inline `fontSize` in `.tsx` of these folders.
- The morning screenshots of these windows: `fuzz_reports/windows/shots_2026-12-09_0857/` (sheets in
  `fuzz_reports/windows/sheets_2026-12-09_0857/`, sheets 01-03, 06, 07, 09, 10, 16, 17, 19). Known clipping there:
  battle summary under "Close battle" (sheet 19), retreat column cut at the bottom (sheet 02) - do not make them
  worse; fixing them is a later ticket.
- One-window check: `cd frontend && npx playwright test -c e2e/audit/playwright.audit.config.ts --grep "activeCombat"`
  (test titles contain the window key: `activeCombat`, `activeInvasion`, `SPACE_CANNON`, `activeExploration`,
  `tacticalStep`, `heldPlay`...). It writes `fuzz_reports/windows/shots/` + a JSON sidecar with the `no-tiny-font`
  and `no-clipped-text` results.

## Steps

1. Each file in `## Context` - every size under 12 px becomes a type-role variable from
   `frontend/src/styles/typography.css` (`--text-data` or larger) or a literal of at least 12 px; keep hierarchy
   with weight / tracking / case / colour. Exempt text gets the marker.
2. Fix the layout where the bigger text no longer fits (padding, min-width, wrapping) - no ellipsis added to
   text that used to be whole.
3. Run the one-window check for `activeCombat`, `activeInvasion`, `SPACE_CANNON`, `activeExploration`,
   `tacticalStep` and `heldPlay`; `no-tiny-font` must pass in these windows (a failure from a file another ticket
   owns is listed, not fixed) and `no-clipped-text` must not get worse than the morning sidecars.

## Done when

- No size under 12 px left in the folders listed, except marked exemptions.
- The one-window check shows `no-tiny-font` green for the listed keys at 1366 and 1920 (or the remaining
  offenders are in files owned by T-0297/T-0298).

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/battle src/domains/invasion src/domains/movement src/domains/exploration src/domains/game-shell
npx vitest --run src/domains/battle src/domains/invasion src/domains/movement src/domains/exploration src/domains/game-shell
npm run build
npx playwright test -c e2e/audit/playwright.audit.config.ts --grep "activeCombat|activeInvasion|SPACE_CANNON|activeExploration|tacticalStep"
```

## Out of scope

- Files of T-0297 / T-0298, `frontend/src/ds/**`, `frontend/src/styles/**`.
- Window overlap / stacking and the clipping listed in T-0294 (separate fix tickets after T-0294).
- Trailer files (`frontend/trailer/**`, `docs/trailer/**`).
