---
id: T-0932
title: Online tables - a removed host loses the host's rights, a bot takes the seat of a removed player, and no passes leak
status: done
owner: builder
scope: mixed
created: 2026-12-25
---

## Goal

A host who is removed from a running game no longer controls it and no longer sees all cards; the next person at the table hosts. When a player is removed or blocked in a running game, a bot plays their seat, as after a lost connection,
so the game goes on. A solo or training game is not announced as an open network lobby. A spectator is not offered moves. While a Sabotage waits for an answer, nobody learns who passed before.

## Context

From the backlog (T-0895, T-0915, T-0920, T-0921, T-0927), read in the code on 2026-12-25, not reproduced. Line numbers are of `main` before T-0921 is merged: check them first. T-0921 already stops an admin from removing the host or a seated player of a
running game and ends the host rights of admins; the points below stay.

1. **A removed host.** `SeatRegistry.kick` (`src/api/seats.py:787`) and `post_lobby_kick` (`src/api/routers/network.py:653`) leave `host_account_id` and the host in the accounts database. `src/api/app.py:668-678` then gives the account `host=True`
   without a seat, and `Identity.sees_everything` (`seats.py:72`) sends the full state.
2. **A blocked host in a running game.** `_sever_at_table` (`src/api/routers/tables.py:555-568`) clears the host and names nobody ("No hand-over after the start"). `_handover` (`:433`) does this before the start and already skips blocked accounts.
3. **The seat of a removed player.** `SeatTakeover._kicked` (`src/api/seat_takeover.py:180`) takes such a seat out of the clocks and of the cover loop, so nobody plays it. `docs/rules/R65.md` 65.10 says so ("no cover, no return").
   **Changed by the director on 2026-12-25 and told to the user**: it is covered like the seat of a disconnected player; it is still not given back to the removed person. Fix R65.10 first.
4. **Spectator.** `frontend/src/hooks/useViewerSeat.ts:30-34` falls back to the first human seat, so `MapTile.tsx` offers "Activate system". The server refuses (403), so this is only the screen. Pattern: `useDeskPlayer.ts:50`. Other callers
   (`GameScreen/Seats.tsx:40` and more) use the seat only to turn the board and must keep that.
5. **Solo and training.** `StartScreen.tsx:97-140`, `trainingGame.ts:117-136` and `useLobbyRoom.ts:494` start the game and leave `seats.network` on (`network.py:431`); `POST /lobby/close` and `lobbyActions.close` (`useLobby.ts:161`) exist. The menu
   says "Network lobby open", the LAN list shows the game, and with `--no-bots` nobody can answer for a bot seat. Care: outside network mode web-data is not projected strictly, so simply closing the lobby may send the bots' hands to the browser.
6. **Passes.** `redact_reaction_windows` (`src/core/visibility.py:229`) filters `held_play.passed` but sends `held_play.counter.held_passed` (filled in `card_hold.py:627`) to everybody (RULES 54.11). Look at the other fields of the counter as well.
7. **Projection without players.** `visibility.py:112` and `:162` do not call `redact_reaction_windows`.
8. **Guard without a caller.** `src/core/player_fields.py:90` `assert_classification_complete` runs nowhere; `breakthrough_flipped` and `ground_ship_pool` are in no list (both are public today).
9. **Bug reports in parallel.** One report may have 16 MB (`REPORT_BODY_LIMIT`, `app.py:283`), but any number may arrive at once.
10. **Old docstrings.** `src/api/routers/game.py:138` and `src/api/web_data.py:267` say that a local game without a viewer is shown from the active player's side; it is the only person's side.

Guards: `tests/test_actor_guard.py`, `tests/test_activity.py`.

## Steps

