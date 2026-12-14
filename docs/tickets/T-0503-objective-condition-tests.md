---
id: T-0503
title: Condition tests for the 20 untested objectives + sweep credit for them
status: done
owner: builder
scope: backend
created: 2026-12-14
---

## Goal

The release gate (`docs/audit/GATE.md` row B) lists 20 objectives (11 secret, 9 public) as "untested": nothing
proves that a player can score them exactly when the card text is met. A player who has 4 PDS on the board must
be able to score Establish a Perimeter, and a player with 3 must not. This ticket proves every one of them at the
threshold and one below it, plus the exclusions the card text names, and lets the compliance sweep credit those
tests so row B can turn green.

## Context

- Untested list (official set; the PAX set lists the subset `build_defenses, corner, massive_cities,
  unify_colonies, csl, eap, faa, mp, mrm, ose` with identical text): public `build_defenses`, `command_armada`,
  `corner`, `diversify`, `engineer_marvel`, `massive_cities`, `master_science`, `raise_fleet`, `unify_colonies`;
  secret `csl`, `eap`, `faa`, `fwm`, `gamf`, `mlp`, `mp`, `mrm`, `mtm`, `ose`, `sai`.
  Reproduce: `uv run python -c "from src.audit import compliance_sweep as cs, gate; [print(r.component_id) for r in gate._collect_sweeps()['official'].of(cs.UNTESTED)]"`.
- Why they are untested: their `docs/rules_tirules/C_objectives.md` sections are empty (no ruling id to cite), so
  `rulings_tested` can never be true; there is no flow scenario either. The sweep already has an explicit
  "test name -> component keys" credit for exactly this case: `archetype_covers()` at
  `src/audit/compliance_sweep.py:387-410`, read from `ARCHETYPE_COVERS` in `tests/test_exploration.py:40` and
  `tests/rulings_general/test_rulings_exploration.py`, used at `compliance_sweep.py:1152` / `:1185`. Its test is
  `tests/test_compliance_sweep.py:707-746`.
- Card text and numbers: `assets/` objective data (read via `registry.catalog.all(ComponentCategory.PUBLIC_OBJECTIVE |
  SECRET_OBJECTIVE)`); the sweep row `body` field prints the text. Never type a threshold from memory; the test
  reads `objective_progress.threshold(...)` and builds the board from the text.
- Evaluator: `src/core/objective_progress.py` - `evaluate(state, registry, grid, player_id, objective_id) ->
  (progress, goal, scoreable)` at `:1691`; progress functions mapped at `:1629-1653` (`_p_same_trait`,
  `_p_diversify`, `_p_structures`, `_p_engineer`, `_p_max_fleet`, `_p_seat_of_empire`, `_p_hazardous`,
  `_p_same_color_techs`, `_p_industrial`, `_p_space_docks`, `_p_dreadnoughts`, `_p_blockade_dock`, `_p_pds`,
  `_p_cultural`, `_p_mechs`, `_p_legendary_planet`). PAX has its own logic for `fwm`, `gamf`, `mlp`, `mtm`, `sai`
  (`:1600-1610`) - those PAX rows are already credited; test the official registry only.
- Existing partial tests (progress only, no threshold boundary): `tests/test_objective_progress.py:209`
  (`corner`, `faa`, `build_defenses`), `:229` (`raise_fleet`), `:394`/`:418` (`raise_fleet`, `command_armada`,
  `ose`), `:437` (`csl`). Reuse their `_state` / grid helpers pattern (`:16-60`), do not edit those tests.
- Rules: `docs/rules/R41.md` (status phase scoring). Text-specific exclusions to assert (all from the card text):
  `raise_fleet` / `command_armada` "non-fighter ships"; `engineer_marvel` "flagship or a war sun on the game
  board"; `ose` "control Mecatol Rex and 3 or more ships in its system" (control alone is not enough);
  `csl` "another player's space dock" (own dock does not count); `mtm` "1 mech on each of 4 planets" (2 mechs on
  one planet count once); `mlp` "4 technologies of the same color" (unit upgrades have no color);
  `diversify` / `master_science` "2 technologies in each of N colors".

## Steps

1. `+tests/test_objective_conditions.py` - one test per objective (20), each on the official registry: a board one
   short of the card text -> `evaluate(...)[2] is False`; the same board plus the missing piece -> `True`; plus the
   exclusion case listed above where the text names one. Parametrize where the shape is identical (trait counts,
   unit counts). Module-level `OBJECTIVE_COVERS: dict[str, tuple[str, ...]]` maps each test function name to the
   component keys it proves (`"public_objectives:build_defenses"`, `"secret_objectives:eap"`, ...).
