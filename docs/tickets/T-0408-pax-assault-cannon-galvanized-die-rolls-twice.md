---
id: T-0408
title: PAX Assault Cannon round rolls the galvanized die twice too
status: open
owner: builder
scope: backend
created: 2026-12-12
---

## Goal

In a combat round where the PAX Assault Cannon makes a unit type roll twice, a galvanized unit of that type rolls
its galvanized bonus die twice as well, like every other die it has.

## Context

- Ruling: `docs/rules_pax/C_technology.md:131` (`C_technology/assault-cannon/6`): "The unit rolls all of its dice
  twice, bonus dice included."
- Card: `assets/data/technologies/black_spectrum.json:208` ("your units of that type roll twice").
- Code: the Assault hooks double base / extra / bonus dice (`src/core/hooks/technologies_pax.py:671-692`), but
  `CombatUnit.galvanized_dice` (`src/core/battle_units.py:96-107`) is added once, outside those hook points
  (`total_dice`, `:101-107`; group build `assign_units`, `:267-317`).
- Strict xfail to flip: `tests/test_pax_tech_generic_b.py:2529`
  (`test_pax_assault_cannon_galvanized_die_not_doubled_yet`).
- Keep the doubling in ONE place: reuse the same "roll twice" signal the Assault hooks already set; do not add a
  second Assault-specific branch.

## Steps

1. `src/core/battle_units.py` - when the group's dice are doubled for this round by the Assault effect, double
   `galvanized_dice` in `total_dice` as well (read the existing doubling signal; no faction/card name check).
2. `tests/test_pax_tech_generic_b.py` - remove the xfail marker (rename the test if its name says "not doubled
   yet"); add a control case: a galvanized unit with no Assault round rolls its galvanized die once.
3. Orchestrator at commit: drop the `todo` for `C_technology/assault-cannon/6` in `tests/pax_rulings_status.json`.

## Done when

- Galvanized unit under PAX Assault Cannon rolls (base + galvanized) x2; without it, unchanged.

## QA

```bash
uv run pytest -q tests/test_pax_tech_generic_b.py tests/test_battle.py
uv run ruff check src/core/battle_units.py
uv run mypy src/core/battle_units.py
```

## Out of scope

- `src/core/hooks/technologies_pax.py` (owned by T-0409); official Assault Cannon.