1. `docs/rules/R65.md` 65.10 and `docs/rules/R44.md`: the new rule of point 3 and who hosts after the host is gone.
2. `src/api/seats.py`, `src/api/routers/{network,tables}.py`: removing or blocking the host of a running game hands the table over through the one `_handover`; without a successor nobody is host. A removed account has no host rights on any route.
3. `src/api/seat_takeover.py`: the seat of a removed player gets the usual grace and cover. It never returns to the old link; a person whom the host seats there again gets it back as today. `tests/test_seat_takeover.py::test_kicked_uncovered_seat_is_never_covered` states the old rule and changes.
4. `frontend/src/hooks/useViewerSeat.ts` or its callers: a spectator is offered no action. No change of the way the board is turned.
5. Solo and training: choose the smallest way that gives the behaviour in `## Done when`, and say in `## Result` why. A public server (`--public`) never leaves network mode.
6. `src/core/visibility.py`: points 6 and 7, tested on projections of every seat and of a spectator.
7. `src/core/player_fields.py`: sort in the two fields; one test calls the guard.
8. `src/api/routers/bug_report.py`: a small limit on reports handled at the same time, with a clear answer to the next one. Point 10 on the way.

## Done when

- The host of a running game is removed and, in a second case, blocked: the next person hosts, and the old account gets no hidden card from any route or socket.
- A removed and a blocked guest: after the grace a bot plays the seat, Activity says so, the old link stays dead.
- A solo and a training game after the start: not in the LAN list, the menu does not say that a lobby is open, a reload of the page finds the game, and the browser receives no more of the bots' cards than before this ticket. With `--no-bots` the person can answer for the bot seats.
- A spectator sees no "Activate system" on anybody's turn; a player does on their own.
- With a Sabotage waiting for Instinct Training, two players who passed and one who did not look the same to everybody else.
- `## Result` has the list of risk cases (`docs/tickets/README.md`, `### Wider checks`) and `### Anti-vacuity`.

## QA

```bash
uv run pytest -q tests/test_seat_takeover.py tests/test_network_game.py tests/test_tables_api.py tests/test_visibility.py tests/test_card_hold.py tests/test_bug_report.py tests/test_actor_guard.py tests/test_activity.py
uv run ruff check src tests
uv run mypy src tests
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/hooks src/domains/setup src/domains/map src/pages
npx vitest --run src/hooks src/domains/setup src/domains/map src/pages
npx playwright test e2e/solo-game.e2e.ts e2e/network-game.e2e.ts
```

## Out of scope

- The two-browser test of the online beta (T-0844), the look of the lobby, the limits of login and request size.

## Result

### Risk cases (listed before coding)

| Case | What can break | Test |
|---|---|---|
| Moment of the removal | between "seat gone" and "next host named" the old login is a host without a seat and gets every card | `test_tables_api.py` |
| Successor without a seat | the new host sees every card of a game they do not play | `test_tables_api.py` |
| The old host's seat gets a new link | its next owner becomes host through `host_seat` | `test_tables_api.py` |
| Save and load | an older save names the former host's seat as the host's seat | `test_tables_api.py` |
| Restart of the server | the host is in the accounts database, the seats are in the save file; clocks of absent seats live in memory | `test_tables_api.py` (host); a clock starts anew, as for a disconnected player |
| Reconnect with the old link | the seat goes back to the removed person | `test_seat_takeover.py` |
| Second tab | an open socket of the old link still counts as present and stops the clock | `test_seat_takeover.py` |
| Last person removed | bots play on without a person | `test_seat_takeover.py` (pause of 65.10) |
| The host gives the seat to somebody again | the bot keeps it | `test_seat_takeover.py` |
| Spectator | sees passes, or is offered a move | `test_visibility.py`, `MapTile.activation.test.tsx` |
| Public mode | a solo game leaves network mode and opens the server | `test_network_game.py` |
| LAN mode with a guest or a spectator | a real network game disappears from the list | `test_network_game.py` |
| Solo with bots | leaving network mode sends the bots' hands to the browser | `test_network_game.py` |
| `--no-bots` | nobody can answer for a bot seat | `test_network_game.py` |
| Restored window after Instinct Training | the passes of the first window come back wrong | existing `tests/factions/test_xxcha.py` |
| Bots | a bot's own projection loses its pass | `test_visibility.py` (every seat keeps its own) |

### What changed

