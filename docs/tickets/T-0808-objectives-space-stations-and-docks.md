---
id: T-0808
title: Objectives treat space stations as non-planets and find docks through the unit catalog
status: done
owner: builder
scope: backend
created: 2026-12-19
---

## Goal

Objectives follow the space-station rule: "Stake Your Claim" is not met just because another player controls a
space station in your system, and a system whose only card is a space station counts as a system "that does not
contain planets" (Explore Deep Space, Patrol Vast Territories and their PAX versions). Space-dock objectives see
every unit that counts as a space dock (PAX Plenary Orbital) regardless of process state.

## Context

- Source: director audit 2026-12-19 wave 1 (`objective_progress.py` findings 3, 4, 5, 7, 8); finding 3 re-read
  by the director in the code.
- Rule: `docs/rules_tirules/R_space_stations.md:29-30` "Space Stations do not count as planets for the purpose
  of scoring objectives" and station-only tiles have no planets. Our section `docs/rules/R23.md` 23.1 says a
  station is not a planet but does not mention objectives - **add the objective line to R23.1 first**.
  Thunder's Edge is enabled (`assets/enabled_sources.json`), so this is v1 content.
- Code:
  - `_p_shared_system` (`src/core/objective_progress.py:795-804`) scans `system.planet_owners.values()`
    without the existing `View._counts_as_planet` (`:383-386`). Tile `109` (`bellatrix` + station
    `tsionstation`).
  - `View.planets_of_system` (`:398-399`) returns stations too; used by `_p_no_planet_systems` (`:741-742`)
    and `_pax_no_planet_systems` (`:1087-1091`). Tile `117` (`thewatchtower`, `SPACESTATION`). Filter
    stations there (check other callers of `planets_of_system` in the module still want planets only).
  - `_has_space_dock` / `_dock_positions` (`:937-968`, `:1437-1447`) re-implement
    `unit_catalog.dock_systems` / `is_space_dock` (`src/core/unit_catalog.py:176-205`) and fall back to the
    literal `"spacedock"` when no registry is bound globally. Delete them; use the catalog with `v.registry`.
  - `_pax_outer_rim` (`:1083-1084`) only returns `_pax_edge(v)`; point the table entry (`:1747`) at
    `_pax_edge` like `control_borderlands` (`:1711`).
  - `push_boundaries` (`:528-537`, threshold `:66`) has no progress test.

## Steps

1. `docs/rules/R23.md` 23.1 - "Space stations do not count as planets for scoring objectives; a station-only
   system has no planets (R_space_stations 29-30)".
2. Tests first in `tests/test_objective_conditions.py`: Stake Your Claim with only another player's station ->
   not met; a ship in a station-only system counts for Explore Deep Space; `fwm` with a Plenary Orbital and no
   bound registry -> met; Push Boundaries progress 2 (and 0 with one planet fewer). The first three fail now.
3. `src/core/objective_progress.py` - the station filters, the catalog dock lookup, delete the two dock helpers
   and `_pax_outer_rim`.

## Done when

- Step 2 tests (first three) fail with Step 3 reverted and pass with it (anti-vacuity in `## Result`).
- Objective tests (official and PAX) stay green.

## QA

```bash
uv run pytest -q tests/test_objective_conditions.py tests/test_objective_progress.py tests/test_objective_rulings.py tests/test_pax_objectives_secret.py
uv run pytest -q -n auto -k "objective or station or score" tests --ignore=tests/engine
uv run ruff check src/core/objective_progress.py
uv run mypy src/core/objective_progress.py
```

## Out of scope

- Spend objectives (T-0807), web-data caching (T-0809), `unit_catalog.py` changes.

## Result

### Changed files

- `docs/rules/R23.md` — 23.1: space stations do not count as planets for scoring objectives; a station-only system has no planets (R_space_stations notes 13-14, lines 29-30).
- `src/core/objective_progress.py`:
  - `View.planets_of_system` filters stations through `_counts_as_planet` (covers Explore Deep Space / PAX variants and keeps all other callers on real planets).
  - `_p_shared_system` ignores stations when checking another player's owned planets (Stake Your Claim).
  - Deleted `_has_space_dock`, `_dock_positions` and `_pax_outer_rim`; `_p_blockade_dock` and `_pax_space_docks` use `unit_catalog.dock_systems` with `v.registry`; PAX `outer_rim` table entry points at `_pax_edge`.
  - Reworded `controlled_ready_planets` docstring from deleted `View.ready_planets` to `payment.ready_planet_values` (T-0807 doc nit).
- `tests/test_objective_conditions.py` — added the four tests below (not added to `OBJECTIVE_COVERS`, which the compliance sweep asserts is exactly the T-0503 set).

### Anti-vacuity

Reverted via edit tool only (no git checkout/stash) the three production hunks (`View.planets_of_system` station filter, `_p_shared_system` station filter, `_pax_space_docks` catalog lookup temporarily gated on `bound_registry()` to reproduce the old no-bound-registry fallback), then ran the new tests:

- `test_stake_your_claim_ignores_another_players_space_station`: `tests/test_objective_conditions.py:486: assert (value, threshold) == (0, 1)` — `assert (1, 1) == (0, 1)`.
- `test_explore_deep_space_counts_a_station_only_system`: `tests/test_objective_conditions.py:513: assert (value, threshold) == (1, 3)` — `assert (0, 3) == (1, 3)`.
- `test_fuel_the_war_machine_counts_plenary_orbital_without_bound_registry`: `tests/test_objective_conditions.py:549: assert (value, threshold) == (3, 3)` — `assert (0, 3) == (3, 3)`.
- `test_push_boundaries_threshold`: coverage test for the unchanged `_p_push_boundaries`; it passed before and after (also passed in the initial red run).

After restoring the three hunks: all four new tests green (`4 passed`); `_pax_outer_rim` removal is a pure refactor with identical behaviour (no test).

### QA

- `uv run pytest -q tests/test_objective_conditions.py tests/test_objective_progress.py tests/test_objective_rulings.py tests/test_pax_objectives_secret.py` — 254 passed.
- `uv run pytest -q -n auto -k "objective or station or score" tests --ignore=tests/engine` — 1188 passed in 88.49s (pytest printed an unrelated `PytestUnraisableExceptionWarning` weakref teardown warning; no test failed).
- `uv run ruff check src/core/objective_progress.py tests/test_objective_conditions.py` — no issues.
- `uv run mypy src/core/objective_progress.py` — success, no issues.
- `uv run pytest -q tests/test_compliance_sweep.py -k "objective or archetype_mapping"` — 8 passed.

Skipped: full suite, engine suite and frontend QA (out of scope for this ticket).

### Open questions

None.
