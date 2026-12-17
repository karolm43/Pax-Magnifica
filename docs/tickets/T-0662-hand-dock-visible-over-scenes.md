---
id: T-0662
title: Hand dock is visible and usable during battle (fullscreen scenes sit below the dock, modals above it)
status: done
owner: builder
scope: frontend
created: 2026-12-16
---

## Goal

During space and ground combat I see my hand dock at the bottom and can play cards from it, as the 2026-12-09
decision says ("battle keeps the hand"). Today the battle scene paints over the dock and the bottom of the battle
is an empty band where the dock should be. Real modals (settings, confirm dialogs) still cover the dock.
The battle (and every scene window) also starts exactly under the real top chrome on every width, not under a
guessed height.

## Context

- Cause (explore 2026-12-16): `BattleOverlay` (`frontend/src/domains/battle/BattleOverlay.tsx:506-521`, `KEEPS_HAND`
  at `:514`) renders through `FullscreenWindow` (`frontend/src/ds/FullscreenWindow.tsx:98`) into `#ds-portal-root`
  (`frontend/src/ds/overlays.tsx:32-44`), which is a stacking context at `z-index: var(--z-app-modal, 3500)`
  (`frontend/src/ds/base.css:74-77`). The dock (`BottomHandDock.module.css:11-16`, `--z-bottom-dock: 3050`) lives in
  `#root`, so 3050 < 3500 and the battle's opaque `--ds-deck` background covers it. Comments in
  `zIndexVariables.css:53-56,75-79`, `overlays.css:62-68`, `BottomHandDock.module.css:14-15` assume battle 2900 <
  dock 3050 - wrong in the browser. Introduced by `a232d2b7` (FullscreenWindow on the portal); surfaced by T-0567.
- `useDockCovered` (`BottomHandDock/useDockCovered.ts:28-30`) and `KEEPS_HAND_ATTRIBUTE`
  (`frontend/src/hooks/useDecisionZone.ts:29-32`) are correct logically; only the stacking is wrong.
- Top offset: `--map-viewport-top` is 114 px on `:root` (`frontend/src/styles/themeSharedTokens.css:29-31`), but the
  real chrome is overridden only on `.mainBackground` (`frontend/src/shared/ui/map/MapUI.module.css:228-233,243-248`:
  104 px on desktop, 140 px with channel links on narrow widths). Portaled scenes read the `:root` value, so the
  battle starts 10 px too low on desktop and 26 px under the tab strip on narrow widths
  (`BattleOverlay.module.css:15`, `FullscreenWindow.module.css:32-36`).
- Layers only from `frontend/src/styles/zIndexVariables.css`; current test `zIndexVariables.test.ts:43-46` does
  not see the portal-root context.
- Other scene users of the same portal: grep `layout="scene"` / `SceneShell` (Council, technology, production
  grant). They must keep their current order relative to each other and to the dock decision of each
  (`data-keeps-hand` vs covering).

## Steps

1. `frontend/src/styles/zIndexVariables.css`, `frontend/src/ds/base.css`, `frontend/src/ds/overlays.tsx`,
   `frontend/src/ds/FullscreenWindow.tsx` - give scene windows a portal layer below `--z-bottom-dock` and keep
   modals/popovers in the modal layer above it (e.g. a separate scene portal root with its own token). Update
   the stale comments listed above.
2. `frontend/src/styles/themeSharedTokens.css` (and `MapUI.module.css` if the override moves) - make
   `--map-viewport-top` resolve to the real chrome height at `:root` for the same media conditions, so portaled
   windows read the same value as the map.
3. `frontend/src/styles/zIndexVariables.test.ts` - assert scene layer < dock < modal layer, including the portal
   roots' own z-index.
4. `frontend/src/ds/FullscreenWindow.test.tsx` - a scene renders into the scene layer; a modal into the modal layer.
5. `frontend/e2e/tactical-flow.e2e.ts` - at the space combat step assert the hand dock is visible
   (`toBeVisible`, not covered at its centre via `elementFromPoint`) and the battle dialog's top equals the bottom of
   the top chrome (± 1 px).

## Done when

- Space and ground combat at 1280, 1366, 1920: the hand dock is visible and clickable over the battle; the battle
  stage's bottom reserve shows the dock, not an empty band; the battle top touches the top chrome with no gap and no
  overlap.
- Settings / confirm modals still cover the dock; Council, technology and grant windows keep their current
  covering behaviour.
