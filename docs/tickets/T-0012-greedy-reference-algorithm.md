---
id: T-0012
title: Add a simple one-step lookahead bot as the template for real algorithms
status: done
owner: builder
scope: backend
created: 2026-12-02
---

## Goal

A first, deliberately simple "thinking" bot exists: it tries each possible move on a private copy
of the game and picks the one that leaves it best off. It proves that the whole path (observe,
simulate, choose, play live, play in the arena) works, it is the opponent new algorithms must beat,
and its file is the template to copy.

## Context

- Contract: `src/engine/compute.py`, `src/engine/simulate.py`, package `src/engine/algorithms/`
  (T-0007). Arena: `src/arena/` (T-0010). Rules: `docs/rules/R65.md` 65.2, 65.3, 65.6.
- All weights are `⚠️ ASSUMPTION` design values, not TI4 rules; they live in
  `engine_config.json` -> `bot.algorithm_params.greedy`, not in code.
- Unit costs, planet values and so on come from the registry.

## Steps

1. `src/engine/evaluate.py` (new) - `evaluate(state, ctx, player_id, weights) -> float`: own value
   minus the best rival's value. Terms: victory points, progress to revealed objectives
   (`core/objective_progress.evaluate`), planets (resources + influence), fleet and ground force
   cost, technologies, command tokens, trade goods and commodities, action cards, relics and
   fragments. One small function per term, so algorithms can reuse them.
2. `src/engine/algorithms/greedy.py` (new) - `greedy`: determinize the observation, apply each
   candidate with the engine, evaluate, order by value; ties go to the generator's order. Stops
   when the budget is spent and returns the best so far. Params: weights, number of determinized
   samples. Candidates that core rejects go last. Ending or passing early is only as good as its
   value: avoid endless free actions by keeping the generator's default on ties.
3. `assets/config/engine_config.json` - weights. Keep `algorithm_by_difficulty` unchanged.
   Also `src/arena/report.py`: a pairwise tie (equal shared rank at the round cap) counts half for
   each side instead of as a loss for both, with a test.
4. Tests `tests/engine/test_greedy.py`: scores an available objective; takes the free planet rather
   than doing nothing; same request and seed = same decision; respects an iteration budget of 1;
   never mutates the observation; each `evaluate` term moves in the right direction.
5. `docs/bot/PLAN.md` - the arena result of `greedy` against `random` and `first` (command, seed,
   table), status of B2, B4 and B5.

## Done when

- `uv run python -m src.arena --bots greedy,random,first --games 4 --players 3 --seed 1` finishes
  with 0 invalid matches and `greedy` has a clearly higher average VP than `random`. If it does
  not, report the real numbers; do not tune the arena.

## QA

```bash
uv run pytest -q -n 4 tests/engine/test_greedy.py tests/engine/test_layer_guard.py tests/engine/test_compute.py
uv run python -m src.arena --bots greedy,random,first --games 4 --players 3 --seed 1
uv run ruff check src/engine tests/engine/test_greedy.py
uv run mypy src/engine tests/engine/test_greedy.py
```

## Out of scope

- Multi-step search, combat Monte Carlo, difficulty levels, new dependencies.

## Result

### Changed files

- `src/engine/evaluate.py` (new) - `evaluate(state, ctx, player_id, weights)` = own value minus
  the best rival; one small function per term (`TERMS`), all keys named after the config
  weights. `weights_from(settings)` reads one float per term, so the numbers live only in
  `engine_config.json`. `src/engine/algorithms/greedy.py` (new) - the reference one-step
  lookahead: determinize the observation, apply each candidate on a private `Table`, play a
  short own continuation (seedable random pick among acting candidates, ending/skip-step moves
  avoided), evaluate, order by value; ties keep the generator's order; a candidate rejected by
  the rules goes last. A candidate's value is the **mean over the complete samples it was
  accepted in** (a lucky sample must not lift it); if the budget ends mid-sample, only complete
  samples are compared, and with none the one partial sample is used (documented in the code).
  The `Budget` (soft deadline at 85%) stops the loop and returns the best order so far - not a
  fallback. The docstring names the first thing to improve in a copy: order or prune candidates
  before spending the budget, because the generator's order decides what is looked at.
