---
id: T-0570
title: Status phase window uses the free area - objectives and redistribution never cut while space remains
status: open
owner: designer
scope: frontend
created: 2026-12-14
---

## Goal

The Status phase window is a short fixed rectangle: at 1366 it is 434 px tall and top-anchored, so objective cards
and redistribution rows are cut at its bottom (only the More-below pill hints at them) while free space remains below;
at 1920 it is anchored low, its bottom edge over the hand dock, with a dead empty grid cell in 3-player games. After
this ticket the window is centred in the free area and as tall as its content allows, and the grid has no empty cell.

## Context

- Findings `docs/audit/2026-12-14/SHELL_REVIEW.md`: SC-07 (`:82`, verified), SC-08 (`:83`), SC-09 (`:84`),
  SC-10 (`:85`); pattern 3 (`:132`).
- `frontend/src/domains/game-shell/components/StatusPhasePanel/StatusPhasePanel.module.css:148` (fixed height),
  `StatusPhasePanel.tsx:38` (`MoreBelowCue`, `useMoreBelow`).
- Clearance tokens: `--map-viewport-top`, `--banner-slot-h`, `--hand-dock-clear` (see `frontend/src/ds/FullscreenWindow.tsx:19-26`
  and `frontend/src/shared/ui/AppModal.tsx` for how they combine). The window never covers the top bar, the banner slot
  or the hand dock.
- WINDOWS_VERIFY K (status REDISTRIBUTE `no-clipped-button`) is the same problem.
- Opus screenshot check closes the ticket (T-0542).
- Balanced layout, no jumping: `docs/UI_DECISIONS.md` (f) (user decision 2026-12-16).

## Steps

1. `StatusPhasePanel.module.css` - height `min(content, free area)`, centred vertically in the free area; grid columns
   follow the player count (no empty cell at 3 players).
2. `StatusPhasePanel.tsx` - only if markup must change for the grid; cue stays.
3. Tests in `StatusPhasePanel/` for the grid class per player count.
4. Visual check: `AUDIT_ONLY=status- npm run e2e:windows` at 1366 and 1920 (REDISTRIBUTE and SCORE_OBJECTIVES);
   shots in `## Result`; `no-clipped-button` 0 on status keys.

## Done when

- SC-07..SC-10 gone on the shots; status windows centred (`centred` ok) and not over the hand dock.
- (f) checked by eye at 1366x768 and 1920x1080; what was checked is listed in `## Result`.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components/StatusPhasePanel
npx vitest --run src/domains/game-shell/components/StatusPhasePanel
```

## Out of scope

- Status phase rules and steps, the hand dock, other game-shell components.
