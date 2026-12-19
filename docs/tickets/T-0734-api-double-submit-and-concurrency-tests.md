---
id: T-0734
title: API tests - the same move sent twice or at the same time never corrupts the game
status: done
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

## Result

Changed files:
- `+tests/test_api_double_submit.py` - six API double-submit/concurrency scenarios, built through
  `create_app(registry=..., store=EventStore(":memory:"), now=...)` with an async `httpx2` client;
  each move covers (a) sequential duplicate, (b) concurrent `asyncio.gather` duplicate against a
  single-apply reference plus `check_invariants` / `Invariants` from `tests/engine/fuzz.py`, and
  (c) stale re-post after another player's move (with the prepared request first proven legal on
  a clone of the starting state).

QA commands and outcome:
- `uv run pytest -q tests/test_api_double_submit.py` - 6 passed.
- `uv run ruff check tests/test_api_double_submit.py` - no issues.
- `uv run mypy tests/test_api_double_submit.py` - no issues.
- `uv run pytest -q tests/test_tickets.py` - 6 passed (run together with the new test file: 12 passed).

Skipped checks: full backend suite / `src/**` QA (only tests changed; shared CPU with the running
fuzz job); network-level socket tests (out of scope).

Findings (no `src/**` failures found; no `xfail` needed):
- `strategy/pick` (`strategy:pick:p2:1`) - sequential duplicate 200 then 422 (`Initiative card 1 is
  already taken.`), concurrent 200 + 422 (one applied, history once), stale after other player's
  pick 200 then 422. State diff on first apply: card 1 assigned to p2, next picker p1; duplicate /
  stale diffs: none.
- `tactical/activate` (`tactical:activate:102`) - sequential 200 then 422 (`Cannot activate a
  system that already contains your command token.`), concurrent 200 + 422, stale after p1 ends
  turn and p2 activates another system 200 then 403. State diff on first apply: p1 tactical CC -1,
  command token on 102, active system set; duplicate / stale diffs: none.
- `turn/end` (`turn:end`) - sequential 200 then 403 (`Turn: ... may not do this (allowed: ...)`),
  concurrent 200 + 403, stale after p2's activation 200 then 403. State diff on first apply:
  active player p1 -> p2, active system cleared; duplicate / stale diffs: none.
- `action-card/play` (`action-card:fs1`) - sequential 200 then 422 (`You do not have Flank Speed in
  your hand.`), concurrent 200 + 422, stale after end turn + p2 activation 200 then 422. State diff
  on first apply: fs1 leaves p1 hand to action-card discard and its lasting effect is registered
  (`held: false`); duplicate / stale diffs: none.
- `agenda/vote` (`agenda:vote:p2`) - sequential 200 then 422 (next voter / already voted), concurrent
  200 + 422, stale after p1 votes 200 then 422. State diff on first apply: p2 vote recorded and its
  vote planet exhausted; duplicate / stale diffs: none.
- `reaction-pause/pass` (`reaction-pause:pass:p1`) - sequential 200 then 422 (`The Federation of Sol
  (red) has already passed.`), concurrent 200 + 422, stale after p2 passes and closes the pause
  200 then 422 (`Nobody is waiting for reactions right now.`). State diff on first apply: passed list
  gains p1 (plus the existing presence snapshot); duplicate / stale diffs: none (concurrent history
  and Activity content match the single-apply reference exactly).

### Anti-vacuity

Test: `tests/test_api_double_submit.py::test_double_submit_activate_system`.
Temporarily added a duplicate commit right after the second identical POST in `_check_sequential`:
`app.state.ctx.service.replace_state(GameState.model_validate(after_first_state), label=scenario.move_label)`
(simulates a duplicate handler committing the move snapshot a second time). Captured failure:
```
tests/test_api_double_submit.py:337: in _check_sequential
E   AssertionError: sequential duplicate added a history snapshot
E   assert 4 == 3
```
Removed the temporary hunk and re-ran: `uv run pytest -q tests/test_api_double_submit.py
tests/test_tickets.py` -> 12 passed (6 new + 6 ticket guard). No production code was changed or
reverted (this ticket is test-only).
