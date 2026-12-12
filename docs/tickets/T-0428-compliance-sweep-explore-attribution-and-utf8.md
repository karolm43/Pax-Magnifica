---
id: T-0428
title: Compliance sweep credits exploration archetype tests, and prints on a Windows console
status: done
owner: builder
scope: backend
created: 2026-12-12
---

## Goal

Release-gate row B ("card does what the text says") counts only real gaps. Today 34 official / 41 PAX
exploration cards stay "untested" although archetype tests exist (T-0359), and
`uv run python -m src.audit.compliance_sweep` crashes on a Windows console with `UnicodeEncodeError` (cp1250,
the `✅` glyph). After this ticket an explore card is "untested" only if no test exercises its archetype, and the
command prints on any console.

## Context

- Definition of untested: `src/audit/compliance_sweep.py:55` (no `@covers` flow and no `@ruling` test names the
  component; a ruling status does not count, `:29-30`). Gate row B: `src/audit/gate.py:118-156`.
- Follow-up recorded in `docs/tickets/QUEUE.md:273` (orchestrator 2026-12-12): "17 explores stay `untested` in
  row B although tests exist; tirules sections empty so no @ruling ids". Archetype tests:
  `tests/rulings_general/test_rulings_exploration.py`, `tests/test_exploration.py` (T-0358/T-0359 owned the
  attribution for explores/planets via `tests/rulings.py`).
- Current untested explores (official): biotic, cm1-3, cybernetic, ds, dw, ent, exp1-3, gamma, gw, kel1-2, lc1-2,
  ls, majent, minent, mo1-3, ms1-2, mw, propulsion, pw, rw, toe, vfs1-3, warfare (run the command below for PAX).
- Attribution must be explicit and checkable: an archetype test names the explore ids it covers (a decorator or
  a module-level mapping the sweep reads), never a fuzzy name match. Copies of one card (cm1/cm2/cm3) are covered
  by one test of the archetype.
- Encoding: same fix pattern as T-0287 (`sys.stdout.reconfigure(encoding="utf-8")` guarded for non-reconfigurable
  streams) at `compliance_sweep.py:1437-1443` (`main`).

## Steps

1. `tests/rulings_general/test_rulings_exploration.py` / `tests/test_exploration.py` - mark each archetype test
   with the explore ids it proves (use the existing `@covers`/`@ruling` mechanism the sweep already reads if it
   fits; otherwise one explicit mapping the sweep imports).
