---
id: T-0897
title: Add the planner bot, a copy of greedy that plans an action and keeps to the plan
status: done
owner: builder
scope: backend
created: 2026-12-23
---

## Goal

A second bot named `planner` stands beside `greedy`. When it activates a system it already knows what it will move, land and build
there, and its next decisions carry that plan out unless something changed. It looks at promising moves first and tries several ways to
finish an action instead of one random way. `greedy` and every live game stay exactly as they are; `planner` plays only when somebody
picks it by name in the arena or on the command line.

## Context

- Spec, approved by the user on 2026-12-23 (official rules first): `docs/plans/bot-architecture.md`, sections `### Memory` and
  `### Phase 2: planner`. Contract: `docs/rules/R65.md` 65.1 to 65.8, `src/engine/CLAUDE.md`.
- `src/engine/compute.py:44-102`: `DecisionRequest` and `DecisionResult`, both picklable; the live game runs the algorithm in a worker
  process, so nothing can be remembered inside a module. `register_algorithm` (`:162`) makes a new file in `src/engine/algorithms/` visible
  by its name.
- `src/engine/algorithms/greedy.py`: `greedy` tries `request.legal` in generator order until the budget ends (`:100-120`); `_lookahead`
  (`:142`) plays one random continuation of up to `continuation` moves and throws the moves away. `_ENDING`, `_SKIP_STEP`,
  `_in_own_action`, `_aggregate` and `_order` can be shared: move what both need to one place, with the behaviour of `greedy` unchanged.
- Callers that build a request and accept a move: `BotRunner.step` and `_request` (`src/api/bot_runner.py:279-416`), `play_match`
  (`src/arena/match.py:447-545`), `_algorithm_seat_policy` (`tests/engine/fuzz.py:459-519`). The runner can start again from the first
  candidate when the state changed or the request was refused, and `BotRunner.notify` (`:233`) fires after EVERY commit, not only when
  another save is loaded, so it is no place to clear the memory.
- Budget: one iteration = one simulated continuation. `greedy` with `samples` 1 stops after one pass over the list, so it does NOT use up a larger limit;
  a fair comparison gives it more samples (T-0898). Default of the arena: 200 iterations. Live: 2 s, or 10 s for `key_decision_kinds`, with the
  soft limit at 85 %. Choosing an action (`tactical_activate`, `strategy_play`) is not a key kind today, although it is where the whole plan is made.
- Even after T-0900 a live decision holds few simulations (`docs/audit/2026-12-23/BOT_PLAN_REVIEW.md`), so the cheap order of step 4 decides most and deserves the
  most care. Sequential halving in its plain form needs to know the number of tries in advance; a time limit does not tell it. A version
  that can stop at any moment: https://arxiv.org/abs/2411.07171.
- The evaluation is `src/engine/evaluate.py` with the weights of `greedy`: this ticket must show what planning alone is worth. The weights
  are read from one place, not copied into a second block of `assets/config/engine_config.json`.
- T-0896, T-0899 (evaluation) and T-0900 (speed) run first. T-0840 also edits `bot_runner.py` and `R65.md`: never side by side.

## Steps

1. `docs/rules/R65.md`: an entry for `planner` (memory, plan, order of candidates, all as a design ASSUMPTION) and the user's later
   decision of 2026-12-02 on thinking time and neural networks (table in the spec). `docs/bot/PLAN.md` sections 3 and 6: the outdated
   sentences point there. The live budget stays 2 s / 10 s.
2. `src/engine/compute.py`: optional `memory` in the request and the result, `reason` in the result. Without them everything works as today.
3. `+src/engine/plan.py`: the plan of one own action: the next moves, what the active system and step must look like before each of
   them, and the question "which legal or composed move is next, or is the plan void". A changed board, dice with another result, a
   reaction, an Undo or a loaded save makes it void without a special case. Assigning hits and other combat choices are decided afresh.
