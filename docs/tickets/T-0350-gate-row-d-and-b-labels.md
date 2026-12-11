---
id: T-0350
title: Release gate tells the truth - row D counts failure dumps as dumps, row B offenders carry their content set
status: done
owner: builder
scope: backend
created: 2026-12-11
---

## Goal

`docs/audit/GATE.md` no longer reports "8 games, 8 failures" when it really found 8 failure dump files, it ignores
dumps older than the last fuzz run, and every row B offender says whether it is official or PAX.

## Context

- Found by the Opus review 2026-12-11 of `f93f4c40` (T-0321).
- The fuzz runner writes a per-seed JSON only on failure (`tests/engine/fuzz.py:1710-1714`, `_dump_failure`);
  `src/audit/gate.py:330` counts each such file as one game -> always a 100 % failure rate, and dumps of bugs fixed
  long ago stay forever. The non-arena branch never sets `has_full_pax` (only arena reports can).
- Row B offenders (`src/audit/gate.py:122-126`) mix official and PAX unlabelled ("blitz - untested"); row C
  already prefixes the set (`_windows_row`).
- Gate is read-only over artefacts; never start a fuzz/arena run here.

## Steps

1. `src/audit/gate.py` row D: cell text "N failure dumps (M stalls)" for fuzz dumps; games played/failed only from
   arena or run-summary artefacts when present; ignore a dump whose mtime is older than the newest run artefact of
   the same folder (if no run artefact exists, keep the dumps but label them "undated dumps"). Keep RED while any
   current failure dump exists.
2. `src/audit/gate.py` row B: prefix offenders with `official` / `pax` like row C.
3. `tests/test_gate.py`: dumps-only folder -> "failure dumps" wording, no "games"; stale dump older than a run
   summary is ignored; row B offenders carry the set prefix.
4. Regenerate `docs/audit/GATE.md`.

## Done when

- Tests in step 3 green; regenerated `GATE.md` uses the new wording.

## QA

```bash
uv run pytest -q tests/test_gate.py
uv run ruff check src/audit/gate.py tests/test_gate.py
uv run mypy src/audit/gate.py tests/test_gate.py
uv run python -m src.audit.gate --write
```

## Out of scope

- Running fuzz/arena (T-0257); manual rows E/F (T-0294, T-0345).

## Result

Changed files: `src/audit/gate.py`, `tests/test_gate.py`, `docs/audit/GATE.md`
(regenerated only), and this ticket.

Row B: offenders now carry the content-set prefix like row C
(`official blitz - untested`, `PAX … - broken`). Row D: fuzz JSONs are counted
as failure dumps, never as games - games/failures come only from arena or
run-summary artefacts (`kind == "arena_report"` or a `summary` with an integer
`matches`). A dump older than the newest such run artefact in the same folder
is stale and ignored; with no run artefact in the folder the dump is kept and
labelled undated. RED is kept while any current dump (or coverage gap) exists.

New `docs/audit/GATE.md` cells:

- Row B: `broken 0, untested 157` (official) / `broken 0, untested 175` (PAX),
  offenders prefixed, e.g. `- official blackmarketdealing - untested`.
- Row D: `8 undated failure dumps (7 stalls)` (official) /
  `6 undated failure dumps (2 stalls)` (PAX), RED, measured 2026-12-09. No arena
  or run-summary artefact exists in `fuzz_reports/official|pax`, so the dumps
  stay undated rather than being silently dropped; the coverage offenders now
  also list `no 3-4 player game on record` (dumps no longer count as games).

Note on interpretation: "run artefact" for the staleness cutoff means an
arena/run-summary JSON in the same folder. Non-JSON artefacts (run.log,
components_never.txt) still feed the measured date only, so same-run dumps are
not misclassified as stale merely for preceding the final log line.

QA (all run in this session):

- `uv run pytest -q tests/test_gate.py` - 13 passed.
- `uv run ruff check src/audit/gate.py tests/test_gate.py` - no issues
  (after one `ruff check --fix` import-sort in the test file).
- `uv run mypy src/audit/gate.py tests/test_gate.py` - no issues.
- `uv run python -m src.audit.gate --write` - regenerated `docs/audit/GATE.md`.

Skipped checks: none of the ticket QA. No fuzz/arena run (out of scope).

### Anti-vacuity

Temporarily reverted the production hunks in `src/audit/gate.py` with the edit
tool (row B prefix removed; dump branch counting each dump as a game/failure;
stale-dump `continue` disabled; old `N games, N failures, N stalls` cell), then
ran the targeted tests:

```
uv run pytest -q tests/test_gate.py -k "one_failure_is_red or covering_targets or stale_dump or dump_newer or row_b_offenders_carry"
5 failed, 8 deselected in 0.81s
```

Failing assertions included:

- `test_dump_newer_than_run_summary_is_current` (tests/test_gate.py:193):
  `assert '3 games, 1 f...res, 1 stalls' == '2 games, 0 f...ps (1 stalls)'`
- `test_row_b_offenders_carry_content_set_prefix` (tests/test_gate.py:254):
  `'blitz - untested' != 'official blitz - untested'`

All five targeted tests failed (`test_fixture_fuzz_bundle_one_failure_is_red`,
`test_fixture_fuzz_bundles_covering_targets_is_green`,
`test_stale_dump_older_than_run_summary_is_ignored`,
`test_dump_newer_than_run_summary_is_current`,
`test_row_b_offenders_carry_content_set_prefix`). Restored the hunks with the
edit tool (no `TEMP-REVERT` markers left) and re-ran: `5 passed, 8 deselected`,
followed by the full `13 passed` run above.

Open questions: none.

### Review (orchestrator, 2026-12-12)

Reviewer APPROVE on code, one SHOULD_FIX: the regenerated `GATE.md` row C reflected uncommitted T-0353 core
edits (`slips 13/12` vs `19/18` at HEAD). `GATE.md` was restored to HEAD and is NOT part of this commit; the
orchestrator regenerates it once the backend chain (T-0353) is committed. Nits left open: `1 failure dumps`
pluralisation, `_players` order untested, nested-folder staleness cutoff, row B shows official offenders first.
