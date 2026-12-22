---
id: T-0871
title: Lobby leftovers - expired spectator frees the slot, blocking a player while a table closes always sticks
status: done
owner: builder
scope: backend
created: 2026-12-22
---

## Goal

A spectator who left long ago stops holding a spectator slot even if their tab still polls the lobby. An admin who
blocks or deletes an account always removes that player from the table's save, also when the table is closing.

## Context

- Both found by the closing review of T-0835 and reproduced there; the user chose to close T-0835 and fix them in this
  ticket, before any lobby screen exists (T-0837 depends on it).
- Spectator: hub and account paths call `seats.resolve(..., prune=False)` (`_resolve_access` in `src/api/app.py`), so
  that they never write SQLite on the event loop. `resolve` (`src/api/seats.py`) still matches a watcher past
  `SPECTATOR_GRACE_SECONDS` and refreshes `last_seen_at`, so the next game route no longer prunes it. The frontend sends
  `X-Seat-Token` on every request (`frontend/src/api/actorIdentity.ts`), so a stale tab keeps its slot forever.
- Severing: `_stop_table` (`src/api/tables.py`) waits for in-flight requests, then awaits `manager.close_all(...)`, then
  closes the store. Severing (`src/api/routers/tables.py`) that starts after the drain counts its request too late: the
  kick persists into a closed store, the log says `Severing account ... failed`, and the reopened save still accepts the
  removed account's token.

## Steps

1. `src/api/seats.py` - an expired spectator is not accepted and not refreshed when `prune=False`; still no write there.
2. `src/api/tables.py`, `src/api/routers/tables.py` - the final store close and severing exclude each other, so the kick
   is either saved before the close or applied to the save afterwards. No wait cycle between a close and a request.
3. `tests/test_tables_api.py` - one test per scenario below.

## Done when

- Observable behaviour: an expired spectator token sent to `/tables` or `/account/me` does not extend the spectator, and
  the next game request frees the slot; an active spectator is unaffected.
- Observable behaviour: severing during `close_all` (delayed in the test) leaves no `failed` log line, and after the
  table is reopened from its save the removed account's token is refused.
- Edge cases: a double DELETE during a close still answers 200; backend restart in the middle of a close; old saves load.
- Test: the new tests fail with each fix disabled (`### Anti-vacuity`).

## QA

```bash
uv run pytest -q tests/test_tables_api.py tests/test_tables.py tests/test_actor_guard.py tests/test_network_game.py tests/test_public_mode.py
uv run ruff check src tests
uv run mypy src/api/seats.py src/api/tables.py src/api/routers/tables.py tests/test_tables_api.py
```

## Out of scope

- Any frontend file, new lobby features, changing the spectator limit or grace time.

## Result

Changed files:

- `src/api/seats.py` — `resolve`: a spectator past `SPECTATOR_GRACE_SECONDS` is refused and not refreshed also when `prune=False` (hub/account paths); the entry is left in place (no store write on those paths) for the next pruning game request to drop. Active spectators refresh exactly as before.
- `src/api/tables.py` — `_stop_table` now claims the final close **under the game lock**: drain → acquire lock (bounded by the shared `close_timeout`) → re-check `in_flight == 0` → `close_all` + store close while holding it, releasing the lock before every re-drain so a queued request can always finish (no wait cycle). `Table.store_closed` marks a really-shut store; replaced `_wait_game_lock` with `_acquire_game_lock`.
- `src/api/routers/tables.py` — severing that loses the race (finds `store_closed` under the lock) applies `kick_account` to the reopened save file (`_kick_account_from_save`: fresh `SeatRegistry` over the saved seats meta, meta written back) and takes the closing/pending host-clearing branch; in-memory tables have no save to rewrite.
- `tests/test_tables_api.py` — two tests (below), on the injected `Clock`, no real timing sleeps for expiry (synchronisation polls only).

New tests:

