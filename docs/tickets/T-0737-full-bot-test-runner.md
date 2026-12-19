---
id: T-0737
title: One command runs the full bot test - every mechanism, hard time caps, deduplicated findings
status: done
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

## Result

Changed files:

- `+scripts/full_bot_test.py` - sequential capped phase runner (`saves`, `deep`, `fresh`, `api`, `ui` behind
  `--ui`), `--phases`, `--resume` (latest run dir; skips only phases with `finished.json`), `--jobs`,
  `--minutes-total` shared budget, `--cap-<phase>` caps, `--dry-run`. All tools are called through
  subprocesses (arena `--save-games`, fuzz `--from-saves`/oracles/`--components`/`--dump-windows`/seen file,
  `pytest tests/test_api_double_submit.py`, `scripts/api_schema_fuzz.py`, monkey Playwright spec); no logic is
  copied. A killed command is recorded `capped` (not `failed`), a phase failure never aborts the rest, all
  phases run strictly sequentially (so the monkey e2e never runs in parallel with anything), and every output
  path lives under `fuzz_reports/full/<stamp>/<phase>/` or the tool's own `fuzz_reports/` report dir (never
  `saves/`; `--seen-file` lives in the run dir). `SUMMARY.md` has per-phase status/exit/wall/games/steps/new
  seen/report link, DISTINCT findings deduped by `failure kind | exception type | innermost src/ frame |
  decision window key` (count, phases, bundle link, first reproducer command), components never used, and the
  command log.
- `+tests/test_full_bot_test.py` - pure unit tests (no subprocess started): phase selection/canonical order/ui
  gate, cap accounting with `--minutes-total`, resume and skipped/dry-run markers, dedupe keys from sample
  fuzz/arena/api/monkey bundles (including failure kinds and window key), and summary rendering (dedupe,
  phase table, components).
- No change in `src/`, `tests/` (except the new test file) or `frontend/`.

QA outcome:

- `uv run pytest -q tests/test_full_bot_test.py tests/test_tickets.py` - 12 passed.
- `uv run ruff check scripts/full_bot_test.py tests/test_full_bot_test.py` - No issues found.
- `uv run mypy scripts/full_bot_test.py tests/test_full_bot_test.py` - No issues found.
- `uv run python scripts/full_bot_test.py --phases fresh,api --minutes-total 10 --dry-run` - wrote
  `fuzz_reports/full/<stamp>/SUMMARY.md` (the ticket's QA command with `--dry-run`, per the brief: no e2e
  monkey phase and no real full pass while T-0741's e2e runs). The dry-run summary shows both phases planned
  with their exact commands (fresh official+pax fuzz, api pytest+schema fuzz).
- Also validated the generated seat/bot strings with the real parsers:
  `greedy;novelty=greedy:explore=0.3,novelty=1`, `greedy,greedy:explore=0.3,novelty=1,random,catalog`,
  `catalog,random` all parse cleanly.

Skipped checks / pending:

- The real full run (`saves,deep,fresh,api`, and `--ui`) is pending - the orchestrator schedules it; no
  e2e/monkey phase and no real fuzz/arena pass was started in this session (T-0741 e2e is running).

### Anti-vacuity

Temporarily mutated `scripts/full_bot_test.py` (edit tool, then restored; mutants checked absent) and ran the
targeted tests:

- `test_select_phases_canonical_order_and_ui_gate`: mutant returned requested order -> failed at
  `tests/test_full_bot_test.py:33` `assert ['api', 'fresh'] == ['fresh', 'api']`; restored -> green.
- `test_resume_markers_skip_finished_only`: mutant ignored resume markers -> failed at
  `tests/test_full_bot_test.py:77` `assert ['saves', 'fresh', 'api'] == ['fresh', 'api']`; restored -> green.
- `test_cap_accounting_shares_minutes_total`: mutant ignored elapsed time -> failed at
  `tests/test_full_bot_test.py:45` `assert 10.0 == 8.0`; restored -> green.
- `test_dedupe_key_from_sample_fuzz_bundles`: mutant dropped the window key from the signature -> failed at
  `tests/test_full_bot_test.py:146` equal keys; restored -> green.
- `test_summary_rendering_dedupes_findings_and_lists_components`: mutant ignored aggregation -> failed at
  `tests/test_full_bot_test.py:305` `assert 1 == 2`; restored -> green.
- Final green run after all restores: 12 passed, ruff and mypy clean, dry-run wrote SUMMARY.md.
