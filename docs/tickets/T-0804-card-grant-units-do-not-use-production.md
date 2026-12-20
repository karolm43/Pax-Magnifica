---
id: T-0804
title: Units produced by a card grant do not eat the PRODUCTION limit; units placed adjacent reach production hooks
status: done
owner: builder
scope: backend
created: 2026-12-19
---

## Goal

A unit produced by a card effect that does not use PRODUCTION (Freelancers, Salvage Operations, Sling Relay, ...)
does not reduce what the player's own PRODUCTION step can build afterwards in the same action: with a
PRODUCTION 6 dock, 6 units stay orderable. Units sent to an adjacent system by PAX Integrated Economy are seen by
the abilities that react to produced units (Saar Rowl Sarrig, Argent agent, Bastion The Icon, Crimson Homesick
Phantom).

## Context

- Source: director audit 2026-12-19 wave 1 (`production.py` findings 3, 6, 7). Finding 3 is a reading of the
  counters - **write the failing test first**; if it cannot be reproduced, stop and report in `## Result`.
- Rule: a grant "does not consume the PRODUCTION limit" (`docs/rules/R46.md:31`); the grant branch already skips
  `production_used` (`src/core/production.py:1913-1924`; `tests/test_exploration.py:457`).
- Counters: the same `produce` call still writes grant units into `production_placed` /
  `production_adjacent` (`:1925-1938`); `used_by_type` (`:513-523`) feeds `cumulative` in
  `validate_production` (`:1053-1071`), so `fits_producers` counts grant units against the dock. Arborec: a
  granted infantry makes every later dock order fail the subset check. `production_placed` is reset at
  `src/core/tactical.py:213, 614`, `src/core/strategy_cards/common.py:350`,
  `src/core/hooks/technologies_pax.py:1777` - check what else reads it (`rg -n "production_placed" src`)
  before splitting; keep same-step behaviour that legitimately needs grant placements.
- Hook context: `produced_ctx["zones"]` is built from `here` (`:1855-1866`) before adjacent items are placed
  (`:1898-1907`); readers `src/core/hooks/factions/saar.py:554-562`, `argent.py:441-447`,
  `bastion.py:904-910`, `crimson.py:969-973`. `ctx["units"]` already counts them.
- Lean (finding 7, no behaviour change): `production.aida_ready` (`:1394-1401`) duplicates
  `technology.aida_ready` (`src/core/technology.py:530-533`); `production._DUAL` (`:58`) duplicates
  `tactical._DUAL_PRODUCTION` (`src/core/tactical.py:721`); `production.STRUCTURES` (`:120`) vs
  `capture.STRUCTURES` (`src/core/capture.py:26`); `_planet_resources` (`:207-209`) is a pass-through to
  `planet_stats.resources_of`. Reuse the existing ones.

## Steps

1. Tests first in `tests/test_production.py`: Freelancers (or another grant) produces 1 infantry in the active
   system, then a PRODUCTION 6 dock orders 6 infantry -> accepted; Arborec variant. Integrated Economy fighter
   placed adjacent -> visible in the hook context (`tests/factions/test_saar.py` Rowl Sarrig or a hook-ctx
   probe).
2. `src/core/production.py` - grant placements kept out of the counters `used_by_type` / `fits_producers` /
   `free_small_units` read; adjacent placements included in the produced-units context.
3. `src/core/production.py` - the four lean reuses from Context.

## Done when

- Step 1 tests fail with Step 2 reverted and pass with it (anti-vacuity in `## Result`).
- Production, exploration, faction production-hook tests stay green.

## QA

```bash
uv run pytest -q tests/test_production.py tests/test_exploration.py tests/factions/test_saar.py tests/factions/test_argent.py tests/factions/test_arborec.py
uv run pytest -q -n auto -k "production or produce or grant" tests --ignore=tests/engine
uv run ruff check src/core/production.py src/core/tactical.py
uv run mypy src/core/production.py src/core/tactical.py
```

## Out of scope

- Blockade / budget (T-0803), the production window (T-0805), frontend.

## Result

### Changed files

- `src/core/production.py`: card-grant placements (`uses_production` false) are written under a
  `grant:` prefixed zone key in `production_placed` / `production_adjacent`; `used_by_type`,
  `produced_anywhere` and `_check_idle_producer_zones` skip those keys; `producers` still subtracts
  them from the fresh-unit count (`fresh_count`). `produced_ctx["zones"]` now includes adjacent
  (PAX Integrated Economy) placements. Lean reuses: `aida_ready` delegates to
  `technology.aida_ready`, `STRUCTURES = capture.STRUCTURES`, removed `_planet_resources`
  (`resources_of` directly), `available_budget` docstring now names `payment.ready_planet_values`.
- `src/core/tactical.py`: `_DUAL_PRODUCTION` aliases `production._DUAL` (one source of the set).
- `tests/test_production.py`: two new tests (Freelancers-style grant + PRODUCTION 6 dock; Arborec
  variant with fresh-unit PRODUCTION and subset check).
- `tests/factions/test_saar.py`: PAX Integrated Economy adjacent fighter is visible to Rowl Sarrig
  in the produced-units context.

### QA

