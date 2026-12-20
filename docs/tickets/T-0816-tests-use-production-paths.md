---
id: T-0816
title: Tests call the production path; drop core helpers that only tests use
status: done
owner: builder
scope: backend
created: 2026-12-20
---

## Goal

No behaviour change. Every test that today calls a core helper used by no production code is moved to the
function the game actually uses. A green test then means the real path works. The helpers go away.

## Context

- Source: ponytail audit 2026-12-20, finding 4. These names have no caller in `src/`; only tests call them:

  | Helper | Test callers |
  |---|---|
  | `src/core/planet_abilities.py:184` `play_planet_ability` (wraps `component_action.play_component_action` with `component_id(planet_id)`; the game uses `POST /tactical/component-action`, see `src/api/routers/planet_ability.py:3-5`) | `tests/test_legendary_planets.py:373,383` |
  | `src/core/capture.py:77` `total_held` | `tests/factions/test_cabal.py:287,317`, `tests/test_capture.py:236` |
  | `src/core/deals.py:102` `term_kinds` | `tests/rulings_general/test_rulings_deals.py:160,338` |
  | `src/core/fracture.py:457` `breakthrough_roll` | `tests/test_thunders_edge.py:18,213,224`, `tests/rulings_general/test_rulings_r_move_fracture.py:684` |
  | `src/core/galvanize.py:105` `set_count` | `tests/factions/test_bastion.py:118,173`, `tests/test_pax_leaders_b.py:1117` |
  | `src/core/offer_inputs.py:155` `active_inputs` | `tests/test_offer_inputs_structure.py:83,102,117,118` |
  | `src/core/planet_stats.py:237` `effective_planets` | `tests/test_exploration.py:22,352` |
  | `src/core/promissory_play.py:186` `action_blocker_for` | `tests/test_pax_gate_notes_relics_agendas.py:156,157` |
  | `src/core/relic_actions.py:79` `blocker_for` | `tests/test_pax_gate_notes_relics_agendas.py:209,210,434,435` |
  | `src/core/relics.py:89` `lost_effect_for` | `tests/test_pax_gate_notes_relics_agendas.py:221,222,413,414` |
  | `src/core/tile_swap.py:120` `is_purged` | `tests/rulings_general/test_rulings_relics.py:928` |

- Rule for each helper: find the production code that does the same job (grep the body's key call, e.g.
  `play_component_action`, the registry lookup the helper wraps). If the test can assert the same fact through
  the production function or a public state field, rewrite the assertion and delete the helper. If the helper
  holds logic that NO production path has (a test is then checking code the game never runs), do NOT delete
  it: leave it and record it in `## Result` as a question for the director.
- Do not weaken an assertion: each rewritten test must check the same fact as before.
- Depends on T-0815 (shares `fracture.py`, `galvanize.py`, `planet_stats.py`, `relic_actions.py`).
- Guards: `tests/test_ruling_coverage.py`, `tests/factions/test_flow_coverage.py` stay green (test names that carry
  `@covers` or ruling ids keep their names).

## Steps

1. Per helper in the table: locate the production equivalent, rewrite the listed test lines, delete the helper
   and any import that becomes unused.
2. `## Result`: one line per helper - deleted (with the production function the test now uses) or kept (why).

## Done when

