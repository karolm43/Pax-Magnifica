---
id: T-0895
title: Fix what the second code review found in seats, broadcasts and requests
status: done
owner: builder
scope: backend
created: 2026-12-23
---

## Goal

One sleeping laptop no longer slows the table down for everybody, a player who was thrown out stays out, a stranger cannot fill the
server's memory with one huge request, and a game that has just started cannot be deleted by accident. A saved test situation always
opens in its original state. Nothing changes for a normal player.

## Context

- Source: code review of 2026-12-23 (accounts, tables, connections). The director read every point below in the code; nothing was run.
  T-0884 closes seven other gaps in partly the same files and goes first. Line numbers are from 2026-12-23 and will have moved.
- **1. A slow client blocks the table.** `ConnectionManager._send` (`src/api/connection_manager.py:135-143`) awaits one client after the
  other with no limit. The map is sent inside the game lock: `commit_state`, `commit_steps`, `commit_map` (`src/api/commits.py:25-65`) call
  `ctx.broadcast_map()` (`src/api/context.py:400`) in the route, while `StateService.broadcast` only marks and `flush_broadcast` sends after
  the lock (`src/api/state_service.py:424-445`, `src/api/app.py:833-834`). `relay` (`connection_manager.py:167-193`) already sends to all at
  once with a timeout, but it may lose a message; a lost state or map message must not go unnoticed, so here a client that is too slow is
  dropped and reconnects.
- **2. Closing sockets.** `_close` (`:206-211`) ignores only `RuntimeError`, so another error ends `revalidate` (`:110-128`) half way: the
  stale flag is already cleared and the remaining expired sockets stay open. `close_for_account` (`:71-79`) waits for each socket with no limit.
- **3. A new seat link outlives its player.** `SeatRegistry.rotate` (`src/api/seats.py:797-801`) replaces the seat token but not
  `member.token`; `kick` (`:649-656`) removes only seat tokens equal to `member.token`. After a rotation, kick and account block leave the
  new link working. Check every place that compares the two tokens.
- **4. No limit on the size of a request.** Nothing in `src/api/` limits a body, `/account/login` included, and no login is needed. A body
  that arrives slowly is read by the route inside the game lock (`src/api/app.py:813-832`). `max_length` on a field is not enough: the
  whole body is in memory before it is checked. Bug reports carry a screenshot (`src/api/routers/bug_report.py:37`).
- **5. A table deleted in the moment it starts.** `DELETE /tables/{id}` reads the phase before it takes the game lock and does not check it
  again inside (`src/api/routers/tables.py:855-878`).
- **6. A spectator without an account.** `POST /lobby/watch` (`src/api/routers/network.py:638-641`) does not pass `account_id`, although
  `SeatRegistry.watch` takes it (`seats.py:583-590`) and `/lobby/join` passes it (`network.py:602`). Blocking the account does not remove
  the spectator.
- **7. A closed window nobody hears about.** `_game_lock` calls `settle_due` (`app.py:819`), which may commit a released card or an expired
  boost. When the route then refuses the request, nothing marks a broadcast and the others see the old window.
- **8. A test situation remembers the last game.** `post_lab_load` (`src/api/routers/lab.py:144-148`) opens the lab save itself, so play is
  written into it and the next "Try it" starts from the end of that play. The same happens with `state.db` of a bug report
  (`src/api/bug_reports.py:280-282`).
- **9. Half a seating** (from the review of T-0884). `SeatRegistry.bind` (`src/api/seats.py`, about 805-830) sets `host_seat`, `host_home` and seat tokens one by one and raises for an unknown member in the
  middle, so the memory differs from the saved file. Reachable through `POST /lobby/assign`. Check all members first (part of step 5).
- **Not a bug, user decision 2026-12-23:** the creator of a table keeps the full host rights during the game for as long as the user is
  testing. Do not change `table_host` / `sees_everything`.
- Guards: `tests/test_actor_guard.py`, `tests/test_ws_revalidate.py`, `tests/test_presence.py`, `tests/test_public_mode.py`. No
  `time.time()`; timeouts are constants that a test can shorten.

