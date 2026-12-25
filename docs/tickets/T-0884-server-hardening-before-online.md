---
id: T-0884
title: Close the seven known server gaps before friends play online
status: done
owner: builder
scope: mixed
created: 2026-12-23
---

## Goal

Before the first online game the server protects itself and the running table: nobody can try logins without end, replace a
running game by accident, use somebody else's seat, or download sound files we may not share. A two-player public table starts
with two people at it, not with an empty third seat. Everything a player does today still works.

## Context

- Plan: `docs/plans/online-beta.md`, hosting: `docs/ONLINE_HOSTING.md`. The seven gaps were found in the reviews of T-0832, T-0836,
  T-0837, T-0842 and T-0870 and were meant for T-0842, which closed without them. All seven were confirmed in the code on 2026-12-23.
- **1. Login limit per source address.** `AccountStore.login` (`src/api/accounts.py:551`) slows down one nick only; `register` (`:475`)
  has no limit. Behind Tailscale Funnel every visitor looks like `127.0.0.1`: `scripts/serve_public.ps1:54-55` sets
  `proxy_headers=False` and `BundleApp` strips `X-Forwarded-For` (`src/api/bundle.py:27-43`). The strip protects `_is_local`
  (`src/api/app.py:276-287`) from a forged header: keep that protection, no forwarded address may ever make a visitor the host.
  Pass the address on separately, only from a loopback peer, last entry of the header.
- **2. `POST /game/new`** (`src/api/routers/game.py:455-572`) replaces the running game of the table. Reuse
  `_ensure_game_not_started` (`src/api/routers/network.py:198-206`, 409). A solo game on the user's own PC may still be replaced as today.
- **3. Seat of account A with the login cookie of account B** is accepted: `_resolve_access` (`src/api/app.py:499-515`). `seats.py:55-60`
  already separates `account_id` and `login_account_id`. Decision: the seat does not work then; B stays logged in without that seat.
  A seat with no linked account (LAN) works as today.
- **4. `assets/extra/sfx/ui_candidates/`** (git-ignored, Sonniss audio that may not be passed on as files) is served by the `/static` mount
  (`src/api/app.py:1122-1126`) and listed by `build_manifest` (`src/api/routers/audio.py:59-73`). In network and public mode neither may
  happen. `/dev/sounds` in a local solo game keeps working. T-0894 runs first and takes the candidates out of the manifest and the
  page; then only the `/static` part is left, because the local folder may still exist.
- **5. The creator of a public table holds two seats**: `LobbyPage.tsx:94-127` joins the new table as a member while draft slot 1 is
  `"host"` (`src/api/lobby_draft.py:773-774`, `src/api/seats.py:741-767`). Reuse the account check in `SeatRegistry.join`
  (`seats.py:527-532`) and `member_for_account` (`seats.py:500-508`).
- **6. A spectator's "Leave"** always goes to `/?lobbies=1` (`frontend/src/domains/game-shell/components/SpectatorPill.tsx:27-36`). Copy
  the public branch of `StartScreen.leaveLobby` (`frontend/src/pages/StartScreen.tsx:235-255`, `useLeaveTable`).
- **7. LAN discovery** starts on a public server too (`src/api/__main__.py:251`, `src/api/app.py:898-905`).
- Guards: `tests/test_actor_guard.py`, `tests/test_public_mode.py`, `tests/test_bundle.py`. No `time.time()`: the throttle clock is injected.
- Line numbers are from 2026-12-23; T-0840 and T-0841 edit `app.py`, `accounts.py` and `LobbyPage.tsx` before this ticket.

## Steps

1. Read in the Tailscale documentation or source whether Funnel sets `X-Forwarded-For` for the visitor and put the link in `## Result`.
   If it does not, one shared limit for failed logins and registrations takes the place of the limit per address, high enough that a
   few friends who mistype a password never meet it.
2. `src/api/bundle.py`, `src/api/accounts.py`, `src/api/routers/accounts.py`: limit per source for login and register, with the injected clock and
   the same kind of answer as the limit per nick. Memory stays bounded.
3. `src/api/routers/game.py`: the guard for a game in progress.
4. `src/api/app.py`, `src/api/seats.py`: seat and login of different accounts.
5. `src/api/app.py`, `src/api/routers/audio.py`: candidates neither served nor listed in network and public mode, whatever the spelling of the path
   (encoded characters, `..`, upper case on Windows).
