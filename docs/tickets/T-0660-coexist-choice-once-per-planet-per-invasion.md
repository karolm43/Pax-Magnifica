---
id: T-0660
title: A declined "choose to coexist" (Viper EX-23, Research Team) is asked once per planet per invasion
status: done
owner: builder
scope: mixed
created: 2026-12-16
---

## Goal

When the attacker commits ground forces to a planet holding the Firmament mech (Viper EX-23) or a Deepwrought
Research Team planet, the owner is asked once whether to coexist. If they decline ("Do not coexist"), later
commits to the same planet in the same invasion do not ask again: those forces fight. Accepting still works as
today (added units coexist, R_coexistence notes 4).

## Context

- User decision 2026-12-16 (director question, no ruling exists): "Raz na planetę na inwazję" - the choice is
  made once per planet per invasion; after a decline, further landings fight without a new prompt.
- Rulings: `docs/rules_tirules/F_firmament.md:75-77` (o-viper-ex23/1), `docs/rules_tirules/R_invasion.md:13-14,34`
  (Step 2 Commit Ground Forces is one step), `docs/rules_tirules/R_coexistence.md:16-17` (notes 3, 4).
  `docs/rules_pax/F_firmament.md:232-240` (PAX Viper, same template, `homebrewReplacesID` `firmament_mech`).
- Card text: `assets/data/units/te_units.json:306`, `assets/data/units/black_spectrum.json:406`.
- Engine today: every `commit_ground_forces` call (`src/core/invasion.py:316-406`, `last_commit` at `:379,396-397`,
  `UNITS_COMMITTED/AFTER` at `:402-405`) re-fires the offer; `team_planets`
  (`src/core/hooks/factions/deepwrought.py:254-272`, `already` skip at `:263-265`) only skips players already
  coexisting; the "fight" branch writes nothing (`src/core/hooks/factions/firmament.py:1314-1315`,
  `deepwrought.py:313-314`). Viper hook `firmament.py:1271-1321`, PAX re-registration `:1689-1699`.
- State: `InvasionState` `src/core/game_state.py:1166-1222` (`coexist_planets` at `:1205`).
- Stale docs found by `rulings` (fix in this ticket): `docs/rules/R40.md:18` (says "no prompt on committing" -
  true only for an already coexisting player) and `:26` (says no effect makes the controller coexist - Viper /
  Research Team do); `tests/rulings_status.json:222` marks `R_coexistence/notes/3` `na` although Viper and
  Research Team are "may choose to coexist" effects.
- Guards: `tests/test_ruling_coverage.py`, `tests/factions/test_flow_coverage.py`, `tests/test_activity.py` (only if a new
  visible event is added - none expected).

## Steps

1. `docs/rules/R40.md` - I7b: add the user decision (once per planet per invasion, a decline makes later commits
   fight; applies to every "when ground forces are committed ... you may choose to coexist" effect: Viper EX-23,
   Research Team) with source "user decision 2026-12-16"; fix the stale sentences at `:18` and `:26`.
2. `src/core/game_state.py` - `InvasionState` gets a list of declined `(planet, player)` pairs (default empty,
   save-compatible).
3. `src/core/hooks/factions/deepwrought.py` - `team_planets` skips a planet the player already declined in this
   invasion; the Research Team "do not coexist" branch records the decline.
4. `src/core/hooks/factions/firmament.py` - Viper "fight" branch (official and PAX) records the decline.
5. `tests/factions/test_firmament.py` - decline then a second commit to the same planet: no new offer, `advance`
   succeeds, ground combat happens on that planet. Same for the PAX mech in `tests/test_pax_capture.py`.
6. `tests/factions/test_deepwrought.py` - same case for Research Team.
7. `tests/factions/test_flows_firmament.py` - API flow: commit -> accept `{"choice": "fight"}` -> commit more ->
   `POST /tactical/invasion/next` is 200.
8. `tests/rulings_status.json` - `R_coexistence/notes/3`: replace the stale `na` with a test citation if a test
   pins "active player chooses first", otherwise an accurate status text.

## Done when

- Declining Viper EX-23 / Research Team once per planet: no repeat offer for that planet in the same invasion;
  the next invasion asks again.
