# Stronger bot: build-ready architecture

Status: APPROVED by the user on 2026-12-23, official rules first. Order changed with the user's yes the same evening after `docs/audit/2026-12-23/BOT_PLAN_REVIEW.md`: T-0896 and T-0899 (phase 0), T-0900 (phase 1), T-0897 (phase 2), its arena gate T-0898 (parked: the user wants no long bot games until `greedy` is checked on the positions of T-0896 and improved).
Goals, algorithms, sources and learning: `docs/plans/bot-ti4-plan.md`. What the engine already gives: `docs/bot/PLAN.md` section 2.
Contract between engine and bot: `docs/rules/R65.md`. This file adds what those three lack: modules, data passed between them, order, gates.

## Problem

- Every decision starts from nothing: `DecisionRequest` (`src/engine/compute.py:45`) carries no earlier plan, so the bot activates a system
  for one reason and moves, lands and produces for another.
- `greedy` tries candidates in generator order until the budget ends (`src/engine/algorithms/greedy.py:104-114`). A live decision has 2 s
  (10 s for key kinds), so with a long list a good move at the end may never be tried. Its continuation is one random playout.
- `src/engine/evaluate.py` adds up possessions. It does not see threats, scoring order, own secret objectives or damaged ships, and every
  technology, relic and action card is worth the same.
- The generator never offers some sensible moves (list below), so no algorithm above it can choose them.
- The two bot plans disagree (section "Decisions that already stand").

## Findings of 2026-12-23

Measured or read in the code by the director; method, limits of the measurements and sources: `docs/audit/2026-12-23/BOT_PLAN_REVIEW.md`. The
positions are those of `tests/engine/test_greedy_positions.py` (T-0896), three seeds each: `greedy` is right on 5 of 10.

| Finding | Cause | Closed by |
|---|---|---|
| Attacks three Dreadnoughts with one Carrier; stays in a lost fight it could leave | a simulation may end with the fight still open, so nobody has lost a ship yet | T-0899 |
| Leaves the home system open to an enemy fleet beside it | the evaluation has no term for danger | T-0899 |
| Abstains when one planet decides the vote | the agenda is not resolved in the simulation, exhausted planets cost full price although they ready afterwards | T-0899 |
| Does not build with 10 trade goods | a unit is worth less than the resources it costs | T-0899 |
| Never gains from buying command tokens; spending one costs 2 points | the evaluation adds the reinforcements to the pools, so a gained token is worth 0 | T-0899 |
| Sees about 2 to 4 of about 20 possible actions in 2 s | one simulation takes 0.5 to 1 s of CPU time; 82 % is applying moves, evaluation 1 % | T-0900 |
| Most of that time is repeated questions | the list of covered components is rebuilt on every call; hooks are asked again for the same state. Keeping both was 4 times faster in a trial, with identical values | T-0900 |
| Choosing an action, the most important choice, gets the short limit | `tactical_activate` and `strategy_play` are not in `key_decision_kinds` | T-0897, for `planner` only |
| Repeated tries of one move can repeat one lucky fight | same sampled state, same dice | T-0897: new sample per round of tries |
| Plain sequential halving does not fit a time limit | it must know the number of tries in advance | T-0897: a form that can stop at any moment |
| `greedy` against `planner` at 200 iterations was not equal work | `greedy` with one sample stops after one pass over its list | T-0898: `samples=200` for the base bot |

Limits to remember in every phase:

- Sampling hidden cards lets a search believe it may act differently in each sampled world (strategy fusion); more samples do not cure it. A plan is therefore
  dropped after dice, reactions and new information.
- The AsyncTI4 export holds final states without unit positions. A model that is right about them is not proven right in the middle of a game.
- With so few simulations a short, well ordered list is worth more than a better search. That is why priced actions (phase 4) come before the chance to
  win (phase 5).

## Decisions that already stand

Where the documents disagree, the user's later decision (2026-12-02, `bot-ti4-plan.md` section 1) wins over 2026-11-16:

