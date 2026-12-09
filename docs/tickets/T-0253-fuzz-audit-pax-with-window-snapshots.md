---
id: T-0253
title: Night audit - PAX fuzz run with decision-window snapshots
status: done
owner: builder
scope: backend
created: 2026-12-08
---

## Goal

The same night audit as T-0252, on the PAX content set: every crash, stall, invariant break and illegal-move leak
in random PAX games is reported, and one saved game per PAX decision-window key is left for the screenshot sweep
(T-0256). Finds and records only.

## Context

- Needs the `--dump-windows` flag of T-0252 (`tests/engine/fuzz.py`). If T-0252 is not `review` or `done`, stop.
- PAX content set: `--content pax` (`fuzz.py:1343`), PAX invariants are the same (`tests/engine/test_fuzz_games.py`).
- Known PAX gaps that are not new findings: `docs/PAX_COVERAGE.md` (partial / text-only cards), the Sundered
  `destroy_intruders` X-89 gap in `docs/handoff/ACTIVE.md`. Mark a failure that matches one of them as "known".
- Report format: copy the structure of `docs/audit/2026-12-09/FUZZ_OFFICIAL.md` (T-0252).
- Never touch or stage trailer files of the parallel session (`frontend/trailer/**`, `docs/trailer/**`).

## Steps

1. Time 5 PAX games with the flags of step 2 and size the run to about 60 minutes of wall time.
2. Run: `uv run python -m tests.engine.fuzz --content pax --scenario all --faction all --deal-rotation
   --games <sized> --until-vp 10 --rounds 9 --jobs 10 --web-data-every 5 --illegal 0.1 --components --coverage-gate --dump-windows fuzz_reports/windows
   --out fuzz_reports/pax --record`.
3. `+docs/audit/2026-12-09/FUZZ_PAX.md` - findings as in T-0252, plus a section "PAX-only window keys" (keys in
   `fuzz_reports/windows/pax/index.json` that are absent from the official index) and PAX components never used.

## Done when

- `fuzz_reports/windows/pax/index.json` exists with loadable saves.
- `docs/audit/2026-12-09/FUZZ_PAX.md` exists; every new failure has a working `--replay` command and is in the
  corpus; known gaps are marked "known", not listed as new.
- No change in `src/` or `tests/engine/fuzz.py`.

## QA

```bash
uv run python -m tests.engine.fuzz --content pax --games 1 --rounds 2
uv run pytest -q tests/test_tickets.py
```

## Out of scope

- Fixing anything; changing the fuzzer (that belongs to T-0252).
- Trailer files of the parallel session.

## Result

### Changed files

- `+docs/audit/2026-12-09/FUZZ_PAX.md` - the findings (6 failures, window coverage,
  PAX-only keys, components, illegal probes, sizing, known gaps).
- `tests/engine/fuzz_seeds.json` - `--record` added 5 PAX seeds (4, 32, 45, 60, 78); seed
  16/mixed/pax was skipped because an older seed 16/mixed/pax entry already exists
  (`record_failures` dedupes on seed+scenario+content). The file also holds T-0252's official
  additions from the parallel work on the same file.
- `docs/tickets/T-0253-...md` - this Result.
- No change in `src/`, `tests/engine/fuzz.py` or `frontend/`.

Artefacts (git-ignored): `fuzz_reports/pax/**` (6 bundles, `components_never.txt`,
`pax_run_console.log` - `fuzz.py` writes no `run.log`), `fuzz_reports/windows/pax/**` (92 keys,
177 `.db` games, `index.json`), `fuzz_reports/replay_pax/**` (the six verified replays),
`fuzz_reports/pax_replay.log`.

### Run

- 96 games, 145 076 steps, 6 failed, 98 min wall (8 workers). The first launch hit a 90-minute
  tool timeout after 92/96 games; the full rerun with `--clear-windows` produced the same six
  failures on the same seeds/step counts. Sizing predicted ~55 min from a 5-game sample
  (209 s/game sequential); the actual 98 min is the documented deviation from "about 60 minutes".
- Six failures, every one replayed once with `--replay-file` and the same step count:
  4/agenda 731 (strategy-pick stall - reproduces the timing-sample stall), 16/mixed 736
  (commodities), 32/agenda 1349 (agenda COUNTED stall), 45/combat 434 (command tokens 14 != 16),
  60/agenda 1629 (commodities), 78/random 674 (commodities).
- Coverage gate green; `agenda_rider` (3) and `law_token_spend` (57) were reached.
- No failure matched a declared known gap (PAX_COVERAGE has 0 partial/text-only, no
  destroy_intruders/X-89 failure), so none is marked "known".

### QA

```
uv run python -m tests.engine.fuzz --content pax --games 1 --rounds 2   # 1 game, 207 steps, 0 failed (exit 0)
uv run pytest -q tests/test_tickets.py                                   # 6 passed in 0.37 s (exit 0)
```

### Anti-vacuity

No production change: this is a find-and-record audit. The failures are not flaky - each of the
six bundles replays to the identical step count and failure in a separate process.

### Open questions

As in the report (`docs/audit/2026-12-09/FUZZ_PAX.md`): the commodity-value cap after a value drop, the two lost command
tokens, the strategy-pick stall with one card left, the agenda COUNTED confirm rejection, and the
corpus dedupe that skipped seed 16.

### Skipped checks

- `ruff`/`mypy` - no Python was changed by this ticket.
- Full-suite pytest - not in the ticket's QA; the parallel session is using the CPU.