- `assets/config/engine_config.json` - only `bot.algorithm_params.greedy` (weights, `samples`,
  `continuation`); `algorithm_by_difficulty` unchanged.
- `src/arena/report.py` - a pairwise tie (equal shared rank at the round cap) counts 0.5 for
  each side (`PairRow.wins: float`); text prints `:g`.
- `tests/engine/test_arena.py` - the existing pair assertion updated (1 real win + 2 tied seat
  pairs = 2.0) and a new `test_a_pairwise_tie_counts_half_for_each_side`.
- `tests/engine/test_greedy.py` (new) - objective scored, free planet taken next to home,
  same request+seed = same decision, defaults from `engine_config.json`, iteration budget 1,
  observation never mutated, every `evaluate` term moves in the right direction, a fake
  evaluation orders by the sample MEAN (max would order differently), and a fake clock proves
  the soft deadline returns a non-fallback order built only from the candidates it reached.
- `docs/bot/PLAN.md` - §7 arena result, B2/B4/B5 statuses.

### QA (run in this session)

- `uv run pytest -q -n 4 tests/engine/test_greedy.py tests/engine/test_layer_guard.py`
  -> `24 passed in 3.06s`. Also `uv run pytest -q -n 4 tests/engine/test_greedy.py
  tests/engine/test_layer_guard.py tests/engine/test_compute.py` -> `37 passed in 4.08s` and
  `uv run pytest -q tests/engine/test_arena.py` -> `17 passed in 6.56s` (the new report tie
  test included).
- `uv run python -m src.arena --bots greedy,random,first --games 4 --players 3 --seed 1`
  -> run with `--out <temp dir>` only (same command, git-ignored output path), 12 matches,
  **0 invalid, 0 fallbacks, 0 errors**, all 12 ended by victory (8-9 rounds), ~398 s on 11 jobs
  (below the ~10 min threshold, so no `--max-rounds 6` needed):

  | contestant | seats | wins | win% | avgVP | rank | avg ms | p95 ms | max ms |
  |---|---|---|---|---|---|---|---|---|
  | greedy | 12 | 12.0 | 100% | 8.08 | 1.00 | 494 | 2344 | 21426 |
  | random | 12 | 0.0 | 0% | 2.17 | 2.50 | 0 | 0 | 8 |
  | first | 12 | 0.0 | 0% | 2.50 | 2.50 | 0 | 0 | 18 |

  Pairwise: greedy over random 12/12, greedy over first 12/12.
- `uv run ruff check src/engine/algorithms/greedy.py tests/engine/test_greedy.py` -> no issues.
- `uv run mypy src/engine/algorithms/greedy.py tests/engine/test_greedy.py` -> no issues.
  (The earlier wider `ruff`/`mypy` over all of `src/engine` was also clean.)

### Skipped checks

- None. The full suite / `tests/engine/` simulation was not run (not in this ticket's QA).

### Open questions / notes

- `greedy` is clearly ahead of both baselines, but its arena worst case (21.4 s, p95 2.3 s,
  budget 200 iterations, no deadline) is above the live 2 s/10 s budget. In a live game the
  soft deadline (85%) stops the loop and greedy still returns its best order so far - NOT a
  fallback; the practical consequence is that it compares fewer candidates, so the generator's
  order decides what was looked at and a valuable move late in the list may stay untried.
  Speed work belongs to T-0017/B6.
- Evaluation is a public-information estimate: unit cost ignores damage/position, an exhausted
  planet still counts its full value (so production looks cheap), and foreign action cards are
  counted from the determinized sample. All are documented ⚠️ assumptions, not rules.
- The continuation is a seeded random playout among the acting candidates, not a search; a
  random move variant can hide a valuable chain (the free-planet test pins seed 0). Later
  algorithms replace `_lookahead` with a real search.
- The arena logged two `random` rejections (`tactical_produce` while a strategy primary was
  unresolved); they are pre-existing generator gaps (T-0013/T-0014), not `greedy`.
