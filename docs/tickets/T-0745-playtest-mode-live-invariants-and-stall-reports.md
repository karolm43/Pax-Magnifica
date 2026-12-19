---
id: T-0745
title: Playtest mode - the server checks invariants and stalls after every move and files a bug report itself
status: done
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

## Result

### Changed files

- `src/api/playtest_watch.py` (new): `PlaytestWatch.after_commit(before, after)` runs
  `state_violations(after)` and the stall check (started game = `state.players` non-empty, no
  `winner_id`, no `reaction_pause` / `held_play`, and `describe_wait_reasons` has no blocking
  reason; stall signature = phase + pending window type). One report per signature per server
  run; writes `write_bug_report` (`actor=None`, description `auto: invariant - <text>` /
  `auto: stall - <reason>`, `client={"auto": True, "kind": "invariant" | "stall"}`) plus
  `state_before.json`, then logs one `WARNING` naming the folder.
- `src/api/state_service.py`: `set_playtest_watch(...)`, `_watch_playtest(before, after)` called
  after the store commit in both `replace_state` and `commit_many`; wrapped in try/except so a
  failing watcher logs a warning and the move still succeeds. StateService stays the only state
  mutator; the watcher is read-only.
- `src/api/__main__.py`: `--playtest` / `--no-playtest` flag (`BooleanOptionalAction`, default
  on); `build_server_app` attaches the watcher to `ctx.service` when playtest is on and
  `ctx.bug_reports_dir` is set. No `app.py` / `context.py` edit (outside owns) - the watcher is
  installed on `ctx.service` right after `create_app`.
- `start.ps1`: header comment documents `--no-playtest` (nothing new passed to the backend).
- `tests/test_playtest_watch.py` (new): CLI defaults, breach folder (`report.md`, `state.json`,
  `state_before.json`, client.json auto/kind), dedup of the same breach, healthy commit writes
  nothing, stalled state writes one stall report, `--no-playtest` writes nothing, watcher
  exception does not fail the HTTP request.

### QA

- `uv run pytest -q tests/test_playtest_watch.py` -> 7 passed (after the fix below; the final
  combined run also includes all 7).
- `uv run pytest -q tests/test_playtest_watch.py tests/test_bug_report.py tests/test_api_double_submit.py tests/test_tickets.py`
  -> 23 passed in 16.82s.
- `uv run ruff check src/api/playtest_watch.py src/api/state_service.py src/api/__main__.py tests/test_playtest_watch.py`
  -> No issues found.
- `uv run mypy src/api tests/test_playtest_watch.py` -> No issues found.
- `uv run pytest -q -n auto --dist worksteal --ignore=tests/engine` -> 11585 passed, 2 failed,
  112 skipped in 517.48s. Both failures are outside this ticket's files and untouched here:
  `tests/test_card_source_guard.py::test_no_disabled_action_card_alias_outside_assets`
  (`scripts/api_schema_fuzz.py:120 cache`, T-0735 file) and
  `tests/test_gen_lore_template.py::test_generated_files_are_in_sync` (generated lore template).
- Performance: the per-commit check (`state_violations` + `describe_wait_reasons` with the
  registry) measured ~0.63 ms on a 2-player ACTION state; read-only, no state mutation.
- Skipped: manual playtest on `start.cmd` ("play two turns, `bug_reports/` unchanged") - it is
  the manual check in Done when; the automated healthy-commit test covers the same path.
- **Server restart required:** new CLI flag `--playtest` / `--no-playtest` and the `StateService`
  watcher hook need a server restart (and the frontend/backend processes restarted with it).

### Anti-vacuity

- Disabled `self._watch_playtest(before, after)` in `src/api/state_service.py` `replace_state`
  (commented out, edit tool only), ran
  `uv run pytest -q tests/test_playtest_watch.py::test_breach_writes_one_folder_with_before_state tests/test_playtest_watch.py::test_stalled_state_writes_one_report`
  -> 0 passed, 2 failed:
  - `test_breach_writes_one_folder_with_before_state`: `tests/test_playtest_watch.py:92: assert 0 == 1` (`len(folders) == 1`)
  - `test_stalled_state_writes_one_report`: `tests/test_playtest_watch.py:146: assert 0 == 1`
- Restored the call, then re-ran `uv run pytest -q tests/test_playtest_watch.py ...` -> 23 passed
  (and the full non-engine suite green except the two unrelated files above).

### Open questions

- None. (Note: in the watcher the "started game" guard is `bool(state.players)`, matching
  `game_in_progress` in `app.py`; a setup-stage state has blocking setup waits so it is not a
  stall.)