## Steps

1. `src/api/connection_manager.py`: `_send` reaches all clients at once, each with a time limit; a client that fails or is too slow is
   dropped and closed without anyone waiting for it. Closing never raises and never waits without a limit, in all three closing paths.
2. `src/api/context.py`, `src/api/commits.py`, `src/api/state_service.py`: the map is marked and sent after the game lock, like the change
   signal and after it. A route that runs outside the lock middleware must still get its map out.
3. `src/api/app.py`: when `settle_due` committed something, the change is broadcast whatever the route answers.
4. `src/api/app.py`: a limit on body size and on the time to receive it, before the game lock and before the route, also for a body
   without `Content-Length`. 1 MB by default; more only for the routes that need it (bug report: measure a real screenshot). Too
   large = 413, too slow = 408, both with a readable sentence.
5. `src/api/seats.py`: rotation keeps player and seat link together, so kick, block and table deletion end the new link too.
6. `src/api/routers/tables.py`: the phase is checked again inside the lock. `src/api/routers/network.py`: the spectator gets the account.
7. `src/api/routers/lab.py`, `src/api/routers/bug_report.py`, `src/api/bug_reports.py`: play on a fresh copy; the original file never changes and the copy does not
   show up as one of the user's saves.
8. A test for each point in the files named in `## QA`; new file `+tests/test_request_limits.py` for step 4.

## Done when

- With one client that never answers, a move returns and the other clients get the signal and the map within the time limit; the game lock is
  free while messages go out.
- One socket that fails to close does not keep another expired socket open.
- After rotate and then kick (and after rotate and then block) both the old and the new link answer 401.
- A body over the limit is refused before it is read to the end, with and without `Content-Length`; a slow body does not hold up another
  player's move; a bug report with a screenshot still works.
- A table whose game starts between the first check and the lock is not deleted by its creator.
- Blocking an account removes it as a spectator of a running game.
- An expired window is announced to the others even if the request that closed it was refused.
- Load, make a move, load again: the lab save and the bug report both stand at the original moment.
- `## Result` has `### Anti-vacuity` for every point.

## QA

```bash
uv run pytest -q tests/test_ws_revalidate.py tests/test_presence.py tests/test_network_game.py tests/test_tables.py tests/test_tables_api.py tests/test_accounts_api.py tests/test_public_mode.py tests/test_bug_report.py tests/test_lab.py tests/test_actor_guard.py tests/test_request_limits.py
uv run ruff check src/api tests
uv run mypy src/api tests/test_request_limits.py tests/test_ws_revalidate.py tests/test_tables_api.py
```

## Out of scope

- The host rights of the table creator (user decision above) and the seven points of T-0884.
- The look of any screen, new screens, the "Start from a situation" menu.
- The watchdog of a public server and the printed host link: the review named them, they are not faults.

## Result

### Risk cases (written before the first edit)

