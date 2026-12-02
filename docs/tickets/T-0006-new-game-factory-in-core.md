---
id: T-0006
title: Build a new game in core so it can start without the HTTP server
status: done
owner: builder
scope: backend
created: 2026-12-02
---

## Goal

A complete, ready-to-play game (map with home tiles, seated players, fleets, decks, speaker,
setup stage) can be created by a pure `core/` function from a seed. The server's "New game"
keeps working exactly as today; the bot arena (T-0010) uses the same function, so bots train on
the very same games people play.

## Context

- Today the assembly lives in the route `src/api/routers/game.py::post_new_game` (lines ~595-739)
  with the helpers above it: `_reject_unknown_tiles`, `_default_factions_from_seats`,
  `_OFF_BOARD_HEX`, `_place_tile_on_slot`, `_place_off_board_home`, `_place_locked_mallice`,
  `_setup_home_tiles`, `_available_colors`, `_canonicalize_colors`, `_validate_home_position`,
  `_apply_resolved_player`. `AUTO_SLOT_ORDER` and `DEFAULT_MAP_STRING` live in
  `src/api/serializers.py`.
- `core/` must not import `api/`. The seat data shape in core is the protocol
  `core/setup_service.PlayerSetupInput`.
- `/setup/player` (`post_setup_player`) shares the helpers - it must keep working.
- A parallel session has uncommitted work in other `src/api` files (`app.py`, `context.py`,
  `actor.py`, `seats.py`, `lobby_draft.py`, `routers/network.py`, `__main__.py`). Do not touch them.
- Registry variants: `ctx.registry_for(variant_ids)` (`src/api/context.py:124`) builds the
  overlaid registry. The route resolves the registry and passes it in; core receives a ready
  registry.

## Steps

1. `src/core/new_game.py` (new) -
   - move `AUTO_SLOT_ORDER`, `DEFAULT_MAP_STRING` and the helpers listed above here (plain names
     without a leading underscore where the router still needs them). Errors become `ValueError`
     with the SAME message text as today's `HTTPException(422)` details.
   - `@dataclass(frozen=True) class NewGameOptions`: `players` (sequence of `PlayerSetupInput`),
     `map_string: str | None`, `random_map: bool`, `include_center: bool`, `variant_ids`,
     `agenda_variant`, `chess_clock` (two plain numbers or `None`), `board_edge_ring`,
     `reaction_window_seconds`, `quick_reaction_windows`, `reaction_bluff_seconds`.
   - `def create_game(registry, options, rng: random.Random) -> tuple[GameState, HexGrid]`. It
     performs everything `post_new_game` does between the variant resolution and
     `ctx.start_new_save`, in the same order and drawing from `rng` in the same order, so an
     existing seed still gives the identical game. It calls `rules_hooks.bind_registry(registry)`.
   - It must not mutate the caller's player objects; copy them first.
2. `src/api/serializers.py` - re-export the two moved constants from core (other modules and tests
   import them from here).
3. `src/api/routers/game.py` - `post_new_game` becomes thin: resolve variants, build options, call
   `create_game`, map `ValueError` to 422, `ctx.start_new_save`, broadcast. `post_setup_player`
   uses the moved helpers.
4. `tests/test_new_game_factory.py` (new):
   - same seed + options through `POST /game/new` and through `create_game` give equal
     `GameState.model_dump(mode="json")` and equal `grid.to_placements()`; run it for 3 and 6
     players, with `random_map` on, and with Ghost or Crimson in the line-up (off-board home);
   - same seed twice = same game, a different seed = a different game;
   - unknown tile, duplicate faction, taken home position raise `ValueError`;
   - input player objects are unchanged after the call.

## Done when

- `create_game` produces the same game as the endpoint for the same seed (the tests above).
- Existing new-game, setup and fuzz-driver tests pass without edits.
- `src/core/new_game.py` imports nothing from `src/api`.

## QA

```bash
uv run pytest -q -n 4 tests/test_new_game_factory.py tests/engine/test_passive_games.py tests/engine/test_layer_guard.py
uv run pytest -q -n 4 tests -k "new_game or setup or home_position or random_map or map_string" --ignore=tests/engine
uv run ruff check src/core/new_game.py src/api/routers/game.py src/api/serializers.py tests/test_new_game_factory.py
uv run mypy src/core/new_game.py src/api/routers/game.py src/api/serializers.py tests/test_new_game_factory.py
```

## Out of scope

- Any rule or setup behaviour change, renamed request fields, changed messages.
- `src/engine/**`, frontend, the dirty `src/api` files named above.

## Result

Changed files:

- `src/core/new_game.py` (new) — `NewGameOptions`, `create_game(registry, options, rng)`, plus
  the moved setup helpers/constants (`AUTO_SLOT_ORDER`, `DEFAULT_MAP_STRING`, `OFF_BOARD_HEX`,
  `reject_unknown_tiles`, `default_factions_from_seats`, `place_tile_on_slot`,
  `place_off_board_home`, `place_locked_mallice`, `setup_home_tiles`, `available_colors`,
  `canonicalize_colors`, `validate_home_position`, `apply_resolved_player`). Errors are
  `ValueError` with the old 422 texts; nothing in the module imports `src.api` (checked with an
  AST scan). Input players are copied before auto faction/colour assignment.
- `src/api/routers/game.py` — `post_new_game` is now thin (variant resolution, seed, options,
  `create_game`, 422 mapping, `start_new_save`, broadcast); `post_setup_player` and
  `post_load_map` use the moved helpers. Kept a `_OFF_BOARD_HEX` alias because three existing
  tests import that private name from the router (no test edits).
- `src/api/serializers.py` — re-exports `AUTO_SLOT_ORDER` and `DEFAULT_MAP_STRING` from core
  (`__all__`), constants themselves moved out.
- `tests/test_new_game_factory.py` (new) — route-vs-factory parity (3p Ghost, 6p random map,
  6p Crimson), same/different seed, unknown tile, duplicate faction, taken and missing home
  position, input players unchanged.

One deliberate detail: `create_game` records the deterministic starting speaker in
`chronicle.speakers` (the server's commit runs `step_settle` → `chronicle_log.record_step`).
Without it `model_dump(mode="json")` differs from `POST /game/new`; the call is idempotent for
the route's later commit.

QA (real output):

- `uv run pytest -q -n 4 tests/test_new_game_factory.py tests/engine/test_passive_games.py tests/engine/test_layer_guard.py` → `18 passed in 209.70s`.
- `uv run pytest -q -n 4 tests -k "new_game or setup or home_position or random_map or map_string" --ignore=tests/engine` → `108 passed in 12.33s`.
- `uv run ruff check src/core/new_game.py src/api/routers/game.py src/api/serializers.py tests/test_new_game_factory.py` → `All checks passed!`.
- `uv run mypy src/core/new_game.py src/api/routers/game.py src/api/serializers.py tests/test_new_game_factory.py` → `Success: no issues found in 4 source files`.

Extra checks (not in QA): `tests/engine/test_fuzz_games.py` → 10 passed; `test_chronicle.py`,
`test_chronicle_feats.py`, `test_variants.py`, `test_game_clock.py`, `test_http_audit.py`,
`test_api.py` → 135 passed; `tests/test_tickets.py` → 3 passed.

Skipped checks: none.

Open questions: none.

