---
id: T-0699
title: Game state JSON is byte-stable - set fields (SetupState home_placed / home_ready and any other) dump sorted
status: done
owner: builder
scope: backend
created: 2026-12-17
---

## Goal

Saving a game during setup (players still choosing their home placement) and loading it back gives exactly the
same JSON. Today the order of players in `home_placed` / `home_ready` can flip on a round-trip, so the fuzz
invariant reports `JSON round-trip changes fields ['setup']` and the save is not deterministic.

## Context

- Bug under the freeze rule (Backlog 2026-12-17, engine suite item 1; first of the engine fixes - T-0257's night
  run depends on a clean fuzz).
- Failing check: `tests/engine/fuzz.py:1092-1097` (`model_dump(mode="json")` -> `model_validate` -> dump again,
  compare); surfaced by `tests/engine/test_fuzz_games.py:59`, `:127` (random seed 11, pax seed 1; seeds 2/125 and
  pax 2 only under xdist - depends on `PYTHONHASHSEED`).
- Confirmed cause (explore): `src/core/game_state.py:738-755` `SetupState` has `home_placed: set[str]` and
  `home_ready: set[str]` (`:752-753`; written in `src/core/game_setup.py:379,398,430,469,507,583-589`). Pydantic
  dumps a `set` in hash-iteration order; the rebuilt set can iterate differently. Repro:
  `home_placed ['p2','p5']` -> `['p5','p2']`.
- Not a lobby/draft or SaveManager bug; no data is lost, only order.
- Fix at the model: a `field_serializer` (or shared annotated type) that dumps sets sorted. Grep every `set[`
  field in `src/core/**` Pydantic models (`game_state.py` and the sub-states) and apply the same treatment so the
  next set does not reopen this; list them in `## Result`.

## Steps

1. `src/core/game_state.py` (and any other `src/core/` model with a `set[...]` field) - sets serialize sorted in
   JSON mode; in-memory type stays `set`.
2. `+tests/test_state_json_stable.py` - `SetupState(home_placed={"p2","p5"}, home_ready={"p5","p2"})` round-trips to identical JSON
   and the dumped lists are sorted; one parametrized case per other set field found.

## Done when

- The new test is green and fails on the old code (anti-vacuity: revert the serializer, see it red).
- `uv run pytest -q tests/engine/test_fuzz_games.py -k "11 or pax"` no longer reports the `setup` round-trip.

## QA

```bash
uv run pytest -q tests/test_state_json_stable.py tests/test_game_state.py tests/test_game_setup.py tests/test_save_resume.py tests/test_save_migrations.py
uv run pytest -q tests/engine/test_fuzz_games.py
uv run ruff check src/core tests/test_state_json_stable.py
uv run mypy src/core tests/test_state_json_stable.py
```

## Out of scope

- The other engine-suite failures (T-0700, T-0701); save file format or migrations; `tests/engine/fuzz.py`.

## Result

- Changed: `src/core/game_state.py` - `SetupState` gets a `@field_serializer("home_placed", "home_ready", when_used="json")`
  returning `sorted(value)`; in-memory and python-mode dumps stay `set`. New `tests/test_state_json_stable.py` (5 tests:
  parametrized sorted/round-trip per field, the ticket's `{"p2","p5"}` example, full `GameState.setup` fuzz-style
  round-trip, in-memory/python-mode stays `set`).
- Set fields treated (AST scan of every `BaseModel` in `src/core/**`, incl. annotations merely containing `set`):
  exactly two exist anywhere in core models - `SetupState.home_placed` (`game_state.py:752`) and
  `SetupState.home_ready` (`:753`). No other core Pydantic model has a `set[...]`/`frozenset[...]` field, nested or not.
- QA:
  - `uv run pytest -q tests/test_state_json_stable.py tests/test_game_state.py tests/test_game_setup.py tests/test_save_resume.py tests/test_save_migrations.py` -> `59 passed`.
  - `uv run pytest -q tests/engine/test_fuzz_games.py` -> exit 1: seeds 1, 2 passed, seed 11 hit a pytest-timeout hang
    (stack in `event_store._load` / web-data file read - the T-0700 class of failure, unrelated). No
    `JSON round-trip changes fields ['setup']` (no `round-trip`/`setup` failure text) anywhere in the output.
  - Targeted: `test_pax_bots_game_survives[1]` -> `1 passed in 114.66s` (pax seed 1 was one of the original reporters);
    `test_random_bots_game_survives[11]` alone -> exit 1, pytest-timeout hang, output contains no `round-trip` failure.
  - `uv run ruff check src/core tests/test_state_json_stable.py` -> `All checks passed!`
  - `uv run mypy src/core tests/test_state_json_stable.py` -> `Success: no issues found in 288 source files`.
- Skipped: none of the ticket QA commands. The full fuzz file does not go green (seed-11 timeout) - that is T-0700's,
  per the ticket split; the `setup` round-trip itself no longer appears.
- Open questions: none.

### Anti-vacuity

- Temporarily changed the serializer body `return sorted(value)` -> `return list(value)` in `src/core/game_state.py`
  (edit tool only; restored afterwards): `uv run pytest -q tests/test_state_json_stable.py` -> `3 failed, 2 passed`,
  failing assertions e.g. `tests/test_state_json_stable.py:23: assert dumped[field] == sorted(_VALUES)` with
  `AssertionError: assert ['p5', 'p7', ...] == ['p1', 'p11', ...]` and `:46` same for `dumped["setup"]["home_placed"]`.
- Restored `sorted(value)`: same command -> `5 passed`.


### Orchestrator note

Reviewer (DeepSeek) APPROVE. Correction: the fuzz seed-11 timeout is not a T-0700 item. The game makes steady progress past setup (174 steps in 180 s) and exceeds the 300 s pytest timeout under the per-step round-trip + web-data probes; the old setup round-trip failure aborted it early and masked this. Handed to T-0700.