- Accept path unchanged (existing tests green).
- `R40.md` I7b states the decision with its source; `test_ruling_coverage.py` green.
- `### Anti-vacuity`: the new decline-then-recommit test fails with the decline record removed.

## QA

```bash
uv run pytest -q tests/factions/test_firmament.py tests/factions/test_deepwrought.py tests/factions/test_flows_firmament.py tests/test_pax_capture.py tests/test_ruling_coverage.py tests/factions/test_flow_coverage.py tests/test_coexistence.py
uv run ruff check src/core/game_state.py src/core/hooks/factions/deepwrought.py src/core/hooks/factions/firmament.py tests/factions/test_firmament.py tests/factions/test_deepwrought.py tests/factions/test_flows_firmament.py tests/test_pax_capture.py
uv run mypy src/core/game_state.py src/core/hooks/factions/deepwrought.py src/core/hooks/factions/firmament.py
```

## Out of scope

- Frontend (the stuck landing UI is T-0661).
- The "When" vs `Moment.AFTER` registration of Viper (`firmament.py:1285`) - no `WHEN` hook on `UNITS_COMMITTED`
  exists; leave it.
- `src/core/invasion.py`, `src/core/reaction_pause.py` (T-0652 lane).

## Result

### Changed files

- `docs/rules/R40.md` — I7b documents the user decision 2026-12-16 (once per planet per invasion, decline
  makes later commits fight; Viper EX-23, Research Team) and fixes the stale "No prompt on committing"
  and "No effect in the engine makes the controller coexist yet" sentences.
- `src/core/game_state.py` — `InvasionState.coexist_declined: list[tuple[str, str]]` (default empty).
- `src/core/hooks/factions/deepwrought.py` — `record_decline`; `team_planets` skips a declined
  `(planet, player)`; Research Team "do not coexist" records the decline.
- `src/core/hooks/factions/firmament.py` — Viper "fight" branch (official + PAX) records the decline
  through `deepwrought.record_decline`.
- `tests/factions/test_firmament.py` — decline-once Viper test + round-trip/old-save test for the new field.
- `tests/factions/test_deepwrought.py` — decline-once Research Team test (attacker and defender).
- `tests/factions/test_flows_firmament.py` — API flow: commit -> `{"choice": "fight"}` -> commit more ->
  `POST /tactical/invasion/next` 200.
- `tests/test_pax_capture.py` — PAX Viper decline-once test.
- `tests/rulings_status.json` — `R_coexistence/notes/3` stale `na` replaced with accurate text (generic
  REACTION queue ordering; no single test pins active-player-first for coexist choices).

### QA

- `uv run pytest -q tests/factions/test_firmament.py tests/factions/test_deepwrought.py tests/factions/test_flows_firmament.py tests/test_pax_capture.py tests/test_ruling_coverage.py tests/factions/test_flow_coverage.py tests/test_coexistence.py` — 184 passed.
- Targeted anti-vacuity re-run of the 4 new decline tests — 4 passed.
- `uv run ruff check ...` (the 7 files in ## QA) — No issues found.
- `uv run mypy src/core/game_state.py src/core/hooks/factions/deepwrought.py src/core/hooks/factions/firmament.py` — No issues found.
- Skipped: full backend suite, frontend QA (out of scope).

### Anti-vacuity

Temporarily disabled the decline record in `deepwrought.record_decline` (condition changed to `if False`)
and ran:

`uv run pytest -q tests/factions/test_firmament.py::test_viper_decline_is_asked_once_per_planet_per_invasion tests/factions/test_deepwrought.py::test_research_team_decline_is_asked_once_per_planet_per_invasion tests/factions/test_flows_firmament.py::test_viper_declined_choice_is_not_asked_again tests/test_pax_capture.py::test_pax_viper_decline_is_asked_once_per_planet_per_invasion`

Result: 4 failed —

- `test_firmament.py:973` `AssertionError: assert ('jord', 'p1') in []`
- `test_deepwrought.py:224` `AssertionError: assert ('wellon', 'p1') in []`
- `test_flows_firmament.py:236` `AssertionError: assert not True` (Viper offer still present after decline)
- `test_pax_capture.py:1551` `AssertionError: assert ('jord', 'p1') in []`

Restored the condition and re-ran the same 4 tests: 4 passed.

Open questions: none.
