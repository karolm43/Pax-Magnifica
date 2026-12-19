---
id: T-0745
title: Playtest mode - the server checks invariants and stalls after every move and files a bug report itself
status: open
owner: builder
scope: backend
created: 2026-12-19
---

## Goal

Every game played on a server started in playtest mode (the default of `start.cmd`) is also a test. After each
committed move the server checks the runtime invariants (commodities above the faction value, command tokens not adding
up, a broken timing window...) and whether anyone can still act. On the first breach it writes a bug report folder in
`bug_reports/` on its own - the same format as the "Report bug" button, plus the state from just before the move - so
the bug can be reproduced without the player noticing or clicking anything.

## Context

- User decision 2026-12-19 (Polish): accepted the director's proposal "invarianty sprawdzane na żywo w serwerze" and
  "automatyczny raport, gdy gra stanie". Release gate row D shows such bugs today: `p1.commodities 3 > value 2`,
  `p3 command tokens 14 != 16 at start`, stalls in REACTION / SPACE_CANNON windows (`docs/audit/GATE.md:17-34`).
- Invariants: `src/core/invariants.py:58` `state_violations(state) -> list[str]`.
- Who can act: `src/core/actor.py:256-299` `describe_wait_reasons(state, registry=None)`, `awaiting(state)` `:543-550`;
  the bot-only stall rule to mirror: `src/api/bot_runner.py:332-345` (skips a won game, `reaction_pause`, `held_play`).
- Commit points: `src/api/state_service.py:93` `replace_state` (`commit_many` `:116`) and `:145` `commit_many`
  (`:170`) - the only places that mutate state (AGENTS.md); route callers via `src/api/commits.py:37,53,62`.
- Report writer: `src/api/bug_reports.py:156-206` `write_bug_report(root, *, state, actor, report, now, save_name,
  history)`; `BugReportInput` from `src/api/routers/bug_report.py:33-38`; dir `BUG_REPORTS_DIR`
  (`src/api/__main__.py:46,213`). History: `StateService.recent_steps`.
- CLI: `src/api/__main__.py:150-176` `build_parser()`, `build_server_app` `:193-195`; launcher `start.ps1` (called by
  `start.cmd`). No `time.time()` in `core/`; the API side gets `now` from the app clock (`create_app(now=...)`).
- Tests: `tests/test_bug_report.py`, `tests/engine/test_bot_runner.py:404-408` (how to build the server app from args).

## Steps

1. `src/api/__main__.py` - flag `--playtest` / `--no-playtest` (default on), passed through `build_server_app` into the
   app context.
2. `+src/api/playtest_watch.py` - after a commit (hooked once in `state_service.py`, both commit paths, only when
   playtest is on): run `state_violations(new_state)`; detect a stall = game started, no winner, no reaction pause /
   held play, and `describe_wait_reasons` has no blocking reason. On a breach whose signature (kind + first violation
   text, or stall + phase + window type) was not reported in this server run, call `write_bug_report` with
   `actor=None`, description `"auto: invariant - <text>"` or `"auto: stall - <reason>"`, `client={"auto": true,
   "kind": ...}` and additionally write `state_before.json` (the state before the commit) into the folder. Never raise
   into the request: a failing watcher logs a warning and the move still succeeds. Log one `WARNING` line naming the
   folder.
3. `src/api/state_service.py` - the single call site of the watcher (keep the module the only state mutator).
4. `start.ps1` - pass nothing new (default on) but document `--no-playtest` in its header comment.
5. `+tests/test_playtest_watch.py` - a commit that breaks `resource_violations` writes one folder with `report.md`,
   `state.json`, `state_before.json`; the same breach twice writes one folder; a healthy commit writes none; a stalled
   state writes one; `--no-playtest` writes none; a watcher exception does not fail the request.

## Done when

- Tests of step 5 pass; the existing `tests/test_bug_report.py` stays green.
- A normal game on `start.cmd` writes no report (manual: start, play two turns, `bug_reports/` unchanged).
- `### Anti-vacuity`: remove the call in `state_service.py` and the breach test fails.

## QA

```bash
uv run pytest -q tests/test_playtest_watch.py tests/test_bug_report.py tests/test_api_double_submit.py
uv run ruff check src/api tests/test_playtest_watch.py
uv run mypy src/api tests/test_playtest_watch.py
uv run pytest -q -n auto --dist worksteal --ignore=tests/engine
```

## Out of scope

- Frontend (T-0746 adds the client-side auto reports), the fuzz harness, `src/core/invariants.py` rules themselves
  (a new invariant is its own ticket), fixing the bugs it finds (each becomes a bug ticket).
