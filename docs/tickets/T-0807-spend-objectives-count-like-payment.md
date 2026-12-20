---
id: T-0807
title: Spend objectives count trade goods and The Triad exactly like the payment does
status: open
owner: builder
scope: backend
created: 2026-12-19
---

## Goal

A player who can legally pay a "Spend X" objective can score it: with Mirror Computing each trade good counts as
2 (Mentak with 4 trade goods meets "Spend 8 resources"), The Triad's value counts toward spend objectives, and
the automatic payment finds those payments instead of saying "You cannot afford this objective".

## Context

- Source: director audit 2026-12-19 wave 1 (`ponytail-audit` of `src/core/objective_progress.py`), findings 1, 2;
  re-read by the director in the code.
- Rules (already in our docs, no new rule): `docs/rules/R62.md:108` "TG value in resource/influence payments:
  `payment.trade_good_value` (payment validation, production budget & validation, mixed objectives)";
  `docs/rules/R59.md:31` The Triad pseudo-planet `relic:thetriad` in payments
  (`payment.ready_planet_values`).
- Code:
  - `_p_resources` / `_p_influence` (`src/core/objective_progress.py:725-730`) add raw trade goods;
  - `mixed_spend_plan` (`:688-722`, `need_tg = goal + extra` at `:713-714`) and
    `threshold_progress_for_mixed` (`:637-647`) treat a trade good as 1; `_validate_mixed`
    (`src/core/objective_payment.py:298-306`) already divides by the TG value (`ceil`) - one formula, two places;
  - `View.ready_planets` / `planet_value` (`:492-511`) and `spend_planets` use registry planets only, so
    `relic:thetriad` counts 0; `payment.ready_planet_values` (`src/core/payment.py:29-56`) includes it;
    `auto_payment` (`objective_payment.py:177-194`) uses the View.
  - The single TG value: `payment.trade_good_value(state, pid)` (`payment.py:78`).
- Keep: pseudo-planets must NOT enter planet-count ("Control N planets") objectives - only spend values.
- Mirror Computing fixture: `tests/factions/test_mentak.py:132-133`.

## Steps

1. Tests first in `tests/test_objective_progress.py`: Mentak + Mirror Computing, 0 ready planets, 4 TG ->
   "Spend 8 resources" (`monument`) met and scoreable; mixed (`amass_wealth`) with 0 planets and 7 TG ->
   met and `auto_payment` succeeds; The Triad (value 6) + a 2-resource planet -> `monument` met, `auto_payment`
   picks The Triad; a "Control N planets" objective does not count The Triad. All fail now except the last.
2. `src/core/objective_progress.py` - spend values from the payment's enumeration and TG value; `mixed_spend_plan`
   takes the TG worth and uses the same `ceil` formula as `_validate_mixed` (one shared helper).
3. `src/core/objective_payment.py` - `auto_payment` / `_validate_mixed` share that helper.

## Done when

- Step 1 tests fail with Steps 2-3 reverted and pass with them (anti-vacuity in `## Result`).
- Objective, payment and Mentak tests stay green.

## QA

```bash
uv run pytest -q tests/test_objective_progress.py tests/test_objective_conditions.py tests/test_objective_rulings.py tests/factions/test_mentak.py
uv run pytest -q -n auto -k "objective or score or spend" tests --ignore=tests/engine
uv run ruff check src/core/objective_progress.py src/core/objective_payment.py
uv run mypy src/core/objective_progress.py src/core/objective_payment.py
```

## Out of scope

- Space stations and docks (T-0808), web-data caching (T-0809).
