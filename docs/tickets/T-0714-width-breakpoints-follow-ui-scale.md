---
id: T-0714
title: Width breakpoints follow the scaled layout width, not the raw window (UI scale)
status: open
owner: builder
scope: frontend
created: 2026-12-18
---

## Goal

When the UI scale changes (auto at 2560 = 1.083, or the Settings slider at 75-150%), the HUD switches its
compact / wide layouts at the same *layout* width it would at 100%. Today the top-bar counters clip and the Warfare
card lands over the strategy cards with the slider above 100% (T-0705 shot `2560-150-hud.jpg`). At 2560 auto, the
`<=1750px` second-row rule fires for a 2560 window.

## Context

- Mechanism: `frontend/src/state/uiScale.ts:59-64` sets `zoom` on `<html>` plus `--ui-scale`. CSS `vw` values were
  converted (`calc(Nvw / var(--ui-scale))`), but `@media (min-width/max-width)` still sees the raw window. That is
  85 width queries in 55 files (explore 2026-12-18). The top 15 are `domains/setup/creator/LobbyCreator.module.css` (5),
  `shared/ui/map/MapUI.module.css` (4, `:252-262,314-323`), `TacticalActionWindow.module.css` (3),
  `setup/preview/FactionPreview.module.css` (3), `shared/ui/StrategyCardPicker/StrategyCardPicker.module.css` (3:
  1400/1100/860px), `styles/themeSharedTokens.css` (3, `:212-235` drive `--map-tabs-height` /
  `--map-viewport-top`), `agenda/AgendaOverlay.module.css` (2), `game-shell/components/GeneralArea.module.css` (2),
  `map/components/CapacityModal.module.css` (2), `setup/room/*` (several), and the top-bar counters in
  `domains/game-shell/components/ResourceBar/ResourceBar.module.css:28-34`.
- JS already uses the layout width: `frontend/src/utils/layoutViewport.ts` (`layoutViewportSize()`), for example
  `state/activityRail.ts:4-9`.
- Height queries (`max-height`) have the same flaw (`BottomHandDock.module.css:346,506`, `TurnControls.module.css:776`,
  `InvasionOverlay.module.css:792,930`, `BattleOverlay.module.css:1947-2001`). Include them.
- Constraint: no visual change at scale 1.0. A 1920x1080 window with slider 100% must render byte-identical
  breakpoints.
- LORE-1 freeze: never touch `frontend/src/entities/lore/**`.

## Steps

1. Pick one mechanism that works for `:root` rules too. Recommended: `uiScale.ts` writes layout-size bucket
   attributes on `<html>` (for example `data-lw="<=860|<=1100|<=1400|<=1500|<=1750|..."` or numeric
   `--layout-w` with attribute buckets), recomputed with the scale. Container queries are allowed where a container
   exists. Write the choice and the bucket list in the file header.
2. Convert every width and height `@media` in `frontend/src/**/*.css` to the mechanism. Keep the same thresholds,
   now measured in layout px (`em` thresholds: 1em = 16 layout px).
3. `+frontend/src/styles/noWindowMediaQueries.test.ts`: a guard that fails on any `@media` with
   `min-width|max-width|min-height|max-height` in `frontend/src/**/*.css`, with an explicit allowlist (print media,
   `prefers-*`).
4. `frontend/src/state/uiScale.test.ts`: buckets for 1920x1080@1.0, 2560x1440@1.083, 1920x1080@1.5,
   1366x768@0.85.
5. Shots: 1920x1080 at 100% before and after (must match), 2560 auto, 2560 at 150%, and 1366. Use the shell sweep
   or the T-0705 shot script. List them in `## Result`.

## Done when

- At 1920x1080 / 100% the shots match before and after.
- At 2560 / 150% the top-bar counters and the strategy fan behave like a 1707 px-wide layout (no clipping from
  the raw-width rule).
- The guard test is green and fails if one old `@media (max-width: ...)` is put back.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/state src/styles
npx vitest --run src/state src/styles src/shared src/domains/game-shell
npm run build
```

## Out of scope

- Visual redesign of the HUD (T-0712).
- The scale formula (T-0706).
- `frontend/src/entities/lore/**`.
