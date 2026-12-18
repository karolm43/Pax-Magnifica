---
id: T-0720
title: Fit board and scroll-to-planet centre in the area not covered by the Activity glass
status: done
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

## Result

### Cause confirmed

- `handleFitBoard` sized and centred the board on `area.clientWidth` (the full map scroller),
  and `boardGeometry.margins.marginLeft` centred the painted bounds against `100%` of that same
  full-width scroller, ignoring the `--activity-w` glass that T-0705 left as an overlay.
- The scroll-to-planet/system jump is `useScrollToPlanet` -> `jumpToSearchHit` -> `focusSearchHit`
  in `frontend/src/domains/search/searchHits.ts`; it used `scrollIntoView({ inline: "center" })`,
  which centres in the whole scrollport, under the glass.
- `activityRail.ts` comment still cited the pre-T-0706 1.33 scale.

### Changed files

- `frontend/src/state/activityRail.ts` - T-0706 comment (~1.083 at 2560x1440); added `activityRailWidth()`
  (reads the glass width in layout px via `clientRectToLayoutRect`), pure `mapBand`,
  `fitBoardWidth`, `fitBoardScrollLeft`.
- `frontend/src/domains/game-shell/components/layouts/PannableMapView.tsx` - `boardGeometry` accepts the
  Activity inset and centres margins in the band; `useActivityInset` tracks the glass width;
  `handleFitBoard` fits and centres inside the band.
- `frontend/src/domains/search/searchHits.ts` - `focusSearchHit` centres map hits in the visible band
  through the map scroller (covers planet and system jumps; falls back to `scrollIntoView` for embedded/no-box maps).
- `frontend/src/domains/game-shell/components/layouts/fitBoard.test.ts` - new pure band/fit tests plus
  `boardGeometry` margin and `focusSearchHit` band tests (2560 and 1920).
- `docs/tickets/T-0720-fit-board-centres-beside-activity.md` - status/result.

### QA

- `npx tsc --noEmit -p tsconfig.app.json` - passed (no errors).
- `npx eslint src/domains/game-shell/components/layouts src/state src/domains/search/searchHits.ts` - passed.
- `npx vitest --run src/domains/game-shell/components/layouts src/state src/domains/search src/domains/navigation/tableNav.test.tsx` - 63 passed.
- Playwright/e2e skipped per instruction (designer T-0710 e2e active).

### Anti-vacuity

Temporarily reverted `mapBand` to ignore `activityWidth` and removed the `activityInset` term in
`boardGeometry`; `npx vitest --run src/domains/game-shell/components/layouts/fitBoard.test.ts` failed 6/9:

- `mapBand > does not go negative...` - line 58 `expect(mapBand(300, 380).width).toBe(0)` got 300.
- `fit board ... 2560x1440` - line 73 expected band 1983.08, got 2363.08 (diff 380).
- `fit board ... 1920x1080` - line 73 expected 1555.2, got 1920 (diff 364.8).
- `boardGeometry activity inset` - line 110 expected `... - 380px - ...`, got `... - 2118.75px ...` without inset.
- `focusSearchHit ... left of the open Activity glass` - line 152 expected left 272.4, got 90.

Restored both hunks; the same test file and the QA command above pass (63/63).

### Open questions

- Scope interpretation: the shared scroll-to-planet/system helper is `focusSearchHit` in
  `domains/search/searchHits.ts` (the hook delegates to it); no changes were needed in `useScrollToPlanet.ts`.

### Attempt 2

Addressed the reviewer's SHOULD_FIX (scaled-viewport coverage) and NIT (fullscreen re-measure).

- `fitBoard.test.ts`:
  - `activityRailWidth` now tested with `--ui-scale` set to 0.85 and 1.25 and client-px rail rects,
    asserting layout-px results (340 and 380), plus a fullscreen-overlay case returning 0.
  - `focusSearchHit` now tested at 0.85 UI scale (1366 window, layout width 1366/0.85) and at 1.25
    slider scale with client-px scroller/hit/rail rects, asserting layout-px `scrollTo` results
    (416.47 and 272.4 left, 50 top).
  - Added `1366x768` (0.85) to the pure fit-board `SCREENS`.
- `PannableMapView.tsx`: `useActivityInset` uses the existing `useDomPresence(FULLSCREEN_OVERLAY_SELECTOR)`
  hook (`hooks/useDecisionZone.ts`) and re-measures on its change, so a fullscreen overlay zeroing
  `--activity-w` updates the inset on open and close.
- `useScrollToReplayHighlight.ts` replay auto-scroll left untouched as instructed.

#### Attempt 2 QA

- `npx tsc --noEmit -p tsconfig.app.json` - passed.
- `npx eslint src/domains/game-shell/components/layouts src/state src/domains/search/searchHits.ts` - passed.
- `npx vitest --run src/domains/game-shell/components/layouts src/state src/domains/search` - 61 passed.
- Playwright not run per instruction.

#### Attempt 2 anti-vacuity (conversion removed)

Temporarily removed the client->layout conversion in `activityRailWidth`
(`clientRectToLayoutRect(...).width` -> raw `getBoundingClientRect().width`) and in
`scrollMapHitIntoBand` (raw client px for viewport/hit boxes). `fitBoard.test.ts` failed 4/15:

- `activityRailWidth > reads the glass in layout px at --ui-scale 0.85` - line 138 expected 340, got 289.
- `activityRailWidth > reads the glass in layout px at --ui-scale 1.25` - line 138 expected 380, got 475.
- `focusSearchHit ... at '0.85 UI scale (1366)'` - line 205 expected 416.47, got 354.
- `focusSearchHit ... at '1.25 slider UI scale'` - line 205 expected 272.4, got 340.5.

Restored both conversions; the QA commands above pass (61/61).
