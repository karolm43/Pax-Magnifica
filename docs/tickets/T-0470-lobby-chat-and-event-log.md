---
id: T-0470
title: Lobby chat with a settings-change log
status: open
owner: builder
scope: backend
created: 2026-12-13
---

## Goal

Everyone in a lobby, before the game starts, can chat. The same feed shows short system lines when something
changes: "Anna joined", "the host changed the map to Random map", "the host set 12 points",
"factions were dealt". Players then know what the host changed without asking.

## Context

- The in-game chat already exists: `src/api/routers/chat.py:73` `GET /chat`, `:81` `POST /chat/send`. It is
  stored outside `GameState` (`:21` `CHAT_META_KEY`, `:98` `set_meta`) and broadcast at `:99`. Reuse its
  message shape and log class. Do not fork a second format.
- The lobby has no game state yet: its data lives in the lobby object behind `src/api/routers/network.py`
  (`LobbyView` `:65-86`, join `:192-195`, kick/leave/close `:185-236,305-326`) and `src/api/lobby_draft.py`
  (draft `PUT/PATCH` `:145-174` in the router).
- Lobby clients poll (`frontend/src/domains/network/useLobby.ts:98`, every 1 s while open). The feed is
  delivered by polling: `LobbyView` carries `chat_seq`, and clients fetch only when it grows.
- Identity of a lobby member: `src/api/seats.py:195-196` (`member_id`, maybe no `player_id`). Sending needs
  a member identity, which guards `tests/test_actor_guard.py` and `tests/test_chat.py`.
- Depends on T-0469 (same `network.py` / `lobby_draft.py`).

## Steps

1. `src/api/routers/network.py` — `GET /lobby/chat?after=<seq>` and `POST /lobby/chat` (lobby member only;
   text trimmed, 1-500 chars). The lobby keeps a bounded log (last 200). `LobbyView` gains `chat_seq`.
2. `src/api/lobby_draft.py` + `src/api/routers/network.py` — append system entries (`kind: "system"`, a
   stable `code` + params, so the frontend formats them) on: member join / leave / kick, host-only draft field
   change (map, pax, player count, vps, speaker, undo policy, clock preset, pool, drawTwo), faction deal.
   Coalesce identical consecutive host changes within one PATCH.
3. When the game starts, the lobby log is dropped. Carrying it into the in-game chat is out of scope.
4. `tests/test_chat.py` (or `tests/test_network_game.py`) — a member posts and a second member reads it after
   `seq`; a non-member → 401/403; a host map change yields one system entry; text over 500 chars → 422.

## Done when

- Two lobby members can exchange messages. A stranger cannot post.
- Host setting changes and joins/leaves show up as system lines with a stable `code`.
- `chat_seq` in `LobbyView` grows with each entry.

## QA

```bash
uv run pytest -q tests/test_chat.py tests/test_network_game.py tests/test_actor_guard.py
uv run ruff check src/api/routers/network.py src/api/lobby_draft.py
uv run mypy src/api/routers/network.py src/api/lobby_draft.py
```

## Out of scope

- Voice chat, friends list, Discord.
- Frontend rendering (T-0474 reuses `frontend/src/domains/chat/ChatPanel.tsx`).
- `src/api/routers/chat.py` behaviour in-game.
