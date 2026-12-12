---
id: T-0444
title: Command token piles stay inside their pool and the player area at any count
status: open
owner: designer
scope: frontend
created: 2026-12-12
---

## Goal

With many command tokens (e.g. 7 tactic, 8+ fleet, 16 in reinforcements, Mahact edict tokens, PAX extra
tokens), the tokens drawn in each pool of the command sheet stay inside that pool's sector and never spill out of
the player area. The number stays readable; past what fits, the pile tightens and then shows "+n".

## Context

- User report 2026-12-12: "command tokens go outside the player area when there are many of them". Not caught by
  the window sweep (it does not open the player board with high counts).
- Command sheet: `frontend/src/domains/player/components/PlayerTab/board/CommandWing.tsx` - `PILE_MAX = 8`
  (`:28`), `Pile` (`:121-151`, overlapping row of `CommandCounter`, `+n` at `:148`), `TgPile` (`:154-164`),
  `Pool` placed by `anchorStyle` (`:59-65`, `:83-89`), pools `:235-280+` (tactic, fleet incl. edict, strategy,
  trade goods, reinforcements).
- Styles: `CommandWing.module.css` - `.wing:4`, `.mat:19`, `.pool:94`, `.pile:132`,
  `.pool[data-kind="reinf"] .pile:142`, `.token:146`, `.more:165`.
- Other places that draw command tokens in the player area - check them with the same high counts:
  `frontend/src/domains/player/components/CCPool/CCPool.tsx`,
  `PlayerCardShared/LogisticsPlate.tsx:58`, `PlayerCardShared/StoresStrip.tsx:59`,
  `UnitCard/CommandTokenCard.tsx` (+ `UnitCard.module.css:382-388`), `ReinforcementTokensGroup`.
- Tests: `PlayerTab/board/PlayerBoard.test.tsx` (fixture `:38-40`).

## Steps

1. Reproduce in the dev UI page / a PlayerBoard fixture with tactic 8, fleet 10 (+2 edict), strategy 8,
   reinforcements 16, trade goods 20, at 1280x800 and 1920x1080; note in `## Result` which views overflow.
2. `CommandWing.tsx` / `.module.css` - each pile's width is bounded by its sector: overlap step shrinks with the
   count (CSS var set from `shown`), and `PILE_MAX` per pool is lowered where the sector is too small; `+n` stays
   inside the pool; `.pool` gets `overflow: hidden`-safe bounds (no clipping of the number or label).
3. The same bound for every other view from the Context list that overflows.
4. `PlayerBoard.test.tsx` - a high-count case: each pool's group (`getByRole("group", { name: /Tactic pool/ })`
   etc.) shows the right number; `+n` present when over the pile limit.

## Done when

- No token drawn outside its pool / the player area at the counts in step 1, at both sizes; vitest green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/player
npx vitest --run src/domains/player src/styles
```

## Out of scope

- Token rules and counts (backend). Map command counters.
