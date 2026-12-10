---
id: T-0296
title: No text under 12 px in combat, invasion, movement, exploration and the game shell
status: done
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

## Progress

- Done: 101 CSS sizes (`11px`/`11.5px` -> `var(--text-data)`, `var(--text-micro, 10/11px)` fallbacks -> `12px`,
  `BattleOverlay.module.css:861` clamp floor 11 -> 12px), `DiscordCommands.tsx:13` fontSize 11 -> 12.
  `MoveUnitPicker.module.css` card 58 -> 62px, `.zone` max-width 54 -> 58px (planet name keeps its room).
  BOM of `GameStatePanel.module.css` restored after the scripted rewrite.
- QA run 1 green (tsc, eslint, vitest 906, build, audit 145 passed). Sidecars: exploration tiny fixed; new clipping
  on `.unitTag` (`BattleOverlay.module.css:858`, 118 -> 129px floor). Bare `<small>` (UA `smaller` = 10-10.8px):
  `HeldPlayBanner.module.css:48` + 20 `... small` rules -> `max(var(--text-data), 0.8333em)`.
- Remaining offenders outside scope: `shared/ui/ActiveTechs/ActiveTechs.module.css:10` (faction names, Attacker),
  `shared/ui/PlanetCard/PlanetCardCore.module.css:251,305` (res/inf), `tutorial/HelpPopover` "?" (T-0298),
  DecisionFields/DecisionFrame/Production/Strategy/FleetPool/Capacity (T-0297).
- QA run 2 green; Result written.

## Result

Files (all under `frontend/src/domains/`, CSS only plus one inline size):
- Every listed literal `11px`/`11.5px` -> `var(--text-data)` (12 px): battle `BattleOverlay`, `BattleRelicTools`;
  invasion `InvasionOverlay`, `InvasionStepPanel`, `CustodiansClaim`; movement `MoveRouteBox`, `MoveUnitPicker`,
  `FlightPlanList`, `RouteUnitChip`; exploration `ExplorationOverlay`; game-shell `SpaceCannonStepPanel`,
  `TacticalActionWindow`, `BottomHandDock`, `BoostsButton`, `HoldControls`, `ReactionSettings`, `TurnControls`,
  `TransactionModal`, `ResourceBar`, `HistoryPanel`, `StatusPhasePanel`. Hierarchy kept by the existing
  weight/tracking/case/opacity.
- Extra: `var(--text-micro, 10px|11px)` fallbacks -> `12px` (`GameStatePanel`, `TransactionModal`, `TurnControls`,
  `BottomHandDock`, `SpaceCannonStepPanel`); `BattleOverlay.module.css:862` `.unitTag` clamp floor 11 -> 12px;
  `TryUnitDecalsSidebar/parts/DiscordCommands.tsx:13` `fontSize` 11 -> 12.
- Bare `<small>` (UA `font-size: smaller` = 10-10.8 px, e.g. "Waiting for reactions...", tactical planet "1/2"):
  `HeldPlayBanner.module.css:48` -> `var(--text-data)`; 20 `... small` rules without a size ->
  `max(var(--text-data), 0.8333em)` (floor 12 px, keeps larger ones as they were).
- Layout: `BattleOverlay.module.css:859` `.unitTag` max-width floor 118 -> 129px (the morning names fit whole again);
  `MoveUnitPicker.module.css` card 58 -> 62px, `.zone` 54 -> 58px.
- No `font-floor-exempt` markers were needed.

QA (in `frontend/`):
- `npx tsc --noEmit -p tsconfig.app.json` -> No errors.
- `npx eslint src/domains/{battle,invasion,movement,exploration,game-shell}` -> No issues.
- `npx vitest --run` same folders -> 132 files, 906 tests passed (plus `src/styles src/ds`: 39 passed).
- `npm run build` -> built OK (only the existing chunk-size warning).
- `npx playwright test -c e2e/audit/playwright.audit.config.ts --grep "activeCombat|activeInvasion|SPACE_CANNON|activeExploration|tacticalStep|heldPlay"`
  -> 145 passed (17.1 min).

Sidecars vs `fuzz_reports/windows/shots_2026-12-09_0857/` (290 shots, 1366 + 1920):
- `no-tiny-font` failing windows 406 -> 242. `activeExploration` is green at both widths; the
  "Waiting for reactions..." / "You've passed" 10.83 px, tactical "1/2" 10 px and every literal from this
  ticket are gone.
- `no-clipped-text` failing windows 28 -> 28, no shot worse (run 1 had +16 from `.unitTag`, fixed above). The
  known sheet 02/19 clipping is unchanged.
- Remaining `no-tiny-font` offenders, all in files this ticket does not own:
  - T-0298: `domains/tutorial/HelpPopover.module.css:6` - the "?" help button (combat, tactical, strategy).
  - T-0297: `offers/DecisionFields` + `shared/ui/DecisionFrame` ("Choose 1", "Optional", "Agent", "Esc"/"Enter",
    "Show full text", "+1 more"), `offers/HandReactionPrompts` ("Window open now ..."), `production/ProductionOverlay`
    (11/11.5 px counters), `strategy/StrategyPrompt` ("Primary"), `map/FleetPoolWarning`, `map/CapacityModal`.
  - **No ticket owns:** `shared/ui/ActiveTechs/ActiveTechs.module.css:10` (11 px faction name / "Attacker" /
    "Defender" in combat and invasion), `shared/ui/PlanetCard/PlanetCardCore.module.css:251,305` (11 px
    "x res · y inf" in invasion), `shared/ui/ExtraDicePicker/ExtraDicePicker.module.css` (bare `<small>` in a 12 px
    row -> 10 px "Plasma Scoring: 1 unit may roll ...").

### Anti-vacuity

`rg -n "font-size:\s*([0-9]|1[01])(\.\d+)?px|font-size:\s*0\.[0-6]\d*rem|font-size:\s*(smaller|x-small|xx-small)|fontSize:\s*([0-9]|1[01])\b|var\(--text-[a-z]+,\s*([0-9]|1[01])px\)|clamp\(([0-9]|1[01])px" src/domains/{battle,invasion,movement,exploration,game-shell}`
-> 5 hits, none a font size: `BattleOverlay.module.css:897,1063,1064` (`--l`, `width`, `height` clamps) and
`StrategyCardTable.module.css:34,98` (`padding`, `right`). Before: 102 sub-12 px sizes (scanner over
`font-size`/`fontSize`/`font:`). After: 0, plus 20 `max(var(--text-data), 0.8333em)` lines with a 12 px floor.
`rg -c font-floor-exempt` over the folders -> no matches (nothing exempted).

Skipped: backend QA (frontend-only). For the orchestrator: (1) who takes the three unowned `shared/ui` files above;
(2) T-0299's guard should accept `max(var(--text-data), <x>em)` as floored, or these 20 lines need another form.
