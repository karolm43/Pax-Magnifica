---
id: T-0737
title: One command runs the full bot test - every mechanism, hard time caps, deduplicated findings
status: open
owner: builder
scope: backend
created: 2026-12-19
---

## Goal

One command runs the whole app check in phases with hard wall-clock caps and writes one summary of distinct
findings: greedy games that make mid/late-game saves, the fuzzer starting from those saves with mixed seats and
every oracle, a short illegal-move fuzz, the API double-submit and schema fuzz, and (optionally) the UI monkey.
Phases can be resumed or picked individually, so a crash or an interruption never forces a full rerun.

## Context

- User decision 2026-12-19: thorough check, no pointless long passes; real runs take longer than the director's
  estimates, so every phase has a cap and the run stops early when nothing new is found (T-0733).
- Building blocks: arena `--save-games` (`src/arena/__main__.py`), fuzz `--seats` (T-0729), `--from-saves`
  (T-0730), `--roundtrip-every`/`--reload-every` (T-0731), `--seen-file`/`--stop-when-stale` (T-0733),
  `--illegal`, `--components`, `--dump-windows` (`tests/engine/fuzz.py:1922-1993`);
  `tests/test_api_double_submit.py` (T-0734); `scripts/api_schema_fuzz.py` (T-0735);
  `frontend/e2e/audit/monkey.playtest.ts` (T-0736).
- Existing night plan for comparison: `docs/tickets/T-0257-greedy-full-games-audit.md` (phases 1-7).
- Failure outputs: fuzz bundles (`fuzz.py:1710-1760`), arena `failures/match_<name>.json`
  (`src/arena/match.py:591-608`). Dedupe key = failure kind + exception type + the innermost `src/` frame
  (file:function) + the decision window key when present.

## Steps

1. `+scripts/full_bot_test.py` - phases, each a subprocess with its own cap (`--cap-<phase> MIN`) and output dir
   under `fuzz_reports/full/<stamp>/<phase>/`:
   1. `saves` - arena, mixed contestants (`greedy`, `greedy:explore=0.3,novelty=1`), official + pax, 3p and 4p,
      `--save-games`, short `--max-rounds`.
   2. `deep` - fuzz `--from-saves` (phase 1 output) `--from-round 3`, `--seats` mixed greedy/random/catalog,
      `--roundtrip-every 5 --reload-every 25 --illegal 0.05 --components --dump-windows --seen-file
      --stop-when-stale 3 --jobs N`.
   3. `fresh` - fuzz from round 1, `--scenario all`, catalog + random seats, `--illegal 0.1`, short rounds.
   4. `api` - `pytest -q tests/test_api_double_submit.py` and `scripts/api_schema_fuzz.py --minutes M`.
   5. `ui` (off unless `--ui`) - the monkey spec.
   `--phases a,b`, `--resume` (skip phases with a finished marker), `--jobs`, `--minutes-total` (phases share
   what is left). A phase killed by its cap is "capped", not "failed".
2. `scripts/full_bot_test.py` - `SUMMARY.md` in the run dir: per phase status, wall time, games, steps, new
   `seen` entries; a table of DISTINCT findings (dedupe key above, count, first reproducer command:
   `--replay-file ...`), components never used.
3. `+tests/test_full_bot_test.py` - unit tests of the pure parts only: phase selection/resume markers, cap
   accounting, dedupe key from sample bundles, summary rendering.

## Done when

- `uv run python scripts/full_bot_test.py --phases fresh,api --minutes-total 10` produces `SUMMARY.md`.
- Unit tests pass; anti-vacuity recorded.

## QA

```bash
uv run pytest -q tests/test_full_bot_test.py
uv run ruff check scripts/full_bot_test.py tests/test_full_bot_test.py
uv run mypy scripts/full_bot_test.py tests/test_full_bot_test.py
uv run python scripts/full_bot_test.py --phases fresh,api --minutes-total 10
uv run pytest -q tests/test_tickets.py
```

## Out of scope

- The real long run (T-0257 is re-planned to use this command). Fixing findings.