| # | What can break | Test |
| --- | --- | --- |
| 1a | One sleeping client delays the move, the other clients, or holds the game lock | `test_ws_revalidate.py::test_a_move_returns_while_one_client_never_answers` |
| 1b | A dropped client is not told: it wakes up, stays "connected" and misses everything (uvicorn sends nothing, not even a close, before the socket is writable) | `test_ws_revalidate.py::test_a_dropped_client_is_told_as_soon_as_it_reads_again` |
| 1c | A map marked outside the lock middleware is never sent, also while somebody who does not send holds the lock (`_record_soon`, join, severing) | `test_ws_revalidate.py::test_a_map_from_outside_the_lock_middleware_is_sent` |
| 1d | The pointer of a dropped player stays on the other boards | `test_presence.py::test_the_pointer_of_a_dropped_client_is_cleared` |
| 1e | The map is built after its table was closed (store shut) | `test_ws_revalidate.py::test_no_map_is_built_for_a_closing_table` |
| 2 | One socket that fails or hangs on close holds the others, in each of the three paths | `test_ws_revalidate.py::test_a_stuck_close_does_not_hold_the_others` |
| 3a | Rotate then kick / rotate then block: the old or the new link still works | `test_network_game.py::test_rotate_then_kick_ends_both_links`, `test_tables_api.py::test_rotate_then_block_ends_both_links` |
| 3b | Two rotations in a row, save and load in between, coming back by account after a rotation | `test_network_game.py::test_kick_after_two_rotations_and_a_reload`, `test_tables_api.py::test_rotate_then_block_ends_both_links` |
| 4a | Too large with `Content-Length`, without it, on `/account/login`, exactly at the limit | `test_request_limits.py` |
| 4b | A slow body holds the game lock or never ends | `test_request_limits.py::test_a_slow_body_does_not_hold_up_another_move` |
| 4c | A real screenshot report is refused; the bot's in-process requests break | `test_request_limits.py::test_a_report_with_a_real_size_screenshot_is_accepted`, `tests/engine` not run (bot moves in `test_seat_takeover.py`) |
| 5 | The game starts between the check and the lock; an admin still may; a finished game undone in between | `test_tables_api.py::test_a_table_that_starts_during_the_delete_stays` (the undone finished game has no test of its own: it is the same second check) |
| 6 | A blocked account keeps watching; the same account sits AND watches; a watch link of another account | `test_tables_api.py::test_block_removes_a_spectator_of_a_running_game`, `test_network_game.py::test_a_watch_link_belongs_to_one_account` |
| 7 | The request that closed a window is refused or fails: the others keep the old window | `test_network_game.py::test_an_expired_window_is_announced_by_a_refused_request` |
| 8 | Play is written into the original, twice in a row; the copy is listed as a save | `test_lab.py::test_the_lab_save_stays_original`, `test_bug_report.py::test_a_loaded_report_stays_original` |
| 9 | An unknown member in the middle leaves half a seating in memory | `test_network_game.py::test_a_refused_seating_changes_nothing` |
| all | Solo game on the user's own PC, bots | existing `test_api.py`, `test_network_game.py::test_local_mode_is_unchanged`, `test_seat_takeover.py` |
| 1f | A browser that leaves while it waits for the game lock makes the current move send under the lock (found while building) | `test_ws_revalidate.py::test_a_request_that_gives_up_waiting_does_not_open_the_lock_for_messages` |

### What was open

T-0884 closed none of the nine points. Point 2 was half closed by T-0840 (`revalidate` already survived a failing close); the time limit was missing in all three paths.

### What changed

1. **Slow client.** Messages go to all clients at once, 5 s each (`SEND_TIMEOUT`). A slower or broken client is dropped and closed with 1013, so the browser reconnects and reads everything again. The map is
   sent after the game lock, after the change signal; the order on the wire is now `changed`, `map` (the browser uses both only as "refetch").
2. **Closing.** The three paths close side by side and wait 2 s at most (`CLOSE_TIMEOUT`). A stuck close goes on in the background: uvicorn sends nothing to a client that does not read, so a cancelled close would leave a woken laptop
   "connected" and deaf. The pointer of a dropped player is still cleared for the others.
3. **Seat link.** `rotate` moves the member to the new token; the old link is dead for the lobby too, and coming back by account returns the new one.
4. **Body limits.** `_BodyLimit` is the outermost layer: 1 MB / 15 s, and 16 MB / 120 s for `POST /bug-report` only. 413 and 408 with a sentence. Measured: the largest real screenshot is 3.45 MB at 2560x1311, so a full 4K window is about
   8.5 MB, 11.4 MB as base64.
5. **Delete.** The phase is read again under the game lock; an admin and the retry of a closing table work as before.
6. **Spectator.** `/lobby/watch` links the account. A block now removes the member AND the spectator of one account (before, only the first one found); a watch token of another account counts for nothing.
7. **Closed window.** `settle_due` is announced (signal and map) whatever the route answers, also when it crashes.
8. **Test situations** run on a copy in the system's temp folder. The lab save and the report's `state.db` never change.
9. **Seating.** `bind` checks all members before the first change.

### Changed files

