---
id: T-0346
title: Grouped pass record never reveals who held a playable card (timeout counts as a pass)
status: done
owner: builder
scope: backend
created: 2026-12-11
---

## Goal

When a reaction pause closes, the Activity feed lists everyone who did not play anything in it as "passed" -
including a player who simply let the timer run out. Today a player who held a playable card and did not answer
is missing from that list while everyone the engine auto-passed is on it, so the feed tells the table who had a
card. After this ticket the list depends only on who played, never on hand contents.

## Context

- Found by the Opus review 2026-12-11 of `b96d720a` (T-0333). User rule (no hand-information leak):
  `docs/tickets/QUEUE.md:118-123`; hybrid visibility (grouped record at close, never auto/manual):
  `QUEUE.md:125-128`; `docs/rules/R54.md` §54.13.
- Leak chain: the engine auto-passes at window open every eligible player with no playable reaction
  (`src/core/reaction_window.py:246-252`, `not has_playable_reaction(...)`); `record_pause_passed`
  (`src/core/reaction_window.py:341-386`) publishes only players in `passed` (`:368-371`). On expiry
  (`src/core/reaction_pause.py:394`) and on the window passing (`reaction_pause.py:259`) the players still missing
  from `passed` are exactly those holding a playable card who did not answer. The T-0333 test even asserts the leak:
  `tests/test_activity.py:2788` ("p3 never answered") -> record `[p1, p2]` (`:2804-2807`).
- Fix: a timeout or a window passing is a pass for every eligible player who did not play. Publish
  `eligible - played` in seating order for EVERY close path (manual quick-close, expiry, quick settle, window
  passing). Keep: seating order (never `passed` order, `reaction_window.py:361-364`), no auto/manual wording.
  The AFK strike bookkeeping (`record_timeout`, `reaction_window.py:389+`) is private and stays as is.
- Second exclusion to remove: `src/core/activity.py:2107-2112` drops passers who have an `action_card` fact in
  the same commit - duplicate of `pause.played` that ignores promissory notes and components. Rely on
  `pause.played` alone (`note_pause_played`, `reaction_window.py:324-338`).
- `note_pause_played` callers: `action_cards.play_action_card`, `promissory_play.play` (docstring `:327-328`);
  T-0316 adds queued plays. Verify that a faction-component / leader window use (`src/core/faction_components.py`
  `_use_in_window` / `play`) also marks `played`; if not, call it there too (otherwise a player who used a
  component would be listed as "passed").
- Nits from the same review, fold in: stale comment `src/core/game_state.py:1928` says the bluff close falls at
  "50-100%" - code `BLUFF_MIN_FRACTION = 0.25` and R54 §54.13 say 25-100%; rewrite the comment in English.
  `tests/rulings_status.json:191` (`C_action_cards/plagiarize/3`) still says "before deciding targets,
  technologies, or variable costs" - T-0336's rule: only the deferred technology choice comes after the window
  opens; reword to that.
