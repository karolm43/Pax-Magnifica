---
id: T-0813
title: Bot move is refused under the game lock when the state changed after the bot read it
status: done
owner: builder
scope: backend
created: 2026-12-20
---

## Goal

A bot never makes a move that was computed for an older state. If a human request (a move, the host's Undo,
a played card) commits while the bot's request waits for the game lock, the server refuses the bot's move and
the bot computes again from the new state. Today the host can press Undo on a bot step and see the bot's stale
move land on top of the undone state.

## Context

- Rule: `docs/rules/R65.md:76` (65.7): "When state changes during computation or pause (human move, Undo), the
  result is discarded and the bot recomputes." `src/engine/CLAUDE.md`: "A result for a stale `state_seq` is
  discarded."
- The bug (ponytail audit 2026-12-20, finding 1): `src/api/bot_runner.py:292-297` checks
  `service.current_seq() != seq` OUTSIDE the game lock, then `_post` (`bot_runner.py:373-380`) sends the move
  through `asgi_post` (`bot_runner.py:136-170`). The request waits on `ctx.game_lock` in the `_game_lock`
  middleware (`src/api/app.py:472-495`). A human request that holds the lock and commits after the check lets
  the stale bot move through. The comment at `app.py:467-471` claims the opposite.
- `_post` already treats any non-200 as "rejected", and `step()` then returns `True` when `current_seq()`
  changed (`bot_runner.py:294-299`), so a refusal makes the bot recompute with no other change.
- Bot headers today: `ACTOR_HEADER` + `SEAT_TOKEN_HEADER` (`bot_runner.py:375`).
- Tests: `tests/engine/test_bot_runner.py` (`_bot_app` at `:135`, `_new_game` at `:153`, `_human_step` at `:551`
  are the helpers to reuse). No current test covers the stale-seq path.
- Guards: `tests/test_actor_guard.py` stays green (no route signature changes).

## Steps

1. `src/api/bot_runner.py` - add a module constant `EXPECTED_SEQ_HEADER = "X-Expected-Seq"`; `_post` takes the
   `seq` the move was computed for and sends it in that header (skip the header when `seq is None`).
2. `src/api/app.py` - in `_game_lock`, after `settle_due(...)` and still inside `async with ctx.game_lock`:
   when the request carries `EXPECTED_SEQ_HEADER` and it differs from `str(ctx.service.current_seq())`,
   return `JSONResponse(status_code=409, content={"detail": "The game changed; recompute the move."})`
   without calling `call_next`. Requests without the header (every human client) are unchanged. Fix the
   comment at `app.py:467-471` so it describes the real check.
3. `tests/engine/test_bot_runner.py` - two tests:
   - `test_post_with_stale_expected_seq_is_refused`: a POST with `X-Expected-Seq` one below the current seq
     returns 409 and adds no snapshot (history size unchanged); the same POST with the current seq passes.
   - `test_bot_move_waiting_for_the_lock_is_dropped_after_a_human_commit`: hold `ctx.game_lock`, start
     `runner.step()` as a task (inline executor, `move_delay_s = 0`), let it reach the lock, commit a human step
     (or `service.undo()`) while still holding it, release; assert no snapshot authored by the bot was committed
     at the new seq and `step()` returned `True`.

## Done when

- A bot POST whose `X-Expected-Seq` is not the current seq gets 409 and changes nothing.
- Human requests (no header) behave exactly as before.
- Both new tests pass, and fail with the `app.py` check removed (anti-vacuity in `## Result`).

## QA

```bash
uv run pytest -q tests/engine/test_bot_runner.py tests/test_wait_reasons.py tests/test_actor_guard.py
uv run pytest -q -n auto tests/test_api_double_submit.py
uv run ruff check src/api/bot_runner.py src/api/app.py tests/engine/test_bot_runner.py
uv run mypy src/api/bot_runner.py src/api/app.py tests/engine/test_bot_runner.py
```

## Out of scope

- The idle bot loop cost (T-0814, same file, runs after this ticket).
- `src/engine/**`, `src/api/bot_http.py`, any frontend file.
- Adding an expected-seq check for human clients.

## Result

Changed files:

- `src/api/bot_runner.py` — added `EXPECTED_SEQ_HEADER = "X-Expected-Seq"`; `_post(action, seq)` sends it (omitted when `seq is None`); `step()` passes the read `seq`.
- `src/api/app.py` — `_game_lock` now checks `EXPECTED_SEQ_HEADER` against `str(ctx.service.current_seq())` after `settle_due` inside the lock and returns 409 without calling `call_next`; updated the middleware comment; imports the constant.
- `tests/engine/test_bot_runner.py` — added `test_post_with_stale_expected_seq_is_refused` and `test_bot_move_waiting_for_the_lock_is_dropped_after_a_human_commit`.

QA (all serial; `-n auto` skipped per orchestrator because T-0748 e2e is running):

- `uv run pytest -q tests/engine/test_bot_runner.py` — 18 passed (291.73s).
- `uv run pytest -q tests/test_wait_reasons.py tests/test_actor_guard.py tests/test_api_double_submit.py` — 389 passed (22.75s).
- `uv run ruff check src/api/bot_runner.py src/api/app.py tests/engine/test_bot_runner.py` — No issues found.
- `uv run mypy src/api/bot_runner.py src/api/app.py tests/engine/test_bot_runner.py` — No issues found.

Backend restart needed: new module constant/header handling in `app.py` and `bot_runner.py`.

### Anti-vacuity

Temporarily changed the new condition in `src/api/app.py` to `if False and ...` (only that hunk, via the edit tool) and re-ran the two new tests:

- `test_post_with_stale_expected_seq_is_refused` failed at `tests/engine/test_bot_runner.py:246`: `assert stale_status == 409` → `assert 200 == 409`.
- `test_bot_move_waiting_for_the_lock_is_dropped_after_a_human_commit` failed at `tests/engine/test_bot_runner.py:289`: `assert service.current_seq() == undone` → `assert 4 == 2` (stale bot move committed at the new seq).

Restored the hunk and re-ran the whole file green (18 passed).

Open questions: none.
