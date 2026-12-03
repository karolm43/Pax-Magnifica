---
id: T-0020
title: Relay each player's pointer and held pieces to the other players
status: done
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

## Result

Status: done, awaiting review. Contract implemented as written in 44.8; no rule was assumed
beyond that section.

**Changed files**

- `src/api/presence.py` (new) — pure module, no FastAPI import: constants of 44.8 (`MAX_TEXT`,
  `MAX_COORD`, `MAX_TILE`, `MAX_HELD`, `MIN_COUNT`/`MAX_COUNT`, `MESSAGES_PER_SECOND`/`BURST`),
  `Pointer`/`HeldPiece`/`Presence` (+ `payload(player_id)`, `"type"` first), `parse(text)`,
  `RateLimit` (injected `now`, `free=True` for `"pointer": null`).
- `src/api/connection_manager.py` — `identity_of(websocket)` (current, post-`revalidate`
  identity) and `relay(sender, payload)`: concurrent `asyncio.gather` with `RELAY_TIMEOUT`
  (0.25 s); a timeout skips only that message and keeps the connection, an exception drops it
  like `_send`.
- `src/api/app.py` — `/ws` receive loop only (plus the `presence` import): parse, revalidate,
  take `player` from the connection's seat, rate-limit, relay; invalid input keeps the socket
  open; on close of a seat that had announced a pointer, relay `pointer: null, held: []`.
- `tests/test_presence.py` (new) — 50 tests.

**Review fix (round 2)**

- `presence._finite` converted every number with `float(raw)` and raised `OverflowError` on a
  huge JSON integer (e.g. 1500 digits in `x`) — that escaped `parse`, killed the sender's socket
  and broke 44.8 ("invalid input is ignored and the socket stays open"). The range check now runs
  for `int` BEFORE the conversion (`abs(raw) > MAX_COORD` → `None`); finite floats are checked
  as before. A 1500-digit coordinate is still under the 2048-character limit, so it reaches
  `_finite` instead of being dropped by the length check. Regression cases added to both the
  `parse` parametrisation (`huge-int-x`) and the "same socket still works afterwards" test.

**QA** (all run in this session, green)

- `uv run pytest -q tests/test_presence.py tests/test_ws_revalidate.py tests/test_network_game.py tests/test_actor_guard.py`
  → `416 passed in 17.30s` (after the fix; `414 passed` before it, both runs green).
- `uv run ruff check src/api/presence.py src/api/connection_manager.py src/api/app.py tests/test_presence.py`
  → `No issues found`.
- `uv run mypy src/api/presence.py src/api/connection_manager.py src/api/app.py tests/test_presence.py`
  → `Success: no issues found in 4 source files`.
- Extra (regression around `/ws`, route audit, ticket format): `tests/test_api.py tests/test_bundle.py
  tests/test_tickets.py tests/test_http_audit.py` → `75 passed` (first run). On the re-run
  `tests/test_tickets.py::test_ticket_ids_are_unique` fails because the parallel session added
  `docs/tickets/T-0020-final-tournament-findings.md` (untracked, id `T-0020`) next to this ticket —
  an id collision outside this ticket's scope; every other test in those four files passes.

**Skipped checks:** none.

**Notes / open questions**

- The commit `08d08e5f` made by the parallel session in this working tree contains my files and
  this ticket (`git status` is clean for them). I did not commit anything.
- `RELAY_TIMEOUT = 0.25 s` is not in 44.8 (no number given); a slow client loses the message,
  which 44.8 allows.
- `parse` requires exactly `type`, `pointer`, `held` — a message without `held` is invalid. If
  T-0024 wants to update only the pointer, it must resend `held` (`[]` when the hand is empty).
- Tests open sockets under `with TestClient(app)` so all connections share one event loop
  (`relay` crosses sockets); the other `/ws` tests use a single socket and are unaffected.
