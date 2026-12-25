---
id: T-0841
title: History of finished games - written by the server when a game ends, shown in the lobby
status: done
owner: builder
scope: mixed
created: 2026-12-21
---

## Goal

When a game ends, the lobby's history shows it: date, table name, players (nick, faction, final VP, place), the
winner and the number of rounds. A seat a bot finished for a player who never came back reads "bot (for <nick>)".

## Context

- Plan: `docs/plans/online-beta.md` (Implementation decision 6, Testing seams "History"). User decision
  2026-12-21: "bot (for <nick>)".
- Depends on T-0835 (tables metadata in `src/api/accounts.py`) and T-0840 (covered seats), T-0837 (lobby page).
- Game end: the winner and the epilogue live in the save's state (`src/api/web_game.py:38-48, 494-495`). Write the
  history row from the server when the table's game reaches its end, exactly once (idempotent on reload / replay /
  undo past the end).
- Only the server writes history - no route lets a client add or edit a row (old plan's rule,
  `docs/plans/PLAN_KONTA_LOBBY.md:27`).
- Read API: `GET /history` (my games + public tables' games), `GET /history/{id}`.
- `src/api/routers/history.py` already exists and is the in-game undo history - do not mix; new names below.

## Steps

1. `src/api/accounts.py` - `game_records` + `game_record_players` tables and queries.
2. `+src/api/game_records.py` - build a record from the finished state + table metadata + covered-seat info; write
   once per table.
3. `+src/api/routers/records.py` - `GET /history`, `GET /history/{id}`.
4. `src/api/tables.py` - call the writer when the table's game ends; table state -> `finished`.
5. `+tests/test_game_records.py` - finished game -> exactly one record (also after reload); covered seat reads
   "bot (for <nick>)"; no write route exists; private table records visible only to its players and the admin.
6. `+frontend/src/domains/account/HistoryPanel.tsx` + `+frontend/src/domains/account/HistoryPanel.test.tsx`, wired in
   `frontend/src/pages/LobbyPage.tsx` - list with winner highlighted (DS styling; designer may restyle later).

## Done when

- Observable behaviour: a finished game appears in the lobby history once, with the right players and winner.
- Test: `tests/test_game_records.py` and `HistoryPanel.test.tsx` pass.
- Guard: `tests/test_tables_api.py`, `tests/test_actor_guard.py` stay green.

## QA

```bash
uv run pytest -q tests/test_game_records.py tests/test_actor_guard.py
uv run ruff check src/api tests/test_game_records.py
uv run mypy src/api tests/test_game_records.py
cd frontend && npx tsc --noEmit -p tsconfig.app.json && npx vitest --run src/domains/account src/pages
```

## Out of scope

- Statistics, rankings, per-faction win rates.

## Result

### Risk list (tests in `tests/test_game_records.py` unless named)

| What can break | Test |
| --- | --- |
| Epilogue steps after the end write a second record | `test_finished_game_is_recorded_once_with_players_winner_and_rounds` |
| Server restart, "Load game" of the finished save | `test_reload_of_the_server_and_of_the_save_keeps_the_one_record` |
| Server dies between the last move and the record; game finished before this ticket | `test_game_that_ended_without_a_record_gets_one_at_the_next_start` |
| Undo past the end, redo, another end | `test_undo_past_the_end_and_a_new_end_leave_one_record_with_the_last_result` |
| A second game at the same table overwrites the first | `test_second_game_at_the_same_table_is_a_second_record` |
| Covered seat; player back before the end / only after it | `test_covered_seat_reads_bot_for_nick_...`, `test_player_who_returned_before_the_end_is_not_a_bot` |
| Host seat has no member entry, so no nick or account | `test_host_seat_without_a_member_entry_is_the_table_hosts_account` |
| Ties, a bot level with the winner, an eliminated player | `test_ties_share_a_place_and_an_eliminated_player_is_last` |
| Private game leaks: list, by id, invited non-player, no login, seat token only | `test_private_game_is_visible_only_to_its_players_and_the_admin` |
| Table or account deleted later | `test_record_outlives_its_table_and_a_deleted_account` |
| Accounts database fails while a move is made | `test_failing_history_never_breaks_the_move` |
| A client writes history | `test_no_route_writes_history` |
| Accounts database from before this ticket | `test_accounts_db_made_before_this_ticket_opens_and_takes_records` |
| Local play gets history rows | `test_default_table_has_no_history` |
| Panel: winner, empty list, failed read | `HistoryPanel.test.tsx`; mounted in the lobby: `LobbyPage.test.tsx` |
| `time.time()` in `core/` | no test: `src/core` is not changed |

### How it works

- A game is identified by table + save file, and its end by the history step with the `winner` Activity fact. The record is
  built from that step, so reload, redo and epilogue steps give the same record.
- **Undo past the end:** the record stays. When the game ends again, the same record (same id) takes the **last** result.
- The server checks after every announced change of a table (cheaply, see Attempt 2), and once per table at start-up.
- Equal VP share a place (1, 2, 2, 4); the winner alone is 1st. Eliminated players are last, without VP.

### Differences from the ticket

- The routes are `GET /lobby-hub/history` and `GET /lobby-hub/history/{id}`. `GET /history` is already the in-game undo history.
- "Once per table" is once per **game**: a table can start a new game, and the first result must not be lost.
- `state: finished` in the table list already existed (`_live_state`); nothing to add there.
- `src/api/app.py` changed for the router and for passing the account store to `TableRegistry`. `LobbyPage.test.tsx` got the new
  route in its fake server and one assertion.

### Changed files

`src/api/accounts.py`, `src/api/tables.py`, `src/api/app.py`, `+src/api/game_records.py`, `+src/api/routers/records.py`,
`+tests/test_game_records.py`, `+frontend/src/domains/account/HistoryPanel.tsx`, `+frontend/src/domains/account/HistoryPanel.test.tsx`,
`frontend/src/pages/LobbyPage.tsx`, `frontend/src/pages/LobbyPage.test.tsx`

### QA

- `pytest tests/test_game_records.py tests/test_actor_guard.py`: 398 passed.
- `pytest tests/test_actor_guard.py tests/test_tables_api.py tests/test_tables.py tests/test_accounts.py tests/test_accounts_api.py
  tests/test_seat_takeover.py`: 567 passed.
- `ruff check src/api tests/test_game_records.py`, `mypy src/api tests/test_game_records.py`: clean.
- `tsc`, `eslint` on the changed files: clean.
- `vitest --run src/domains/account src/pages`: 402 tests passed, but **2 suites fail to load**: `fxGeometryViews.test.ts` and
  `fxSheetsViews.test.ts` (`SyntaxError: Invalid or unexpected token`). This ticket does not touch them. They import
  `frontend/scripts/fx-*.mjs`, whose `#!` line ends in CRLF in this worktree and in LF in the main folder; that is the likely cause.
- Skipped: Playwright and full pytest (brief), `npm run build`. `graphify` has no graph in this worktree; callers were found with grep.

### Known limits

- A player kicked, or cut off by a password reset, before the end is no longer linked to the seat. The record shows the seat's name in
  the game, and a private game is then not in that player's list.
- A deleted account's nick stays in old records (the link to the account is cleared).
- Changing VP or the winner by God-Mode **after** the end does not change the record.
- Without a saves directory all games of a table share one record (the server always has one).
- The list has no paging (limit: see Attempt 2).

### Other solutions considered

- Writing from `StateService` at the commit: no extra state read, but it changes a file outside the scope. The listener reads the
  state once more per announced change (no longer true, see Attempt 2).
- Deleting the record on Undo: rejected, looking back at an old step would lose the result if the table is then closed.

### Anti-vacuity

Each production change was broken in its own file by a script that put the original back; no git commands were used.

| Broken | Failing test and line |
| --- | --- |
| Listener removed | 12 of 15 tests, `ValueError: not enough values to unpack (expected 1, got 0)` |
| No record at start-up | `..._gets_one_at_the_next_start`: the same error |
| Current step used instead of the end step | the same test: `assert ['Bob', 'Alice'] == ['Bob', 'bot (for Alice)']` |
| End identified by the current step | `test_covered_seat_...`: `assert ['Alice', 'Bob'] == ['Alice', 'bot (for Bob)']` |
| First result kept for ever | `test_undo_past_the_end_...`: `assert ['Alice'] == ['Bob']` |
| One record per table | `test_second_game_...`: `assert [['Alice']] == [['Bob'], ['Alice']]` |
| No visibility filter | `test_private_game_...`: `assert [{'id': 1, ...}] == []` |
| Cover ignored | `test_covered_seat_...`: `assert ['Alice', 'Bob'] == ['Alice', 'bot (for Bob)']` |
| Ties numbered in a row / eliminated left out | `test_ties_...`: the lists of places differ |
| Host seat ignored | `test_host_seat_...`: `ValueError: not enough values to unpack` |
| Errors not caught | `test_failing_history_...`: `sqlite3.OperationalError: disk full` |
| Table missing from the schema | `test_accounts_db_made_before_...`: `no such table: game_records` |
| Winner not highlighted | `HistoryPanel.test.tsx`: `expected 'LI' to be 'STRONG'` |
| Panel not in the lobby | `LobbyPage.test.tsx`: `Unable to find an element with the text: No finished games yet.` |

The "current step" case first stayed green, so `..._gets_one_at_the_next_start` was made stricter. Restored: 15 of 15 backend tests and
all 128 tests in `src/domains/account` + `LobbyPage.test.tsx` pass. `test_no_route_writes_history` and
`test_default_table_has_no_history` guard something that must stay absent, so there was no change to revert for them.

### Attempt 2 - reviews

**1. Cost of an ordinary move, and work off the event loop**

- `StateService.game_over` keeps whether the last commit had a winner. An ordinary move compares one value: no state read, no
  thread, no SQLite. After undo, redo, goto or a loaded save it is `None` (not known) and the state is read once, in the thread.
- When the game may have ended, `TableRegistry._record_soon` runs the whole job in a thread, under the table's game lock. An end step
  that is already recorded stops at one read-only query: no end state loaded, no record built, no write transaction. In the epilogue
  each step still costs one state read and the feed scan, off the loop.
- `src/api/state_service.py` is a new file in this ticket's scope: only the commit knows the winner without parsing the state again.

| What this opens | Handling | Test |
| --- | --- | --- |
| Undo, new game or table deletion during the write | They wait for the game lock; the job also counts as in flight, so a close drains it | `test_change_during_the_write_waits_and_the_record_is_of_the_end` (3 cases) |
| Undo that gets the lock before the write starts | Nothing is written: the game is not over; the next end writes | no own test; the job reads the state under the lock |
| Server stopped, or `close_timeout` passed, before the write ends | The scan at start-up writes it | `test_game_that_ended_without_a_record_gets_one_at_the_next_start` |
| Two tables ending together | Both writes run at the same time, the event loop stays free | `test_two_tables_ending_together_are_both_recorded` |
| The write fails | Logged, the move stands, the next change retries | `test_failing_history_never_breaks_the_move` |
| Ordinary move does extra work | Number of parsed states with and without the listener is equal | `test_ordinary_move_costs_nothing_extra` |
| Recorded end written again | One write for the end, epilogue, two undos and a redo | `test_recorded_end_is_neither_rebuilt_nor_written_again` |

The record now appears a moment after the answer to the last move, and other changes at that table wait while it is written.

**2. Eliminated players:** the label comes from the history step just before the elimination (the `eliminated` Activity fact), without
changes in `src/core`. A covered seat reads "bot (for <nick>)", a bot without a name "Bot". If the feed does not name the elimination
(old saves), the seat's own name is shown, else "Player". Test: `test_eliminated_covered_seat_and_eliminated_bot_keep_their_labels`.

**3. List limit:** the newest 100 games the account may see (`GAME_RECORDS_LIMIT`); hidden private games do not use up places, and older
games still open by id. Test with 101 records: `test_list_holds_the_newest_hundred_visible_games`.

**4. No winner fact in Activity:** `test_save_without_a_winner_fact_is_recorded_from_its_current_state` (`end_seq = 0`).

Left as they were, as asked: the kicked player and private games, the empty `save_name`, a bogus `winner_id` from God-Mode.

**Files changed in this round:** `src/api/game_records.py`, `src/api/tables.py`, `src/api/accounts.py`, `src/api/state_service.py`,
`tests/test_game_records.py`. No frontend change.

**QA:** `tests/test_game_records.py` 24 passed. Together with `test_actor_guard`, `test_tables_api`, `test_tables`, `test_accounts`,
`test_accounts_api`, `test_seat_takeover` and the root tests that use `StateService` (`test_activity`, `test_activity_feed_cache`,
`test_fleet_pool`, `test_http_audit`, `test_player_undo`, `test_reactions_combat`, `test_settle_label_classification`): 974 passed.
`ruff` and `mypy` clean. Skipped: vitest, `tsc`, `eslint` (no frontend change), full pytest, Playwright.

**Anti-vacuity** (same method as in the first round)

| Broken | Failing test and line |
| --- | --- |
| Cheap check removed / flag not set by a commit | `test_ordinary_move_...`: `assert 10 == 9` parsed states |
| Recorded end not recognised | `test_recorded_end_...`: `assert 4 == 1` writes |
| Write on the event loop | `test_two_tables_...`: `assert set() == {'Friday', 'Saturday'}` |
| No game lock | `test_change_during_the_write_...[undo]`, `[new game]`: `assert ['new game'] == ['recorded', 'new game']` |
| No game lock and not counted in flight | `test_change_during_the_write_...[delete table]`: `AssertionError: assert ['delete table'] == ['recorded', 'delete table']` |
| Step before the elimination ignored | `test_eliminated_covered_...`: `('Bob', 2) != ('bot (for Bob)', 2)` |
| Higher limit / oldest first | `test_list_holds_...`: `Left contains one more item: 'G0'` / `'G0' != 'G100'` |
| No fallback | `test_save_without_a_winner_fact_...`: `not enough values to unpack (expected 1, got 0)` |

All restored and green (the 974 above).

### Closing (orchestrator, 2026-12-25)

- Reviews on Muse Ember: round 1 CHANGES_REQUESTED (record written on the event loop, label of an eliminated seat, no limit of the list), round 2 both APPROVE.
- QA: pytest 462 passed (test_game_records, test_actor_guard, test_tables_api), ruff, mypy, tsc, eslint clean, vitest 128 passed (account, LobbyPage). Full pytest runs before the merge into main. Not run: Playwright.
- Open for the user: a player who was removed from a private table before its end does not see that game in the history.
