---
id: T-0408
title: PAX Assault Cannon round rolls the galvanized die twice too
status: done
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

## Result

- `src/core/battle_units.py`: new generic `CombatUnit.roll_twice` flag (default `False`).
  `combat_units` sets it via `_rolls_twice`, which reads the existing doubling signal at
  `POINT_COMBAT_EXTRA_DICE` - an effect-sourced MODIFY hook returning the unit's base dice
  plus every other extra die (PAX Assault Cannon's round hook) - with no faction/card name
  check and no second Assault-specific branch. `total_dice` doubles `galvanized_dice` only
  when `roll_twice` (both champion and normal branches); `galvanized_dice` itself is
  unchanged, so galvanized AFB dice stay single.
- `tests/test_pax_tech_generic_b.py`: removed the strict xfail, renamed the test to
  `test_pax_assault_cannon_galvanized_die_rolls_twice` (asserts `roll_twice`,
  `galvanized_dice == 1`, `total_dice == 6`); added control
  `test_pax_galvanized_die_rolls_once_without_assault_round` (`total_dice == 3`).
- Step 3 done after review approval: dropped the `todo` for
  `C_technology/assault-cannon/6` in `tests/pax_rulings_status.json` (exact small replace);
  added a `# HOOK-CANDIDATE:` comment at `_rolls_twice` in `battle_units.py`. QA re-run:
  `test_pax_ruling_coverage.py` + `test_battle.py` 30 passed;
  `test_pax_tech_generic_b.py -k "galvanized or assault"` 8 passed; ruff/mypy on
  `battle_units.py` clean.

### Anti-vacuity

- Disabled the production change only (`galvanized_dice * (1 if roll_twice else 1)` in
  `total_dice`, edited in `battle_units.py`), ran
  `pytest -q tests/test_pax_tech_generic_b.py -k "galvanized or assault_cannon_rolls_bonus"`:
  `test_pax_assault_cannon_galvanized_die_rolls_twice` failed with
  `AssertionError: assert 5 == 6` at `tests/test_pax_tech_generic_b.py:2552`
  (1 failed, 2 passed - the control correctly stayed green).
- Restored the doubling; same command green (3 passed).

### QA

- `uv run pytest -q tests/test_pax_tech_generic_b.py tests/test_battle.py` - run twice:
  132 passed, 1 failed. The only failure is
  `test_pax_fleet_logistics_never_moves_a_fighter`, caused by the parallel T-0409 builder's
  in-progress, uncommitted `src/core/hooks/technologies_pax.py` changes in the same tree
  (their ticket is `in-progress`; a later re-run during their edits also showed their
  mid-edit `UnboundLocalError`). That test is outside this ticket's files and was green
  independently of this change - re-verify this command at commit once T-0409 lands.
- `uv run pytest -q tests/test_battle.py` - 25 passed.
- `uv run pytest -q tests/test_pax_tech_generic_b.py -k "galvanized or assault" tests/test_battle.py` - 8 passed.
- `uv run ruff check src/core/battle_units.py` - no issues.
- `uv run mypy src/core/battle_units.py` - success, no issues.
- Skipped: full suite (per dispatch instructions; do not run it).
