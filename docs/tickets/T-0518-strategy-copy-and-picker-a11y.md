---
id: T-0518
title: Strategy small fixes - capped Leadership headline, picker selection announced, typed secondary ability
status: open
owner: builder
scope: frontend
created: 2026-12-14
---

## Goal

When the Leadership token gain is capped, the window headline still promises "+1 token per 3 influence" although no more
tokens can be gained. The strategy card picker does not tell a screen reader which card is selected. The reaction banner's
secondary-ability field is a free string, so a typo would render a wrong sentence silently. This ticket fixes the three.

## Context

- T-0489 nit: "capped Leadership headline still offers +1 per 3 influence" - `frontend/src/domains/strategy/cards/Leadership.tsx`
  (+ test); rule `docs/rules/` Leadership section (the cap comes from the backend view, do not compute a number here).
- T-0427 nits: `aria-pressed` on the selected card; DS `Stack` for the confirm row -
  `frontend/src/shared/ui/StrategyCardPicker/StrategyCardPicker.tsx` (+ test).
- T-0484 nit: `strategyAbility` typed `string`, not a union - `frontend/src/entities/data/types.ts`,
  `frontend/src/domains/game-shell/components/BottomHandDock/ReactionPauseBanner.tsx`; values come from
  `src/core/reaction_pause.py` (`ReactionPause.strategy_ability`).

## Steps

1. `Leadership.tsx` - headline reflects the cap (no "+1 per 3 influence" offer when capped); test.
2. `StrategyCardPicker.tsx` - `aria-pressed` on cards, confirm row in DS `Stack`; test by role.
3. `types.ts` - union of the backend values; `ReactionPauseBanner.tsx` exhaustive switch.

## Done when

- Capped headline test, picker `aria-pressed` test, type-check green with the union.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/strategy/cards src/shared/ui/StrategyCardPicker src/entities/data src/domains/game-shell/components/BottomHandDock
npx vitest --run src/domains/strategy src/shared/ui/StrategyCardPicker src/domains/game-shell/components/BottomHandDock
```

## Out of scope

- Backend Leadership rules; picker visuals.
