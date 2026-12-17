---
id: T-0699
title: Game state JSON is byte-stable - set fields (SetupState home_placed / home_ready and any other) dump sorted
status: in-progress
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
