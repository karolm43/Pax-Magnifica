---
id: T-0356
title: PAX Sh'val, Harbinger hits only the defender - the player who controls the planet
status: done
owner: builder
scope: backend
created: 2026-12-12
---

## Goal

Sh'val's hits go to the defender's ground forces, and the defender is the player who controls the planet -
the N'orr player no longer picks among every other player with ground forces in the system.

## Context

- User ruling 2026-12-12: "only one defender - the planet's controller" (recorded by T-0354 in
  `docs/rules_pax/C_leaders.md`). Depends on T-0354. Card: `bsp_sardakkhero` (`assets/data/leaders/*.json`,
  "produce 1 hit to the defender's ground forces").
- Code today: `src/core/hooks/factions/sardakk.py:846-864` (`_pax_hero_defenders` = every other player with
  combat-capable ground forces), `:880-899` (`pax_hero_inputs` offers a `defender` choice), `:1010-1019`
  (`tekklar_conditioning_pax` hits the chosen defender). Tests: `tests/test_pax_leaders_b.py:720,748,780,808`
  (single defender).
- Sub-case without a source (asked to the user by the director; implement this default unless the ticket is
  amended): two different other players each control a planet in the active system. The N'orr player picks the
  PLANET (map click, never a list - AGENTS.md; reuse the existing planet-target input type) and its controller is
  the defender; ground forces of a player on a planet they do not control are not "the defender's".

## Steps

1. `src/core/hooks/factions/sardakk.py` - defender = controller of a planet in the active system that holds
   their ground forces; one candidate -> no input; several -> planet pick.
2. `tests/test_pax_leaders_b.py` - ground forces of a non-controller ignored; one controller -> no choice;
   two controllers -> planet input, hits land on that controller only.

## Done when

- Tests green; no input offers a non-controller.

## QA

```bash
uv run pytest -q tests/test_pax_leaders_b.py tests/factions/test_sardakk.py tests/test_pax_ruling_coverage.py
uv run ruff check src/core/hooks/factions/sardakk.py tests/test_pax_leaders_b.py
uv run mypy src/core/hooks/factions/sardakk.py tests/test_pax_leaders_b.py
```

## Out of scope

- The official Sardakk hero; frontend.

## Result

Changed files: `src/core/hooks/factions/sardakk.py`, `tests/test_pax_leaders_b.py`, this ticket.

- `sardakk.py`: the defender is the controller of a planet in the active system holding their
  combat-capable ground forces (`_pax_hero_defenders`, now documented as such; non-controllers'
  forces on that planet are never queried). New `_pax_hero_defender` resolves the sole defender:
  one controller -> that player (no input); several controllers -> the `planet` param's
  controller (`ValueError` for any other planet); none -> no defender. `pax_hero_inputs` now
  returns `[]` for zero/one controller and, for several, one map-pickable
  `oi.choice("planet", ...)` (options are planet ids with `ref=("planet", id)`, never player
  ids). `tekklar_conditioning_pax` resolves via `_pax_hero_defender`; the old `defender`
  player-choice param is gone. Assignment (`pax_hits_inputs`/`pax_hero_hits`) is unchanged:
  the defender still assigns across all of their own planets.
- `tests/test_pax_leaders_b.py`: existing Sh'val tests now play `{}` (sole controller -> form
  inputs asserted `[]` in the immediate and split tests); `_sardakk_hero_act` plays `{}` too
  (official effect ignores params). Two new tests (below).

Proven ruling ids (for `tests/pax_rulings_status.json` - NOT edited here; orchestrator to set
`C_leaders/sh-val-harbinger/7` to covered-by-flow):

