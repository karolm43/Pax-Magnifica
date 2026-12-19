---
id: T-0726
title: Quick check - does the greedy bot use PAX components, and do its weights see them
status: in-progress
owner: builder
scope: backend
created: 2026-12-19
---

## Goal

Before the night audit (T-0257) spends hours on greedy PAX games, we know in one short report whether a greedy
bot in a PAX game actually plays the PAX-only parts (plots, Absol laws and ministers, PAX relics, breakthroughs,
expeditions / Thunder's Edge, PAX action cards, PAX promissory notes) or only plays the base game around them,
and which of those parts its position evaluation cannot see at all. Read-only: no code or weight changes; the
director tickets the fixes from the report.

## Context

- User request 2026-12-19 (orchestrator session, Polish): "dodalbym ticket zeby sprawdzic szybko czy greedy umie
  korzystac z pax i ma wagi".
- Greedy picks from the same `legal_actions` as the fuzzer (`src/engine/algorithms/greedy.py:47`, lookahead
  `:116-150`), so legality/reach is shared; what is not known is whether its evaluation ever prefers a PAX move.
- Evaluation terms: `src/engine/evaluate.py` `TERM_NAMES` = victory_points, objective_progress, planets, fleet,
  ground_forces, technologies, command_tokens, trade_goods, commodities, action_cards, relics, relic_fragments.
  Weights: `assets/config/engine_config.json` `algorithm_params.greedy` (lines 31-47). No term is PAX-specific;
  a missing weight counts as 0 (`evaluate.py:10`).
- No greedy PAX game to 10 VP has ever completed (T-0257 Result: the 2026-12-09 attempt was stopped by the user;
  `fuzz_reports/greedy/pax/run_3p.log` holds only the PYTHONHASHSEED notice). `tests/engine/test_greedy.py` has
  no PAX case; `tests/engine/test_arena.py:308` runs a 1-round, 8-step PAX match only.
- Arena CLI: `uv run python -m src.arena --bots greedy --content pax --players 3 --games N --seed S --vp 10
  --max-rounds R --jobs J --save-games --out DIR` (`src/arena/__main__.py:121-153`). The arena report does not
  list action kinds; count them from the saved games (history / activity).
- CPU: T-0721 (window sweep run 3) is using the machine. Step 1 is code reading only and may run any time.
  Step 2 runs only when the orchestrator says the CPU is free (no fuzz, pytest -n or e2e run at the same time).
- Director correction 2026-12-19 (after Step 1): arena seats are autonomous by default
  (`src/arena/config.py:61-62`, `src/arena/match.py:369-370`), and `legal.py:146` offers reaction cards and notes
  to an autonomous seat without `reactions=True`. The Step 1 claim "arena greedy never gets reactions" is true
  only under `--no-autonomy`. Fix that row text and the summary in Step 3.
- Director 2026-12-19: Step 2 runs AFTER T-0727 (explore mode) and T-0728 (evaluation) are committed, with two
  contestant settings on the same seed: plain `greedy` and `explorer=greedy:explore=0.3`. The verdicts compare
  the two.

## Steps

1. Static map (no runs). For each PAX-only component family in the enabled PAX content, write one row: which
   engine action kind(s) play it (`src/engine/legal*.py`, `actions*.py`), whether it is in
   `FUZZ_NOT_YET_COVERED` (`tests/engine/fuzz.py:127`), and which evaluation term (if any) changes when it
   resolves. Mark "invisible" when the effect changes nothing any term measures (e.g. a law, a plot, a minister,
   a breakthrough), so greedy only takes it by tie-break or the continuation random pick.
2. Short runs, only when the CPU is free: greedy PAX 3p, `--games 2 --seed 301 --max-rounds 5 --jobs 4
   --save-games --out fuzz_reports/greedy/pax_check` (cap 40 min; record the wall time). From the saves, count
   per action kind how often greedy chose it and how often it was legal but not chosen, for the PAX-only kinds
   from Step 1. Note stalls, errors or 422s.
3. Write `+docs/audit/2026-12-19/GREEDY_PAX.md`: the Step 1 table, the Step 2 counts, a verdict per family
   (used / legal but never chosen / never legal in the sample / invisible to evaluation), and a short list of
   candidate fixes (missing terms or weights), each marked `⚠️ ASSUMPTION` since weights are design values.

## Done when

- `GREEDY_PAX.md` exists with a row for every PAX-only component family and a verdict per row, each backed by a
  file:line or a count from the saves.
- Step 2 counts come from the saved games, not estimated; the run's wall time and HEAD are recorded.
- No file under `src/`, `assets/` or `tests/` is modified.

## QA

```bash
uv run pytest -q tests/test_tickets.py
git status --short
```

## Out of scope

- Changing weights, terms, the greedy algorithm, the arena or the fuzzer (the director tickets them).
- 10 VP full games and 4p runs (T-0257 does those).
- Running Step 2 while T-0721 or any other fuzz / pytest -n / e2e run uses the CPU.

## Result

### Attempt 1 - Step 1 done, Step 2 pending CPU

- Wrote `+docs/audit/2026-12-19/GREEDY_PAX.md` with the Step 1 static map of 15 enabled-PAX component families (plots, Absol laws, Absol ministers, PAX relics, breakthroughs, expeditions/Thunder's Edge, PAX action cards, PAX promissory notes, Absol Political Secret, PAX exploration cards, PAX technologies, PAX units/mechs, PAX leaders, PAX public/secret objectives, PAX map tiles), each row backed by file:line, with `FUZZ_NOT_YET_COVERED` and evaluation-term/invisible columns.
- 6 of 15 families are invisible to evaluation (Absol laws, Absol ministers, plots, breakthroughs, leader state, Absol Political Secret); promissory notes and expeditions are mixed.
- Step 2 arena run not started (CPU busy with T-0721); the placeholder section "Step 2 runs: pending (CPU busy with T-0721)" is in the audit file. QA: `uv run pytest -q tests/test_tickets.py` and `git status --short`.