- `uv run pytest -q tests/test_production.py tests/factions/test_saar.py` -> 89 passed.
- `uv run pytest -q tests/test_production.py tests/test_exploration.py tests/factions/test_saar.py tests/factions/test_argent.py tests/factions/test_arborec.py` -> 188 passed.
- `uv run pytest -q -n auto -k "production or produce or grant" tests --ignore=tests/engine` -> 310 passed, 1 failed: `test_load_components_zglasza_kontekst_bledu_walidacji` (Hypothesis `DeadlineExceeded`, 250 ms > 200 ms under parallel load). Rerun alone: 1 passed.
- `uv run pytest -q -n auto -k "production or produce" tests --ignore=tests/engine` -> 247 passed.
- `uv run ruff check src/core/production.py src/core/tactical.py tests/test_production.py tests/factions/test_saar.py` -> clean.
- `uv run mypy src/core/production.py src/core/tactical.py` -> no issues.
- Skipped: full suite and frontend (backend-only change, frontend untouched); `tests/engine` excluded as instructed.

### Anti-vacuity

Initial pre-fix run of the new tests (finding 3 reproduced; the single pass is the pre-existing `test_production_view_shows_a_card_grant_discount` matched by `-k`): 3 new tests failed:
- `test_card_grant_production_does_not_eat_the_dock_limit` failed at `tests/test_production.py:664`
  (`assert {'infantry': 1} == {}`, granted infantry counted in `used_by_type`).
- `test_arborec_dock_full_limit_survives_a_card_grant_infantry` failed at
  `tests/test_production.py:692` (same `used_by_type` assertion).
- `test_rowl_sarrig_sees_a_fighter_placed_in_an_adjacent_system` failed at
  `tests/factions/test_saar.py:682` (`assert [] = _offers(...)`, adjacent fighter absent from
  `zones`).

After the fix, temporarily disabled both Step 2 hunks with the edit tool (`placement_prefix = ""`
and the adjacent `placed_zones` loop empty), ran the new tests: the same 3 failures at the same
lines. Restored both hunks and ran `uv run pytest -q tests/test_production.py
tests/factions/test_saar.py`: 89 passed (the 3 new tests plus the existing discount test matched by `-k`: 4 passed).

### Open questions

- None.

### Attempt 2

#### Changed files

- `src/core/production.py`: `produced_ctx` keeps adjacent placements separate as
  `adjacent_zones` (`position -> zone -> type -> count`); `production_adjacent` keys are plain
  positions again (the grant prefix stays only in `production_placed`); `_DUAL` is a frozenset.
- `src/core/tactical.py`: `_DUAL_PRODUCTION` annotated `frozenset[str]`.
- `src/core/game_state.py`: two-line `grant:` key protocol comment at `production_placed` (comment only).
- `src/core/hooks/factions/saar.py`: Rowl Sarrig reads both `zones` and `adjacent_zones`, option ids
  carry the adjacent origin (`<pos>@<zone>|type|i`), and transfers leave each unit's real system.
- `src/core/hooks/factions/bastion.py`: The Icon builds `produced_ship_origins` (producing +
  adjacent systems) and moves every ship out of its actual system; minimal diff for T-0811.
- `src/core/hooks/factions/crimson.py`: Homesick Phantom `produced_ship_origins` counts and removes
  adjacent-produced ships from their real system.
- `src/core/hooks/factions/argent.py`: Trilossa reads adjacent planet zones from `adjacent_zones`.
- `src/core/hooks/factions/hacan.py`: Auto-Factories sums `production_adjacent` too.
- `tests/test_production.py`: save round-trip test for `grant:` keys.
- `tests/factions/test_saar.py`: Rowl Sarrig adjacent fighter moved end-to-end without duplicating or
  moving the older home fighter.
- `tests/factions/test_bastion.py`: The Icon moves an adjacent-only produced ship from its system.
- `tests/factions/test_crimson.py`: Homesick Phantom sees and stores an adjacent-produced ship.
- `tests/factions/test_hacan.py`: Auto-Factories counts an adjacent placement.

#### QA

- `uv run pytest -q tests/test_production.py tests/test_exploration.py tests/factions/test_saar.py tests/factions/test_argent.py tests/factions/test_arborec.py tests/factions/test_bastion.py tests/factions/test_crimson.py tests/factions/test_hacan.py tests/factions/test_flows_saar.py` -> 305 passed.
- `uv run pytest -q -n auto -k "production or produce or grant" tests --ignore=tests/engine` -> 314 passed.
- `uv run pytest -q -n auto -k "production or produce" tests --ignore=tests/engine` -> 250 passed.
- `uv run ruff check` on all changed src/tests files -> clean; `uv run mypy` on all changed src files -> no issues.
- Skipped: full suite, frontend (backend-only), `tests/engine` as instructed.

#### Anti-vacuity

- Probe A (`placement_prefix = ""` with the edit tool, then restored):
  `test_card_grant_production_does_not_eat_the_dock_limit` failed at `tests/test_production.py:664`,
  `test_arborec_dock_full_limit_survives_a_card_grant_infantry` at `:692`, and
  `test_card_grant_placement_keys_survive_a_save_roundtrip` at `:721`
  (`{'jord': ...} != {'grant:jord': ...}`). Restored: 15 passed in the
  card_grant/arborec/adjacent filter.
- Probe B (disabled adjacent handling with the edit tool in `production.py`, `bastion.py`,
  `crimson.py`, `hacan.py`, then restored): `test_rowl_sarrig_moves_a_fighter_placed_in_an_adjacent_system`
  failed at `tests/factions/test_saar.py:684` (no offer), `test_the_icon_moves_a_ship_produced_in_an_adjacent_system`
  at `tests/factions/test_bastion.py:786` (`_icon_ready` false), `test_phantom_sees_a_ship_produced_in_an_adjacent_system`
  at `tests/factions/test_crimson.py:1042` (no offer), `test_auto_factories_counts_an_adjacent_placement`
  at `tests/factions/test_hacan.py:181` (`_many_ships` false). Restored: 15 passed.
