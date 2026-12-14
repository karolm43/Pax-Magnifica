---
id: T-0510
title: Backend tidy - stale comments, unreachable bot-seat filter, no bluff delay in a bots-only game, real deadline asserts
status: open
owner: builder
scope: backend
created: 2026-12-14
---

## Goal

Several reviewers left small backend follow-ups: comments that describe old behaviour, a filter that can never run,
bots-only games that still wait the human bluff delay in every reaction window, and two tests whose deadline asserts
compare `None == None`. None is visible to a player today, but each one misleads the next worker or slows bot games.
This ticket clears them.

## Context

- `src/core/agenda_phase.py:1141-1142` - comment says Activity ignores `blocked`; T-0418 made Activity show "could not
  vote" (`docs/tickets/QUEUE.md` T-0418 row).
- `src/core/activity.py:204-208` - stale field comments (T-0487 nit); also `frontend/src/entities/data/boardQueries.ts:698-703`
  (same nit) - frontend comment only.
- `src/core/bot_seat.py` `human_seat_count` - the eliminated-seat filter is unreachable (elimination removes the player);
  0-human games keep the bluff delay (T-0421 nits). Bluff: `src/core/reaction_pause.py` / `src/core/card_hold.py`
  (T-0338), rule `docs/rules/R54.md:75` (bluff applies when Quick windows are on; a solo game closes at once, R54 54.13).
  A bots-only game (arena, playtest harness) has no human to hide anything from: no bluff delay.
- `tests/test_reaction_pause.py:229,265` - deadline asserts run with quick windows off, so they compare `None == None`
  (T-0449 note, `docs/tickets/QUEUE.md:208-211`).

## Steps

1. `src/core/agenda_phase.py`, `src/core/activity.py`, `frontend/src/entities/data/boardQueries.ts` - comments only, to
   match today's behaviour.
2. `src/core/bot_seat.py` - remove the unreachable filter; bluff delay is 0 when the game has no human seat.
3. `tests/test_reaction_bluff.py` - a bots-only game closes a reaction window without the bluff delay; a game with one
   human keeps it.
4. `tests/test_reaction_pause.py:229,265` - turn quick windows on in those two tests so the deadline is a real number.

## Done when

- Comments match the code; the bots-only test passes and fails with the old `human_seat_count` (Anti-vacuity).
- The two deadline asserts compare real timestamps.

## QA

```bash
uv run pytest -q tests/test_reaction_bluff.py tests/test_reaction_pause.py tests/test_reaction_pacing.py tests/test_activity.py tests/test_agenda_phase.py
uv run ruff check src/core/bot_seat.py src/core/agenda_phase.py src/core/activity.py tests/test_reaction_bluff.py tests/test_reaction_pause.py
uv run mypy src/core/bot_seat.py src/core/agenda_phase.py src/core/activity.py tests/test_reaction_bluff.py tests/test_reaction_pause.py
```

## Out of scope

- Bluff range settings, Quick windows UI, any other comment.
