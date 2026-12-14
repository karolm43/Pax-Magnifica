---
id: T-0512
title: Lobby lifecycle guards - no join, chat or draft edits after start; bounded params; spectator expiry; safe listing
status: open
owner: builder
scope: mixed
created: 2026-12-14
---

## Goal

The lobby works for the happy path but reviewers found holes a real LAN session can hit: someone can still join a lobby
whose game already started, chat and draft edits are accepted after the start, a corrupted lobby file returns a server
error, the map string is unbounded, spectator slots never free up, the LAN listing shows tags from the server's global
settings rather than the game, and opening a watch link can overwrite a player's own seat token. This ticket closes those
so a lobby behaves predictably from open to start and after.

## Context

- Follow-ups (`docs/tickets/QUEUE.md` rows T-0467, T-0470, T-0471, T-0473, T-0475):
  - T-0471: "`POST /lobby/join` still does not refuse after `game_started`" (`src/api/routers/network.py:456`); "`map_kind`
    only from the draft, listing tags from global sources not the game" (`src/api/lobby_discovery.py`); "UDP responder
    reads lobby state without a lock"; "spectator slots never expire" (`/lobby/watch` `:475`, `MAX_SPECTATORS`).
  - T-0470: "system params unbounded (`mapString`) `network.py:147`"; "no 'lobby not started' guard on chat/draft after
    start" (`/lobby/chat` `:254`, `PATCH /lobby/draft` `:354`); "corrupted meta -> 500 on `/lobby`".
  - T-0467 / T-0473: "`speaker_index` indexes request order, not `seating_order`" (`src/core/new_game.py`,
    `src/api/schemas/setup.py`); "fixed speaker beyond a shrunk player count blocks the count PUT - clamp"; "custom clock
    value change not logged".
  - T-0475: "`?watch=1` overwrites an existing seat token without an identity guard" (frontend
    `frontend/src/domains/network/lobbyNavigation.ts` / `useLobby.ts`).
- Seats/tokens: `src/api/seats.py`; spectator projection `src/api/actor.py` `seatless_viewer`.
- Rules: T-0505 spectator bullet; `docs/rules/` lobby house options.
- Guards: `tests/test_actor_guard.py`, `tests/test_network_game.py`, `tests/test_lobby_discovery.py`,
  `tests/test_game_setup.py`, `tests/test_new_game_factory.py`.

## Steps

1. `src/api/routers/network.py` - join, chat post and draft PATCH/PUT answer 409/422 with a player-facing message once the
   game started; corrupted lobby meta answers a clear 409/422 and the host can reset it (no 500); `mapString` length cap.
2. `src/api/routers/network.py` / `src/api/seats.py` - spectator slots expire when the viewer's socket is gone for a grace
   period (reuse the presence timestamps; inject `now`, no `time.time()` in `core/`).
3. `src/api/lobby_discovery.py` - listing tags and `map_kind` from the running/drafted game; the UDP responder reads a
   snapshot under the same lock the writers use.
4. Speaker: `speaker_index` refers to `seating_order`; the lobby clamps a fixed speaker when the player count shrinks;
   a custom clock value change writes a lobby log line.
5. Frontend `?watch=1` - never replaces an existing seat token for the same game; a seated player opening a watch link
   stays seated.
6. Tests for each point in the files listed above (+ `frontend/src/domains/network/*.test.ts` for step 5).

## Done when

- Each listed hole has a test that fails before and passes after.
- No 500 from any lobby endpoint on a corrupted file; all lobby endpoints keep their actor dependency (guard green).

## QA

```bash
uv run pytest -q tests/test_network_game.py tests/test_lobby_discovery.py tests/test_game_setup.py tests/test_new_game_factory.py tests/test_lobby_draft_settings.py tests/test_actor_guard.py tests/test_chat.py
uv run ruff check src/api src/core/new_game.py
uv run mypy src/api src/core/new_game.py
cd frontend && npx tsc --noEmit -p tsconfig.app.json && npx vitest --run src/domains/network src/domains/setup
```

## Out of scope

- Faction offers (T-0511), the lobby log store (T-0513), lobby visuals.
