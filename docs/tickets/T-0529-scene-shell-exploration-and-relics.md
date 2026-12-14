---
id: T-0529
title: Shared scene shell - centred with banner clearance; exploration and relic reveal move onto it
status: open
owner: designer
scope: frontend
created: 2026-12-14
---

## Goal

The exploration draw window (and the relic reveal) sits visibly centred in the free play area, below the top bar and
the reaction banner slot, with its content balanced inside the panel instead of hugging the left. Every fullscreen
scene today hand-rolls its own `position: fixed; inset: 0` overlay; this ticket gives them one shared shell so later
scenes (production, invasion, battle, agenda, technology) can move onto it in follow-up tickets.

## Context

- `frontend/src/ds/FullscreenWindow.tsx:22-23,28-44` - dialog semantics, portal, focus; layout is left to the caller
  (`className`). Test `frontend/src/ds/FullscreenWindow.test.tsx`.
- Exploration: `frontend/src/domains/exploration/ExplorationOverlay.tsx:120-127` (`<FullscreenWindow
  className={styles.overlay} data-fullscreen-overlay data-blocking-scene>`); CSS
  `ExplorationOverlay.module.css:6-12` (`fixed; inset:0; place-items:center; padding:20px`, z 2850), `:34-41` panel
  `min(880px,100%)`, no banner clearance, `:151-156` stage `minmax(260px,340px) minmax(0,1fr)` (left-weighted),
  `:337-342` restore button.
- Relic reveal: `frontend/src/domains/relics/RelicReveal.module.css:14-22` (fixed, flex-centred, hard-coded
  `z-index: 3300` - must come from `frontend/src/styles/zIndexVariables.css`), `RelicRevealScene.tsx`.
- Clearance convention (AGENTS.md window layout): `--map-viewport-top` (`frontend/src/styles/themeSharedTokens.css:31`)
  and `--banner-slot-h`; implemented today only in `frontend/src/shared/ui/AppModal.tsx:50-53`
  (`max(own, --map-viewport-top + 8px, --banner-slot-h + 8px)`).
- Tall-panel pitfall: `frontend/src/domains/setup/GameSetupOverlay.module.css:11-16` avoids `place-items:center`
  because tall panels went above the scroll area at 1280x720 - use `margin: auto` inside a scrolling flex container
  (safe centring) instead.
- T-0524 `docs/audit/2026-12-14/SHELL_REVIEW.md` lists the measured `dx`/`dy` and the exploration/relic findings -
  close all of them.
- Do not touch `frontend/src/hooks/useBlockingScene.ts` (T-0515, T-0521) or `TechnologyOverlay` (T-0521).

## Steps

1. `frontend/src/ds/FullscreenWindow.tsx` (+ `+frontend/src/ds/FullscreenWindow.module.css`) - opt-in
   `layout="scene"`: fixed overlay, `padding-top: max(20px, var(--map-viewport-top) + 8px, var(--banner-slot-h) + 8px)`,
   scrolling flex container with the panel centred by `margin: auto` (safe centring), z-index from a variable passed
   by the caller (`--scene-z`). Default (no `layout`) unchanged.
2. `frontend/src/domains/exploration/ExplorationOverlay.tsx` + `.module.css` - use `layout="scene"`; panel width
   `min(960px, 100%)`; stage balanced (card and options centred as a group; options column no wider than its content
   needs); restore button unchanged.
3. `frontend/src/domains/relics/RelicRevealScene.tsx` + `RelicReveal.module.css` - same shell;
   `frontend/src/styles/zIndexVariables.css` - add `--z-relic-reveal` (keep today's stacking order).
4. `frontend/src/ds/FullscreenWindow.test.tsx` - `layout="scene"` renders the shell class; default does not.
5. Visual check at 1920x1080 and 1366x768 with the reaction banner visible and without (shots in the result; re-run
   `AUDIT_ONLY=exploration,relic npm run e2e:windows` and quote the `centred` check).

## Done when

- Exploration and relic reveal panels are centred in the free area (`centred` check `ok` at both widths), never under
  the top bar or banner, tall content scrolls instead of being cut.
- No hard-coded z-index left in `RelicReveal.module.css`.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/ds src/domains/exploration src/domains/relics
npx vitest --run src/ds src/domains/exploration src/domains/relics src/styles
```

## Out of scope

- Production, invasion, battle, agenda, technology scenes (follow-up tickets after T-0524 and T-0521).
- `useBlockingScene.ts`, `TechnologyOverlay`.
