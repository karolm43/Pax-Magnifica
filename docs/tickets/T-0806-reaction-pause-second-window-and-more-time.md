---
id: T-0806
title: Reaction pause - a second window in the same step is not skipped; "More time" also moves the bluff close
status: open
owner: builder
scope: backend
created: 2026-12-19
---

## Goal

When one game step opens two protective reaction windows (after the speaker's vote: the "voted" window and the
speaker's Bribery window; two planets gained in one invasion) and the first closes at once because nobody can
react, the second still pauses for the players who can (Bribery is not lost in solo / bot games). A player who
asks for "More time" really gets 10 more seconds even when the window was going to close early at a bluff moment.

## Context

- Source: director audit 2026-12-19 wave 1 (`ponytail-audit` of `src/core/reaction_pause.py`), findings 1-4;
  findings 1-2 re-read by the director in the code.
- Rules: `docs/rules/R54.md` 54.10 (protective pauses), 54.12-54.13 (quick windows, bluff), `:59` "More time"
  (+10 s, once per player per window, also for an auto-passed eligible player). No new rule.
- Finding 1: `sync` (`src/core/reaction_pause.py:576-628`) `return`s after the first unseen window even when
  `reaction_window.quick_settle` closed it (`:620-627`, `state.reaction_pause = None`). The agenda emits two
  `AGENDA_VOTES_CAST/AFTER` windows in one state (`src/core/hooks/reactions_agenda.py:202-219`: `_KIND_VOTED`,
  then `_KIND_SPEAKER`); Bribery is playable only in the speaker one (`:909-915`). `PAUSE_POINTS`
  `:175-178`. Bluffing needs >= 2 human seats (`src/core/reaction_window.py:277-281`). `would_pause_stay`
  (`:640-686`) mirrors `sync` and must keep mirroring it (`:671-672` `return False`).
- Finding 2: `reaction_window.ask_for_time` (`src/core/reaction_window.py:435-446`) adds to `seconds` but not to
  `closes_after`; `expired` (`:108-114`) uses `min(seconds, closes_after)`. Same helper serves Sabotage
  (`src/core/card_hold.py:424-434`).
- Lean (findings 3-4): `require_clear` (`reaction_pause.py:694-696`) has no caller (only it uses the `timing`
  import `:75`); `queued_plays._remember_window` trims with a literal `[-32:]`
  (`src/core/queued_plays.py:362`) while `reaction_pause` uses `_SEEN_LIMIT = 32` (`:85, :580`);
  `reaction_pause._seating` (`:344-346`) is a copy of `card_hold._seating` (`src/core/card_hold.py:66-68`).

## Steps

1. Tests first: `tests/test_reaction_pause.py` - two unseen pause-point windows in one state, the first
   all-auto-passed with quick windows and no bluff, the second with an eligible player holding a playable card ->
   `sync` leaves a pause open on the second; `would_pause_stay` agrees. `tests/test_reaction_window.py` (or
   `tests/test_reaction_bluff.py`) - `ask_for_time` after `closes_after` is set delays expiry by 10 s. Both fail
   now.
2. `src/core/reaction_pause.py` - `sync` continues to the next unseen window after a quick-settle; same in
   `would_pause_stay`.
3. `src/core/reaction_window.py` - `ask_for_time` shifts `closes_after` too when it is set.
4. Lean: delete `require_clear` (+ unused import); `queued_plays` uses `reaction_pause._SEEN_LIMIT`; one
   `_seating` (import it from one module into the other).

## Done when

- Step 1 tests fail with Steps 2-3 reverted and pass with them (anti-vacuity in `## Result`).
- Reaction / timing / agenda tests stay green.

## QA

```bash
uv run pytest -q tests/test_reaction_pause.py tests/test_reaction_window.py tests/test_reaction_bluff.py
uv run pytest -q -n auto -k "reaction or pause or bluff or timing or bribery" tests --ignore=tests/engine
uv run ruff check src/core/reaction_pause.py src/core/reaction_window.py src/core/queued_plays.py src/core/card_hold.py
uv run mypy src/core/reaction_pause.py src/core/reaction_window.py src/core/queued_plays.py src/core/card_hold.py
```

## Out of scope

- `triggers.py` queue order (T-0764 done), frontend banner.
