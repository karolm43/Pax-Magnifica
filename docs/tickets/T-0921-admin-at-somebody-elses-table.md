---
id: T-0921
title: An admin at somebody else's table is an ordinary player, not a second host
status: open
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
