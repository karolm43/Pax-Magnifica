---
id: T-0727
title: Greedy explore mode - the arena bot plays every kind of move so games test the whole app
status: open
owner: builder
scope: backend
created: 2026-12-19
---

## Goal

A greedy bot in an arena game can be told to "explore": now and then it plays a legal move of a random kind
(a law spend, a breakthrough, a leader, a relic, a promissory note, an agenda vote ...) instead of its best-scored
move. Bot games then reach the PAX components that the evaluation cannot see, so the night audit finds stalls,
crashes and 422s in them. Live games against people keep today's greedy: explore is off by default.

## Context

- User decision 2026-12-19 (director session, Polish): "szczerze to mi zależy żeby ten bot testował aplikacje czy
  się nie zawiesza nie robi błędów itd to do tego dostosujemy żeby grał wszystko nie musi to być zbalansowane".
  The bot is a tester first. Its play does not need to be balanced, but it must reach every component. This
  overrides the freeze rule in `QUEUE.md` for this ticket and T-0728.
- Why: `docs/audit/2026-12-19/GREEDY_PAX.md` (T-0726 Step 1). Six PAX families (Absol laws, ministers, plots,
  breakthroughs, leader state, Absol Political Secret) change no evaluation term, so greedy plays them only by
  tie order or the continuation's random pick. Correction to that report: arena seats are autonomous by default
  (`src/arena/config.py:61-62`, `src/arena/match.py:369-370`), so reaction cards and notes ARE offered to arena
  greedy (`src/engine/legal.py:104`, `:141-151`). Only `--no-autonomy` drops them.
- Greedy: `src/engine/algorithms/greedy.py:60-113` (settings merge `:63-66`, scoring loop `:82-102`),
  `_order` `:199-204` (best mean first, ties in generator order, then untried, then rejected),
  `_continuation_pick` `:163-172` (the existing seeded-random pick, and the `_ENDING` / `_SKIP_STEP` sets
  `:53-57`). The RNG is `context.rng` (seeded; no unseeded `random` in `engine/`, `src/engine/CLAUDE.md`).
- Parameters live only in `assets/config/engine_config.json` `bot.algorithm_params.greedy` (`:31-47`). The
  arena overrides single keys per contestant with `label=greedy:key=value` (`src/arena/config.py:3`, parsed
  into `params` and passed as `request.params`, merged at `greedy.py:63-66`).
- Bot design rules: `docs/rules/R65.md` §65.8 (`:82-92`). Every heuristic is a design `⚠️ ASSUMPTION`
  documented there.
- Tests: `tests/engine/test_greedy.py`.

## Steps

1. `src/engine/algorithms/greedy.py` - new setting `explore` (probability 0..1, default 0 when absent). After
   the candidates are scored, with probability `explore` (one `context.rng` draw per decision) move ONE
   candidate to the front of the order:
   - pool = accepted candidates (not rejected, not untried) whose kind is not in `_ENDING`, falling back to all
     accepted candidates when that leaves nothing;
   - pick a kind uniformly among the distinct kinds in the pool, then one candidate of that kind uniformly.
     Choose by kind first so kinds with many variants (`tactical_move`) do not crowd out rare ones;
   - the rest of the order stays as `_order` builds it.
   With `explore` 0 or absent the result must be identical to today (same RNG draws, so no extra draw when
   explore is 0). Update the module docstring with one short paragraph.
2. `assets/config/engine_config.json` - add `"explore": 0.0` to `algorithm_params.greedy` and mention it in
   its `_comment`: 0 for live games, the arena sets it per contestant.
3. `docs/rules/R65.md` §65.8 - one bullet: `⚠️ ASSUMPTION` greedy explore mode (user decision 2026-12-19,
   the bot as app tester): what it does, default 0, arena usage
   `--bots "explorer=greedy:explore=0.3"` (or the grammar the arena really accepts, checked in
   `src/arena/config.py`).
4. `tests/engine/test_greedy.py` - cases:
   - `explore` absent and `explore=0.0` give the same order as before on an existing fixture (regression);
   - `explore=1.0`: order[0] is an accepted, non-ending candidate, and over several seeds more than one kind
     comes first when the position offers several kinds;
   - a candidate the rules reject is never moved to the front.
5. Smoke run (CPU must be free: not with T-0721, T-0257 or another pytest -n / e2e run):
   `uv run python -m src.arena --bots "explorer=greedy:explore=0.3" --content pax --players 3 --games 1
   --seed 301 --max-rounds 2 --jobs 1 --out fuzz_reports/greedy/explore_smoke`. Record wall time, stalls,
   errors and 422s in `## Result`. If a kind loops (a free move chosen again and again until the step limit),
   do not hide it. Report it and the director decides: either an exclusion set in greedy or a bug ticket in
   `core/`.

## Done when

- `explore` absent or 0: greedy orders are unchanged (test).
- `explore` > 0: a seeded share of decisions plays a random kind first, never a rejected candidate (tests).
- The value lives only in `engine_config.json` and is documented in R65 §65.8 as an assumption.
- The smoke arena run's outcome (completed / stalled / errors) is in `## Result`.

## QA

```bash
uv run pytest -q tests/engine/test_greedy.py
uv run ruff check src/engine/algorithms/greedy.py tests/engine/test_greedy.py
uv run mypy src/engine/algorithms/greedy.py tests/engine/test_greedy.py
uv run pytest -q tests/test_tickets.py
```

## Out of scope

- Evaluation terms and weights (T-0728).
- Fixing bugs the smoke run finds. Report them; the director tickets them.
- Live-game defaults (`explore` stays 0 there), the fuzzer, new algorithms.
