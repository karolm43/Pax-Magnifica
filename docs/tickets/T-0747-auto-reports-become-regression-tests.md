---
id: T-0747
title: An automatic bug report becomes a failing regression test with one command
status: done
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

## Result

- Changed files:
  - `scripts/bug_case.py` — copies `state_before.json` and `client.json` when present (validates
    `state_before.json` too), adds `auto_kind`/`auto_test_entry`/`ensure_auto_test`, new
    `--write-test` (and `--test-file`, default `tests/bug_cases/test_auto_cases.py`) appending one
    strict-xfail test per automatic report; rejects `--write-test` on a non-automatic report before
    writing anything; idempotent per slug.
  - `tests/bug_cases/harness.py` — `load_state(slug, which="state" | "state_before", *, root=None)`;
    `load_case` uses it.
  - `tests/test_bug_report_cases.py` — test-promote expectation now includes `client.json`; new tests
    for auto invariant/stall promotion, `state_before` copying, idempotency, generated function
    failure on bad state / pass on healthy, strict-xfail XPASS on healthy state (via `pytest.main`),
    non-auto rejection, old reports without extras, broken `state_before`, `load_state`, CLI flag.
- QA commands run:
  - `uv run pytest -q tests/test_bug_report_cases.py tests/test_playtest_watch.py tests/test_tickets.py tests/bug_cases` — 32 passed.
  - `uv run ruff check scripts/bug_case.py tests/bug_cases tests/test_bug_report_cases.py` — all checks passed.
  - `uv run mypy scripts/bug_case.py tests/bug_cases tests/test_bug_report_cases.py` — success, no issues.
- Skipped checks: none (no frontend change). No `tests/bug_cases/test_auto_cases.py` is committed:
  the script creates it when a real automatic report is promoted with `--write-test`.
- Open questions: none.

### Anti-vacuity

- Temporarily commented out `ensure_auto_test(test_file, slug, kind)` in `scripts/bug_case.py:promote`
  and ran `uv run pytest -q tests/test_bug_report_cases.py`:
  - `test_promote_auto_report_copies_before_and_client` — failed at
    `test_file.read_text(encoding="utf-8")`: `FileNotFoundError ... test_auto_cases.py`.
  - `test_generated_test_xfails_when_bad_and_xpasses_when_healthy` — failed at
    `assert pytest.main(args) == 0` (`AssertionError: assert <ExitCode.USAGE_ERROR: 4> == 0`,
    `no tests ran`).
  - `test_promote_stall_report_writes_blocking_wait_reason_test` — failed at
    `test_file.read_text(encoding="utf-8")`: `FileNotFoundError ... test_auto_cases.py`.
  - `test_cli_write_test_flag_promotes_and_appends` — failed at
    `assert "def test_auto_cli_negative() -> None:" in test_file.read_text(...)`: `FileNotFoundError`.
- Restored `ensure_auto_test` call; reran the same QA: all 32 passed, ruff and mypy clean.
- Strict-xfail anti-vacuity (Done when): `test_generated_test_xfails_when_bad_and_xpasses_when_healthy`
  asserts the generated test exits 0 (xfail) on the reported bad state, then replaces `state.json`
  with a healthy state and asserts the same `pytest.main` run exits non-zero (XPASS(strict) is red)
  until the fixing ticket removes the `xfail` mark.

### Attempt 2 — reviewer changes (generic guard on open auto fixtures, replay limitation, nits)

- Changed files (adds `tests/bug_cases/test_bug_cases.py` to Owns):
  - `scripts/bug_case.py` — generated function docstring states the replay limitation (and how to
    inspect `state_before`); `ensure_auto_test` is keyed on slug+kind and replaces a stale entry
    when re-promoted with another kind; `has_before` passed into the generator.
  - `tests/bug_cases/harness.py` — `is_open_auto_case(slug, root)` reads `client.json`
    (`auto: true` and `fixed` not `true`).
  - `tests/bug_cases/test_bug_cases.py` — generic checks refactored into reusable functions and
    `run_generic_guard(root, extra_sources=...)`; open auto fixtures skip the state/move checks
    (the generated strict-xfail test covers them) but must still be named; setting
    `client.json` `"fixed": true` re-enables the generic checks after the fixing ticket.
  - `tests/test_bug_report_cases.py` — new tests: promotion into tmp root + `run_generic_guard`
    over that root stays green (and fails with broken state once `fixed` is set), generated body
    is the failing assertion; slug+kind replacement on re-promote; nested `pytest.main`
    strict-XPASS test for the stall kind; docstring limitation assertions.
- Replay finding for the director: `src/api/playtest_watch.py` writes `state_before.json` (snapshot
  before the move), `state.json` (after), `client.json` (`{"auto": true, "kind": ...}`), `report.md`
  and `history.json` (`seq`, display `label`, `author`), but NO replayable move/action payload.
  Replaying `state_before -> state` through fixed code is therefore impossible without a T-0745
  backend change; `src/` was not touched. The generated test asserts the reported `state.json`
  invariant / wait reason and documents in its own docstring that a fix in the producing move
  cannot flip it to XPASS (use `load_state(slug, "state_before")` to inspect the prior state).
- QA (attempt 2):
  - `uv run pytest -q tests/test_bug_report_cases.py tests/test_playtest_watch.py tests/bug_cases tests/test_tickets.py` — 35 passed.
  - `uv run ruff check scripts/bug_case.py tests/bug_cases tests/test_bug_report_cases.py` — all checks passed.
  - `uv run mypy scripts/bug_case.py tests/bug_cases tests/test_bug_report_cases.py` — success, no issues.
- Anti-vacuity (attempt 2):
  - Temporarily forced `is_open_auto_case` to `return False`: `test_open_auto_promotion_keeps_the_generic_guard_green`
    failed at `tests/bug_cases/test_bug_cases.py:52` (`AssertionError: open-auto-case: broken state:
    ['p1.commodities = -1 < 0']`). Restored; green.
  - Temporarily restored slug-only early return in `ensure_auto_test`:
    `test_repromote_with_another_kind_replaces_the_stale_entry` failed at
    `tests/test_bug_report_cases.py:531` (`assert 'from src.core.actor import describe_wait_reasons'
    in ...` held the stale invariant entry). Restored; green.
  - `test_generated_stall_test_xfails_when_stalled_and_xpasses_when_playable` asserts nested
    `pytest.main` exits 0 on the stalled state and non-zero (XPASS(strict)) on a playable state.
