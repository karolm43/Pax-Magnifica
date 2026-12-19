---
id: T-0757
title: Playtest auto bug report records the request that broke the game
status: done
owner: builder
scope: backend
created: 2026-12-19
---

## Goal

When the playtest watcher files an automatic bug report (invariant broken or stall), the report also says
which move caused it: the route, the acting player and the request body. A report can then be turned into a
regression test without guessing the move.

## Context

- Follow-up of T-0745 / T-0747 (`docs/handoff/ACTIVE.md:19`).
- `src/api/playtest_watch.py:52-75` `after_commit` writes the report via `write_bug_report(...)` with
  `state=after`, `actor=None`, `history=self.history(HISTORY_LIMIT)` and `state_before.json` (`:70-73`); it
  only receives `(before, after)` states.
- `StateService.replace_state` (`src/api/state_service.py:99-124`) and `commit_many` (`:152-183`) call
  `_watch_playtest(before, after)` (`:123`, `:182`, `:189-197`); no request info there.
- The history callback (`src/api/__main__.py:240-243`) keeps only `(seq, label, author)`.
- Request bodies exist only in routers / middleware (`src/api/app.py:255-322`, `:333-380`); nothing captures
  them today.
- `scripts/bug_case.py` (T-0747) turns a report into a strict-xfail test; it should use the new file when
  present.

## Steps

1. `src/api/app.py` - for state-mutating requests (non-GET), store method, path, `X-Actor-Id` and the JSON body
   in a `contextvars.ContextVar` for the duration of the request (cap the body at 64 KB). Verify that reading
   the body in the middleware does not consume it for the route (test with a real POST).
2. `src/api/playtest_watch.py` - when writing a report, also write `request.json` (the context value, or
   `null` when the commit did not come from a request, e.g. a bot turn).
3. `scripts/bug_case.py` - include the request in the generated test's docstring or reproduction step when
   `request.json` exists.
4. `tests/test_playtest_watch.py` - a breach caused by a POST writes `request.json` with route, actor and
   body; a commit outside a request writes `null`. Add a check in `tests/test_bug_report_cases.py` for step 3.

## Done when

- A playtest report folder contains `request.json` naming the route and body of the breaking move.
- New tests pass; with step 2 reverted they fail (anti-vacuity). Existing tests of both files stay green.

## QA

```bash
uv run pytest -q tests/test_playtest_watch.py tests/test_bug_report_cases.py tests/test_actor_guard.py tests/test_tickets.py
uv run ruff check src/api/app.py src/api/playtest_watch.py scripts/bug_case.py
uv run mypy src/api/app.py src/api/playtest_watch.py scripts/bug_case.py
```

## Out of scope

- Client-side reports (`frontend/src/domains/bug-report/**`); changing the bug report folder format other than
  the new file.

## Result

Changed files:

- `src/api/playtest_watch.py` - added `RequestInfo`, `current_request` ContextVar, `REQUEST_FILE` and
  `REQUEST_BODY_LIMIT`; `after_commit` writes `request.json` (`null` outside a request).
- `src/api/app.py` - `_capture_playtest_request` middleware captures method, path, `X-Actor-Id` and the
  JSON body (capped at 64 KB; falls back to raw text when unparsable) for mutating requests; `request.body()`
  caches the body so routes still receive it (proved by the real `POST /god-mode/patch` test).
- `scripts/bug_case.py` - copies `request.json` into the fixture and adds a `# Reproduce:` comment to the
  generated strict-xfail test when the request file exists (body truncated to 400 chars).
- `tests/test_playtest_watch.py` - `test_breach_from_post_records_request_json`,
  `test_commit_outside_a_request_writes_null_request_json`.
- `tests/test_bug_report_cases.py` - `test_generated_test_includes_the_request_when_present`.

QA commands and outcomes:

- `uv run pytest -q tests/test_playtest_watch.py tests/test_bug_report_cases.py tests/test_actor_guard.py tests/test_tickets.py` -> 388 passed.
- `uv run ruff check src/api/app.py src/api/playtest_watch.py scripts/bug_case.py tests/test_playtest_watch.py tests/test_bug_report_cases.py` -> No issues found.
- `uv run mypy src/api/app.py src/api/playtest_watch.py scripts/bug_case.py tests/test_playtest_watch.py tests/test_bug_report_cases.py` -> No issues found (mypy also run on the two test files for strictness).
- Skipped: e2e, fuzz, arena, full suite (CPU lane busy, out of scope).

### Anti-vacuity

Temporarily disabled the `request.json` write in `src/api/playtest_watch.py:after_commit` and the
`request.json` read in `scripts/bug_case.py:_read_request` by editing those files (no git commands).

- `test_breach_from_post_records_request_json` failed: `FileNotFoundError` at `tests/test_playtest_watch.py:194`
  (`(folder / "request.json").read_text(...)`).
- `test_commit_outside_a_request_writes_null_request_json` failed: `FileNotFoundError` at
  `tests/test_playtest_watch.py:216` (`(folders[0] / "request.json").read_text(...)`).
- `test_generated_test_includes_the_request_when_present` failed: `AssertionError` at
  `tests/test_bug_report_cases.py:686` (`assert "# Reproduce: POST /god-mode/patch (actor p1), body " in source`).

Restored both edits; reran the same three tests plus the ticket QA: all green (388 passed above).

### Attempt 2

Addressed both reviews' Should-fix items and nits:

- `src/api/state_service.py` - added `playtest_watch_active` property (the rework explicitly asked for
  this accessor; it is the only file outside the original list).
