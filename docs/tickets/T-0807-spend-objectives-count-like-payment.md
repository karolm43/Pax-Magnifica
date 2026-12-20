---
id: T-0807
title: Spend objectives count trade goods and The Triad exactly like the payment does
status: done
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

## Result

Changed files:
- `src/core/objective_progress.py`: `View.ready_planets` / `View.available` now read the payment's single enumeration (`payment.ready_planet_values`), so The Triad and ocean cards pay and relic pseudo-planets stay out of `controlled`/`owned`. `_p_resources` / `_p_influence` multiply payable trade goods by `payment.trade_good_value`. Mixed spend values come from `mixed_spend_values`; `mixed_trade_goods_needed` shares the `ceil` formula; `mixed_spend_plan` takes the TG value. Removed the duplicate `spend_planets` / `spend_value` path.
- `src/core/objective_payment.py`: `auto_payment` uses `ready_planet_values` (Triad included) and `mixed_spend_values` + `mixed_spend_plan(..., trade_good_value)`; `_validate_mixed` uses `mixed_trade_goods_needed`.
- `tests/test_objective_progress.py`: new Mentak/Mirror Computing resource + mixed cases, The Triad spend vs planet-count split, existing mixed plan call updated to explicit values and TG value.

QA:
- `uv run pytest -q tests/test_objective_progress.py` -> 51 passed.
- `uv run pytest -q tests/test_objective_progress.py tests/test_objective_conditions.py tests/test_objective_rulings.py tests/factions/test_mentak.py` -> 129 passed.
- `uv run pytest -q -n auto -k "objective or score or spend" tests --ignore=tests/engine` -> 1197 passed.
- `uv run pytest -q -n auto -k "objective" tests --ignore=tests/engine` -> 1087 passed. (One earlier rerun hit a parallel worker's transient `src/core/production.py` syntax error; after that file was valid again, the rerun was green.)
- Extra neighbours of `View.ready_planets`: deepwrought ocean test, coexistence test, relic Triad tests -> 7 passed.
- `uv run ruff check src/core/objective_progress.py src/core/objective_payment.py tests/test_objective_progress.py` -> No issues found.
- `uv run mypy src/core/objective_progress.py src/core/objective_payment.py tests/test_objective_progress.py` -> No issues found.

Skipped:
- Full backend suite and `tests/engine/` (out of scope; targeted QA green).

### Anti-vacuity

Disabled the production hunks in `src/core/objective_progress.py` (raw `available`/`ready_planets` without `ready_planet_values`, raw TG in `_p_resources`/`_p_influence`, old `goal + res + inf` formula in `mixed_trade_goods_needed`) and ran `uv run pytest -q tests/test_objective_progress.py -k "mirror_computing or triad"`:
- `test_mirror_computing_counts_trade_goods_at_payment_value` -> `tests\test_objective_progress.py:263: assert (4, 8, False) == (8, 8, True)` (failed).
- `test_mirror_computing_mixed_objective_and_auto_payment` -> `tests\test_objective_progress.py:276: assert objective_progress.evaluate(...)[2]` -> `assert False` (failed).
- `test_the_triad_counts_for_spending_like_a_payment_planet` -> `tests\test_objective_progress.py:296: assert (2, 8, False) == (8, 8, True)` (failed).
- `test_the_triad_is_not_a_planet_for_planet_counts` -> passed (guard for the unchanged rule).

Restored the hunks and ran `uv run pytest -q tests/test_objective_progress.py` -> 51 passed (green).

Open questions: none.

### Attempt 2

Changed files:
- `src/core/objective_progress.py`: `mixed_spend_plan` now takes only `values` and iterates `values.items()`; deleted the dead `View.ready_planets`; callers use the single `values` mapping.
- `src/core/objective_payment.py`: `auto_payment` calls the simplified `mixed_spend_plan`.
- `tests/test_objective_progress.py`: mixed-plan call updated; Mirror test also asserts `sway_council` at `(8, 8)` (Mentak + `mc`, 4 TG, no ready planets).
- `tests/factions/test_deepwrought.py`: ocean-card assertion now uses `payment.ready_planet_values`.
- `tests/rulings_general/test_rulings_r_abilities_coex.py`: imports `payment`; coexisting planet absence now asserted via `payment.ready_planet_values`.
- `docs/rules/R62.md` (line 128): stale `objective_progress.spend_planets` reference updated to `objective_progress.mixed_spend_values`.

QA:
- `uv run pytest -q tests/test_objective_progress.py` -> 51 passed.
- `uv run pytest -q tests/test_objective_progress.py tests/test_objective_conditions.py tests/test_objective_rulings.py tests/factions/test_mentak.py tests/factions/test_deepwrought.py::test_oceans_are_spent_and_vote_but_are_not_planets tests/rulings_general/test_rulings_r_abilities_coex.py::test_coexisting_player_counts_the_planet_when_scoring` -> 131 passed.
- `uv run pytest -q tests/factions/test_deepwrought.py tests/rulings_general/test_rulings_r_abilities_coex.py` -> 63 passed.
- `uv run pytest -q -n auto -k "objective or score or spend" tests --ignore=tests/engine` -> 1197 passed.
- `uv run pytest -q -n auto -k "objective" tests --ignore=tests/engine` -> 1087 passed.
- `uv run ruff check src/core/objective_progress.py src/core/objective_payment.py tests/test_objective_progress.py tests/factions/test_deepwrought.py tests/rulings_general/test_rulings_r_abilities_coex.py` -> No issues found.
- `uv run mypy src/core/objective_progress.py src/core/objective_payment.py tests/test_objective_progress.py tests/factions/test_deepwrought.py tests/rulings_general/test_rulings_r_abilities_coex.py` -> No issues found.

Skipped:
- Full backend suite and `tests/engine/` (out of scope).

#### Anti-vacuity (Attempt 2)

Item 3 new assertion: disabled the `payment.trade_good_value` multiplier in `_p_influence` and ran `uv run pytest -q tests/test_objective_progress.py::test_mirror_computing_counts_trade_goods_at_payment_value`:
- Failed at `tests\test_objective_progress.py:266: assert (4, 8, False) == (8, 8, True)`.
Restored `_p_influence` and ran `uv run pytest -q tests/test_objective_progress.py` -> 51 passed (green).

Items 1-2 are refactors with unchanged production behaviour: `mixed_spend_plan` no longer accepts a redundant planet list, and the two tests now assert the existing `payment.ready_planet_values` behaviour directly (ocean card present / coexisting planet absent).
