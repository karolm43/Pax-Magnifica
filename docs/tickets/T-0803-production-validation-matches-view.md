---
id: T-0803
title: Production validation uses the same blockade and the same ready planets as the production window
status: done
owner: builder
scope: backend
created: 2026-12-19
---

## Goal

Production enforces exactly what the production window shows: a system blockaded by ships on a planet (Naaz-Rokha
Eidolon Maximum) refuses ship production, and an off-board planet the player controls (for example Custodia
Vigilia) counts toward the production budget and is listed in the window so it can be spent.

## Context

- Source: director audit 2026-12-19 wave 1 (`ponytail-audit` of `src/core/production.py`), findings 1, 2;
  re-read by the director in the code.
- Blockade: `validate_production` hand-rolls the check over `system.space_units` only
  (`src/core/production.py:1076-1090`); `is_blockaded` (`:577-588`) also counts
  `ship_roles.has_planet_ships` (planet-ships, `docs/rules_tirules/F_naaz_rokha.md:75` "can blockade space
  docks"; `tests/factions/test_naaz.py:690` asserts `is_blockaded` is True). The view and
  `ship_placement_allowed` use `is_blockaded`; the commit does not. Rule `R_producing_units` (blockaded =>
  no ships) - no new rule.
- Budget: `available_budget` (`:697-726`) enumerates `state.systems[*].planet_owners`, `ocean_cards` and
  relic pseudo-planets by hand; it misses `state.offboard_planets`. The single enumeration is
  `payment.ready_planet_values` (`src/core/payment.py:29-56`, includes off-board planets and spendable relic
  pseudo-planets); `production.ready_planets` (`:682`), `auto_pay` and `_validate_spend` (`:1711-1714`) already
  use it. Build the budget from that enumeration through `pay_value` (keeps Freelancers influence-as-resources).
- View: `src/api/routers/production.py:95-133` lists map planets and ocean cards, not off-board planets; add
  them with the same fields (`position: ""`, `inActiveSystem: False`).
- Ponytail: delete the hand-rolled loops, call the existing functions.

## Steps

1. Tests first: `tests/factions/test_naaz.py` - producing a ship in a system with an enemy Eidolon Maximum on a
   planet raises (blockade); `tests/test_production.py` - a player whose only ready resource source is an
   off-board planet can produce a 1-cost unit and the window payload lists that planet (find the off-board
   planet fixture with `rg -n "offboard_planets" tests`). Both fail now.
2. `src/core/production.py` - `validate_production` blockade via `is_blockaded`; `available_budget` via the
   ready-planet enumeration.
3. `src/api/routers/production.py` - off-board planets in the `planets` list.

## Done when

- Both tests fail with Steps 2-3 reverted and pass with them (anti-vacuity in `## Result`).
- Production, payment and Naaz tests stay green.

## QA

```bash
uv run pytest -q tests/test_production.py tests/factions/test_naaz.py
uv run pytest -q -n auto -k "production or produce or blockade or payment" tests --ignore=tests/engine
uv run ruff check src/core/production.py src/api/routers/production.py
uv run mypy src/core/production.py src/api/routers/production.py
```

## Out of scope

- Grant counters and Integrated Economy context (T-0804), the window's grant fields and affordability (T-0805),
  frontend.

## Result

### Changed files

- `src/core/production.py` â€” `available_budget` now sums `pay_value` over the keys of
  `payment.ready_planet_values(..., "resources")` (covers off-board planets, ocean cards and spendable
  relic pseudo-planets, keeps Freelancers influence-as-resources); `validate_production` ship blockade uses
  `is_blockaded` (counts planet-ships such as Naaz Eidolon Maximum).
- `src/api/routers/production.py` â€” production view `planets` lists the player's off-board planets
  (`position: ""`, `inActiveSystem: False`, same fields as map planets).
- `tests/factions/test_naaz.py` â€” `test_eidolon_maximum_blockades_ship_production`.
- `tests/test_production.py` â€” `test_budget_counts_offboard_planet`,
  `test_produce_pays_with_an_offboard_planet`, `test_production_view_lists_offboard_planet`.

No route signature changed â€” no server restart warning needed.

### QA

- `uv run pytest -q tests/test_production.py tests/factions/test_naaz.py` â€” 79 passed.
- `uv run pytest -q -n auto -k "production or produce or blockade or payment" tests --ignore=tests/engine` â€” 275 passed.
- `uv run ruff check src/core/production.py src/api/routers/production.py tests/test_production.py tests/factions/test_naaz.py` â€” clean.
- `uv run mypy src/core/production.py src/api/routers/production.py tests/test_production.py tests/factions/test_naaz.py` â€” clean.
- Skipped: none in ticket QA.

### Anti-vacuity

Reverted the Steps 2â€“3 hunks in `src/core/production.py` and `src/api/routers/production.py` (re-applied
afterwards):

- `test_eidolon_maximum_blockades_ship_production` â€” `Failed: DID NOT RAISE ValueError` at `pytest.raises(ValueError, match="blockade")`.
- `test_budget_counts_offboard_planet` â€” `AssertionError: assert 0 == 2`.
- `test_produce_pays_with_an_offboard_planet` â€” `ValueError: Not enough resources: cost 1 > available 0`.
- `test_production_view_lists_offboard_planet` â€” `StopIteration` (off-board planet absent from view).

With the changes restored all four pass (79 passed in the targeted suite above).
