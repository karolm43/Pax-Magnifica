---
id: T-0513
title: Lobby chat and settings log use the game's chat store instead of a forked JSON store
status: open
owner: builder
scope: backend
created: 2026-12-14
---

## Goal

The lobby chat and its settings-change log keep their own JSON store, separate from the in-game chat (`core.chat.ChatLog`).
Two stores mean two sets of bugs: T-0470 already saw the sequence number drop to 0 on a store swap. Players should see the
same chat behaviour in the lobby and in the game. This ticket moves the lobby log onto `ChatLog` with no visible change
except that the bugs of the fork disappear.

## Context

- Fork: `src/api/routers/network.py:128-153` (lobby log store), endpoints `GET/POST /lobby/chat` `:243-260`;
  T-0470 follow-ups (`docs/tickets/QUEUE.md` T-0470 row); T-0473 handles a `chat_seq` decrease on the client.
- Target: `src/core/chat.py` `ChatLog` (pure, no HTTP); how the game chat persists it (`rg -n "ChatLog" src`).
- Client: `frontend/src/domains/setup/room/useLobbyChat.ts`, `frontend/src/domains/network/useLobby.ts` (`chat_seq`).
- Tests: `tests/test_chat.py`, `tests/test_network_game.py`.

## Steps

1. `src/api/routers/network.py` - lobby chat + system lines stored in a `ChatLog` (one per lobby), persisted where the
   lobby meta is persisted; response shape unchanged (`chat_seq` monotonic across restarts).
2. Migrate an existing lobby log file once on load (or drop it with a one-line notice if migration is not worth it -
   write the choice in `## Result`).
3. `tests/test_chat.py` / `tests/test_network_game.py` - sequence never decreases across a reload; system lines and
   player lines interleave in order.

## Done when

- One chat store for lobby and game; the old store code is gone; tests above pass.

## QA

```bash
uv run pytest -q tests/test_chat.py tests/test_network_game.py tests/test_actor_guard.py
uv run ruff check src/api/routers/network.py src/core/chat.py
uv run mypy src/api/routers/network.py src/core/chat.py
```

## Out of scope

- Chat UI, in-game chat behaviour, faction offers, lobby guards.
