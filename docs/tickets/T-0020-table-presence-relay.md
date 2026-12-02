---
id: T-0020
title: Relay each player's pointer and held pieces to the other players
status: in-progress
owner: builder
scope: backend
created: 2026-12-02
---

## Goal

When a player moves the mouse over the board, the other players at the table can see where that
player points and which pieces (ships, command token) the player holds. This ticket is the server
half: it passes short-lived presence messages between connected seats. Nothing is stored, and the
game state does not change.

## Context

- Contract: `docs/rules/R44.md` §44.8 (message shapes, limits, identity). It is the spec.
- Visibility and identity: `docs/rules/R44.md` §44.2 and §44.3.
- Files to read: `src/api/connection_manager.py`, `src/api/app.py` (`ws_state`),
  `src/api/seats.py` (`Identity`), `tests/test_ws_revalidate.py`, `tests/test_network_game.py`
  (how a test joins a lobby, binds seats and opens `/ws?token=`).
- `src/api/app.py` has uncommitted changes of a parallel session. Keep your hunk to the `/ws`
  receive loop and do not reformat anything else.

## Steps

1. `src/api/presence.py` (new) - pure parsing and limits, no FastAPI import:
   - `parse(text: str) -> Presence | None`: `None` for anything that is not a valid presence
     message (bad JSON, wrong type, too long, non-finite numbers, unknown keys or kinds).
   - `Presence.payload(player_id: str) -> dict[str, object]`: the outgoing message, `"type"` first.
   - `RateLimit`: per-connection token bucket with an injected `now: float` (no `time.time()` inside
     the class), so the test does not sleep.
   - Limits are named constants at the top, with the values of §44.8.
2. `src/api/connection_manager.py` - `identity_of(websocket)` and
   `relay(sender, payload)`: sends to every connection except the sender. One slow or broken client
   must not block the others or the sender's receive loop (`asyncio.gather` with a short timeout; a
   timeout skips that message, an exception drops the connection like `_send` does).
3. `src/api/app.py` - the `/ws` loop parses each received text. Valid presence from a connection
   whose CURRENT identity has a `player_id` is relayed; everything else is ignored and the socket
   stays open. On disconnect of a seat that had sent a pointer, relay `pointer: null, held: []`.
4. `tests/test_presence.py` (new) - the cases below.

## Done when

- Two seated clients: A sends a pointer with two held pieces, B receives it with `player` = A's
  seat; A does not receive its own message.
- The `player` field always comes from the connection: a `player` key in the incoming message makes
  it invalid (unknown key) and nothing is relayed.
- A lobby member without a seat and a local connection without a seat relay nothing.
- Invalid input (broken JSON, 3 KB text, `NaN`, 13 held entries, bad id, count 0) is ignored and the
  same socket still works afterwards.
- The rate limit drops the excess, and `pointer: null` always passes.
- Closing A's socket sends B a null pointer for A.
- A presence message creates no event in the event store and no state broadcast.

## QA

```bash
uv run pytest -q tests/test_presence.py tests/test_ws_revalidate.py tests/test_network_game.py tests/test_actor_guard.py
uv run ruff check src/api/presence.py src/api/connection_manager.py src/api/app.py tests/test_presence.py
uv run mypy src/api/presence.py src/api/connection_manager.py src/api/app.py tests/test_presence.py
```

## Out of scope

- `frontend/**` (T-0024), `src/core/**`, `src/engine/**`, bots as cursors, storing or replaying
  pointers, any new HTTP route.