2. `src/audit/compliance_sweep.py` - read that attribution; stdout reconfigure in `main`.
3. `tests/test_compliance_sweep.py` (or the sweep's existing test file) - a covered archetype id is not untested;
   an explore with no archetype test still is; `main` runs with a cp1250 stdout.
4. Regenerate: `uv run python -m src.audit.compliance_sweep --write` and `uv run python -m src.audit.gate --write`.

## Done when

- Explore ids with an archetype test leave the Untested list in both content sets; the remaining ones are listed
  in `## Result` with the reason. Command prints on PowerShell without `PYTHONIOENCODING`.

## QA

```bash
uv run pytest -q tests/test_compliance_sweep.py tests/rulings_general/test_rulings_exploration.py tests/test_exploration.py tests/test_ruling_coverage.py
uv run python -m src.audit.compliance_sweep
uv run ruff check src/audit/compliance_sweep.py tests
uv run mypy src/audit/compliance_sweep.py
```

## Out of scope

- New explore behaviour, other categories (T-0429..T-0432).

## Result

Explicit attribution instead of a fuzzy match: each exploration test file now carries an
`ARCHETYPE_COVERS` mapping (test function name -> explore keys it proves, every catalog
copy of an archetype included). `collect()` credits a component through
`archetype_covers()` in addition to `@covers` / `@ruling`; rows carry a new
`archetype_tested` flag (rendered as "archetype test" in the Rulings column), and the
Untested section note documents the mapping. `main()` calls the guarded
`_reconfigure_stdout()` (T-0287 pattern) first, so the report prints on a cp1250 console.

Credited (28 ids, official and PAX - their texts/types are identical in both sets):
cm1-3, mo1-3, kel1-2, majent, minent, ms1-2, ds, mw, rw, pw, ls (T-0359 archetypes),
dw (empty-relic-deck ruling test), vfs1-3, exp1-3, biotic, cybernetic, warfare, gw
(specific tests in `tests/test_exploration.py`). The generic
`test_every_planet_card_can_be_resolved` loop is deliberately not credited: closing a
card proves resolvability, not its clauses.

Remaining untested explores - official (6): `ent`, `gamma`, `lc1`, `lc2`, `propulsion`,
`toe`. PAX (13): the same 6 plus `aw1`-`aw4` and `frln1`-`frln3`, whose PAX texts differ
from the official cards (verified in the catalog), so the official tests must not credit
them. Reasons: no test in the two scoped exploration files proves these cards - Entropic
Field is tested in `tests/test_frontier_cards.py`, Gamma Relay / Lost Crew in
`tests/test_technologies_actions.py`, Tomb of Emphidia in the Crown-of-Emphidia relic
tests, and Propulsion Research Facility only through the generic loop / facility
mechanics of the other colours. A follow-up can credit them by adding mapping entries
in those files.

Changed files: `src/audit/compliance_sweep.py`, `tests/test_compliance_sweep.py`,
`tests/test_exploration.py`, `tests/rulings_general/test_rulings_exploration.py`, this
ticket. No `docs/audit/**` report was regenerated into the tree (counts taken from
`collect()`; `--write` left to the orchestrator's commit).

### QA

- `uv run pytest -q tests/test_compliance_sweep.py tests/rulings_general/test_rulings_exploration.py tests/test_exploration.py tests/test_ruling_coverage.py`
  - first full run: **138 passed**.
  - final rerun after anti-vacuity restore: **137 passed, 1 failed** -
    `test_a_ruling_status_is_not_a_test` (expects `action_cards:counterstroke` untested).
    Cause is outside this ticket: the parallel T-0429 builder's uncommitted
    `@covers("action_cards:counterstroke")` in `tests/factions/test_flows_action_cards.py`
    now marks it tested (`ok`, `flow=True`; `technologies:x89` in the same test still
    `untested`). Not edited here (out of scope); the T-0429 owner/orchestrator updates
    that expectation. All T-0428 tests pass: `-k "archetype or explore_without or stdout"`
    plus both exploration files: **7 passed** (sweep selection) with the exploration
    suites green in the full run.
- `uv run python -m src.audit.compliance_sweep` (no `PYTHONIOENCODING`): exit 0, both
  reports printed (the `✅` guard lines included) - no `UnicodeEncodeError`.
- `uv run ruff check` on the 4 changed code files: clean.
- `uv run mypy` on the 4 changed code files: clean.
- Skipped: `compliance_sweep --write` / `gate --write` regeneration (per orchestrator
  instruction, regenerated `docs/audit/**` must not be left in the tree).

### Anti-vacuity

Production change temporarily disabled by editing only `src/audit/compliance_sweep.py`
(`archetype_tested = False`, stdout reconfigure guarded off), then restored by edit:

- `uv run pytest -q tests/test_compliance_sweep.py::test_archetype_credited_explores_are_not_untested tests/test_compliance_sweep.py::test_stdout_reconfigure_makes_a_cp1250_console_print_utf8`
  -> **3 failed**: `test_archetype_credited_explores_are_not_untested[official]` and
  `[pax-1.0]` (assertion `row.archetype_tested`), and the cp1250 test with
  `UnicodeEncodeError: 'charmap' codec can't encode character '\u2705'` - the exact
  ticket bug.
- After restoring both hunks: the same tests green (part of the 138-passed run above,
  and the 7-passed targeted rerun).

### Attempt 2

Reviewer CHANGES_REQUESTED rework (status stays `review`):

1. SHOULD_FIX cp1250 test: `test_stdout_reconfigure_makes_a_cp1250_console_print_utf8`
   called `_reconfigure_stdout()` directly, so deleting the call in `main` left the
   suite green. Replaced by `test_main_prints_utf8_on_a_cp1250_console`, which drives
   `sweep_module.main([])` with `StaticDataRegistry` / `run_guards` / `collect` /
   `render_markdown` patched out (report stubbed to `"\\u2705 pass"`) against a cp1250
   `sys.stdout`. Anti-vacuity: deleted the `_reconfigure_stdout()` call from `main`
   (edit only) -> test failed with `UnicodeEncodeError` at the `print(...)` in `main`
   (`compliance_sweep.py:1497` in the stubbed run); restored the call by edit -> green.
2. NIT duplicated expected set: `ARCHETYPE_EXPLORES` removed. The credited test now
   derives the set from both modules' `ARCHETYPE_COVERS` mappings
   (`_mapped_explore_keys()`), asserts `len == 28`, and asserts equality (not subset)
   with `sweep_module.archetype_covers()`.
3. NIT overstated clause coverage: added the missing branch asserts in
   `tests/test_exploration.py` instead of only rewording - Cybernetic and Warfare as
   the first facility (gain specialty, values unchanged, plain attachment token),
   and the remove-infantry branch for Volatile Fuel Source (token gained, infantry
   removed) and Expedition (planet readied, infantry removed); the mapping comment
   now names exactly those branches. (Dead World remains the empty-deck branch only,
   as its mapping comment already stated.)

QA (attempt 2): targeted new/changed tests 9 passed; full ticket QA suite
**137 passed, 1 failed** - the same ignored `test_a_ruling_status_is_not_a_test`
(counterstroke, parallel T-0429 file); `ruff check` clean; `mypy` clean on the 4
changed code files. Production code changed only by the temporary anti-vacuity
deletion/restore above (net diff vs attempt 1: none).
