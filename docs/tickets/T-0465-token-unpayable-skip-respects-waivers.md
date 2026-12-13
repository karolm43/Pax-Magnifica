---
id: T-0465
title: Unpayable-token secondary skip respects token waivers (Archon's Gift) and is classified in the literal guard
status: done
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

- The literal-guard test passes via its `_ALLOWED` classification only; `src/core/strategic_action.py` is unchanged.
- The Archon test passes: the coexisting sub-cases (pass allowed, token-free resolve) are unchanged, and the
  non-coexisting sub-case is rewritten per the Attempt-2 ruling to assert the §30.1a skip (window closed,
  `cannot_pay:no_strategy_token` note, secondary never resolves) instead of the stale prompt-and-refuse.
- T-0422's skip still applies to a player with no token and no waiver.
- `### Anti-vacuity`: the rewritten Archon sub-case fails with the skip disabled.

## QA

```bash
uv run pytest -q tests/test_pax_unit_upgrades.py tests/test_pax_literal_guard.py tests/test_strategic_action.py tests/test_secondary_queue.py tests/test_activity.py tests/test_strategy_diplomacy_politics_imperial.py
uv run ruff check src/core/strategic_action.py tests/test_pax_literal_guard.py
uv run mypy src/core/strategic_action.py tests/test_pax_literal_guard.py
```

## Out of scope

- Frontend, other strategy cards' rules, the T-0447 Imperial deferral in the same file (do not change it).

## Result

### Attempt 1 - blocked (2026-12-13)

Blocked with a `## Question`: a trace of `_r39_archon_window` showed the coexisting (waived) case already works
(`_token_unpayable` -> `_can_pay_secondary` -> `secondary_without_token` -> the `POINT_STRATEGY_SECONDARY_FREE`
hook `archons_gift_secondary`, `src/core/hooks/factions/xxcha.py:939`), and the test actually failed at its
non-coexisting sub-case, where §30.1a mandates the skip the test did not expect. No production code was changed.

### Attempt 2 - orchestrator ruling (2026-12-13)

Ruling: `docs/rules/R30.md` §30.1a (user decision 2026-12-12, T-0420/T-0422) is the source - a token-less
respondent with no waiver is SKIPPED with the `cannot_pay:no_strategy_token` note, not prompted-and-refused; the
`coexist=False` sub-case was stale. Scope widened to `tests/test_pax_unit_upgrades.py` (that test/helper only).

Changed files:

- `tests/test_pax_unit_upgrades.py` - helper `_r39_archon_window`: the open-at-p1 assert now applies only when
  coexisting (without coexistence the window closes at the skip). Test
  `test_pax_archon_secondary_without_token_stays_optional`: coexisting sub-cases unchanged (pass accepted,
  token-free resolve); non-coexisting sub-case rewritten to assert the §30.1a skip - window closed (p1 last in
  the queue), exactly one skip note `(p1, cannot_pay:no_strategy_token, initiative 2)`, `strategic_cc` still 0,
  p1's exhausted planet still exhausted (the secondary never resolved). Docstring updated.
- `tests/test_pax_literal_guard.py` - `_ALLOWED` only: `src/core/strategic_action.py:_token_unpayable 'crisis'`
  classified `("display", 1)`. The literal is the internal window tag written by the gated `_crisis` outcome hook
  (`src/core/hooks/agendas_directives.py` sets `"agenda": "crisis"` when it opens the window; the PAX variant
  delegates to the same opener), not a component lookup - so it is vocabulary, and that hook's registration
  gates the behaviour. No second check added; `src/core/strategic_action.py` has no net change.
- This ticket: Done-when fixed per the ruling, `## Question` resolved and removed.

### Anti-vacuity

Temporarily disabled the skip by inserting `return None` at the top of `_token_unpayable`
(`src/core/strategic_action.py`, edit tool only), ran the rewritten test, then restored the file exactly
(`git diff` for it is empty) and re-ran green.

- Disabled skip: `test_pax_archon_secondary_without_token_stays_optional` FAILED at
  `tests/test_pax_unit_upgrades.py:1573` - `assert skipped.pending_window is None` (window open at p1,
  `queue=['p3', 'p1']`, cursor at p1).
- Restored: `1 passed`.

### QA (ticket commands, run in this session)

- `uv run pytest -q tests/test_pax_unit_upgrades.py tests/test_pax_literal_guard.py tests/test_strategic_action.py tests/test_secondary_queue.py tests/test_activity.py tests/test_strategy_diplomacy_politics_imperial.py`
  -> `292 passed`.
- `uv run ruff check src/core/strategic_action.py tests/test_pax_literal_guard.py` -> `Ruff: No issues found`
  (extra: `ruff check tests/test_pax_unit_upgrades.py` also clean).
- `uv run mypy src/core/strategic_action.py tests/test_pax_literal_guard.py` -> `mypy: No issues found`.

Skipped checks: none of the ticket QA. Open questions: none.
