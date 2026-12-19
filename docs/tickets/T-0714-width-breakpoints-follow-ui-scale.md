---
id: T-0714
title: Width breakpoints follow the scaled layout width, not the raw window (UI scale)
status: done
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

## Result

Mechanism: `state/uiScale.ts` computes boolean layout-size attributes on `<html>` from `innerWidth/Height / scale`
(`data-{lw,lh}-{max,min,lt,gt}-<key>`, 33 width + 10 height thresholds, em -> 16 layout px, inclusive/exclusive
bounds kept; header documents the choice and bucket list). `applyUiScale` recomputes them, `useUiScale` also has a
resize listener for resizes inside the scale floor/cap, and `main.tsx` applies the initial effective scale before
React mounts (first paint has zoom + attributes). All 108 width/height `@media` blocks in 61 CSS files are now
flat selectors with zero added specificity: `:where(:global(html[...])) .x` in modules, `:where(html[...]) .x` /
`:root:where([...])` in plain CSS (`themeSharedTokens.css` `--map-tabs-height` / `--map-viewport-top` included).
Existing `@container` queries already measure layout px and were left alone.

Changed files:
- `frontend/src/state/uiScale.ts` (+ `uiScale.test.ts`: buckets for 1920x1080@1.0, 2560x1440@1.083, 1920x1080@1.5,
  1366x768@0.85, boundary strictness, DOM sync and floor-resize listener), `frontend/src/main.tsx`
  (pre-mount `applyUiScale`).
- `frontend/src/styles/noWindowMediaQueries.test.ts` (new guard: 0 offenders; explicit print / `prefers-*` /
  `hover` / `pointer` allowlist; rejects range syntax such as `1100px < width <= 1366px`).
- `frontend/src/styles/zIndexVariables.test.ts` (updated the two `:root` theme selector regexes for `:where`).
- 61 CSS files (108 blocks) converted: `src/domains/agenda/AgendaOverlay.module.css`,
  `auth/AuthPrompt.module.css`, `battle/BattleOverlay.module.css`, `briefing/FactionBriefing.module.css`,
  `exploration/ExplorationOverlay.module.css`, `game-shell/components/{BottomHandDock/BottomHandDock,
  BottomHandDock/HeldPlayBanner,GameStatePanel,GeneralArea,KeyboardShortcutsModal/KeyboardShortcutsModal,
  KeyMoments/KeyMomentStage,ResourceBar/ResourceBar,TabsControls/TabsControls,
  TacticalActionWindow/TacticalActionWindow,TurnControls/TurnControls}.module.css`,
  `invasion/InvasionOverlay.module.css`, `library/ComponentsLibrary.module.css`,
  `map/components/{CapacityModal,layers/PdsOverlayLayer}.module.css`, `navigation/SeatBar.module.css`,
  `network/{LobbyBrowser,LobbyRow,LobbyScreens}.module.css`, `offers/AbilityPrompts.module.css`,
  `search/BoardSearch.module.css`, `settings/components/SettingsModal.module.css`,
  `setup/{FactionSummary,GameSetupOverlay,HomeSetupPanel}.module.css`,
  `setup/creator/{LobbyCreator,MiltyPreview,SliceSettingsModal}.module.css`,
  `setup/preview/{FactionPreview,FactionPreviewModal}.module.css`,
  `setup/room/{DraftTable,FactionBoard,LobbyRoom,SeatRow,milty/MiltyDraft}.module.css`,
  `strategy/StrategyPrompt.module.css`, `tabs/components/HeaderMenu.module.css`,
  `technology/TechnologyOverlay.module.css`, `tutorial/HowToPlayModal.module.css`,
  `victory/VictoryScreen.module.css` (all under `frontend/src/domains/`), `src/ds/{base.css,
  FullscreenWindow.module.css,PageFrame.module.css}`, `src/pages/{MainMenu,home/LearnTiles,home/SagaCard,
  home/Transmission,public/codex/CodexGallery,public/NewsPage,public/round/RoundTimeline}.module.css`,
  `src/shared/ui/{FloatingRefreshButton,Footer,hudChrome,map/MapUI,primitives/MapSurveyLoader,
  StrategyCardPicker/StrategyCardPicker}.module.css`, `src/styles/themeSharedTokens.css`.