- No helper in the table is left with test-only callers, except the ones kept with a reason in `## Result`.
- All touched tests pass. Anti-vacuity: for `play_planet_ability`, show the rewritten test fails when the
  production effect is broken (for example, raise inside the planet's registered effect).

## QA

```bash
uv run pytest -q tests/test_legendary_planets.py tests/factions/test_cabal.py tests/test_capture.py tests/rulings_general/test_rulings_deals.py tests/test_thunders_edge.py tests/rulings_general/test_rulings_r_move_fracture.py tests/factions/test_bastion.py tests/test_pax_leaders_b.py tests/test_offer_inputs_structure.py tests/test_exploration.py tests/test_pax_gate_notes_relics_agendas.py tests/rulings_general/test_rulings_relics.py tests/test_ruling_coverage.py tests/factions/test_flow_coverage.py
uv run ruff check src tests
uv run mypy src tests
```

## Out of scope

- Helpers with no callers at all (T-0815).
- Changing any production behaviour or signature that production code calls.

## Result

Grep check before each delete: `\b<name>\b` across `src`, `frontend`, `scripts`, `tests`
(no string-key / `getattr` hits, no allow-list entries) found only the definition plus the test
callers in the table. All 11 helpers deleted; 0 kept.

- `play_planet_ability` - deleted. `tests/test_legendary_planets.py` now calls the production path
  `component_action.play_component_action(state, "p1", planet_abilities.component_id("avernus"), params=...)`
  (what `POST /tactical/component-action` calls), checks `rows["avernus"]["implemented"]` from
  `playability`, and re-checks the exhausted refusal on a next-turn clone (the action-budget guard
  otherwise fires first on the same turn).
- `total_held` - deleted. Tests assert `capture.nombox(state, "p1") == {}` (the production web-data
  view; empty iff no captured units and no captured tokens).
- `term_kinds` - deleted. `test_rulings_deals.py:160` now dispatches `deals.validate` for
  `promissory`/`sleeper` and asserts the error is not `Unknown deal term` (registered in production
  `_apply_one`); `:338` asserts `"vote" not in deals._KINDS` (the registry production dispatch reads -
  no production path can observe a vote registration because `NON_BINDING` rejects it first; the
  module fixture already patches `deals._KINDS`).
- `breakthrough_roll` - deleted. Both tests call the production mutating `fracture.roll_for_fracture`
  (used by `expeditions.py`) on a clone instead of the wrapper.
- `set_count` - deleted. `test_bastion.py` `_galv` and the supply-exhaustion setup call production
  `galvanize.galvanize(...)` (supply-backed placement; counts stay <= 7 in every test).
  `test_pax_leaders_b.py` has no Bastion in the game (supply 0), so it sets the public
  `SystemState.galvanized_units` field directly (and dropped the now-unused `galvanize` import).
- `active_inputs` - deleted. `test_offer_inputs_structure.py` asserts the same active/dropped
  fields through production `validate_params` / `minimal_params`.
- `effective_planets` - deleted; test asserts `planet_stats.resources_of(state, registry, _PLAIN)
  == stats.resources`. Also deleted the `EffectivePlanets` dataclass that only this helper returned
  (and the then-unused `Mapping`/`PlanetDef` imports) - it had no other caller.
- `action_blocker_for` - deleted. Test uses `promissory_play.action_blockers_for` (non-empty for
  official, `== []` for pax).
- `blocker_for` - deleted. Tests use `relic_actions.blockers_for` (non-empty; `== [check]` /
  `== []` in the variant-registration test).
- `lost_effect_for` - deleted. Tests use `relics.lost_effects_for` (`official_effects[-1]` vs
  `pax_effects[-1]`; `== [lost]` / `== []` in the variant-registration test).
- `is_purged` - deleted. Test asserts the public state field `"103" in new_state.purged_systems`.

Changed files: the 11 `src/core/**` helper modules (`planet_abilities.py`, `capture.py`,
`deals.py`, `fracture.py`, `galvanize.py`, `offer_inputs.py`, `planet_stats.py`,
`promissory_play.py`, `relic_actions.py`, `relics.py`, `tile_swap.py`) + the 12 test files named
in the table.

### Anti-vacuity

`test_nucleus_is_an_action_that_places_units_in_a_war_sun_system` (now through
`component_action.play_component_action`): temporarily added
`raise RuntimeError("anti-vacuity: production effect broken")` to the registered `nucleus` effect
(`src/core/hooks/planets_legendary.py`), ran
`uv run pytest -q tests/test_legendary_planets.py -k nucleus` ->
`FAILED ... test_nucleus_is_an_action_that_places_units_in_a_war_sun_system`, failing at
`src/core/hooks/planets_legendary.py:857: RuntimeError: anti-vacuity: production effect broken`.
Removed the raise, re-ran the test + `tests/test_central_points.py` -> `6 passed`. Other rewrites
only move existing assertions onto production functions/public state fields with unchanged
behaviour, so there is no new behaviour to vacuously pass.

### QA

- Ticket pytest command -> `513 passed in 76.80s`.
- `uv run ruff check src tests` -> `All checks passed!`
- `uv run mypy src tests` -> `Success: no issues found in 883 source files`
- `uv run mypy src` -> `Success: no issues found in 424 source files`
- `uv run pytest -q -n auto --dist worksteal --ignore=tests/engine` -> `11770 passed, 112 skipped
  in 432.53s`
- Skipped: `tests/engine` (per ticket command), frontend QA (no frontend files touched).

Open questions: none.
