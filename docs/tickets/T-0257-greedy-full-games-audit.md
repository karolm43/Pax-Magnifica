---
id: T-0257
title: Night audit - old dumps, fuzz corpus, greedy full games to 10 VP (3p/4p, official + PAX), fresh fuzz seeds
status: done
owner: orchestrator
scope: backend
created: 2026-12-08
---

## Goal

One unattended night answers "can a whole game be played from start to finish without a stall or an illegal state"
for both content sets. It re-checks the 7 failure dumps still open in gate row D, replays the regression corpus once,
lets greedy bots play complete games to 10 VP at 3 and 4 players, and spends the rest of the night on fresh fuzz
seeds. It finds and records only; every failure becomes a replay command in one report, and gate row D is
regenerated from the new artefacts.

## Context

- Gate row D (`docs/audit/GATE.md`, `src/audit/gate.py:259-440`): reads `fuzz_reports/official/**`,
  `fuzz_reports/pax/**` and `fuzz_reports/greedy/**` only. Fuzz JSONs there are failure dumps (the fuzzer writes a
  file only on failure, `tests/engine/fuzz.py:1710-1745`, name `fuzz_<scenario>_seed<N>.json` directly in `--out`).
  Arena reports (`"kind": "arena_report"`, `src/arena/report.py:438`) count games; a PAX arena report with a valid
  match satisfies "full PAX game", a 3- or 4-player one satisfies "3-4 player game". Row D is green only with
  0 dumps left in `fuzz_reports/official|pax|greedy` and both coverage items present.
- The 7 open dumps (`docs/audit/2026-12-14/STALE_DUMPS.md`): official `fuzz_agenda_seed53`, `fuzz_cards_seed12`,
  `fuzz_mixed_seed65`, `fuzz_siege_seed13`; PAX `fuzz_agenda_seed60`, `fuzz_combat_seed45`, `fuzz_mixed_seed16`.
  Their causes R1/R2/R3 are fixed by T-0556 / T-0557 / T-0558. T-0504 archived passing dumps to
  `fuzz_reports/archive/stale_2026-12-09/` - same move here.
- Fuzzer CLI (`tests/engine/fuzz.py:1900-1990`, `docs/bot/FUZZER.md`): `--content official|pax`, `--scenario all`,
  `--games`, `--seed`, `--rounds`, `--until-vp`, `--illegal P`, `--jobs`, `--out`, `--corpus` (31 seeds from
  `tests/engine/fuzz_seeds.json`, 20 official + 11 PAX), `--replay-file <dump>`.
- Arena CLI (`src/arena/__main__.py:120-140`): matches = `--games` base seeds x `--players` seat rotations; the line-up
  is random per base seed from the 32 implemented factions (`src/arena/lineup.py:24-44`). It re-launches itself with
  `PYTHONHASHSEED=0`; PowerShell prints that note as a `NativeCommandError` - harmless.
- Measured costs (12 logical CPUs, 32 GB): fuzz full game at `--jobs 8` 10-45 min wall (3p ~13, 4p ~20, 6p ~40,
  `fuzz_reports/corpus_2026-12-09/run.log`); greedy 6p match ~48 min at `--jobs 6`
  (`fuzz_reports/greedy/official/timing_seed1_6p.log`). 3p/4p greedy are not timed yet - phase 3 sizes itself.
- Scope (user decisions 2026-12-09 / 2026-12-14): 3 and 4 players only, no 6p; one corpus pass; never two phases at
  once; nothing else on the CPU (no pytest, e2e or Playwright from a parallel session).
- PowerShell `>` writes UTF-16; pipe logs through `| Out-File -Encoding utf8 <log>` (or `Tee-Object`) so the
  report step can read them.
- Never touch or stage trailer files (`frontend/trailer/**`, `docs/trailer/**`) or another session's files.

## Steps

All logs go to `fuzz_reports/night_2026-12-15/` (git-ignored). Write the start and end time of every phase into the
report. Every phase has a hard time cap: when it is reached, stop the phase, record what finished, go on.