QA (`cd frontend`):
- `npx tsc --noEmit -p tsconfig.app.json`: exit 0, no output.
- `npx eslint src/state src/styles`: exit 0, no output. Also `npx eslint src/main.tsx`: exit 0.
- `npx vitest --run src/state src/styles src/shared src/domains/game-shell`: 152 files / 1160 tests passed (40.1s).
- `npx vitest --run src/state src/styles src/shared src/domains` (whole domains): 414 files / 3153 tests passed,
  2 files / 5 tests failed, both pre-existing and untouched by this ticket: `InvasionStart.test.tsx` (its
  `vi.mock("@/ds")` lacks the existing `useMoreBelow` export) and `TableRoll.layout.test.ts:33` (expects
  `width: 268px` in `TurnControls.module.css` `.cardZone`, while HEAD already has `width: max-content;
  min-width: 268px`).
- `npm run build`: exit 0, built in 1m 59s (chunk-size warning only); built CSS verified to contain
  `:where(html[data-lw-...]) .<hashed class>`.
- `npx vitest --run src/state/uiScale.test.ts src/styles/noWindowMediaQueries.test.ts
  src/styles/zIndexVariables.test.ts`: 3 files / 37 tests passed.

Skipped / tooling note: `npm run e2e:shell` was started for before shots but its 22-screen sweep exceeded the
600s command cap at 18/22 and its dev server would have hot-reloaded during the edits, so its shots were not
used. The T-0705 shot script is not in the repo; recreated it in temp (`%TEMP%\opencode\t714\t714_shots.js`,
`t714_match.js`) against the same isolated servers (backend :8100 seeded with `fuzz_reports/windows`, Vite :5273).

