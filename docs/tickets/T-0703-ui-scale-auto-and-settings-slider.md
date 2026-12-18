---
id: T-0703
title: UI scale - the interface scales to the window (1080p reference) with a UI scale slider in Settings
status: in-progress
owner: builder
scope: frontend
created: 2026-12-18
---

## Goal

At 2560x1440 the HUD, windows, hand and top bar take the same share of the screen as at 1920x1080. They are
drawn 1.33x larger, not left small. On a 1366x768 laptop they get slightly smaller (0.85x) instead of covering
the map. In Settings -> Display the player has a "UI scale" slider (75-150%) that multiplies the automatic scale
and is remembered in this browser. Popups, tooltips, drag, map clicks and dice stay where the cursor is at every
scale.

## Context

- Decision (user 2026-12-18, recorded by T-0702 in `docs/UI_DECISIONS.md`):
  `auto = clamp(min(innerWidth / 1920, innerHeight / 1080), 0.85, 2.0)`,
  `effective = auto x slider`, slider 0.75-1.50 in 0.05 steps, default 1.00, per browser.
  The map keeps its own zoom ladder. Ctrl + wheel over the map stays map zoom (`useWheelZoom.ts:43-45`).
- Today almost everything is fixed px (12,688 px tokens vs 186 rem across 344 CSS files), so a root font-size
  change would do nothing. The intended mechanism is **CSS `zoom` on `document.documentElement`**
  (standardized in Chromium 128+, supported in Firefox 126+). It behaves like browser zoom, except that
  `window.innerWidth/innerHeight` and media queries keep reporting the real window size.
  CSS `zoom` does not change `innerWidth`, so the auto scale has no feedback loop.
- Known consequences the builder must handle (verify each one in the spike, step 1):
  - **Viewport units.** `100vh` / `100vw` inside a zoomed root are multiplied by the zoom and overflow.
    `--map-viewport-height: calc(100vh - ...)` lives in `frontend/src/styles/themeSharedTokens.css:31-34`.
    Grep every `vh`/`vw`/`dvh`/`svh` in `frontend/src/**/*.css` and inline styles. Expose a CSS variable
    `--ui-scale` on `:root` and divide viewport units by it (one shared token, e.g. `--vh-ui`), never per-file
    magic numbers.
  - **JS viewport reads** (~35 sites in ~25 files) assume CSS px = layout px. Main ones:
    `utils/keepOnScreen.ts:16-17`, `hooks/useVisualViewport.ts:12-44`, `ds/styleProps.ts:176,197`
    (breakpoint store), `hooks/useDraggablePanel.ts:90-91,150,174,178-179,188`,
    `hooks/useResizablePanel.ts:74-75,121`, `state/activityRail.ts:5`, `domains/strategy/PromptDock.tsx:86,135`,
    `domains/map/components/ActivationConfirm.tsx:153-154`, `MapTooltipPositioner.tsx:30-34,116-146`,
    `TutorialSpotlight.tsx:149`, `StatusPhasePanel.tsx:100`, `TurnControls.tsx:183`, `searchHits.ts:69-70`,
    `HeaderMenu.tsx:35,44`, `ContextMenu.tsx:44,78`, `shared/ui/visualViewportModal.ts:21`.
    Add one helper module for "layout viewport size" and "client px -> layout px" and route these sites
    through it. In the spike, check whether `getBoundingClientRect` and `clientX` come back in zoomed or
    unzoomed px in Chromium, and write the answer in the helper's doc comment.
  - **Map pointer math.** `useWheelZoom.ts:51-58`, `useTokenDrag.ts:80,172`, `useUnitDrag.ts:111,134-135`
    (`elementFromPoint`), `MapTile.tsx:187`, `SystemHexTarget.tsx:40`. Clicks and drags must land on the hex
    under the cursor at scales 0.85, 1.33 and 2.0.
  - **Dice canvases.** `dicePainter.ts:260-277` sizes `canvas.width = w * dpr` from `getBoundingClientRect`.
    The dice must stay sharp and the right size. `DiceStageHost.tsx:62` portals to `document.body`, which is
    inside the zoomed root.
  - `utils/zoom.ts` is the mobile-only map/panel zoom. Leave its behaviour alone, but make sure
    `getBrowserZoomScale()` (line 80-86) is not confused by the UI scale.
  - Media queries (105 width/height blocks) see the real window. At 2560x1440 x 1.33 the layout is ~1920 wide,
    so most rules still fit. Only fix a query when a check in step 6 shows it misfiring.
