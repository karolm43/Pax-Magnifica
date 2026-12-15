---
id: T-0565
title: Production on the shared scene shell - no sliced unit rows or planet buttons at 1366, no half-empty columns at 1920
status: open
owner: designer
scope: frontend
created: 2026-12-14
---

## Goal

At 1366x768 the production window cuts the next row of unit cards, the "Place ground forces on" buttons and the
second planet row of the funds column at the panel bottom, with no cue that more exists; planet tiles shrink to
35 px slivers. At 1920 the Capacity and Funds columns are half empty and the grey subtitle is hard to read over the
starfield. After this ticket every control is reachable with a visible cue, tiles keep a readable size, and the
columns use the space they get.

## Context

- Findings `docs/audit/2026-12-14/SHELL_REVIEW.md`: SC-12 (`:87`), SC-13 (`:88`), SC-14 (`:89`), SC-15 (`:90`),
  SC-16 (`:91`), AG-26 (`:118`); pattern 1 and 5 (`:126-136`).
- `frontend/src/domains/production/ProductionOverlay.tsx:381` (`<FullscreenWindow ...>` without `layout`),
  `ProductionOverlay.module.css` (fixed three-column shell).
- Shared shell: `frontend/src/ds/FullscreenWindow.tsx:19-26` (`layout="scene"`, one scroll, `MoreBelowAnchor`,
  `--scene-z`); reference users `ExplorationOverlay.tsx:120-121`, `RelicRevealScene.tsx:50`; T-0529 `## Progress`
  for the hand-dock reserve in `styles/overlays.css:68-70`.
- Planet tiles: reuse the existing planet tile component at its readable minimum width; let the column wrap or scroll
  instead of shrinking tiles (the same squeeze appears in the Council vote tray, T-0568 - do not edit agenda files).
- "Auto" is allowed for spending (AGENTS.md); production rules and payment unchanged.
- Opus screenshot check closes the ticket (T-0542).

## Steps

1. `ProductionOverlay.tsx` - `layout="scene"` (panel = direct child, no own scroll) or record why not.
2. `ProductionOverlay.module.css` - columns size to content at 1920 (no fixed equal thirds), units grid and capacity /
   funds columns never cut without the shell cue at 1366; planet tiles keep their minimum width; subtitle contrast
   meets the design-system text token on dark.
3. Tests in `frontend/src/domains/production/` - shell class present; tile min-width class.
4. Visual check: `AUDIT_ONLY=production npm run e2e:windows` at 1366 and 1920; shots in `## Result`;
   `no-clipped-button` 0 on production keys.

## Done when

- SC-12..SC-16 and AG-26 gone on the shots; `centred` ok and `no-clipped-button` 0 on production keys.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/production
npx vitest --run src/domains/production
```

## Out of scope

- The fleet-pool / capacity modal over production (SC-11, T-0571), hidden combat or council under production
  (SC-17/18, T-0569), `frontend/src/ds/**`, production rules.
