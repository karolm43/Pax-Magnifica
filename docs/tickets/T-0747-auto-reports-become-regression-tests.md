---
id: T-0747
title: An automatic bug report becomes a failing regression test with one command
status: open
owner: builder
scope: backend
created: 2026-12-19
---

## Goal

A bug found by playtest mode (T-0745) is turned into a permanent regression test with one command: the command copies
the report into the bug-case fixtures and writes a test that loads the state and asserts the invariant holds / someone
can act. The test is red until the bug is fixed, then guards it forever.

## Context

- User decision 2026-12-19: accepted "paczka błędu staje się testem regresji".
- Existing promotion: `scripts/bug_case.py` (T-0283) copies `state.json`, `history.json`, `report.md` into
  `tests/fixtures/bug_cases/<slug>/` and asks the developer to hand-write a test; guard
  `tests/bug_cases/test_bug_cases.py` requires a test naming each folder; harness `tests/bug_cases/harness.py`
  (`load_case`, `legal_moves`). Report tests: `tests/test_bug_report_cases.py`.
- Auto reports (T-0745) add `state_before.json` and `client.json` with `{"auto": true, "kind": "invariant" | "stall"}`.
- Invariants `src/core/invariants.py:58`; wait reasons `src/core/actor.py:256-299`.

## Steps

1. `scripts/bug_case.py` - also copy `state_before.json` and `client.json` when present; new flag `--write-test`: for an
   auto report write `+tests/bug_cases/test_auto_cases.py` entries (append one function per case) that load the case
   and assert `state_violations(state) == []` (invariant) or that `describe_wait_reasons` has a blocking reason
   (stall), marked `xfail(strict=True, reason="<slug>: open bug")`; the fixing ticket removes the mark.
2. `tests/bug_cases/harness.py` - `load_state(slug, which="state" | "state_before")` helper if missing.
3. Tests in `tests/test_bug_report_cases.py`: promoting a fake auto report with `--write-test` creates the folder and a
   test function that fails on the bad state and passes on a healthy one (run through `pytest.main` on a tmp copy or
   by importing the generated function).

## Done when

- One command turns an auto report into a strict-xfail test; the bug-case guard stays green.
- `### Anti-vacuity`: give the generated test a healthy state and the strict xfail turns the run red (XPASS).

## QA

```bash
uv run pytest -q tests/test_bug_report_cases.py tests/bug_cases
uv run ruff check scripts/bug_case.py tests/bug_cases tests/test_bug_report_cases.py
uv run mypy scripts/bug_case.py tests/bug_cases tests/test_bug_report_cases.py
```

## Out of scope

- Detection (T-0745, T-0746); fixing any promoted bug; fuzz dumps (they already replay with `tests/engine/fuzz.py
  --replay-file`).
