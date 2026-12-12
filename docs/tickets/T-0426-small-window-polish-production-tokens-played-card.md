---
id: T-0426
title: Small window polish - "1 more infantry costs nothing", token placement button counts down, used strategy card says why
status: done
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

## Result

### Changed files

- `frontend/src/domains/production/productionMath.ts` - new pure `freeExtra(cart, units, slots, reinforcements)`: 2-for-1 units with an odd count queued, a free slot and a reinforcement left. Uses `unitsPerCost` from unit data, never a hardcoded 2.
- `frontend/src/domains/production/productionMath.test.ts` - 5 `freeExtra` cases (odd pair, complete pair, no slot, reinforcement 1 vs 2, 1-per-cost unit).
- `frontend/src/domains/production/ProductionOverlay.tsx` - hint line under the cost status: "1 more <unit> costs nothing".
- `frontend/src/domains/offers/OffersModal.tsx` - per-pool `now → after` line and the use button `Place N more` / `Confirm` for token-pool offers.
- `frontend/src/domains/offers/OffersModal.pools.test.tsx` - new role-based test for the line and the button label.
- `frontend/src/domains/game-shell/components/TurnControls/TurnControls.tsx` - Played badge gets `title` + `aria-label` "Already used this round".
- `frontend/src/domains/game-shell/components/TurnControls/StrategyCardImage.test.tsx` - asserts both attributes.

### QA (frontend/)

- `npx tsc --noEmit -p tsconfig.app.json` - No errors found.
- `npx eslint src/domains/production src/domains/offers src/domains/game-shell/components/TurnControls` - No issues found.
- `npx vitest --run src/domains/production src/domains/offers src/domains/game-shell/components/TurnControls src/shared/ui src/styles` - PASS (330) FAIL (0).

Skipped: none.

### Anti-vacuity

Each production change was temporarily reverted by editing the file, the new test run, then restored.

1. `freeExtra` - `if (slots < 1) return [];` changed to `if (slots >= 0) return [];`
   - `productionMath.test.ts`: 2 failed / 19 passed.
     - `freeExtra > hints the free copy of an odd 2-for-1 order` - `AssertionError: expected [] to deeply equal [ 'infantry' ]` (productionMath.test.ts:218).
     - `freeExtra > needs a reinforcement left` - `AssertionError: expected [] to deeply equal [ 'infantry' ]` (productionMath.test.ts:236).
   - Restored: 21 passed.
2. Offers button label - pools branch reverted to `"Confirm"`.
   - `OffersModal.pools.test.tsx`: 1 failed / 1 passed - `Unable to find an accessible element with the role "button" and name /Place 1 more/`.
   - Restored.
3. Offers `now → after` line - paragraph content replaced with `{null}`.
   - `OffersModal.pools.test.tsx`: 2 failed - `Unable to find an element with the text: Tactic 2 → 2 · Fleet 1 → 1 · Strategy 1 → 1` and `Tactic 2 → 3 · Fleet 1 → 1 · Strategy 1 → 1`.
   - Restored.
4. Played badge - `title`/`aria-label` removed.
   - `StrategyCardImage.test.tsx`: 1 failed / 2 passed - `Unable to find an element with the title: Already used this round`.
   - Restored: 3 passed.

Final green run after every restore: `PASS (330) FAIL (0)`.

### Attempt 2

Reviewer CHANGES_REQUESTED. Reworked in place, `status: review` kept.

- Fix 1 (`OffersModal.tsx`): `isPoolsOffer` now also requires `sourceTech(offer.source) === "pi"` (`technologies:pi`, Predictive Intelligence's id). The Leadership Rider (`action_cards:lead_rider`) has the same tactical/fleet/strategic inputs but no longer gets the pools box or the `Place N more` label.
- Fix 2 (`productionMath.ts`): `freeExtra(view, cart, zone)` now returns `{ unit, count }[]` derived from `whyNotAdd` on the bumped cart and an unchanged `cartCost` - one source of truth with the + button (slots, reinforcements, producers, blockade, ground zone, grant limits, funds). No second weaker check.
- NIT 1: `POOLS` is exported from `CommandPools.tsx` and reused in `OffersModal.tsx` (no local `POOL_ORDER`).
- NIT 2: the Played badge is `role="img"` + `aria-label` "Already used this round" (real accessible name); test queries `getByRole("img", { name })`.
- NIT 3: the hint count comes from `unitsPerCost` via `freeExtra` (`${count} more ${unit.name} costs nothing`), no hardcoded "1".

Additional changed file: `frontend/src/shared/ui/CommandPools/CommandPools.tsx` (export `POOLS`).

QA (frontend/):

- `npx tsc --noEmit -p tsconfig.app.json` - No errors found.
- `npx eslint src/domains/production src/domains/offers src/domains/game-shell/components/TurnControls src/shared/ui/CommandPools` - No issues found.
- `npx vitest --run src/domains/production src/domains/offers src/domains/game-shell/components/TurnControls src/shared/ui src/styles` - PASS (332) FAIL (0).

Anti-vacuity (fixes 1-2):

1. Fix 1 - removed the `sourceTech(...) === PREDICTIVE_INTELLIGENCE` clause from `isPoolsOffer`.
   - `OffersModal.pools.test.tsx`: 1 failed / 2 passed - `shows no pools hint for the Leadership Rider (gains tokens, no redistribution)` - `AssertionError: expected <p class="_poolsHint_…">…</p> to be null`.
   - Restored: 3 passed.
2. Fix 2 - removed `whyNotAdd(...)` from the probe loop (`while (count < missing)`).
   - `productionMath.test.ts`: 3 failed / 19 passed.
     - `freeExtra > needs a free PRODUCTION slot` - `AssertionError: expected [ { unit: { …(8) }, count: 1 } ] to deeply equal []` (productionMath.test.ts:232).
     - `freeExtra > needs a reinforcement left` - same assertion (productionMath.test.ts:238).
     - `freeExtra > refuses when the producer cannot make the unit (Arborec dock)` - same assertion (productionMath.test.ts:244).
   - Restored: 22 passed.

Final green run after both restores: `PASS (332) FAIL (0)`.

### Open questions

None.

