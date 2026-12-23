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
- Gate of phase 1 in `docs/plans/bot-architecture.md`, section `## Order and gates`. The report gives each bot its win share with a 95 %
  interval and the equal share beside it (`src/arena/report.py`, `ci_low`, `fair_share`).
- Two bots at three seats make 6 matches per base seed. On 2026-12-20 six such matches took 37 minutes on 6 workers with up to 12 rounds, so
  run 1 is a matter of about 4 to 6 hours: one night, only after a yes from the user for that night.
- The arena uses the whole CPU: no other test, e2e or arena run beside it, and no game of the user.

## Steps

1. Ask the user for the night. Check that no game of the user is running.
2. Run 1, equal and reproducible work: the first arena command of `## QA`.
3. Run 2, equal thinking time as in a live game: the second command, on another evening if needed.
4. Read failures and refused moves before the win shares. A match that stalled or crashed is a bug for the director, not a lost game.
5. Write the result into `docs/bot/PLAN.md` (table of arena results) and into `## Result` here: win share with interval, victory points,
   average and slowest decision, share of followed plans, how many matches counted.

## Done when

- Verdict for each run, in these words: **stronger** (lower end of the interval above the equal share), **weaker** (upper end below it) or
  **undecided**. Undecided is not a pass; the ticket says how many more matches would be needed.
- `planner` stays out of live games in any case; with "stronger" in both runs the director asks the user about it.

## QA

```bash
uv run python -m src.arena --bots "greedy;planner" --content official --players 3 --games 10 --seed 601 --iterations 200 --jobs 10
uv run python -m src.arena --bots "greedy;planner" --content official --players 3 --games 5 --seed 701 --time-limit 2 --jobs 6
```

## Out of scope

- Changing code or weights between the matches of one run.
- PAX, games with 5 or 6 players, a comparison with a human.