4. `+src/engine/prescore.py`: a cheap order without simulation. Every kind of move gets an early turn; inside a kind the moves that help
   an own objective, take a planet or reach Mecatol Rex come first. The safe default is always tried. Test the order alone: on the positions of
   `tests/engine/test_greedy_positions.py` the right move stands among the first five.
5. `+src/engine/algorithms/planner.py`: with a valid plan return its next step, spending almost nothing. Otherwise try each candidate once in the
   new order, then give the remaining budget to the better half, again and again, without knowing the number of tries in advance. Every round of
   tries draws new hidden cards and new dice (`simulate.determinize`), the same ones for all candidates of that round; otherwise the mean repeats one
   lucky fight. The value of a candidate is its mean, never its luckiest try; the kept plan is a sequence the engine accepted. The end of the
   budget returns the best result so far.
6. `src/api/bot_runner.py`, `src/arena/match.py`, `tests/engine/fuzz.py`: keep one memory per seat, hand it in, and store the new one only when
   the move the algorithm wanted was accepted; another accepted move of that seat drops it. The live runner also drops all of it when
   another game is loaded or started.
7. `src/arena/match.py`, `src/arena/report.py`: per contestant the number of decisions that followed a plan and of plans that became void.
   The reason goes to the failure file and, on the server, to the debug log only: a solo player reads that console.
8. `assets/config/engine_config.json`: the parameters of `planner`, among them its own additional key kinds, so that choosing an action gets the 10 s limit when
   `planner` plays on the server. The limits of `greedy`, `algorithm_by_difficulty` and `default_algorithm` do not change.
9. `+tests/engine/test_planner.py`, `+tests/engine/test_plan.py`; new cases in `tests/engine/test_compute.py`,
   `tests/engine/test_bot_runner.py`, `tests/engine/test_arena.py`.