2. `src/audit/compliance_sweep.py` - `archetype_covers()` also reads `OBJECTIVE_COVERS` from
   `tests.test_objective_conditions` (same stale-name check). Rename nothing; update its docstring to say it covers
   exploration archetypes and objective condition tests.
3. `tests/test_compliance_sweep.py` - the archetype-credit test (`:738-746`) expects the new keys; add a test that
   none of the 20 objective keys is `untested` in the official sweep and none of the 10 in the PAX sweep.
4. `uv run python -m src.audit.gate --write` - regenerate `docs/audit/GATE.md`; row B must read `broken 0,
   untested 0` for both sets.

## Done when

- Every one of the 20 objectives has a below/at-threshold test; the exclusions above are asserted.
- `docs/audit/GATE.md` row B is GREEN (`broken 0, untested 0` official and PAX).
- If a test shows the evaluator disagrees with the card text, do **not** change `objective_progress.py`: mark that
  test `xfail(strict=True, reason=...)`, keep it out of `OBJECTIVE_COVERS`, and list it in `## Result` for the
  director.

## QA

```bash
uv run pytest -q tests/test_objective_conditions.py tests/test_compliance_sweep.py tests/test_objective_progress.py tests/test_gate.py
uv run ruff check tests/test_objective_conditions.py src/audit/compliance_sweep.py tests/test_compliance_sweep.py
uv run mypy tests/test_objective_conditions.py src/audit/compliance_sweep.py tests/test_compliance_sweep.py
uv run python -m src.audit.gate --write
```

## Out of scope

- `src/core/objective_progress.py` and any other `src/core/` file (findings go to the director).
- PAX objective logic, `tests/test_objective_progress.py`, `docs/rules_tirules/`.

## Result

Changed files:

- `tests/test_objective_conditions.py` (new) - 14 test functions, 20 parametrized
  cases, one per untested objective on the official registry. Each asserts the exact
  `(progress, threshold, scoreable)` tuple one below the card text and at it
  (threshold read via `objective_progress.threshold`, planet/tech ids from the
  registry). Exclusions asserted: fighters do not count for `raise_fleet` /
  `command_armada`; a space dock is not a PDS for `eap`; split traits / wrong-trait
  planets do not count for `corner` / `unify_colonies` / `faa` / `mp` / `mrm`;
  unit upgrades have no color for `mlp`; a surplus in one color does not fill
  another for `diversify` / `master_science`; ordinary ships do not count for
  `engineer_marvel` (flagship and war sun both score); own space dock and
  infantry do not count for `csl`; 2 mechs on one planet count once for `mtm`;
  controlling Mecatol Rex alone (0 and 2 ships) does not score `ose`; a plain
  planet does not score `sai`. Module-level `OBJECTIVE_COVERS` maps each test
  function to its component keys. No evaluator disagreement was found - all 20
  conditions match the card text, so no `xfail` was needed and `src/core` was
  not touched.
- `src/audit/compliance_sweep.py` - `archetype_covers()` also reads
  `OBJECTIVE_COVERS` from `tests.test_objective_conditions` (same stale-name
  check); docstring updated. Nothing renamed.
- `tests/test_compliance_sweep.py` - the archetype-credit test now expects the
  explore keys (28) plus the 20 objective keys and equality with
  `archetype_covers()`; new
  `test_objective_condition_credited_objectives_are_not_untested` asserts the 20
  official keys and the 10 PAX keys are `archetype_tested` and `ok`. Two older
  tests that used `build_defenses` as the example of an untested objective were
  updated to the new reality (no untested rows remain in either set; every
  objective is test-named and none is `inline`).
- `docs/audit/GATE.md` - regenerated (`uv run python -m src.audit.gate --write`).
  Row B: official `broken 0, untested 0`, PAX `broken 0, untested 0` - GREEN.

### Anti-vacuity

Temporarily removed the `OBJECTIVE_COVERS` source line from
`archetype_covers()` in `src/audit/compliance_sweep.py` (edit tool only), ran the
new test:

```
uv run pytest -q tests/test_compliance_sweep.py::test_objective_condition_credited_objectives_are_not_untested
2 failed in 13.12s
tests\test_compliance_sweep.py:830: AssertionError
assert row.archetype_tested, key
E AssertionError: public_objectives:build_defenses  (severity='untested', archetype_tested=False)
```