`src/api/{app,bug_reports,commits,connection_manager,context,seats,state_service}.py`, `src/api/routers/{bug_report,lab,network,tables}.py`, `+tests/test_request_limits.py`,
`tests/test_{bug_report,lab,network_game,presence,tables,tables_api,ws_revalidate}.py`.

Existing tests changed on purpose: the order `changed`, `map` in `test_presence.py`, `test_tables.py`, `test_network_game.py`; `test_cancelled_close_all_keeps_the_socket_for_the_retry` expects 1 instead of 3 registered sockets,
because sockets now close side by side and only the unfinished one stays.

### QA

- The pytest command of `## QA` with `-n 4`: 706 passed.
- `ruff check src/api tests`: clean. `mypy` (the command of `## QA` plus the other changed test files): no issues in 105 files.
- 20 neighbouring test files found by a search (`test_seat_takeover`, `test_game_records`, `test_http_audit`, `test_take_back_history`, `test_player_undo`, `test_save_resume`, ...): 579 passed.
- The new tests three times in a row: 32 passed each time.
- A real uvicorn on port 8199 with an in-memory game (throwaway script, limits shortened to 1 s and 1.5 s): a client that stopped reading cost one move 1.03 s and was dropped; the next move took 0.01 s; when it read again it got close code
  1013. 3 MB with and without `Content-Length`: 413. A move beside a slow body: 0.01 s, the slow one got 408.

