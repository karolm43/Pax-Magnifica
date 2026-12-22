---
id: T-0835
title: Lobby API - create, list, join and leave tables; public / private; table host hand-over; lobby chat and online list
status: open
owner: builder
scope: backend
created: 2026-12-21
---

## Goal

A logged-in player sees the open tables, creates a new one (public or private), invites accounts to a private one,
joins, leaves and comes back to a game in progress. If the creator leaves before the start, the next seated player
runs the table. The lobby shows who is online and has its own chat.

## Context

- Plan: `docs/plans/online-beta.md` (Solution rows Tables / Seat, Testing seams "Tables"). User decisions
  2026-12-21: any account may create a table; public or private; creator leaves before start -> next seated player
  is the table host.
- Depends on T-0832 (accounts, `AdminOnly`, session identity) and T-0834 (`TableRegistry`).
- Table metadata (id, name, creator account, visibility, invited account ids, created_at, save file name, state
  `waiting` / `playing` / `finished`) is persisted in the accounts DB (`src/api/accounts.py`) so tables come back
  after a server restart (each table re-opens its own save).
- The in-table lobby (draft, seats, Milty) already exists per table: `src/api/routers/network.py` (`/lobby/*`),
  `src/api/lobby_draft.py`, `src/api/routers/lobby_milty.py`. Joining a table = the existing `/lobby/join` on that
  table, with the account nick as the name and the account id remembered on the member, so a reconnecting account
  gets its seat token back (`src/api/seats.py`).
- Table host rights inside a table = the existing seat-layer host (`SeatRegistry.host_seat`, `seats.py:327-328`),
  set to the creator; hand-over on leave before start.
- Lobby chat: one global chat for the lobby page (not per table); reuse the message shape of
  `src/api/routers/chat.py` (per-table chat stays as is). Online list = accounts with a live lobby or table
  WebSocket in the last minute.
- Admin (the user) sees and can close every table.
- Guard: new mutating routes take `actor: ActorId` / account identity (`tests/test_actor_guard.py`).
- Carried over from the T-0832 review: once an account is linked to a seat, blocking or deleting the account must
  also invalidate its seat tokens and close its live WebSockets at every table (test in `tests/test_tables_api.py`).
- **Required, carried over from the T-0834 reviews (user decision 2026-12-22)**, all in `src/api/tables.py` unless noted:
  1. A close that timed out can be retried: keep the table reachable while it is closing, so a later `close()` /
     `close_soon()` finishes it and releases the id and its owners. Never close the store under a live request.
  2. `close_soon()` drops its tracked handle when it is done, and schedules and registers it under the lock, so `stop()`
     can never miss a close that is in flight. One scheduling path instead of two, if that stays simple.
  3. `close_soon()` during a running `close()` joins it instead of raising.
  4. A WebSocket connecting while its table closes gets a clean close code, not an unhandled error (`src/api/app.py`).
  5. `DELETE /tables/{id}` calls `close_soon()`, never `close()` (deadlock on the table's own game lock).
  Each with a test in `tests/test_tables.py`.

## Steps

1. `src/api/accounts.py` - tables metadata table + queries (create, list visible to an account, invite, close).
2. `+src/api/routers/tables.py` - `GET /tables` (public + private visible to me), `POST /tables`
   (name, visibility), `POST /tables/{id}/invite`, `POST /tables/{id}/join`, `POST /tables/{id}/leave`,
   `DELETE /tables/{id}` (creator before start, or admin), `GET /lobby-hub/online`,
   `GET/POST /lobby-hub/chat`. Join returns the seat token the frontend stores for that table.
3. `src/api/tables.py` - re-open persisted tables at startup; table host hand-over hook.
4. `+tests/test_tables_api.py` - create public / private; a non-invited account does not see or join a private
   table; creator leaves before start -> next seated player is host; re-join after reconnect returns the same seat;
   tables survive an app restart (new app on the same accounts DB + saves dir); lobby chat and online list.

## Done when

- Observable behaviour: the lobby flow works over HTTP for two accounts at two tables.
- Test: `tests/test_tables_api.py` passes.
- Guard: `tests/test_tables.py`, `tests/test_accounts_api.py`, `tests/test_actor_guard.py`, `tests/test_network_game.py` stay green.

## QA

```bash
uv run pytest -q tests/test_tables_api.py tests/test_actor_guard.py tests/test_network_game.py
uv run pytest -q -n auto --dist worksteal --ignore=tests/engine
uv run ruff check src/api tests/test_tables_api.py
uv run mypy src/api tests/test_tables_api.py
```

## Out of scope

- Bot hand-over on disconnect (T-0840); finished-game history (T-0841); any screen (T-0837).
