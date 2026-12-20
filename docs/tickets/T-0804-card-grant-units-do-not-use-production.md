---
id: T-0804
title: Units produced by a card grant do not eat the PRODUCTION limit; units placed adjacent reach production hooks
status: open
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
