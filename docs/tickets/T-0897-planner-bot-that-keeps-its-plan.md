---
id: T-0897
title: Add the planner bot, a copy of greedy that plans an action and keeps to the plan
status: open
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
