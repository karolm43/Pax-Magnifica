---
id: T-0906
title: A waiting reaction can be taken back, a reopened window gives time to decide, an exploration card without a choice resolves itself
status: done
owner: builder
scope: mixed
created: 2026-12-24
---

## Goal

Two players play a card in the same window. After the first one resolves, the second player may still take theirs back, and always has at least 6 seconds to decide.
Nobody else learns that a card was waiting or was taken back. An exploration card that leaves nothing to choose resolves without a click.

## Context

- Spec: `docs/plans/notices-and-decisions.md` sections 3 and 3a (user's yes 2026-12-24). This ticket is the engine and API side; the screen is T-0908.
- Rulings: `docs/rules_tirules/R_abilities.md:36-37,62-74`: a player decides when their turn in the window comes. Our summary: `docs/rules/R54.md` 54.11, 54.17.
- Rulings check of 2026-12-24: no ruling forbids taking back a play that was not announced yet, and none describes it: the source is the user's decision Q8.
  Announcing is the binding act (`C_action_cards.md:471-476`), so the limit is the **start** of the owner's own Sabotage hold.
- **A take back is not a decline.** A real Pass stays one: `R_abilities.md:72-73` lets a player who declined return only after another player resolved. Today R54 books a queued play as
  the player's answer. Sentences to change: `docs/rules/R54.md:58` (draw), `:59` (a queued play counts as a click), `:111` (reserved; no second play), `:112` (coming back), `:113`
  (reopened window), `:114` (own close moment), `:116` (queue = answer, nobody comes back).
- Tests that hold today's meaning: `tests/test_queued_plays.py:141` (second play refused: stays true while the first one waits), `:439` (reason after answering), `:1191` (queue looks
  like a pass to others: must stay true, also for a take back).
- Queue: `src/core/queued_plays.py` - `enqueue_or_notice`, `mark_answered`, `_return_entry` (private notice), `resolve_next` (drops the window key, line 419), `drain`.
- Pause: `src/core/reaction_pause.py` - `sync` (726) opens it, `answer_pause` (838) is the one close logic, `window_key` (432).
- Clock: `src/core/reaction_window.py` - `close_moment` (60), `start_clock` (77), `auto_passers` (231), `settles_now` (275), `answer` (301).
- A window reopens on two paths: `resolve_next`, and after a Sabotage hold (`src/core/card_hold.py:498-501`, `released_hold_window_key`).
- `auto_passers` passes for a player without another playable card. For the owner of a waiting play that would skip the question: in solo the window closes at once and the
  play resolves in the same settle.
- **Keep needs no new route**: it is the existing `POST /reaction-pause/pass` (open also to a player the engine has passed for).
- Privacy: a queue commit uses the pass label (`src/core/settle_labels.py:14-27`); `src/core/visibility.py:109,157,169-222` hides the queue. `close_moment` reads the public
  `situation_seq`, so a take back must not change that counter.
- Exploration: `src/core/exploration.py` `_auto` (1206) already draws when there is no choice; `options_for` (1127), `resolve` (1512), `finish` (1679). UI rule: `docs/UI_DECISIONS.md` (g).
- Guards: `tests/test_actor_guard.py`, `tests/test_visibility.py`, the route coverage list that names `/strategy/secondary/unqueue` as manual, `tests/test_ruling_coverage.py`.

## Steps