Skipped: full pytest and Playwright (brief), `tests/engine/` (not named in `## QA`; the bot's requests pass through the new layer in `test_seat_takeover.py`).

**The backend needs a restart.** No frontend change, no new save field.

### Anti-vacuity

Old behaviour put back by editing the files, new tests run, then restored: round A 32 of 32 failed; after restoring, 32 passed.

| Point | Test | Failure without the change |
| --- | --- | --- |
| 1 | `test_a_move_returns_while_one_client_never_answers` | no send limit: `TimeoutError`; map sent in the route: `assert [True, False] == [False, False]` (lock held) |
| 1 | `test_a_dropped_client_is_told_as_soon_as_it_reads_again` | close cancelled at the limit: `assert None == 1013` |
| 1 | `test_a_map_from_outside_the_lock_middleware_is_sent` | map only marked: `assert [] == ['map']` |
| 1 | `test_a_request_that_gives_up_waiting_...` | flush without a promise: `assert [{'type': 'map', ...}] == []` |
| 1 | `test_no_map_is_built_for_a_closing_table` | `sqlite3.ProgrammingError: Cannot operate on a closed database.` |
| 1 | `test_the_pointer_of_a_dropped_client_is_cleared` | `assert [pointer] == [pointer, cleared]` |
| 2 | `test_a_stuck_close_does_not_hold_the_others` (3 paths) | no limit: `TimeoutError`; close cancelled: `assert None == 4401` / `1001` |
| 3 | `test_rotate_then_kick_ends_both_links` | `assert (200, 200) == (401, 200)` |
| 3 | `test_kick_after_two_rotations_and_a_reload` | the seat has `member_id=None` |
| 3 | `test_rotate_then_block_ends_both_links` | `assert [200, 200] == [401, 200]` |
| 4 | declared (3 routes), endless (3 routes) | `assert 400 == 413` |
| 4 | `test_the_limit_itself_is_allowed` | `assert 200 == 413` |
| 4 | `test_a_slow_body_does_not_hold_up_another_move` | `TimeoutError` (the move waits for the lock) |
| 4 | `test_a_client_that_leaves_in_the_middle_changes_nothing` | `assert (400, ...) == (None, '')` |
| 4 | `test_a_report_with_a_real_size_screenshot_is_accepted` | no limit: `assert 422 == 413`; the 1 MB limit for reports too: refused as too large |
| 5 | `test_a_table_that_starts_during_the_delete_stays` | `{"ok":true}` instead of 403 |
| 6 | `test_block_removes_a_spectator_of_a_running_game` | the spectator is still there, `account_id=None` |
| 6 | `test_a_watch_link_belongs_to_one_account` | the other account gets the same `member_id`; only the first role removed: the watch link still resolves |
| 7 | `test_an_expired_window_is_announced_by_a_refused_request` (refused, crashed) | `assert 'chat' == 'changed'` |
| 8 | `test_the_lab_save_stays_original` | the second load has `round_number` 7 |
| 8 | `test_a_loaded_report_stays_original` | `assert (7, 2) == (3, 1)` |
| 9 | `test_a_refused_seating_changes_nothing` | the registry differs after the refusal |

### Choices and open ends

- **Chat still goes out under the game lock** (`routers/chat.py:106`, `routers/promises.py:130`), outside this ticket's files. A sleeping client can hold the table there for 5 s, once, and is then dropped. Worth a small follow-up.
- A slow client: dropped, not skipped. Skipping is gentler for a bad line but loses a state message unnoticed.
- A stranger can still send many large reports at once (16 MB each, no login needed to start sending). A limit on parallel requests would be a new ticket.
- A table with a stuck socket now closes after 2 s instead of staying "closing" until the next try.
- A save in which a link was rotated BEFORE this fix does not know whose link it is: a kick does not end that one. A second rotation makes a new link, still without its player; seating the player again repairs it.
- Lab saves that were already played stay as they are; `uv run python -m tests.lab_build` rebuilds them. No bug report of the user has a `state.db` yet, so none is affected.
- If the server is killed, the last copy of a test situation stays in the temp folder.

### Attempt 2 - reviews

This part wins where it differs from the text above (the chat, the rotated links of old saves, how a 413 ends, the names in the code: `defer_broadcasts` is now `broadcasts_after`).

**Must**

1. **Links rotated before the fix.** `SeatRegistry.load` repairs a seat file of the old code (it lacks the new key `links_follow_members`), once, and only for a started game. The draft (the only way the browser seats people) and
   `host_home` say who sits where: that player takes over the seat's new link, so the seat is kept and kick and block end it. The old link is dead, also for the lobby. The host of a table is known only after the load, so that
   seat is repaired in `set_host_account`. An account blocked while the server was off loses the rotated link too. Without a draft (`POST /lobby/assign`, not used by the browser) nobody knows whose the link is: while a player
   lacks a seat, links that belong to nobody expire and the host sends new ones. Bots, the host's seat and invited LAN seats stay.
2. **One flush at a time.** A flush lock per table; a flush never waits for the game lock. `StateService.broadcasts_after(game_lock)` holds the game lock and the deferral together and ends both before the flush, so no other flush can touch
   the deferral of the request that holds the lock. In the version reviewed the promise was reset at the start of a flush, not at its end; now it cannot be reset by a flush at all.
3. **Timeouts.** The parts of one flush go out side by side, so a flush takes 2 + 5 s at most (was 2 + 5 + 5). `DEFAULT_CLOSE_TIMEOUT = CLOSE_TIMEOUT + SEND_TIMEOUT + 3.0`, still 10 s.

**Should**

4. **413 closes the connection** like 408. Tried on a real uvicorn first: closed at once, a client that is still sending gets a reset instead of the sentence (27 of 30 uploads). So the answer goes out at once, what still arrives is thrown away
   for at most 5 s (`REFUSED_BODY_TIMEOUT`), then the connection ends. After that 30 of 30 uploads (2, 20, 80 MB, with and without `Content-Length`) read the 413, and the next request on a new connection worked every time.
5. **Chat and promises** go out with the flush, after the map, in the order they were written (`StateService.broadcast_message`).
6. One close per socket at a time; the pointer test drops the client through a stuck send; the host is read again under the lock.

**Changed files, in addition:** `src/api/tables.py` (the close timeout), `src/api/routers/{chat,promises}.py`. Existing tests changed: `test_cancelled_close_all_keeps_the_socket_for_the_retry` expects one close call for the stuck socket (the
retry joins it); `test_only_creator_before_start_or_admin_may_delete` waits for the row to go. That one failed once in this round: the admin also sees a closing table until its row is removed in the background. The same race
is in the committed code (shown on a copy of `HEAD` with a slowed row removal).

**New risk cases**

| What can break | Test |
| --- | --- |
| An old file: kick, a second restart, the other seats, the bot, the host | `test_network_game.py::test_a_link_rotated_by_the_old_code_is_repaired_and_ends_with_a_kick` |
| An old file at a table with accounts: host and guest, blocked during the game and while the server was off | `test_tables_api.py::test_links_rotated_by_the_old_code_end_with_a_block` |
| An old file without a draft; invited LAN seats | `test_network_game.py::test_old_links_without_a_known_owner` |
| A NEW file is "repaired" and a waiting guest gets a friend's link | `test_network_game.py::test_only_files_of_the_old_code_are_repaired` |
| A second move during a stuck send; the newest map last; nothing under the lock | `test_ws_revalidate.py::test_a_second_move_during_a_stuck_send_brings_the_newest_map_last` |
| The end of one flush ends the deferral of the next move | `test_ws_revalidate.py::test_the_end_of_one_flush_does_not_open_the_lock_of_the_next_move` |
| A table closes during a stuck flush | `test_ws_revalidate.py::test_a_table_closes_during_a_stuck_flush` |
| Chat: lock and order | `test_ws_revalidate.py::test_chat_lines_go_out_after_the_lock_and_in_order` |

**QA:** the pytest command of `## QA` with `-n 4`: 721 passed. The same 20 neighbouring files: 579 passed (before the last edit, which changed one test only). `ruff` and `mypy` clean. The new tests with all of `test_ws_revalidate.py` and
`test_presence.py`: green three times in a row. Skipped as before: full pytest, Playwright, `tests/engine/`. The backend needs a restart. The seat file has one new key; the old code ignores it.

#### Anti-vacuity, attempt 2

Two rounds, the edits always finished before the run; 19 failing cases, all green after restoring.

| Point | Change undone | Failure |
| --- | --- | --- |
| 1 | no repair on load | `assert ('p2', None) == ('p2', 'm62e61b31')`; `assert (200, 200) == (401, 200)` (host, guest); blocked while off: `assert (401, 200) == (401, 401)`; no draft: the rotated link still opens p2 |
| 1 | no revoke for a dropped host | `assert (401, 200) == (401, 401)` |
| 1 | new files repaired too | the friend's link belongs to the waiting guest |
| 2 | no flush lock | the last map is the first move's map |
| 2 | a flush ends the deferral | `assert ['map', 'map', 'chat'] == ['map']` |
| 3 | a close timeout shorter than a flush | `assert 7.0 < 3.0` |
| 4 | closed at once / no `Connection: close` | `assert 0 > 1` / header missing (3 routes) |
| 5 | chat sent in the route | `assert not True` (game lock held) |
| 6 | a second close | `assert (2, 1001) == (1, 1001)`, `assert (2, 1013) == (1, 1001)` |
| 6 | host not read again | `{"ok":true}` instead of 403 |
| 6 | pointer of a dropped client not cleared | the clearing message is missing |

**Open ends**

- `promises.py` uses the same call as the chat; it has no lock test of its own (`test_promises.py` covers the signal).
- A player whom the OLD code kicked after a rotation is gone from the seat file, so that link looks like an invitation and stays. Rotating the seat once ends it. If the draft had already given that seat to a waiting guest, the repair
  ties the link to that guest.
- The part of the first list about chat under the lock is done; the parallel large reports remain open.

### Attempt 3 - reviews

This part wins where it differs from the text above.

**Must**

1. **No lost flush** (`state_service.py`). A request marks its signals while it holds the game lock. When it lets go, they move into the outbox of the table at once, together with `current_seq` (the store is certainly open then). A flush empties the outbox
   inside the flush lock. Two steps, because a queued flush would otherwise take the signals of the move that holds the game lock right now. The sending is a task the service keeps (`_flushes`); the request only waits for it, so a
   cancelled request is still announced. All parts of a flush run to the end before the next one starts. A part that fails is logged and goes out with the next flush; a failing listener is logged too. Nothing of this changes the
   answer of the request or its own error.
2. **Host link in an old file** (`seats.py`). The repair has two steps. The guests are repaired at load. The host's part and the expiry of unknown links run once the host is known: at a table of the hub in `set_host_account` (also when it says
   "nobody"), on a LAN server at the end of the first load. `links_follow_members` is `false` in the file until then, and `lost_accounts` names the dropped accounts that had no seat, so an interruption loses nothing.
   a) The host's link dies when that account was dropped at load, however many others wait without a seat; also when the account was deleted, where the database names no host any more. b) The next start finishes an interrupted repair.
   A LAN file is finished at the first start, so new invitations survive the next one.

