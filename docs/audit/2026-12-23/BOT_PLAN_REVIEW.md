# Bot plan, algorithms and ticket queue: review of 2026-12-23

Research note of the director. It changes no plan, ticket or code. Reviewed: `docs/plans/bot-architecture.md`, `docs/plans/bot-ti4-plan.md`,
`docs/bot/PLAN.md`, `docs/rules/R65.md`, T-0896 to T-0898, `docs/tickets/QUEUE.md` and every open ticket.

## Verdict

- The main direction is sound: plans built from game actions, simulated in the real engine, no classic MCTS, no LLM choosing moves.
- The order of the bot phases is not. Three things come before `planner`: the evaluation, the speed of applying a move, and a fair comparison.
- The ticket queue has no circular dependency and no file conflict between parallel tickets. It lacks one ticket (the `greedy` fix) and has
  small gaps in the `Owns` column.

## Measurements

Scripts were throwaway and read-only. Positions: `src.arena.bench.position`, seed 11, official content, choice of an action in the action phase.
CPU time of one process. Another session kept the machine at 76-100 % load, so absolute times are too high; an idle machine is faster.
The positions were played by the passive bot, so they hold few fights and the noise figure is a lower bound.

| Measured | 3 players, round 1 | 3 players, round 3 | 6 players, round 2 |
|---|---|---|---|
| Moves on the list | 23 | 23 | 17 |
| One simulation of `greedy` (`_lookahead`), mean of 50 | 0.90 s | 0.88 s | 1.02 s |
| Simulations inside the 2 s limit (1.7 s soft) | about 2 | about 2 | about 2 |
| Simulations inside the 10 s limit (8.5 s soft) | about 10 | about 10 | about 8 |
| Spread between repeats of one move (median standard deviation) | 0.33 | 0.30 | 0.15 |
| Value of +1 command token from the reinforcements | 0.0 | 0.0 | 0.0 |

Where one simulation spends its time (3 players, round 3): applying moves 82 %, listing moves 16 %, evaluation 0.9 %, projection 0.3 %.
One applied move took 150 ms on average; `docs/bot/ARENA.md` section 5 says about 20 ms. By `cProfile` most of it is who may react
(`reaction_pause.eligible_players`) and the automatic route (`movement._auto_route`), both asking the hooks again and again.

The existing `rules_hooks.memoize_hooks` around those two calls gave identical values in all 6 comparisons and 1.1 to 1.6 times the speed.
It is a cheap first step, not the whole answer.

Second trial the same evening, on a less loaded machine: also keeping the result of `rules_hooks.covered_components` per registry took one
simulation from 0.55 to 0.13 s (3 players, round 1), 0.57 to 0.14 s (round 3) and 0.90 to 0.21 s (6 players), values identical in all runs. T-0900 builds it.

## Findings on the bot

### 1. The evaluation gives command tokens no value (fault)

`command_tokens_value` (`src/engine/evaluate.py:138-145`) adds the three pools and the reinforcements. A token gained from the reinforcements
moves inside that sum, so it is worth 0; a token placed on the board costs 2. Buying tokens with Leadership is therefore only a cost to
`greedy`, and a tactical action starts 2 points down. `planner` uses the same evaluation (T-0897), so it would plan towards the same wrong
goal. T-0896 has no position that shows it. Other known holes, already in the spec: own secret objectives, threats, value of single cards.

### 2. The most important choice gets the short limit

`key_decision_kinds` in `assets/config/engine_config.json` holds strategy pick, strategy primary step, agenda vote and hit assignment, not
`tactical_activate`. Choosing what to do in the turn gets 2 s, which is about 2 of 23 moves. For `planner` this choice makes the whole plan,
and the steps after it cost almost nothing.

### 3. Sequential halving needs a known and larger budget

- It splits a fixed, known number of tries into rounds [1]. A live decision has a time limit, so the number is not known. A version that can
  be stopped at any moment exists and performed about as well in ten board games [2].
- With 2 to 10 simulations for 23 moves no halving takes place. Until the engine is faster, the cheap order (`prescore`) decides nearly
  everything and deserves most of the care and tests in T-0897.
- T-0897 does not say that repeated tries need new dice and new hidden cards. On one sampled state every try rolls the same dice, and the mean
  repeats one lucky fight. Rule to add: each round of tries draws a new `determinize`, the same one for all moves compared in that round.

### 4. Sampling hidden cards has a known limit

A search over sampled worlds believes it can act differently in each of them, although the player cannot tell them apart (strategy fusion);
more samples do not cure it [3]. T-0897 is right to drop the plan after dice, reactions and new information. Keep that rule in all phases.

### 5. Phase 2 speeds up the wrong part

The spec names unit cost, objective progress and repeated projection: together about 1 % of a simulation. The target is `apply`: hook
lookups while checking who may react, and route search. Speed also makes every later test and arena run cheaper, so it belongs before `planner`.

### 6. Two parts of the older plan have no phase

`bot-ti4-plan.md` stage 3 has one decision on many cores and thinking during other players' turns; its section 1 has the thinking time
switch (10 s / 60 s / 3 min). `bot-architecture.md` mentions the switch and gives neither a phase. The estimate of 50-100 simulated rounds in
60 s dates from 2026-12-02 and must be measured again before phase 6 is planned.

### 7. The arena gate T-0898 is not fair and probably too small

- `greedy` has `samples` 1 and stops after one pass over the list. With `--iterations 200` it uses at most as many tries as there are
  moves, while `planner` may use all 200. "Equal work" in T-0897 and T-0898 is not true. Give the base bot enough samples to spend
  the limit too, for example `base=greedy:samples=200`.
