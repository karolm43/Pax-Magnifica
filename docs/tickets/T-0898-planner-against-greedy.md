---
id: T-0898
title: Let planner play greedy in the arena and record who is stronger
status: open
owner: orchestrator
scope: docs
created: 2026-12-23
---

## Goal

The user learns from real matches whether `planner` beats `greedy` on official rules, by how much and how fast it thinks. The answer
decides whether `planner` may enter live games and whether the next phase of the bot starts.

## Context

- **Parked (user, 2026-12-23):** no long bot games until `greedy` is checked and improved.
- Gate of phase 2 in `docs/plans/bot-architecture.md`, section `## Order and gates`. The report gives each bot its win share with a 95 %
  interval and the equal share beside it (`src/arena/report.py`, `ci_low`, `fair_share`).
- After T-0896, T-0899, T-0900 and T-0897.
- **Equal work.** `greedy` with `samples` 1 stops after one pass over its list and would use a part of the limit, `planner` all of it. The
  base bot therefore gets `samples=200`, which the iteration limit cuts.
- Two bots at three seats make 6 matches per base seed. On 2026-12-20 six such matches took 37 minutes on 6 workers, but with far fewer tries
  per decision than here. The length of a run is not known until step 2 has measured it; each run needs a yes from the user for that night.
- What a result can show: with 60 matches `planner` passes only when it wins about 65 % of them, with 30 matches about 71 %. A smaller real gain ends as
  "undecided".
- The arena uses the whole CPU: no other test, e2e or arena run beside it, and no game of the user.

## Steps

1. Ask the user for the night. Check that no game of the user is running.
2. Measure: the first command of `## QA`, two rounds. From it work out how long run 1 takes. If it does not fit into one night, lower `--iterations` before the run (not
   below 20) and keep at least 60 matches; tell the user the expected time.
3. Run 1, equal and reproducible work: the second command.
4. Run 2, equal time limit per decision: the third command, on another evening if needed. `planner` spends less in total here, because steps of a plan are nearly
   free; the report names the total thinking time of both.
5. Read failures and refused moves before the win shares. A match that stalled or crashed is a bug for the director, not a lost game.
6. Write the result into `docs/bot/PLAN.md` (table of arena results) and into `## Result` here: win share with interval, victory points,
   average and slowest decision, share of followed plans, how many matches counted.

## Done when

- Verdict for each run, in these words: **stronger** (lower end of the interval above the equal share), **weaker** (upper end below it) or
  **undecided**. Undecided is not a pass; the ticket says how many more matches would be needed.
- `planner` stays out of live games in any case; with "stronger" in both runs the director asks the user about it.

## QA

```bash
uv run python -m src.arena --bots "base=greedy:samples=200;planner" --content official --players 3 --games 1 --seed 590 --max-rounds 2 --iterations 40 --jobs 6
uv run python -m src.arena --bots "base=greedy:samples=200;planner" --content official --players 3 --games 10 --seed 601 --iterations 40 --jobs 10
uv run python -m src.arena --bots "base=greedy:samples=200;planner" --content official --players 3 --games 5 --seed 701 --time-limit 2 --jobs 6
```

## Out of scope

- Changing code or weights between the matches of one run.
- PAX, games with 5 or 6 players, a comparison with a human.