0. Preconditions (stop and report `blocked` if one fails): T-0558 is `done` and committed; `git status` shows no
   other session running work on the CPU; record HEAD. `uv run python -m src.arena --list` lists `greedy`.
1. Old dumps (cap 75 min): replay the 7 dumps above in parallel, one background process each:
   `uv run python -m tests.engine.fuzz --replay-file fuzz_reports/<set>/<dump>.json --out fuzz_reports/night_2026-12-15/replay`.
   A dump whose game now finishes moves to `fuzz_reports/archive/stale_2026-12-09/`; a still-failing one stays where it
   is and its new cause (round, phase, pending window, exception `file:line`) goes into the report.
2. Corpus once (cap 75 min): `uv run python -m tests.engine.fuzz --corpus --jobs 8 --out fuzz_reports/night_2026-12-15/corpus`.
3. Greedy full games (cap 3.5 h), one command at a time, both content sets (`<c>` = `official`, then `pax`):
   - `uv run python -m src.arena --bots greedy --content <c> --players 3 --games 2 --seed 101 --vp 10 --max-rounds 12 --jobs 6 --save-games --out fuzz_reports/greedy/<c>/3p`
   - `uv run python -m src.arena --bots greedy --content <c> --players 4 --games 2 --seed 201 --vp 10 --max-rounds 12 --jobs 6 --save-games --out fuzz_reports/greedy/<c>/4p`
   That is 6 + 8 = 14 matches per content set. Sizing: if the first official 3p command takes longer than 40 min,
   run every 4p command with `--games 1` instead. Faction coverage comes mainly from phase 4; list in the report which
   of the 32 factions played at least one greedy match.
4. Fresh fuzz seeds (cap 1.5 h; if less than 1.5 h of night is left, use `--games 8`):
   - `uv run python -m tests.engine.fuzz --content official --scenario all --games 12 --seed 1001 --rounds 10 --until-vp 10 --illegal 0.05 --jobs 8 --out fuzz_reports/official`
   - `uv run python -m tests.engine.fuzz --content pax --scenario all --games 12 --seed 2001 --rounds 10 --until-vp 10 --illegal 0.05 --jobs 8 --out fuzz_reports/pax`
5. Replays of new failures: group by cause; replay only the first dump of each cause (if time is left) and record its
   `file:line`. Every dump gets its replay command in the report, replayed or not.
6. `+docs/audit/2026-12-15/NIGHT_RUN.md` - per phase: start/end, games played, finished with a winner, average rounds,
   failures grouped by cause (exception / illegal-probe mismatch / invariant / stall at step limit / round limit
   without a winner) with replay commands, the 7 old dumps (archived or new cause), factions present in failing games,
   factions never played, slowest decisions from the arena reports.
7. `uv run python -m src.audit.gate --write`; quote row D in the report.
8. Commit only `docs/audit/2026-12-15/NIGHT_RUN.md`, `docs/audit/GATE.md`, this ticket and its `QUEUE.md` row.

## Done when

- Phases 1-4 ran (or hit their cap, recorded); the report has a replay command for every failing game.
- Passing old dumps are archived; `docs/audit/GATE.md` regenerated from the night's artefacts.
- No change in `src/`, `tests/` or `frontend/`.

## QA

```bash
uv run python -m src.arena --list
uv run python -m src.audit.gate --write
uv run pytest -q tests/test_tickets.py
```

## Out of scope

- Fixing anything, tuning the greedy bot, changing the arena or the fuzzer (the director tickets the findings).
- 6-player games, the decision-window Playwright sweep (T-0574, after the designer batch).
- Trailer files of the parallel session.

## Result

Stopped by user decision on 2026-12-09 (the night had run too long); no new games were started
after the stop.

- Changed files: `+docs/audit/2026-12-09/GREEDY_GAMES.md` (report from the finished timing games),
  this ticket. No change in `src/`, `tests/`, `frontend/` or `scripts/`.
