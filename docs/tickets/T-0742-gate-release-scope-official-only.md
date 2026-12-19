---
id: T-0742
title: Release gate counts the official content only; PAX becomes v1.1 information
status: open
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
