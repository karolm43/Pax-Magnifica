---
id: T-0856
title: Techs tab in the hand dock gets its original tile look back, slightly larger
status: done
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

## Progress

- Baseline worktree ready at `1e3b3455`. `BottomHandDock.tsx:156` already renders shared Tech tiles in list items; `BottomHandDock.module.css:310,396` forces the portrait layout. Next: capture baseline and unmodified HEAD, restore wrapping and size only the dock tiles.

- Initial shots at both sizes: baseline showed horizontal tiles, but Vite denied worktree fonts and strategy opening raced the HEAD capture. Re-capture with explicit font access and scope to `Your hand` (`BottomHandDock.tsx:619`). Tests updated (`BottomHandDock.test.tsx:153`, `HandCard.test.tsx:129`); next run them against unchanged CSS.

- Both new assertions failed on HEAD (30 passed, 2 failed). HEAD captures confirmed 78 × 146 portraits at 1920. Restored baseline fan/group wrapping and 110% list-item zoom (`BottomHandDock.module.css:395–411`), retaining the 176 px tray and T-0849 floor. Next: QA and final comparison; expand only when collapsed (`BottomHandDock.tsx:427`).

- tsc and ESLint passed; Vitest 971/971 passed. Baseline 1920 with fonts has 26 px tiles. Strategy overlay collapsed the dock during resize (`BottomHandDock.tsx:427`); wait for the strategy fan before expanding for both captures.

## Result

`BottomHandDock.module.css` restores the wrapping Tech groups and scales each list item to 110%. The fixed tray, hand-card rules and T-0849 dock floor are unchanged. `BottomHandDock.test.tsx` and `HandCard.test.tsx` guard the split.

Playwright, Jol-Nar, Techs open: baseline `1e3b3455` (left) vs patched `9941a84c` (right). Tile heights increased from 26 to 28.59 px and from 22.09 to 24.30 px respectively. All four labels fit. The wider dock fits one row; its height matches unmodified HEAD at both sizes.

![1920 × 1080](../../fuzz_reports/T-0856/compare-1920.png)
![1366 × 768](../../fuzz_reports/T-0856/compare-1366.png)

Full screenshots: `fuzz_reports/T-0856/{baseline,head,after}-{1920,1366}.png`. All three requested QA commands passed (135 files, 971 tests); `git diff --check` clean. Build and backend tests skipped: no import, asset, configuration or backend changes. No pending decisions.

### Anti-vacuity

With the updated tests and original HEAD CSS, both targeted files failed: `BottomHandDock.test.tsx` found a non-wrapping Tech strip and `HandCard.test.tsx` found no standalone portrait rule. After the CSS change both pass, including the existing 176 px tray guard.

- Opus shot check: OK (fuzz_reports/T-0856/compare-1920.png, compare-1366.png) - pre-T-0848 tile look, ~10% larger, one row, tray height unchanged.
