---
id: T-0921
title: An admin at somebody else's table is an ordinary player, not a second host
status: done
owner: builder
scope: mixed
created: 2026-12-25
---

## Goal

When the admin joins a friend's table, the lobby shows them as themselves, their choices go to their own seat, and nobody's hidden cards reach them. At their own table and in a local game nothing changes.

## Context

- Found by the worker of T-0884 and confirmed in its review; older than that ticket (T-0835). The user is the admin and will play at tables of friends.
- `src/api/app.py`, `_resolve_access` (about 517-542): an admin login gets `host=True` on every table in network mode. Consequences, read in the code on 2026-12-25:
  - `src/api/routers/network.py:364` `_lobby`: `who = "host"`, so the lobby shows the admin as the host of that table;
  - `src/api/seats.py:766` `patch_draft`: a change of the draft by the admin is written as the host's, so faction and colour go to the host's slot; `src/api/seats.py:714` has the same condition;
  - `src/api/seats.py:71` `sees_everything`: host without a seat. An admin who opens or watches a running game of others without a seat gets the full state with every hand;
  - `src/api/actor.py` `get_actor` and `require_host`: the same admin may act as anybody and use God-Mode there.
  A seated admin gets the normal view of their player (`player_id` is set).
- `docs/plans/online-beta.md` says that admin rights come from the role of the account; it names blocking and deleting accounts, not playing with open cards. `Identity.admin` exists beside `host` and is used by `AdminOnly`.
- The creator of a table keeps full host rights while the user is testing (user, 2026-12-23): not touched.

## Steps

1. `src/api/app.py`, `src/api/seats.py`: at a table the admin does not host, the login gives `admin`, not `host`. Host rights stay with the table's host account, the host token and the local computer.
2. Find everything an admin needs at a foreign table for moderation (close or delete it, remove a player) and let exactly these routes accept `admin`. List them in `## Result`; nothing that reads or changes the game itself.
3. `src/api/routers/{network,tables,lobby_milty}.py` and the frontend, where they take `host` for "may moderate".
4. Tests, HTTP and websocket: an admin as a member of a foreign waiting table changes only the own slot; an admin without a seat, or as a spectator, gets the strict view of an observer in `/web-data`, the state, the chat and the socket; the own table and a local game as before; the handover of a table to the admin gives them host rights.

## Done when

- Two accounts, table created by B, admin A joins: the lobby shows B as the host and A as A; both choose factions independently; the game starts with both in their own seats.
- A without a seat at B's running game receives no hand, no secret objective and no face-down card, and cannot act or edit.
- A can still close B's table and block an account.
- `## Result` has `### Anti-vacuity`.

## QA

```bash
uv run pytest -q -n 4 tests/test_accounts_api.py tests/test_tables_api.py tests/test_public_mode.py tests/test_actor_guard.py tests/test_visibility.py
uv run ruff check src/api tests
uv run mypy src/api tests/test_tables_api.py
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx vitest --run src/pages src/domains/account src/domains/network
```

## Out of scope

- The look of any screen, new admin tools.
- The rights of a table's creator.

## Result

An admin login no longer gives `host`. `_resolve_access` (HTTP and websocket share it) sets only `admin`; host rights come from the
table's host account, the host token and the local computer. All readers of `host` / `sees_everything` (state, web-data, hand, chat,
bug report, lobby, Milty, undo policy, socket) follow from that one place, so `lobby_milty.py` needed no change.

### Routes that accept `admin` at a foreign table

| Route | What it does | Game |
| --- | --- | --- |
| `DELETE /tables/{table_id}` | closes and deletes the table at any time (as before) | reads only "started / finished" |
| `POST /lobby/kick/{member_id}` | before the start removes a player (not the host), later only a spectator (attempt 2); new marker `ModeratorOnly`, before `HostOnly` | answers with the public lobby view; no move |
| `/admin/*` (invite links, block, unblock, reset, delete account) | accounts only (as before) | none |

- Corrected in attempt 2: a kick from a running game does NOT hand the seat to a bot (`src/api/seat_takeover.py:180`), so an admin may no longer do it.
- `POST /tables/{id}/invite` no longer accepts an admin who is neither creator nor host: it is not moderation, and no screen offered it.
- `GET /tables` and the gate of private tables still let an admin find and open every table (needed to close it), with an observer's view.

