---
id: T-0808
title: Objectives treat space stations as non-planets and find docks through the unit catalog
status: open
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
