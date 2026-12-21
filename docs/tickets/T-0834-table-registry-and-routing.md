---
id: T-0834
title: Several tables in one server - table registry, per-table context, WebSocket and bots
status: open
owner: builder
scope: backend
created: 2026-12-21
---

## Goal

The server runs several games at once. Every request and every live connection belongs to one table; moves,
feed, chat, seats and bots of one table never reach another. With no table named (local play, the exe), the server
behaves exactly as today with its one default table.

## Context

- Plan: `docs/plans/online-beta.md` Decision D1 = A. Depends on T-0833 (core globals per task) and T-0832 (both
  edit `src/api/app.py`).
- Today (explore 2026-12-21): one `AppContext` on `app.state.ctx` (`src/api/app.py:256-260, 533`;
  `src/api/context.py:77-114`) with its own `EventStore`, `StateService`, `ConnectionManager`, `SeatRegistry`,
  `game_lock`. **All 46 routers / 242 call sites** read it through `Depends(get_ctx)`
  (`src/api/context.py:319-322`) - resolve the table inside `get_ctx` and no router changes.
- Direct `app.state.ctx` users to change: `src/api/app.py:137, 344, 391, 478, 533, 549-557`;
  `src/api/__main__.py:140, 230, 246, 257`; the WebSocket closure `app.py:620-660` (uses closed-over
  `seats` / `service` / `manager`); `manager.set_resolver(seats.resolve)` / `seats.on_change` (`app.py:546-547`).
- Table id transport: header `X-Table-Id` for HTTP, `?table=` for the WebSocket. Missing = the default table.
- Bots: `BotRunner` (`src/api/bot_runner.py:196, 233-240`) holds one ctx and self-POSTs through `asgi_post`
  (`:139-152`) with an empty query string - one runner per table, its self-POSTs carry `X-Table-Id`.
- Playtest watch: installed on `ctx.service` (`__main__.py:233-245`); the middleware at `app.py:137` reads
  `app.state.ctx` - must read the request's table.
- Lobby discovery (UDP, `src/api/lobby_discovery.py:484-509`, `app.py:536-543`): one per process; in public mode
  it is off; in LAN mode it advertises the default table only (unchanged behaviour).
- Saves: each table has its own save file (`src/api/saves.py:75-100`, `context.py:189-227`); a table's
  `/game/new` and `/saves/load` act on that table only.
- Core globals are per task after T-0833: bind the table's registry / grid at the start of each request and each
  bot task.
- Table lifecycle API (create / list / join / private) is T-0835; here only the registry with `create`, `get`,
  `close` and the default table.

## Steps

1. `+src/api/tables.py` - `TableRegistry`: `table_id -> AppContext`, default table, create / get / close, one
   `game_lock`, `ConnectionManager`, `SeatRegistry`, `BotRunner` per table; start / stop of runners in the app
   lifespan.
2. `src/api/context.py` - `get_ctx` resolves the request's table (header, then query, then default); unknown id ->
   404. Binds the table's core context (T-0833) for the request.
3. `src/api/app.py` - middlewares (`_seat_identity`, playtest, game lock, held-play) and the WebSocket use the
   request's table; per-table resolver / on_change wiring.
4. `src/api/bot_runner.py` - runner bound to one table; self-POSTs send `X-Table-Id`.
5. `src/api/__main__.py` - default table setup (resume latest save as today); playtest watch per table.
6. `+tests/test_tables.py` - two tables in one app (one official, one PAX): a move, a chat line and a WebSocket
   broadcast at table 1 never show at table 2; a seat token of table 1 is refused at table 2; requests without a
   table id hit the default table exactly as before; one bot runner per table moves only its table.

## Done when

- Observable behaviour: two games run side by side with no crosstalk; local play unchanged.
- Test: `tests/test_tables.py` passes.
- Guard: full backend suite (without `tests/engine`) and `tests/engine/test_bot_runner.py` stay green.

## QA

```bash
uv run pytest -q tests/test_tables.py tests/engine/test_bot_runner.py tests/test_network_game.py tests/test_chat.py tests/test_lobby_discovery.py
uv run pytest -q -n auto --dist worksteal --ignore=tests/engine
uv run ruff check src/api/tables.py src/api/context.py src/api/app.py src/api/bot_runner.py src/api/__main__.py tests/test_tables.py
uv run mypy src/api/tables.py src/api/context.py src/api/app.py src/api/bot_runner.py src/api/__main__.py tests/test_tables.py
```

## Out of scope

- Router files under `src/api/routers/` (none should change; if one must, stop and report).
- Table lobby API, visibility, table host hand-over (T-0835); frontend (T-0836).