### Risk cases

| Case | Test |
| --- | --- |
| Shown as host, writes the host's slot, edits the room | `test_admin_joins_a_friends_table_as_an_ordinary_player` |
| Both choose, the game starts, each in the own seat; the seated admin has no tools | the same test |
| No seat, login only / spectator: `/state`, web-data, hand, chat with a whisper, socket | `test_admin_without_a_seat_sees_a_foreign_game_like_an_observer` (equal to `project_strict(state, None)`) |
| Any move, host tool or host-only read (undo, God-Mode, saves, bug reports, seat links) | `test_admin_cannot_act_or_edit_at_a_foreign_table` (every route with `ActorId` / `HostOnly`: 403, state and seats unchanged) |
| Moderation still works; nobody else gets it | `test_admin_moderates_a_foreign_table`, `tests/test_actor_guard.py` |
| Own table, local game, own computer with an open LAN lobby | `test_admin_keeps_host_rights_at_the_own_table_and_in_a_local_game` |
| Table handed over to the admin while their socket is open | `test_open_socket_of_an_admin_follows_the_handover_to_them` |
| Admin hands the own table over, socket opened with the full view | `test_admin_who_hands_the_table_over_loses_the_full_view` (4401, then the strict view) |
| Host token used by a logged-in admin; default table | `test_seat_token_and_account_cookie_merge`, `test_admin_has_host_rights_only_at_the_table_they_host` |
| Older save loaded at a table without a host | `test_older_save_does_not_bring_a_former_host_back` |
| Milty picks for other seats, undo policy "host" | no own admin test: both read only `Identity.host`, `False` for the admin in the tests above |
| Bots | not affected: the bot identity has no account |

### Changed files

- `src/api/app.py`, `src/api/actor.py`, `src/api/seats.py` (comment), `src/api/routers/network.py`, `src/api/routers/tables.py`.
- Frontend: comments only (`tablesApi.ts`, `useNetworkMe.ts`). No screen in scope reads `admin` as a right at a table; they read `host` from the server.
- Tests: `test_tables_api.py` (7 new tests), `test_actor_guard.py` (new marker allowed for one exact path). Expectations that pinned the old rule changed in
  `test_tables.py`, `test_accounts_api.py`, `test_tables_api.py`; `test_game_records.py` now uses the host token.

### QA

- `uv run pytest -q -n 4` on the five files of `## QA`: 524 passed. With `test_tables.py` and `test_game_records.py`, on the final code: 588 passed.
- Neighbours (network game, ws revalidate, presence, seat takeover, Milty, bug report, promises, proposals, request limits, tables, records): 389 passed.
- `ruff check src/api tests`, `mypy src/api tests/test_tables_api.py`, `tsc`, `eslint` on the two files: clean.
- `vitest --run src/pages src/domains/account src/domains/network`: 501 tests passed, but 2 suites do not load (`fxGeometryViews`, `fxSheetsViews`:
  `SyntaxError`). Not from this ticket: this worktree has `scripts/fx-*.mjs` with CRLF. With LF both pass (21 tests); the files were put back.
  In the first run one more test in `src/pages` failed; its name was not captured and it passed in the two later runs.
- Skipped: Playwright (as told), full pytest (orchestrator).

### Anti-vacuity

Each change undone by hand, the tests run, then restored; the final green run is the 588 above.

- Admin gets `host` again (`app.py`): 12 failed, among them `assert ('host', [...]) == ('m04dc6ff6', [...])` (joins as an ordinary player),
  `/state` differs from the strict view (observer, both variants, and after handing over), `assert 200 == 403` (`/lobby/open` before the handover).
- Kick back to `HostOnly`: `test_admin_moderates_a_foreign_table`, `assert 403 == 200`.
- `JoinResponse.host` true for an admin: `assert True is False` and `assert (True, True) == (True, False)`.
- Invite open to an admin: `test_admin_moderates_a_foreign_table`, `assert 200 == 403`.

### Open questions

- A table whose host was blocked during the game has no host account. An admin could run it before; now only the host token can, and an admin can close it.
- Kicking the host out of a running game leaves their account the host without a seat, so they see all cards. Read in the code, not tested; older than this
  ticket and part of the creator's rights (out of scope). Blocking the account clears it.
