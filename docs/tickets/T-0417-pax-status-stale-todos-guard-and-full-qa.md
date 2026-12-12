---
id: T-0417
title: PAX ruling status - no "todo" for a point a test already cites (guard + 2 stale entries) and full QA
status: open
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