1. `docs/rules/R54.md` 54.11 and 54.17: both decisions with source and date, before the code.
2. `src/core/queued_plays.py`: `take_back(state, player_id)`. Allowed while the play is in the queue, also during the Sabotage hold of somebody else's play; `ValueError` when there
   is none (the owner's own play already in the hold is no longer in the queue). The card is free at once. If the pause of its window is open, the owner is no longer passed or
   answered there and may play again.
3. `src/core/reaction_window.py`, `reaction_pause.py`: a human owner of a waiting play for this window is not auto-passed when it reopens, except by their own declared pass or
   "Skip all reactions" (that means Keep). Bots keep today's behaviour.
4. Same files, `src/core/game_state.py`: a network window that reopens after a play resolved, on both paths, draws from 6 s up to today's maximum, with today's skew. The floor
   depends only on the public fact that it reopened. A new field has a default; old saves load. First windows and an early close by clicks do not change: when every person has
   clicked and an autonomous bot is asked too, `_shorten_to_floor` still gives 3 s, because no person is deciding any more.
5. `src/api/routers/reaction_pause.py`: `POST /reaction-pause/take-back` with `actor: ActorId`, committed under the pass label. Classify it in the route coverage list with a reason.
6. `src/api/web_game.py`, `frontend/src/entities/data/types.ts`: the pause payload says that it reopened and after which public play; `queuedPlays` stays the owner's only.
7. `src/core/exploration.py`: a drawn card with exactly one enabled option, without parameters and without a "may", resolves itself; an exploration with nothing left to decide
   finishes itself. A skip next to an effect is a choice. The bot uses the same path.
8. Tests in `tests/test_queued_plays.py`, `tests/test_reaction_pacing.py`, `tests/test_visibility.py`, `tests/test_exploration.py`.

## Done when

- Active player plays Morale Boost, the other one has Skilled Retreat waiting: after Morale Boost the window is open, the other player takes the card back, it is in the hand, the
  combat goes on, and they can play another card in that window.
- The same works in the first window, before anything resolved: take back, then another card. After a real Pass a play is still refused there.
- Keep, no answer and a declared pass all let the waiting play resolve.
- Solo: the window waits for the human owner of a waiting play even when nobody holds another card.
- Over many seeds a reopened window lasts 6 to 10 s in combat and 6 to 20 s outside; the draw is the same with and without a waiting play.
- What a third player receives (state, label, history, Activity) is the same whether the owner keeps, takes back or had nothing. Undo and Hold tell nothing either.
- Take back after the card went on the table is 422 without a commit.
- An attachment explored on a planet needs no click; a card with a choice still asks.

## QA

```bash
uv run pytest -q tests/test_queued_plays.py tests/test_reaction_pacing.py tests/test_reaction_pause.py tests/test_reaction_bluff.py tests/test_card_hold.py
uv run pytest -q tests/test_visibility.py tests/test_actor_guard.py tests/test_ruling_coverage.py tests/test_hold_rewind.py tests/test_player_undo.py tests/test_exploration.py
uv run pytest -q tests/engine/test_route_coverage.py tests/engine/test_actions_parity.py tests/engine/test_parity_social.py
uv run pytest -q tests/test_exploration_api.py tests/test_frontier_cards.py tests/test_pax_exploration.py tests/test_pax_gate_exploration_tech.py tests/test_technologies_actions.py tests/test_deck_piles.py tests/test_action_cards.py
uv run pytest -q tests/rulings_general/test_rulings_exploration.py tests/rulings_general/test_rulings_entropic_scar.py tests/factions/test_flows_explores.py tests/factions/test_flows_action_cards.py tests/factions/test_naaz.py tests/engine/test_legal_windows.py
uv run pytest -q tests/test_activity.py tests/test_save_resume.py
uv run ruff check src tests
uv run mypy src tests
cd frontend
npx tsc --noEmit -p tsconfig.app.json
```

## Out of scope

- The screen: buttons and texts (T-0908), look (T-0909).
- Order of resolution, who is asked, length of first windows.
- Bots taking a play back.

## Result

Implemented T-0906 steps 1-8. Rules first: R54 54.11/54.17 now record the take-back (Q8,
2026-12-24), the reopened-window 6 s floor, the waiting owner's exemption from auto-pass, and
the privacy contract (pass label, no `situation_seq` move), replacing the sentences that
booked a queued play as a decline.

Changed files (ticket scope): `docs/rules/R54.md`; `src/core/queued_plays.py` (`take_back`,
reopen marker on the direct path); `src/core/reaction_window.py` (6 s floor draw,
`_waiting_owner_exempt` in `auto_passers`); `src/core/reaction_pause.py` (marker consumed in
`sync`, `reopened_after_*` stamped, clock + auto-pass wired, mirrored in `would_pause_stay`);
`src/core/game_state.py` (`ReactionPause.reopened*` with defaults, `WindowReopen` +
`GameState.pending_window_reopen` default `None`); `src/core/exploration.py` (no-choice card
resolves itself via `_auto_resolve_current` - one enabled option, no params, no "may" in the
card text, `manual` never auto - and a finished exploration finishes itself; triggered from
`_auto`, `draw`, `choose`, `resolve`'s tail, frontier start and `after_grant`, so the bot's
`exploration_draw/resolve/finish` actions share the path); `src/api/routers/reaction_pause.py`
(`POST /reaction-pause/take-back`, `actor: ActorId`, pass label); `src/api/web_game.py`
(`reopened`/`reopenedAfter` in the pause payload; `queuedPlays` untouched, owner-only);
`frontend/src/entities/data/types.ts` (types only); tests in `tests/test_queued_plays.py`,
`tests/test_reaction_pacing.py`, `tests/test_visibility.py`, `tests/test_exploration.py`;
route coverage classification in `tests/engine/test_route_coverage.py` (deliberate: bots never
take a play back).

Really-needed files outside the listed scope: `src/core/card_hold.py` -
`_drop_queued_pause_key` must stamp the reopen marker on the Sabotage-hold path (the held
card/counter is only known there; `drain` sees only the released key), and
`src/core/visibility.py` - `_clear_queue_bookkeeping` must clear the new marker on
projections, exactly like `released_hold_window_key`. Both are one-to-one neighbours of the
change; no other file types were touched. 8 existing `test_exploration.py` tests were updated
to the new no-click flow (they asserted manual resolution/finish/choice at those points;
their original intents - deck choice, order, discard fate, Freelancers grant - are kept).

Decisions worth a reviewer's eye: (1) take-back removes the owner from `passed` AND
`answered` in the open pause (ticket step 2) - it does not count as a closing click there,
so the owner can play again in that window; a real Pass in the reopened window is the Keep
click. (2) ~~The exemption does not override "only when involved" (auto-pass = Keep for a
waiting owner in an uninvolved window)~~ (outdated, see Attempt 2: the exemption covers "only when
involved" too); declared pass and "Skip all reactions" do override.
(3) "may" detection is a whole-word regex over the card's texts+notes: conservative false
negatives (e.g. Enigmatic Device asks) rather than a wrong auto-resolve. (4) Auto-finish
discards the exploration `log` with the window, as manual finish already did.

QA (run once at the end; servers/saves untouched):
- `uv run pytest -q -n 4 tests/test_queued_plays.py tests/test_reaction_pacing.py tests/test_reaction_pause.py tests/test_reaction_bluff.py tests/test_card_hold.py` - 233 passed.
- `uv run pytest -q -n 4 tests/test_visibility.py tests/test_actor_guard.py tests/test_ruling_coverage.py tests/test_hold_rewind.py tests/test_player_undo.py tests/test_exploration.py` - 528 passed.
- `uv run pytest -q -n 4 tests/engine/test_route_coverage.py tests/engine/test_actions_parity.py tests/engine/test_parity_social.py` - 27 passed.
- `uv run ruff check src tests` - 5 errors, ALL in the parallel T-0912 builder's untracked files (`tests/test_event_moment_walk.py`, `tests/test_hidden_information_walk.py`); none in this ticket's files (re-checked clean on the changed files).
- `uv run mypy src tests` - 1 error in the same T-0912 file (`test_event_moment_walk.py:315` lambda inference); my files re-checked clean (`Success: no issues found in 6 source files`). After those two cleanups I re-ran `tests/test_queued_plays.py tests/test_exploration.py` - 83 passed.
- `cd frontend && npx tsc --noEmit -p tsconfig.app.json` - clean.
Skipped: Playwright (per test budget; no screen work in this ticket), full suite, `tests/engine/` beyond the QA-named files.

### Anti-vacuity

Each production change was temporarily disabled in place (edit only, then restored) and the
new tests re-run:
- `queued_plays.take_back` forced to raise - `test_take_back_in_the_first_window_then_play_another_card`,
  `test_take_back_in_the_reopened_window_after_resolve`,
  `test_take_back_during_another_players_sabotage_hold`,
  `test_take_back_commit_is_a_pass_commit_for_other_players` red (4 failed; the
  refusal-only test stayed green by design); e.g. taking back answered
  `422 {"p1 player has no queued play waiting to take back."}` instead of 200. Restored: green.
- `reaction_window.close_moment` floor forced to `None` -
  `test_reopened_close_moment_floor_over_many_seeds` red at `assert 6.0 <= reopened` got
  `4.0`. Restored: green.
- `reaction_window._waiting_owner_exempt` forced `False` -
  `test_waiting_owner_not_auto_passed_but_declared_pass_means_keep` and
  `test_solo_reopened_window_waits_for_the_waiting_owner` red (the solo pause settled at
  `sync`: `assert None is not None`). Restored: green.
- `exploration._auto_resolve_current` forced to return -
  `test_attachment_card_needs_no_click` red (exploration still open with the Dyson Sphere
  revealed, `card_id='ds'`, log empty); `test_card_with_a_choice_still_asks` stayed green
  (it must not auto-resolve either way). Restored: green.

Open questions: none. The reopened-payload stamp on the Sabotage-cancel path names the
cancelled/cancelling public card held at drop time (best available public fact).

### Attempt 2

Rework after both reviews (points 1-10 of the rework brief). Correction to attempt 1's
decision (2): **"only when involved" does NOT auto-pass the owner of a waiting play** - the
exemption in `reaction_window._waiting_owner_exempt` covers it (only a declared pass and
"Skip all reactions" pass for them); attempt 1's Result text said the opposite and was wrong.

1. **Activity (blocker).** `GameState.exploration_outcomes` (+ `exploration_outcome_seq`
   watermark, defaults for old saves) now records every exploration resolution with public
   facts only (card id/name, deck, planet, position, player, option, summary, fate); it
   survives `finish`. `core/activity._new_exploration_outcomes` derives, per commit: the
   `explore_card` + `card_revealed` facts for cards drawn-and-resolved in that commit
   (skipped when already revealed in `before`, so the manual flow never double-emits), and
   the `explore.draw`/`explore.resolve` headline (subject/detail/actor) from the last new
   outcome when the window is already gone. Several cards in one commit each get their
   facts. General - driven by outcome entries, no card names. Projections keep the outcomes
   unchanged (they are post-resolution public facts; verified by the visibility test).
2. **Old tests follow the new flow.** Every file from the brief's list plus a full
   grep sweep over `tests/` for exploration users (`test_pax_relics_a`,
   `test_pax_relic_immunity`, `test_pax_agendas_0/2/4`, `test_pax_leaders_b`,
   `test_rulings_ac_eco_planets`, `test_rulings_cannon`, `test_rulings_r_abilities_coex`,
   `test_rulings_legendary_planets`, `test_empyrean`, `test_muaat`, `test_xxcha`, `test_titans`,
   `test_yin`, `test_l1z1x`, `test_cooperative_turn_end`, engine parity/legal files, ...)
   was run; the ~25 tests that asserted a still-open exploration/manual resolve after a
   no-choice card now assert the outcome (fate/result/planet preserved - outcomes, preset
   choice-card decks where the test's point is the manual decision, or open-or-outcome
   disjunctions where the point is that the exploration happened). One pre-existing stale
   expectation in `tests/engine/test_legal_windows.py` (planet order in a research payload,
   superseded by T-0902's central least-loss `pick_payment`) was corrected to the documented
   order - unrelated to exploration, noted here. The sweep also exposed a real bug fixed in
   `exploration._auto`: a nested auto-chain can finish the exploration inside `resolve`'s
   body, so the tail `_auto` now returns quietly when there is no exploration left.
3. **Grant guard.** `_auto` no longer draws the next planet while a production grant is
   pending (nor while a CAPACITY window answers the exploration; the DMZ capacity check now
   runs before `_auto` in `resolve`'s tail). `after_grant` resumes via `_auto`, so the
   deferred explored-hooks and the next draw get their moment after the grant ends.
4. **History privacy (blocker) - in-place amend was possible.** The take-back route no
   longer commits: `StateService.amend_current_state` settles the core result and rewrites
   the CURRENT snapshot in place (`EventStore.amend_current`: same seq, label, Activity
   entry, `created_at`), then broadcasts the usual same-seq changed signal (the owner sees
   their amended state; everyone else refetches an identical projection). No public step is
   added, so keep / take back / nothing waiting are indistinguishable in `/history` entries
   and seqs, the envelope history info, Undo/Hold step counts and chains, the Activity feed
   and any third player's projected state - asserted byte-identical for all three cases in
   `test_keep_take_back_and_nothing_are_identical_for_other_players`. What could still be
   seen, precisely: to a third player, nothing on any of those surfaces. Two honest
   residues: (a) the OWNER's own view of that one snapshot changes in place (by design -
   their queue is gone; Undo landing on that seq shows the post-take-back state to them),
   and (b) timing: the amended snapshot keeps its original `created_at`, and settlement
   rules that run during the amend (none observable in the take-back paths above) would
   land in state without a feed entry of their own.
5. **A real Pass stays a Pass.** `ReactionPause.queued_answered` (private, projected to the
   viewer only) records whose answer came from queueing (`mark_answered`); `take_back`
   undoes only that mark (and re-applies a declared/Skip-all engine pass), so after a real
   Pass in the open window the card can still be taken back but a new play is refused until
   another play resolves. R54 updated. Test: reopened window, Pass, take back, new play 422.
6. **Clock restore.** `reaction_window.restore_close_moment` recomputes the window's own
   `close_moment` (same seed/key/`situation_seq` inputs) plus 10 s per granted "More time"
   when a take back un-answers a person after `_shorten_to_floor` pulled the close to 3 s.
7. **Marker lifetime.** `reaction_pause.sync` clears `pending_window_reopen` when its window
   is no longer live (Veto-ends-the-window test).
8. Decision (2) corrected above.
9. Missing tests added: save+resume in a reopened window with a waiting play
   (EventStore file round-trip, then the play resolves); HTTP 422 without a commit once the
   card is on the table; two players with waiting plays (one takes back, one keeps);
   taken-back card usable elsewhere at once (hand-limit discard); both reopen paths give
   `closes_after >= 6`; declared pass and Skip-all means Keep through a real settle;
   undo/hold rewind keep the clock; exploration with disabled-only options, relic fragments,
   several chained planets; the every-planet-card loop now also asserts the outcome entry.
10. English comment in `reaction_pause.sync`, English `_clear_queue_bookkeeping` docstring,
    shared constants `MANUAL_OPTION` (exploration) and `ACTION_CARD` (card_hold marker).

Files changed in attempt 2 (beyond attempt 1): `docs/rules/R54.md`;
`src/core/{activity,exploration,game_state,queued_plays,reaction_window,reaction_pause,visibility}.py`;
`src/api/state_service.py`, `src/api/routers/reaction_pause.py`;
tests: `test_activity.py`, `test_queued_plays.py`, `test_reaction_pacing.py`,
`test_exploration.py`, `test_exploration_api.py`, `test_frontier_cards.py`,
`test_deck_piles.py`, `tests/test_pax_exploration.py`,
`tests/test_pax_gate_exploration_tech.py`, `tests/test_technologies_actions.py`,
`tests/rulings_general/test_rulings_{exploration,entropic_scar,ac_eco_planets,cannon,r_abilities_coex}.py`,
`tests/factions/{test_flows_explores,test_naaz,test_empyrean,test_muaat}.py`,
`tests/test_pax_{agendas_0,agendas_2,agendas_4,leaders_b,relics_a,relic_immunity}.py`,
`tests/engine/test_legal_windows.py`; this ticket's `## QA` list extended as instructed.
T-0912's files were not touched.

QA (once at the end, `-n 4`): ticket groups 1-3 green (244 / 532 / 27 passed); the point-2
files green (135 passed + 4 skipped; 246 passed); `tests/test_activity.py` +
`tests/test_save_resume.py` green (220 passed); the wider exploration sweep (batch runs,
incl. `test_pax_agendas_*`, `test_pax_leaders_b`, engine parity/legal) green after the
fixes above; `ruff check` on `src` + all touched test files clean; `mypy` on `src` + all
touched test files clean (460 files); `npx tsc --noEmit` clean. Skipped: Playwright (test
budget), full suite, `tests/engine/test_fuzz_games.py` and T-0912's files.

#### Anti-vacuity (attempt 2)

Each production change temporarily disabled in place (then restored), new tests re-run:
- (1) `_new_exploration_outcomes` forced to `[]` - the 4 new Activity tests red
  (`subject` was `None` instead of `'ds'`); restored green.
- (3) production-grant condition in `_auto` forced true - grant test red: the next planet's
  card (`aw1` on hercalor) was drawn while the grant was pending; restored green.
- (4) take-back route switched back to a committing `replace_state` - the three-case test
  red: chain/history gained a second `reaction-pause:pass` step (seq 3) only in the
  take-back game; restored (amend) green.
- (5) `take_back` un-answering unconditionally - real-Pass test red: the owner's Pass was
  undone (`passed == ['p1']` only); restored green.
- (6) `restore_close_moment` forced no-op - clock test red: `closes_after` stayed `3.0`
  instead of the restored moment + More time; restored green.

### Attempt 3

Risk cases, listed before the code. Tests are in `tests/test_take_back_history.py` unless another file is named.

| # | Risk case | Test |
|---|---|---|
| 1 | Another player commits after the queue commit, then take back, then Undo / goto / redo: the play must not come back | `test_take_back_leaves_no_snapshot_with_the_play` |
| 2 | Same line, but the current pointer is behind (host Undo, take back, redo) | `test_take_back_after_a_host_undo_also_cleans_the_redo_steps` |
| 3 | The intervening commit of the other player changes (author, label, seq, time, Activity, data) | `test_take_back_changes_nothing_else_in_history` |
| 4 | Hold and player Undo of another player answer differently after a take back than with a plain Pass | `test_hold_and_undo_answer_like_after_a_plain_pass` |
| 5 | Save to a file, load, Undo: the play comes back | `test_take_back_survives_save_load_and_undo` |
| 6 | Two waiting plays: the other owner's play is lost or changed in some snapshot | `test_only_the_taken_back_play_leaves_every_snapshot` |
| 7 | The write fails at the second snapshot: half of the history is rewritten, or somebody is signalled | `test_failed_write_leaves_everything_and_signals_nobody` |
| 8 | A second identical request changes or signals something | `test_second_take_back_is_refused_and_silent` |
| 9 | A take back runs settlement: a waiting boost is pruned, the clock or the rules move without Activity | `test_take_back_does_not_settle` |
| 10 | The other player or an observer learns the moment from the WebSocket; the owner's second window is not told | `test_only_the_owner_is_signalled` (keep and nothing waiting beside it) |
| 11 | A bot move computed before the take back undoes it, or is wrongly refused | `test_bot_move_computed_before_the_take_back_stays_legal` |
| 12 | DMZ + second planet: the exploration stands still after the CAPACITY window | `tests/test_exploration_api.py::test_dmz_capacity_window_then_the_next_planet` |
| 13 | The same with a fleet pool window after the CAPACITY window | `tests/test_exploration.py::test_exploration_resumes_only_after_the_fleet_pool_window` |
| 14 | A production grant of another source ends, nothing was deferred: the exploration stands still | `tests/test_exploration.py::test_exploration_resumes_after_a_grant_of_another_source` |
| 15 | `exploration_outcomes` in projections; an old save without the field | `tests/test_visibility.py::test_exploration_outcomes_are_public_and_optional_in_old_saves` |

What changed, by point of the re-review (this replaces points 3 and 4 of Attempt 2 where they differ):

1. **The play leaves every snapshot.** `queued_plays.without_play(state, entry)` is a pure per-snapshot
   rewrite; `EventStore.amend_matching` applies it to the whole line, redo steps included, in one SQLite
   transaction. Only `state_json` (and its `schema_version`) is written. `current_state()` reads the store,
   so there is no second copy in memory to keep in step. The whole `QueuedPlay` is compared, not its `seq`,
   because numbering can repeat after an Undo; an entry never changes while it waits.
2. **No settlement.** `StateService.amend_current_state` is gone; `amend_history` only calls the store.
3. **Only the owner is told.** `StateService.signal_player` + `ConnectionManager.send_to_player` send the
   same-seq `changed` to the owner's own windows. Bots are not woken. The `X-Expected-Seq` guard is
   unchanged: the bot's projection is identical before and after a take back, so its earlier move is
   still the right one, and the route validates it on the current state.
4. **Exploration goes on.** `exploration.resume_after_limit_window` is called when a CAPACITY or FLEET_POOL
   window closes; `_auto` waits for both (`timing.LIMIT_WINDOWS`). `after_grant` resumes also when nothing
   was deferred (grant from another card).
5. `test_multi_trait_planet_needs_deck_choice` stacks a known choice card on both decks and checks the card,
   the deck it left and the untouched other deck.
6. Projection + old-save test added; the outdated sentence in the first Result is struck out.

Files changed in attempt 3: `src/core/{event_store,queued_plays,exploration,capacity,fleet_pool}.py`,
`src/api/{state_service,connection_manager}.py`, `src/api/routers/reaction_pause.py`, `docs/rules/R54.md`;
tests: `tests/test_take_back_history.py` (new), `tests/test_exploration.py`, `tests/test_exploration_api.py`,
`tests/test_visibility.py`, and three tests that attempt 1's auto-resolve had made depend on the shuffle
(they expected a random card to stay open; now a preset choice card): `tests/test_cooperative_turn_end.py`,
`tests/factions/test_xxcha.py`, `tests/factions/test_flows_naaz.py`.

QA (`-n 4`):
- Main run, 236 files (the ticket's QA list, the search over `tests/`, `tests/engine/test_bot_runner.py`):
  9121 passed, 4 skipped, **5 failed**. Three were the shuffle-dependent tests above; fixed, and their three
  files re-run: 43 passed.
- **Two failures remain, not from this ticket.** They come from committed code this ticket does not change:
  `tests/test_settle_label_classification.py::test_every_literal_label_is_classified`
  (`SEAT_COVERED_PREFIX` / `SEAT_RETURNED_PREFIX` in `settle_labels.py` not classified, T-0840) and
  `tests/factions/test_letnev.py::test_dunlain_reaper_platnosc_jednym_widzetem` (the expected payment lacks
  `tradeGoodValue`, T-0910). Read from `git log`/`git diff`; not re-run on a clean checkout.
- Second run, 17 files (the other engine hits of the search and 6 more files that mention exploration):
  566 passed.
- `ruff check` on `src` + changed tests: clean. `mypy` on the same: clean. `npx tsc --noEmit`: clean.

Skipped: Playwright (no screen work), the full suite, T-0912's test files.

#### Anti-vacuity (attempt 3)

`src` was not edited for this: a pytest plugin outside the repo replaced one function in memory per run
(`tests/test_take_back_history.py`, `test_exploration.py`, `test_exploration_api.py`).

| Change disabled | Red tests, failing assertion |
|---|---|
| 1: only the current snapshot rewritten | 6 failed, e.g. `test_take_back_after_a_host_undo_also_cleans_the_redo_steps`: `assert ['lead_rider'] == []`; `test_take_back_changes_nothing_else_in_history`: `assert [4] == [2, 3, 4]` |
| 1: a commit per snapshot, no transaction | `test_failed_write_leaves_everything_and_signals_nobody`: stored rows differ from the rows before |
| 2: settlement after the take back | `test_take_back_does_not_settle`: `assert [] == [BoostOffer(...)]` |
| 3: signal to everybody | `test_only_the_owner_is_signalled`: other player and observer got `changed` |
| 4: no resume after a limit window | `test_exploration_resumes_only_after_the_fleet_pool_window`, `test_dmz_capacity_window_then_the_next_planet`: the second planet still in the queue |
| 4: waits for CAPACITY only | `test_exploration_resumes_only_after_the_fleet_pool_window`: drawn while FLEET_POOL was open |
| 4: old `after_grant` | `test_exploration_resumes_after_a_grant_of_another_source`: `current` is `None` |

Nothing disabled: 63 passed.

Open questions: none.

### Attempt 4

**Point 1: one resume point, not three repairs.** `step_settle._resume_exploration` runs after the rules of
every step and calls `exploration.resume` when `exploration.ready_to_resume` holds. Why this way: the three
places had the same fault (each guessed that its own end was the last thing owed), the host's
`/window/close` had no place at all, and API commits, `apply_and_settle` (bots) and the simulation already
share `settle_step`. The calls in `capacity`, `fleet_pool` and `after_grant` are gone; `capacity.py`,
`fleet_pool.py`, `production.py` and `window.py` have no diff against `HEAD`.

- 1a: `produce` / `skip_grant` no longer reveal anything, so their hooks, offers and limit checks come first.
  Before a draw the resume also opens a capacity check that is still owed (`enforce_limits` leaves capacity
  alone during an exploration, and an offer can keep `produce` from opening its own).
- 1b: any open window holds the draw, also one brought back from under a limit window; so do a held play, a
  reaction pause, a production grant and an offer the current responder can answer.
- 1c: `window:close` settles like every step. If the excess is still there, the fleet pool window comes
  back at once (42.1) and the exploration still waits.
- Gain-control offers: an offer that itself waits for this exploration (R46.3 X9) does not hold it back, or
  each would wait for the other. `triggers.waits_for_exploration` is the one condition, shared with
  `accept_offer`. The first draw (`begin_exploration`) ignores such a window as before.
- `_auto` still decides nothing: the resume reveals a card only with one planet, one trait and no extra card.

Consequence: a direct core call (`produce`, `resolve_capacity`...) no longer moves the exploration; four
tests in `tests/test_exploration.py` now go through `settle_step`. Written down in `docs/rules/R46.md` 46.2.

**Point 2.** The search asks SQLite for a non-empty list (`json_array_length(state_json, '$.queued_plays')`),
so spacing does not matter; `STORED_QUEUE` is gone. `amend_history` returns the number of rewritten snapshots;
0 gives HTTP 500 "Your play could not be taken back - it is still waiting." and no signal.

**Risk cases.** H = `tests/test_take_back_history.py`, E = `tests/test_exploration_resume.py` (new).

| # | Risk case | Test |
|---|---|---|
| 1a | Free production over capacity: the next card before the removal | E `test_free_production_removes_the_excess_before_the_next_card` |
| 1a | The next card before `UNITS_PRODUCED` AFTER / `POINT_PRODUCTION_FINISHED` (produce and skip) | E `test_the_hooks_after_a_production_come_before_the_next_card` |
| 1a | An offer after the production: the excess is forgotten | E `test_an_offer_of_the_production_holds_the_excess_and_the_card_in_order` |
| 1b | SPACE_CANNON, COMBAT_ASSIGN_HITS, REACTION, STRATEGY_SECONDARY brought back | E `test_a_window_from_under_a_limit_window_answers_first` (4 cases) |
| 1b | A gain-control offer and the exploration wait for each other | E `test_a_gain_control_offer_does_not_hold_the_exploration_it_waits_for`, `test_the_first_draw_ignores_an_open_gain_control_window` |
| 1c | The host closes CAPACITY / FLEET_POOL | E `test_host_closing_the_capacity_window_resumes_the_exploration`, `test_host_closing_the_fleet_pool_window` |
| 1 | The resume makes a choice for the player | E `test_the_resume_never_draws_or_chooses_for_the_player` |
| 2 | Nothing rewritten, yet the client gets 200 | H `test_a_take_back_that_rewrote_nothing_is_an_error` |
| 3.1 | Host goes back behind a resolved play, take back, redo | H `test_take_back_behind_a_resolved_play_leaves_the_resolved_step`, `test_undo_into_a_window_whose_time_is_up_resolves_the_play_again` |
| 3.2 | Queue, take back, queue, take back | H `test_queue_take_back_queue_take_back` |
| 3.3 | Two tabs send the same take back | H `test_two_tabs_send_the_same_take_back` (one 200, one 422, one signal per tab) |
| 3.4 | Several responders in one CAPACITY window | E `test_every_responder_of_the_capacity_window_answers_before_the_next_card` |
| 3.5 | A bot in the exploration resume | E `test_a_bot_goes_on_with_the_exploration` |
| 3.6 | A snapshot from an older save version | H `test_take_back_finds_the_play_however_the_snapshot_was_written` (spaced, version 3, no version) |
| 3.7 | The signal in a local game | H `test_local_game_signals_its_own_windows` (every local window refreshes) |

3.1, what happens to the resolved step: nothing. It never held a waiting play, so redo shows the play
resolved, exactly as the table saw it. Undo does not give a window new time: if the window's time is already
up, the play resolves again before the request is read, and the take back is refused (422).

**Three more shuffle-dependent tests, from attempt 1.** They expected a random card to stay open and failed
in about half of the runs, two of them checked with this attempt's resume switched off as well. Fixed with
a preset choice card: `tests/test_pax_exploration.py::test_peace_accords_may_take_a_demilitarized_planet`,
`tests/test_pax_agendas_3.py::test_shared_research_for_explores_a_frontier_token_in_an_anomaly`,
`tests/rulings_general/test_rulings_legendary_planets.py::test_maxis_explores_only_a_planet_nobody_controlled`.
To find them all, a plugin outside the repo listed every test in the QA files that shuffles an exploration
deck without a seed (28 functions); those, and the first two tests fixed, pass with 12 fixed seeds.

Files changed in attempt 4: `src/core/{exploration,step_settle,triggers,event_store,queued_plays,capacity,fleet_pool}.py`,
`src/api/state_service.py`, `src/api/routers/reaction_pause.py`, `docs/rules/R46.md`; tests:
`tests/test_exploration_resume.py` (new), `tests/test_take_back_history.py`, `tests/test_exploration.py` and
the three above.

QA (`-n 4`, 226 files: the ticket's list and the search over `tests/`):
- First run: 9340 passed, 4 skipped, 2 failed (the first two shuffle-dependent tests).
- The list was run a **second time**, to log the unseeded shuffles: 9341 passed, 4 skipped, 1 failed (the
  third one). After its fix only the three changed files were re-run: 117 passed. So there is no single
  all-green run of the whole list.
- `ruff check` and `mypy` on `src` + changed tests: clean.

Skipped: the full suite (orchestrator), the other `tests/engine/` files, Playwright and frontend checks (no
frontend change), T-0912's test files. A running server needs a restart to get the change.

#### Anti-vacuity (attempt 4)

`src` was not edited for this: a pytest plugin outside the repo replaced one function in memory per run
(E and H together, 37 tests; the gain-control row E only).

| Change disabled | Red tests, failing assertion |
|---|---|
| 1a: the grant's end reveals the next card itself | 4 failed: `test_free_production_...`: `assert 'hercalor' is None`; `test_the_hooks_after_...` (both): `assert ['hercalor'] == [None]`; `test_an_offer_of_the_production_...` |
| 1a: no capacity check before the resume | `test_an_offer_of_the_production_...`: `pending_window`: `assert None is not None` |
| 1b: only limit windows hold the draw | 6 failed: `test_a_window_from_under_a_limit_window_...` (all 4): `assert 'hercalor' is None`; the offer test; the gain-control test |
| 1c: resume only where the player answers the capacity window | 11 failed, e.g. `test_host_closing_the_capacity_window_...`: `current` is `None`; `test_host_closing_the_fleet_pool_window[2]`: `assert None == 'hercalor'` |
| Gain-control offers hold the exploration | `test_a_gain_control_offer_does_not_hold_...`: `assert False` |
| 2: the old text search | 5 failed: the three `test_take_back_finds_the_play_...` cases: 500 instead of 200; two more because this stand-in had no transaction |
| 2: the count is ignored | `test_a_take_back_that_rewrote_nothing_is_an_error`: 200 instead of 500 |
| 3.7: the signal goes to seats only | `test_local_game_signals_its_own_windows`: `assert [] == [{'type': 'changed', ...}]` |

Nothing disabled: 37 passed.

Open questions: none.

### Attempt 5

**One condition.** `exploration._nothing_owed` now holds for everything the exploration does without a click:
revealing the next card and resolving a card with nothing to choose. `ready_to_resume` uses the same one.
`resolve()` never reveals the next card; `step_settle` does, in the same step if nothing is open. So
Terragenesis and Scavenger Zeta are answered before the second card, for players, bots and the simulation.

- A revealed card without a choice that an offer held back resolves itself after the answer. This can happen:
  the player's own click on the next planet is not held back by an open offer.
- Gain-control offers still do not hold the exploration back, also not a card drawn by hand.
- Empty queue: the exploration ends over other open decisions **on purpose** (`_finish_when_empty`). They carry
  their own context, and an exploration left open would hold back the capacity check.
- `pending_strategy` does not hold the draw: Warfare stays open during its own tactical action, which cannot
  end before the exploration does. Holding the draw would stop the game.
- The last queued frontier token follows the same condition.
- Feed: no change was needed. The entry of the other step names the revealed card and its outcome.

Rule text: `docs/rules/R46.md` 46.2. Tests that called the core directly now go through `settle_step`, and the
no-choice frontier flows expect the card to resolve itself.

| Case | Test in `tests/test_exploration_resume.py` |
|---|---|
| Titans, Saar: two planets through the API, accept and decline | `test_the_second_planet_waits_for_the_after_you_explore_offer` (4) |
| Both abilities for one player (no faction has both; Zeta's offer is given to the Titans) | `test_every_after_you_explore_offer_is_answered_before_the_next_card` |
| The same with a bot | `test_a_bot_answers_the_offer_before_the_next_card` (4) |
| A held card resolves itself after the answer | `test_a_card_drawn_by_hand_over_an_open_offer_resolves_itself_after_the_answer` |
| A card drawn by hand and the offer waiting for it | `test_a_card_drawn_by_hand_ignores_the_offer_that_waits_for_it` |
| Frontier token | `test_the_last_frontier_token_waits_for_an_open_offer` |
| `pending_strategy` | `test_an_open_strategy_card_does_not_hold_the_draw` |
| Feed: window close, capacity, production | `test_a_card_resolved_inside_another_step_is_readable_in_its_entry` (3) |

#### Anti-vacuity (attempt 5)

Same method as attempt 4: a plugin outside the repo, `src` not edited, 33 tests per run.

| Change disabled | Red tests, failing assertion |
|---|---|
| `resolve` reveals the next card as in attempt 4 | 10 failed: Titans / Saar (4): `[('Terragenesis', 'hercalor')] == [('Terragenesis', 'tiamat')]`; both abilities; bot (4); the held card |
| A held card is not picked up again | the held card: `'hercalor' in {'tiamat': ['ds']}` |
| A card drawn by hand resolves over the offer | the held card: `assert None is not None` |
| Gain-control offers hold it back | 3 failed, e.g. the card drawn by hand: `{} == {'hercalor': ['biotic']}` |
| `pending_strategy` holds it back | `None == 'hercalor'` |
| The end waits for other decisions | 10 failed: the exploration is still open after the last card |
| Open offers are ignored | 14 failed, among them the frontier token: a card is already revealed |
| Feed: self-resolved outcomes are not read (`_new_exploration_outcomes`) | the 3 feed cases: only `('attached', 'biotic', 'hercalor')` is left, no `card_revealed` |

Nothing disabled: 33 passed.

QA:
- First stage (exploration, resume, Titans, Saar, activity, take back; 16 files): 640 passed.
- The whole list plus `tests/engine/test_route_coverage.py` (227 files, `-n 4`), **one run, all green**:
  9361 passed, 4 skipped.
- `ruff check` and `mypy` on `src` + changed tests: clean.
- By mistake (a script error left the file list empty) the full suite was started once and stopped after about
  10 minutes, without a result. No file in `saves/` changed.

Skipped: the full suite (orchestrator), the other `tests/engine/` files, Playwright and frontend checks (no
frontend change in this attempt). A running server needs a restart to get the change.

Open questions: none.

### Attempt 6

**1. The exploration goes on card by card.** `step_settle._resume_exploration` is a loop: capacity check, one
card, post-step rules, and again while `ready_to_resume` holds. An offer or window a card has just opened stops
it. It ends for certain: every pass resolves the revealed card or takes one from the queue, and a pass that
left the exploration unchanged breaks the loop. Tests in `tests/test_exploration_resume.py`:

| Case | Test |
|---|---|
| Three planets, or two and a frontier token; accept and decline, through the API | `test_the_answer_moves_the_held_card_and_the_one_after_it` (4) |
| The second card opens its own offer: the third planet or token waits, then comes | `test_the_third_card_waits_for_the_offer_of_the_second` (4, API) |
| The second card opens a capacity window: the third waits, then comes | `test_the_third_card_waits_for_the_window_of_the_second` |
| Nothing changed: the loop ends | `test_a_resume_that_changes_nothing_ends_the_loop` |

**2.** Docstrings of `_auto` and `queue_frontiers` name `_nothing_owed`, the last frontier token and the waiting
token. `docs/rules/R46.md` 46.2 has one sentence more.

**3. The pin in `test_fuzz_seats.py` comes from this ticket's rule, not from a bug.** The log of `HEAD` (from
`git archive`, outside the repo) and the new log are the same up to move 21, where p1 takes Lodor and reveals a
Cultural Relic Fragment (`crf1`). Old moves 22 and 23 are `exploration_resolve` "keep" and `exploration_finish`;
now the card has nothing to choose, so both happen in move 21. Two decisions fewer shift the random policy, so
the later moves differ. Proof: the current code with only the self-resolution and the automatic end switched
off (in memory) gives the old log exactly, 95 moves and the old hash. New pin: 101 moves, with a comment.

**4.** The four mild tests now check which planets were explored: both, once each (`test_exploration.py`);
exactly the one planet (`test_naaz.py`, twice, and p2 as explorer); a revealed card or exactly one more outcome
(`test_rulings_exploration.py`).

#### Anti-vacuity (attempt 6)

Point 1, the loop changed in memory by a plugin outside the repo, 43 tests per run:

| Change | Red tests, failing assertion |
|---|---|
| One pass per settle (attempt 5) | the 4 `test_the_answer_moves_...`: `['ds', 'irf1'] == ['ds', 'irf1', 'crf1']` (`'urf1'` for the token) |
| A card just opened something, the loop goes on | 5 failed: the 4 `..._offer_of_the_second`: `['ds', 'irf1', 'crf1'] == ['ds', 'irf1']`; `..._window_of_the_second`: `['dmz', 'irf1'] == ['dmz']` |
| No stop when nothing changed | `test_a_resume_that_changes_nothing_ends_the_loop`: "the loop does not end" |

Nothing changed: 43 passed. No test turns red without the capacity check between two cards: the only card found
that makes an excess, the Demilitarized Zone, opens its window itself.

QA (`-n 4`, 25 files): the exploration, frontier, resume, Naaz, Titans, Saar, Empyrean, activity and take-back
files, `tests/engine/test_fuzz_seats.py` (the only engine file with a pinned log), `test_fuzz_from_saves.py`,
`test_passive_games.py`: 752 passed. `ruff check` and `mypy` on the 7 changed files: clean.

Skipped: the full suite (orchestrator), the other `tests/engine/` files, Playwright and frontend checks.

Open questions: none.

### Attempt 7

The loop in `step_settle._resume_exploration` also asks `after.winner_id is None`, before the first pass and
between passes. Once somebody has won, nothing more is revealed and the loop opens no capacity check. The
exploration itself stays as it was, with its queue.

- `tests/factions/test_empyrean.py::test_multiverse_shift_ends_with_the_game`: the requested setup is possible
  by the rules in the code. p1 has 9 points, plays Multiverse Shift with two tokens and picks Dead World first;
  the relic is Shard of the Throne. p1 has won and the second token is still on the map. Two cases, because the
  win comes at two moments: with nothing else open the relic is gained before the loop; with Dead World held
  back by another open offer, p1 wins inside the loop.
- `tests/test_exploration_resume.py::test_nothing_is_revealed_once_the_game_is_over`: the winner is set before
  the settle, within and over capacity.

Anti-vacuity (condition removed in memory, 94 tests in the two files):

| Change | Red tests, failing assertion |
|---|---|
| No winner condition | all 4 cases: `['dw', 'urf1'] == ['dw']` (both), `'hercalor' is None`, over capacity: `TimingWindow(... CAPACITY ...) is None` |
| Asked only before the first pass | "held by an offer": `['dw', 'urf1'] == ['dw']` |

Unchanged: 94 passed.

QA (`-n 4`, 13 files: exploration, frontier, resume, Empyrean, take-back, game end, `test_fuzz_seats.py`):
328 passed. `ruff check` and `mypy` on the 3 changed files: clean. Skipped: everything else.

### Orchestrator

- 2026-12-24: full suite after attempt 7: 13034 passed, 112 skipped, 4 xfailed; ruff and mypy on src and tests clean; frontend tsc clean. Playwright and the full vitest were not run (only `entities/data/types.ts` changed in the frontend).
- `reviewer` APPROVE on attempt 5; the last `ponytail-reviewer` finding (no stop at victory) is fixed in attempt 7, checked by the orchestrator, no further review round.
