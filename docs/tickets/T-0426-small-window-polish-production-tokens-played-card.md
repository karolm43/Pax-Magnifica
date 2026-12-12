---
id: T-0426
title: Small window polish - "1 more infantry costs nothing", token placement button counts down, used strategy card says why
status: open
owner: builder
scope: frontend
created: 2026-12-12
---

## Goal

Three small hints a player at the table would get from a friend:
1. Production: when the order pays for a 2-for-1 unit (infantry, fighters) but only one is queued and a slot and
   a reinforcement are free, the window says "1 more <unit> costs nothing".
2. Status phase token placement: each pool shows "now -> after" and the confirm button reads "Place 2 more"
   until every token is placed, then "Confirm".
3. Action phase: an exhausted strategy card shows "Already used this round" as its tooltip/accessible name.

## Context

- User decision 2026-12-12 (seen on tionline.app).
- Production: `frontend/src/domains/production/ProductionOverlay.tsx` free slots `:491-510`, cost status
  `:780-788`, submit `:831-840`; pure math in `frontend/src/domains/production/productionMath.ts` (tested by
  `productionMath.test.ts:2-15`, `slotsUsed`, `maxMore`, `cartCost`). The "how many per cost" number comes from
  the unit data already used by `cartCost` - never hardcode 2.
- Token placement: `frontend/src/domains/offers/OffersModal.tsx` - pool defaults `:105-109`, gate `:135-139`,
  labels `:181-189` (`offer.mandatory ? "Confirm" : acceptLabel(offer)`), hint `:196-204`.
- Played badge: `frontend/src/domains/game-shell/components/TurnControls/TurnControls.tsx:1089,1096,1119-1134`;
  test `StrategyCardImage.test.tsx:63-77`. T-0425 also edits `TurnControls.tsx` - run after it.

## Steps

1. `productionMath.ts` - `freeExtra(cart, units, slots, reinforcements)` returning units whose next copy is free;
   tests in `productionMath.test.ts`.
2. `ProductionOverlay.tsx` - one hint line under the cost status when `freeExtra` is non-empty.
3. `OffersModal.tsx` - for token-pool offers: per-pool "now -> after" text and the button label
   `Place N more` while `poolsToPlace > 0` (button stays disabled as today), `Confirm` at 0. Add
   `+frontend/src/domains/offers/OffersModal.pools.test.tsx` (role-based).
4. `TurnControls.tsx` - `title`/`aria-label` "Already used this round" on the Played badge; extend
   `StrategyCardImage.test.tsx`.

## Done when

- The three hints appear in a live game exactly in the cases above and nowhere else.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/production src/domains/offers src/domains/game-shell/components/TurnControls
npx vitest --run src/domains/production src/domains/offers src/domains/game-shell/components/TurnControls src/styles
```

## Out of scope

- Production rules, auto-payment logic, backend, any other offer type.