| Topic | Holds | Outdated text to fix |
|---|---|---|
| Neural networks, GPU | allowed, but only in the learning stage and only if they win in the arena | `docs/bot/PLAN.md` sections 3 and 6 |
| Thinking time | switch: Fast 10 s, Standard 60 s, Deep 3 min (default), Unlimited up to 10 min, for important decisions; small ones stay fast | `R65.md` 65.7, `PLAN.md` section 6 |
| Main method | plans built from priced actions and simulated in the real engine; no classic MCTS, no RHEA alone | `PLAN.md` section 3 |

Unchanged: strict projection only, moves only through `core/`, seed and clock from outside, no rule copied into `engine/`, numbers in
`engine_config.json`. The live default stays `greedy` at 2 s / 10 s until a new algorithm passes its gate.

Settled with the user on 2026-12-23: official rules first; `greedy` stays as the app tester (explore, novelty) and as the
yardstick; the new bot is a separate algorithm named `planner`.

## Solution

```text
Observation + memory of the seat
        |
   generator (legal*.py) ---> candidates
        |
   prescore: cheap order, safe default always kept
        |
   planner: plan still valid? -> next step of the plan
            otherwise simulate the best candidates -> new plan
        |            uses: evaluate, combat odds, payments
        v
DecisionResult: moves + new memory + reason
```

### Modules

| File | Job | Interface | Phase |
|---|---|---|---|
| `src/engine/compute.py` (change) | carries memory and reason | `DecisionRequest.memory`, `DecisionResult.memory`, `DecisionResult.reason` | 2 |
| `src/engine/plan.py` (new) | the plan of one action | `ActionPlan(anchor, steps, reason)`, `next_step(plan, observation, legal)` | 2 |
| `src/engine/prescore.py` (new) | cheap order of candidates before the budget is spent | `order(legal, observation, ctx) -> list[int]` | 2 |
| `src/engine/algorithms/planner.py` (new) | the algorithm | registered as `planner` | 2 |
| `src/core/combat_odds.py` (extend) | odds and expected losses; also a fleet that is not in the system yet | existing `simulate`, plus an entry point for a hypothetical attack | 3 |
| `src/engine/payment.py` (new) | exact cheapest set of planets and trade goods, keeping what an objective needs | `cheapest(options, need, keep)` | 3 |
| `src/engine/win_chance.py` (new) | chance to win per player, sum 1 | `win_chances(state, ctx) -> dict[str, float]` | 5 |
| `src/engine/tactics.py` (new) | 10-30 priced actions ("take X with this fleet, 78 %") | `proposals(observation, ctx) -> list[Proposal]` | 4 |
| `src/engine/round_plan.py` (new) | order of actions to the end of the round, answers of the rivals | `plan_round(...) -> RoundPlan` | 6 |

Files of phases 4 to 6 are named so that nobody builds them elsewhere; their exact signatures are settled in the ticket of the phase.
The directories `strategic/`, `operational/`, `tactical/`, `diplomacy/` from `PLAN.md` section 4 are not created.

### Memory

- `memory` is an opaque, picklable value of one seat. The caller stores it and passes it back; it never enters `GameState`, a save, a
  projection or a log another player can read. Callers: `src/api/bot_runner.py`, `src/arena/match.py`, `tests/engine/fuzz.py`.
- The caller stores it only after a move of that decision was accepted, together with the move that was accepted. If another move than the
  planned one went through, the plan is dropped.
- A plan has an anchor: round, own seat, activated system. It is used only while the anchor matches and its next step is among the legal
  moves (or is accepted by the simulation); otherwise the bot plans again. Undo, a loaded save, a restart and a new game therefore need no
  special case in the plan; the runner also drops all memories when another game is loaded (not in `BotRunner.notify`, which fires after every commit).
- Dice, a reaction or a new unit in the system after the plan was made also cancel it. Combat decisions are always made afresh.
- Same observation + memory + seed + iteration budget = same decision.

### Phase 2: `planner`

1. Prescore: kinds are interleaved so that each kind is tried early; inside a kind systems with an own objective, a weakly defended planet or
   Mecatol Rex go first. No simulation here. Index 0 stays the fallback.
2. Several continuations per promising candidate, first all once, then more budget for the better half (sequential halving, in a form that can stop at any
   moment: a time limit does not tell the number of tries). Each round draws new hidden cards and dice, the same for all candidates of the round. The
   best sequence that the rules accepted becomes the plan. Choosing an action gets the 10 s limit.
