---
id: T-0703
title: UI scale - the interface scales to the window (1080p reference) with a UI scale slider in Settings
status: done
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

### Implementation

- `+frontend/src/state/uiScale.ts` — pure `computeAutoScale` / `clampUiScaleSlider` /
  `resolveUiScaleSlider` / `effectiveScale`, `applyUiScale` (sets `zoom` + `--ui-scale`), and
  `useUiScale(slider)` (recomputes on resize). The slider is a hook parameter (not a store import)
  so `appStore.ts` can import the resolver without a cycle.
- `+frontend/src/utils/layoutViewport.ts` — `getUiScale`, `clientToLayoutPx` / `layoutToClientPx`,
  `layoutViewportSize`, point/rect converters, `UI_SCALE_EVENT`; doc comment carries the spike's
  coordinate model (including the dice-canvas rule and why `elementFromPoint(clientX, clientY)`
  and `utils/zoom.ts` stay untouched).
- `frontend/src/state/appStore.ts` — `settings.uiScale` (default 1.0, persisted in `ti4_settings`,
  missing/invalid stored values resolve to 1.0, out-of-range clamped/snapped).
- `frontend/src/domains/settings/components/SettingsModal.tsx` — Display tab, "Interface" group:
  labelled range input `UI scale` (0.75-1.50, step 0.05), readout
  `200% (auto 133% x 150%)` style, Reset button back to 100%.
- `frontend/src/main.tsx` — `UiScaleRoot` at the router root applies the scale on every route.
- `frontend/src/styles/themeSharedTokens.css` — `--ui-scale: 1` default, `--vh-ui` / `--vw-ui`
  tokens; `--map-viewport-height` now derives from `--vh-ui`.
- CSS viewport sweep (spike showed every vh/vw site overflows at zoom > 1): 83 CSS files,
  413 replacements of `<n>vh|vw|dvh|svh|...` with `calc(<n>unit / var(--ui-scale))`
  (comments and the token file itself excluded; remaining raw units are comment text only).
  Inline TSX viewport strings fixed at the non-dev sites (GameMapPage, AppHeader, MoveRouteBox,
  AppModal/overlays `yOffset`, ComponentsLibrary, SiteHeader, PlayerEditorModal,
  RulesBrowserPage, FactionPreviewModal, strategy card widths, useDraggablePanel maxHeight).
  Dev-gallery pages were swept in CSS but their inline TSX heights were left as-is.
- JS sites routed through `layoutViewport` (client -> layout only where spaces mix;
  `elementFromPoint` hit-testing and other client-vs-client comparisons deliberately unchanged):
  `keepOnScreen` (central fix also covers `ds/overlays` and `StrategyCardTable` drags),
  `useVisualViewport`, `ds/styleProps` breakpoint store (+ `UI_SCALE_EVENT` re-read),
  `useDraggablePanel`, `useResizablePanel`, `useHudMetric` (central rect conversion +
  re-measure on scale change; TurnControls measure now uses layout width),
  `state/activityRail`, `PromptDock` (tileBox/dock rect/side width), `ActivationConfirm`,
  `MapTile` click point, `useTokenDrag` (ghost/home/point/threshold), `useUnitDrag`
  (ghost/threshold/`renderedScale` divides out the UI scale), `useWheelZoom`, `SystemHexTarget`,
  `MapTooltipPositioner`, `TutorialSpotlight`, `StatusPhasePanel`, `searchHits`, `HeaderMenu`,
  `ContextMenu`, `dicePainter` (painter scale = dpr x uiScale; canvas CSS in layout px).
  `visualViewportModal` needed no code change (its rect now arrives in layout px from the hook).

### Step 6 manual checks (Playwright headless, dev app :5211 + isolated backend :8123)

- Viewports 2560x1440 / 1920x1080 / 1366x768: `--ui-scale` read back 1.3333 / 1 / 0.85;
  `scrollWidth/Height == clientWidth/Height` at every size (no vh scrollbar, before the fix
  2560x1440 scrolled to 1920). Menu, lobby (PLAY screen), and in-game screenshots eyeballed:
  the 2560 layout is the 1080p layout drawn 1.33x, 1366 is 0.85x.
- Settings: slider to 150% at 2560 -> zoom 2.0 (`200% (auto 133% x 150%)` in the screenshot),
  survives reload, Reset returns to 133%.
- Map click: activation bubble / dossier open from tile clicks at all three scales; the bubble
  after a token drag sits at the dropped hex (101) with its tip at the cursor.
- Unit drag: ghost `left/top` matched `cursor / scale` to <0.01px at scales 0.85, 1.0, 1.333.
- Token drag: pool token dragged to tile 101 opened the "Activate system" bubble at that hex.
- Hand card drag: Cripple Defenses HTML5 drag showed the "Drop to play" zone over the map and
  opened the play dialog on drop.
- Context menu: tile menu opened with its top-left exactly at the cursor (1106,1151) and the
  cursor inside its box; system tooltip anchored at the hovered tile (205/206 screenshots).
- Draggable panel: after a +120/+50 physical drag, panel layout position moved by exactly
  +90/+37.5 (120/1.333) at 2560, and by the exact layout delta at 1920 and 1366.
