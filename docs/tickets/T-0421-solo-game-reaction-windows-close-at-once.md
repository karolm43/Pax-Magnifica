---
id: T-0421
title: Solo game - a reaction window closes at once when the only human has nothing to play
status: open
owner: builder
scope: backend
created: 2026-12-12
---

## Goal

In a game with one human and bots, the player no longer waits 2-8 s on every protective pause or Sabotage hold
in which they have nothing to play. If the human holds a matching card, the pause still waits for their answer
(up to the host's window length). Multiplayer games (2+ humans) behave exactly as today.

## Context

- Rule: T-0420 adds the user decision 2026-12-12 to `docs/rules/R54.md` 54.13. Read it first.
- Seat kind: `PlayerState.control_type` (`src/core/game_state.py:736`, enum `:47-56`). The single arbiter
  for "engine decides for this seat" is `src/core/bot_seat.py:23-46`; add the human-count helper there
  (e.g. `human_seat_count(state) -> int`, counting `ControlType.HUMAN` among active, non-eliminated players)
  so the rule lives in one place (RULES 43.1a central points).
- Bluff code, all in `src/core/reaction_window.py`: `bluffing(state)` `:267-269`, `bluff_offset` `:272-284`,
  `schedule_auto_passes` `:287-303` (no-op unless `bluffing`), `quick_settle` `:306-322`, `closes_early`
  `:262-264`, `settle_quick` `:478-503` (shared by pause and hold).
- Pause open path: `src/core/reaction_pause.py:551-596` (`auto_passers` -> `schedule_auto_passes` ->
  `quick_settle` -> drop the pause). Hold path: `src/core/card_hold.py:171-173,185-194` and `pass_hold`
  `:414-421` (autonomous bots' pass lands at the bluff moment). In a hold the human is usually the card player
  and not eligible, so the rule must be "solo game => no bluff", not "human auto-passed => close".
- Simplest correct change: `bluffing(state)` returns `False` when `human_seat_count(state) == 1`. With quick
  windows ON, all engine auto-passes then close the window immediately (`closes_early`); autonomous bots'
  passes land at once. With quick windows OFF the fixed length is untouched.
- Existing tests that assume bluff with a single human seat will change: `tests/test_reaction_bluff.py`
  (`:43`, `:97`, `:138`, `:150`, `:161`), `tests/test_reaction_pause.py:370,396,431`,
  `tests/test_reaction_pacing.py:335`. Where a test is about bluff mechanics, give its state two human seats
  (fixture change), do not weaken the assertion.
- Redaction stays: `src/core/visibility.py:179-198` - nothing new is published.
- Fuzz/bots: `src/engine/` does not read bluff timing; no change there.

## Steps

1. `src/core/bot_seat.py` - add `human_seat_count(state)` with a docstring citing R54 54.13 (2026-12-12).
2. `src/core/reaction_window.py` - `bluffing(state)` returns `False` for a solo game; comment cites the decision.
3. `tests/test_reaction_bluff.py` - new tests: (a) solo game, human has no playable card -> pause dropped at open,
   no `closes_after`; (b) solo game, human holds a matching card -> pause stays open, waits for the human, closes
   on their pass; (c) solo Sabotage hold with an autonomous bot -> the bot's pass closes the hold at once;
   (d) two human seats -> bluff schedule unchanged (existing behaviour).
4. Fix the fixtures of the existing bluff tests listed in Context (two human seats) so they keep testing bluff.

## Done when

- Solo: a window where the human has nothing closes in the same request that opened it; the human still gets
  their full window when they hold a matching card.
- 2+ humans: byte-identical behaviour (existing tests green after fixture-only changes).
- Guards green: `tests/test_reaction_pause.py`, `tests/test_reaction_bluff.py`, `tests/test_reaction_pacing.py`,
  `tests/test_card_hold*.py`, `tests/test_actor_guard.py`.

## QA

```bash
uv run pytest -q tests/test_reaction_bluff.py tests/test_reaction_pause.py tests/test_reaction_pacing.py tests/test_bot_seat.py
uv run pytest -q -n auto --dist worksteal -k "reaction or hold or pause or bluff"
uv run ruff check src/core/bot_seat.py src/core/reaction_window.py tests/test_reaction_bluff.py
uv run mypy src/core/bot_seat.py src/core/reaction_window.py tests/test_reaction_bluff.py
```

If `tests/test_bot_seat.py` does not exist, drop it from the command and put the helper test in
`tests/test_reaction_bluff.py`.

## Out of scope

- Window length defaults, quick-window defaults, multiplayer bluff, frontend (the countdown already follows the
  server's close). `src/engine/`.