**Small**

3. The retry of a table close asks for the host under the lock (`may_retry`).
4. Docstrings: no order inside one flush; an unused invitation can expire together with a rotated link when there is no draft; the close timeout covers one flush, a second queued one can need the retry.

**One line outside the list:** `src/api/tables.py` passes `account_table=True` to the seat registry of a hub table. Without it the registry cannot tell a LAN server from a hub table whose host is not named yet.

**Tests:** `test_a_cancelled_move_is_still_announced`, `test_a_failing_part_of_a_flush_stops_nothing_else` (map, listener, revalidate), `test_the_end_of_one_flush_...` now also has a queued flush, `test_a_lan_file_is_repaired_once`,
`test_a_repair_that_was_interrupted_goes_on_at_the_next_start` (host fine, host blocked), `test_links_rotated_by_the_old_code_end_with_a_block` (now with a third account waiting without a seat, and with a deleted account),
`test_a_former_host_does_not_retry_a_close`. The chat test no longer checks an order inside one flush.

**QA:** the pytest command of `## QA` with `-n 4`: 731 passed. The same 20 neighbouring files: 579 passed. `ruff` and `mypy` clean. The new tests three times in a row: green. Skipped as before: full pytest, Playwright, `tests/engine/`; the real
uvicorn check was not repeated, `_BodyLimit` and the sockets did not change. The backend needs a restart.

