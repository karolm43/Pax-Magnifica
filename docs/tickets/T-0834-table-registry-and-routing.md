---
id: T-0834
title: Several tables in one server - table registry, per-table context, WebSocket and bots
status: done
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

## Result

### Changed files

- `+src/api/tables.py` - `TableRegistry` / `Table`: `table_id -> AppContext` with one
  `game_lock` (in `AppContext`), `ConnectionManager`, `SeatRegistry`, `SaveManager` directory
  (new tables: `saves/tables/<table_id>`), optional `BotRunner` and playtest watch factory per
  table; `create` / `entry` / `get` / `runner` / `resolve` / `register_default` / `start` /
  `stop` / async `close`; `table_id_from` (header `X-Table-Id`, then `?table=`, else default);
  `TableRegistry.create` validates ids and derives save dirs; `close` stops the runner, closes
  the sockets (1001) and the store and forgets the table; unknown ids raise `UnknownTableError`;
  closing the default table is refused.
- `src/api/context.py` - transport constants (`DEFAULT_TABLE_ID`, `TABLE_HEADER`, `TABLE_QUERY`,
  `UNKNOWN_TABLE_DETAIL`); `get_ctx` resolves the request's table (header, query, default),
  raises 404 for an unknown id and binds the table's core context (T-0833).
- `src/api/app.py` - table-resolving helpers; `_seat_identity`, `_game_lock`,
  `_block_during_held_play`, `_humanize_error_detail`, `_PlaytestRequestCapture` and
  `_revalidate_sockets` use the request's table; account/admin routes stay table-independent
  (default context, no table lookup, no lock, no presence commit); public mode refuses a table
  request without a token/session before any table lookup; `/ws` uses `?table=`, closes unknown
  tables cleanly (accept then 4404) and binds the table's core context; default ctx/runner are
  registered in the registry; lifespan starts/stops all table runners; LAN discovery remains
  wired to the default table only.
- `src/api/bot_runner.py` - `BotRunner(..., table_id=...)`; its self-POSTs carry `X-Table-Id`.
- `src/api/__main__.py` - `_attach_playtest_watch(ctx)` installed on the default table and as
  `tables.watch_factory` for tables created later; default startup/resume logic unchanged.
- `+tests/test_tables.py` - 17 tests: unknown table HTTP 404 + WS clean close (4404); header /
  query / default transport; WS named table; seat token of one table refused at another;
  isolated move / chat / feed / presence; isolated WS broadcast and table core-context binding;
  official + PAX context binding per request; per-table game lock (slow request at default
  does not block table 2); one bot runner per table with table header on self-POSTs and its
  own core binding in a fresh task; closing a table stops runner/sockets and returns 404;
  per-table save directories with `/game/new` and `/saves/load` isolated; default server
  restart resume; account/admin routes table-independent, off the locks and committing
  nothing; playtest watch and request capture per table (plus watch factory on new tables);
  LAN discovery advertises only the default table; public mode refuses table requests without
  a session (401) while a valid token works, and unknown tables are 404 when authenticated.
- This ticket (status, Result).

### QA

- `uv run pytest -q tests/test_tables.py tests/engine/test_bot_runner.py tests/test_network_game.py tests/test_chat.py tests/test_lobby_discovery.py tests/test_accounts_api.py tests/test_public_mode.py tests/test_save_resume.py tests/test_playtest_watch.py tests/test_actor_guard.py`
  -> `576 passed in 346.20s`.
- `uv run ruff check src/api/tables.py src/api/context.py src/api/app.py src/api/bot_runner.py src/api/__main__.py tests/test_tables.py`
  -> no issues.
- `uv run mypy src/api/tables.py src/api/context.py src/api/app.py src/api/bot_runner.py src/api/__main__.py tests/test_tables.py`
  -> Success: no issues found in 6 source files.
- Skipped per prompt: full backend suite (`pytest -n auto --ignore=tests/engine`) and rest of
  `tests/engine/`; the orchestrator runs them. No frontend files changed.

### Anti-vacuity

Each production hunk was temporarily disabled by editing only its own file, the named test(s)
run, then the hunk restored and the test run green again:

- Table routing disabled (`table_id_from` returns `None`): `tests/test_tables.py` -> 12 failed,
  5 passed; e.g. `test_unknown_table_is_404_and_websocket_closes_cleanly` failed at line 186
  (`assert 2 == 7`), `test_seat_token_of_one_table_is_refused_at_another` at line 257
  (`assert 200 == 401`), `test_move_chat_feed_and_presence_are_isolated` at line 300
  (`entries` changed at table 2), `test_per_table_game_lock_does_not_block_another_table`
  (`TimeoutError`), `test_each_table_has_its_own_saves...` at line 595 (extra save in default
  list), `test_closing_a_table...` at line 543 (`assert 2 == 7`). Restored -> `17 passed in
  13.22s`.
- Bot self-POST table header disabled (`src/api/bot_runner.py`): `test_one_bot_runner_per_table_and_self_posts_carry_table_id`
  failed at `tests/test_tables.py:505` (`KeyError: 'X-Table-Id'`). Restored -> 1 passed.
- Request capture reverted to default ctx (`scope["app"].state.ctx`, `src/api/app.py`):
  `test_playtest_watch_and_request_capture_use_the_request_table` failed at
  `tests/test_tables.py:751` (`request_t2["method"]` -> `TypeError: 'NoneType' object is not
  subscriptable`, request.json null). Restored -> 1 passed.
- Public table-refusal checks disabled (`src/api/app.py`):
  `test_public_mode_refuses_a_table_request_without_a_session` failed at
  `tests/test_tables.py:846` (`assert 404 == 401` for unknown table without session).
  Restored -> 1 passed.