- New unit and e2e assertions green; `### Anti-vacuity`: the z-order test fails on the old portal root.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/ds src/styles src/domains/battle src/domains/game-shell/components/BottomHandDock
npx vitest --run src/ds src/styles src/domains/battle src/domains/game-shell/components/BottomHandDock
npm run e2e:flow
```

## Out of scope

- Battle window look and its framed header (T-0663), dock look (T-0636), invasion scene (T-0665).

## Result

### Changed files

- `frontend/src/styles/zIndexVariables.css` - added `--z-scene-portal: 3000` (scene stacking context below
  `--z-bottom-dock: 3050`, modal layer stays `--z-app-modal: 3500`); updated the grant-window and reaction-banner
  comments to name the scene portal.
- `frontend/src/ds/base.css` - `#ds-portal-root` remains the modal layer; added `#ds-scene-portal-root` at
  `var(--z-scene-portal, 3000)` for portaled `FullscreenWindow` scenes.
- `frontend/src/ds/overlays.tsx` - added `getScenePortalRoot()` / `#ds-scene-portal-root`; both portal roots are
  created lazily and reused (StrictMode double renders cannot duplicate them). Modals, Drawers, Popovers,
  Tooltips and Selects stay on `getPortalRoot()`.
- `frontend/src/ds/FullscreenWindow.tsx` - every `FullscreenWindow` (scene shell or default layout) portals into
  the scene root instead of the modal root.
- `frontend/src/ds/FullscreenWindow.test.tsx` - new assertions: scene/default `FullscreenWindow` render in
  `#ds-scene-portal-root` (not `#ds-portal-root`); `Modal` renders in `#ds-portal-root` (not the scene root);
  StrictMode creates one root per layer.
- `frontend/src/styles/zIndexVariables.test.ts` - asserts scene portal token < dock < modal token, the portal
  roots' own z-index declarations, and that `FullscreenWindow` uses `getScenePortalRoot()`.
- `frontend/src/styles/themeSharedTokens.css` - moved the real per-width tab-strip/viewport-top overrides to
  `:root` (desktop `44px`, narrow channel-links `80px` via `:root:has([data-channel-links])`, clean view `0px`)
  so portaled scenes read the same `--map-viewport-top` as the map.
- `frontend/src/shared/ui/map/MapUI.module.css` - removed the old `.mainBackground` viewport-top/media override
  blocks (now at `:root`); kept the clean-view strip rule.
- `frontend/src/styles/overlays.css`, `frontend/src/domains/game-shell/components/BottomHandDock/BottomHandDock.module.css`
  - updated the stale stacking comments.
- `frontend/e2e/tactical-flow.e2e.ts` - at the battle step (space and ground combat) asserts the hand dock is
  visible, its centre is hit-tested back to the dock via `elementFromPoint`, and the battle dialog top equals the
  measured bottom of the real top chrome (header + main tab strip) within ±1 px.

### QA

- `cd frontend; npx tsc --noEmit -p tsconfig.app.json` -> TypeScript: No errors found.
- `cd frontend; npx eslint src/ds src/styles src/domains/battle src/domains/game-shell/components/BottomHandDock`
  -> ESLint: No issues found.
- `cd frontend; npx vitest --run src/ds src/styles src/domains/battle src/domains/game-shell/components/BottomHandDock`
  -> PASS (620) FAIL (0).
- `cd frontend; npm run e2e:flow` -> 1 passed (1.6m), click budget unchanged, panel position 0 px moves.

Skipped checks: backend QA not run (frontend-only change); separate 1280/1366/1920 browser runs not part of the
ticket QA command (the flow spec uses its fixed 1600x900 viewport). No open questions.

### Anti-vacuity

- Old portal root (temporarily reverted `base.css` to the single `#ds-portal-root` and `FullscreenWindow` to
  `getPortalRoot()`):
  - `npx vitest --run src/styles/zIndexVariables.test.ts src/ds/FullscreenWindow.test.tsx` failed:
    - z-order test: `AssertionError: expected '\r\n\r\n*,\r\n*::before …' to match /#ds-scene-portal-root\s*\{[^}]*z-index/` at `src/styles/zIndexVariables.test.ts:56`.
    - scene portal test: `AssertionError: expected null not to be null` at `src/ds/FullscreenWindow.test.tsx:71` (scene=false and scene=true).
    - StrictMode scene root test: `expected '' to have a length of 1 but got +0` at `src/ds/FullscreenWindow.test.tsx:99`.
  - `npm run e2e:flow` failed: `Error: hand dock centre is covered by div._stage_155do_39` at `e2e/tactical-flow.e2e.ts:240` (expected `true`, received `false`).
  - Restored -> vitest `PASS (19) FAIL (0)` for the two files; full QA green as above.