1. **Host gone** (points 1, 2): host rights end in memory and in the accounts database BEFORE the seat goes (`tables._end_host_rights`),
   then the one `_handover` names the next person, in a running game only somebody with a seat. `SeatRegistry._seat_host` moves
   `host_seat` / `host_home` along, also after "Load game". `/lobby/kick` of the host by themselves uses the same way (`remove_host`).
   A removed creator can no longer invite. A table without a host counts against its creator's table limit, otherwise removing
   oneself would give unlimited open tables.
2. **Removed player** (point 3): a seat without a valid link counts as absent (`connected_human_ids`), so grace, pause, cover and
   Activity are the ones of a disconnected player. This also covers a human seat that never had a link.
3. **Spectator** (point 4): `MapTile` offers only "System details"; `TacticPool` gives no token to drag. `useViewerSeat` is unchanged.
4. **Solo and training** (point 5): no change in `trainingGame.ts`, `useLobbyRoom.ts` or `StartScreen.tsx`. Closing the lobby would switch
   to local mode, where `/state` and the socket carry the full state, bots' hands included, and the bots would no longer stop when the
   person leaves. So the game stays in network mode and only stops being advertised (`_solo_running`: `/lobbies`, UDP, `/network/me`
   `lobby_open` for the menu). Without a bot runner (`--no-bots`) `POST /lobby/seat` closes the lobby of a solo game: answering for the
   bot seats needs local mode, and there the person sees their cards.
5. **Passes** (points 6, 7): `counter.held_passed` keeps only the viewer's own pass; the other counter fields are public. A state without
   players goes through the same redaction.
6. **Guard** (point 8): called by a test. It found 14 unsorted fields, not 2; all are open on the table and were sent to everybody already.
7. **Bug reports** (point 9): 3 at the same time, the next gets 429 "Try again in a moment". Counted in `app._BodyLimit`, because the body is in
   memory before the router runs. Point 10: docstrings.

Outside the row of the ticket, one or two lines each: `MainMenu.tsx`, `useNetworkMe.ts`, `TacticPool.tsx` (a caller of `useViewerSeat`).

### QA (worktree, 2026-12-25)

- `pytest -n 2` on the eight files of `## QA`: 957 passed. Then two type annotations in tests; the touched tests again: 3 passed.
- `ruff check src tests`: clean. `mypy src tests`: no issues in 929 files. `tsc`: no errors. `eslint` on the four folders: exit 0.
- `vitest --maxWorkers=2` on the four folders: 1006 tests passed, 2 suites do not load: `fxGeometryViews.test.ts`, `fxSheetsViews.test.ts`
  (`SyntaxError`). Not from this ticket: `frontend/scripts/fx-sheets.mjs` has CRLF after its shebang in this worktree, LF in the main folder.
- Earlier with `-n 4`, also `test_lobby_discovery`, `test_request_limits`, `test_public_mode`, `test_game_records`, `test_tables`, `test_xxcha`: two
  failures. One was the test of the old rule. `test_sole_member_blocked_or_deleted_closes_the_empty_waiting_table` failed once under load (it
  looks right after a background close), then passed 3 times alone and in the final run.
- Skipped, left to the orchestrator: Playwright, full suites. The E2E server runs without bots, so its solo games are now local after the start.

### Anti-vacuity

Each change was switched off by an edit, the tests were run, the change was put back; the final run above is the green one.

