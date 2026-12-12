---
id: T-0438
title: Full names - hand cards, battle header and roll boxes, technology tiles, Politics cards and speaker seats
status: open
owner: designer
scope: frontend
created: 2026-12-12
---

## Goal

A player can read every card, unit, technology and player name in the hand, battle window, technology overlay
and Politics window. Names wrap to two lines (or shrink one step, never under 12 px) instead of being cut with
"..."; where space truly ends, the full name is in `title` and the accessible name.

## Context

- Finding item 11 (`docs/audit/2026-12-09/WINDOWS_REVIEW.md:52`): hand cards on every map shot (13.3, 23.2, 28.2,
  28.4, 29.3, 32.3, 32.4, 08.1); battle header / roll boxes (01.1, 01.2, 02.2); tech tiles (12.3, 16.1, 16.2,
  30.4); Politics (13.1 cards, 14.1 speaker seats).
- Files: `frontend/src/domains/game-shell/components/BottomHandDock/HandCard.tsx:362`;
  `frontend/src/domains/battle/BattleOverlay.tsx:532`, `BattleCenter.tsx:114`;
  `frontend/src/domains/technology/TechnologyOverlay.tsx:169`; `frontend/src/domains/strategy/cards/Politics.tsx:37`,
  `:141` (+ their CSS modules).
- 12 px floor guard: `frontend/src/styles/minFontSize.test.ts` (T-0299) - stays green.
- Depends on T-0436 (same `BattleCenter.tsx`) and T-0435 (strategy cards folder).

## Steps

1. Replace single-line ellipsis with a two-line clamp for names in the five places; `title` + accessible name
   carry the full name.
2. Hand card width unchanged; tech tiles may grow in height, not width.
3. Extend the existing component tests with one role-based assertion each (full name reachable by
   `getByRole(..., { name })`).

## Done when

- No "..." on the listed shots for names up to 28 characters; vitest + font guard green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components/BottomHandDock src/domains/battle src/domains/technology src/domains/strategy/cards
npx vitest --run src/domains/game-shell/components/BottomHandDock src/domains/battle src/domains/technology src/domains/strategy src/styles
```

## Out of scope

- Layout of the windows themselves (T-0434..T-0437). Data names (backend).