- `src/api/app.py` - replaced the BaseHTTPMiddleware capture with a pure-ASGI `_PlaytestRequestCapture`:
  - gated on `service.playtest_watch_active` before reading any body;
  - bounded read: buffers at most one ASGI message past `REQUEST_BODY_LIMIT` bytes and replays buffered
    messages to the route (no unbounded buffering, body never consumed);
  - over-limit bodies become `{"_truncated": true, "prefix": ...}`; empty body -> `None`; non-JSON ->
    raw text; valid JSON -> parsed JSON;
  - registered between `_block_during_held_play` and `_seat_identity`, so with Starlette stacking
    (last added = outermost) it runs inside `_game_lock` and `_seat_identity`, after `settle_due`,
    before the presence commit; actor comes from `current_author.get()`.
- `scripts/bug_case.py` - shared `_read_json_dict` helper used by `_auto_client` and `_read_request`.
- `tests/test_playtest_watch.py` - added `test_capture_is_inactive_when_playtest_is_off`,
  `test_capture_records_non_json_and_empty_bodies`, `test_over_limit_body_is_a_truncation_marker`,
  `test_network_seat_actor_is_recorded_from_identity`, `test_settle_commit_records_null_request_json`,
  `test_presence_commit_records_null_request_json`.
- `tests/test_bug_report_cases.py` - added `test_repromote_with_another_request_replaces_the_stale_entry`.

QA commands and outcomes:

- `uv run pytest -q tests/test_playtest_watch.py tests/test_bug_report_cases.py tests/test_actor_guard.py tests/test_network_game.py tests/test_tickets.py` -> 463 passed.
- `uv run ruff check src/api/app.py src/api/playtest_watch.py src/api/state_service.py scripts/bug_case.py tests/test_playtest_watch.py tests/test_bug_report_cases.py` -> No issues found.
- `uv run mypy src/api/app.py src/api/playtest_watch.py src/api/state_service.py scripts/bug_case.py tests/test_playtest_watch.py tests/test_bug_report_cases.py` -> No issues found.
- Skipped: e2e, fuzz, arena, full suite (CPU lane busy, out of scope).

#### Anti-vacuity (Attempt 2)

Temporarily reverted each production hunk by editing the files (no git commands), ran the new tests,
then restored:

1. Gate off: removed `if not service.playtest_watch_active: return` in `src/api/app.py`.
   - `test_capture_is_inactive_when_playtest_is_off` failed: `AssertionError: RequestInfo must not be
     built when playtest is off` at `tests/test_playtest_watch.py:276` (raised from `RequestInfo(...)` in
     the capture middleware).
2. Placement: moved `app.add_middleware(_PlaytestRequestCapture)` back after `_game_lock`.
   - `test_network_seat_actor_is_recorded_from_identity` failed: `assert request == ...` at
     `tests/test_playtest_watch.py:383` (`{'actor': None} != {'actor': 'p2'}`).
   - `test_settle_commit_records_null_request_json` failed: `assert json.loads(...) is None` at
     `tests/test_playtest_watch.py:407` (got `{'method': 'POST', 'path': '/turn/end', ...}`).
   - `test_presence_commit_records_null_request_json` failed: `assert json.loads(...) is None` at
     `tests/test_playtest_watch.py:421` (got `{'method': 'POST', 'path': '/chat/send', ...}`).
3. Structured truncation marker: reverted the `truncated` branch in `_request_body` to return the raw
   truncated string.
   - `test_over_limit_body_is_a_truncation_marker` failed: `assert request["body"] == {"_truncated": ...}`
     at `tests/test_playtest_watch.py:351`.

Restored each edit; reran full QA: 463 passed, ruff and mypy clean.

### Attempt 3

Ponytail round 2:

- `src/api/app.py` - reworded `_PlaytestRequestCapture` docstring to say it records at most
  `REQUEST_BODY_LIMIT` bytes and that replay buffers the messages read so far (bounded in practice by
  the server's chunk size).
- `tests/test_playtest_watch.py` - added ASGI-level tests driving `_PlaytestRequestCapture` with fake
  `receive` chunks:
  - `test_capture_replays_multi_chunk_body_and_truncates` (70k/50k/50k/30k chunks, `more_body` set):
    downstream probe reads the full body and asserts byte length + SHA-256 intact and the
    `_truncated` marker with the 64 KB prefix; `current_request` is reset afterwards.
  - `test_capture_replays_partial_body_before_disconnect`: `http.disconnect` after a partial chunk;
    downstream receives the partial body and the request record keeps its text.

QA commands and outcomes:

- `uv run pytest -q tests/test_playtest_watch.py tests/test_bug_report_cases.py tests/test_actor_guard.py tests/test_network_game.py tests/test_tickets.py` -> 465 passed.
- `uv run ruff check src/api/app.py src/api/playtest_watch.py src/api/state_service.py scripts/bug_case.py tests/test_playtest_watch.py tests/test_bug_report_cases.py` -> No issues found.
- `uv run mypy src/api/app.py src/api/playtest_watch.py src/api/state_service.py scripts/bug_case.py tests/test_playtest_watch.py tests/test_bug_report_cases.py` -> No issues found.
- Skipped: e2e, fuzz, arena, full suite (CPU lane busy, out of scope).

#### Anti-vacuity (Attempt 3)

Temporarily made `replay_receive` return `{"type": "http.disconnect"}` instead of awaiting the live
`receive()` once the buffered messages are exhausted (edited `src/api/app.py`, no git commands):

- `test_capture_replays_multi_chunk_body_and_truncates` failed: `AssertionError: assert 70000 == 200000`
  at `tests/test_playtest_watch.py:327` (route got only the first buffered chunk, live remainder lost).

Restored the edit; reran full QA: 465 passed, ruff and mypy clean.
