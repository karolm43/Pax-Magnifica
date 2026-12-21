---
id: T-0856
title: Techs tab in the hand dock gets its original tile look back, slightly larger
status: open
owner: designer
scope: frontend
created: 2026-12-21
---

## Goal

The Techs tab in the hand dock shows the technology tiles exactly as they looked before T-0848 (the same tile as in
the player panel), only a little larger. T-0848 forced them into the hand-card grid and the user did not ask for
that (user report 2026-12-21: "a regression").

## Context

- T-0848 commit `e75b59d0` added `.techGroup [role="button"]` to the shared `.fan .card` grid rule and two
  `.techGroup [role="button"] > ...` rules in
  `frontend/src/domains/game-shell/components/BottomHandDock/BottomHandDock.module.css` (diff
  `git diff e75b59d0~1 e75b59d0 -- <that file>`), and made the Tech fan a horizontal strip.
- Reference look: the Techs tab at `e75b59d0~1` (shots `fuzz_reports/T-0848/history/2026-12-21-098a4bd7-*` show the
  dock before T-0848; take a fresh baseline from `e75b59d0~1` in a worktree if the Techs tab is not in them).
- Keep from T-0848: the dock tray fixed at 176 px for every tab (no jumping); hand cards unchanged.

## Steps

1. Baseline shot of the Techs tab at `e75b59d0~1` (1920x1080) and at HEAD.
2. `BottomHandDock.module.css` - remove the tech tiles from the hand-card grid rules; restore the pre-T-0848 tech
   tile rules; scale the tiles up slightly (same look, a bit bigger) while they still fit the 176 px tray.
3. Update the tests that pin the T-0848 tech grid (`HandCard.test.tsx`, `BottomHandDock.test.tsx`) to the
   restored look; keep the per-tab tray height test.

## Done when

- Techs tab tiles look like the `e75b59d0~1` baseline, slightly larger; side-by-side shot in `## Result`.
- Dock height identical on every tab; hand cards unchanged.
- tsc, eslint, vitest green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components/BottomHandDock
npx vitest --run src/domains/game-shell src/domains/player/components/PlayerTab src/styles
```

## Out of scope

- Hand card look, the technology tile component itself, the TechnologyOverlay.

## Result
