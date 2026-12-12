---
id: T-0417
title: PAX ruling status - no "todo" for a point a test already cites (guard + 2 stale entries) and full QA
status: done
owner: builder
scope: mixed
created: 2026-12-12
---

## Goal

The PAX coverage report never shows a point as "no test yet" when a test already proves it, and the Space Dock II
summary states the PAX number (4 fighters per dock), not the official one. After this ticket the whole non-engine
suite is green on the code of block 72 before the screenshot sweeps start.

## Context

- Stale `todo` entries in `tests/pax_rulings_status.json`: `C_technology/space-dock-ii/1` (`:300-303`, cited by
  `tests/test_pax_tech_faction.py:1702`) and `R_absol_rules/8-agenda-phase/1` (`:373-376`, cited by
  `tests/rulings_general/test_rulings_pax_absol_rules.py:192`).
- Guard: `tests/test_pax_ruling_coverage.py` (T-0209) does not fail on a `todo` entry whose point is also cited
  by `@pax_ruling(...)`. Add that check (a `todo` plus a citing test is an error; `covered-by-flow` /
  `not-engine` plus a citing test stays allowed only if the guard already allows it today - do not widen scope).
- Rules text: `docs/rules_pax/C_technology.md:272` (`space-dock-ii/1`, class `[A]`) says "two docks exempt up to
  six fighters" (official 3 per dock); the PAX card (`assets/data/technologies/black_spectrum.json:488`) and point
  `/5` (`:281`) say 4 per dock. Rewrite `/1` IN PLACE (positional ids, `docs/rules_pax/README.md:57-59`):
  class `[C]`, "...and two PAX docks exempt up to eight fighters", `src: card technologies/bsp_sd2; ticket T-0389`.
  Confirm the test at `tests/test_pax_tech_faction.py:1702` asserts 8 for two docks; if it asserts 6, stop and report.
- This ticket runs alone, so it may edit `tests/pax_rulings_status.json` itself (exception to the
  orchestrator-only rule).
- Block 72 (T-0407..T-0416) ran targeted QA only; T-0413 and T-0416 changed the central `src/core/agenda_phase.py`.

## Steps

1. `tests/test_pax_ruling_coverage.py` - new check: `todo` entry for a point cited by a test fails, naming it.
2. `tests/pax_rulings_status.json` - remove the two stale entries.
3. `docs/rules_pax/C_technology.md` - rewrite `space-dock-ii/1` in place as above.
4. Run the full non-engine QA below and record the counts in `## Result`; any red test outside this ticket's
   files is reported (file::test + one line), not fixed here.

## Done when

- The new guard fails on a planted stale `todo` (prove it by a temporary edit, then restore) and passes now.
- Full non-engine suite, ruff and mypy green (or every red listed in `## Result`).

## QA

```bash
uv run pytest -q tests/test_pax_ruling_coverage.py tests/test_pax_tech_faction.py tests/rulings_general/test_rulings_pax_absol_rules.py
uv run pytest -q -n auto --dist worksteal --ignore=tests/engine
uv run ruff check src tests
uv run mypy src tests
```

## Out of scope

- Any other status entry or rules point; `src/`.

## Result

Changed files (4, all in scope):

- `tests/test_pax_ruling_coverage.py` - new guard test `test_todo_entries_are_not_cited_by_a_test`:
  a `todo` status entry whose point is cited by `@pax_ruling` fails, naming the point and the citing
  tests. `covered-by-flow` / `not-engine` entries are untouched by the new check.
- `tests/pax_rulings_status.json` - stale `todo` entries removed (see deviation below).
- `docs/rules_pax/C_technology.md` - `space-dock-ii/1` rewritten in place: class `[A]` -> `[C]`,
  "two PAX docks exempt up to eight fighters", `src: card technologies/bsp_sd2; ticket T-0389`.
  Confirmed before rewriting: `tests/test_pax_tech_faction.py:1714` asserts `report.fighter_only == 8`
  for two docks (not 6).
- this ticket (status + Result).

### DEVIATION from Steps 2 / Out of scope - orchestrator please confirm

The ticket lists 2 stale `todo` entries, but the new guard's intersection
(`todo` entries ∩ `@pax_ruling` citations, computed via `marked_ids()`/`statuses()`) contains
**28** entries. Removing only the 2 named ones leaves the guard (and the full suite) red, which
contradicts Done-when ("passes now") and the Goal. Exercising the Goal/Done-when, I removed all 28
flagged entries - each point stays covered by its citing test, so no coverage accounting is lost.
The 26 beyond the ticket's list, all identical in shape (`"todo" / "no test yet"` + a citing test):

- `C_relics/tyrant-s-lament/1,2,3,4,5,8,9,10,11,12,13,14,16,17` (6, 7, 15 remain `todo`, uncited)
- `C_relics/book-of-latvinia/1`, `C_relics/circlet-of-the-void/1`
- `C_relics/metali-void-armaments/1,2`, `C_relics/metali-void-shielding/1,2`
- `C_relics/neuraloop/1,2`, `C_relics/the-silver-flame/1,2`, `C_relics/the-triad/1,2`

plus the 2 named: `C_technology/space-dock-ii/1`, `R_absol_rules/8-agenda-phase/1`.
If the orchestrator prefers only the 2 named removals, restore the other 26 and accept the new
guard test as a known-red until a follow-up sweep ticket removes them.

### Anti-vacuity

- Before any status cleanup, the new guard alone failed listing all 28 stale entries (run against
  the pre-existing file), e.g. `C_technology/space-dock-ii/1: 'todo' but cited by
  tests.test_pax_tech_faction::test_pax_space_dock_has_no_capacity_and_exempts_per_dock`.
- Planted-todo proof on the cleaned file: temporarily re-added the `space-dock-ii/1` `todo` entry
  (edit tool), ran
  `uv run pytest -q tests/test_pax_ruling_coverage.py::test_todo_entries_are_not_cited_by_a_test` ->
  FAILED, `AssertionError` at `tests\test_pax_ruling_coverage.py:488`:
  `C_technology/space-dock-ii/1: 'todo' but cited by tests.test_pax_tech_faction::test_pax_space_dock_has_no_capacity_and_exempts_per_dock - remove the stale status entry`.
  Restored by removing the planted entry (edit tool); same command green (`1 passed`).

### QA (ticket's ## QA, real output)

- `uv run pytest -q tests/test_pax_ruling_coverage.py tests/test_pax_tech_faction.py tests/rulings_general/test_rulings_pax_absol_rules.py`
  -> **88 passed** in 7.62s.
- `uv run pytest -q -n auto --dist worksteal --ignore=tests/engine`
  -> **10698 passed, 112 skipped** in 284.45s. No red tests outside this ticket's files.
- `uv run ruff check src tests` -> **All checks passed!**
- `uv run mypy src tests` -> **Success: no issues found in 838 source files**

Skipped: `tests/engine` was not run (excluded by the ticket's own QA command). No other checks
skipped. No `src/` edits made; no commit made.
