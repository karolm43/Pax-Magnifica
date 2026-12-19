---
id: T-0712
title: Designer - strategy fan, board HUD and top bar hold at every UI scale (T-0574 O8, N4)
status: done
owner: designer
scope: frontend
created: 2026-12-18
---

## Goal

In the strategy phase, the card fan stays clear of the Activity & History panel and the turn panel's "What now?"
box. The board HUD (round track, Stage I objectives) never shows cut by the bottom edge under the hand dock at
2560. The top-bar counters look right at 2560 auto and with the Settings slider at 150%.

## Context

- Report `docs/audit/2026-12-15/WINDOWS_VERIFY.md`:
  - **O8 (med, both)**: Technology and Imperial cards run under the Activity & History panel. At 1366 the fan also
    cuts the turn panel's "What now?" box. Shots: `official/phase-strategy-c0c1bd3a__official-mixed-seed2__1366.png`,
    `official/reactionPause-phase.end-1f8fa92b__official-combat-seed10__2560.png` and 3 more in the row. The
    phase.start -> phase.end layout shift was not re-checked. Compare a same-width pair.
    `domains/game-shell/components/StrategyCardTable/StrategyCardTable.module.css`, fan =
    `shared/ui/StrategyCardPicker/StrategyCardPicker.module.css`.
  - **N4 (low, 2560)**: the board HUD shows at the bottom of the 2560 screen, cut by the edge, under the hand dock
    and the chat button. It is absent at 1920. `domains/game-shell/components/layouts/BoardHud.tsx`. Decide whether
    it is the board scrolling into the HUD or a layout bug, and record which.
  - Top bar at slider 150%: T-0705 shot `2560-150-hud.jpg` (counters clip, Warfare over strategy cards).
- **Runs after T-0714**, which makes breakpoints follow the layout width. Judge the result, not the old raw-width
  behaviour.
- Activity & History is a translucent glass overlay that does not shift the board (T-0705, user-accepted, do not
  revert). Its width is `--activity-w` (`FloatingMapToolbar.module.css:159-161`).
- Constraints: `frontend/src/ds/STYLE.md`, 12 px floor, `frontend/src/styles/zIndexVariables.css`, ARIA-role tests,
  and 2560 first.
- LORE-1 freeze: never touch `frontend/src/entities/lore/**`.

## Steps

1. Baseline shots at 2560 auto, 2560 at 150%, 1920 and 1366 for the strategy phase (start and end), the HUD and
   the top bar.
2. Fix O8, N4 and the top bar at 150%.
3. Update selectors and tests you touch.
4. Take the same shots after. List before and after in `## Result`.

## Done when

