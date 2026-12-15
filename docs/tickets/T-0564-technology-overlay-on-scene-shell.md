---
id: T-0564
title: Technology research on the shared scene shell - whole tree reachable with a scroll cue, banner clearance, no empty detail pane
status: open
owner: designer
scope: frontend
created: 2026-12-14
---

## Goal

In the Technology research window the tree is cut at the panel bottom: tier-3 tiles and unit upgrades are sliced
and nothing says there is more (12 cut buttons at 1366, 16 under a reaction banner). The right detail pane takes
about 40 % of the width and stays empty except a hint. After this ticket every tile is reachable, a "More below"
cue shows when the tree is taller than the screen, the window sits under the reaction banner instead of under it,
and the detail pane does not steal width while nothing is selected.

## Context

- Findings `docs/audit/2026-12-14/SHELL_REVIEW.md`: SC-02 (`:77`), SC-03 (`:78`), SC-04 (`:79`), AG-08 (`:102`);
  pattern 1 (`:126-129`).
- Shared shell (T-0529): `frontend/src/ds/FullscreenWindow.tsx:19-26` - `layout="scene"` gives a fixed overlay
  centred in the free area below `--map-viewport-top` and `--banner-slot-h`, one scroll, the "More below" cue
  (`MoreBelowAnchor`), z-index from `--scene-z`. The direct child is the panel; the panel itself must not scroll.
  Already used by `frontend/src/domains/exploration/ExplorationOverlay.tsx:120-121` and
  `frontend/src/domains/relics/RelicRevealScene.tsx:50` - copy that pattern.
- T-0529 lessons (its `## Progress`): `styles/overlays.css:68-70` adds a hand-dock bottom reserve to every
  `[data-fullscreen-overlay]`; the shell top already compensates (`--hand-dock-clear`). Do not re-add literals.
- `frontend/src/domains/technology/TechnologyOverlay.tsx` + `.module.css` (T-0499 clip frame + padded inner scroll,
  cut corners). Portal views hide under a blocking scene (T-0521, `frontend/src/hooks/useBlockingScene.ts`) - keep.
- Technologies are chosen only in `TechnologyOverlay` (AGENTS.md); behaviour, selection and payment stay as they are.
- Layers only from `frontend/src/styles/zIndexVariables.css`.
- Opus screenshot check closes the ticket (T-0542).

## Steps

1. `TechnologyOverlay.tsx` - move onto `FullscreenWindow layout="scene"` (or, if the portal structure prevents it,
   apply the same clearance tokens and the shared `MoreBelowAnchor`; record why in `## Result`).
2. `TechnologyOverlay.module.css` - the tree is never clipped without a cue; tier-3 and unit-upgrade rows reachable at
   1366x768 with and without a reaction banner; the detail pane collapses to a narrow strip (or overlays the tree
   edge) while nothing is selected, full width when a tech is selected.
3. Tests in `frontend/src/domains/technology/` - shell class / cue rendered; detail pane state classes.
4. Visual check: `AUDIT_ONLY=technology npm run e2e:windows`; shots at 1366 and 1920, with and without a reaction
   banner, in `## Result`; `no-clipped-button` 0 on technology keys.

## Done when

- SC-02, SC-03, SC-04, AG-08 gone on the shots; `no-clipped-button` 0 and `centred` ok on technology keys.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/technology
npx vitest --run src/domains/technology src/ds
```

## Out of scope

- `frontend/src/ds/**` (the shell is final; ask the orchestrator if it really needs a change),
  `useBlockingScene.ts`, research rules or payment, the reaction banner itself (T-0563).