| Switched off | Failing test and assertion |
|---|---|
| host rights end before the kick | `test_next_person_hosts...[removed, blocked]`: `[2, 2] == [None, None]` |
| hand-over in a running game | the same: `(None, None, None, None, None) == (3, 3, 3, 'p2', 'p2')` |
| only a seated successor | `test_without_a_seated_successor_nobody_hosts`: `(4, 4, 4, None, None) == (None, ...)` |
| `_seat_host` | the same: `(None, None, None, 'p1', 'p1')`; `test_an_older_save_gives_a_former_host_no_rights`: `('p1', True) == ('p1', False)` |
| invitation only at the table | `test_next_person_hosts...[removed]`: `200 == 403` |
| hostless table counts for its creator | `test_removing_oneself_does_not_free_a_table_slot`: `201 == 422` |
| cover of a removed seat (old rule back) | `test_removed_seat_is_covered...`, `test_a_bot_plays_on_for_a_guest_who_is_gone`: not covered |
| an open old socket counts as absent | `test_removed_seat_is_covered...[still open]`, `test_removed_seat_waits_while_nobody_is_connected` |
| `held_passed` filter | `test_passes_behind_a_waiting_sabotage_are_private` (all 6 viewers): `['p3', 'p4'] == []` |
| redaction without players | `test_a_state_without_players_is_redacted_too`: `(['p4'], ['p3']) == ([], [])` |
| one field unsorted | `test_every_player_field_is_public_or_private`: `ValueError: ... ['ground_ship_pool']` |
| `_solo_running` | both solo tests: `[True, True, True] == [False, False, False]` |
| closing without bots | `test_solo_game_without_bots...`: `(True, False, True) == (False, False, True)` |
| report limit | `test_only_a_few_reports...`: `(200, '') == (429, ...)` |
| `MapTile`, `TacticPool`, `MainMenu` | the spectator test (menu, then token) and "Local server" |

`test_public_server_stays_in_network_mode...` and `test_game_with_a_guest_stays_listed...` guard behaviour that did not change.

### Open questions

1. (Answered by the user on 2026-12-25, done in Attempt 2, point 1.) **The former host knows everybody's links.** `GET /network/seats` shows a host all seat links. After the removal such a link still works in a
   browser without a login, with the hand of that seat, until the new host makes a new one. Making new links for all seats at the hand-over
   would end it, but throws everybody out for a moment (accounts get their seat back by joining; people with a bare link do not). Not done.
2. A lone host who removes themselves leaves a running table that only an admin can delete.
3. A solo game started with `--no-bots` stays in local mode when the server is later started with bots: the browser then gets the full state.
4. Three slow uploads can hold the report places for up to 2 minutes (`REPORT_BODY_TIMEOUT`).

### Attempt 2

Both reviews asked for changes. The first builder's session died during this rework; the next one checked every point against the diff and finished it.

1. **Seat links of a former host.**
   (a) `Identity.needs_login_of`: the link of a seat with an account counts only with the login of that account, on HTTP (`app._resolve_access`) and on
   sockets (`ConnectionManager._identity_for`). The refusal is the existing 401 / 4401. In the browser a 401 makes the page ask again who it is, and
   `NetworkPanel` offers "sign in again"; joining the table gives the same seat back. Before, `/network/me` failed with 401 and the page kept the old answer.
   (b) `_handover` calls `SeatRegistry.renew_open_links` first in a running game, also when nobody follows. Old links are dead at once, open sockets too, and
   stay dead after a restart or "Load game" (`_dead_links`). "Invites" says "The host changed, so send these players their new link: ...", until the link is
   used. Rules with their date: R44 44.5b, R65 65.10.
2. **Queued requests.** `_game_lock` resolves the identity again under the lock. `POST /tables/{id}/join` does not pass that middleware and asks for the
   account again itself.
3. **Socket during a removal.** `/ws` resolves again after `manager.connect` and registers the new answer; login-only sockets stay valid.
4. **Two removals at once.** `_hosts` reads the host inside the lock; a successor whose account is deleted meanwhile is skipped.
5. **Test mode.** `host_home` counts as present while a host without a seat is connected.
6. **Bug reports.** The limit is checked first, and only accepted reports hold a place.
7. **Table without a host.** Its creator may delete it at any time.
8. **`_handover`.** `was_host`, `current` and `_Handover` are gone; `post_leave` uses `_end_host_rights`.
9. **Older saves.** Links of removed members and spectators stay dead; a save without the host's member leaves no `host_seat`.
10. **Private fields.** A second name in `PRIVATE_FIELDS` fails the guard and the import of `visibility`.
11. **Test** of an open decision (home setup) and an open reaction window of removed players: the bot finishes both, and nobody else's.

Outside the row of the ticket: `NetworkPanel.tsx`, `actorIdentity.ts`, with tests.