- `docs/plans/online-beta.md:48` still says that host rights come from the account role (corrected in attempt 2).

### Attempt 2 — kick in a running game, the missing button, tests

**What a kick or a block does to a seat in a running game** (older than this ticket, not changed). `SeatRegistry.kick` (`src/api/seats.py:788`) deletes the
seat's token. `SeatTakeover._kicked` (`src/api/seat_takeover.py:180`) then counts the seat as kicked and the cover skips it (`:100`, `:166`): it stays human and
nobody can act for it. A seat that a bot already covered stays with that bot (`:148`).
Blocking an account takes the same path (`src/api/routers/tables.py:537`, `src/api/seats.py:642`), so **a blocked guest's seat freezes too**; the seat of a
blocked host does not count as kicked and is open to the normal cover after 2 minutes. Checked with a throwaway script on a real table: guest p2 blocked gives
kicked seats `['p2']`, host p1 blocked gives none.

**Changes**

- `src/api/routers/network.py`, `post_lobby_kick`: for an admin who is not the host, the host's member is refused (403), and a player is refused (409) once the
  game started or while they hold a seat. The second half matters: renaming the lobby in a running game goes through `/lobby/open`, which clears `game_started`.
  Spectators, an unknown id and the host's own kick are as before. An admin may remove themselves before the start, like leaving.
- `LobbyRoom.tsx`, `SeatEditor.tsx`, `SeatRow.tsx` (`frontend/src/domains/setup/room/`): an admin guest can open another guest's seat until the start, by mouse
  or keyboard, and finds only the existing "Remove" there. Only the editor and the highlighted banner follow that selection; factions, map, settings and Start
  stay a guest's. `SeatRow` was needed because its click and its name button were closed to guests.
- `tests/setup_helpers.py`: `dependency_calls`, now the one walker for `test_actor_guard.py` and `test_tables_api.py`.
- `docs/plans/online-beta.md`: the new rule in the "Admin" row and in decision 1.

**Risk cases added**

| Case | Test |
| --- | --- |
| Before the start: seated player, spectator, themselves, unknown id; the host refused | `test_admin_moderates_a_foreign_table` |
| Running game: player refused, state and seat tokens unchanged, also after a lobby rename; spectator removed; the host's kick works | `test_admin_removes_only_spectators_from_a_running_foreign_game` |
| Milty pick and ban for the host's seat refused, the own turn works | `test_admin_guest_picks_and_bans_only_for_the_own_seat` |
| Account gains or loses the admin role with an open socket | `test_admin_role_changing_under_an_open_socket_changes_no_view` |
| Admin guest sees Remove and only that; not on the host, a bot, an open seat or the own one | `LobbyRoom.test.tsx`, "an admin guest opens another guest's seat..." |
| Ordinary guest, and an admin once the game started: no change | `LobbyRoom.test.tsx`, "... cannot open another seat" |

No route lets a spectator in before the start, so that case puts one in through the seat registry.

**QA** (final code)

- `pytest -q -n 4` on the ticket's five files and `test_seat_takeover.py`: 563 passed. Milty, tables, records, network game, ws revalidate: 196 passed.
- `ruff check src/api tests`, `mypy` on `src/api` and the changed test files, `tsc`, `eslint` on the changed frontend files: clean.
- `vitest --run src/pages src/domains/account src/domains/network src/domains/setup`: 836 tests passed; `fxGeometryViews` and `fxSheetsViews` do not load, for
  the CRLF reason given above. No test failed once and then passed in this round.
- Skipped: Playwright (as told), full pytest and the whole vitest run (orchestrator).

#### Anti-vacuity, attempt 2

Each change undone, tests run, restored; then the green runs above.

- The admin's limits in `post_lobby_kick` off: `assert 200 == 403` (the host, `test_admin_moderates_a_foreign_table`) and `assert 200 == 409` (the player,
  `test_admin_removes_only_spectators_from_a_running_foreign_game`).
- Only the "still holds a seat" half off: `assert 200 == 409` in the same test, after the rename.
- Admin gets `host` again: 4 failed. Milty pick and ban `assert 200 == 403`; role gained `(True, True, 'p2') == (True, False, 'p2')`; role lost: the first
  envelope differs from the strict view.
- `adminGuest` always false: no region "Edit seat 3". `adminGuest` true for every guest: both "cannot open another seat" cases fail.