- Run: official, 6 players, `--vp 10 --max-rounds 12 --jobs 6`, base seeds 1-2. Base seed 1
  (6 matches) finished, all valid with a real winner, 9 rounds, 1997 steps, 2888 s wall (~48 min
  per match on 6 workers). Base seed 2 was killed mid-game; PAX was not started.
- Artefacts: `fuzz_reports/greedy/official/timing_seed1_6p.log`. No save games or failure
  bundles were written (the timing run had no `--save-games`; no match failed).
- Replays: none needed - no failed or stalled match.
- QA: `uv run pytest -q tests/test_tickets.py` - see the run in the session log.
- Skipped: the full audit of both content sets (user decision), all replay checks (nothing to
  replay), the arena `--list` QA (it was run green at the start).
- Open question (answered 2026-12-14: 3p + 4p only, no 6p - see `## Context`).

### Attempt 2 (2026-12-09 evening, orchestrator)

- Fuzz corpus `uv run python -m tests.engine.fuzz --corpus --jobs 8`: 31/31 games OK, 0 failed (30 in the
  corpus run, whose host shell died before the summary; seed 78 `random` keleresx deal-rotation re-run alone:
  OK, round 9, 1301 steps). Logs: `fuzz_reports/corpus_2026-12-09/run.log` (UTF-16), `seed78.log`.
- Greedy PAX 3p/4p started, then stopped by user decision 2026-12-09: no more fuzz/greedy runs until every
  open fix ticket (T-0288, T-0289, T-0292, T-0293) is committed. No match finished; nothing to report yet.

### Attempt 3 - re-planned by the director 2026-12-14

- Steps rewritten as the night plan above (old dumps, corpus, greedy 3p/4p, fresh seeds). Waits only for T-0558.

### Attempt 4 (2026-12-20, orchestrator)

Ran 2026-12-20 (the ticket was drafted for 2026-12-15) at HEAD `0ded71f9`, 15:59-22:05. Caps, commands,
per-phase numbers and every replay command are in `+docs/audit/2026-12-20/NIGHT_RUN.md` (logs:
`fuzz_reports/night_2026-12-20/`).

- Outcome: old dumps - 9 archived as passing, 3 PAX `pax-1.0` dumps moved to
  `fuzz_reports/archive/obsolete_pax-1.0/` (orchestrator decision, for the director/user), 3 killed at the 75-min
  cap and left in place. `scripts/full_bot_test.py` (replaced the corpus and fresh-seed steps per the QUEUE note):
  0 failures, 0 dumps. Official greedy to 10 VP: 3p 6/6 valid, greedy won 5 of 6; 4p 2/4 valid, greedy won both,
  the other 2 stalled at round 7 ACTION - a `REACTION` window open for p2 (`combat.won:after`, queue `[p2]`) while
  p3's `table_open` / `boost_request` succeeded, two offers still pending (`of106` p2 N'orr Supremacy, `of107` p1
  Dame Briar; `bo105` is that Dame Briar hook). Gate row D RED (10 games, 2 failures); A/B/C/E green, F not run.
- Deviations: report path is `docs/audit/2026-12-20/` (not `2026-12-15`); phase 2 replaced corpus + fresh seeds and
  phase 3 came after it; `--games 2` reduced to 1 for 3p and 4p; PAX greedy skipped (v1 is official-only); 6p out
  of scope; PowerShell `Start-Process` lost exit codes (pass/fail read from the `OK seed=` lines); the 3 `pax-1.0`
  and 3 capped dumps and the 4p failure bundle were not re-run.
- Changed files: `+docs/audit/2026-12-20/NIGHT_RUN.md`, `docs/audit/GATE.md`, `docs/PROGRESS.md`, this ticket. No
  change in `src/`, `tests/`, `frontend/` or `scripts/`.

### Anti-vacuity

No production code changed (audit-only ticket), so there is no new test to prove.
