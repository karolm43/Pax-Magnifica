---
id: T-0231
title: Integrated Economy window knows what earlier produce calls already sent next door
status: done
owner: builder
scope: mixed
created: 2026-12-08
---

## Goal

During one PRODUCTION use with Integrated Economy, a second produce order shows only the adjacent placements that
are still allowed. The player never meets a refusal for a line the window offered.

## Context

- T-0225: `core.production.validate_adjacent` totals `state.production_adjacent` across produce calls of one
  production use. T-0228 Result, open question: `GET /bot/tactical/production/view` sends only
  `{allowance, destinations}`, so the window restarts its count after each call
  (`frontend/src/domains/production/IntegratedEconomy.tsx`, `ProductionOverlay.tsx`).
- Preferred fix (T-0228): the view gains the already-placed count; the window subtracts it.

## Steps

1. Backend: the production view adds `placed` (units already sent next door in this production use, read from
   `state.production_adjacent` through a `core/production.py` helper). Find the route with grep for
   `production/view`; no new route.
2. Frontend: `IntegratedEconomy.tsx` uses `allowance - placed` as the starting `left`.
3. Tests: API test for `placed` after one produce call (`tests/test_production.py` or the existing view test);
   vitest in `IntegratedEconomy.test.tsx` for a non-zero `placed`.

## Done when

- After sending the allowance in one order, the next order offers no adjacent line.

## QA

```bash
uv run pytest -q tests/test_production.py tests/test_pax_tech_generic_b.py tests/test_tickets.py
uv run ruff check src/core/production.py src/api
uv run mypy src/core/production.py src/api
cd frontend && npx tsc --noEmit -p tsconfig.app.json && npx vitest --run src/domains/production
```

## Out of scope

- Rules of Integrated Economy (T-0225), other production rows.

## Result

### Changed files

- `src/core/production.py` — new read helper `adjacent_placed(state)` = units earlier produce calls
  of this PRODUCTION use already placed next door (sum over `state.production_adjacent`).
  `validate_adjacent` now uses the same helper instead of its own copy of the sum (one
  implementation of the per-use count).
- `src/api/routers/production.py` — `GET /tactical/production/view` →
  `integratedEconomy.placed` (next to `allowance`), no new route.
- `frontend/src/domains/production/useProduction.ts` — `ProductionIntegratedEconomy.placed: number`.
- `frontend/src/domains/production/IntegratedEconomy.tsx` — this order's room is
  `allowance - placed` (`room`); `free`, `commit`, `step` and the step-up cap use it; the meter
  counts the whole use (`placed + marks` in `sent`, so `left` starts at 0 after a full first order).
- `frontend/src/domains/production/ProductionOverlay.tsx` — marks are trimmed against
  `allowance - placed`.
- `tests/test_production.py` — `test_integrated_economy_adjacent_placed_sums_the_whole_use`.
- `tests/test_pax_tech_generic_b.py` — the existing view test now asserts `placed: 0` before the
  produce and `allowance 1 / placed 1` in the view after it.
- `frontend/src/domains/production/IntegratedEconomy.test.tsx` — two new tests ("a spent
  allowance leaves no adjacent line in the next order", "offers only the room an earlier send
  left"), fixtures carry `placed: 0`, harness trims with `allowance - placed`.
- `frontend/src/domains/production/IntegratedEconomy.look.test.tsx` — fixtures carry `placed: 0`
  (required field), harness room unchanged in behaviour.

### QA (run in this session)

- `uv run pytest -q tests/test_production.py tests/test_pax_tech_generic_b.py tests/test_tickets.py`
  → `83 passed`.
- `uv run ruff check src/core/production.py src/api` → `No issues found`.
- `uv run mypy src/core/production.py src/api` → `No issues found`.
- `cd frontend && npx tsc --noEmit -p tsconfig.app.json` → `No errors found`.
- `npx vitest --run src/domains/production` → `PASS (37) FAIL (0)`.
- Extra (not in the ticket block): `npx eslint` on the changed frontend files → `No issues found`.

Skipped: none.

### Anti-vacuity

1. Frontend `placed` in the room: reverted `const room = Math.max(0, allowance - placed)` to
   `Math.max(0, allowance)`; `npx vitest --run .../IntegratedEconomy.test.tsx` →
   `PASS (11) FAIL (1)`, "offers only the room an earlier send left (allowance - placed)",
   `expect(element).toBeDisabled()` at `IntegratedEconomy.test.tsx:248` ("Send one more Cruiser
   next door" was enabled). Restored → 12/12 green, folder `PASS (37) FAIL (0)`.
2. Frontend `placed` in the meter: reverted `const sent = Math.min(allowance, placed +
   markedTotal(marks))` to `Math.min(allowance, markedTotal(marks))` → `PASS (10) FAIL (2)`:
   "a spent allowance leaves no adjacent line in the next order" (`toBeDisabled` at line 223 —
   the send button was enabled) and the room test (status was `1 of 2 sent next door, 1 left`
   instead of `2 of 2 ... 0 left`). Restored → green.
3. Backend view field: removed `"placed": production.adjacent_placed(state)` from the route →
   `uv run pytest -q tests/test_pax_tech_generic_b.py -k integrated_economy_view` → `0 passed,
   1 failed` at `tests/test_pax_tech_generic_b.py:777` (`{'placed': 0}` missing in the view dict).
   Restored → `83 passed`.

### Notes / open questions

- **A new response field needs a server restart** before the window sees `placed`; a stale backend
  sends nothing and the window falls back to `?? 0` (old behaviour, no crash).
- The helper is not PAX-gated: `production_adjacent` is empty outside PAX, so `placed` is 0 there.
- Open questions: none.
