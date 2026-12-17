---
id: T-0662
title: Hand dock is visible and usable during battle (fullscreen scenes sit below the dock, modals above it)
status: open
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