- Settings: `frontend/src/domains/settings/components/SettingsModal.tsx` (tab `display`, "this computer only",
  header comment 19-26). Settings store: `frontend/src/state/appStore.ts` (`STORAGE_KEY "ti4_settings"` line 25,
  `DEFAULT_SETTINGS` 57-97, `loadSettingsFromStorage` 126-153). There is no DS Slider. Reuse the native
  `<input type="range">` pattern of `shared/audio/AudioSettingsPanel.tsx:32-33` (label + value readout such as
  "133% (auto 133% x 100%)"). The designer polishes the look in T-0705.
- Guards: `frontend/src/styles/minFontSize.test.ts` and `ds/fontFloor.test.ts` scan CSS literals at scale 1.0.
  Do not touch them. The 0.85 floor was accepted by the user.
- Parallel lane: LORE-1 edits only `frontend/src/entities/lore/**`, which is disjoint.

## Steps

1. Spike (no commit): set `document.documentElement.style.zoom = "1.33"` in the dev app at 2560x1440 and at
   1366x768 with 0.85. Note what breaks (vh overflow, popover offsets, drag, map click, dice). Put the list in
   `## Result` before fixing. If root `zoom` turns out unusable in Chromium (for example map hit-testing cannot
   be made right), stop and set `status: blocked` with `## Question`. Do not switch to `transform: scale` on
   your own.
2. `+frontend/src/state/uiScale.ts`: pure `computeAutoScale(width, height)` and `effectiveScale(auto, slider)`
   (clamps from Context). Add a `useUiScale` hook/effect that applies `zoom` and sets `--ui-scale` on
   `document.documentElement`, recomputes on `resize`, and is mounted once at the app root (the router root, so
   the main menu, lobby and game all scale).
3. `frontend/src/state/appStore.ts`: add the `uiScale` slider value (default 1.0, persisted in `ti4_settings`,
   with old saved settings without the key loading as 1.0).
4. `frontend/src/domains/settings/components/SettingsModal.tsx`: add a "UI scale" range control on the Display
   tab, with a readout of the effective percentage and a "Reset" back to 100%. Use a labelled range input, so
   tests query it with `getByRole("slider", { name: /UI scale/i })`.
5. `+frontend/src/utils/layoutViewport.ts` (or the closest existing util): add the layout viewport size and the
   client -> layout px conversion. Route the JS sites from Context through it, plus any vh/vw site the spike
   showed broken, via one `--ui-scale`-based token in `themeSharedTokens.css`.
6. Manual check at 2560x1440 (auto 1.33), 1920x1080 (1.0) and 1366x768 (0.85), and slider 150% at 2560:
   main menu, lobby, in-game map click + unit drag + token drag, hand card drag, a context menu, a map tooltip,
   a draggable panel, the Settings modal, a dice roll. Record what was checked in `## Result`.
   Also check the **map zoom vs deck** report (user 2026-12-18, unconfirmed). With Ctrl + wheel over the map,
   go through 3 zoom levels. The user thinks the deck under the map changes size (score track, objectives,
   player areas with the chosen strategy card). The deck is `BoardHud`, mounted *inside* the map scroller
   (`PannableMapView.tsx:239-289`). Its own contract says it "stays screen-sized whatever the map zoom is"
   (`BoardHud.tsx:120-121`, `playerAreaStyles` minWidth 100% line 79). Only the board (tiles, units, tokens,
   system labels) may follow map zoom. If the deck changes, fix it here (`BoardHud.tsx`,
   `shared/ui/map/MapUI.module.css`) and add a test that the deck width does not depend on `zoom`.
7. Tests: `+frontend/src/state/uiScale.test.ts` (formula: 2560x1440 -> 1.333, 1920x1080 -> 1.0,
   1280x720 -> 0.85 floor, 3840x2160 -> 2.0, ultrawide 3440x1440 -> 1.333 by height, slider multiplies);
   a SettingsModal test for the slider (role, persisted value, reset); a layoutViewport conversion test.

## Done when

- At 2560x1440 the in-game HUD looks like the 1080p layout drawn 1.33x larger. No scrollbars from vh overflow.
- At 1366x768 the HUD is 0.85x.
- The Settings slider changes the scale live and survives a reload. Reset brings it back to 100%.
- At scales 0.85 / 1.33 / 2.0, map clicks, unit/token drags, hand card drag, context menus, tooltips and
  draggable panels track the cursor, and the dice are sharp.