- Per-table lock replaced with the default table's lock (`src/api/tables.py`):
  `test_per_table_game_lock_does_not_block_another_table` failed with `TimeoutError` from the
  wait_for at line ~423 (table 2 waited on table 1's lock). Restored -> 1 passed.
- Account-path table-independence disabled in `_middleware_ctx` (`src/api/app.py`):
  `test_account_and_admin_routes_are_table_independent_off_lock_and_commit_nothing` failed at
  `tests/test_tables.py:696` (`assert 404 == 201`, admin invite with a table id). Restored ->
  1 passed.
- `TableRegistry.close` early return without stopping (`src/api/tables.py`):
  `test_closing_a_table_stops_runner_and_sockets_and_forgets_it` failed at
  `tests/test_tables.py:550` (`assert <Task pending name='bot-runner' ...>`). Restored -> 1
  passed.
- Discovery wiring disabled (`src/api/app.py`):
  `test_lan_discovery_advertises_only_the_default_table` failed at `tests/test_tables.py:832`
  (`assert [] == ['Default table']`). Restored -> 1 passed.
- After all restores: `tests/test_tables.py` -> `17 passed in 11.28s`; final QA above -> 576
  passed.

### Open questions / notes

- None blocking. `TableRegistry.close` is async (stops runner/sockets); the default table
  cannot be closed. New table saves live under `saves/tables/<table_id>/`; table ids are
  `[A-Za-z0-9_-]{1,64}`. Public mode returns 401 before table lookup for a credential-less
  table request (including unknown ids); authenticated unknown ids are 404.

### Attempt 2

#### Changed files (rework)

- `src/api/tables.py` - atomic id/save-dir/store reservation with cleanup on failure
  (own store/save file/runner cleaned up; caller store left open; ids released); failed
  create of the same id can be retried; save directories and `EventStore`s have one owner
  (same `saves_dir` or same store refused, including the default table's root); non-default
  bug/playtest reports under `bug_reports_dir/tables/<id>` (default root unchanged); shared
  content-registry cache; non-default bot runner capped to 1 worker (`workers` exposed);
  server `host_token` fallback for tables created without their own token; `create()` runs
  the build in `contextvars.copy_context().run(...)` so the caller's core binding stays
  untouched; runner start is scheduled without blocking, keeps `start_task`, logs failures
  and sets `runner_started` only on success (`create` docstring: must run off the loop);
  `close()` removes the table (refusing new resolutions), sets `ctx.closing`, stops the
  runner, waits on the table's `game_lock` for in-flight requests (queued requests refused
  with 404), then closes sockets via `ConnectionManager.close_all` and the store; closing
  is a pause and recreating the id resumes its own save directory; module docstring states
  non-default tables are not reopened after restart until T-0835 and that `close()` must not
  be called holding that table's lock (T-0835 DELETE route).
- `src/api/context.py` - shared `content_registries` cache injection and `closing` flag;
  `TABLE_OPTIONAL_PATHS` / `table_optional_request` so unknown tables do not 404 public
  static paths or OPTIONS; `get_ctx` falls back to the default context for those paths.
- `src/api/app.py` - one shared `_resolve_access` gate for HTTP middleware (`_game_lock`,
  `_seat_identity`) and `/ws`: public mode makes known/unknown tables indistinguishable
  (401/4401 for missing, garbage token or garbage cookie; 404/4404 only with a valid account
  session); valid credentials proceed; account admin rights applied on every table (stale
  comment fixed); `_game_lock` refuses `ctx.closing` after acquiring the lock (404);
  middleware optional-path fallback; presence leaving cleared only when no live socket for
  the seat remains (StrictMode remount safe).
- `src/api/connection_manager.py` - `close_all(code=1001)` (drops each socket, tolerates
  broken ones) and `has_player(player_id)` for the presence fix.
- `src/api/bot_runner.py` - `max_workers` cap support and `workers` attribute.
- `src/api/bug_reports.py` - atomic report-folder claim (`mkdir` loop on `FileExistsError`)
  so concurrent reports at the same second/actor never collide.
- `src/api/__main__.py` - unchanged in this attempt (watch factory still uses each table's
  per-table `bug_reports_dir`).
- `tests/test_tables.py` - now 30 tests: public-mode oracle matrix (missing/garbage/valid
  credentials on known and unknown tables, HTTP + WebSocket, account session 404), static
  paths + OPTIONS with unknown table, close with slow in-flight + queued request,
  concurrent create, caller core binding, failed-create cleanup/store/caller store,
  runner start after lifespan + logged failure, same saves_dir/store refusal, per-table
  reports and default path, server host token fallback, admin host rights on every table
  vs normal account, invalid/duplicate/reopened ids, two same-seat sockets presence, shared
  content cache, 1-worker bot pool cap.
- `tests/test_bug_report.py` - concurrent same-moment reports get distinct folders.
- This ticket (`status`, `### Attempt 2`).

#### QA

- `uv run pytest -q tests/test_tables.py tests/engine/test_bot_runner.py tests/test_network_game.py tests/test_chat.py tests/test_lobby_discovery.py tests/test_accounts_api.py tests/test_public_mode.py tests/test_save_resume.py tests/test_playtest_watch.py tests/test_actor_guard.py tests/test_bug_report.py tests/test_presence.py tests/test_ws_revalidate.py tests/test_table_isolation_core.py`
  -> `659 passed in 313.75s`.
- `uv run ruff check src/api/tables.py src/api/context.py src/api/app.py src/api/bot_runner.py src/api/__main__.py src/api/connection_manager.py src/api/bug_reports.py tests/test_tables.py tests/test_bug_report.py`
  -> no issues.
- `uv run mypy` on the same files -> `Success: no issues found` (9 source files).
- Skipped: full backend suite (`pytest -n auto --ignore=tests/engine`) per prompt; the
  orchestrator runs it. No frontend/routers/core files touched.

#### Anti-vacuity

Each new production hunk was temporarily reverted by editing only its own file, the named
test run, then restored and run green:

- Public oracle unknown-table unauth branch disabled (`src/api/app.py`):
  `test_public_mode_table_oracle_and_credentials` failed at `tests/test_tables.py:871`
  (`assert 401 == 404`). Restored -> 1 passed.
- Optional static/OPTIONS disabled (`src/api/context.py`):
  `test_unknown_table_does_not_404_static_paths_or_options` failed at
  `tests/test_tables.py:962` (`('/factions', 404, '{"detail":"Unknown table."}')`).
  Restored -> 1 passed.
- Close lock wait disabled (`src/api/tables.py`, `_stop_table`):
  `test_close_waits_for_in_flight_request_and_refuses_queued` failed at
  `tests/test_tables.py:1018` (`assert not True` on `closing.done()`). Restored -> 1 passed.
- Create id reservation ignored (`src/api/tables.py`):
  `test_concurrent_create_of_one_id_builds_one_table` failed at
  `tests/test_tables.py:1069` (`assert 2 == 1` contexts built). Restored -> 1 passed.
- Build moved out of copied context (`src/api/tables.py`):
  `test_create_leaves_the_callers_core_binding_alone` failed at
  `tests/test_tables.py:1091` (bound registry changed). Restored -> 1 passed.
- Failed-create cleanup skipped (`src/api/tables.py`):
  `test_failed_create_cleans_up_and_releases_reservations` failed at
  `tests/test_tables.py:1134` (`assert not True` for `saves_dir.exists()`). Restored ->
  1 passed.
- Runner scheduling disabled (`src/api/tables.py`, `_schedule_start`):
  `test_runner_starts_after_lifespan_without_blocking` failed at
  `tests/test_tables.py:1176` (`runner_started` False) and
  `test_runner_start_failure_is_logged_not_fatal` failed at line 1215 (no log). Restored
  -> 2 passed.
- Save-directory ownership check disabled (`src/api/tables.py`):
  `test_two_tables_never_open_same_save_and_reports_are_per_table` failed at
  `tests/test_tables.py:1245` (`DID NOT RAISE ValueError`). Restored -> 1 passed.
- Per-table report folder disabled (`src/api/tables.py`):
  same test failed at `tests/test_tables.py:1243` (t2 reports path was base root).
  Restored -> 1 passed.
- Atomic report-folder claim reverted to old exists-check (`src/api/bug_reports.py`):
  `test_concurrent_reports_at_one_moment_get_distinct_folders` failed at
  `tests/test_bug_report.py:150` (`FileExistsError` list). Restored -> 1 passed.
- Server host-token fallback disabled (`src/api/tables.py`):
  `test_server_host_token_is_used_by_tables_without_their_own` failed at
  `tests/test_tables.py:1314` (random token != server token). Restored -> 1 passed.
- Admin host right disabled (`src/api/app.py`):
  `test_admin_host_rights_on_every_table_and_normal_account_without` failed at
  `tests/test_tables.py:1349` (`(False, True, True) != (True, True, True)`). Restored ->
  1 passed.
- Same-seat presence guard disabled (`src/api/app.py`):
  `test_two_sockets_for_one_seat_keep_the_live_pointer` failed at
  `tests/test_tables.py:1452` (`'presence' != 'chat'` after old socket closed). Restored
  -> 1 passed.
- Bot worker cap disabled (`src/api/tables.py`):
  `test_shared_content_registry_cache_and_per_table_bot_worker_cap` failed at
  `tests/test_tables.py:1479` (`assert 4 == 1` workers). Restored -> 1 passed.
- Shared content cache disabled (`src/api/tables.py`):
  same test failed at `tests/test_tables.py:1481` (`ctx2.registry is ctx3.registry`).
  Restored -> 1 passed.
- Reopen-from-save disabled (always `new_path()` in `src/api/tables.py`):
  `test_invalid_duplicate_and_reopened_table_ids` failed at `tests/test_tables.py:1393`
  (`assert 1 == 8`). Restored -> 1 passed.
- After all restores: `tests/test_tables.py tests/test_bug_report.py` -> `35 passed in
  22.49s`; final QA above -> 659 passed.

#### Notes

- The card lab index is shared read-only (`lab_dir` unchanged; server never writes
  `index.json`); default table paths stay unchanged (`bug_reports_dir` root, `saves_dir`
  root). Non-default report folders are `bug_reports/tables/<id>` and their saves are
  `saves/tables/<id>`.
- `close()` still refuses the default table and is async; T-0835's DELETE route must call
  it off that table's game lock (documented in its docstring).

### Attempt 3

#### Changed files (last rework)

- `src/api/context.py` - `begin_request` / `end_request` / `in_flight` counter and
  `wait_drained(timeout)` on `AppContext` (futures-based, no loop-bound Event); shared
  content-cache lock parameter (`content_cache_lock`) guarding `registry_for` build.
- `src/api/tables.py` - `Table` drops the unread `save_dir` field; `start()` / `stop()`
  snapshot tables under `_lock`; `close()` keeps `_closing` membership until the store is
  really closed and releases `_store_owner` / `_dir_owner` only after `service.close()`;
  `_stop_table` waits for the game lock and drains HTTP requests with one shared
  `close_timeout` deadline (default `DEFAULT_CLOSE_TIMEOUT = 10.0`, injectable via
  `create_app(close_timeout=...)` or `tables.close_timeout`), logs the table id on timeout,
  closes sockets but leaves the store open and ownership/id held; `close_soon(table_id)`
  (async Task on the loop, `concurrent.futures.Future` from a sync handler thread) stops
  new resolutions at once and finishes in a tracked background task awaited by `stop()`;
  closed caller stores refused cleanly; `_schedule_start` catches a loop closing between
  check and `call_soon_threadsafe` / `create_task` and logs instead of raising out of
  `create()`; docstrings document timeout and off-lock `close_soon`.
- `src/api/app.py` - `_seat_identity` marks every HTTP request in flight per resolved table
  (reads and threadpool routes included, WebSockets excluded), refuses `closing` tables
  with the unknown-table answer before counting, decrements in `finally`; `_game_lock`
  refuses `closing` before and after acquiring the lock; create_app exposes `close_timeout`
  and passes the shared content-cache lock to the default context; docstring updated.
- `tests/test_tables.py` - 34 tests: event-driven close test (release Event instead of
  sleeps), slow threadpool GET drain test (late GET 404, reopen while closing refused,
  owner maps cleared after close), injected short timeout test (log names table, store
  stays open and readable after timeout, owners and closing id held), close_soon from a
  mutating handler on the same table (response first, then background close, reopen
  resumes save), schedule-start loop-closed logged/no-raise test, closed caller store
  refused; fixed polling/waits replaced by events/portal loop yields in concurrent-create,
  runner-start, presence and game-lock tests.
- `src/api/tables.py` module docstring updated with timeout/close semantics.

#### QA

- `uv run pytest -q tests/test_tables.py -n 8` three times in a row:
  -> `34 passed in 15.36s`; `34 passed in 14.90s`; `34 passed in 15.80s`; after the final
  docstring-only edits -> `34 passed in 16.66s`.
- `uv run pytest -q tests/test_tables.py tests/engine/test_bot_runner.py tests/test_network_game.py tests/test_chat.py tests/test_lobby_discovery.py tests/test_accounts_api.py tests/test_public_mode.py tests/test_save_resume.py tests/test_playtest_watch.py tests/test_actor_guard.py tests/test_bug_report.py tests/test_presence.py tests/test_ws_revalidate.py tests/test_table_isolation_core.py`
  -> `663 passed in 381.34s`.
- `uv run ruff check` on the changed files (`src/api/{tables,context,app,bot_runner,__main__,connection_manager,bug_reports}.py`, `tests/{test_tables,test_bug_report}.py`) -> no issues.
- `uv run mypy` on the same files -> `Success: no issues found`.
- Skipped: full backend suite (`pytest -n auto --ignore=tests/engine`) per prompt; the
  orchestrator runs it.

#### Anti-vacuity

- In-flight drain disabled (`if False and not await wait_drained(...)`): `test_close_drains_slow_threadpool_get_and_refuses_late_requests`
  failed at `tests/test_tables.py:1083` (`assert not True` on `closing.done()`) and the
  timeout test failed at line 1141 (`DID NOT RAISE ValueError` for reopen while closing).
  Restored -> both passed.
- Timeout branch closing the store and releasing owners on timeout:
  `test_close_timeout_logs_table_and_never_closes_store_under_a_writer` failed at
  `tests/test_tables.py:1141` (`DID NOT RAISE ValueError`). Restored -> passed.
- Background close made a no-op (`_run_close_soon` returns):
  `test_close_soon_from_a_mutating_handler_on_the_same_table` failed at
  `tests/test_tables.py:1194` (`ValueError: Table is closing: 'table-2'` on reopen).
  Restored -> passed.
- Owner release skipped in `_stop_table`:
  `test_close_drains_slow_threadpool_get_and_refuses_late_requests` failed at
  `tests/test_tables.py:1103` (`assert not any(owner == T2 ...)`). Restored -> passed.
- `_schedule_start` loop-closed catch re-raised:
  `test_schedule_start_loop_closed_is_logged_not_raised` failed at
  `tests/test_tables.py:1229` (`RuntimeError: Event loop is closed`). Restored -> passed.
- No temp markers remain; `tests/test_tables.py` green after restore.
