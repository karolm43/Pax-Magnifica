---
id: T-0650
title: PAX 1.1 adds Black Spectrum versions of 4 public objectives (structures) and 3 secret objectives
status: done
owner: builder
scope: backend
created: 2026-12-16
---

## Goal

In a PAX game seven objectives that were official in PAX 1.0 now use their Black Spectrum Beta 0.1 versions:
Build Defenses, Construct Massive Cities, Improve Infrastructure, Protect the Border (public) and Produce en Masse,
Destroy Heretical Works, Form a Spy Network (secret). They appear in the PAX objective decks instead of the
official cards, score by the new conditions and show progress like every other objective.

## Context

- Rules: `docs/rules/R67.md`, `docs/rules_pax/C_objectives.md` after T-0648 (U4, U5, P22, P23, P24).
- New entries (stage and text from the Black Spectrum sheet, tab Objectives); each replaces the official id via
  `homebrewReplacesID`, `source: "black_spectrum"`; copy the shape of an existing entry in the same file:
  - public stage I `bsp_build_defenses` -> `build_defenses`: "Have more structures outside of your home system than each of 2 of your neighbors."
  - public stage I `bsp_infrastructure` -> `infrastructure`: "Have structures in 3 systems other than your home system."
  - public stage II `bsp_massive_cities` -> `massive_cities`: "Have more structures outside of your home system than the combined total of 2 of your neighbors."
  - public stage II `bsp_protect_border` -> `protect_border`: "Have structures in 5 systems other than your home system."
  - secret (status phase) `bsp_pem` -> `pem`: "Have units with a combined PRODUCTION value of at least 9 in a single non-home system."
  - secret (status phase) `bsp_dhw` -> `dhw`: "Purge 2 of your relic fragments of any type and exhaust 1 planet you control that has a trait matching 1 of those relic fragments."
  - secret (status phase) `bsp_fsn` -> `fsn`: "Discard 5 action cards and have 1 or more ships in a system adjacent to Mecatol Rex or another player's home planet."
- Composition: `assets/config/pax.json` `cards.public_objectives` / `cards.secret_objectives` map entry id ->
  `"black_spectrum"`; guard `tests/test_pax_catalogue_guard.py`, `tests/test_pax_content_set.py`.
- Official implementations to reuse (`src/core/objective_progress.py`): THRESHOLDS 63-76, `_p_structures`
  729-730, `_p_structures_outside_home` 553-559, `View.count_units` 436-444, `_p_production` 777-786
  (`production.system_production_value`), `_p_relic_fragments` 967-969, `_p_action_cards` 908-911,
  `SPEND_OBJECTIVES` 85-88; PAX declarations `declare_variant_objective(variants.BLACK_SPECTRUM, ...)` at
  1540-1574 / 1718-1734; neighbour helpers `_beats_n_neighbours` 1135-1145 and Master the Sciences sum logic
  1168-1169. Structures: `src/core/unit_catalog.py:167-213` (`is_structure`, docks incl. Floating Factory).
  Payment of DHW / FSN: `src/core/objective_payment.py:101-104,162-165,278-283,355-358,413-416`,
  `src/core/relic_fragments.py:34,51`.
- Tests to model on: `tests/test_objective_rulings.py:189,203-206,382-388,411-425`, `tests/factions/test_saar.py:329-338`,
  `tests/test_pax_objectives_public.py`, `tests/test_pax_objectives_secret.py`.
- Depends on T-0649 (same module and test files) and T-0648.

## Steps

1. `assets/data/public_objectives/black_spectrum.json`, `assets/data/secret_objectives/black_spectrum.json` - the 7 entries.
2. `assets/config/pax.json` - the 7 ids under `cards.public_objectives` / `cards.secret_objectives`.
3. `src/core/objective_progress.py` - PAX declarations:
   - Build Defenses: per player, structures outside that player's own home system; strictly more than each of 2
     neighbours (`_beats_n_neighbours`, U4).
   - Construct Massive Cities: same count; strictly more than the sum of the 2 neighbours with the lowest counts;
     fewer than 2 neighbours = not scorable (U4).
   - Improve Infrastructure / Protect the Border: number of systems other than your home with at least 1 of your
     structures, threshold from text (3 / 5); Floating Factory counts (U5).
   - Produce en Masse: combined unit PRODUCTION in one system that is no player's home, threshold from text (9).
   - Destroy Heretical Works: payment = purge 2 fragments + exhaust 1 ready planet you control whose trait matches
     one purged fragment (Unknown matches any); progress shows both parts.
   - Form a Spy Network: discard 5 action cards (status phase) AND 1+ ship in a system adjacent to Mecatol Rex or
     to another player's home system.
4. `src/core/objective_payment.py` - DHW payment asks for the planet as well (planet picked on the map, per
   `docs/UI_DECISIONS.md`); illegal choice -> `ValueError`.
