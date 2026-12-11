---
id: T-0330
title: Backend default reaction window is 10 s, like the rules summary and the new-game UI
status: done
owner: builder
scope: backend
created: 2026-12-11
---

## Goal

A game created without an explicit setting (bots, arena, tests, API clients other than the UI) gets the same
10-second reaction window as a game created from the UI, so the rules summary, the UI and the engine say one number.

## Context

- User decision 2026-12-10: pause / reaction window length 10 s. Rules: `docs/rules/R54.md:49,55` (default 10 s,
  T-0310). UI new-game default: `frontend/src/state/appStore.ts:90` `reactionWindowSeconds: 10` (T-0314).
- Engine default still 20: `src/core/game_state.py:1875` `reaction_window_seconds: int = 20`. Saves carry their own
  value; only states without it fall back to the default - check the save loader / migration for a hard-coded 20.
- `docs/rules/R54.md:74` (54.13) still says "20 s windows must not slow the game" - historical wording of the
  2026-11-27 decision; leave the date, change nothing else there.
- T-0316 owns `src/core/game_state.py` for a large change: commit this one-liner before T-0316 starts.

## Steps

1. `src/core/game_state.py:1875` - default 10; grep `src/` and `tests/` for other literal 20-second defaults of the
   reaction window (`reaction_window_seconds`, `reactionWindowSeconds`) and align them.
2. Tests that assert the old default (search `== 20` near `reaction_window`) - update to 10; add one test that a
   fresh `GameState` has 10.

## Done when

- A fresh `GameState` has `reaction_window_seconds == 10`; tests green; Anti-vacuity: default back to 20 fails the
  new test.

## QA

```bash
uv run pytest -q tests/test_reaction_pause.py tests/test_game_state.py tests/test_web_data.py
uv run pytest -q -n auto --ignore=tests/engine
uv run ruff check src/core/game_state.py
uv run mypy src/core/game_state.py
```

## Out of scope

- Frontend, `docs/rules/**`, the bluff auto-pass timing.

## Result

Defaults aligned (20 -> 10):

- `src/core/game_state.py:1875` - `reaction_window_seconds: int = 10` (Pydantic field default; this is also the
  fallback for saves without the field - no hard-coded 20 exists in any save loader/migration in `src/`).
- `src/core/reaction_window.py:37` - `DEFAULT_SECONDS = 10` (comment updated to user decision 2026-12-10).
  Grep of `src/` for `reaction_window_seconds` / `DEFAULT_SECONDS` found no other literal 20 s reaction-window
  default; schema (`src/api/schemas/setup.py:231`) and new-game option are `None` pass-throughs.
- Tests asserting the old default, updated to 10:
  - `tests/test_reaction_bluff.py` - `test_default_window_is_20_seconds` renamed to `..._is_10_seconds`, both
    asserts (`DEFAULT_SECONDS`, fresh `GameState`) now 10.
  - `tests/test_game_state.py` - added `test_fresh_gamestate_reaction_window_default_is_10_seconds`.
  - `tests/test_reaction_pause.py:96` - docstring "(20 s)" -> "(10 s)" (the explicit `= 20` setup at line 82 is a
    scenario value, not a default; left unchanged).
- Left unchanged by design: `tests/fixtures/bug_cases/example-action-phase/state.json` carries its own saved
  `reaction_window_seconds: 20` value; `docs/rules/R54.md:74` historical wording.

QA:

- `uv run pytest -q tests/test_reaction_pause.py tests/test_game_state.py tests/test_web_data.py` - 88 passed.
- `uv run pytest -q tests/test_reaction_pause.py tests/test_game_state.py tests/test_web_data.py tests/test_reaction_bluff.py tests/test_reaction_window.py` (extra, for the touched bluff test) - 112 passed.
- `uv run ruff check src/core/game_state.py` - clean (also clean on `reaction_window.py` and the touched tests).
- `uv run mypy src/core/game_state.py` - clean.
- `uv run pytest -q -n auto --ignore=tests/engine` - 9563 passed, 112 skipped, 3 failed. All 3 failures are in
  parallel lanes' uncommitted work, verified unrelated: `test_card_source_guard` (points at
  `src/audit/text_vs_code.py:77`, T-0326), `test_pax_ruling_coverage` ghost-squad/9 (T-0313), and
  `test_flows_pax_notes::test_pax_promise_of_protection_...` (fails identically with the defaults temporarily
  reverted to 20; restored to 10 afterwards).

### Anti-vacuity

- Reverted `src/core/game_state.py` default 10 -> 20 (edit only), ran
  `test_fresh_gamestate_reaction_window_default_is_10_seconds` and `test_default_window_is_10_seconds`:
  both FAILED with `AssertionError: assert 20 == 10` at `tests/test_game_state.py:19` /
  `tests/test_reaction_bluff.py:32`. Restored 10: both pass (`2 passed`), and the targeted QA above is green.

Changed files: `src/core/game_state.py`, `src/core/reaction_window.py`, `tests/test_game_state.py`,
`tests/test_reaction_bluff.py`, `tests/test_reaction_pause.py`, this ticket. No commit (orchestrator owns it).