Older, not fixed: a seated host without the seat token gets the full state (`app._resolve_access`); in test mode the link of the seat the host sits on has
host rights (`SeatRegistry.resolve`); `history_size` tells that somebody passed (`state_service.py`).

To know: a player with a bare link that was renewed lands on the login page when they reload a public server's page, like any visitor without a seat.

#### Anti-vacuity (Attempt 2)

Each change was switched off in a throwaway copy of `src` and `tests`; the frontend ones in place, then put back. The QA run below is the green one.

| Switched off | Failing test and assertion |
|---|---|
| 1a login needed, HTTP | `test_player_with_an_expired_login...`, `test_seat_of_one_account...` (2): `200 == 401` |
| 1a login needed, socket | `test_a_waiting_link_without_its_login...`: `2 == 1` sockets left |
| 1b new links | `test_hand_over_renews_the_links...` (4): `{'p2', 'p3'} == {'p2'}` |
| 1b / 9 dead links on load | `test_an_older_save_gives_a_former_host_no_rights`: `'p1' is None` |
| 9 dead spectator link | `test_an_older_save_revives_no_removed_spectator`: `Identity(...) == None` |
| 2 identity under the lock | `test_a_request_that_waited...[host, guest]`: `200 == 403` |
| 2 account in `join` | `test_a_join_that_waited...`: `200 == 401` |
| 3 resolve after connect | `test_a_socket_that_connects...[host by login, host by link, guest]`: not an observer's projection |
| 4 host read before the lock | `test_two_removals_at_once...[block]`: `(3, 3, 3, 'p2', 'p2') == (None, ...)` |
| 4 deleted successor | `test_two_removals_at_once...[delete]`: `(None, None, 2, 'p1', 'p1') == (None, ...)` |
| 5 test mode | `test_host_in_test_mode_keeps_their_own_seat`: p1 covered |
| 6 count before the check | `test_refused_reports_hold_no_place[declared too large, too many]`: `429 == 200` |
| 7 table without a host | `test_creator_deletes_a_running_table...`: `403 == 200` |
| 9 `_seat_host` | `test_an_older_save_without_its_hosts_member...`, `test_next_person_hosts...`: `'p1' == 'p2'` |
| 10 guard | `test_a_second_private_field_fails_the_guard`: `DID NOT RAISE` |
| 11 clock of a seat without a link | `test_bot_finishes_the_open_decision_and_window...`: the bot never moves |
| new-link sentence, 401 handling (4 cases) | `NetworkPanel.test.tsx`, `actorIdentity.test.ts`: text or `alert` not found; the event fires 0 times or once too often |

#### QA (Attempt 2)

- `pytest -n 2` on the eight files of `## QA`: 982 passed. `ruff check src tests`: clean. `mypy src tests`: no issues in 929 files.
- `tsc`: no errors. `eslint` on the four folders, `domains/network` and `api`: exit 0.
- `vitest --maxWorkers=2` on the same folders and `domains/account`: 1277 tests passed; `fxGeometryViews.test.ts` and `fxSheetsViews.test.ts` do not
  load (`SyntaxError`), as in the first attempt.
- Skipped, left to the orchestrator: Playwright, full suites.

### Attempt 3

Written by the orchestrator from the diff and the review; the builder's session ended before its report.

- Links copied from "Invites" name the table as well as the seat (`NetworkPanel.tsx`, `inviteLink`, built on `tableDestination`). Without a table
  (LAN, a single game) the link is the same as before.
- `NetworkPanel.test.tsx` copies the link, opens it from another table and checks the seat and the table.
- Reviews: ponytail APPROVE, code review of Attempt 3 APPROVE.
- The open question about `--no-bots` (last lines of "After the shared run") waits for the user; it is in the backlog of `docs/tickets/QUEUE.md`.

### After the shared run

