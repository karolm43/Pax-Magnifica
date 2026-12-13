---
id: T-0465
title: Unpayable-token secondary skip respects token waivers (Archon's Gift) and is classified in the literal guard
status: open
owner: builder
scope: backend
created: 2026-12-13
---

## Goal

T-0422 (`8d22c0ca`) skips the secondary prompt of a player who cannot pay the strategy token. Two tests have been
red since then (both already fail at `d0b941d5`):

- `tests/test_pax_unit_upgrades.py::test_pax_archon_secondary_without_token_stays_optional` - PAX Archon's Gift
  (ruling `C_technology/archon-s-gift/2`): while coexisting on the card owner's planet, a player with no strategy
  token may still resolve the secondary, and may pass. The skip treats the waived token as unpayable.
- `tests/test_pax_literal_guard.py::test_every_occurrence_is_classified_with_its_count` - the replaced-id read
  `src/core/strategic_action.py:_token_unpayable 'crisis'` (`:449`) is not classified in `_ALLOWED` (T-0107 guard).

Both must pass with the tests unchanged (only `_ALLOWED` gets its classification entry if the read is legitimate).

## Context

- `src/core/strategic_action.py:424` `_token_unpayable`, callers `:490`, `:533`; the Activity reason from T-0422.
- The waiver: grep `archon` in `src/core/hooks/technologies_pax.py` / `src/core/hooks/` for the hook that lets a
  token-less player resolve the secondary (`strategy pool` error message in `resolve_secondary`). The skip must
  ask the same central check that `resolve_secondary` uses for "can pay the token", not a second copy of it
  (RULES 43.1a central points; HOOK-CANDIDATE comment if an exception is needed).
- `docs/rules/R30.md` (unpayable secondaries skipped, T-0420) and the Archon's Gift ruling in
  `docs/rules_pax/C_technology.md`; the waiver wins where it applies.
- `'crisis'` read at `:449` (`window.context.get("agenda") == "crisis"`): decide whether it is a behaviour check
  that must be gated by content set / hook, or an id read of the class already allowed in `_ALLOWED`
  (`tests/test_pax_literal_guard.py`), and classify it with its count. Read the guard's docstring first.

## Steps

1. `src/core/strategic_action.py` - `_token_unpayable` asks the same "may resolve without a token" check that
   `resolve_secondary` applies (Archon's Gift coexistence), so a waived player is prompted, not skipped.
2. `'crisis'` read: gate it or add its `_ALLOWED` entry with the right class and count (`tests/test_pax_literal_guard.py`).
3. Keep T-0422's tests green (`tests/test_strategic_action*.py`, `tests/test_secondary_queue.py`, `tests/test_activity.py`).

## Done when

- Both red tests pass without edits to their bodies.
- T-0422's skip still applies to a player with no token and no waiver.
- `### Anti-vacuity`: the Archon test fails with step 1 reverted.

## QA

```bash
uv run pytest -q tests/test_pax_unit_upgrades.py tests/test_pax_literal_guard.py tests/test_strategic_action.py tests/test_secondary_queue.py tests/test_activity.py tests/test_strategy_diplomacy_politics_imperial.py
uv run ruff check src/core/strategic_action.py tests/test_pax_literal_guard.py
uv run mypy src/core/strategic_action.py tests/test_pax_literal_guard.py
```

## Out of scope

- Frontend, other strategy cards' rules, the T-0447 Imperial deferral in the same file (do not change it).
