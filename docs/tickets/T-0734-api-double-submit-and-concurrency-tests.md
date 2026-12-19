---
id: T-0734
title: API tests - the same move sent twice or at the same time never corrupts the game
status: open
owner: builder
scope: backend
created: 2026-12-19
---

## Goal

A player who double-clicks, a laggy client that resends, or a bot and a human posting at the same moment never
break the game: the second copy is refused cleanly (or is a no-op), never applied twice, never a 500, and the
history/Activity feed shows the move once.

## Context

- Mutations go only through `src/api/state_service.py` (commit + broadcast). Bots post moves in-process through
  `src/api/bot_runner.py` and drop stale results by comparing `service.current_seq()` (`bot_runner.py:292-299`);
  HTTP routes carry no `state_seq` (`src/api/bot_http.py:39` table, `request_for` `:462`).
- No test today checks a duplicate or concurrent submit (searched: `state_seq`, `stale`, `twice`, `double`,
  `duplicate`, `409`). Related: `tests/test_card_hold.py:396` (stale hold key = 200 `{"released": false}`).
- Endpoints take `actor` (`X-Actor-Id`), guard `tests/test_actor_guard.py`.
- Build the game through the API (`TestClient`) like `tests/engine/driver.py` `BotTable` does
  (`create_app(registry=..., store=EventStore(":memory:"), now=...)`, `driver.py:146-149`); for true concurrency
  use `httpx.AsyncClient(transport=httpx.ASGITransport(app=app))` + `asyncio.gather`.

## Steps

1. `+tests/test_api_double_submit.py` - pick at least six representative moves that change state (activate a
   system, end turn / pass, pick a strategy card, play an action card from hand, cast votes, resolve a pending
   reaction window). For each: (a) sequential duplicate - second identical POST is 4xx or an explicit no-op,
   state and history size equal to after the first; (b) concurrent duplicate via `asyncio.gather` - exactly one
   applied, no 5xx, invariants hold (reuse `check_invariants` / `Invariants` from `tests/engine/fuzz.py`);
   (c) a move posted after the state moved on (another player's move in between) - 4xx, no change.
2. Every assertion that fails on current code is NOT fixed here: mark the test `xfail(strict=True, reason=...)`
   with the exact observed behaviour and list it in `## Result` so the director tickets it.

## Done when

- The file runs green (with strict xfails for real findings) and `## Result` lists each finding with the move,
  the observed status codes and the state diff.

## QA

```bash
uv run pytest -q tests/test_api_double_submit.py
uv run ruff check tests/test_api_double_submit.py
uv run mypy tests/test_api_double_submit.py
uv run pytest -q tests/test_tickets.py
```

## Out of scope

- Any change in `src/**` (fixes come as separate tickets).
- Network-level tests with real sockets.
