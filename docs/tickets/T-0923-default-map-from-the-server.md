---
id: T-0923
title: The server tells the lobby which default map and which centre tile a new game gets
status: open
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
