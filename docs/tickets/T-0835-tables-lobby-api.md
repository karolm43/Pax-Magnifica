---
id: T-0835
title: Lobby API - create, list, join and leave tables; public / private; table host hand-over; lobby chat and online list
status: done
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

## Result

Implemented the lobby tables API over HTTP for logged-in accounts, with persisted
tables, account-to-seat linking and the lobby hub.

Changed files:

- `src/api/accounts.py` — `game_tables` + `table_invites` schema (created
  `IF NOT EXISTS`, an old DB opens unchanged), `TableMeta`, create / get / list
  visible / invite / set host+state+save / delete queries. A private table is
  visible only to creator, current host, invitees and admins.
- `+src/api/routers/tables.py` — `GET/POST /tables`, `POST /tables/{id}/invite`
  (by `account_id` or `nick`), `POST /tables/{id}/join` (returns the seat token;
  re-join returns the same seat/token, also from a second browser and on a double
  click; joining after the start as a new account gives a spectator token),
  `POST /tables/{id}/leave`, `DELETE /tables/{id}`, `GET /lobby-hub/online`,
  `GET/POST /lobby-hub/chat` (500-char limit, 200-message bounded history).
  Invisible private tables answer the same 404 (`Unknown table.`) as missing ones
  on every route. Creation runs `TableRegistry.create` via `asyncio.to_thread`
  (off the event loop); joins/leaves take the target table's game lock.
  `DELETE` calls `close_soon()`, never `close()`. Creator leaves pre-start ->
  next seated account is host (DB + seat-layer host rights); nobody left -> the
  waiting table closes and its metadata is deleted. Only the creator before the
  start, or an admin at any time, may delete. `sever_account_everywhere` kills an
  account's seat tokens/sockets at every table and hands over host pre-start.
- `src/api/tables.py` — `reopen_persisted` at startup (each table's own save
  directory, latest save; a missing/corrupt save is logged and skipped, never
  stopping the server), `table_host`/`set_table_host`/`pending_close`, and the
  five carried-over T-0834 fixes: (1) a timed-out close keeps the `Table` in
  `_pending_close` so a later `close()`/`close_soon()` retries and only then
  releases id + owners; (2) `close_soon` schedules and registers its handle under
  the lock and the done-callback drops it, so `stop()` cannot miss one in flight;
  (3) `close_soon` during a running `close()` (and vice versa) joins the tracked
  handle instead of raising; (4) see `app.py`; (5) see the DELETE route above.
- `src/api/app.py` — mounts the tables router; `/tables` + `/lobby-hub` are
  account-style paths (no table lock, no default-table commit/presence, no
  playtest capture, never blocked by hold-play); the table-host account gets
  seat-layer host rights on its own table (`Identity.host`); after a successful
  admin block/delete/reset-password the middleware severs the account at every
  table before the response returns; persisted tables reopen after
  `register_default`; `app.state.hub` holds presence + hub chat; a WebSocket
  connecting while its table closes gets a clean 4404 (the closing check plus a
  guarded connect/first-send), and live table WebSockets touch hub presence.
- `src/api/seats.py` — `Member.account_id` persisted in the seats JSON, restored
  on load (old saves load as `None`); `Identity` carries the linked account;
  `join(name, account_id=...)` returns the existing member for that account (one
  account, one seat); `watch(..., account_id=...)`; `member_for_account` /
  `kick_account`.
- `src/api/routers/network.py` — `POST /lobby/join` links the logged-in account
  to the member it creates (only change there).
- `src/api/actor.py` — new `AccountOnly`/`require_account` dependency (401 without
  a login) for the hub/table routes; `tests/test_actor_guard.py` classifies it to
  `/tables` + `/lobby-hub` with no conflicting actor class. (Neighbour file: the
  guard needs the marker defined next to `AdminOnly`.)
- `+tests/test_tables_api.py` — the full flow above, incl. privacy/no-leak,
  delete rights, hand-over + empty-table close, re-join (second browser, double
  click), simultaneous creates/joins, off-loop creation, DELETE-uses-close_soon,
  block/reset/delete severing with live sockets, restart with a corrupt sibling
  save, hub chat limits/bound, online expiry on the injected `Clock`, nothing
  committed to the default table, a pre-ticket accounts DB opening, and local
  play without accounts unchanged.