**1. `e2e/solo-game.e2e.ts`: a fault of the game, fixed.** The E2E server runs without bots, so a solo game now goes on in local mode.
There `GameSetupOverlay` put its "pass the screen" gate in front of the setup ("Make sure only you can see the screen", "I'm Tester -
show my setup"). Behind it everything worked, but one person against bots has nobody to pass the screen to. The gate is now
left out for exactly this case: local mode, one person at the table, and it is their setup. The spec is unchanged. The bots'
seats are ready from the start, as before.

After the review:

- The first version compared only the seats, so a network host without a seat saw the setup of a single guest without the gate
  (also when a bot covered that seat). Such a host always gets the gate again, as R45 45.3 says.
- The rule reads `/network/me`, which is kept for 60 s. The start from the lobby room did not ask for it again
  (`SetupWizard.handleStarted`), so the board opened with the lobby's answer until the socket connected. It now asks before
  the board opens. The training game reloads the page, and entering a running game from the menu already asked.
- The solo exception is written in `GameSetupOverlay.tsx`, `web_setup.py` and `docs/rules/R45.md` (45.3).

What the browser gets with `--no-bots`, measured with a card and a secret objective in a bot's hand:

| | before this ticket (network mode) | now (local mode) |
|---|---|---|
| web-data, from which the screen is built | not there | not there |
| `/state` and the first message of the socket | not there | **both there** |

So the raw messages do carry the bots' cards, which they did not before; the screen does not show them. This is the exception written
in R44 44.5b ("the person has to answer for the bot seats, which needs local mode"). It goes against the sentence of `## Done when`
about the bots' cards, if that is meant for `--no-bots` too: open question below. With bots nothing changed.

**2. `test_sole_member_blocked_or_deleted_closes_the_empty_waiting_table`: a fault of the test, older than this ticket** (test from
T-0835; `get_tables` is the same on `main`). A table closes behind the answer. Until that ends, its creator sees it on purpose, marked
`closing`, to be able to repeat the DELETE; the lobby shows "Closing" and blocks joining. Others do not see it, and joining is a 404.
The test looked right after the answer and lost the race under load. It now holds the close and checks both sides: while closing
(creator: `closing`, stranger: nothing, both: 404) and after it (gone). No change in `src/`.

Found while repeating it under load, in the same file:

- `test_only_creator_before_start_or_admin_may_delete` and `test_creator_leaving_before_start_hands_over_then_empty_table_closes`: the
  same race (the first one failed once). They check "closing or gone", then wait until it is gone.
- `test_a_waiting_link_without_its_login_gets_no_seat_at_the_start` (from Attempt 2) failed once with "Lock ... is bound to a different
  event loop": each test client has its own loop, a server has one. The three clients of this test now share one.

#### QA

- The sole-member test: 20 of 20 alone and 20 of 20 under load. Then all four tests together: 20 of 20 under load; the load itself
  (`test_tables_api.py`, `test_network_game.py`, `-n 12`) was green 4 times.
- `pytest -n 8` on `test_tables_api`, `test_network_game`, `test_lobby_discovery` and the pin of T-0944: 256 passed.
- `vitest --maxWorkers=2 src/domains/setup`: 356 passed. `npm run e2e -- solo-game.e2e.ts`: 4 passed, once before and once after
  the review.
- `ruff`, `mypy` on the two Python tests and `web_setup.py`, `tsc`, `eslint src/domains/setup`: clean. Skipped: full suites.

#### Anti-vacuity

| Switched off | Failing test and assertion |
|---|---|
| no gate for one person in local mode | "shows one person against bots their own setup at once...": expected the button "show my setup" to be null |
| first version of the rule put back | "keeps the gate for a network host without a seat..." (guest, covered guest): no button "I'm Alice — show my setup" |
| only the check of local mode | the same (guest) |
| `/network/me` asked again at the start | `SetupWizard.test.tsx` (with and without the intro): no heading "Board, network: false" |
| only the creator or host sees a closing table | sole-member test: `([True], [True]) == ([True], [])` |
| marked as closing at the removal | the same: `([], []) == ([True], [])` |
| row dropped after the close | the same: `condition not reached` |

With the close and the takeover slowed down on purpose, the four old tests fail 4 of 4 and the new ones pass 4 of 4.

#### Open question

With `--no-bots`, may the raw messages (`/state`, socket) carry the bots' cards? If not, the game has to stay in network mode and the
person needs a right to act for the bot seats there.
