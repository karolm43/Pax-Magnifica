---
id: T-0279
title: Clean up the tree, commit the audit fix batch, and run one honest "can we play" gate
status: done
owner: orchestrator
scope: mixed
created: 2026-12-09
---

## Goal

The user does not know where the project stands: several fuzz corpus runs were started in parallel, ten
tickets of code sit uncommitted, and nobody has run one clean verification over the combined batch. After this
ticket the tree is committed per ticket, nothing runs in the background, and there is ONE recorded answer to
"does the game work and can we play": full backend + frontend QA and a single fuzz corpus run on the final
bytes, all in `## Result`.

## Context

- State read by `director` 2026-12-09 (git status + ticket frontmatter):
  - Trailer: already committed in `f0ce2fc5` (T-0264, T-0265, T-0278 + `docs/handoff/TRAILER.md`). No trailer
    file is dirty. Trailer stays paused - do not touch `frontend/trailer/`, `docs/trailer/`.
  - Uncommitted, `status: done`: T-0266, T-0267, T-0268, T-0269, T-0270, T-0271, T-0272, T-0274, T-0275, T-0277
    (54 modified files, 22 untracked; ownership map in `docs/handoff/ACTIVE.md` "Next steps" step 2).
  - Uncommitted harness files (not a ticket): `.opencode/agents/{builder,designer,orchestrator,reviewer,scribe}.md`,
    `+.opencode/agents/director.md` (untracked), `.opencode/opencode.json`, `docs/tickets/README.md`,
    `docs/tickets/QUEUE.md`, `docs/handoff/ACTIVE.md`.
  - Open: T-0273, T-0276 (they run AFTER this ticket's commits, see `docs/tickets/QUEUE.md`).
- Replays already green on the final code, per each ticket's `## Result`: T-0266 (6 official seeds), T-0268
  (seed 65), T-0272 (PAX seed 4), T-0271 (PAX seeds 32, 45 - builder-reported). **Not green on final bytes:**
  T-0269 seed 15 (`docs/tickets/T-0269-elimination-mid-turn-hands-turn-on.md:108-112`, the re-run was killed).
- Parallel corpus mess: `fuzz_reports/corpus_t0271.pid` = 24088 (12 of 31 seeds logged in
  `fuzz_reports/corpus_t0271.log`, no failure but incomplete), `fuzz_reports/t0266_corpus/`,
  `fuzz_reports/t0266_corpus_jobs.log`. None of these is a valid corpus result for the batch: they ran on partial
  trees and starved each other. User decision 2026-12-09: one corpus run per batch, never several in parallel.
- Known pre-existing failures to NOT blame on the batch (handoff "Still to do"): `tests/test_offers.py::test_infantry_ii_*`
  fail on clean HEAD. List them as pre-existing; never `git stash` to check (a parallel session may own hunks).
- Commands and baselines: `docs/handoff/ACTIVE.md` "Do not test the same thing twice"; `AGENTS.md` "Commands".

## Steps

1. Kill leftovers first: list running `python` processes whose command line contains `tests.engine.fuzz` or
   `pytest` (PowerShell `Get-CimInstance Win32_Process -Filter "Name like 'python%'" | Select ProcessId,CommandLine`),
   stop them, delete `fuzz_reports/corpus_t0271.pid`. Nothing may run in the background from here on except the
   one corpus run in step 5.
2. Harness commit: the `.opencode/` files, `docs/tickets/README.md` - one commit "Agent harness: director agent,
   worker rules" (check the diff is only agent/ticket-process text).
3. Re-run ONLY the missing replay, alone on the machine:
   `uv run python -m tests.engine.fuzz --replay-file fuzz_reports/official/fuzz_random_seed15.json --out fuzz_reports/replay_t0279`.
   Red -> T-0269 goes back to `open` with the failure, is not committed, and its hunks in `src/core/triggers.py`
   are separated before step 4.
4. Per-ticket commits in this order (hunk-check shared files, list in `docs/handoff/ACTIVE.md` step 2):
   T-0277, T-0266, T-0272, T-0271, T-0268, T-0269, T-0267, T-0270, T-0274, T-0275. Each commit = its code,
   tests, rules section, ticket file. Before the first commit run the full QA below once on the whole tree;
   a red test is assigned to its owning ticket and that ticket is held back.
5. NO fuzz corpus in this ticket (user 2026-12-09: "does it have to take so long"). The corpus (~1 h) moves to
   the overnight run with T-0257. Every failing audit seed already has its own green replay (see Context), which
   is the fast proof for this batch. Run step 3 (seed 15 replay, ~14 min) in the background WHILE the frontend QA
   runs; it is the only background job allowed. Target wall time for the whole ticket: ~30 min.
6. `uv run pytest -q tests/test_tickets.py` - fix any contract error in ticket files (handoff says T-0265 broke it;
   T-0270 notes QA-path errors in other tickets).
7. `scribe`: one PROGRESS block "block 38: audit fix batch" (what the player now sees differently, QA numbers).
   `briefer`: rewrite `docs/handoff/ACTIVE.md` section 0 to the new state (batch committed, next = T-0273,
   T-0276, then T-0257 overnight).

## Done when

- `git status --short` shows no file of T-0266..T-0272, T-0274, T-0275, T-0277 and no `.opencode/` file.
- No fuzz/pytest process left running; the seed 15 replay result is in `## Result`; the corpus is left to T-0257.
- `## Result` has a table: check | command | result (passed/failed counts), including the pre-existing
  failures listed separately.

## QA

```bash
uv run pytest -q -n auto --dist worksteal --ignore=tests/engine
uv run pytest -q tests/engine/test_legal_choices.py
uv run ruff check src tests
uv run mypy src tests
uv run python -m src.audit
uv run pytest -q tests/test_tickets.py
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src
npx vitest --run
npm run build
npm run e2e
```

## Out of scope

- T-0273 and T-0276 code (next in the queue). Trailer files. New features.
- Fixing anything found: a finding becomes a ticket for `director`, this ticket only records it.

## Result

Orchestrator, 2026-12-09. No fuzz/pytest process was running at start; `fuzz_reports/corpus_t0271.pid` deleted.
Harness commit `5a79f21d`. All QA below ran on the whole tree before the first ticket commit.

| Check | Command | Result |
|---|---|---|
| Seed 15 replay (T-0269) | `uv run python -m tests.engine.fuzz --replay-file fuzz_reports/official/fuzz_random_seed15.json --out fuzz_reports/replay_t0279` | OK, 1109 steps, round 9, 0 failed |
| Backend non-engine | `uv run pytest -q -n auto --dist worksteal --ignore=tests/engine` | 9399 passed, 112 skipped, 0 failed |
| Bot legal choices | `uv run pytest -q tests/engine/test_legal_choices.py -n auto` | 56 passed |
| ruff | `uv run ruff check src tests` | clean |
| mypy | `uv run mypy src tests` | first run 5 errors (T-0269: 4 in `test_elimination.py`/`test_triggers.py`; T-0277: 1 in `test_relics.py`), fixed by builders (Attempt 2 in each ticket); re-run: clean (808 files) |
| Data audit | `uv run python -m src.audit` | OK (warnings only) |
| Ticket format | `uv run pytest -q tests/test_tickets.py` | 6 passed |
| tsc | `npx tsc --noEmit -p tsconfig.app.json` | clean |
| eslint | `npx eslint src` | clean |
| vitest | `npx vitest --run` | 348 files, 2378 passed |
| build | `npm run build` | OK (chunk-size warning only) |
| e2e | `npm run e2e` | 11 passed, 1 failed: `network-game.e2e.ts:196` (host hand over the same tile with guest zoom/rotation); re-run of `e2e/network-game.e2e.ts` alone: 3/3 passed -> flaky under load, not attributed to the batch |

Pre-existing failures: none seen (`tests/test_offers.py::test_infantry_ii_*` passed in this run).

Commits (shared files split per hunk with `git add -p`): T-0277 `5ba70e12`, T-0266 `06fbf761`, T-0272 `cd31530d`,
T-0271 `aa78bacb`, T-0268 `1cedbe0d`, T-0269 `5a1ff6e3`, T-0267 `abca8643`, T-0270 `f3706f44`, T-0274 `53791953`,
T-0275 `1720e284`. Intermediate commits were not QA'd one by one; the final tree is the verified one.
Fuzz corpus: not run (step 5) - left to T-0257 overnight.