3. The next decisions of the same action follow the plan.
4. The reason (chosen plan, value, best rejected option) goes to the server log and to the arena report, never to other players.

### Generator gaps to close first

Found in the audit of 2026-12-23. They change the moves of `greedy` too, so they are fixed before the first comparison.

| Gap | Where | Checked by the director |
|---|---|---|
| Votes: all planets or only the first one, nothing between | `legal.py:747-750` | yes |
| Secondary with Perfect Synthesis and empty reinforcements: never offered, core allows it | `legal.py:419-420`, `strategic_action.py:929-930`, `:979-986` | yes |
| Movement variants are cut to 10 before they are validated, cargo choices last | `legal_tactical.py:928-935` | yes |
| Retreat: only the first token pool, only the default cargo | `legal_tactical.py:1333-1349` | yes |
| Production paid with commodities only when nothing else works | `legal_tactical.py:1103-1119` | yes |
| Only the first Plasma Scoring shooter and the first extra-dice source | `legal_tactical.py:1457-1468`, `:1509-1520`, `:1619-1631` | yes, small effect: left for phase 4 |
| Determinization may deal a card the bot saw leave the game | `simulate.py:404-415` | not a fault: written in the code as the last way out of a stall |

T-0896 closes the first five rows.

## Order and gates

| Phase | Content | Gate |
|---|---|---|
| 0 | Generator gaps (T-0896); `greedy` and the evaluation: fights, home, votes, production, command tokens (T-0899) | no rejected generated move, no stall; all positions pass |
| 1 | Speed of applying a move, 82 % of a simulation: hook questions and the list of covered components (T-0900) | same decisions as before at the same iteration budget; a simulation at least 3 times faster |
| 2 | Memory, prescore, `planner` (T-0897) | beats `greedy` (T-0898) |
| 3 | Combat odds and payments | odds agree with fights played in the engine; never pays more than today |
| 4 | Priced tactical actions, routes to VP, secrets | beats phase 3 |
| 5 | Chance to win instead of a sum of possessions (first a simple model from the AsyncTI4 export, without personal data) | better than "most VP wins" on games it has not seen AND on positions from the middle of our own games (the export holds final states), and beats phase 4 |
| 6 | Plan of the whole round | beats phase 5: the first strong version |
| not placed yet | One decision on several cores, thinking during other players' turns, the switch for thinking time: decided after the numbers of phase 1 | - |
| later | Deals and agendas, learning, difficulty levels, chat | `bot-ti4-plan.md` stages 8 to 11 |

"Beats" means: same maps, factions and seeds with rotated seats, official content, and an equal limit for both sides; the interval of the
win share in the arena report (`src/arena/report.py:33`) lies above the equal share. One run with an iteration limit (reproducible) and one
with the live time limit. A module that does not pass stays switched off or is removed.

## Testing decisions

- Memory: a plan is dropped after an Undo, a changed board and a rejected step; it is never visible in another player's web data.
- Fairness: the existing test that changed hidden cards do not change the decision is repeated for `planner` with memory.
- An all-bot game with `planner` reaches the end; a wrong or empty memory never stalls it.
- A small set of saved positions with an obvious best move ("you can win this round", "do not lose the home system") grows with every phase.
- Arena runs need the CPU alone and are started only in the step of the queue that names them. For scale: on 2026-12-20 four matches of
  4 players with 8 workers took 49 minutes without a time limit.

## Work beside the queue

- Tickets run beside the queue when their files are disjoint. T-0899 and T-0897 never run beside T-0840 (`R65.md`, `bot_runner.py`). T-0900 waits for T-0886
  and T-0887 (`reaction_pause.py`) and goes before T-0892 (`movement.py`).
- T-0890 to T-0892 change `legal_social.py`, `legal_components.py` and `actions_*`; the bot tickets do not touch those files.
- Combat odds (phase 3) are checked against fights again after T-0891 and T-0892, which change dice and rerolls.

## Out of scope

- PAX strength, neural networks, difficulty levels, personalities, chat: later stages.
- The "Start from a situation" menu: own ticket, it helps the user's tests and not the bot.
