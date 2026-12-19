---
id: T-0727
title: Greedy explore mode - the arena bot plays every kind of move so games test the whole app
status: done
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

## Result

Changed files:
- `src/engine/algorithms/greedy.py` - `explore` setting (default 0 when absent); after scoring,
  when `explore > 0`, one `context.rng.random()` draw decides whether to call `_explore_first`,
  which picks a kind uniformly among the distinct kinds of the accepted non-ending pool (fallback:
  all accepted) and one candidate of that kind uniformly, then moves it to the front. With `explore`
  0 or absent nothing is drawn and the order is unchanged. Module docstring gains point 7.
- `assets/config/engine_config.json` - `algorithm_params.greedy.explore = 0.0` and its `_comment`
  mention (0 for live games, arena sets it per contestant).
- `docs/rules/R65.md` §65.8 - `⚠️ ASSUMPTION` bullet for explore mode; arena example
  `--bots "explorer=greedy:explore=0.3"` matches `src/engine/contestants.py` (`label=name:key=value`).
- `tests/engine/test_greedy.py` - regression test (absent and `explore=0.0`: same order as before,
  same RNG calls/state), `explore=1.0` test (order[0] accepted non-ending, only it moved, more than
  one kind first across seeds), rejected-candidate test (core rejects p2's activation; never first).

QA commands run:
- `uv run pytest -q tests/engine/test_greedy.py` - 23 passed in 135.49s (after final edit).
- `uv run ruff check src/engine/algorithms/greedy.py tests/engine/test_greedy.py` - No issues found.
- `uv run mypy src/engine/algorithms/greedy.py tests/engine/test_greedy.py` - No issues found.
- `uv run pytest -q tests/test_tickets.py` - 6 passed in 0.92s.

Skipped checks:
- Step 5 smoke arena run - pending (CPU busy with a fuzz run; the orchestrator runs Step 5).

### Anti-vacuity

Temporarily disabled the front-move in `greedy.py` (commented out the `if explore > 0.0 ...`
block), ran `uv run pytest -q tests/engine/test_greedy.py -k "explore_one or rejected"`:
- `test_explore_one_moves_a_non_ending_candidate_first_across_kinds` failed at
  `tests/engine/test_greedy.py:400`: `assert len(first_kinds) > 1` -> `assert 1 > 1`
  (`len({'tactical_activate'})`).
- `test_explore_never_moves_a_rejected_candidate_to_the_front` failed at
  `tests/engine/test_greedy.py:428`: `assert result.order[0] == 1` -> `assert 0 == 1`.
Restored the block; the same test file then passed 23/23 (green run above).

Open questions:
- Step 5 pending (CPU).

### Attempt 2 (reviewer changes)

Fixed:
1. `tests/engine/test_greedy.py` - the "zero extra draws" assertion is now absolute: the
   determinize/scoring path for the seed-7 fixture makes 385 `rng.random()` calls and the test asserts
   `rng_absent.calls == 385` and `rng_zero.calls == 385` (plus equal final RNG state). Deleting the
   `explore > 0.0` guard adds one draw (386) and fails.
2. `docs/rules/R65.md` §65.8 - the explore bullet now names the fallback to all accepted candidates
   when none is non-ending.
3. `src/engine/algorithms/greedy.py` - `explore` is clamped to `[0, 1]` after reading the setting;
   at 0 or absent no draw happens.
4. `tests/engine/test_greedy.py` - new `test_explore_falls_back_to_all_accepted_when_every_candidate_is_ending`
   (three `TurnPass` candidates; explore=1.0 moves a candidate even though all are ending).
5. Operational note: a running server must be restarted to pick up an edited `explore` in
   `assets/config/engine_config.json` (config is read at startup); arena worker processes read it fresh.

Anti-vacuity (guard removal):
- With the `explore > 0.0 and` guard IN place, restored code: `rng.random()` calls = **385** (seed 7
  fixture), and the full explore regression test passes.
- Temporarily changed line 115 to `if context.rng.random() < explore:` (guard removed):
  `uv run pytest -q tests/engine/test_greedy.py -k "absent_and_zero"` failed at
  `tests/engine/test_greedy.py:381`: `assert 386 == 385` (calls = 386, one extra draw for explore=0).
- Restored `if explore > 0.0 and context.rng.random() < explore:`; no ANTI-VACUITY comment remains in
  `src/engine/algorithms/greedy.py`.

Attempt 2 QA (after final edit):
- `uv run pytest -q tests/engine/test_greedy.py` - 24 passed in 137.40s.
- `uv run ruff check src/engine/algorithms/greedy.py tests/engine/test_greedy.py` - No issues found.
- `uv run mypy src/engine/algorithms/greedy.py tests/engine/test_greedy.py` - No issues found.
- `uv run pytest -q tests/test_tickets.py` - 6 passed (re-run after this ticket edit).
- Step 5 pending (CPU).

### Step 5 smoke

- HEAD: `be6b1afc` (T-0727 Steps 1-4 committed in `90eac0fb`; T-0728 and T-0732 are in HEAD too).
- Command: `uv run python -m src.arena --bots "explorer=greedy:explore=0.3" --content pax
  --players 3 --games 1 --seed 301 --max-rounds 2 --jobs 1 --out fuzz_reports/greedy/explore_smoke`
  (grammar `label=name:key=value` matches `src/engine/contestants.py`; 3 matches = 1 base seed x
  1 line-up x 3 seat rotations).
- Wall time: **1374.2 s** (~22.9 min), exit 0.
- Completed: 3/3 matches `ok`, `valid`: 3, `invalid`: 0; all ended at the round cap (`reason:
  max_rounds`, 3 rounds, 212 steps each vs step limit 5000). Stalls: none; step-limit hits: none.
- Errors: 0; fallbacks: 0; rejected composed/generated: 0 (no 422s). Decisions: 636 (avg 1966.2 ms,
  p95 13528.5 ms, max 40555.0 ms).
- Content: pax-1.1; factions cabal / crimson / mahact; explorer avg VP 0.67, wins 3.0 (33.3%).
- Report: `fuzz_reports/greedy/explore_smoke/arena_1g3p_seed301_20261219-151217.json`.
- Action kinds the explorer played: **not available** - the arena report carries per-match totals
  only (no move log) and the run used the default `save_games=false`, so no saved game was emitted.
- Kinds that loop: none detected (no stall, every match 212 steps), but per-kind repetition cannot be
  audited without a move log / saved game; no code or bug fix attempted.
