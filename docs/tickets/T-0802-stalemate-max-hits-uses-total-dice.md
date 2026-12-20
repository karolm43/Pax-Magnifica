---
id: T-0802
title: Stalemate detection counts every die a unit rolls (galvanized, Assault Cannon roll-twice)
status: open
owner: builder
scope: backend
created: 2026-12-19
---

## Goal

A combat is declared a stalemate only when neither side can really destroy the other: a galvanized cruiser
that rolls 2 dice counts as 2 possible hits, so the attacker is not forced to retreat or lose its fleet in a
fight it could win.

## Context

- Source: director audit 2026-12-19 wave 1 (`battle.py` finding 4); re-read by the director.
- `src/core/battle_stalemate.py:28-38` `_max_hits`: `unit.count * unit.dice_per_unit + unit.bonus_dice`
  (+ champion delta); ignores `galvanized_dice` and `roll_twice`. The single source of a unit's dice is
  `CombatUnit.total_dice` (`src/core/battle_units.py:109-116`). Galvanize applies to any player's units
  (`docs/rules/R62.md:428`). The stalemate consequence: `src/core/battle.py:3034-3074` (forced retreat or
  all attacker units destroyed).
- Also check the `single_bonus` condition at `:34` (`hits_on - single_bonus <= DIE_SIDES` credits every
  die): count separately the dice that can hit with and without the bonus, only if a test shows a real case;
  otherwise leave it and note why in `## Result`.
- Existing stalemate tests: `tests/factions/test_rulings_nekro.py` (`_stalemate_combat`).

## Steps

1. Test first in `tests/factions/test_rulings_nekro.py` (or the module that owns `_stalemate_combat`): Letnev
   with Duranium Armor and 2 dreadnoughts vs one galvanized cruiser -> not a stalemate. Must fail now.
2. `src/core/battle_stalemate.py` - `_max_hits` built on `unit.total_dice` (dice that can hit at all).

## Done when

- The test fails with Step 2 reverted and passes with it (anti-vacuity in `## Result`); stalemate tests green.

## QA

```bash
uv run pytest -q tests/factions/test_rulings_nekro.py tests/test_battle.py
uv run pytest -q -n auto -k "stalemate or battle" tests --ignore=tests/engine
uv run ruff check src/core/battle_stalemate.py
uv run mypy src/core/battle_stalemate.py
```

## Out of scope

- `src/core/battle.py` (T-0800, T-0801).