- Dice: held "Fire Space Cannon" (AFB step after an API move into a PDS system): canvas backing
  2560x1440 = rect 2560x1440 at zoom 1.333 (sharp, window-sized), die visible mid-hold at UI size.
- **Map zoom vs deck:** three Ctrl+wheel levels over the map at 2560 — tile rect width grew
  189.5 -> 236.9 -> 284.3 -> 355.3 while the BoardHud deck rect width stayed exactly 2073.59
  (offsetWidth 1555 layout) at every level. The deck already stays screen-sized; no
  `BoardHud.tsx`/`MapUI.module.css` fix was needed (MapUI only received the generic vh sweep).

### Tests and QA (all run in `frontend/` this session)

- `npx tsc --noEmit -p tsconfig.app.json` — clean (no output, exit 0).
- `npx eslint src/state src/utils src/hooks src/ds src/domains/settings src/domains/map src/domains/strategy src/shared src/styles`
  — clean after fixing one `void act(...)` in the new test; the additionally touched files outside
  that list (tutorial, search, tabs, game-shell, battle, movement, library, layout, player,
  rules, setup preview, GameMapPage, main.tsx) also lint clean.
- `npx vitest --run src/state src/utils src/hooks src/domains/settings src/domains/map src/styles src/ds`
  — 64 files, 422 tests passed (includes the unchanged font-floor guards).
- Neighbouring suites outside the ticket list: PromptDock, dicePainter, TutorialSpotlight,
  TurnControls, StatusPhasePanel — 5 files, 61 tests passed.
- `npm run build` — built in 3m43s (pre-existing chunk-size warning only).
- New tests: `src/state/uiScale.test.ts` (formula: 2560x1440 -> 1.333, 1920x1080 -> 1,
  1280x720 -> 0.85 floor, 3840x2160 -> 2.0, ultrawide by height, slider multiply/clamp/snap,
  hook applies zoom + `--ui-scale` and recomputes on resize), `src/utils/layoutViewport.test.ts`
  (conversions + `getUiScale`), SettingsModal slider test (role, persisted value, readout,
  Reset), `appStore.test.ts` uiScale describe (fresh/missing-key/stored/clamped).

### Anti-vacuity

- Broke `computeAutoScale` by removing the clamp (edit tool on `state/uiScale.ts` only), ran
  `npx vitest --run src/state/uiScale.test.ts`: 3 failed — `computeAutoScale(1280, 720)` floor
  assertion, `expected 0.8 to be close to 1.275` (hook test), `expected 0.5333… to be close to
  0.85` (resize test). Restored the clamp via edit tool; re-run green (12/12, plus
  layoutViewport 6/6). Evidence captured in this session's shell output.

### Skipped / notes

- E2E suites not run (out of scope; T-0704 owns e2e viewports and its servers were busy).
  Backend QA not applicable (frontend-only change; no backend file touched).
- The full frontend vitest suite was not run — ticket dirs plus the neighbouring suites above.
- Media queries still evaluate against the real window (per ticket); no query was observed
  misfiring in the manual checks, so none was changed. The DS breakpoint store now reads the
  layout width, which can differ from a same-width CSS media query at zoom != 1 — accepted
  per the ticket's site list; T-0705 can polish.
- Servers used for manual checks ran on free ports (:5210/:5211/:8123) and were stopped;
  probe scripts and screenshots live in the session temp dir, not the repo.

### Attempt 2 (review fixes)

Guard-test literals updated to the swept tokens (assertions kept meaningful, same layout facts):
`TableRoll.layout.test.ts` (92vw/50vw divided by `--ui-scale`; TurnControls measure now
`layoutViewportSize().width`), `FloatingMapToolbar.test.tsx` (100vh terms), 
`NotificationArea.layout.test.ts` (32vw, council max-height), `strategy/cards/layout.test.ts`
(`var(--vw-ui)`), `Transmission.test.tsx` (35.08svh, bottom clamp, frame-centre, caption-width).

Remaining client→layout writes converted, all via `utils/layoutViewport.ts`:
- `ReactionBannerShell.tsx`: `--banner-slot-h` now layout px (`clientToLayoutPx` of rect bottom)
  + re-write on `UI_SCALE_EVENT`. At 0.85 the banner slot is no longer over-tall.
- `BottomHandDock/useHandDockClear.ts`: `--hand-dock-clear` = layout viewport height minus
  layout top; re-publish on `UI_SCALE_EVENT`.
- Battle: `volleyField.measureField` placed centres/sizes are layout px (consistent with its
  `clientWidth/Height` return; `BattleVolley`/`ProximaVolley` consume only that, no code change
  needed there); `BattleFleet` hull `--ex/--ey` diffs divided by the scale (`--rear` was already
  offsetWidth-based layout) and hover anchor/panel rects captured as `LayoutRect`;
  `BattleUnitHover` viewport is `layoutViewportSize()` (card size was already offsetWidth layout);
  `BattleAssaultCannon.center` diffs converted (its `flight.locate` coords are formation-layout,
  so both sources now agree); `councilMotion` flying-token translate endpoints converted.
