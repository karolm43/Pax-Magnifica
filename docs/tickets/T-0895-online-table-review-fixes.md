---
id: T-0895
title: Fix what the second code review found in seats, broadcasts and requests
status: open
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