6. `src/api/routers/tables.py`, `src/api/seats.py`, `src/api/lobby_draft.py`, `frontend/src/pages/LobbyPage.tsx`: one account, one seat at a public
   table; the creator keeps the host's rights.
7. `frontend/src/domains/game-shell/components/SpectatorPill.tsx`; `src/api/__main__.py`.
8. A test for each point, in the files named in `## QA`; `docs/ONLINE_HOSTING.md` gets one line about the login limit.

## Done when

- Many different nicks from one address are slowed down; another address is not. A forged `X-Forwarded-For` gives nobody host rights.
- A second `POST /game/new` at a running network or public table answers 409 and the game is unchanged.
- Seat A with login B cannot act for A; A in the own browser and a LAN seat without an account still can.
- In network and public mode a file from `ui_candidates` answers 404 and the manifest does not name it.
- A public table created by A and joined by B starts a two-player game with exactly two human seats, both with an account.
- A spectator of a public table leaves to `/lobby`; a public server opens no discovery port.
- `## Result` has `### Anti-vacuity` for points 1 to 5.

## QA

```bash
uv run pytest -q tests/test_accounts.py tests/test_accounts_api.py tests/test_tables_api.py tests/test_public_mode.py tests/test_bundle.py tests/test_audio.py tests/test_lobby_discovery.py tests/test_actor_guard.py
uv run ruff check src/api tests
uv run mypy src/api tests/test_accounts_api.py tests/test_tables_api.py
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx vitest --run src/pages src/domains/game-shell/components src/domains/setup/room
```

## Out of scope

- The look of any screen (T-0882), the bot that covers a seat (T-0840), the end-to-end test (T-0844).
- Other public artwork under `/static`: the user decided to leave it (T-0842).
- Firewalls, captchas, e-mail, bans.

## Result

All seven gaps are closed. **The backend needs a restart**, and the public server needs a new frontend build (`serve_public.ps1` makes it).

### Risk cases

Written down after the code, not before it as the brief asked.

| What could break | Test |
| --- | --- |
| A forwarded address makes a visitor the host | `test_bundle.py::test_forwarded_address_never_makes_a_visitor_the_host` (LAN and public) |
| Forged entries in front of the real address avoid the limit; IPv6 visitors take a new address each time | `test_visitor_address_for_limits`, `test_many_nicks_from_one_address_are_slowed_down_and_others_are_not` |
| Parallel guesses pass the limit; friends' successful logins use it up | `test_source_limit_counts_parallel_attempts_and_gives_back_the_harmless_ones` |
| The limit's memory grows without end | `test_source_limit_memory_is_bounded` |
| A solo game, also "Solo vs bots" (it opens a lobby), can no longer be replaced | `test_solo_game_may_still_be_replaced` |
| A second game after the first one ended is refused | `test_game_records.py::test_second_game_at_the_same_table_is_a_second_record` (old) |
| Seat A with login B: open socket, private table | `test_seat_of_one_account_does_not_work_with_the_login_of_another` (public, private) |
| LAN seat without an account; seat link without a login | `test_seat_without_an_account_works_with_any_login`, `test_seat_token_alone_is_not_a_login_after_logout` (old) |
| Path spellings: encoded, `..`, `\`, upper case, trailing dot or space, `::$DATA`, short name | `test_sound_candidates_are_never_served_or_listed` (local, network, public) |
| The creator loses the host's rights, or gets a second seat from a second browser | `test_creator_and_one_friend_start_a_game_with_two_people` |
| Hand-over before the start: the new host loses the own faction, or sits twice | `test_new_host_keeps_the_own_seat_and_the_old_host_seat_is_free` |
| Old seat files | `test_waiting_table_saved_with_two_seats_for_its_host_is_repaired` |
| Old accounts databases | No new test: the schema is unchanged; the old tests for it are green |
| Bots and the bot that covers a seat | `test_seat_takeover.py` (old, unchanged). `tests/engine/` not run, `## QA` does not name it |

### What changed

1. **Login limit.** Funnel does set `X-Forwarded-For`, and overwrites what the visitor sent: `addProxyForwardedHeaders` in
   https://github.com/tailscale/tailscale/blob/main/ipn/ipnlocal/serve.go. So the limit is per address: 30 failures in 10 minutes, login and
   registration together, then 429. `BundleApp` still strips the header and passes the address on in the ASGI scope. In memory, at most 4096 addresses.
