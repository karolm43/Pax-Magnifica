---
id: T-0805
title: Production window prices and limits units like the server (grant multipliers and limits, discounts, free units)
status: done
owner: builder
scope: mixed
created: 2026-12-19
---

## Goal

The production window never offers a unit the server will refuse and never blocks a unit the server accepts:
PAX Sling Relay's doubled cost is shown and paid, Muaat Umbat's cost cap and Crimson Subatomic Splicer's type
limits are respected, and a free or discounted unit (Nomad flagship with Navarch Feng, Sarween Tools, commander
trade goods, commodities used as funds) can be added when the player can afford the discounted price.

## Context

- Source: director audit 2026-12-19 wave 1 (`production.py` findings 4, 5). Finding 4 re-read by the director;
  finding 5 is a reading of the frontend - **write the failing tests first**.
- Backend view: `src/api/routers/production.py:186-199` sends the grant as `source, units,
  influenceAsResources, maxCost, shipsOnly, allowedTypes`; the server also enforces `cost_multiplier`,
  `cost_override` (`src/core/production.py:1621-1637` `order_cost`), `type_limits`, `max_unit_cost`
  (`:1011-1027`). Grant sources: Sling Relay `cost_multiplier=2.0`
  (`src/core/hooks/technologies_pax.py:1592-1598`), Umbat `max_unit_cost=4.0`
  (`src/core/hooks/factions/muaat.py:95-96, 685-688`), Subatomic Splicer `type_limits`
  (`src/core/hooks/factions/crimson.py:406-411`).
- Frontend: `frontend/src/domains/production/productionMath.ts:222-253` `whyNotAdd` / `maxMore` use raw
  `cartCost(view.units, next)` against `fundsTotal(view)` (`:115-130`, `:251`); `ProductionPanelBody.tsx:143-185`
  already computes the effective cost (`freeTypes`, `costReduction`, AIDA/Sarween toggles) and the effective funds
  (`commanderTg`, commodities). Make one effective cost / funds the single input of both the display and the
  add checks (pass them in; do not re-derive).
- Ponytail: the preview must not re-implement `order_cost`. Preferred: expose the grant fields and apply them
  in one cost function; if that grows large, return the server-computed unit cost per type in the view instead.
- Unit tests by role/text (`ProductionPanelBody.test.tsx`, `productionMath.test.ts`).

## Steps