- Extra sites from the re-grep: `navigation/tableNav.goTo` scroll delta converted;
  `navigation/hudRoom.useCrowdedOut` compares in layout px (+ scale-event recheck);
  `BottomHandDock/useDockCovered` fallback height converted up to client px (its comparison
  partner `decisionZoneOverlaps` is client-space); `setup/FactionBackdrop` lore font cap now
  derived from the layout viewport (it is written as a layout px font-size).

Checked and deliberately left client-space (both sides agree, no style/CSS-var write):
`MapPickStatus.isCovered` (rect centre vs `innerWidth` vs `elementFromPoint`),
`chat/FactionVoice` bubble room (client diff vs offsetHeight x rect/offset scale),
bug-report viewport metadata + screenshot canvas size (physical device px by design),
`utils/zoom.ts` (visualViewport scale unaffected by CSS zoom), all `elementFromPoint(clientX,
clientY)` hit-testing. No other `setProperty`/style write from a client rect was found.

NITs done: `vmin`/`vmax` swept too (`StartScreen` 60vmax warp, `KeyMomentStage` 40vmin rings) —
correction to attempt 1: the sweep had covered vh/vw/dvh/svh/lvh and their vw twins, not
vmin/vmax; now complete, remaining raw viewport units in CSS are comment text only.
`useHudMetric.HudMeasure` now takes `LayoutRect` (cast dropped). SettingsModal auto readout
subscribes to window resize. `useUiScale` applies via `useLayoutEffect` (no first-frame flash).
The duplicated `box ? clampDragDelta : layoutDragDelta(...)` branch is folded into the new
`layoutDragDelta` helper in `utils/keepOnScreen.ts` (used by `ds/overlays` and
`StrategyCardTable`).

Accepted semantics (documented per review): drag thresholds (`DRAG_THRESHOLD`, hex-target
6px travel) are layout px at every scale, so the physical movement needed scales with the UI;
persisted draggable-panel positions/sizes and floating-window offsets in localStorage are
layout px (a panel parked at scale 2.0 keeps its layout coordinates when the scale changes).

QA (attempt 2, pasted outcomes): `npx tsc --noEmit -p tsconfig.app.json` clean (exit 0);
`npx eslint` on the ticket dirs plus every additionally touched dir (battle, agenda, navigation,
setup, tutorial, search, tabs, game-shell, movement, library, layout, pages, main.tsx) clean;
targeted vitest on the 5 guard files + useHandDockClear + hoverPlacement + uiScale/
layoutViewport + SettingsModal: 10 files, 94 tests passed; FULL `npx vitest --run`:
479/480 files, 3702/3703 tests passed — the only failure is
`src/entities/lookup/relics.test.ts:66` (lore lane, user hand-editing; out of scope and
untouched here); `npm run build` built in 3m46s (pre-existing chunk warning).
Anti-vacuity: the guard tests were red against the old literals in the reviewer's full run
and are green against the new tokens; the conversion sites are identity at scale 1 in jsdom
(covered by the existing suites above) and follow the same measured pattern as the
browser-verified attempt-1 conversions. `frontend/src/entities/lore/**` was not touched.

### Attempt 3 (final small round)

- `hooks/useScrollToReplayHighlight.ts`: the two centre deltas added to
  `scrollLeft/scrollTop` now go through `clientToLayoutPx` (same pattern as
  `tableNav.goTo`).
- `utils/keepOnScreen.ts`: docblocks put back above their functions -
  `layoutDragDelta` keeps its own, and `clampDragDelta`'s is now in English
  above `clampDragDelta` (it had drifted above `layoutDragDelta` in attempt 2).
- `BottomHandDock/useDockCovered.ts`: the remembered open top is cached in
  layout px (`clientToLayoutPx(rect.top)`; fallback from the layout viewport
  height), converted back to client px only for the `decisionZoneOverlaps`
  comparison, so a scale change cannot strand it in old client px.
- New scale-pinning tests at `--ui-scale: 1.5`:
  `useHandDockClear.test.tsx` "publishes layout px under a UI scale" (client top
  667/768 -> `67px`, not the client `101px`) and `ReactionBannerShell.test.tsx`
  "publishes --banner-slot-h in layout px under a UI scale" (client bottom 180
  -> `120px`, not `180px`).

Anti-vacuity (attempt 3): reverting the banner conversion by edit made its new
test fail (`expected '180px' to be '120px'`); reverting the hand-dock-clear
conversion made its new test fail (`expected '101px' to be '67px'`); both
restored by edit and green again (2 files, 23 tests).

QA (attempt 3): `npx tsc --noEmit -p tsconfig.app.json` clean;
`npx eslint` on the touched files clean (one `void act(...)` added in the new
banner test); vitest on touched dirs (`src/hooks`, `src/utils`,
`BottomHandDock`) 23 files / 157 tests passed; FULL `npx vitest --run`:
479/480 files, 3704/3705 tests passed - the only failure remains
`src/entities/lookup/relics.test.ts:66` (lore lane, untouched here).
`frontend/src/entities/lore/**` was not touched.
