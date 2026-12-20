---
id: T-0814
title: Idle bot loop skips the legal-move scan while the state has not changed
status: done
owner: builder
scope: backend
created: 2026-12-20
---

## Goal

While the game waits for a human, the server stays responsive: cursors of other players, chat and
every request answer without the ~0.35 s stall that today repeats every second in a game with bots.

## Context

- Rule: `docs/rules/R65.md:68` (65.7): the runner wakes after every broadcast and every second.
  `src/engine/CLAUDE.md`: "Heavy computation never on the server event loop."
- The cost (ponytail audit 2026-12-20, finding 2): `BotRunner._run` (`src/api/bot_runner.py:245-255`) calls
  `step()` every `tick_s = 1.0` s. `step()` (`bot_runner.py:259-303`) runs `observe` + `legal_actions` for
  every bot on the event loop. Measured on `saves/game-20261219-203317.db` (4 bots, human's turn): 58-125 ms
  per bot, ~343 ms per tick, every tick, although no bot has a legal action and the seq never changed.
- What can change legality without a new seq: only the timed windows read with `now` in
  `src/engine/legal.py:182-254` (`state.held_play`, `state.reaction_pause`, reaction windows via
  `_release_due`). Everything else changes the seq (commits wake the runner through `notify`).
- Depends on T-0813 (same file and test module).
- Existing test to keep green: `tests/test_wait_reasons.py:506` `test_bot_runner_reports_a_stall_once` (calls
  `step()` twice with `legal_actions` patched to `[]`).

## Steps

1. `src/api/bot_runner.py` - remember `self._idle_seq: int | None`, the seq at which `step()` finished with no
   bot having a legal action. At the start of `step()`: when `seq == self._idle_seq` and the state has no
   `held_play` and no `reaction_pause`, return `False` without calling `observe` / `legal_actions`. Set
   `_idle_seq` only when the scan found no legal action for any bot (not when a bot was skipped as stuck or a
   move was rejected); clear it whenever a scan finds a legal action. No new config field.
2. `tests/engine/test_bot_runner.py` - `test_idle_runner_does_not_rescan_an_unchanged_state`: count
   `legal_actions` calls (monkeypatch a counting wrapper in `src.api.bot_runner`); two `step()` calls on the same
   seq with no bot to move -> one scan; after a human commit -> scans again; with a `reaction_pause` open on the
   same seq -> scans every call.

## Done when

- Two ticks on an unchanged, window-free state run the legal scan once.
- A new seq, or an open `held_play` / `reaction_pause`, always rescans.
- `test_bot_runner_reports_a_stall_once` and the full-round bot tests stay green.
- Anti-vacuity: the new test fails with the early return removed.

## QA

```bash
uv run pytest -q tests/engine/test_bot_runner.py tests/test_wait_reasons.py
uv run ruff check src/api/bot_runner.py tests/engine/test_bot_runner.py
uv run mypy src/api/bot_runner.py tests/engine/test_bot_runner.py
```

## Out of scope

- Moving `observe` / `legal_actions` to a thread or process; any change in `src/engine/**`.
- `tick_s`, `move_delay_s` or any `engine_config.json` value.

## Result

- `src/api/bot_runner.py` — `BotRunner._idle_seq` remembers the seq of a clean scan that found no
  legal action for any bot. `step()` returns `False` immediately when the seq is unchanged and
  `state.held_play` / `state.reaction_pause` are both `None`; it clears the field whenever a scan
  finds a legal action and does not set it when a bot was skipped as stuck or every candidate was
  rejected. `notify()` also clears it on a broadcast (a new game / loaded save swaps the store and
  its seq numbers restart, so an old idle seq must not be trusted after a broadcast).
- `tests/engine/test_bot_runner.py` — `test_idle_runner_does_not_rescan_an_unchanged_state`: counts
  `legal_actions` calls via a monkeypatched wrapper; unchanged window-free seq scans once, a human
  commit rescans, an open `reaction_pause` or `held_play` on the same seq rescans every call.
- QA:
  - `uv run pytest -q tests/engine/test_bot_runner.py tests/test_game_lock.py` → 21 passed
    (214.02 s, serial).
  - `uv run pytest -q tests/test_wait_reasons.py` → 35 passed (includes
    `test_bot_runner_reports_a_stall_once`).
  - `uv run ruff check src/api/bot_runner.py tests/engine/test_bot_runner.py` → all checks passed.
  - `uv run mypy src/api/bot_runner.py tests/engine/test_bot_runner.py` → success.
- Skipped: none.
- Note: server restart needed to load the changed runner.

### Anti-vacuity

- Test: `tests/engine/test_bot_runner.py::test_idle_runner_does_not_rescan_an_unchanged_state`.
- Disabled the early return in `BotRunner.step()` (`and False` in the idle-seq guard):
  `tests/engine/test_bot_runner.py:276: AssertionError: assert ['p2', 'p3'] == []` (second tick
  scanned again instead of skipping).
- Restored the guard: `1 passed in 1.76s`.

### Attempt 2

- `src/api/bot_runner.py` — `notify()` now clears `_idle_seq`, `_stuck` and `_stalled_seq`
  (all seq-keyed, all collide after a new game / loaded save swaps the store and seq numbers
  restart). Deleting the redundant per-scan `_idle_seq = None`; only the end-of-scan write and
  `notify()` touch it.
- `tests/engine/test_bot_runner.py` — after the idle skip: `notify()` clears a seeded stuck entry
  and `_stalled_seq`, and the next `step()` scans both bots again; once the reaction pause
  passes its fixed time, `step()` returns `True`, posts the release and the pause is gone.
  `test_bot_runner_reports_a_stall_once` stays green (it drives `step()` directly without a
  broadcast; between broadcasts `_stalled_seq` still suppresses repeats).
- QA (serial):
  - `uv run pytest -q tests/engine/test_bot_runner.py tests/test_game_lock.py tests/test_wait_reasons.py`
    → 56 passed (199.54 s).
  - `uv run ruff check src/api/bot_runner.py tests/engine/test_bot_runner.py` → all checks passed.
  - `uv run mypy src/api/bot_runner.py tests/engine/test_bot_runner.py` → success.
- Skipped: none.

#### Anti-vacuity (Attempt 2)

- Disabled the three `notify()` clears: `tests/engine/test_bot_runner.py:283:
  AssertionError: assert {(1, 'p2')} == set()`.
- Restored them: full QA above green.