- `test_expired_spectator_polling_hub_routes_does_not_extend_the_slot` — active spectator polls refresh on `/tables` + `/account/me`; past grace they neither refresh nor prune, and the next `/state` request frees the slot (401).
- `test_severing_during_table_close_all_sticks_in_the_reopened_save` — `close_all` delayed on an `asyncio.Event`; admin delete severing starts during it (live kick additionally held on a thread event); a double DELETE during the close answers 200; no `Severing account ... failed` log line; after reopening the table from its save the deleted account's token gets 401 on `/state`. Restart-mid-close and old-save loading are covered by the pre-existing suite (`test_deleted_table_stays_deleted_across_restart_even_after_timed_out_close`, `test_tables_survive_restart_...`, `test_accounts_db_with_old_game_tables_schema_gains_closing_column`), all green below.

### Anti-vacuity

- Spectator fix disabled in `seats.py` (expiry condition → `and False`, edit tool only): `test_expired_spectator_polling_hub_routes_does_not_extend_the_slot` FAILED — `assert watcher.last_seen_at == last_seen` (`assert 1000321.0 == 1000200.0`, `tests/test_tables_api.py:2075`). Restored: green.
- Sever fix disabled in `routers/tables.py` (`if table.store_closed:` → `if False:`, edit tool only): `test_severing_during_table_close_all_sticks_in_the_reopened_save` FAILED — `assert 'Severing account' not in caplog.text` (`tests/test_tables_api.py:2184`), with `Severing account 3 at table '...' failed` / `sqlite3.ProgrammingError: Cannot operate on a closed database` in the log. Restored: green (both new tests together: `2 passed`).
- Attempt 2, fix 1 disabled in `seats.py` (`_dropped(...)` → `return False`, edit tool only): `test_block_and_delete_after_completed_close_stay_dead_on_reopen` FAILED — `assert [200, 200, 200, 200] == [401, 401, 401, 401]` (`tests/test_tables_api.py:2270`); `test_load_state_file_of_older_save_drops_deleted_account_and_persists_it` FAILED — `assert 'Bob' not in ['Bob']` (`tests/test_tables_api.py:2313`). Restored: green.
- Attempt 2, fix 4 disabled in `tables.py` (release-before-re-drain removed, edit tool only): `test_late_counted_request_between_drain_and_claim_waits_for_the_close` FAILED — `assert (False, False, True, 1) == (True, True, False, 0)` (`tests/test_tables_api.py:2463`), log: close timed out waiting for 1 in-flight request. (The first disabled run deadlocked the test's own unbounded await of the late request and had to be killed; the test now bounds that wait so a broken close fails instead of hanging. Restored: green.)
- Attempt 3, fix 2 disabled in `seats.py` (try/except around the lookup removed, edit tool only): `test_account_check_error_through_load_state_file_keeps_everyone` and `test_account_check_error_at_startup_keeps_everyone_and_opens_the_table` FAILED — `sqlite3.OperationalError: accounts db gone` propagated out of load/startup. Restored: green.
- Attempt 3, fix 4 disabled in `app.py` (post-connect closing re-check removed, edit tool only): `test_websocket_registering_after_close_began_is_closed_4404_without_envelope` FAILED — `Failed: DID NOT RAISE WebSocketDisconnect` (`tests/test_tables_api.py:2854`; the envelope was sent instead). Restored: green.
- Attempt 3, fix 5 disabled in `connection_manager.py` (disconnect-before-close restored, edit tool only): `test_cancelled_close_all_keeps_the_socket_for_the_retry` FAILED — `assert 2 == 3` (`tests/test_tables_api.py:2924`; the cancelled socket was already forgotten). Restored: green.

QA (this session):

- `uv run pytest -q tests/test_tables_api.py tests/test_tables.py tests/test_actor_guard.py tests/test_network_game.py tests/test_public_mode.py` → `540 passed in 138.44s`
- `uv run ruff check src tests` → `All checks passed!` (re-run after the final edit)
- `uv run mypy src/api/seats.py src/api/tables.py src/api/routers/tables.py tests/test_tables_api.py` → `Success: no issues found in 4 source files`
- Skipped: none of the ticket QA. Frontend QA not applicable (no frontend files touched; parallel frontend changes in the tree are another builder's).

### Attempt 2

Both reviews reproduced holes in attempt 1 (sever after a completed close never saw the table; rewriting a closed save raced a reopen). Attempt 2 replaces the save-rewrite with a check on open:

- `src/api/seats.py` — `SeatRegistry` takes one optional `account_valid: Callable[[int], bool]` (exists and not blocked), stored at construction and applied inside `load()` on every path (constructor, and `load_state_file`'s `seats.load(...)` on the same instance): a saved member/spectator whose linked account is deleted or blocked is dropped with its token and seat tokens and the draft reseated — the same effect as `kick` — and the cleaned seats are persisted (`_save` once, also on the pre-existing host-token path). `account_id=None` entries are never touched; no check given = previous behaviour. Account ids are AUTOINCREMENT, never reused. Also the single `_spectator_expired` predicate now serves both `resolve` and `_prune_expired_spectators`.
- Wiring (the three load sites funnel through `load()`): `src/api/app.py` builds the account store first, defines `account_valid`, passes it to the default table's `SeatRegistry` and to `TableRegistry(account_valid=...)`; `src/api/tables.py` `_build_ctx` passes it to every created table's `SeatRegistry`. `src/api/context.py` needed no change: `load_state_file` calls `load()` on the already-wired instance (and its persist lambda already targets the swapped store), so 'Load game' of an older save is checked the same way.
- `src/api/routers/tables.py` — `_kick_account_from_save` deleted. Severing that finds `store_closed` skips the kick (no touched dead store, no `failed` log) and still closes sockets and clears the host. Live/pending tables keep today's kick.
- `src/api/tables.py` `_stop_table` — sockets now close **before** the lock claim, bounded by the shared `close_timeout` budget (`asyncio.timeout`), so a stalled socket close cannot hang a severing admin request queued on the lock; then the claim loop (release before every re-drain) re-checks `in_flight` under the lock and shuts the store. No socket can attach between the two: `ctx.closing` is set before draining starts and the WebSocket handler refuses attaches on a closing table (4404).

Known limit (password reset vs a closed store): severing by password reset keeps the account valid, so the check on open does not catch it. If a reset sever hits a table whose store is already closed, the seat stays in the save. Verified claim: in server operation such a table is not reopened by the server — every route-initiated close marks the accounts row `closing` before closing (delete/leave/sever-empty), and `reopen_persisted` drops `closing` rows at startup instead of reopening them. The seat can therefore only resurface if someone explicitly re-creates the table or Loads that save file — then the old seat token works again despite the new password. Live and pending tables still get the reset kick as before.

Tests (all deterministic — events/locks, no sleeps for timing; the only real-time waits are the bounded close budgets under test):

- (a) `test_block_and_delete_after_completed_close_stay_dead_on_reopen` — block and delete after a completed close, reopen twice: 401 every time.
- (b) `test_load_state_file_of_older_save_drops_deleted_account_and_persists_it` — deleted member dropped on `load_state_file`, token absent from the persisted save meta, probe 401.
- (c) `test_unlinked_and_active_members_keep_their_seats_on_reopen` — `account_id=None` member, active member and unlinked watcher all survive a reopen (200).
- (d) `test_late_counted_request_between_drain_and_claim_waits_for_the_close` — spy-lock hand-off queues the close first, a late counted request then blocks on the lock; close releases and re-drains, request finishes, store closes, lock free.
- (e) `test_close_times_out_on_a_held_game_lock_and_the_retry_works` — held lock: close times out (pending, store open and readable), retry after release succeeds.
- (f) `test_stalled_socket_close_does_not_block_severing_beyond_the_budget` — severing completes (200) while `close_all` is stalled; close times out within budget; retry after the stall finishes.
- (g) `test_severing_during_table_close_all_sticks_in_the_reopened_save` (adapted) — sever during close: no `failed` log, double DELETE 200, reopened token 401.

QA (this session):

- `uv run pytest -q tests/test_tables_api.py tests/test_tables.py tests/test_actor_guard.py tests/test_network_game.py tests/test_public_mode.py tests/test_accounts.py tests/test_accounts_api.py` → `599 passed in 198.70s`
- `uv run pytest -q tests/test_save_resume.py tests/test_save_migrations.py tests/test_save_story.py` → `21 passed in 6.34s` (save/load modules touching `load_state_file` paths)
- `uv run ruff check src tests` → `All checks passed!`
- `uv run mypy src/api/seats.py src/api/tables.py src/api/routers/tables.py src/api/app.py src/api/context.py tests/test_tables_api.py` → `Success: no issues found in 6 source files` (after a `Literal[True]` annotation fix in the spy lock; that test re-run green)
- Skipped: none. No frontend files touched.

### Attempt 3

- Batch lookup (1): `AccountStore.invalid_account_ids(ids)` in `src/api/accounts.py` — one connection, one SELECT for the given ids, returns deleted-or-blocked ids, `None` when the accounts table is completely empty (3), no ids → empty set without a query. `SeatRegistry`/`TableRegistry` now take that callable instead of the per-id check; `load()` scans the saved rows first and calls it **once**, only when at least one linked `account_id` is present.
- Failure policy (2): the invalid ids are resolved **before** `load()` mutates anything (pre-scan of the parsed blob). On `sqlite3.Error` the load logs a warning and keeps everyone (next open checks again); an empty accounts DB logs an info line and skips the check. Never a 500, half-load or skipped table from this check.
- WebSocket attach gap (4): `app.py` re-checks `ctx.closing` after `manager.connect(...)` (whose `accept()` await is the gap); a late-registered socket is disconnected and closed 4404 before any envelope is sent or the store touched.
- `close_all` bookkeeping (5): `ConnectionManager.close_all` now disconnects a socket only after its close completed or raised — a cancelled/timed-out close leaves it registered for the retry; a raised close (broken socket, vanished client via `_close`'s RuntimeError suppression) still removes it exactly once.
- Cleanup (6): the second `close_all` in `_stop_table`'s not-claimed branch deleted (budget already spent); docstrings/comments corrected in `tables.py` (module header, `_stop_table`, the attach comment) and `routers/tables.py` ("the kick above is the job").

Tests (deterministic):

- `test_spectator_with_blocked_or_deleted_account_is_gone_on_reopen` — spectator token 401 after reopen for block and for delete; spectators empty.
- `test_dropped_member_is_gone_from_the_reopened_draft` — dropped member's id absent from reopened draft owners (unlinked member kept).
- `test_account_check_error_through_load_state_file_keeps_everyone` and `test_account_check_error_at_startup_keeps_everyone_and_opens_the_table` — lookup raising `sqlite3.OperationalError`: load succeeds, everyone kept, token 200, table opened at startup.
- `test_empty_accounts_db_keeps_every_linked_seat` — fresh empty DB: member kept, "no accounts" logged.
- `test_lookup_runs_once_for_a_full_table` — counting wrapper: exactly one call with exactly the linked id set.
- `test_websocket_registering_after_close_began_is_closed_4404_without_envelope` — connect patched to flip `closing` during accept: 4404 disconnect, zero connections, no envelope.
- `test_cancelled_close_all_keeps_the_socket_for_the_retry` — fake sockets: cancel mid-iteration leaves 3 registered, retry closes each (raising/vanished sockets removed exactly once).
- `test_sever_on_a_store_closed_table_skips_the_kick_but_clears_host_and_sockets` — `_sever_at_table` called directly with `store_closed=True`: member retained in memory, host cleared, socket closed 4401, no error.

QA (this session):

- `uv run pytest -q tests/test_tables_api.py tests/test_tables.py tests/test_actor_guard.py tests/test_network_game.py tests/test_public_mode.py tests/test_accounts.py tests/test_accounts_api.py tests/test_save_resume.py tests/test_save_migrations.py tests/test_save_story.py tests/test_activity.py tests/test_activity_feed_cache.py tests/test_fleet_pool.py tests/test_http_audit.py tests/test_presence.py tests/test_ws_revalidate.py` → `910 passed in 223.49s` (the last six are every other module using `ConnectionManager`, found by grep)
- `uv run ruff check src tests` → `All checks passed!` (after an import-order fix in the test file; `tests/test_tables_api.py` re-run: `55 passed`)
- `uv run mypy src/api/seats.py src/api/tables.py src/api/routers/tables.py src/api/app.py src/api/accounts.py src/api/connection_manager.py tests/test_tables_api.py` → `Success: no issues found in 7 source files`
- Skipped: none. No frontend files touched. Left as-is per instructions: rotated seat links, password-reset limit, synchronous load I/O.