- `tests/test_tables.py` — the five carried-over items (1)-(4) each with a test
  (item 5's test is in `tests/test_tables_api.py`).

Decisions taken where the ticket left room (test-covered): an emptied waiting
table closes; `GET /tables` lists only currently open tables to non-admins (the
admin still sees an unopened/corrupt persisted row); online = a table WebSocket
or hub visit within the last 60 s on the injected clock (no `time.time()` in
core; the hub clock is `create_app`'s `now`).

QA (this session, real output):

- `uv run pytest -q tests/test_tables_api.py tests/test_tables.py tests/test_accounts.py tests/test_accounts_api.py tests/test_actor_guard.py tests/test_network_game.py tests/test_public_mode.py tests/test_save_resume.py tests/test_chat.py`
  -> `580 passed in 204.97s` (first run: 16 `test_network_game` failures from the
  lobby-join edit treating the body as the HTTP request; fixed by taking a real
  `Request` parameter, rerun green — the 580 run above includes the fix).
- `uv run pytest -q tests/test_network_game.py` (after the fix) -> `68 passed`.
- `uv run ruff check <changed files>` -> `All checks passed!`
- `uv run mypy <changed files>` -> `Success: no issues found in 10 source files`
- Skipped, per the dispatch instructions: the full suite
  (`uv run pytest -q -n auto --dist worksteal --ignore=tests/engine`) — the
  orchestrator runs it. No off-limits file (core/engine/transactions/frontend)
  was touched; nothing committed.

### Anti-vacuity

Each production change was temporarily disabled by editing only my own file,
the named test was run and failed, then the change was restored exactly and the
green run above re-confirmed it:

- Privacy/invites: removed the `invited_account_ids` check from
  `TableMeta.visible_to` ->
  `test_create_list_join_visibility_and_private_table_does_not_exist_for_strangers`
  FAILED at `tests/test_tables_api.py:157`
  (`assert private["table_id"] in [t["table_id"] for t in _listed(bob)]`).
  Restored; green in the full QA run.
- Same seat/token on re-join: disabled the member reuse in both
  `routers/tables.py` join and `seats.py` `join(account_id=...)` ->
  `test_rejoin_returns_same_seat_and_token_from_second_browser_and_double_click`
  FAILED at `tests/test_tables_api.py:245`
  (`assert (again.json()["token"], again.json()["member_id"]) == (token, member_id)`;
  note disabling only the `seats.py` half still passed — the router reuse kept it
  green — so both halves were disabled for the proof). Restored; green.
- Severing: disabled the `sever_account_everywhere` call in the app middleware ->
  `test_block_reset_and_delete_kill_seat_tokens_and_sockets_at_every_table`
  timed out at `tests/test_tables_api.py:313` (`socket.receive_json()` — the
  socket was never closed after the block; pytest timeout dump, exit 1).
  Restored; green (single test `1 passed in 3.97s`).
- Close retry (item 1): made `_finish_close` always drop the pending table ->
  `test_close_timeout_can_be_retried_and_then_releases_id_and_owners` FAILED at
  `tests/test_tables.py:1744` (`assert pending is not None and pending.ctx is t2_ctx`).
  Restored; green in the full QA run.

### Attempt 2

Rework after both reviews (CHANGES_REQUESTED). Item by item:

1. Private gate moved into the shared `_resolve_access` in `src/api/app.py`:
   a private table's metadata is fetched (off-loop) for every gated request and
   only creator/host/invited/admin session accounts and holders of a valid
   seat/host/bot token of that table pass; everyone else gets the unknown-table
   answer (in public mode a credential-less caller still gets `unauthorized`, so
   private and missing stay indistinguishable). Test:
   `test_private_table_gate_covers_every_route_generated_from_the_app` sweeps
   every APIRoute of the app (generated from `app.routes`, >100 routes incl.
   `/state`, `/chat`, `/network/me`, `POST /lobby/join`) plus `/ws` (4404 for a
   logged-in stranger, 4401 for anonymous on private and missing alike), with
   invited/seat-token/host-token positives.
2. Session-only login: new `Identity.login_account_id` (cookie only);
   `require_account` (AccountOnly), `/account/me` (`routers/accounts.py`),
   hub `_account` and `NetworkMe.account` use it; `account_id` (linked seat
   account) stays for severing/presence. Test:
   `test_seat_token_alone_is_not_a_login_after_logout` (401 on `/tables`,
   `/account/me`, `/lobby-hub/online` with a seat token only, incl. the
   linked-token-on-default-table case; `/state` still 200 with the seat).
3. Hand-over fixed for host-never-seated (leave no longer requires a member),
   blocked host, deleted host (middleware captures host tables BEFORE the route
   — `ON DELETE SET NULL` — and passes them to severing; DB + in-memory host
   both updated/cleared) and sole-member block/delete closing the empty table.
   Tests: `test_host_handover_when_creator_never_seated_and_when_host_blocked_or_deleted`,
   `test_sole_member_blocked_or_deleted_closes_the_empty_waiting_table`.
4. Metadata row deleted only once the close really finished
   (`_schedule_meta_drop` re-checks pending); DELETE retries a timed-out close
   through the pending table. `GET /tables` filter fixed (entry-less tables —
   closing, pending or unopened — hidden from non-admins, shown to admins).
   Test: `test_delete_retry_after_timed_out_close`.
5. Empty-check + hand-over + close initiation under the target's game lock in
   leave and in `sever_account_everywhere` (kick also under the lock, sockets
   closed there before any table-close code can race). Test:
   `test_concurrent_join_cannot_sneak_onto_a_table_being_emptied` (join queued
   behind the leave gets 404, no token).
6. In-flight counting on the target: `/tables/{id}/*` counts on that table and
   collection `GET /tables` on every table (middleware in `app.py`); close_soon
   from such a handler still cannot deadlock (background close waits for the
   drain; handlers never await the handle). Test:
   `test_hub_handlers_count_in_flight_on_the_target_table`.
7. `reopen_persisted`: no saves root / no save files -> logged and skipped,
   never a fresh empty game; admin still sees the row. Test:
   `test_missing_save_at_restart_is_logged_and_skipped_never_recreated`.
8. No synchronous accounts-SQLite on the event loop: async hub routes use
   `_account_async`/`_visible_meta_async`/to_thread store writes, the gate
   fetches metadata via `to_thread`, severing and its middleware pre-capture
   run store work in `to_thread` (seat-registry mutations in async routes also
   run via `to_thread` under the game lock).
9. `MAX_OPEN_TABLES_PER_ACCOUNT = 3` (admins exempt) with a clear 422.
   Test: `test_open_tables_cap_per_account_admins_exempt`. The bounded
   auto-close of a never-seated waiting table is NOT implemented (open, noting
   it here): with the cap, three stale tables per account is the bound.
10. WS `except Exception` closes 4404 only when the table is closing, else logs
    (`src.api.app`) and re-raises. Test:
    `test_websocket_error_on_a_non_closing_table_is_logged_and_reraised`.
11. `build_server_app` (`src/api/__main__.py`) attaches the playtest watch to
    reopened tables too. Test: `test_reopened_tables_get_the_playtest_watch`.
12. Dead state API removed (`set_table_state`, `set_table_save_name`,
    `TABLE_STATES` in `src/api/accounts.py`; live state stays derived, saves
    are found by directory).
13. `ConnectionManager.close_for_account` replaces the router helper; leaving a
    started game no longer closes its sockets. Test:
    `test_leaving_twice_and_leaving_after_start`.
14. Hub chat rate limit `HUB_CHAT_RATE_LIMIT = 30` per account per 60 s sliding
    window on the injected clock (429), text stored raw. Test:
    `test_hub_chat_rate_limit_per_account_on_injected_clock` (also: leaving
    twice covered in the item-13 test).

Changed files (attempt 2): `src/api/app.py`, `src/api/routers/tables.py`,
`src/api/tables.py`, `src/api/seats.py`, `src/api/actor.py`,
`src/api/connection_manager.py`, `src/api/__main__.py`,
`src/api/routers/accounts.py`, `src/api/routers/network.py`,
`src/api/accounts.py`, `tests/test_tables_api.py`, `tests/test_tables.py`,
this ticket. No off-limits file touched (in particular no `src/core/**`,
`src/engine/**`, transactions, battle router, frontend, T-0870 files).

QA (this session, real output):

- `uv run pytest -q tests/test_tables_api.py tests/test_tables.py tests/test_accounts.py tests/test_accounts_api.py tests/test_actor_guard.py tests/test_network_game.py tests/test_public_mode.py tests/test_save_resume.py tests/test_chat.py tests/test_playtest_watch.py tests/test_presence.py`
  -> `660 passed in 265.07s`.
- `uv run ruff check <changed files>` -> `All checks passed!`
- `uv run mypy <changed files>` -> `Success: no issues found in 13 source files`
- Skipped per instructions: the full suite (orchestrator runs it). Nothing committed.

#### Anti-vacuity (attempt 2)

Each change temporarily disabled by editing only my own file(s), named test run
and failed, then restored exactly and re-run green:

- Private gate: `if False and meta...` in `_resolve_access` ->
  `test_private_table_gate_covers_every_route_generated_from_the_app` FAILED at
  `tests/test_tables_api.py:708` (`('GET', '/state', 200, ...)` — a stranger read
  a private table's state). Restored; green.
- Session-only login: `require_account` and `/account/me` back to
  `identity.account_id` -> `test_seat_token_alone_is_not_a_login_after_logout`
  FAILED at `tests/test_tables_api.py:784` (`assert 200 == 401` on
  `GET /account/me` with the linked seat token). Restored; green.
- Table cap: disabled the `open_count` raise ->
  `test_open_tables_cap_per_account_admins_exempt` FAILED (4th create 201, not
  422). Restored; green.
- Chat rate limit: limit raised to `10**9` in `HubState.post` ->
  `test_hub_chat_rate_limit_per_account_on_injected_clock` FAILED at
  `tests/test_tables_api.py:987` (`assert 200 == 429`). Restored; green.
- The four restored tests re-run together: `4 passed in 12.59s`.

### Attempt 3

Last rework round; simple central fixes, each item tested:

1. Durable closing: new `game_tables.closing` column (migration in
   `AccountStore.__init__` adds it to a pre-existing table; `mark_table_closing`)
   is set BEFORE the answer in DELETE, in leave-that-empties and in severing.
   `reopen_persisted` skips closing rows and drops them via `forget`
   (accounts row only; save files kept), public lists hide closing rows,
   DELETE retry still works through the pending table, and drop tasks are
   tracked in `HubState` and awaited by the app lifespan after `tables.stop()`.
   Tests: `test_deleted_table_stays_deleted_across_restart_even_after_timed_out_close`,
   `test_accounts_db_with_old_game_tables_schema_gains_closing_column`.
2. Cap made atomic (per-account `asyncio.Lock` in `HubState` around count +
   create) and charged to the CURRENT HOST for tables holding resources
   (open incl. finished, or pending-close): hand-over moves the charge and is
   never refused; the host of a finished table may delete it (new DELETE rule:
   creator pre-start, host if finished, admin anytime). Lockout check: a host
   at cap with finished tables frees a slot by deleting one (tested); a host
   of playing tables waits for them to finish, then can delete — no permanent
   lockout found, no question needed. Tests:
   `test_cap_counts_current_host_atomically_and_finished_games` (parallel
   creates at 2 charged -> one 201/one 422; hand-over moves the charge;
   finished counts; creator 403 / host 200 on the finished table).
3. No full-state load on the loop in our routes: `_phase_of`/`_phase_async`
   (to_thread) replaces `_started` in join/leave/delete/severing, `_view`
   runs via `to_thread` in async handlers, and the middleware no longer binds
   the default table's core context for account/hub paths (`_seat_identity`,
   `_revalidate_sockets`, `_humanize_error_detail` — binding loaded the
   default table's full state through the registry property on every hub
   request; the spy stack found exactly that). Test:
   `test_create_and_join_do_not_load_full_state_on_the_event_loop`.
4. Gate lookup order: seat/host/bot token short-circuits before any DB read;
   public tables use the in-memory visibility (`TableRegistry` map set at
   create/reopen, immutable after); only private+session (or unknown-to-memory)
   reads the DB. Test (spy on `get_table`):
   `test_gate_skips_metadata_lookup_for_seat_bot_and_public_tables`.
5. Last-member leave/sever clears the DB host too; severing a started table's
   host account clears the in-memory host. Test:
   `test_last_member_leaving_clears_host_in_db_and_started_host_delete_clears_memory`.
6. Severing: per-table try/log (one failure neither stops the others nor 500s
   the admin action), closing+pending tables included (kick persisted there),
   hand-over skips missing/blocked successor accounts. Tests:
   `test_severing_one_failing_table_does_not_stop_the_others`,
   `test_severing_covers_a_pending_table_so_the_token_is_dead_after_reopen`,
   `test_handover_skips_members_with_missing_accounts`.
7. Seat-token test strengthened: the DEFAULT-table token now also hits
   GET/POST `/tables` and GET/POST `/lobby-hub/*` (reverting only
   `require_account` fails it) — extended
   `test_seat_token_alone_is_not_a_login_after_logout`.
8. `test_admin_can_retry_a_timed_out_close`; admin deleting a missing-save row
   (extended `test_missing_save_at_restart_...`); `save_name` set on reopened
   contexts (asserted in the restart test).
9. Dead code removed: `_Handover.needs_close`, `TableMeta.state` (+ schema
   column), the double `close_for_account`, duplicate `id` fields on
   `TableView`/`OnlineEntry`. `uv run ruff check src tests` clean.

QA (this session, real output):

- `uv run pytest -q tests/test_tables_api.py tests/test_tables.py tests/test_accounts.py tests/test_accounts_api.py tests/test_actor_guard.py tests/test_network_game.py tests/test_public_mode.py tests/test_save_resume.py tests/test_chat.py tests/test_playtest_watch.py tests/test_presence.py`
  -> `670 passed in 174.16s`.
- `uv run ruff check src tests` -> `All checks passed!`
- `uv run mypy <changed files>` -> `Success: no issues found in 13 source files`
- Skipped per instructions: the full suite. Nothing committed.

#### Anti-vacuity (attempt 3)

Each disabled by editing only my own file(s), named test run and failed, then
restored exactly and re-run green (`3 passed` together):

- Durable closing: dropped the `mark_table_closing` call in DELETE ->
  `test_deleted_table_stays_deleted_across_restart_even_after_timed_out_close`
  FAILED (`assert marked_and_timed_out`, line ~1295). Restored; green.
- Atomic cap: replaced the per-account lock with `nullcontext()` ->
  `test_cap_counts_current_host_atomically_and_finished_games` FAILED
  (`race_statuses [201, 201] != [201, 422]`). Restored; green.
- Gate short-circuit: forced the lookup branch (`if True`) ->
  `test_gate_skips_metadata_lookup_for_seat_bot_and_public_tables` FAILED at
  `tests/test_tables_api.py:1461` (seated player's private-table request 404
  instead of 200). Restored; green.

### Attempt 4

Small closing fix only; nothing beyond this list changed:

1. Pending-close counting: `_seat_identity` counts hub requests on
   `entry(id) or pending_close(id)`; DELETE on a pending table skips the phase
   read (tolerant of the store finishing underneath) and a second DELETE while
   the first close drains joins it and answers 200; severing a pending table
   counts the request on that table around the kick, so the drain cannot shut
   the store under the persist (the kick cannot be silently lost).
   Tests: `test_hub_request_counts_in_flight_on_a_pending_close_table`,
   `test_severing_a_pending_table_counts_in_flight_and_clears_its_host`,
   and the draining-retry part of item 2's test.
2. Lock-out fixed: the current host and the creator may retry DELETE on a
   closing table, and whoever may retry sees it in their list marked
   `closing: true` (new `TableView.closing`); a mere member does not.
   Test: `test_handed_over_host_retries_closing_table_and_frees_cap_slot`
   (handed-over host at cap, timed-out/draining close, retry 200, slot freed).
3. `seats.resolve(..., prune=False)` for hub/account (and optional-static)
   paths in `_resolve_access`, so those requests never prune/persist the
   default table's seats on the loop; ordinary game routes unchanged.
   Test: `test_hub_and_account_requests_do_not_prune_default_table_spectators`.
4. Host ids agree after severing: pending tables clear the in-memory host and
   the DB host; started tables clear the DB host as well as memory.
   Tests: the sever-counting test above and the started-host extension of
   `test_last_member_leaving_clears_host_in_db_and_started_host_delete_clears_memory`.

QA (this session, real output):

- `uv run pytest -q tests/test_tables_api.py tests/test_tables.py tests/test_accounts.py tests/test_accounts_api.py tests/test_actor_guard.py tests/test_network_game.py tests/test_public_mode.py tests/test_save_resume.py tests/test_chat.py tests/test_playtest_watch.py tests/test_presence.py`
  -> `674 passed in 203.96s`.
- `uv run ruff check src tests` -> `All checks passed!`
- `uv run mypy <changed files>` -> `Success: no issues found in 13 source files`
- Skipped per instructions: the full suite. Nothing committed.

#### Anti-vacuity (attempt 4)

Each disabled by editing only my own file(s), named test run and failed, then
restored exactly and re-run green (`3 passed` together):

- Pending counting: counting target back to `entry(id)` only ->
  `test_hub_request_counts_in_flight_on_a_pending_close_table` FAILED
  (`assert 0 == 1` at `tests/test_tables_api.py:1926`). Restored; green.
- Prune skip: `prune=True` unconditionally in `_resolve_access` ->
  `test_hub_and_account_requests_do_not_prune_default_table_spectators` FAILED
  (`spectators() == []` after a hub request, line ~2035). Restored; green.
- Host retry: pending authorisation back to creator-only ->
  `test_handed_over_host_retries_closing_table_and_frees_cap_slot` FAILED
  (`assert 403 == 200` at `tests/test_tables_api.py:1841`). Restored; green.

### Attempt 5 (tests only)

`test_two_sockets_for_one_seat_keep_the_live_pointer` sometimes hung until
pytest-timeout killed it. Cause confirmed as suspected: leaving
`with client.websocket_connect(...)` sends disconnect and cancels the handler
at once, which can cancel its `finally` before it relays the "leaving"
presence, so the following `other.receive_json()` waited forever.

Fix (tests only, in `tests/test_tables.py`, the pattern from
`tests/test_presence.py::test_closing_a_seat_clears_its_pointer_for_the_others`):
`old.close()` explicitly with `wait_connections(2)` INSIDE its `with` block, so
its handler really finishes before the next step; `new.close()` with the
`leaving` message received on `other` INSIDE the `with` block, then
`wait_connections(1)`. Every assertion is as strong as before: closing the old
socket must send no leaving message (the next message received is the chat),
closing the last one must. No retries, sleeps or longer timeouts. Audited my
other socket tests in `test_tables.py`/`test_tables_api.py`: all read their
expected messages inside the `with`, so none needed the same fix.

QA (this session, real output):

- `test_two_sockets_for_one_seat_keep_the_live_pointer` 40 times in separate
  processes with `--timeout=25`: `ok=40 bad=0`.
- `uv run pytest -q tests/test_tables.py tests/test_tables_api.py tests/test_presence.py tests/test_tickets.py`
  -> `134 passed in 83.95s`.
- `uv run ruff check tests/test_tables.py` -> `All checks passed!`;
  `uv run mypy tests/test_tables.py` -> `Success: no issues found in 1 source file`.

Anti-vacuity: disabling the `not manager.has_player(...)` condition in
`src/api/app.py` (temporary edit, restored exactly; diff shows no residue)
made the test FAIL at `tests/test_tables.py:1677`
(`assert 'presence' == 'chat'` — closing the old socket wrongly relayed the
leaving presence ahead of the chat), then green again after restore.

### Closing note (orchestrator)

Closed by the user's decision although the last review said CHANGES_REQUESTED: its two rare findings (expired spectator kept
alive on hub / account paths, severing after the drain of a closing table) are carried over to T-0871, required before T-0837.
Full suite on the Attempt 4 code: 12566 passed, 112 skipped, 4 failed. Three need git-ignored images and pass in the main
tree. The fourth was the hang fixed in Attempt 5; it also hung on the code before T-0835 (11 of 75 runs, against 10 of 75).
After Attempt 5 (tests only): 15 of 15 runs green and 523 targeted tests passed; the full suite was not repeated.
