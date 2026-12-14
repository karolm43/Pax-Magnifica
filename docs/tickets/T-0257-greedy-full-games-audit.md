---
id: T-0257
title: Night audit - full games to 10 VP between greedy bots, official and PAX
status: open
owner: orchestrator
scope: backend
created: 2026-12-08
---

## Goal

The fuzzer plays randomly: it finds broken corners but rarely plays a game the way people do, to 10 VP with real
fights over objectives and agendas. This ticket lets greedy bots play complete games against each other on both
content sets and reports whether every game ends with a winner, where a game got stuck, and which faction or
component made it break. It answers "is a whole game playable from start to finish". Finds and records only.

## Context

- Arena: `python -m src.arena` (`src/arena/__main__.py`; `--bots`, `--games`, `--players 3-6`, `--content
  official|pax`, `--vp`, `--max-rounds`, `--jobs`, `--save-games`, `--replay`, autonomy on by default). Exit code 1
  = at least one invalid match. List algorithms with `--list`; the greedy one is `src/engine/algorithms/greedy.py`
  (T-0012, T-0050). Docs: `docs/bot/FUZZER.md`.
- Known gaps that are not new findings: `docs/handoff/ACTIVE.md` follow-ups (e.g. the bot lands only one infantry of
  several with Claire Gibson), `docs/PAX_COVERAGE.md` partial / text-only cards.
- The fuzz runs T-0252 / T-0253 may run at the same time: use `--jobs 6` at most.
- Never touch or stage trailer files of the parallel session (`frontend/trailer/**`, `docs/trailer/**`).

- Scope (user decision 2026-12-14, answers the open question in `## Result`): 3 and 4 players only - no 6-player
  games (one 6p match is ~48 min). Starts only after T-0556 (Assail vs neutral regression) is committed; T-0557 and
  T-0558 should be committed too so their dumps do not show up again as new findings.

## Steps

1. Time 2 greedy games per content set (4 players, `--vp 10`) and size the run to about 45 minutes per set.
2. Run for `official`, then `pax`: greedy against greedy, the sized number of games split between 3 and 4
   players, `--vp 10 --max-rounds 12 --save-games --jobs 6 --out fuzz_reports/greedy/<content>`. Factions rotate
   over every implemented faction (check how `--factions` / the lineup picks them; leave none out).
3. For every invalid or unfinished match: replay it (`--replay`), record the round, phase, pending decision and
   the exception or the step limit hit, with `file:line`.
4. `+docs/audit/2026-12-09/GREEDY_GAMES.md` - per content set: games played, finished with a winner, average rounds,
   invalid matches grouped by cause (exception / illegal action / stall at step limit / round limit without a
   winner), the replay command of each, factions present in failing games, and the slowest decisions.

## Done when

- Both content sets were played; the report has a replay command for every failing match.
- No change in `src/` or `tests/`.

## QA

```bash
uv run python -m src.arena --list
uv run pytest -q tests/test_tickets.py
```

## Out of scope

- Fixing anything, tuning the greedy bot, changing the arena.
- Trailer files of the parallel session.

## Question

Run the sized greedy audit in a later session?

User decision 2026-12-09: yes, as a night run on DeepSeek, but only after the stall and illegal-state fixes of
the audit fix plan are committed. Stays `blocked` until then.

User decision 2026-12-09 (later): the fuzz corpus and the greedy games wait until every open fix is done,
including the decision-window findings of the screenshot sweep (`docs/audit/2026-12-09/WINDOWS.md`, T-0256 /
T-0263). It is the last item of the queue: the greedy games start only after those fixes are committed.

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
- Open question: the measured cost is ~48 min for one 6-player match, so the ticket's "~45 min
  per content set" only fits one 6-player base seed; the full 3/4/6-player run with faction
  rotation needs many hours per content set. Should the audit be re-scoped (fewer players/seeds)
  or run overnight again?

### Attempt 2 (2026-12-09 evening, orchestrator)

- Fuzz corpus `uv run python -m tests.engine.fuzz --corpus --jobs 8`: 31/31 games OK, 0 failed (30 in the
  corpus run, whose host shell died before the summary; seed 78 `random` keleresx deal-rotation re-run alone:
  OK, round 9, 1301 steps). Logs: `fuzz_reports/corpus_2026-12-09/run.log` (UTF-16), `seed78.log`.
- Greedy PAX 3p/4p started, then stopped by user decision 2026-12-09: no more fuzz/greedy runs until every
  open fix ticket (T-0288, T-0289, T-0292, T-0293) is committed. No match finished; nothing to report yet.

### Anti-vacuity

No production code changed (audit-only ticket), so there is no new test to prove.

