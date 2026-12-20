---
id: T-0803
title: Production validation uses the same blockade and the same ready planets as the production window
status: open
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
