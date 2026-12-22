---
id: T-0871
title: Lobby leftovers - expired spectator frees the slot, blocking a player while a table closes always sticks
status: open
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
