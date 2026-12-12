---
id: T-0436
title: Battle window - summary not under Close battle, fleet captions do not overlap, roll table shows it scrolls, assign-hits box stays in view
status: open
owner: designer
scope: frontend
created: 2026-12-12
---

## Goal

In the combat window every piece is readable: the battle summary sits above the "Close battle" button, not
under it; the background fleet captions do not overlap each other; the combat-roll table either fits or clearly
shows there is more below; when Munitions Reserves and a reroll block are shown, the assign-hits box (text, Auto,
Clear, Confirm losses) is still fully visible.

## Context

- Findings (`docs/audit/2026-12-09/WINDOWS_REVIEW.md`): item 4 (summary under "Close battle"; shots 22.3, 22.1
  unit icon over the button, 07.3 text scrolls under a sticky see-through disabled button), item 5 (background
  captions overlap, 09.1, 07.3), item 6 (roll table cut, no scroll cue; 02.1, 02.2 AFB row, 06.1, 18.1, 19.1,
  10.3, 31.2), N1 (assign-hits box pushed below the fold, 18.3).
- Files: `frontend/src/domains/battle/BattleCenter.tsx:159-188` (roll table), `:550`, `:572` (Munitions / reroll
  blocks), `:617-653` (summary + Close battle); `BattleFleet.tsx:1007-1009` (captions);
  `BattleOverlay.module.css:1401-1412` (`.center`), `:4483-4489` (sticky button).
- Shot keys can be reproduced in the dev UI page (`frontend/src/pages/DevUiPage.tsx`) or via the window sweep
  `frontend/e2e/audit/windows.audit.ts`.

## Steps

1. Close battle: the sticky footer gets an opaque background and the summary is laid out before it with bottom
   padding equal to the footer height; unit icons never overlap the button.
2. Captions: `BattleFleet.tsx` - captions of neighbouring fleets do not overlap (truncate one line with full text
   in `title`, or stack them).
3. Roll table: `.center` - a visible scroll cue (fade + "more below" affordance) when content overflows; the AFB
   row included.
4. Assign hits: Munitions Reserves offer and the reroll block collapse to compact rows (or move above the roll
   table) so the assign-hits box with its buttons stays in view at 1280x800.
5. Tests: role-based vitest in `frontend/src/domains/battle` - Close battle button and Confirm losses are present
   and not `aria-hidden` when Munitions + reroll blocks are present.

## Done when

- The listed shot states look right at 1280x800 and 1920x1080 in the dev UI page.
- Vitest green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/battle
npx vitest --run src/domains/battle
```

## Out of scope

- Names cut in battle header / roll boxes (T-0438). Combat rules, backend.
