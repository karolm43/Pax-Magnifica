---
id: T-0923
title: The server tells the lobby which default map and which centre tile a new game gets
status: done
owner: builder
scope: mixed
created: 2026-12-25
---

## Goal

The map preview in the lobby shows the map the game really starts with, the tile in the middle included, before anybody presses Start.

## Context

- Found in the review of T-0882. The new lobby draws the default map from a copy of `DEFAULT_MAP_STRING` in the frontend and always puts tile 18 in the middle. The engine takes `mecatol_system_id(registry)`
  (`src/core/map_string.py`): 112 when Thunder's Edge is active, 18 without it. Copies of static data are against `AGENTS.md`.
- `GET /engine/config` (`src/api/routers/game.py:320`, `EngineConfigInfo` in `src/api/schemas/setup.py:178`) already gives the setup its seats and bot levels. The frontend reads it with `useEngineConfig` in
  `frontend/src/api/useNewGame.ts:131-144`.
- `DEFAULT_MAP_STRING` is in `src/core/new_game.py:65`; `create_game` uses it for every number of players when no map is given.

## Steps

1. `src/api/schemas/setup.py`, `src/api/routers/game.py`: two more fields, the default map string and the system id of the centre tile, from the constant and from `mecatol_system_id(ctx.registry)`. No second copy anywhere.
2. `frontend/src/api/useNewGame.ts`: the type, both fields optional (an older server does not send them).
3. Test in the new file `+tests/test_engine_config.py`: the two values are what a game created without a map really has on its board, position `000` and the first ring included, with and without Thunder's Edge.

## Done when

- `/engine/config` answers with both fields, in the same spelling (snake case or alias) as its neighbours.
- The test compares with a really created game, not with the constant.
- `## Result` has `### Anti-vacuity`.

## QA

```bash
uv run pytest -q -n 4 tests/test_engine_config.py tests/test_map_string.py tests/test_player_colors.py tests/test_actor_guard.py
uv run ruff check src tests
uv run mypy src tests
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx vitest --run src/api src/domains/setup
```

## Out of scope

- The lobby itself: `frontend/src/domains/setup/room/knownMap.ts` is changed in T-0882.
- Other maps than the default one.

## Result

Fields added to `GET /engine/config` (`EngineConfigInfo`, snake case like its neighbours):

- `default_map_string` — from `core.new_game.DEFAULT_MAP_STRING`, no second copy.
- `center_system_id` — from `core.map_string.mecatol_system_id(ctx.registry)`.

Changed files:

- `src/api/schemas/setup.py` — `EngineConfigInfo` gains the two fields.
- `src/api/routers/game.py` — `get_engine_config` fills them from the core constant and
  `mecatol_system_id(ctx.registry)`.
- `frontend/src/api/useNewGame.ts` — `EngineConfigInfo` type gains both fields as optional.
- `tests/test_engine_config.py` (new) — creates a real game without a map, with and without
  Thunder's Edge (built from `config.load_enabled_sources()`, TE removed for the second case),
  and compares `/engine/config` with the created board: position `000` equals
  `center_system_id`, every non-home position from `default_map_string` (first ring `101`–`106`
  included) equals the board tile; the two cases' centre ids differ.

QA outcome:

- `uv run pytest -q -n 4 tests/test_engine_config.py tests/test_map_string.py tests/test_player_colors.py tests/test_actor_guard.py` — 405 passed.
- `uv run ruff check src tests` — All checks passed.
- `uv run mypy src tests` — Success: no issues found in 928 source files.
- `cd frontend && npx tsc --noEmit -p tsconfig.app.json` — exit 0, no output.
- `cd frontend && npx vitest --run src/api src/domains/setup` — 34 files, 380 tests passed.

Skipped checks: full pytest and Playwright (not in this ticket's `## QA`; night run).

### Anti-vacuity

- Reverted the route's two kwargs in `src/api/routers/game.py` (fields defaulted to `""`):
  both `test_engine_config_matches_a_created_game` cases failed on
  `tests/test_engine_config.py:44` `assert board["000"] == engine_config["center_system_id"]`
  (e.g. `AssertionError: assert '18' == ''`), and
  `test_center_tile_differs_with_and_without_thunders_edge` failed on `tests/test_engine_config.py:64`
  with `assert '' != ''`. Restored → green (3 passed).
- Reverted only `default_map_string` (kept `center_system_id`): both parametrized
  `test_engine_config_matches_a_created_game` cases failed with
  `ValueError: Empty map string.` (`src/core/map_string.py:89`) called from
  `parse_map_string` at `tests/test_engine_config.py:49`. Restored → green in the full QA run above.

### Attempt 2 - reviews

Rework after reviews:

- `tests/test_engine_config.py` — `test_engine_config_matches_a_created_game` now asserts full
  board equality both ways: `actual == expected` over every position except the centre, the map's
  home slots and the synthetic off-board corners (`core.new_game.OFF_BOARD_HEX`; locked Mallice
  sits at `tl`). `FIRST_RING` lines removed. `test_center_tile_differs_with_and_without_thunders_edge`
  now creates a game in each case and compares the created boards' `000` tiles (each equal to its
  server's `center_system_id`, and different from each other).
- `src/api/schemas/setup.py`, `frontend/src/api/useNewGame.ts` — the new comments are in English.

QA outcome (attempt 2):

- `uv run pytest -q -n 4 tests/test_engine_config.py` — 3 passed.
- `uv run ruff check src tests` — All checks passed.
- `uv run mypy src/api/schemas/setup.py src/api/routers/game.py tests/test_engine_config.py` — Success: no issues found in 3 source files.
- `cd frontend && npx tsc --noEmit -p tsconfig.app.json` — exit 0, no output.

Skipped checks: full pytest, Playwright, vitest (not in rework QA).

#### Anti-vacuity (attempt 2)

- Temporarily returned a map string cut after the first ring in `src/api/routers/game.py`
  (`" ".join(DEFAULT_MAP_STRING.split()[:6])`): both `test_engine_config_matches_a_created_game`
  cases failed on `tests/test_engine_config.py:63` `assert actual == expected`
  (`AssertionError: ... Left contains 30 more items: {'201': '64', ...}`). Restored → green (3 passed).

### Closing (orchestrator, 2026-12-25)

- Built by DeepSeek V4.1 Flash; reviews on Muse Ember: round 1 one APPROVE, one CHANGES_REQUESTED (a cut map string passed the test), round 2 APPROVE.
- QA: pytest 405 passed, ruff, mypy, tsc clean, vitest 380 passed. Full pytest runs before the merge into main. T-0882 uses the two fields.
