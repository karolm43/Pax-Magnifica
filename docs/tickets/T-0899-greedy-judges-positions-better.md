---
id: T-0899
title: Teach greedy to value fights, home, votes, production and command tokens
status: open
owner: builder
scope: backend
created: 2026-12-23
---

## Goal

The bot of today's live games stops making five mistakes anybody would notice: it no longer throws one Carrier at three Dreadnoughts, leaves the
home system open to an enemy fleet, abstains when one planet would decide the vote, stays in a lost fight it could leave, or skips building with 10 trade
goods in hand. It also buys command tokens when it has influence to spare. What it already does well stays.

## Context

- Source: the result table of T-0896 and `docs/audit/2026-12-23/BOT_PLAN_REVIEW.md` finding 1. Contract: `docs/rules/R65.md` 65.2 to 65.8,
  `src/engine/CLAUDE.md` (no game rule copied into `engine/`; numbers live in `assets/config/engine_config.json`, block `algorithm_params.greedy`).
- All ten positions are in `tests/engine/test_greedy_positions.py`. Right today: scores the winning objective, activates the system of a free planet,
  lands everything on an undefended planet, follows Diplomacy to ready planets, takes a free technology.
- The causes below come from reading the code. Confirm each one on its position before changing anything.
- **1. Attack on a far stronger fleet.** `_lookahead` (`src/engine/algorithms/greedy.py:142-175`) stops when the own seat has no move or six moves are
  used, so the position can be judged with the fight still open and every ship alive. `src/core/combat_odds.py:188` (`system_odds`) already gives
  the chances for fleets that stand in one system, with real units, upgrades and damage; it does not model Space Cannon, retreats or cards.
- **2. Home left open.** `src/engine/evaluate.py` has no term for danger. Enemy ships next to the home system count for nothing.
- **3. Vote.** Outside an own action there is no continuation, so the agenda is never resolved in the simulation, and exhausted planets are charged in
  full. All planets ready in step 3 of the agenda phase (`docs/rules/R51.md`, `docs/rules_tirules/R_agenda_phase.md:16`), but not between the two
  agendas (R51 point 4). A planet spent on the second agenda therefore costs nothing, on the first one only votes on the second.
  **The position itself is wrong**: Minister of Antiquities gives the elected player a relic (`assets/data/agendas/pok.json`), and p1 can elect itself with the same planet. The right
  move is outcome `p1` with exactly the 6, not `p3`.
- **4. Doomed fleet.** The same open fight as in point 1: staying looks free.
- **5. Production.** A trade good is worth 1.0 and a resource on a ready planet 1.0, a ship only 0.3 and a ground force 0.15 per point of cost. Every build
  is a loss on paper.
- **6. Command tokens.** `command_tokens_value` (`evaluate.py:138-145`) adds the reinforcements to the three pools. A gained token moves inside that sum
  and is worth 0; a token placed on the board costs 2. Three influence buy one token (`src/core/strategy_cards/leadership.py:32`).
- The position against the stronger fleet accepts only `turn_pass`. Once building is worth something, activating the home dock may be just as good. The
  mistake to test is the attack.
- The value is own minus the best rival, so every term also judges the rivals. Keep that.
- One simulation takes about 0.5 to 1 s, 82 % of it in applying moves (T-0900). Do not make it longer: a cheap estimate beats more simulated moves.
- `tests/pax_kit.py` and `tests/test_pax_gate_objectives.py` use `evaluate`. The live bot changes with this ticket: say in `## Result` that the backend
  needs a restart.

## Steps

1. `tests/engine/test_greedy_positions.py`: correct the vote (outcome `p1`) and the stronger fleet (any move but activating that system). New positions, each with
   its opposite where one is named:
   - buy at least one token with Leadership when ready planets hold 6 influence to spare; do not buy when the trade goods or planets are needed to score an
     objective now;
   - take a free planet worth 1/0 instead of passing with two or more tactic tokens;
   - attack one Destroyer with three Dreadnoughts when a planet stands behind it;
   - leave the home system when no enemy is near;
   - abstain when no vote the seat can cast changes the result.
2. `src/engine/evaluate.py`: command tokens count in the three pools only; a term for an enemy fleet beside the own home system that is stronger than what
   defends it (adjacency from `core/`, no copy of movement rules).
3. `src/engine/algorithms/greedy.py`, `src/engine/evaluate.py`: a fight still open at the end of a simulation is priced by the odds of `core/`, never as if nobody had lost
   a ship. A side that is likely to lose counts as having lost that share of its fleet.
4. `src/engine/algorithms/greedy.py`: a vote is judged after the agenda is resolved, the seats still to vote taking their safe default. Exhausted planets cost what
   they really cost at that moment. The relic of Minister of Antiquities then shows up in the `relics` term by itself; no list of card names.
5. `assets/config/engine_config.json`: weights so that a built unit is worth slightly more than what it cost, a token more than the influence it costs, and a
   free planet more than the token used to take it. Every new number is an ASSUMPTION.
6. `docs/rules/R65.md` 65.8: the new terms and weights with the reason in one line each.
7. `tests/engine/test_greedy.py`: the test of each term follows the new meaning; explore and novelty stay as they are.

## Done when

- All positions pass with three seeds each and no `xfail` is left.
- No position was made easier; the two corrected ones are named in `## Result` with the old and the new expectation.
- A token moved from the reinforcements to a pool raises the value; a token spent from a pool lowers it.
- Same seed and iteration limit give the same decision; hidden cards of others still change nothing.
- `## Result` has `### Anti-vacuity`, a table of all positions before and after, every old and new weight, and the time of one simulation before and after on the same position (not more
  than 10 % longer).

## QA

```bash
uv run pytest -q -n auto tests/engine/test_greedy.py tests/engine/test_greedy_positions.py tests/engine/test_compute.py tests/engine/test_layer_guard.py tests/test_pax_gate_objectives.py
uv run ruff check src/engine tests/engine/test_greedy.py tests/engine/test_greedy_positions.py
uv run mypy src/engine tests/engine/test_greedy.py tests/engine/test_greedy_positions.py
```

## Out of scope

- Keeping a plan between decisions and the order of candidates (T-0897), faster code (T-0900), missing moves in `legal*.py`.
- Chance to win, own secret objectives, the value of single cards and technologies: phases 4 and 5 of `docs/plans/bot-architecture.md`.
- Whole bot games, arena and fuzz runs; tuning for PAX.
