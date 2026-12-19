---
id: T-0742
title: Release gate counts the official content only; PAX becomes v1.1 information
status: done
owner: builder
scope: mixed
created: 2026-12-19
---

## Goal

The release scoreboard (`docs/audit/GATE.md`) decides v1 on the official game only (base, Prophecy of Kings, Codexes,
Thunder's Edge - everything in `assets/enabled_sources.json`). The PAX column stays visible as information for v1.1
but no longer turns a row red. Row D no longer asks for "a full PAX game"; it asks for at least one full official game
and one 3-4 player official game.

## Context

- User decision 2026-12-19 (Polish): "tak, zróbmy tylko oficjalne" - v1 ships the official content; PAX 1.1 follows
  as v1.1 and stays an optional DLC switch (off by default).
- `src/audit/gate.py`: per-set red today - row B `:153` (`any(... per_set.values())`), row C `:210`, row D
  `_fuzz_row` `:259-442` (`red=bool(offenders or coverage)` `:439`, coverage "no full PAX game on record" `:426-427`,
  target text `:419,:436`, set split `:306-313`, `:378-383`), rows E/F `_manual_row` `:460-495` (one value in both
  columns). Row A is one whole-tree count (`:109`) - keep it. Render `:515-545` (state per row).
- Content sets: `src/core/variants.py:55-57` (`OFFICIAL`, `PAX`).
- Tests: `tests/test_gate.py`.
- Docs that describe the gate: `AGENTS.md` "Commands" (the "Release gate" bullet says "official + PAX"),
  `docs/tickets/README.md` "Release gate", `docs/tickets/QUEUE.md` "Base is reached ..." line.

## Steps

1. `src/audit/gate.py` - a module constant `RELEASE_SETS = (variants.OFFICIAL,)` with a docstring citing the user
   decision; rows B, C, D compute `red` from the release sets only; PAX offenders are still listed below the table
   but prefixed `PAX (v1.1, informational):` and never make the row red; row D coverage asks for "a full official
   game" instead of "a full PAX game" and keeps "a 3-4 player game" (official); update both target texts.
2. `src/audit/gate.py` render - the table header becomes `| Row | Official (v1) | PAX (v1.1, info) | ...` and one
   intro line states that only the official column decides the state.
3. `tests/test_gate.py` - a PAX-only failure dump leaves row D green; an official dump makes it red; a PAX-only broken
   card leaves row B green; the coverage offender names "full official game"; the header text.
4. `AGENTS.md` (Release gate bullet), `docs/tickets/README.md` (Release gate section), `docs/tickets/QUEUE.md` ("Base
   is reached" line) - say official only for v1, PAX column informational (user decision 2026-12-19).
5. Run `uv run python -m src.audit.gate --write` and commit the regenerated `docs/audit/GATE.md`.

## Done when

- `docs/audit/GATE.md` shows rows B/C state from official only; row D red only for official offenders or missing
  official coverage.
- Tests of step 3 pass; `### Anti-vacuity`: set `RELEASE_SETS` to both sets and the PAX-only test fails.

## QA

```bash
uv run pytest -q tests/test_gate.py
uv run ruff check src/audit/gate.py tests/test_gate.py
uv run mypy src/audit/gate.py tests/test_gate.py
uv run python -m src.audit.gate --write
uv run pytest -q tests/test_tickets.py
```

## Out of scope

- Row E's source (T-0749) - this ticket only changes which column decides it.
- Removing or hiding PAX anywhere in the app (it stays an optional DLC; menu work is T-0743/T-0744).
- `assets/enabled_sources.json`, `src/core/sources.py`, any fuzz run.

## Result

Changed files:

- `src/audit/gate.py` - `RELEASE_SETS = (variants.OFFICIAL,)` (user decision 2026-12-19), rows B/C/D
  compute `red` from it; PAX offenders keep their informational prefix `PAX (v1.1, informational):`
  and never turn a row red; row D coverage asks for "a full official game" + official 3-4 player game
  and both target texts updated; render header `Official (v1)` / `PAX (v1.1, info)`, intro line that
  only the Official column decides state, and PAX informational offenders listed below the table even
  for green rows.
- `tests/test_gate.py` - PAX-only broken card stays row B green; PAX-only failure dump stays row D
  green; official dump turns row D red; coverage offender names "full official game"; header/intro text;
  green row lists PAX informational offenders; existing fixtures updated to official coverage/prefixes.
- `docs/audit/GATE.md` - regenerated with `uv run python -m src.audit.gate --write`.
- `AGENTS.md` (Release gate bullet), `docs/tickets/README.md` (Release gate section),
  `docs/tickets/QUEUE.md` (base line only) - official only decides v1; PAX column informational.

QA:

- `uv run pytest -q tests/test_gate.py` - 19 passed (166.08s).
- `uv run ruff check src/audit/gate.py tests/test_gate.py` - no issues.
- `uv run mypy src/audit/gate.py tests/test_gate.py` - no issues.
- `uv run python -m src.audit.gate --write` - wrote `docs/audit/GATE.md`. Row colours before:
  A GREEN, B GREEN, C GREEN, D RED, E RED, F not run. After: A RED, B GREEN, C GREEN, D RED, E RED,
  F not run. A turned RED because of the parallel T-0735 uncommitted `scripts/api_schema_fuzz.py:120
  cache` leak (whole-tree row A is unchanged by this ticket); D stayed RED from the existing official
  failure dumps plus missing official coverage; PAX offenders now appear as informational lines.
- `uv run pytest -q tests/test_tickets.py` - 6 passed (0.55s).

Skipped checks: none. Full backend suite not run (not in ticket QA); parallel tickets touch unrelated
files. Open questions: none.

### Anti-vacuity

Temporarily set `RELEASE_SETS` to `(variants.OFFICIAL, variants.PAX)` in `src/audit/gate.py`, then ran
`uv run pytest -q tests/test_gate.py -k "pax_only"`:

- `test_pax_only_failure_dump_keeps_row_d_green` - failed at `tests/test_gate.py:196`:
  `AssertionError: assert not True` (row D red from the PAX dump).
- `test_pax_only_broken_card_keeps_row_b_green` - failed at `tests/test_gate.py:345`:
  `AssertionError: assert not True` (row B red from the PAX broken card).

Restored `RELEASE_SETS = (variants.OFFICIAL,)` and reran the same command: `2 passed in 0.85s`.

### Attempt 2 — reviewer CHANGES_REQUESTED (2026-12-19)

Fixes:

- `tests/test_gate.py` - added `_card_window` helper and direct `_windows_row` tests:
  `test_row_c_official_slip_turns_red` (official slip -> `row.red`) and
  `test_pax_only_slip_keeps_row_c_green` (PAX-only slip -> green, informational offender).
- `tests/test_gate.py` - `test_row_b_offenders_carry_content_set_prefix` now also asserts
  `row.red` for the official-broken case.
- `docs/audit/GATE.md` - regenerated with `uv run python -m src.audit.gate --write`; row A is GREEN again
  (0, 0) after `bfa7e1b6`. Row colours: A GREEN, B GREEN, C GREEN, D RED, E RED, F not run.
- `docs/tickets/QUEUE.md` untouched in this attempt (orchestrator edits preserved).

QA:

- `uv run pytest -q tests/test_gate.py tests/test_tickets.py` - 27 passed (61.78s).
- `uv run ruff check src/audit/gate.py tests/test_gate.py` - no issues.
- `uv run mypy src/audit/gate.py tests/test_gate.py` - no issues.
- `uv run python -m src.audit.gate --write` - wrote `docs/audit/GATE.md`.

### Anti-vacuity — Attempt 2

Temporarily set `RELEASE_SETS` to `(variants.OFFICIAL, variants.PAX)`, then ran
`uv run pytest -q tests/test_gate.py -k "pax_only"`:

- `test_pax_only_failure_dump_keeps_row_d_green` - failed at `tests/test_gate.py:196`:
  `AssertionError: assert not True`.
- `test_pax_only_slip_keeps_row_c_green` - failed at `tests/test_gate.py:388`:
  `AssertionError: assert not True`.
- `test_pax_only_broken_card_keeps_row_b_green` - failed at `tests/test_gate.py:402`:
  `AssertionError: assert not True`.

Restored `RELEASE_SETS = (variants.OFFICIAL,)` and reran the same command: `3 passed in 0.38s`.
