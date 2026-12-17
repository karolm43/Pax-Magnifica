---
id: T-0685
title: PAX 1.1 ruling gaps - Lucky Shot resolves before a later Scramble Frequency reroll; T-Ro and Intimidate Council todo rulings get tests
status: done
owner: builder
scope: backend
created: 2026-12-17
---

## Goal

The last open PAX 1.1 rule points are written down and proven by tests: a Lucky Shot played on a Space Cannon
Defense roll keeps its destructions even if Scramble Frequency later rerolls those dice; the normal hits of that
Space Cannon Defense roll are still produced and assigned as usual; the PAX T-Ro infantry come from reinforcements
and go on one planet; PAX Intimidate Council counts ships in 3 non-Fracture systems.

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

### Changed files

- `docs/rules_pax/C_action_cards.md` - added two `[U]` points under `## Lucky Shot`: a later Scramble Frequency reroll
  does not undo an already-resolved Lucky Shot (`card action_cards/scramble; user 2026-12-17; ticket T-0685`), and
  Lucky Shot does not consume, cancel or replace the dice's hits (normal Space Cannon Defense hits still produced and
  assigned; `user 2026-12-17; ticket T-0685`).
- `tests/test_pax_lucky_shot_burial_sites.py` - added `test_pax_lucky_shot_destruction_survives_a_later_scramble_reroll`
  (`C_action_cards/lucky-shot/6`) and `test_pax_lucky_shot_leaves_the_space_cannon_defense_hits_unchanged`
  (`C_action_cards/lucky-shot/7`).
- `tests/test_pax_gate_leaders.py` - added `test_pax_tro_places_two_infantry_on_one_planet` (`C_leaders/t-ro/6`).
- `tests/test_pax_objectives_secret.py` - added `test_intimidate_council_needs_three_non_fracture_systems`
  (`C_objectives/intimidate-council/3`).
- `tests/pax_rulings_status.json` - removed the two `todo` entries (`C_leaders/t-ro/6`,
  `C_objectives/intimidate-council/3`).
- `docs/tickets/T-0685-pax-1-1-ruling-gaps-lucky-shot-order-t-ro-intimidate-council.md` - status, Goal/Done when
  additions for the hits decision, and this Result.

No production code was changed: the tests confirmed the existing hooks already behave per the rulings.

### QA

- `uv run pytest -q tests/test_pax_lucky_shot_burial_sites.py tests/test_pax_ruling_coverage.py tests/test_ruling_coverage.py tests/test_pax_leaders_b.py tests/test_pax_gate_leaders.py tests/test_tickets.py`
  -> `147 passed`.
- `uv run pytest -q -k "intimidate or t_ro or tro" tests`
  -> `693 passed, 1 failed, 1 skipped`. The one failure is unrelated and pre-existing:
  `tests/engine/test_route_coverage.py::test_every_actor_post_route_is_mapped_or_exempt` (`/relic/use` actor-bearing POST
  route not mapped in `bot_http.HTTP`). That file was only collected because `t_ro` matches the substring in
  `test_route_coverage`; no touched file is involved, and `git status` shows only this ticket's files modified.
- `uv run ruff check src tests` -> no issues.
- `uv run mypy src/core` -> no issues.

### Skipped checks

- None (frontend out of scope; no production code changed).

### Anti-vacuity

- Lucky Shot vs Scramble (`C_action_cards/lucky-shot/6`): temporarily recorded the destroyed targets on the roll entry
  in `lucky_shot_pax` and restored them in `invasion.reroll_pending_defense` (undo on reroll). Test failed at
  `tests/test_pax_lucky_shot_burial_sites.py:329`
  (`assert 'cruiser' not in {'cruiser': 1}`). Restored -> green (`147 passed`).
- Lucky Shot hits unchanged (`C_action_cards/lucky-shot/7`): temporarily added
  `state.invasion.defense_pending.clear()` in `lucky_shot_pax`. Test failed at
  `tests/test_pax_lucky_shot_burial_sites.py:355` (`assert {} == {'maaluuk': 1}`). Restored -> green.
- T'ro one planet (`C_leaders/t-ro/6`): temporarily split the placement across the chosen planet and another controlled
  planet in `sardakk.tro_place_pax` (1 infantry each). Test failed at `tests/test_pax_gate_leaders.py:854`
  (`assert 2 == 3`). Restored -> green.
- Intimidate Council non-Fracture (`C_objectives/intimidate-council/3`): temporarily removed `and _not_fracture(pos)`
  from `_pax_intimidate`. Test failed at `tests/test_pax_objectives_secret.py:1650` (`assert 3 == 2`). Restored -> green.

### Open questions

- None.