- Old top offset (temporarily removed the new `:root` media blocks and restored the old `.mainBackground`
  desktop override, so root stayed 114 px while the chrome was 104 px):
  - `npm run e2e:flow` failed: `Error: battle top 114px vs top chrome bottom 104px`, expected `<= 1`, received `10`, at `e2e/tactical-flow.e2e.ts:248`.
  - Restored -> final `npm run e2e:flow` green (1 passed, 1.6m) and final unit/type/lint QA green.

### Attempt 2 - reviewer CHANGES_REQUESTED (user decision 2026-12-17: dock > battle > grant)

User decision recorded: option 1 - final order is dock (3050) > battle (scene portal 3000) > grant (2950).
The waiting conflict between T-0440's old token order and T-0569's battle-covers-grant behaviour is resolved
in favour of this order; the grant still stays above Council/technology (2700).

Changes this round:
- `frontend/src/styles/zIndexVariables.css` - lowered `--z-grant-window` from 3180 to 2950 (below
  `--z-scene-portal: 3000` and `--z-bottom-dock: 3050`, above battle's local token 2900 and above
  Council/technology 2700); updated the scene-portal comment to name only `data-keeps-hand` scenes and the
  grant/relic/setup comments to state the final order.
- `frontend/src/ds/FullscreenWindow.tsx` - only `data-keeps-hand` scenes (`KEEPS_HAND`: battle, invasion)
  portal into `#ds-scene-portal-root`; covering scenes (relic reveal, exploration, setup) keep the old
  `#ds-portal-root` and its order. Comments updated.
- `frontend/src/ds/FullscreenWindow.test.tsx` - pins both `KEEPS_HAND` layouts (battle `layout="scene"`,
  invasion default) in the scene root and both covering layouts (relic/exploration and setup) in the modal
  root; Modal and StrictMode pins kept.
- `frontend/src/styles/zIndexVariables.test.ts` - updated T-0440's token assertion (`z-grant-window` >
  `z-battle-overlay`, but < `z-scene-portal` and < `z-bottom-dock`, > `z-overlay-window`); added a computed
  document-context stacking test using a real rendered `KEEPS_HAND` FullscreenWindow, a real `[data-grant-window]`
  element and the dock, asserting `dock > battle > grant`; pinned `:root --map-viewport-top` (desktop 104,
  narrow 114, narrow with channel links 140, clean view 0) and Box/GameMapPage `[data-channel-links]` absence
  when `hasChannelLinks` is false.
- `frontend/src/domains/battle/BattleOverlay.tsx`, `frontend/src/domains/production/ProductionOverlay.tsx` -
  comments only, stating the final `dock > battle > grant` order (`2950` grant, `3000` scene portal, `3050` dock).
- `frontend/e2e/tactical-flow.e2e.ts` - NIT: `header` lookup scoped to `#root header` (site top bar), keeping
  the e2e dock/top-chrome assertions unchanged.

QA (frontend/):
- `npx tsc --noEmit -p tsconfig.app.json` -> TypeScript: No errors found.
- `npx eslint src/ds src/styles src/domains/battle src/domains/game-shell/components/BottomHandDock` -> ESLint:
  No issues found.
- `npx vitest --run src/ds src/styles src/domains/battle src/domains/game-shell/components/BottomHandDock` ->
  PASS (625) FAIL (0).
- `npm run e2e:flow` -> 1 passed (1.6m), click budget unchanged, panel position 0 px moves.

### Anti-vacuity (Attempt 2)

- Grant order: temporarily restored `--z-grant-window: 3180` -> computed stacking test failed
  `AssertionError: expected 3000 to be greater than 3180` at `src/styles/zIndexVariables.test.ts:168`;
  restored to 2950 -> green.
- KEEPS_HAND portal split: temporarily changed `FullscreenWindow`'s portal root to always
  `getScenePortalRoot()` -> both covering-scene tests failed `AssertionError: expected null not to be null`
  at `src/ds/FullscreenWindow.test.tsx:86`; restored the `keepsHand ? getScenePortalRoot() : getPortalRoot()`
  conditional -> green.
- `:root` viewport values: temporarily set the clean-view `--map-viewport-top` to `114px` -> viewport test
  failed `expected '\r\n  --map-tabs-height: 0px; …' to match /--map-viewport-top:\s*0px;/` at
  `src/styles/zIndexVariables.test.ts:244`; with clean fixed and channel-links strip temporarily set to
  `54px` -> failed `expected 54 to be 80` at `src/styles/zIndexVariables.test.ts:253`. Restored 80px/0px ->
  final type/lint/vitest/e2e QA green above.
