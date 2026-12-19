---
id: T-0726
title: Quick check - does the greedy bot use PAX components, and do its weights see them
status: done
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
   candidate fixes (missing terms or weights), each marked `âš ď¸Ź ASSUMPTION` since weights are design values.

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

### Attempt 2 - Step 2 saved-game counts and Step 3 verdicts

- HEAD `8e020d4c`. Command: `uv run python -m src.arena --bots greedy --content pax --players 3
  --games 2 --seed 301 --max-rounds 5 --jobs 4 --save-games --out fuzz_reports/greedy/pax_check`
  (default greedy config, explore/novelty 0). Wall: **2069.4 s (34 min 29 s)**, exit 0 (cap 40
  min). 6 matches (2 seeds x 3 rotations) all `ok`/valid, 0 invalid, 0 victory (all at the round
  cap: 6 rounds; 455 steps seed 301, 528 seed 302), 2949 decisions, errors/fallbacks/rejected 0,
  no stalls/step-limit; avg VP 2.50; report `fuzz_reports/greedy/pax_check/arena_2g3p_seed301_20261219-174807.json`
  and 6 saves under `fuzz_reports/greedy/pax_check/games/`.
- Counts come from the saves (replayed legal lists; 2949 chosen decisions = report's 2949, 0
  anomalies). Used PAX in-place variants: public objectives (`lead` 9, `sway_council` 6,
  `galvanize` 9, `develop` 3, `diversify` 3; 30 PAX of 33 `status_score`), technologies (`dxa`,
  `pi`, `sar`, `gls`, `ps`, `st`), exploration cards `aw4` and `frln2`, leader `xxchaagent`, map
  tiles (7/8 PAX tiles on the map; PAX planets owned and explored). Never legal in the sample:
  plots (Firmament not seated), Absol laws/ministers (no agenda phase: `custodians_removed` False,
  Mecatol never controlled), PAX relics (no relic gained; fragments never a same-type triple), PAX
  breakthroughs (xxcha never unlocked), PAX action cards (0 of 798 legal candidates; 4 PAX
  variants held in hands), PAX promissory notes (`promissory_play` 0 legal), Absol Political
  Secret, PAX units/mechs (no PAX unit entry in play), `thunders_edge_place`/`fracture_ingress`
  (0 legal). `expedition_perform` legal in 438 decisions, chosen 3 (only slice `secret`).
- Also fixed the director correction in `docs/audit/2026-12-19/GREEDY_PAX.md` (arena seats
  autonomous by default, `legal.py:146`; row 7/9 text and Step 1 summary) and filled the Step 2
  runs section + Step 3 verdicts and candidate fixes (all marked `âš ď¸Ź ASSUMPTION`).
- Skipped: the second contestant `explorer=greedy:explore=0.3` from the Context director note.
  The orchestrator brief named the plain greedy command only and the run used 34.5 min of the
  40-min cap; open question whether the orchestrator wants that comparison run.
  **Resolved (user decision 2026-12-19, director):** close without the second run; the explore
  comparison is covered later by T-0257's `explorer=greedy:explore=0.3` contestant.
- Changed files: `docs/audit/2026-12-19/GREEDY_PAX.md`, `docs/tickets/T-0726-greedy-pax-quick-check.md`
  (helpers and saves under git-ignored `fuzz_reports/greedy/`). No file under `src/`, `assets/` or
  `tests/` was modified.
- Bugs/loops for the director: none found in the run (0 stalls, 0 rejected candidates, 0 invalid
  matches); observations only - no agenda phase in 5-round games, `expedition_perform` barely
  chosen, `secret` slice value invisible to evaluation.
- QA: `uv run pytest -q tests/test_tickets.py` - 6 passed in 0.41s (run after this ticket edit);
  `git status --short` - only our two owned tracked files changed (`GREEDY_PAX.md`, this ticket);
  unrelated modified/untracked files in the shared tree belong to other sessions (`.opencode/`,
  `frontend/`, `docs/`, `src/api/routers/{invasion,space_cannon}.py`, `tests/rulings_general/...`).
- Anti-vacuity: docs/audit-only change; no production code or test behaviour changed.

### Attempt 3 - rework: shipped weights and exhausted-planet visibility in GREEDY_PAX.md

- Fixed `docs/audit/2026-12-19/GREEDY_PAX.md` only (plus this ticket); no `src/`, `assets/` or `tests/`
  file touched, no game run.
- SHOULD_FIX 1: refreshed Step 1 to the shipped `algorithm_params.greedy` weights
  (`assets/config/engine_config.json:33-45`): 13 terms including `exhausted_planets` -1, `relics` 8,
  `relic_fragments` 1; row 4 now says forge net weight 8 - 3 = +5 (matches Step 3 row 4). Updated the
  shifted `src/engine/evaluate.py` line ranges in the Step 1 table/legend and header.
- SHOULD_FIX 2: re-derived visibility for planet-exhausting paths using `exhausted_planets`
  (`src/engine/evaluate.py:78-96`): Absol laws and Absol ministers are now "partly visible" (agenda
  votes move `exhausted_planets`, law/minister/token state still invisible), Absol Political Secret is
  "partly visible" (vote exhaustion moves it; note/VP state invisible), expeditions payment moves
  `trade_goods`/`action_cards`/`exhausted_planets` while the breakthrough/ingress claim stays
  invisible, and unit-building notes the exhausted-planet discount. Rewrote the Step 1 summary (3
  purely invisible: plots, breakthroughs, leader state; 3 partly visible via exhaustion; 2 mixed), the
  Step 3 visibility column rows 2/3/6/9, and the "no term reads it" / "12 terms" text in candidate
  fixes. Count-based verdicts unchanged.
- NITs: header now records Step 2 HEAD `8e020d4c` and states Step 2 ran the arena (no code/weight/rules
  change); named backing outputs `fuzz_reports/greedy/pax_check_run.log`,
  `fuzz_reports/greedy/pax_check_counts.json` and `fuzz_reports/greedy/final_stats.json` in the Step 2
  Output bullet.
- QA: `uv run pytest -q tests/test_tickets.py` - 6 passed; `git status --short` - only reworked
  `GREEDY_PAX.md` and this ticket among owned files (other modified/untracked files belong to other
  sessions).
- Anti-vacuity: documentation-only change; no production code or test behaviour changed.