- Depends on T-0353 being committed (same `activity.py`, `faction_components.py`, `tests/test_activity.py`;
  T-0353 makes `played` mean "a play actually resolved", which this ticket's membership rule relies on).

## Steps

1. `src/core/reaction_window.py` `record_pause_passed` - publish every eligible player not in `played`, in
   `eligible` order; the `passed` argument no longer decides membership (keep or drop the parameter, update all
   callers in `src/core/reaction_pause.py`). Update the docstring.
2. `src/core/activity.py:2107-2112` - drop the `action_card`-fact filter; keep the grouped entry shape.
3. `src/core/faction_components.py` - call `reaction_window.note_pause_played` on a successful window use (and on
   queueing, if T-0316 does not already) when it is missing.
4. `src/core/game_state.py:1928` comment, `tests/rulings_status.json:191` note - as in Context.
5. `tests/test_activity.py` - rewrite the T-0333 expiry test: p3 never answered -> record `[p1, p2, p3]`; new
   tests: (a) window passing with one silent holder lists all non-players; (b) a player who used a faction
   component in the pause is not listed; (c) a promissory-note player is not listed; (d) the record is identical
   for two states that differ only in whether p3 holds a playable card (hand-independence regression).

## Done when

- For any close path the grouped record = eligible minus players who played, in seating order.
- Test (d) proves two different hands give the same record.
- `test_activity.py`, `test_reaction_pause.py`, `test_reaction_window.py`, `test_queued_plays.py`,
  `test_ruling_coverage.py` green.

## QA

```bash
uv run pytest -q tests/test_activity.py tests/test_reaction_pause.py tests/test_reaction_window.py tests/test_queued_plays.py tests/test_ruling_coverage.py tests/test_faction_components.py
uv run ruff check src/core/reaction_window.py src/core/reaction_pause.py src/core/activity.py src/core/faction_components.py src/core/game_state.py tests/test_activity.py
uv run mypy src/core/reaction_window.py src/core/reaction_pause.py src/core/activity.py src/core/faction_components.py src/core/game_state.py tests/test_activity.py
```

## Out of scope

- Bluff timing of engine auto-passes (T-0338); Sabotage-hold grouped records; frontend copy (T-0347).

## Result

Changed files:

- `src/core/reaction_window.py` - `record_pause_passed` now publishes `eligible` minus
  `played` in seating (`eligible`) order for every close path; the `passed` parameter is
  dropped (membership never reads the private `passed` list, so a timeout / window passing
  counts as a pass and no hand content leaks). Docstrings updated (`note_pause_played`
  lists the faction-component caller and the T-0353 queued-play rule). AFK `record_timeout`
  bookkeeping untouched.
- `src/core/reaction_pause.py` - all four `record_pause_passed` callers updated to the new
  signature (window passing in `sync`, quick settle in `sync`, `answer_pause` quick-close,
  expiry in `release`); `settle_quick` caller in `reaction_window.py` likewise.
- `src/core/activity.py` - dropped the `action_card`-fact filter in `derive_activity`
  (direct plays are already excluded via `pause.played` at record time). The T-0353
  `queued_played` exclusion is KEPT deliberately: a queued play resolves only after the
  pause closed and its record was published, so `pause.played` cannot exclude it; dropping
  that filter too would break the T-0353 semantics pinned by `test_queued_plays.py` /
  `test_reactions_passed_excludes_a_player_who_played_a_card` (resolver excluded, returned
  play stays a passer). Comment explains both halves.
- `src/core/faction_components.py` - `_use_in_window` now calls
  `reaction_window.note_pause_played` on its clone after validation (before the effect),
  so an immediately-resolving window use excludes the user from the grouped record. The
  queue-validation probe discards its clone, so queueing still does not mark (T-0353).
- `src/core/game_state.py` - bluff comment rewritten in English with the correct 25-100%
  range (`BLUFF_MIN_FRACTION = 0.25`, R54 §54.13).
- `tests/rulings_status.json` - `C_action_cards/plagiarize/3` note reworded: targets and
  variable costs are decided before the Sabotage window opens; only the deferred
  technology choice comes after it opens (T-0336).
- `tests/test_activity.py` - T-0333 expiry test rewritten (silent p3 now in `[p1, p2, p3]`,
  all three fact shapes identical); new tests: (a) window passing via `sync` lists all
  non-players with a silent holder; (b) faction-component user (Quash, resolves at once)
  not listed and `pause.played == ["p1"]`; (c) promissory-note player (Political Favor,
  resolves at once) not listed; (d) hand-independence regression - p3 holding a playable
  `lead_rider` vs a non-fitting `salvage` give the identical record `[p1, p3]` while their
  private `passed` lists differ; plus a same-commit `action_card`-fact test pinning the
  dropped filter.

### Anti-vacuity

Each production change temporarily reverted by editing only my own files, named tests run
red, then restored and run green (10 `reactions_passed` tests green at the end):

- Membership (record_pause_passed back to passed-based): 
  `test_reactions_passed_grouped_only_at_close_and_no_auto_manual_split`,
  `test_reactions_passed_window_passing_lists_all_non_players` and
  `test_reactions_passed_record_independent_of_hands` FAILED (3 failed; e.g. the holder
  variant produced no entry at all - `assert (None is not None)` on
  `entry.action == "reactions.passed"`).
- Component marking (note_pause_played call commented out):
  `test_reactions_passed_excludes_faction_component_user` FAILED -
  `used.reaction_pause.played == []` vs `["p1"]` (test_activity.py:3060).
- Activity filter (`action_card` restored to the played set):
  `test_reactions_passed_keeps_passer_with_action_card_fact_in_same_commit` FAILED -
  `assert ['p1'] == ['p1', 'p2']` (test_activity.py:3148), with the `action_card` fact for
  p2 asserted present in the same entry.

### QA

- `uv run pytest -q tests/test_activity.py tests/test_reaction_pause.py tests/test_reaction_window.py tests/test_queued_plays.py tests/test_ruling_coverage.py tests/test_faction_components.py`
  -> **229 passed** (run twice; the second after a type-annotation-only fix in the new
  test (d) helper).
- `uv run ruff check src/core/reaction_window.py src/core/reaction_pause.py src/core/activity.py src/core/faction_components.py src/core/game_state.py tests/test_activity.py`
  -> All checks passed.
- `uv run mypy src/core/reaction_window.py src/core/reaction_pause.py src/core/activity.py src/core/faction_components.py src/core/game_state.py tests/test_activity.py`
  -> Success: no issues found in 6 source files.
- Skipped: full suite / frontend QA (out of scope, parallel builders active in the tree);
  no frontend copy change (T-0347).

Open questions: none. One interpretation note for review: Step 2 was applied as dropping
only the `action_card` filter (its literal wording), keeping T-0353's `queued_played`
exclusion for the reason above - if the reviewer wants that filter gone too, the T-0353
queued tests must change with it.