#### Anti-vacuity, attempt 3

Two rounds, the edits always finished before the run; 13 failing cases, all green after restoring.

| Point | Change undone | Failure |
| --- | --- | --- |
| 1 | the request sends itself, no kept task | `{'type': 'changed', 'seq': 2}` never arrives |
| 1 | a failed part is not kept | `assert {'chat'} == {'chat', 'map'}` |
| 1 | the first error ends the flush | `RuntimeError: no map`, `RuntimeError: no seats` in the request |
| 1 | a listener may raise | `RuntimeError: no bot` in the request |
| 1 | signals taken inside the flush lock without the outbox | the chat of the move that holds the lock goes out early |
| 2a | the host's link of a dropped account stays | `assert (401, 200) == (401, 401)` (blocked, deleted) |
| 2b | the key says "done" at load | `assert True is False` (2 cases) |
| 2b | the dropped accounts are not in the file | the blocked host's link still opens p1 |
| 2 | a LAN file is never finished | the rotated link still opens p2 |
| 3 | the retry uses the first row | `assert 200 == 403` |

**Open ends**

- A part that failed waits for the next change at the table; there is no timer that tries again.
- If the host's account was deleted AND an admin had sent a new link for that seat before the update, that link dies too; the admin sends another one.
- The two open ends of attempt 2 stay: links of players the old code had already kicked, and many large reports sent in parallel.

### Closing (orchestrator, 2026-12-25)

- Built on Opus High; reviews on Muse Ember: round 1 both CHANGES_REQUESTED (links rotated before the fix, overlapping flushes, timeouts), round 2 one APPROVE and one CHANGES_REQUESTED (a flush lost on cancel, the host's link in an old file), round 3 both APPROVE.
- QA: pytest 731 passed, ruff and mypy clean. Full pytest runs before the merge into main. Not run: Playwright, a real Funnel. The check of the 413 on a real uvicorn is the worker's.
- Left open, in the backlog: links of players the old code had already kicked, many large bug reports sent in parallel.