5. Tests - `+tests/test_pax_objectives_structures.py` for the four public ones (met / almost / not met, Floating
   Factory counts, other players' home system counts, fewer than 2 neighbours); secret cases added to
   `tests/test_pax_objectives_secret.py`; an API scenario for DHW payment in `tests/factions/test_flows_pax_notes.py`
   or the existing objectives flow file (guard `tests/factions/test_flow_coverage.py`).
6. Activity: DHW scoring entry names the exhausted planet (`src/core/activity.py`,
   `frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.tsx`, `tests/test_activity.py`).
7. `tests/rulings_status.json`; `uv run python -m src.audit.pax_coverage --write`.

## Done when

- In PAX each of the 7 objectives replaces the official one in its deck and scores only by the new condition
  (tests for met / almost met / not met); official games still use the official cards (official tests green).
- DHW in PAX cannot be scored without a matching ready planet; the planet ends exhausted and the Activity feed says so.
- Guards green: catalogue, content set, flow coverage, ruling coverage, activity.

## QA

```bash
uv run pytest -q tests/test_pax_objectives_structures.py tests/test_pax_objectives_secret.py tests/test_pax_objectives_public.py tests/test_objective_rulings.py tests/factions/test_saar.py tests/test_pax_catalogue_guard.py tests/test_pax_content_set.py tests/factions/test_flow_coverage.py tests/test_ruling_coverage.py tests/test_activity.py
uv run ruff check src tests
uv run mypy src/core/objective_progress.py src/core/objective_payment.py
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx vitest --run src/domains/game-shell/components/ActivityPanel
```

## Out of scope

- Changing the official versions of these objectives.
- Objective rack visuals.

## Result

Changed files:

- `assets/data/public_objectives/black_spectrum.json`, `assets/data/secret_objectives/black_spectrum.json` - the 7 PAX 1.1 entries (`bsp_build_defenses`, `bsp_infrastructure`, `bsp_massive_cities`, `bsp_protect_border`, `bsp_pem`, `bsp_dhw`, `bsp_fsn`) with the ticket's verbatim texts, points and `homebrewReplacesID`.
- `assets/config/pax.json` - the 7 ids in `cards.public_objectives` / `cards.secret_objectives`.
- `src/core/objective_progress.py` - PAX declarations: `_pax_build_defenses` / `_pax_massive_cities` (per-player structures outside own home, `_beats_n_neighbours`, U4), `_pax_structure_systems` (Improve Infrastructure / Protect the Border, thresholds from text, Floating Factory / Plenary Orbital included), `_pax_production` (unit PRODUCTION only in a non-home system, threshold from text, Aerie Hololattice excluded), `_pax_destroy_heretical_works` + `fragment_matches_planet` / `dhw_planet_for_fragments` (2 fragments + matching ready planet, Unknown matches any, threshold 3), `_pax_form_spy_network` (5 cards AND ships next to Mecatol Rex or another player's home, threshold 5).
- `src/core/objective_payment.py` - new `fragments_planet` payment kind for DHW: auto plan, validation (2 distinct owned fragments, 1 ready controlled matching planet), payment purges + exhausts, `spend_spec` exposes fragments and ready planets.
- `src/core/activity.py` - appended `_objective_scored_planet_facts`: a scored secret objective that exhausts a planet in the same commit emits the existing `planet_exhausted` fact (renderer already names the planet in `describeActivity.tsx`).
- `frontend/src/entities/data/types.ts`, `frontend/src/domains/game-shell/components/StatusPhasePanel/ObjectiveSpendForm.tsx`, `tests/.../ObjectiveSpendForm.test.tsx` - the payment form handles `fragments_planet` (fragments + one map-picked planet, auto suggestion).
- `tests/test_pax_objectives_structures.py` (new) - met/almost/not-met, strict neighbour compare, fewer than 2 neighbours, own-home exclusion, other-home counts, one system once, Floating Factory, Letani exclusion via PAX structure objective; official cards unchanged.
- `tests/test_pax_objectives_secret.py` - kit/met/almost/not-met cases for pem/dhw/fsn, Aerie Hololattice exclusion, DHW progress/payment/Unknown fragment/illegal planet cases, FSN adjacency/targets/cards payment.
- `tests/factions/test_flows_pax_notes.py` - API scenario for DHW payment (422 without planet, planet exhausted, feed fact names it).
- `tests/test_activity.py` - feed entry test for DHW scoring naming the exhausted planet.
- `tests/pax_rulings_status.json` - removed the 12 T-0650 `todo` entries now cited by `@pax_ruling` tests.
- `tests/test_pax_literal_guard.py`, `tests/test_pax_coverage.py` - classified the newly replaced ids and updated the PAX row counts (221 non-relic, 249 total).
- `tests/test_pax_relics_b.py`, `tests/test_pax_mechs_breakthroughs.py` - immediate-neighbour tests updated to the new PAX structure conditions.
- `docs/PAX_COVERAGE.md` - regenerated with `uv run python -m src.audit.pax_coverage --write`.

QA (all in this session):

- `uv run pytest -q` on the ticket QA files plus guards `tests/test_pax_ruling_coverage.py`, `tests/test_ruling_coverage.py`, `tests/test_pax_literal_guard.py`, `tests/test_pax_coverage.py`, `tests/test_pax_catalogue_guard.py`, `tests/test_objective_conditions.py`, `tests/test_pax_gate_objectives.py` and the three touched immediate-neighbour tests - **1944 passed**.
- `uv run ruff check src/core/objective_progress.py src/core/objective_payment.py src/core/activity.py tests/...` (all changed py) - All checks passed.
- `uv run mypy src/core/objective_progress.py src/core/objective_payment.py` - no issues.
- `uv run python -m src.audit` - OK (same warnings as baseline; unresolved references none).
- `cd frontend; npx tsc --noEmit -p tsconfig.app.json` - passed.
- `cd frontend; npx vitest --run src/domains/game-shell/components/ActivityPanel src/domains/game-shell/components/StatusPhasePanel/ObjectiveSpendForm.test.tsx` - 41 files, 204 tests passed.
- `cd frontend; npx eslint` on the changed frontend files - passed.

Skipped: full backend suite (per instruction: another builder shares the CPU); `ruff check src tests` full tree (ran only on changed files per instruction); full frontend build/e2e (not needed: no assets/Vite changes beyond typed component).

### Anti-vacuity

- Build Defenses: temporarily set its progress to `lambda v: 0`; `test_build_defenses_met_almost_not_and_strict_neighbour_compare` failed at `tests/test_pax_objectives_structures.py:99` (`assert 0 == 2`). Restored and green.
- Construct Massive Cities: temporarily set its progress to `lambda v: 0`; `test_construct_massive_cities_met_almost_not_and_two_weakest_neighbours` failed at `tests/test_pax_objectives_structures.py:150` (`assert 0 == 1`). Restored and green.
- Improve Infrastructure: temporarily set its progress to `lambda v: 0`; threshold/count and Floating Factory cases failed at `tests/test_pax_objectives_structures.py:241` and `:259` (`assert 0 == 4` / `0 == 3`). Restored and green.
- Protect the Border: temporarily set its progress to `lambda v: 0`; threshold/count and Floating Factory cases failed at `tests/test_pax_objectives_structures.py:241` and `:259`. Restored and green.
- Produce en Masse: temporarily set its progress to `lambda v: 0`; `test_pax_produce_en_masse_needs_nine_unit_production_in_one_non_home_system` failed at `tests/test_pax_objectives_secret.py:1964` (`assert 0 == 9`). Reverted the unit-type filter to accept every producer; `test_pax_produce_en_masse_ignores_planet_production` failed at `tests/test_pax_objectives_secret.py:1994` (`assert 1 == 0`). Restored and green.
- Destroy Heretical Works: temporarily set its progress to `lambda v: 0`; payment/progress test failed (`assert 0 == 3`) and the illegal-planet test failed at `tests/test_pax_objectives_secret.py:2078`; disabling the trait-match validation made `test_pax_destroy_heretical_works_refuses_an_illegal_planet` fail at `:2050` (`DID NOT RAISE`). Restored and green.
- Form a Spy Network: temporarily set its progress to `lambda v: 0`; `test_pax_form_a_spy_network_cards_and_adjacent_ships` failed at `tests/test_pax_objectives_secret.py:2092` (`assert 0 == 5`). Restored and green.
- DHW activity fact: temporarily removed the `_objective_scored_planet_facts` call; `test_pax_destroy_heretical_works_scoring_entry_names_exhausted_planet` failed at `tests/test_activity.py:3759` (`('planet_exhausted', 'p1', 'centauri')` missing). Restored and green.

Open questions: none.

### Attempt 2

Fixed the 5 orchestrator failures:

- `docs/rules_pax/C_objectives.md` - added the missing `card public_objectives/bsp_build_defenses` / `card public_objectives/bsp_massive_cities` src tokens to their PAX points, so the `@pax_ruling` tests now credit those components in the compliance sweep (same mechanism as every other `card`-sourced point).
- `tests/test_compliance_sweep.py` - recomputed the PAX differing-text constant: added `public_objectives:build_defenses` and `public_objectives:massive_cities` to `PAX_DIFFERENT_TEXT_OBJECTIVE_KEYS` (12 replacements now), and removed them from `PAX_OBJECTIVE_CONDITION_KEYS` (no longer archetype-credited in PAX; credited by their PAX rulings).
- `docs/PAX_LORE_AUDIT.md` - regenerated with `uv run python scripts/gen_lore_template.py --pax --write` (paxLore.ts unchanged).

QA (all in this session):

- `uv run pytest -q tests/test_compliance_sweep.py tests/test_gen_lore_template.py tests/test_pax_objectives_structures.py tests/test_pax_ruling_coverage.py` - **86 passed**.
- `uv run ruff check tests/test_compliance_sweep.py tests/test_pax_objectives_structures.py` - All checks passed.
- Also re-ran `uv run pytest -q tests/test_ruling_coverage.py tests/test_pax_literal_guard.py` - **22 passed**.

Not touched: T-0651 action-card files, `frontend/playwright.config.ts`, `frontend/src/pages/home/BootOpening.tsx`, `start.ps1`.
