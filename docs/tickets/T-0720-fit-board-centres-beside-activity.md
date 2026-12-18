---
id: T-0720
title: Fit board and scroll-to-planet centre in the area not covered by the Activity glass
status: open
owner: builder
scope: frontend
created: 2026-12-18
---

## Goal

"Fit board" and jumping to a planet place the board, or the planet, in the middle of the visible map area. That is
left of the Activity & History glass when the glass is open, not under it.

## Context

- T-0705 made Activity & History a translucent overlay that no longer shifts the board (user-accepted, do not
  revert). Its width is `--activity-w` (`frontend/src/domains/game-shell/components/FloatingMapToolbar/FloatingMapToolbar.module.css:159-161`).
- `frontend/src/domains/game-shell/components/layouts/PannableMapView.tsx:140-165` (`handleFitBoard`) fits and
  centres on `area.clientWidth`. The toolbar already offsets by `--activity-w` (`:219-221`). Find the scroll-to-planet
  / scroll-to-system helper (`rg "scrollTo" frontend/src/domains/map frontend/src/domains/game-shell`) and apply the
  same rule.
- Read CSS variables in px through `frontend/src/utils/layoutViewport.ts` (layout px under UI scale).
- `frontend/src/state/activityRail.ts:6-7` comment still cites the old 1.33 scale. Update it to the T-0706 value
  (2560x1440 ~1.083).

## Steps

1. `PannableMapView.tsx` - fit width = area width minus the open Activity width; centre in that band.
2. The scroll-to-planet helper - same visible band.
3. `frontend/src/state/activityRail.ts` - comment fix.
4. Tests: `+frontend/src/domains/game-shell/components/layouts/fitBoard.test.ts` (pure helper: band with and without
   Activity; extract the maths into a pure function if needed).

## Done when

- With Activity open, Fit board leaves no part of the board under the glass at 2560 and 1920.
- New test fails with the band maths reverted.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components/layouts src/state
npx vitest --run src/domains/game-shell/components/layouts src/state
```

## Out of scope

- Activity panel look.
- Map zoom logic beyond the band.