1. Tests first: `productionMath.test.ts` / `ProductionPanelBody.test.tsx` - Sling Relay grant doubles the shown
   cost; Umbat grant disables a unit above the cap; Splicer type limit disables the second copy; free flagship
   with 2 resources can be added; Sarween discount lets the second cruiser in with funds 3. Backend:
   `tests/test_production.py` (or the router's test) - the view carries the new grant fields.
2. `src/api/routers/production.py` - expose `costMultiplier`, `costOverride`, `typeLimits`, `maxUnitCost`.
3. `frontend/src/domains/production/productionMath.ts`, `ProductionPanelBody.tsx` (+ the view type in
   `frontend/src/entities/data/types.ts` or the production view type file) - effective cost and funds feed
   `whyNotAdd` / `maxMore` / the display.

## Done when

- Step 1 tests fail with Steps 2-3 reverted and pass with them (anti-vacuity in `## Result`).
- Production frontend and backend tests stay green.

## QA

```bash
uv run pytest -q tests/test_production.py
uv run ruff check src/api/routers/production.py
uv run mypy src/api/routers/production.py
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/production
npx vitest --run src/domains/production
```

## Out of scope

- `src/core/production.py` (T-0803, T-0804); the window's layout / look.

## Result

Changed files:
- `src/api/routers/production.py` — production view grant carries `costMultiplier`,
  `costOverride`, `typeLimits`, `maxUnitCost`. **Backend restart needed** (view shape changed).
- `tests/test_production.py` — view test for the new grant fields.
- `tests/test_exploration_api.py` — updated the existing exact-dict assertion of `view["grant"]`
  (necessary neighbour of the view shape change; not named in the ticket).
- `frontend/src/domains/production/useProduction.ts` — `ProductionGrant` type gains the four fields.
- `frontend/src/domains/production/productionMath.ts` — one `orderCost(view, cart, opts)` (grant
  `costOverride`/`costMultiplier`, free types, flat discounts, AIDA/Sarween toggle discount,
  Amalgamation picks), `Pricing`/`viewPricing`, `whyNotAdd` grant `maxUnitCost` and `typeLimits`
  checks and cost/funds check via the passed pricing; `maxMore`/`freeExtra` carry pricing.
- `frontend/src/domains/production/ProductionPanelBody.tsx` — computes one effective cost / funds
  (`fundsTotal` with commander TG + commodities, `orderCost` with toggles/picks) and passes it to
  `whyNotAdd` / `maxMore` / `freeExtra`; the displayed total uses the same pricing.
- `frontend/src/domains/production/productionMath.test.ts`,
  `frontend/src/domains/production/ProductionPanelBody.test.tsx` — T-0805 tests.

QA (all run in this session):
- `uv run pytest -q tests/test_production.py tests/test_exploration_api.py` — 44 passed.
- `uv run pytest -q -n auto --dist worksteal --ignore=tests/engine -k "production or produce"` —
  251 passed.
- `uv run ruff check src/api/routers/production.py tests/test_production.py tests/test_exploration_api.py`
  — green; `uv run mypy src/api/routers/production.py` — green.
- `npx tsc --noEmit -p tsconfig.app.json` — no errors.
- `npx eslint src/domains/production` — no issues.
- `npx vitest --run src/domains/production` — 87 passed.
- Skipped: `tests/engine` (slow simulation, untouched).

### Anti-vacuity

Temporarily disabled the production hunks by editing the files, then restored them.

Backend (new router fields commented out):
- `test_production_view_carries_grant_cost_and_limit_fields` — failed `tests/test_production.py:403:
  assert grant["costMultiplier"] == 2.0` (`KeyError: 'costMultiplier'`).

Frontend (`orderCost` returned raw printed cost; grant `maxUnitCost`/`typeLimits` checks removed;
`whyNotAdd` compared raw `cartCost` against `fundsTotal(view)`):
- `productionMath.test.ts` — 6 failed: Sling Relay `expected 2 to be 4` (:233); Dirzuga
  `expected 2 to be 1` (:253); Umbat `expected null to be 'Umbat produces only units…'` (:268);
  Splicer `expected null to be 'Crimson Subatomic Splicer…'` (:291); Navarch Feng `expected 8 to be
  +0` (:305); plus Sarween and pricing-override tests.
- `ProductionPanelBody.test.tsx` — 6 failed: Sling `Unable to find … /^Produce 1 for 4$/`
  (`getByRole` at :591); Umbat `expect(More Flagship).toBeDisabled()` (:604); Splicer
  `expect(More Carrier).toBeDisabled()` (:626); Navarch Feng `expect(More Flagship).toBeEnabled()`
  (:639); Sarween `expect(More Cruiser).toBeEnabled()` (:659); commodities switch test (funds check).

Green after restore: backend 44 passed, frontend 87 passed (runs above).

Open questions: none.

### Attempt 2

Addressed the Ponytail review (items 1-4) and the Code Review extra NIT. Scope unchanged;
`tests/test_exploration_api.py` remains the exact-dict neighbour from Attempt 1.

Changed files (same scope):
- `src/api/routers/production.py` — exposes `freeCost` = `rules_hooks.permits(
  rules_hooks.POINT_PRODUCTION_FREE, …)` (Harrugh Gefhara free-cost permit; limits stay).
- `frontend/src/domains/production/useProduction.ts` — `ProductionBody.freeCost?: boolean`.
- `frontend/src/domains/production/productionMath.ts` — `orderCost` returns 0 when `freeCost`
  (placed after all other cost effects, like `core/production.order_cost`).
- `frontend/src/domains/production/ProductionPanelBody.tsx` — item 1: dropped `&& queued > 0` from
  `aidaOn`, `sarweenOn` and `commanderTg`, so a toggle/commander TG can make the FIRST unit
  affordable (empty cart still costs 0; toggles/commander TG are only sent with a cart); item 4:
  the grant `costOverride` source and a `Cost reduced to 0` entry are named in the discount badges,
  and `discounted` (strike-through/footer `−N discount`) requires a named discount; Code Review
  NIT: Integrated Economy capacity headroom/progress uses `printedCost = cartCost(view.units, cart)`
  (printed cost of all orders, same as `whyNotAdd`'s grant cap), not the paid cart `rawCost`.
- `tests/test_production.py` — default `freeCost` false assertion and
  `test_production_view_reports_the_free_cost_permit` (hero effect via `active_effects`).
- `frontend/src/domains/production/productionMath.test.ts` — Harrugh `freeCost` at 0 and
  Amalgamation picks probed through `whyNotAdd` not raising `pricing.cost`.
- `frontend/src/domains/production/ProductionPanelBody.test.tsx` — AIDA toggle, Sarween toggle and
  Tungstantus commander TG on an empty cart (first unit affordable); Harrugh `freeCost` view; Dirzuga
  override shows its source badge; Integrated Economy headroom counts the printed order cost
  (via Amalgamation pick).

QA (this attempt):
- `uv run pytest -q tests/test_production.py tests/test_exploration_api.py` — 45 passed.
- `uv run pytest -q -n auto --dist worksteal --ignore=tests/engine -k "production or produce"` —
  253 passed.
- `uv run ruff check src/api/routers/production.py tests/test_production.py tests/test_exploration_api.py`
  — green; `uv run mypy src/api/routers/production.py` — green.
- `npx tsc --noEmit -p tsconfig.app.json` — no errors.
- `npx eslint src/domains/production` — no issues.
- `npx vitest --run src/domains/production` — 95 passed.
- Skipped: `tests/engine` (slow simulation, untouched).

Anti-vacuity (temporarily disabled each Attempt 2 hunk by editing the files, then restored):
- Backend `freeCost` field removed:
  `test_production_view_reports_the_free_cost_permit` failed
  `tests/test_production.py:425: assert view["freeCost"] is True` (`KeyError: 'freeCost'`).
- Frontend (gates restored to `&& queued > 0`; `orderCost` ignored picks and `freeCost`;
  discounts/discounted restored; `printedCost = rawCost`):
  - `productionMath.test.ts`: Harrugh `expected 2 to be +0` (:343); Amalgamation picks
    `expected 2 to be +0` (:360).
  - `ProductionPanelBody.test.tsx`: AIDA empty-cart toggle `More Destroyer toBeEnabled` (:698);
    Sarween empty-cart toggle `More Destroyer toBeEnabled` (:715); Tungstantus commander TG
    `More Destroyer toBeEnabled` (:726); Harrugh freeCost view `More Carrier toBeEnabled` (:737);
    Dirzuga override `Unable to find an accessible element with the role "status" and name
    "Cost discounts"` (:752); Integrated Economy `Unable to find … role "progressbar" and name
    "Order cost 2 of 2"` (:769).
- Green after restore: backend 45 passed, frontend 95 passed (runs above).
