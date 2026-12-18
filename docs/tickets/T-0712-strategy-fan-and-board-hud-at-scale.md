---
id: T-0712
title: Designer - strategy fan, board HUD and top bar hold at every UI scale (T-0574 O8, N4)
status: open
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