10. Leftovers of the T-0899 review (2026-12-24), same decisions before and after: the `evaluate` docstring in `src/engine/evaluate.py` still calls the home-threat
    rule an ASSUMPTION (it is the user's decision of 2026-12-24); `open_combat_losses` works out the sides of a zone twice; the default shares 0.5 and 0.25 stand
    in several places of `greedy.py` and `evaluate.py`, keep one.

## Done when

- In a prepared position the bot activates a system to take a planet, and the following decisions move, land and finish as planned, in inline
  and in process mode.
- The plan is dropped and the game goes on after: an Undo by a human, a new enemy unit in the system, a refused step, another save, an empty
  or damaged memory.
- A good move that stands last on a long list is found with a budget `greedy` would spend before reaching it.
- A fight that is won only with rare dice is not chosen over a safe gain, with three different seeds.
- A decision stopped by the time limit after any number of tries returns a sensible order, never an error.
- On the server choosing an action gives `planner` 10 s and `greedy` still 2 s.
- Same observation, memory, seed and iteration limit give the same decision. Two games that differ only in hidden cards give the same
  decision, with memory too.
- The memory and the reason are in no save, no `GameState`, no web data and no answer to a player.
- `greedy` returns the same order and draws the same random numbers as before (its tests are unchanged and green).
- An all-bot game of `planner` seats passes several rounds with no stall, no fallback and no refused planned move that repeats.
- `## Result` has `### Anti-vacuity`, and the share of decisions that followed a plan in that game.

## QA

```bash
uv run pytest -q -n auto tests/engine/test_planner.py tests/engine/test_plan.py tests/engine/test_compute.py tests/engine/test_greedy.py tests/engine/test_bot_runner.py tests/engine/test_arena.py tests/engine/test_layer_guard.py
uv run ruff check src/engine src/arena src/api/bot_runner.py tests/engine
uv run mypy src/engine src/arena src/api/bot_runner.py tests/engine
uv run python -m src.arena --bots "greedy;planner" --content official --players 3 --games 1 --seed 501 --max-rounds 2 --iterations 40 --jobs 6
```

The arena line only shows that both bots play; it says nothing about strength. It runs once, with no other heavy run beside it.

## Out of scope

- The arena run that decides whether `planner` is stronger (T-0898), and putting it into live games.
- A new evaluation, combat odds, payments, faster code: T-0899, T-0900 and phases 3 to 6 of the spec.
- PAX strength, explore and novelty modes, difficulty levels, thinking time settings on screen.
- `legal*.py` and `actions_*`: a missing move is reported in `## Result`, not added here.

## Progress

- Step 1 done: R65 65.11 (planner ASSUMPTIONs + the 2026-12-02 thinking-time/neural-network
  decision, live budget stays 2 s/10 s); PLAN.md §3 and §6 outdated sentences now point there.
- Step 2 done: `DecisionRequest.memory`, `DecisionResult.memory`/`reason` in compute.py.
- Step 3 done: `src/engine/plan.py` (anchor + per-step board fingerprint, void rules, combat
  kinds afresh, damaged-memory guard).
- Step 4 done: `src/engine/prescore.py` (index 0 first, kind interleave, objective/planet/
  Mecatol inside kind; no simulation).
- Step 5 done: `src/engine/algorithms/planner.py` (plan fast path; anytime halving on shared
  per-round determinizations; mean value; plan from the accepted recorded sequence via an
  optional no-draws `record` list in greedy `_lookahead`). Smoke on the greedy fixture:
  planner activated, followed move/next/commit, planet controlled.
- Step 8 done (pulled forward, planner reads it): `algorithm_params.planner` in
  engine_config.json (continuation 12, own key kinds tactical_activate/strategy_play; weights
  stay only in greedy's block). Step 10 evaluate/greedy leftovers done with steps 2-5:
  home-threat docstring now the 2026-12-24 user decision, one-pass zone sides in
  `open_combat_losses`, shared `DEFAULT_COMBAT_DRAW_SHARE`/`DEFAULT_AGENDA_EARLIER_SPEND_SHARE`.
- Step 6 done: per-seat memory in `bot_runner.py` (store only on accepted first move;
  frozen/still_open/changed-seq never store; `_refresh_memories` drops on store/save change
  and when a covered seat returns to a person; reason to debug log only; per-algorithm
  `key_decision_kinds` params give planner 10 s), `arena/match.py`, `tests/engine/fuzz.py`.
- Step 7 done: arena `ContestantStats`/`ContestantRow` count followed-plan decisions and
  voided plans (report columns plan%/void + JSON); reasons (not memory) go to the failure
  file's `contestant_stats`.
- Step 9 done: `tests/engine/test_planner.py` + `test_plan.py` (new), new cases in
  test_compute/test_bot_runner/test_arena. Step 10 done with steps 2-5 (see above).

## Result

Changed files (only the ticket's scope): `docs/rules/R65.md` (65.11), `docs/bot/PLAN.md` (§3, §6),
`src/engine/compute.py`, `src/engine/evaluate.py` (step 10), `src/engine/plan.py` (new),
`src/engine/prescore.py` (new), `src/engine/algorithms/planner.py` (new),
`src/engine/algorithms/greedy.py` (optional no-draw `record` list in `_lookahead` + shared
default constants; order and RNG draws unchanged), `src/api/bot_runner.py`,
`src/arena/match.py`, `src/arena/report.py`, `assets/config/engine_config.json`,
`tests/engine/fuzz.py`, `tests/engine/test_{planner,plan,compute,bot_runner,arena}.py`, this ticket.

Plan-following share: in an all-planner arena game (3 seats, seed 1, 6 iterations/decision,
2-round cap: 198 decisions, valid `max_rounds`) **80 decisions (40.4%) followed a plan**,
6 plans became void, 0 fallbacks, 0 errors, 0 rejected generated moves.

QA (run 2026-12-24, `-n 4` at most; arena line of `## QA` left out per instruction —
the orchestrator runs it):
- `uv run pytest -q -n 4 tests/engine/test_planner.py tests/engine/test_plan.py tests/engine/test_compute.py tests/engine/test_greedy.py tests/engine/test_arena.py tests/engine/test_layer_guard.py` — 126 passed
  (greedy tests unchanged, incl. the exact RNG-draw-count tests: same order, same draws).
- `uv run pytest -q -n 4 tests/engine/test_bot_runner.py` — 25 passed.
- `uv run ruff check src/engine src/arena src/api/bot_runner.py tests/engine` — all checks passed.
- `uv run mypy src/engine src/arena src/api/bot_runner.py tests/engine` — success, 66 files.
- Skipped: the `## QA` arena CLI line (orchestrator runs it); strength comparison is T-0898.

### Anti-vacuity

- Plan fast path disabled in `planner.py` (`plan = None`): `test_planner_takes_the_free_planet_following_its_plan`
  and `test_planner_in_a_worker_process_follows_its_plan` failed with
  `AssertionError: ['new plan: tactical_activate ...', 'plan void: damaged memory; new plan: tactical_move ...']`
  (no `followed plan` reason); restored → both pass.
- Runner store condition reverted to always-store in `bot_runner.py`:
  `test_runner_stores_memory_only_when_the_wanted_move_was_accepted` failed with
  `AssertionError: assert 'p1' not in {'p1': 'MEMORY_SENTINEL_XYZ'}`; restored → passes.
  (Reverts were by editing only my own files; no git stash/checkout used.)

No missing legal move was encountered (nothing to report under Out of scope). Tests use fixed
iteration limits and injected clocks only — no wall-clock/machine-load dependence.

### Attempt 2

Review fixes (numbered as in the review list):
1. Traces keep the highest-value accepted try per candidate, not the first.
2. Halving stops at two finalists, which then alternate until the budget is spent
   (one legal move: one round). New test: 10 candidates spend all 35 iterations.
3. Final order: finalists (compared on the same completed rounds; an unfinished last
   round is dropped, round 0 excepted) always rank before cut candidates.
4. `table.state` stored without clone (search never mutates it; `_build_plan` clones).
5. `_build_plan` checks `budget.expired` each step; a shortened plan is valid.
6. The plan is tried before `prescore.order`.
7. The reason names the best rejected option and its value.
8. Full combat classification: 18 afresh kinds (incl. battle_start/close, space_cannon
   fire/pass, invasion_bombard/defense fire/pass, invasion_custodians) vs 3 plannable
   (invasion_begin/commit/next); a partition test over all emitted kinds fails on any
   new unclassified combat kind.
9. Fingerprint adds the revealed exploration card (planet/deck/card/candidates), open
   reaction_pause/held_play (public clock-free fields), and combat pending_hits.
10. `memory_plan` returns None for any damaged shape (incl. non-tuple steps, wrong step
   objects), never raises; dead `ActionPlan.reason` deleted.
11. One `compute.remember_memory` helper used by runner, arena and fuzzer; fuzz's
    `_first_accepted` no longer clones (apply_and_settle is pure).
12. `AppContext.game_epoch` (minimal context.py change, bumped in start_new_save both
    branches and load_state_file) keys the runner's memories — works without a save dir.
13. Hidden-cards fingerprint test now compares determinized-vs-projection fingerprints
    (fails if the fingerprint read hands/decks/seed).
14. Arena test makes plans really void and asserts voided_plans > 0.
15. Runner drop tests split: loaded save / new game without saves / returned covered seat.
16. Trivial prescore asserts replaced with prescore-decided ones; added retreat,
    executive-order vote, required-outcome vote and production-skip positions.
17. New tests for best-trace (1), budget-to-finalists (2), cut-candidate (3) and one
    shared determinization per round.

Anti-vacuity (each: break → red → restore → green, edits only in my files):
1. First-trace revert: `test_the_plan_comes_from_the_best_try_not_the_first` failed
   (`['a-try1'] != ['a-try2']`).
3. Global-mean order revert: cut-candidate test failed (`['c', 'a'] == ['a', 'b']`).
8. Removed `battle_roll`: classification + afresh tests failed (`'battle_roll' in frozenset(...)`).
9. Removed pending_hits from fingerprint: dice-void test failed (fingerprints equal).
12. Removed no-saves epoch bump: new-game-without-saves test failed
   (`{'p3': 'MEMORY_SENTINEL_XYZ'} == {}`).
14. Removed voided increment: arena test failed (`assert 0 > 0`).

QA (attempt 2, once, `-n 4`, arena line left to the orchestrator):
- `uv run pytest -q -n 4 tests/engine/test_planner.py tests/engine/test_plan.py tests/engine/test_compute.py tests/engine/test_greedy.py tests/engine/test_bot_runner.py tests/engine/test_arena.py tests/engine/test_layer_guard.py` — 165 passed (greedy unchanged: same tests incl. exact RNG-draw counts).
- `uv run ruff check src/engine src/arena src/api/bot_runner.py src/api/context.py tests/engine` — all checks passed.
- `uv run mypy src/engine src/arena src/api/bot_runner.py src/api/context.py tests/engine` — success, 67 files.

New all-planner share (same measurement as attempt 1: 3 seats, seed 1, 6 iterations,
2-round cap): 199 decisions, **79 followed a plan (39.7%)**, 8 plans voided,
0 fallbacks, 0 errors, 0 rejected generated moves.

### Attempt 3

Review fixes (numbered as in the review list):
1. `Budget` gains a later finishing limit (`FINISH_DEADLINE_FRACTION` 0.95 of the hard
   deadline, `finishing_expired`); `_build_plan` uses it, so under the live shape
   (`max_iterations` null, deadline only) the search stops at 85% but a shortened plan is
   still built. New test with an injected clock (`test_a_plan_is_built_after_the_search_
   deadline_under_the_live_limit`): memory is not None and the next decision reports
   "followed plan". Unit test for the 95% limit in `test_compute.py`.
2. `Budget.unbounded` (no iteration limit and no usable deadline — a deadline without a
   clock never expires) replaces the planner's own guard. New test
   `test_a_deadline_without_a_clock_still_stops_after_the_finalist_round` (iterations == 2).
3. `AppContext.load_state_file` bumps `game_epoch` right after `swap_store`, before the
   restore steps that can fail; the late bump is gone.
4. `BotRunner._refresh_memories(state)` keys on `ctx.game_epoch` only (no `id(store)`,
   no private `service._store`, no `getattr` default); the loaded-save test goes through
   the real `load_state_file` path with a failing restore step.
5. `greedy._lookahead`/`_aggregate` are now public `lookahead`/`aggregate`; updated in
   planner, `src/arena/bench.py` and the tests. Same behaviour, same RNG draws (greedy
   tests unchanged and green, incl. exact draw counts).
6. `_final_order` returns a flat `(order, best_value, best_rejected, rejected_value)` — no
   unused scores, no nested pair. A one-step built plan leaves no memory (`advance()` is
   None), so the reason now says "no plan", not "new plan"; arena counters key on the
   `followed plan`/`plan void` prefixes (unchanged) and the arena counter tests stay green.
7. New `_final_order` tests: every try rejected, a rejected finalist ahead of cut
   candidates, one legal move. The hidden-cards test now applies the first move and uses
   the memory on the board it is valid for (asserts "followed plan" there), then compares
   against the hidden-cards variant.
8. Small: unreachable length check removed and nested `zone_sides` hoisted to module-level
   `_zone_sides` in `evaluate.open_combat_losses`; planner `_comment` in `engine_config.json`
   translated to English; "alternating finalists" wording replaced (finalists take further
   rounds); R65 65.11 (and `compute.py`) now say the reason goes to the arena failure file
   only, not the report; new module/function docstrings in `plan.py`, `prescore.py` and
   `planner.py` shortened to role + pointer to R65 65.11. `ActionPlan` anchor fields kept.

Anti-vacuity (each: break → red → restore → green, edits only in my files):
1. `_build_plan` back to `budget.expired`: `test_a_plan_is_built_after_the_search_deadline_
   under_the_live_limit` failed with `AssertionError: no plan: tactical_activate (value
   3.62); best rejected: turn_pass (value -15.18)` / `assert None is not None` (memory);
   restored → passes.
2. Unlimited guard back to the deadline-only expression: `test_a_deadline_without_a_clock_
   still_stops_after_the_finalist_round` timed out after 15 s inside `planner` (the endless
   finalist loop); restored → passes (iterations == 2).
3. Epoch bump moved back to the end of `load_state_file`:
   `test_runner_drops_all_memory_when_a_save_is_loaded` failed with
   `assert ctx.game_epoch == epoch_before + 1` / `assert 1 == (1 + 1)` (the failing restore
   never reached the late bump); restored → passes.
6. Reason keyed on `built is not None` again: `test_a_one_step_plan_leaves_no_memory_and_
   says_no_plan` failed with `AssertionError: new plan: setup_secret (value 10.00); best
   rejected: setup_secret (value 1.00)`; restored → passes. Arena counters:
   `test_arena_counts_followed_plans_and_threads_the_memory` and
   `test_a_failure_file_carries_reasons_but_never_the_memory` pass (2 passed).

QA (attempt 3, once, `-n 4`, arena line of `## QA` left to the orchestrator):
- `uv run pytest -q -n 4 tests/engine/test_planner.py tests/engine/test_plan.py tests/engine/test_compute.py tests/engine/test_greedy.py tests/engine/test_bot_runner.py tests/engine/test_arena.py tests/engine/test_layer_guard.py` — 172 passed (greedy unchanged: same tests incl. exact RNG-draw counts).
- `uv run ruff check src/engine src/arena src/api/bot_runner.py src/api/context.py tests/engine` — all checks passed.
- `uv run mypy src/engine src/arena src/api/bot_runner.py src/api/context.py tests/engine` — success, 67 files.
- Skipped: the `## QA` arena CLI line (orchestrator runs it); no long bot games, no full suite.
- Last small points (post-approval): `greedy.__all__` gains `lookahead`/`aggregate`;
  `docs/bot/PLAN.md`/`ARENA.md` renamed to `lookahead`; the no-clock fake raises
  `AssertionError` past its 2 calls (a regression fails instead of hanging); the planner
  test docstring mentions injected clocks; `game_epoch` bumps before `previous.close()`
  in `start_new_save` and before the swapped-out store's close in `load_state_file`.
- New test `test_a_clock_past_the_finishing_limit_after_replay_gives_a_shortened_plan`:
  the clock passes 95% after two replayed steps, leaving a one-step memory that the next
  decision follows. QA once: `pytest -q -n 2 test_planner + test_bot_runner` — 51 passed;
  ruff/mypy on the changed files — clean.

### Close (orchestrator, 2026-12-24)

Both reviews approve attempt 3. QA by the orchestrator: ruff and mypy clean; arena line 6 of 6 matches valid, `planner` followed a plan in 35.8 % of 662 decisions, 33 plans void, 0 fallbacks,
0 errors, 0 refused moves (far too few games to say which bot is stronger).
Tests: the first run had 1 failure, `test_two_greedy_bots_play_a_round_in_worker_processes` ("max steps", only `greedy` plays there); the full command was then green (173 passed) and the test alone passed 20 of 20,
18 of them under load. The cause of the one failure is unknown; it is in the backlog of `QUEUE.md`.
Reviews: both found that no plan was ever kept under a live time limit, which the orchestrator missed when reading the code.