2. **`/game/new`** answers 409 while a game with other people in it runs (`SeatRegistry.shared`).
3. **Seat and login of different accounts:** the seat token is ignored, the login stays.
4. **Sound candidates** are never served, in any mode. The manifest did not list them any more (T-0894).
5. **One account, one seat.** The host's member entry is the draft's `"host"`; the seat file has a new field `host_account_id`.
6. **Spectator's Leave** at a table or on a public server goes to `/lobby`.
7. **No LAN discovery** in public mode, decided in `create_app`, so every way to start the server has it.

Files: `src/api/{accounts,app,bundle,lobby_draft,seats}.py`, `src/api/routers/{accounts,game,tables}.py`, `SpectatorPill.tsx`, `docs/ONLINE_HOSTING.md`,
and tests: `test_{accounts,accounts_api,audio,bundle,lobby_discovery,tables_api}.py`, `SpectatorPill.test.tsx`, `StartScreen.test.tsx` (its "spectator pill" row
expected the old way out; `SpectatorPill.test.tsx` covers the new one). Not needed: `__main__.py`, `routers/audio.py`, `serve_public.ps1`, `LobbyPage.tsx`.

### Choices

- Candidates are refused in local mode too: nothing uses them since T-0894. The other way was to refuse them only in network and public mode.
- A network game in which nobody but the host sits counts as solo and may be replaced. The other way, 409 for every network game, broke "Solo vs bots".
- The host can still give up a running game on purpose with `/lobby/open`, as before.

### QA

- pytest from `## QA`: 594 passed. Older tests of the same mechanics (network game, Milty, records, takeover, saves, tables, undo, setup and others): 449 passed.
  After the last anti-vacuity run: the `## QA` files with takeover, records and network game, 722 passed.
- `ruff check src/api tests`, `mypy` from `## QA`, `tsc`, `eslint` on the changed files: clean.
- vitest from `## QA`: 1462 passed, **2 files fail to load**: `src/pages/fxGeometryViews.test.ts` and `fxSheetsViews.test.ts`, "SyntaxError: Invalid or
  unexpected token" at the import of `frontend/scripts/fx-sheets.mjs`. This ticket does not touch these files. The script has a `#!` line with a CRLF ending in
  this worktree, which is the likely cause; not proven. `src/domains/account` and `src/domains/network`: 196 passed.
- Skipped: Playwright, full pytest and `tests/engine/` (brief), a try over the real Funnel.

### Open points

- An **admin** who joins somebody else's table is shown as its host in the lobby room (`_lobby` in `routers/network.py`: `you` is `"host"` for every admin).
  Not new and outside this ticket, found by reading. The seats on the server are right. Worth a ticket before the first game, because the user is the admin.
- A game that already **runs** with the creator's double seat keeps it; only waiting tables are repaired, at the next join.

### Anti-vacuity

Each change was switched off with the edit tool, the new tests run, then the change put back.

| Point | Switched off | Failure |
| --- | --- | --- |
| 1 | the check against the limit | `test_many_nicks...`: `assert 401 == 429`; `test_source_limit_counts...`: `must not get here` |
| 2 | `shared` returns `False` | `test_running_game_is_not_replaced...` (both): `assert 200 == 409` |
| 2 | `shared` true for every network game | `test_solo_game_may_still_be_replaced[True]` fails |
| 3 | the account comparison | `test_seat_of_one_account...` public: `assert (True, 'p1', True) == (True, None, False)`; private: `KeyError: 'detail'` (the state instead of the 404) |
| 4 | the path check | `test_sound_candidates...` (all three modes): `assert 200 == 404` |
| 5 | `_host_member` returns `None` | `test_creator_and_one_friend...`: `['host', 'm33edea50'] == ['host', None]`; also the hand-over, old save and two-seats tests |
| 6 | the `/lobby` branch | `SpectatorPill.test.tsx`: `Unable to find an element with the text: at /lobby` (2 tests) |
| 7 | `and not public` | `test_public_server_opens_no_discovery_port`: `LobbyDiscovery object ... is None` |

Green again after the restore (722 passed). `test_forwarded_address_never_makes_a_visitor_the_host` guards a protection that existed before, so it was green
both ways.

### Attempt 2 - reviews

Changed: `src/api/{app,seats,tables}.py`, `src/api/routers/tables.py`, `tests/test_{audio,tables_api}.py`. No frontend change. The backend needs a restart.
This replaces what the text above says about the repair of old tables ("at the next join") and about `shared`.

