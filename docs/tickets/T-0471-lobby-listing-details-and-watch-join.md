---
id: T-0471
title: Richer lobby listings and joining a running game as a spectator
status: open
owner: builder
scope: backend
created: 2026-12-13
---

## Goal

The lobby browser can show, for each lobby or running game: seats taken / free / bots, map kind, content
set tags (PoK, Thunder's Edge, PAX), VP target, round and phase, and how long ago it last moved. Anyone on
the network can press Watch on a running game and see the board without a seat. The spectator sees exactly
what a seatless observer sees today: the redacted view, no hidden hands. They can never act.

## Context

- Listing: `LobbyListing{id,name,host_name,players,capacity,bots,status,url,own}` at
  `src/api/routers/network.py:242-254`. `GET /lobbies` at `:277-302`, UDP discovery in
  `src/api/lobby_discovery.py`, test `tests/test_lobby_discovery.py`.
- Seatless identity already exists: `src/api/seats.py:195-196` returns `Identity(network=True, member_id=...)`
  without `player_id`. Acting raises "You do not have a seat in this game." (`src/api/actor.py:40-45`).
  Web-data then uses strict observer projection (`src/api/actor.py:66-71`, `src/api/web_data.py:268-273`).
  WebSocket accepts it (`src/api/app.py:524-530,548`).
- What is missing: `POST /lobby/join` (`network.py:192-195`) is for a lobby. Check whether it refuses after
  `game_started`, and add a watch path that gives a seatless member token for a running game.
- Middleware 401 for unknown clients: `src/api/app.py:331-340`.
- Depends on T-0470 (same `network.py`). The VP target in the listing comes from T-0467 (`state.vps_to_win`).

## Steps

1. `src/api/routers/network.py` — extend `LobbyListing` with `vps_to_win`, `map_kind`
   (`"default" | "random" | "custom"`), `tags: list[str]` (content-set labels from the draft / state:
   `pok`, `thunders_edge`, `pax`), `round: int | None`, `phase: str | None`, `last_move_at: str | None`
   (ISO, from the injected clock; no `time.time()` in core), `seats: list[{kind: "human"|"bot"|"open"}]`.
   Advertise the same fields over discovery (`src/api/lobby_discovery.py`) so remote listings show them.
2. `src/api/routers/network.py` — `POST /lobby/watch {name}` works only while `game_started`. It returns
   `{member_id, name, token, spectator: true}` for a seatless member. Spectators do not count toward
   seats or bots. `LobbyView` / listing gains `spectators: int`.
3. `src/api/seats.py` — mark spectator identities (`Identity.spectator: bool`) so the frontend can render
   read-only. The existing seatless path keeps refusing every action.
4. `tests/test_network_game.py` — watch before start → 422; watch after start → token; the spectator's
   web-data has no other player's hand / secret objectives; any `POST` action as the spectator → 403/422.
   `tests/test_lobby_discovery.py` — new fields round-trip.

## Done when

- `GET /lobbies` rows carry the new fields for local and discovered lobbies.
- A spectator token opens the game read-only. Every mutating endpoint refuses it (actor guard green).

## QA

```bash
uv run pytest -q tests/test_network_game.py tests/test_lobby_discovery.py tests/test_actor_guard.py tests/test_web_data.py
uv run ruff check src/api/routers/network.py src/api/lobby_discovery.py src/api/seats.py
uv run mypy src/api/routers/network.py src/api/lobby_discovery.py src/api/seats.py
```

## Out of scope

- Accounts, global online counters, an internet-wide lobby list (we are LAN/ZeroTier only).
- Spectator chat. The spectator reads the in-game chat only if the existing rules allow it, with no change.
- Frontend (T-0475).
