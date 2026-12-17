---
id: T-0685
title: PAX 1.1 ruling gaps - Lucky Shot resolves before a later Scramble Frequency reroll; T-Ro and Intimidate Council todo rulings get tests
status: in-progress
owner: builder
scope: backend
created: 2026-12-17
---

## Goal

The last open PAX 1.1 rule points are written down and proven by tests: a Lucky Shot played on a Space Cannon
Defense roll keeps its destructions even if Scramble Frequency later rerolls those dice; the PAX T-Ro infantry come
from reinforcements and go on one planet; PAX Intimidate Council counts ships in 3 non-Fracture systems.

## Context

- User decision 2026-12-17 (Lucky Shot vs Scramble Frequency, no ruling in the sources): reaction windows go
  through players starting with the active player in relative turn order; whoever's window comes first plays first,
  and that action card resolves completely. A later Scramble Frequency rerolls the dice but does not undo a Lucky
  Shot that already resolved. Current code already does this (reviewer T-0652: `src/core/hooks/action_cards_units.py`
  reads the dice at the moment Lucky Shot resolves) - this ticket records the decision and pins it with a test.
- Rules: `docs/rules_pax/C_action_cards.md` `## Lucky Shot` (add the decision as a `[U]` point, src
  `user 2026-12-17; ticket T-0685`); official Scramble Frequency text from `assets/data/action_cards/`.
- Open todo rulings in `tests/pax_rulings_status.json` (left by T-0647):
  - `C_leaders/t-ro/6` - "P14: the 2 infantry come from reinforcements and go on one planet".
  - `C_objectives/intimidate-council/3` - "ships in 3 non-Fracture systems".
- Guards: `tests/test_pax_ruling_coverage.py`, `tests/test_ruling_coverage.py`.

## Steps

1. `docs/rules_pax/C_action_cards.md`: add the Lucky Shot / Scramble Frequency `[U]` point.
2. Test (`tests/test_pax_lucky_shot_burial_sites.py`): SCD roll, Lucky Shot destroys a unit, then Scramble
   Frequency rerolls the same dice to low values - the destroyed unit stays destroyed; cite the new point with
   `@pax_ruling`.
3. Tests with `@pax_ruling` for `C_leaders/t-ro/6` and `C_objectives/intimidate-council/3`; remove both `todo`
   entries from `tests/pax_rulings_status.json`. If the code does not do what the point says, fix the code in the
   owning hook (no `if faction`).

## Done when

- `docs/rules_pax/C_action_cards.md` `## Lucky Shot` has the `[U]` points that a later Scramble Frequency reroll does
  not undo an already-resolved Lucky Shot, and that Lucky Shot does not consume, cancel or replace the dice's hits
  (the normal hits are still produced and assigned).
- `tests/pax_rulings_status.json` has no `todo` entry.
- The four points each have a test that fails when the behaviour is broken (anti-vacuity recorded).

### Anti-vacuity

- Temporarily make Lucky Shot re-read the dice after a reroll (or undo on reroll) - the new test fails; restore.
- Temporarily place T-Ro infantry on two planets / count a Fracture system for Intimidate Council - tests fail.

## QA

```bash
uv run pytest -q tests/test_pax_lucky_shot_burial_sites.py tests/test_pax_ruling_coverage.py tests/test_ruling_coverage.py tests/test_pax_leaders_b.py tests/test_pax_gate_leaders.py tests/test_tickets.py
uv run pytest -q -k "intimidate or t_ro or tro" tests
uv run ruff check src tests
uv run mypy src/core
```

## Out of scope

- Any other PAX card; frontend.

## Result
