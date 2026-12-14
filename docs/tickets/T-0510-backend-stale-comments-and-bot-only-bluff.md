---
id: T-0510
title: Backend tidy - stale comments, unreachable bot-seat filter, no bluff delay in a bots-only game, real deadline asserts
status: done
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

## Result

- `src/core/bot_seat.py`: `human_seat_count` no longer filters `eliminated_players`
  (elimination deletes the player from `state.players`, `core/elimination.py:287`); docstring says so.
- `src/core/reaction_window.py` (extra file, minimal + necessary): `bluffing()` gate
  `human_seat_count(state) != 1` -> `>= 2`, so a bots-only (0-human) game gets no bluff
  delay either; 1-human solo behaviour unchanged (existing solo tests), 2+ humans keep
  the bluff schedule (existing `test_two_human_seats_keep_the_bluff_schedule`). This
  central gate is what `reaction_pause.py`/`card_hold.py` both consult, so no change
  was needed there.
- Comments only: `src/core/agenda_phase.py` (Activity feed now reads `blocked` ->
  `agenda.cannot_vote`, T-0418), `src/core/activity.py` and the TS mirror (`position`/
  `planet` also carry an exploration `card_revealed` draw, T-0487). Note: the ticket's
  `frontend/src/entities/data/boardQueries.ts` does not exist; the file lives at
  `frontend/src/api/boardQueries.ts` - comment-only edit there.
- `tests/test_reaction_bluff.py`: new `test_bots_only_game_closes_reaction_window_without_bluff_delay`
  (passive bots close at open; autonomous bot pass closes at once; autonomous with
  nothing playable closes at open) + `_bots_only_agenda` helper; `test_human_seat_count_*`
  now simulates elimination by deleting the player. Interpretation note: Step 3's
  "a game with one human keeps it" retained the existing R54/T-0421 solo behaviour
  (1 human = no bluff, covered by the solo tests); "keeps the bluff" holds for 2+ humans.
- `tests/test_reaction_pause.py`: the two API deadline tests (now at the former
  :229/:265 asserts, lines shifted by T-0484/T-0485) turn quick windows ON and assert
  real timestamps (`opened_at + seconds == 105.0`, `auto_pass_at["p3"] > 0`, unchanged
  after early release) instead of `None == None`. Collateral: `test_domyslnie_quick_z_bluffem_8_s`
  used an empty `GameState()` (0 humans -> no longer bluffing); it now builds two human
  seats so it still asserts the quick+bluff defaults.

### Anti-vacuity

- Bots-only test vs old gate: temporarily edited `reaction_window.bluffing` back to
  `human_seat_count(state) != 1` (edit tool on my own file only), ran
  `uv run pytest -q tests/test_reaction_bluff.py::test_bots_only_game_closes_reaction_window_without_bluff_delay` ->
  FAILED at `tests/test_reaction_bluff.py:333` (`assert not reaction_window.bluffing(passive)` ->
  `AssertionError: assert not True`). Restored `>= 2`: the test and
  `test_human_seat_count_*` + both deadline tests green (4 passed).
- Comment-only changes: no behaviour to revert.

### QA

- `uv run pytest -q tests/test_reaction_bluff.py tests/test_reaction_pause.py tests/test_reaction_pacing.py tests/test_activity.py tests/test_agenda_phase.py` -> 282 passed.
- `uv run ruff check src/core/bot_seat.py src/core/agenda_phase.py src/core/activity.py tests/test_reaction_bluff.py tests/test_reaction_pause.py` -> All checks passed. (Also `ruff check src/core/reaction_window.py` clean.)
- `uv run mypy src/core/bot_seat.py src/core/agenda_phase.py src/core/activity.py tests/test_reaction_bluff.py tests/test_reaction_pause.py` -> Success, no issues (also clean for `reaction_window.py`).
- `cd frontend && npx tsc --noEmit -p tsconfig.app.json` -> exit 0 (comment-only TS edit).
- Skipped: full suite / `tests/engine` (outside ticket QA scope). No commit (orchestrator owns it).

### Attempt 2

Reviewer CHANGES_REQUESTED fixes:
- `tests/test_reaction_bluff.py` elimination sub-case no longer vacuous: p3 is set back
  to `ControlType.HUMAN` (count asserted 2) before `del state.players["p3"]`, so the
  final assert proves the absent-seat semantics `bot_seat.py` relies on (2 -> 1).
- `docs/rules/R54.md` (54.13, after the 2026-12-12 solo line): one added line - a game
  with fewer than two human seats (solo or bots-only) has no bluff delay, matching the
  `human_seat_count(state) >= 2` gate in `core/reaction_window.bluffing`.

Anti-vacuity (attempt 2): temporarily commented out the `del state.players["p3"]` line
(edit tool only) and ran `test_human_seat_count_counts_only_active_humans` -> FAILED at
`tests/test_reaction_bluff.py:217` (`assert bot_seat.human_seat_count(state) == 1` ->
`AssertionError: assert 2 == 1`); restored the `del` -> green in the full QA run below.
(The R54 line is documentation matching the already-proven `>= 2` gate; no behaviour to revert.)

QA (attempt 2):
- `uv run pytest -q tests/test_reaction_bluff.py tests/test_reaction_pause.py tests/test_reaction_pacing.py tests/test_activity.py tests/test_agenda_phase.py` -> 282 passed.
- `uv run ruff check src/core/bot_seat.py src/core/agenda_phase.py src/core/activity.py tests/test_reaction_bluff.py tests/test_reaction_pause.py` -> All checks passed.
- `uv run mypy src/core/bot_seat.py src/core/agenda_phase.py src/core/activity.py tests/test_reaction_bluff.py tests/test_reaction_pause.py` -> Success, no issues.