- No strategy card sits under the Activity panel or over "What now?" at any of the 4 viewports.
- N4 is resolved or explained as by-design with a shot.
- At 2560 / 150% the top-bar counters are fully readable.
- tsc, eslint, vitest and the build are green. The user reviews the 2560 shots.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell src/shared/ui
npx vitest --run src/domains/game-shell src/shared/ui
npm run build
$env:AUDIT_ONLY="phase-strategy,phase.end,phase.start,choose_free_players,tactical_action,productionGrant,thundersEdge-ingress"; npx playwright test -c e2e/audit/playwright.audit.config.ts windows.audit.ts
```

Back up `fuzz_reports/windows/shots/catalogue.json` before narrowed runs and restore it after.

## Out of scope

- The breakpoint mechanism (T-0714).
- Other surfaces (T-0710, T-0711, T-0713).
- `frontend/src/entities/lore/**`.

## Progress

- Located O8/N4 (`WINDOWS_VERIFY.md:104,112`); starting narrowed baseline with catalogue backup, then matched slider captures and geometry checks.
- Baseline: `StrategyCardPicker.module.css:473` budgets the whole viewport, not the space between the 300px plate and glass. `MapUI.module.css:402` places the scrolling deck after map paint even when shorter than the scroller. `ResourceBar.module.css:28` already moves the strip to its own row at 150% after T-0714 (no slot overflow). Next: size to the free band and give the map a one-screen minimum.
- Matched captures saved to `%TEMP%/opencode/t712/before`; start/end have matching horizontal geometry. Browser-only sizing trial left 41 device px before the rail at 150%. Added red-check cases at `PannableMapView.test.ts:5` and `StrategyCardTable.test.tsx:83`; next verify against baseline, then implement when the sweep ends.
- Baseline sweep 58 passed, catalogue restored; both new assertions failed on unmodified code. Implemented the free-band container (`StrategyCardTable.module.css:23`), count-based sizing (`StrategyCardPicker.module.css:426`), and scroll wrapper minimum (`PannableMapView.tsx:99`). Next: matched geometry/visual checks and frontend QA.
- tsc/ESLint passed, Vitest 1016/1016. Resizing from 2560 to 1366 with glass open leaves 21px between Imperial and Activity. Gave the pick order the same band (`StrategyCardPicker.module.css:54`) to avoid extra wrapped rows with a held play. First after script timed out at web-data during parallel QA; retry isolated, then build and sweep.
- Matched after captures complete: `after/hud-2560.json` deck y=1440 vs 1261; `after/end-2560-150.json` 41px rail gap, no counter overflow. Next: production build and exact narrowed after sweep; compare sidecars before review.
- Build passed (2m11s). `after/hud-2560-scrolled.png` confirms the deck is still reachable. Compared 232 fresh sidecars per run; catalogue hash restored. Ready for review.

## Result

- O8: `StrategyCardTable.module.css` reserves the phase plate and the actual Activity inset. `StrategyCardPicker.tsx` and `.module.css` size the arc and its entrance placeholder from the card count and available space; compact fans use a shallower arc. No change to the player-tab card size, glass, layer order or decisions. `StrategyCardTable.test.tsx` checks the fan count through the strategy list.
- N4 was the next section in the shared scroller showing through when the map was short. `layouts/PannableMapView.tsx` now gives only the outer wrapper a minimum height, subtracting top, bleed and deck clearances (`PannableMapView.test.ts`). The deck starts at y=1440 instead of 1261 at 2560 auto and remains scrollable. This uses the existing T-0705 geometry without changing the horizontal board fit.
- No top-bar edit needed: T-0714 already selects the dedicated counter row at effective zoom 1.625. The stores slot measured 0px horizontal overflow on all four 150% saves, before and after.
- Matched Playwright PNGs under `C:/Users/Karol/AppData/Local/Temp/opencode/t712/` (brace notation lists each file; `start` = PAX seed16 phase.start, `end` = official combat seed10 phase.end, `pick` = mixed seed2 strategy, `hud` = mixed seed2 choose_free_players; all include the top bar). Seeded `ti4_settings.uiScale` at 1 or 1.5 as in T-0714.

| Viewport | Before | After |
|---|---|---|
| 2560 auto | `before/{start,end,pick,hud}-2560.png`, `before/hud-2560-scrolled.png` | `after/{start,end,pick,hud}-2560.png`, `after/hud-2560-scrolled.png` |
| 2560 150% | `before/{start,end,pick,hud}-2560-150.png` | `after/{start,end,pick,hud}-2560-150.png` |
| 1920 | `before/{start,end,pick,hud}-1920.png` | `after/{start,end,pick,hud}-1920.png` |
| 1366 | `before/{start,end,pick,hud}-1366.png` | `after/{start,end,pick,hud}-1366.png` |

- Same-width start/end comparison: horizontal positions identical; outer card y differs by 2px at 2560 auto, 1px at 1920 and 1366, 36px at 150% where the completed pick order wraps. Imperial clears the rail by 51/41/39 device px at 2560 auto/150%/1920. A fresh 1366 page defaults to folded Activity; the resized sweep covers it open.
- QA: `tsc --noEmit -p tsconfig.app.json`, scoped ESLint clean, Vitest 137 files / 1016 tests passed (both added assertions red before implementation), `npm run build` passed with runtime font resolution and chunk-size warnings. No selector changes. Backend and unrelated e2e suites out of scope. User review of 2560 shots requested.
- Exact narrowed audit: 58 passed before (14.4m), 58 after (14.1m). Sidecar failed checks 50 → 41, all nine strategy-table failures cleared, no new failures by save/width/check. Both runs restored the catalogue (SHA-256 matched). Open-glass 1366 comparison: `audit-before/phase-strategy-c0c1bd3a__official-mixed-seed2__1366.png` vs `fuzz_reports/windows/shots/official/phase-strategy-c0c1bd3a__official-mixed-seed2__1366.png`; `audit.jpg` also shows the held-play end state.

Opus shot check: OK (%TEMP%/opencode/t712/after/pick-1366.png, pick-2560-150.png, hud-2560.png, hud-2560-scrolled.png vs before/pick-1366.png). Fan clears What now? at 1366 and Activity at 2560@150%; top-bar counters readable at 150%; board HUD starts below the 2560 fold and is whole when scrolled. Dimmed turn-panel header under the strategy table blur is unchanged from before. Reviewer NIT (backlog): StrategyCardTable.module.css:23-25 comment overstates the 324px clearance below 1473 layout px.
