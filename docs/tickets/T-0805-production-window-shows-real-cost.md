---
id: T-0805
title: Production window prices and limits units like the server (grant multipliers and limits, discounts, free units)
status: open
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