- Map zoom (Ctrl + wheel) changes only the board, never the deck under the map (score track, objectives,
  player areas). The check result is in `## Result`.
- Existing vitest suites, tsc and eslint are green. The font-floor guards are unchanged and green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/state src/utils src/hooks src/ds src/domains/settings src/domains/map src/domains/strategy src/shared src/styles
npx vitest --run src/state src/utils src/hooks src/domains/settings src/domains/map src/styles src/ds
npm run build
```

## Out of scope

- The visual look of the slider and any layout polish at 2560 (T-0705, designer).
- e2e sweep viewports (T-0704).
- The mobile zoom path in `utils/zoom.ts`.
- `frontend/src/entities/lore/**` (LORE-1 lane).

## Result

### Step 1 spike (before any fix, 2026-12-18)

Synthetic Chromium page (Playwright, `document.documentElement.style.zoom`, 2560x1440) plus the real dev
app (Vite on :5210, manual zoom via console). Coordinate model in Chromium, measured:

- **Client space (physical px, = layout x zoom):** `getBoundingClientRect()`, `MouseEvent/PointerEvent.clientX/Y`,
  `document.elementFromPoint(x, y)` arguments, `window.innerWidth/innerHeight`, `visualViewport.width/height`
  (scale stays 1), `documentElement.clientWidth/Height`.
- **Layout space (authored CSS px, unzoomed):** `offsetLeft/Top/Width/Height`, element `clientWidth/Height`,
  `scrollWidth/Height`, computed-style lengths, `PointerEvent.offsetX/Y`, and any value assigned to
  `style.left/top/width/...`. Example: a 200px box at left:100px under zoom 1.3333 reports rect x=133.3,
  width=266.7; `offsetLeft=100`, `offsetWidth=200`. Setting `style.left = clientX` puts the element at
  `clientX x zoom` on screen; dividing client coords by zoom lands it under the cursor (verified: 300/1.3333
  layout -> rect x=300 physical).
- `window.innerWidth/innerHeight` do NOT change with zoom (no feedback loop for the auto scale): 2560x1440
  stays 2560x1440 at zoom 1.3333 and 0.85. `visualViewport.scale` stays 1, so `utils/zoom.ts`
  `getBrowserZoomScale()` is not confused by the UI scale (verified; left untouched).
- **Viewport units overflow:** `100vh`/`100vw` resolve against the physical window in layout px, then zoom
  scales them again. A `height:100vh` element renders 1440x1.3333=1920 physical at 2560x1440/1.3333.
  In the real app at 2560x1440 with zoom 1.3333: `documentElement.scrollHeight=1920 > clientHeight=1440`
  (vertical scrollbar, bottom ~480px clipped/unreachable), root containers (_root_, body) bottom at 1920.
  At 1366x768 with zoom 0.85: no scrollbar, but 100vh containers render 768x0.85=653 physical, leaving a
  ~115px unfilled strip and everything drawn small relative to the window. Fix: one token pair
  `--vh-ui: calc(100vh / var(--ui-scale))`, `--vw-ui: calc(100vw / var(--ui-scale))` and route vh/vw sites
  through it (authored size = physical/zoom, renders exactly the window).
- **Already correct under zoom (no change, both sides physical):** `elementFromPoint(clientX, clientY)`
  hit-testing (unit/token drag `rawZoneAt`), rect-vs-clientX comparisons, rect-vs-innerWidth comparisons
  whose result is only compared/thresholded in client space. These must NOT be divided.
- **Broken by zoom (mixed spaces):** anything that takes a client-space value (clientX, rect edges,
  visualViewport/inner sizes) and writes it into a layout-space value (style left/top/width/height,
  transform translate, panel position/size state) — off by the zoom factor. Also vh/vw CSS (above) and
  canvas backing-store sizing from rects (see dice note in the helper doc comment).
- Root `zoom` is usable: hit-testing, elementFromPoint and placement all behave consistently once client
  coords are divided by the scale when crossing into layout space. No blocker; proceeding (no
  `transform: scale`).

Measured with headless Chromium against the dev app on :5210 (free port; :8000/:5173/:8100/:5273 untouched)
and a synthetic page; screenshots in the session temp dir. Manual in-game checks (step 6) are recorded
below after the fix.