- Run 1 has 60 matches, 90 seats per bot. To pass, `planner` must win about 65 % of the matches; in run 2 (30 matches) about 71 %
  (computed with `wilson_interval`). A real but smaller gain ends as "undecided".
- The estimate of 4 to 6 hours comes from `greedy`, which does far fewer tries per decision. Measure a short run first.

### 8. The later phases

| Phase | Method | Opinion |
|---|---|---|
| 3 | Monte Carlo fights and exact payments | good; `src/core/combat_odds.py` already does 1500 trials with real units, no Markov chain needed at first. Check again after T-0892 |
| 4 | Conditional logit from AsyncTI4 | good first model, but the export holds final states without unit positions. "Better than most VP wins" on final states does not prove it judges the middle of a game. Add a check on positions from our own games |
| 5 | Priced actions | the most valuable step for real strength: it makes the list short, which suits a slow engine |
| 6 | Beam search, mutations, answers of the rivals | keep, decide after new speed numbers. Evolution search alone suffers from a wrong model of the rival [4], as the plan says |
| later | Self-play learning | the plan is right that self-play alone is risky with several players [5]; people's data as an anchor worked in Diplomacy [6] |

Checked by abstract: the statements of `bot-ti4-plan.md` section 6 on SearchBot, Diplodocus, DORA, Portfolio RHEA, RHEA against MCTS, fixed-depth
planning, trees against networks, Magic, HexMachina and SPIN-Bench match their sources. The fixed-depth source studied Clash Royale and
Pommerman, so it supports our choice only by analogy. Not checked: the TI4 projects on GitHub, the slice report, Terraforming Mars, Race for the
Galaxy, the negotiation paper, Gumbel AlphaZero, AlphaZe**, and the numbers computed from the AsyncTI4 file.

Only one AsyncTI4 export is in `data.local/asyncti4/` (2026-12-02). The plan asks for a new one every 1-2 days, kept outside the repository.

## Proposed order of the bot work

1. T-0896 (running): missing moves and the positions.
2. New ticket: `greedy` and the evaluation. Command tokens first, then every position that failed; one position where buying tokens is right.
3. New ticket, moved up from phase 2: speed of `apply`. After T-0886 and T-0887 (`reaction_pause.py`), not beside T-0892 (`movement.py`). Gate: same
   decisions at the same iteration limit, numbers before and after.
4. T-0897 with four additions: new sample per round of tries, halving that can stop at any time, the long limit for choosing an action, a
   prescore test on the positions.
5. T-0898 after its comparison is made fair; the user still decides on the night.
6. Phase 3 after T-0892, then phase 5 before phase 4, then phase 6.

## Findings on the queue

Checked: all open tickets against the files, and 19 pairs that may run side by side. No common file in any pair.

| Finding | Where | Proposal |
|---|---|---|
| No `greedy` ticket, although the standing rule promises one and T-0830 step 3 waits for the end of the ban on long games | `QUEUE.md` standing rules, steps 3 and 7 | write it when T-0896 reports; put it before T-0897. It is on the road to v1 through gate row D |
| T-0897 starts right after T-0896 | step 3 | after the two new tickets; T-0840 then goes first, both edit `bot_runner.py` and `R65.md` |
| Friends wait for the whole designer chain: T-0844 needs T-0882, which needs T-0880, T-0866, T-0889 | steps 4 to 7 | the user chooses: keep, or run T-0844 after T-0895 and let T-0882 repair its selectors |
| Point 8 names `src/api/bug_reports.py`; no step and no `Owns` entry has it | T-0895 | add it to both |
| Files used by the steps but missing in `Owns` | T-0892 `+src/core/roll_step.py`, `tests/test_activity.py`; T-0889 new request file in `frontend/src/api/`; T-0866 and T-0880 tutorial targets; T-0878 `STYLE.md`, e2e selectors | add; no conflict today |
| Line numbers that point elsewhere | T-0884 (`app.py:1122` is past the end, now 1101), T-0840 (`bot_runner.py:176` is 179, `app.py:485` is 819), T-0888, T-0841, T-0876, T-0890 | refresh each ticket just before it starts; edits before it would move them again |
| "Waits for the user's yes" for an approved spec | T-0896 out of scope | harmless, leave the running ticket alone |
| Dependencies in the prose older than the queue | T-0840, T-0841, T-0844 | the queue decides; correct on refresh |

The rest of the order holds: T-0876 alone in `frontend/src`, T-0884 before T-0895, T-0891 before T-0892 before T-0893, one designer at a time.

## Sources

1. Karnin, Koren, Somekh, Almost Optimal Exploration in Multi-Armed Bandits, 2013: http://proceedings.mlr.press/v28/karnin13.pdf
2. Anytime Sequential Halving in Monte-Carlo Tree Search, 2024 (abstract): https://arxiv.org/abs/2411.07171
3. Long, Sturtevant, Buro, Furtak, Understanding the Success of Perfect Information Monte Carlo Sampling, 2010 (excerpt): https://ojs.aaai.org/index.php/AAAI/article/view/7562
4. Opponent modelling in an RTS game, MCTS and RHEA, 2020 (abstract): https://arxiv.org/abs/2006.08659
5. No-Press Diplomacy from Scratch (DORA), 2021 (abstract): https://arxiv.org/abs/2110.02924
6. Human-Regularized Reinforcement Learning and Planning (Diplodocus), 2022 (abstract): https://arxiv.org/abs/2210.05492
