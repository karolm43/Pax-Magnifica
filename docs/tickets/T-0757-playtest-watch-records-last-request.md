---
id: T-0757
title: Playtest auto bug report records the request that broke the game
status: open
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
