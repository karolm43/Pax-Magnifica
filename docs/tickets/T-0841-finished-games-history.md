---
id: T-0841
title: History of finished games - written by the server when a game ends, shown in the lobby
status: open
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
uv run pytest -q -n auto --dist worksteal --ignore=tests/engine
uv run ruff check src/api tests/test_game_records.py
uv run mypy src/api tests/test_game_records.py
cd frontend && npx tsc --noEmit -p tsconfig.app.json && npx vitest --run src/domains/account src/pages
```

## Out of scope

- Statistics, rankings, per-faction win rates.
