---
id: T-0802
title: Stalemate detection counts every die a unit rolls (galvanized, Assault Cannon roll-twice)
status: done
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

## Result

Changed files:
- `src/core/battle_stalemate.py` — `_max_hits` counts a group's dice through `CombatUnit.total_dice`
  (galvanized and roll-twice dice included; champion dice are part of `total_dice`); the champion `elif`
  adds `champion_dice` when only the champion group can hit.
- `tests/factions/test_rulings_nekro.py` — added:
  - `test_stalemate_letnev_duranium_armor_vs_galvanized_cruiser`: the ticket board (Letnev with
    Duranium Armor + 2 dreadnoughts vs one galvanized cruiser) is no longer invulnerable on the Letnev
    side. Note: a lone cruiser has no SUSTAIN DAMAGE, so the cruiser side is never invulnerable and
    `is_stalemate` is False both before and after; the failing assertion is `invulnerable(...)` (line 693).
  - `test_stalemate_broken_by_galvanized_dreadnought`: the full `is_stalemate` flip on the existing
    Nekro/Letnev stalemate board (`_stalemate_combat`) with one of the attacker's dreadnoughts galvanized
    (second die pushes the opponent past its repair limit).

`single_bonus` condition (`unit.hits_on - unit.single_bonus <= DIE_SIDES`): left unchanged - it can only
differ from `hits_on <= DIE_SIDES` when `hits_on > DIE_SIDES` (10). Base combat values are at most 9 and in
a Nekro-Letnev combat the only negative roll modifier is PAX Antimass retreat (-1, at most once per round),
so `hits_on <= 10` and every die can hit with or without Gravleash's bonus. No real case exists to test.

### Anti-vacuity

With the Step 2 production change reverted in `src/core/battle_stalemate.py`:
- `test_stalemate_letnev_duranium_armor_vs_galvanized_cruiser` — `tests/factions/test_rulings_nekro.py:693`:
  `assert not battle_stalemate.invulnerable(...)` failed (returned `True`).
- `test_stalemate_broken_by_galvanized_dreadnought` — `tests/factions/test_rulings_nekro.py:704`:
  `assert not battle_stalemate.is_stalemate(state, sides)` failed (`assert not True`).
After restoring the change, `-k stalemate` gives `3 passed`.

QA:
- `uv run pytest -q tests/factions/test_rulings_nekro.py tests/test_battle.py` — 66 passed.
- `uv run pytest -q tests/factions/test_rulings_nekro.py tests/rulings_general/test_rulings_combat.py` —
  108 passed (other module importing `battle_stalemate`).
- `uv run pytest -q -n auto -k "stalemate or battle" tests --ignore=tests/engine` — 73 passed.
- `uv run ruff check src/core/battle_stalemate.py tests/factions/test_rulings_nekro.py` — no issues.
- `uv run mypy src/core/battle_stalemate.py tests/factions/test_rulings_nekro.py` — no issues.

Skipped: `tests/engine/` (excluded by ticket QA, slow); frontend (out of scope). No open questions.
