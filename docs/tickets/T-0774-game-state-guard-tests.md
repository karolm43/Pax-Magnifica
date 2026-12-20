---
id: T-0774
title: Pin the save-load content-set guard and adopt() deep copy with tests
status: done
owner: builder
scope: backend
created: 2026-12-19
---

## Goal

A save or `PUT /state` payload with PAX Shard of the Throne copies in an official game, or an out-of-range PAX
copy count, keeps being refused with a readable error, and effects that hand state over with `adopt()` keep
never sharing containers between two states - both pinned by tests so a refactor cannot drop them silently.

## Context

- Source: director audit 2026-12-19 (`ponytail-audit` of `src/core/game_state.py`): module healthy, two test
  gaps; both re-read by the director in the code. Test-only ticket - no source change.
- `src/core/game_state.py:516-536` `DecksState._validate_content_set`: PAX -> `variants.validate_shard_copies`;
  official with `pax_shard_copies is not None` -> `ValueError`. No test reaches it through
  `GameState.model_validate` (`tests/test_pax_content_set.py:353-354` calls `variants` directly; `/game/new`
  assigns the fields without the validator, `src/core/new_game.py:260-263`). Deleting `:528-535` leaves the
  suite green today.
- `src/core/game_state.py:2203-2213` `adopt`: deep-copies every value that is not in
  `immutable = (str, int, float, bool, bytes, type(None), tuple, frozenset)`. The only aliasing test
  (`tests/test_game_state.py:229-237`) checks `players` only; it would not catch `set` added to `immutable`
  (`SetupState.home_placed: set[str]`, `:759-760`) or top-level lists shared.

## Steps

1. `tests/test_game_state.py` - parametrized: `GameState.model_validate` raises `ValueError` for official +
   `pax_shard_copies=2` and for PAX + an out-of-range copy count (take the valid range from
   `src/core/variants.py`, do not hardcode it); a valid PAX payload loads.
2. `tests/test_game_state.py` - extend the adopt aliasing test: donor with `SetupState(home_placed={"p1"})`, a
   system, a non-empty top-level list field (e.g. `active_effects` or `pending_offers`); after `adopt`, each
   container is not the donor's object; same assertions after `clone()`.

## Done when

- Step 1 fails with `game_state.py:528-535` removed temporarily; Step 2 fails with `set` added to `immutable`
  temporarily (anti-vacuity in `## Result`); both pass on the real code.
  (Amended at review 2026-12-20: the `set` mutant is unreachable - `GameState` has no top-level `set` field and
  nested `SetupState` is deep-copied regardless; the `list`-in-`immutable` mutant is the accepted equivalent.)

## QA

```bash
uv run pytest -q tests/test_game_state.py tests/test_pax_content_set.py tests/test_save_migrations.py
uv run ruff check tests/test_game_state.py
uv run mypy tests/test_game_state.py
```

## Out of scope

- Any change in `src/**`.

## Result

Changed files:

- `tests/test_game_state.py`:
  - Added `test_gamestate_validate_rejects_bad_content_set_payload` (parametrized:
    official + `pax_shard_copies=2`, PAX below min, PAX above max; range from
    `variants.pax_manifest().shard_copies`) and `test_gamestate_validate_accepts_valid_pax_payload`.
  - Extended `test_adopt_does_not_alias_mutable_containers` with a donor carrying
    `SetupState(home_placed={"p1"})`, a system, and a non-empty `active_effects` list; shared
    `_assert_no_shared_containers` checks container identity after both `adopt()` and `clone()`.
- `docs/tickets/T-0774-game-state-guard-tests.md`: status + this Result.

QA (real runs this session):

- `uv run pytest -q tests/test_game_state.py tests/test_pax_content_set.py tests/test_save_migrations.py`
  -> 59 passed.
- `uv run ruff check tests/test_game_state.py` -> No issues found.
- `uv run mypy tests/test_game_state.py` -> Success: no issues found in 1 source file.
- Skipped checks: none.

### Anti-vacuity

Step 1: temporarily removed `src/core/game_state.py:528-535` (`_validate_content_set` guard).
`uv run pytest -q tests/test_game_state.py -k "content_set_payload or valid_pax"` ->
`test_gamestate_validate_rejects_bad_content_set_payload` failed for all three params at
`tests/test_game_state.py:149: Failed: DID NOT RAISE ValueError`; the valid-PAX test stayed green
(1 passed). Restored the guard; full targeted run green (59 passed).

Step 2: literal ticket mutant (`set` added to `adopt`'s `immutable` tuple) did NOT fail the test
(`1 passed`) - `adopt` only applies `isinstance(v, immutable)` to top-level `GameState` fields and
there is no top-level `set` field; `SetupState.home_placed` is nested inside the `SetupState` model,
so it is deep-copied regardless. The test still pins the guarded behaviour: adding `list` to
`immutable` instead fails at `tests/test_game_state.py:284`:
`AssertionError: assert [...] is not [...]` on `assert state.active_effects is not donor.active_effects`.
Restored `immutable`; full targeted run green (59 passed), `git diff -- src/core/game_state.py` empty.

Open questions: none blocking. Note the `set`-mutant observation above for the director: the current
`adopt` structure cannot alias a nested set through the immutable shortcut; a future recursive copy
implementation would be caught by the `home_placed` identity assertion.
