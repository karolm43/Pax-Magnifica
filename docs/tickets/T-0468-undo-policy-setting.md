---
id: T-0468
title: Per-game undo policy (Everyone / Host only / Off)
status: open
owner: builder
scope: backend
created: 2026-12-13
---

## Goal

The host chooses in the lobby who may take back moves. Everyone (default) keeps today's behaviour.
With Host only, the host's own seat may still undo its last step or move, and every other player gets a clear
"Undo is limited to the host in this game" refusal. With Off, no player may undo a step or a move. The host's
full history undo always stays available as a recovery tool.

## Context

- Rules: `docs/rules/R44.md:188-191` (player undo is a user decision, not a TI4 rule). T-0466 adds the
  policy line.
- Player own-step undo: `src/api/routers/player_undo.py:38-40` `POST /undo/mine` (`actor: ActorId`),
  status `GET /undo/mine` at `:23`. Core limits: `src/core/player_undo.py:3-14`.
- Active-player move undo: `src/api/routers/tactical.py:191-204` `/tactical/undo-move`
  (`require(state, actor, [state.active_player_id], "Undo move")`).
- Host full history: `src/api/routers/history.py:92` `/undo` (HostOnly). Not affected by the policy.
- How the host's seat is known: `src/api/seats.py:31-40` `Identity.host`. Find the player id the host plays.
- Depends on T-0467 (same `src/api/schemas/setup.py` and `src/core/new_game.py`).
- Guards: `tests/test_actor_guard.py` (no new mutating route), `tests/test_player_undo.py`,
  `tests/test_undo_move.py`.

## Steps

1. `src/core/game_state.py` — add `undo_policy: Literal["everyone", "host", "off"] = "everyone"` to the
   game state, with a default so older saves still load.
2. `src/api/schemas/setup.py` + `src/core/new_game.py` — `NewGameRequest.undo_policy` (same literal,
   default `"everyone"`) is copied into the state.
3. `src/core/player_undo.py` — one function `undo_allowed(state, player_id, is_host_seat) -> str | None`
   that returns the refusal reason or `None`. This is the single central point for the policy.
4. `src/api/routers/player_undo.py` and `src/api/routers/tactical.py` — call it. A refusal → `ValueError` →
   422 with the reason. `GET /undo/mine` reports `available: false` plus the reason, so the button hides or
   greys out.
5. `src/api/web_data.py` — expose `undoPolicy` next to `vpsToWin` (`:304`).
6. `tests/test_player_undo.py` and `tests/test_undo_move.py` — for each policy, a non-host seat and the host
   seat; `off` refuses both endpoints; host `/undo` still works under `off`.

## Done when

- `undo_policy="off"`: `/undo/mine` and `/tactical/undo-move` return 422 for every seat. `/undo` (host
  history) still works.
- `undo_policy="host"`: only the host's own seat passes.
- The default `everyone` changes nothing (existing tests green). An old save without the field loads.

## QA

```bash
uv run pytest -q tests/test_player_undo.py tests/test_undo_move.py tests/test_actor_guard.py tests/test_web_data.py
uv run ruff check src/core/player_undo.py src/core/game_state.py src/core/new_game.py src/api/routers/player_undo.py src/api/routers/tactical.py src/api/schemas/setup.py src/api/web_data.py
uv run mypy src/core/player_undo.py src/core/game_state.py src/core/new_game.py src/api/routers/player_undo.py src/api/routers/tactical.py src/api/schemas/setup.py src/api/web_data.py
```

## Out of scope

- `src/api/routers/history.py` (host history undo stays as it is).
- Frontend (the lobby control is T-0473; in-game buttons already read `GET /undo/mine`).
- Bots: `src/engine/` never calls undo.