Shots (all under `C:\Users\Karol\AppData\Local\Temp\opencode\t714\`):
- `match-before\{1920-menu,1920-creator,1920-hud}.png` and `match-after\{1920-menu,1920-creator,1920-hud}.png`
  (1920x1080 @ 100%, seeded PRNG + frozen animations, HUD from the same seed save): PIL pixel diff = 0 for all
  three pairs (before/after byte-identical breakpoints).
- `before\{1920-100,2560-auto,2560-150,1366-auto}-{menu,creator,hud}.png` and `after\...` (solo-game sweep):
  at 2560x1440 slider 150% (effective 1.625x -> 1575px layout) the before shot keeps the top-bar counters in one
  clipped row while the after shot wraps them to the second row per the <=1750 rule; 2560 auto (2363px layout)
  and 1366 (1607px layout) captured. Menu art and the solo map are random between runs, so those pairs differ in
  content, not breakpoints (the deterministic 1920 pair is the equality proof).

### Anti-vacuity

- Guard test: temporarily put `@media (max-width: 61.99em) { .footer { position: static; } }` back into
  `shared/ui/Footer.module.css`; `npx vitest --run src/styles/noWindowMediaQueries.test.ts` failed at
  `noWindowMediaQueries.test.ts:68` (`expected [ "shared/ui/Footer.module.css: @media (max-width: 61.99em)" ]
  to deeply equal []`); restored the `:where(:global(html[data-lw-max-991_84]))` rule -> 3/3 passed.
- Scale sync test: commented out `syncLayoutBreakpoints(effective)` in `applyUiScale`; `uiScale.test.ts:183`
  (`expect(root.hasAttribute("data-lw-min-1750")).toBe(true)`) failed; restored -> 21/21 passed.
- Floor-resize listener test: commented out `window.addEventListener("resize", onResize)` in the `useUiScale`
  sync effect; `uiScale.test.ts:237` (`expect(root.hasAttribute("data-lw-max-1100")).toBe(true)`) failed;
  restored -> 21/21 passed.

Open notes:
- JS `matchMedia("(max-width: ...)")` calls remain raw-window in
  `pages/public/round/RoundTimeline.tsx:101` and `domains/rules/RulesBrowserPage.tsx:50`; out of this ticket's
  CSS scope but they can disagree with CSS at non-1.0 scale.
- No changes to `frontend/src/entities/lore/**` or `pages/home/portraitFraming.ts`; no backend or commit.

### Attempt 2 (reviewer CHANGES_REQUESTED fixes)

- **SHOULD_FIX 1 (`styles/noWindowMediaQueries.test.ts`):** detector now splits every query on top-level
  commas and `and` segments and checks each segment separately (`splitMediaList` / `splitAndSegments` /
  `isOffendingSegment`); the allowlist is anchored per normalised segment, so `(hover: hover) and
  (max-width: 900px)`, `(max-width: 900px), print`, `print, (max-width: 900px)`,
  `(prefers-reduced-motion: reduce) and (min-width: 48em)` and `screen and (max-height: 800px), ...` all fail
  while `print`, `screen`, `(hover: hover) and (pointer: fine)`, `(prefers-reduced-motion: reduce), print` pass.
  `mediaQueries` regex is case-insensitive and accepts `@media(` with no space. Guard self-tests added for all
  those literal strings plus uppercase/no-space extraction.
- **SHOULD_FIX 2 (JS layout width):** added `useLayoutBreakpoint(op, threshold, axis = "width")` +
  `matchesLayoutBreakpoint` in `state/uiScale.ts` (reads `layoutViewportSize(getUiScale())` and re-evaluates on
  window `resize` and `UI_SCALE_EVENT`; boundary semantics identical to the CSS attributes).
  `pages/public/round/RoundTimeline.tsx` now uses `useLayoutBreakpoint("max", 720)` (removed `NARROW_QUERY`
  `matchMedia`); `domains/rules/RulesBrowserPage.tsx` uses `useLayoutBreakpoint("max", 768)` (removed
  `useMediaQuery`/`NARROW_QUERY`); `ds/disclosure.tsx` documents that `useMediaQuery` is for OS/preference
  queries only. Tests: `uiScale.test.ts` covers boundary rules, UI-scale/event updates, resize and the height
  axis; `RoundTimeline.test.tsx` narrow test sets 900 px window at `--ui-scale: 1.5` (600 layout px <= 720)
  and still moves with ArrowDown.
- **Pre-existing reds (test files only):** `domains/invasion/InvasionStart.test.tsx` `@/ds` mock now provides
  `useMoreBelow` and `MoreBelowCue`; `domains/dice/TableRoll.layout.test.ts` expects `min-width: 268px` on
  `.cardZone` and keeps `width: 268px` on `.actionZone` (both also check the shared `right` edge).
- **NIT:** `syncLayoutBreakpoints` now derives stale `data-lw-*` / `data-lh-*` attributes from the live
  `document.documentElement.attributes` (removed module-level `appliedBreakpointAttributes`), so HMR resets
  cannot leave stale flags. No CSS changes and no new shots needed.
- **Changed files:** `frontend/src/state/uiScale.ts`, `state/uiScale.test.ts`,
  `styles/noWindowMediaQueries.test.ts`, `pages/public/round/RoundTimeline.tsx`,
  `pages/public/round/RoundTimeline.test.tsx`, `domains/rules/RulesBrowserPage.tsx`, `ds/disclosure.tsx`,
  `domains/invasion/InvasionStart.test.tsx`, `domains/dice/TableRoll.layout.test.ts`.
- **QA (`cd frontend`):**
  - `npx tsc --noEmit -p tsconfig.app.json`: exit 0, no output.
  - `npx eslint src/state src/styles src/main.tsx src/pages/public/round/RoundTimeline.tsx
    src/pages/public/round/RoundTimeline.test.tsx src/domains/rules/RulesBrowserPage.tsx
    src/domains/invasion/InvasionStart.test.tsx src/domains/dice/TableRoll.layout.test.ts
    src/ds/disclosure.tsx`: exit 0, no output.
  - `npx vitest --run src/state src/styles src/shared src/domains src/pages`: **433 files / 3395 tests passed**
    (118.75s), exit 0 — fully green.
  - `npm run build`: exit 0, built in 1m 59s (chunk-size warning only).

#### Anti-vacuity (Attempt 2)

- Guard segmentation: temporarily restored the old whole-query allowlist short-circuit; guard self-test
  `checks every comma and \`and\` segment; an allowlisted segment cannot hide a window query` failed at
  `noWindowMediaQueries.test.ts:161` (`expected false to be true`, first combo assertion); restored -> 4/4
  passed.
- Shared hook: commented out both `window.addEventListener("resize"/UI_SCALE_EVENT, update)` lines;
  `uiScale.test.ts:225` (`expected false to be true` after `applyUiScale(1.5)`) and `uiScale.test.ts:241`
  (`expected true to be false` after the resize event) failed; restored -> 24/24 passed.

No blockers; no commit.