1. **Old waiting tables are repaired at the server start** (`reopen_persisted`), so the repair on join is gone. A damaged draft is logged and the server
   still starts. Also new: `bind_from_draft` puts the slots in order first. Without it an old waiting save loaded into a running server ended in 422 at
   the start, because `bind()` refuses two seats for one account since attempt 1.
2. **A host without a successor** is cleared in the seat file as well: hand-over, emptied table, blocked or deleted account, before and after the start, and
   a table that is just closing. If the store of a closing table is already shut, the file cannot be written; the next start clears it from the accounts DB.
3. **`shared` counts spectators.** The solo test now has a bot seat and still replaces the game.
4. **Spectator's way out** has an API test in the frontend's order, for a player and for an admin. It needed no change in the code.
5. **The previous host's name** leaves the slot when the host changes, also when there is no successor.
6. `_AssetFiles` resolves the private folder once. The empty manifest assertion is gone and the test is now `test_sound_candidates_are_never_served`.

**QA:** the ticket's pytest files 604 passed; older tests (network game, Milty, draft settings, records, takeover, sockets, saves, tables) 258 passed;
`ruff` and `mypy` clean. Skipped: frontend (unchanged), Playwright, full pytest, `tests/engine/`.

**Anti-vacuity** (switched off with the edit tool, then restored):

| Switched off | Failure |
| --- | --- |
| host account at the server start | `test_waiting_table_from_an_old_save...[two seats for the host]`: `assert 'md81e8343' == 'host'` |
| the `except` around it | the same test, `[damaged]`: `KeyError: 'owners'` |
| ordering the slots in `bind_from_draft` | `test_old_waiting_save_loaded...`: `One account can only take one seat.`, `assert 422 == 200` |
| clearing the host | `test_seat_file_forgets_a_host_without_a_successor` (5 cases) and `test_severing_a_pending_table...`: `assert 2 is None` |
| spectators in `shared` | `test_running_game_is_not_replaced...[network, only watched]`: `assert 200 == 409` |
| blanking the name | `test_new_host_without_a_seat...`: `(['host'], 'Alice') == (['host'], 'Bob')` |
| freeing the watch slot in `SeatRegistry.leave` (old code) | `test_spectator_leaves_in_the_order...`: `assert 1 == 0` |

The clearing was switched off in one place, inside `set_host_account`, not at each of its callers.

### Attempt 3 - review

Changed: `src/api/seats.py`, `tests/test_tables_api.py`. The backend needs a restart.

1. **An older save no longer brings a former host back.** The reviewer's claim holds: only `POST /tables` and `reopen_persisted` create tables in production
   code, and both set the host from the accounts data; "Load game" keeps the live value. So `load()` does not adopt the host any more. Nothing read the saved field
   after that, so `host_account_id` is not written to the seat file either. **This replaces what attempts 1 and 2 say about the host in the seat file.**
2. **`bind_from_draft` uses `_reseat_draft()`**, so the draft's version grows. Nothing speaks against it: the draft is locked by then, and clients only
   take over the server's version of it.

Known limit, found by reading and not tested: if a member's account turns out to be deleted or blocked while a **waiting** table is reopened, `load()` orders the
slots before the host is known. The host still ends up with one seat, but it may be another slot, without the faction picked earlier. Normally the member
is removed at the moment of blocking, so nothing is left to drop at a restart.

Tests: new `test_older_save_does_not_bring_a_former_host_back`. `test_seat_file_forgets_a_host_without_a_successor` is now
`test_seats_forget_a_host_without_a_successor`: it checks the live host, and the slot names in the file.

**QA:** the five test files of the brief 218 passed; `ruff` and `mypy src/api` clean. Skipped: everything else (frontend unchanged).

**Anti-vacuity** (put back with the edit tool, then removed again):

| Old code back | Failure |
| --- | --- |
| adoption of the host in `load()` | `test_older_save_does_not_bring_a_former_host_back`: `assert (2, None) == (None, None)` |
| `_normalize_owners` in `bind_from_draft` | `test_old_waiting_save_loaded...`: `assert 1 > 1` (version) |

### Closing (orchestrator, 2026-12-25)

- Built on Opus High; reviews on Muse Ember: round 1 both CHANGES_REQUESTED, round 2 one CHANGES_REQUESTED (an older save brought a former host back), round 3 both APPROVE.
- QA: pytest 605 passed, ruff, mypy, tsc clean, vitest 1462 passed; two fx files do not load in a worktree (line endings) and are run in main. Full pytest runs before the merge into main. Not run: Playwright, a real Funnel.
- The backend needs a restart. The admin shown as host at a foreign table is T-0921.
