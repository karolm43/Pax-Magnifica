---
id: T-0305
title: Incursion flips one breach per activation
status: open
owner: builder
scope: backend
created: 2026-12-09
---

## Goal

When the Crimson Rebellion activates a system with breaches, Incursion offers to flip one breach ("that breach");
with several breaches in the system the player picks which one. Today the form lets them flip all of them.

## Context

- Rules: `docs/rules/R62.md:451` (after T-0300). User decision 2026-12-09: card text wins.
- Card text `assets/data/abilities/te_abilities.json:68` ("...you may flip that breach..."). Rulings
  `docs/rules_tirules/F_rebellion.md:16-17` - only the status-phase removal grants "any or all".
- Code `src/core/hooks/factions/crimson.py`: `_breach_chips` `:247-255`; Incursion inputs `:262-266`
  (`oi.multi("breaches", "Breaches to flip", chips, 1, len(chips))`); effect `:274-285` flips every picked chip.
- Tests: `tests/factions/test_crimson.py`, `tests/factions/test_flows_crimson.py` (the API scenario must keep its
  `@covers`).
- Frontend: a single choice of chips is rendered by the generic offer form - no frontend change expected.

## Steps

1. `src/core/hooks/factions/crimson.py` - Incursion input becomes a single choice among `_breach_chips` (one chip;
   with one breach the form still asks, as it is a "may"); the effect flips that one breach; a value naming more
   than one breach -> `ValueError`.
2. `tests/factions/test_crimson.py` - two breaches in the system: the form offers one pick; flipping one leaves the
   other as it was; a two-breach payload is rejected. Update `tests/factions/test_flows_crimson.py` if it sends a
   list.

## Done when

- Incursion flips exactly one breach per activation; the tests above are green.

## QA

```bash
uv run pytest -q tests/factions/test_crimson.py tests/factions/test_flows_crimson.py tests/factions/test_flow_coverage.py
uv run ruff check src/core/hooks/factions/crimson.py
uv run mypy src/core/hooks/factions/crimson.py
```

## Out of scope

- The status-phase removal (any or all stays); `docs/rules/**` (T-0300).
