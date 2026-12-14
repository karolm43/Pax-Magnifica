---
id: T-0503
title: Condition tests for the 20 untested objectives + sweep credit for them
status: open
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