Restored the line; the same test plus the archetype test pass (`4 passed`), and
the full QA below is green.

QA (all run in this session):

- `uv run pytest -q tests/test_objective_conditions.py tests/test_compliance_sweep.py tests/test_objective_progress.py tests/test_gate.py`
  -> `140 passed in 63.85s`
- `uv run ruff check tests/test_objective_conditions.py src/audit/compliance_sweep.py tests/test_compliance_sweep.py`
  -> `Ruff: No issues found`
- `uv run mypy tests/test_objective_conditions.py src/audit/compliance_sweep.py tests/test_compliance_sweep.py`
  -> `Success: no issues found in 3 source files` (after importing
  `MECATOL_PLANETS` / `is_legendary` from their defining modules)
- `uv run python -m src.audit.gate --write` -> `Wrote .../docs/audit/GATE.md`;
  row B GREEN, `broken 0, untested 0` for both sets.

Skipped: nothing in the ticket QA. Open questions: none. Note: parallel agents'
uncommitted files in the tree were left untouched.

### Attempt 2

Reviewer CHANGES_REQUESTED addressed:

- SHOULD_FIX (same-text guard): in `collect()` (`src/audit/compliance_sweep.py`),
  archetype credit now applies either outside PAX or when the component body is
  identical to the official one (`same_text_as_official`, the variable already
  computed for the T-0452 flow credit; the official set has no baseline, so its
  credit is unchanged). New test
  `test_pax_objective_with_different_text_is_not_archetype_tested` derives the
  differing set by comparing PAX vs official sweep bodies for the mapped
  objective keys, asserts it is exactly the ten Black Spectrum replacements
  (`command_armada`, `diversify`, `engineer_marvel`, `master_science`,
  `raise_fleet`, `fwm`, `gamf`, `mlp`, `mtm`, `sai` - e.g. PAX `fwm` "Have 3
  space docks in systems not adjacent to each other." vs official "Have 3 space
  docks on the game board."), and asserts none is `archetype_tested` in PAX.
  Anti-vacuity: the test was written and run BEFORE the guard - it failed with
  `AssertionError: ('public_objectives:command_armada', ...)` / `assert not True`
  on `archetype_tested` (tests/test_compliance_sweep.py:871); after the guard it
  passes.
- Measured counts after the guard: official `broken 0, untested 0`; PAX
  `broken 0, untested 0` - i.e. PAX untested did NOT rise for the ten. Reason,
  measured on the collected PAX sweep: all ten differing-text objectives carry
  their own PAX rulings credit (`rulings_tested=True`, severity `ok`), so
  removing the archetype credit changes only the credit channel, not the
  severity. `docs/audit/GATE.md` row B therefore stays GREEN
  (`broken 0, untested 0` in both sets) after regeneration. No PAX tests were
  written for the ten here (director tickets them); the guard only stops the
  official-text tests from claiming them.
- NITs: the dead loop in the old untested-rows test was dropped and the test
  renamed `test_no_row_is_untested` (asserts both sweeps have no untested row);
  the redundant `severity != UNTESTED` assert after `severity == OK` in
  `test_objective_condition_credited_objectives_are_not_untested` was removed;
  in `tests/test_objective_conditions.py` the parametrized ids now live in
  module tuples (`_STRUCTURE_OBJECTIVES`, `_FLEET_OBJECTIVES`,
  `_SAME_TRAIT_OBJECTIVES`, `_TECH_COLOR_OBJECTIVES`, `_TRAIT_OBJECTIVES`) used
  by both the `parametrize` decorators and the derived `OBJECTIVE_COVERS` keys,
  so removing a case removes its credit too.

QA re-run (this session):

- `uv run pytest -q tests/test_objective_conditions.py tests/test_compliance_sweep.py tests/test_objective_progress.py tests/test_gate.py`
  -> `141 passed in 51.43s`
- `uv run ruff check tests/test_objective_conditions.py src/audit/compliance_sweep.py tests/test_compliance_sweep.py`
  -> `Ruff: No issues found`
- `uv run mypy tests/test_objective_conditions.py src/audit/compliance_sweep.py tests/test_compliance_sweep.py`
  -> `Success: no issues found in 3 source files`
- `uv run python -m src.audit.gate --write` -> row B GREEN, broken 0 / untested 0
  in both sets (counts above).
