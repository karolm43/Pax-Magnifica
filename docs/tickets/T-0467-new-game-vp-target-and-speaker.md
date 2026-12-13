---
id: T-0467
title: New game accepts a VP target (10/12/14) and an optional first speaker
status: done
owner: builder
scope: backend
created: 2026-12-13
---

## Goal

The host can start a game to 10, 12 or 14 victory points and can either leave the first speaker random
(the official rule) or name the seat that starts with the speaker token. The game ends at the chosen target,
and the scoreboard shows it.

## Context

- Rules: `docs/rules/R41.md` (VP target, 12 = house option) and `docs/rules/R24.md` (random speaker;
  a host-fixed seat is a house option), both updated by T-0466.
- `src/api/schemas/setup.py:208-240` `NewGameRequest`: no VP or speaker field today.
- `src/core/game_state.py:2090` `vps_to_win: int = 10`. Read at `src/core/game_end.py:21-23` and
  `src/core/objectives.py:442`. Exposed as `vpsToWin` at `src/api/web_data.py:304`. Nothing sets it in setup
  (only `src/arena/match.py:375`).
- `src/core/new_game.py:274-276` `set_speaker(new_state, draw_speaker(new_state.seating_order, rng))`.
  The draw is `src/core/strategy_phase.py:631-637`.
- `POST /game/new` is HostOnly (`src/api/routers/game.py:420-423`). No new route, so the actor guard
  (`tests/test_actor_guard.py`) is unaffected.
- Existing tests: `tests/test_new_game_factory.py`, `tests/test_game_setup.py`.

## Steps

1. `src/api/schemas/setup.py` — add `vps_to_win: Literal[10, 12, 14] = 10` and
   `speaker_index: int | None = None` (index into `players`; `None` = random) to `NewGameRequest`.
   Reject an out-of-range index with a validation error (422).
2. `src/core/new_game.py` — pass both through. Set `state.vps_to_win`. When `speaker_index` is given, set
   the speaker to that player's id instead of `draw_speaker(...)`. Keep the RNG draw order unchanged when
   it is `None`, so seeded games stay reproducible.
3. The router or the factory that builds the core call from `NewGameRequest` (follow `map_string` from
   `src/api/routers/game.py:420`) — forward the two fields.
4. `tests/test_new_game_factory.py` — cases: default is 10 and random; 12 sets `vps_to_win == 12`;
   `speaker_index=2` puts the speaker on the third player; an index of `len(players)` returns 422 via the API.
5. `tests/test_game_setup.py` or `tests/test_web_data.py` — `vpsToWin` in web-data equals 14 for a
   14-VP game.

## Done when

- `POST /game/new` with `vps_to_win: 12` ends the game when a player reaches 12, not 10.
- `speaker_index` fixes the first speaker. Omitting it keeps the seeded random draw.
- An invalid VP value or index → 422.

## QA

```bash
uv run pytest -q tests/test_new_game_factory.py tests/test_game_setup.py tests/test_web_data.py
uv run ruff check src/api/schemas/setup.py src/core/new_game.py src/api/routers/game.py
uv run mypy src/api/schemas/setup.py src/core/new_game.py src/api/routers/game.py
```

## Out of scope

- Frontend (T-0473).
- Undo policy (T-0468) and chess clock fields (already in the request).
- `src/arena/**`.

## Result

Changed files:

- `src/api/schemas/setup.py` — `NewGameRequest.vps_to_win: Literal[10, 12, 14] = 10` and
  `speaker_index: int | None = None` (index into `players`, None = random); a `model_validator`
  rejects an out-of-range index (422).
- `src/core/new_game.py` — `NewGameOptions` carries `vps_to_win`/`speaker_index`; `create_game`
  validates both before any RNG draw (invalid -> `ValueError`, 422 at the route), sets
  `state.vps_to_win`, and when `speaker_index` is given fixes the speaker to
  `resolved_players[speaker_index]` instead of `draw_speaker` (the seeded draw and its RNG
  order are unchanged when it is `None`).
- `src/api/routers/game.py` — `POST /game/new` forwards both fields into `NewGameOptions`.
- `tests/test_new_game_factory.py` — default 10 + seeded-random speaker; 12-VP game ends at 12
  not 10 (`objectives.award_points`); `speaker_index=2` -> third player for two seeds; core
  out-of-range index / invalid VP -> `ValueError`; API forwarding; API 422 for `speaker_index`
  `len(players)` and `-1`, and for `vps_to_win: 11`. `_options` helper now forwards both fields.
- `tests/test_game_setup.py` — a 14-VP game exposes `vpsToWin == 14` in web-data.

QA (this session):

- `uv run pytest -q tests/test_new_game_factory.py tests/test_game_setup.py tests/test_web_data.py`
  -> 95 passed.
- `uv run pytest -q tests/test_new_game_factory.py tests/test_game_setup.py` (final rerun after
  the mypy annotation fix) -> 30 passed.
- `uv run ruff check src/api/schemas/setup.py src/core/new_game.py src/api/routers/game.py tests/test_new_game_factory.py tests/test_game_setup.py`
  -> No issues found.
- `uv run mypy src/api/schemas/setup.py src/core/new_game.py src/api/routers/game.py tests/test_new_game_factory.py tests/test_game_setup.py`
  -> No issues found (one initial `speaker_id` type-inference error fixed with an annotation).
- Full suite not run, per ticket QA scope.

### Anti-vacuity

Temporarily disabled the production change in `src/core/new_game.py` only (forced
`vps_to_win = 10` and the speaker draw unconditionally, via the edit tool), then ran the new
tests:

```bash
uv run pytest -q tests/test_new_game_factory.py::test_vp_target_12_ends_game_at_12_not_at_10 \
  tests/test_new_game_factory.py::test_speaker_index_fixes_the_first_speaker \
  tests/test_new_game_factory.py::test_new_game_api_forwards_vp_target_and_speaker_index \
  tests/test_game_setup.py::test_new_game_web_data_shows_the_chosen_vp_target
# 4 failed in 2.13s
#   test_speaker_index_fixes_the_first_speaker: assert 'p4' == 'p3'
#   test_new_game_api_forwards_vp_target_and_speaker_index: assert state.vps_to_win == 14 (got 10)
#   test_new_game_web_data_shows_the_chosen_vp_target: assert 10 == 14   (vpsToWin)
```

Change restored with the edit tool; the same tests then pass (95 passed overall above).

Open questions: none. Skipped checks: full test suite (out of ticket QA scope).