- `C_leaders/sh-val-harbinger/7` ->
  `tests.test_pax_leaders_b::test_shval_pax_hits_are_assigned_immediately` (sole controller, no choice),
  `tests.test_pax_leaders_b::test_shval_pax_non_controller_forces_are_not_the_defenders`
  (p3's infantry on p2's planet untouched, hits bank is p2's only),
  `tests.test_pax_leaders_b::test_shval_pax_two_controllers_pick_a_planet`
  (`planet` choice with planet refs only, hits land on the picked planet's controller only).

QA (all run this session):

- `uv run pytest -q tests/test_pax_leaders_b.py tests/factions/test_sardakk.py tests/test_pax_ruling_coverage.py`
  -> 72 passed.
- `uv run ruff check src/core/hooks/factions/sardakk.py tests/test_pax_leaders_b.py` -> no issues.
- `uv run mypy src/core/hooks/factions/sardakk.py tests/test_pax_leaders_b.py` -> success, no issues.
- Extra: `uv run pytest -q tests/factions/test_flows_sardakk.py -k shval` -> 2 passed. Note that
  out-of-scope flow test still passes `{"defender": flow.other}`; `validate_params` drops the
  unknown key and the sole controller is auto-derived - it needs no change, but a later cleanup
  may drop the param.

### Anti-vacuity

Temporarily reverted the production hunk by edit (old `defender` player choice in
`pax_hero_inputs` + old chosen-defender logic in the effect), ran the three tests citing /7:

- `test_shval_pax_hits_are_assigned_immediately` - FAILED (`form["inputs"] == []` got the old
  defender choice)
- `test_shval_pax_non_controller_forces_are_not_the_defenders` - FAILED at
  `tests/test_pax_leaders_b.py:852`: `assert [{'key': 'defender', ...}] == []`
- `test_shval_pax_two_controllers_pick_a_planet` - FAILED at
  `tests/test_pax_leaders_b.py:888`: `assert 'defender' == 'planet'`

Restored the change by edit; green run is the 72-passed QA above (6 Sh'val tests in
`test_pax_leaders_b.py` passed individually after the fix).

### Attempt 2

Reviewer CHANGES_REQUESTED (code correct, docs contradictory); docs-only fix plus the flow-test
param cleanup. No production code touched this attempt, status stays `review`.

- `docs/rules/R61.md` §61.9 sardakkhero bullet: replaced "with two other players holding ground
  forces there, the N'orr player names the defender (T-0202)" with the current behaviour - the
  defender is the player who controls the planet; one controller -> no choice; several
  controlling players -> the N'orr player picks a planet among those with an eligible controller
  and that planet's controller is the sole defender (T-0356; user decision 2026-12-12).
- `docs/rules_pax/C_leaders.md` sh-val-harbinger/7: folded the multi-controller sub-case into
  point 7's text ("If several controlling players hold eligible ground forces in the active
  system, the N'orr player picks a planet among those with an eligible controller, and its
  controller is the sole defender"). Mid-attempt update: the user decided 2026-12-12 (via the
  orchestrator) that this sub-case is correct, so it is recorded under the point's existing
  `user 2026-12-12` src - NOT as a ⚠️ ASSUMPTION (an assumption bullet drafted moments earlier
  was removed again). Point numbering unchanged; `tests/pax_rulings_status.json` untouched.
- `tests/factions/test_flows_sardakk.py:167`: dropped the removed `{"defender": flow.other}`
  param; the flow now plays `flow.use("leader", "sardakkhero")` and relies on the sole-controller
  auto-derivation (the other planet in that test has the same sole controller).

QA (attempt 2, all run this session):

- `uv run pytest -q tests/test_pax_leaders_b.py tests/factions/test_flows_sardakk.py tests/test_pax_ruling_coverage.py tests/test_ruling_coverage.py`
  -> 69 passed. (A first run failed inside `marked_ids()` importing
  `tests/test_pax_promissory_notes.py` with an IndentationError from a parallel session's
  in-progress edit in the shared tree; that file is outside this ticket's scope, and the
  immediate rerun was green - `test_pax_ruling_coverage.py` alone also passed 5/5.)
- `uv run ruff check tests/factions/test_flows_sardakk.py src/core/hooks/factions/sardakk.py tests/test_pax_leaders_b.py`
  -> no issues.
- `uv run mypy tests/factions/test_flows_sardakk.py src/core/hooks/factions/sardakk.py tests/test_pax_leaders_b.py`
  -> success, no issues.

Anti-vacuity (attempt 2): docs/param-only change, no production behaviour change - the
attempt-1 anti-vacuity proof stands. The flow-test edit is verified by the green flow run above
(removing the param would have left hits unassigned under the old `defender`-param contract).
