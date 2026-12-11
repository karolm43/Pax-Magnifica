---
id: T-0336
title: Sabotage/3 status notes match the ruling (targets and variable cost fixed before the hold)
status: done
owner: builder
scope: backend
created: 2026-12-11
---

## Goal

The rulings-status notes for the Sabotage timing points describe what the ruling and the engine
actually do — the player announces targets and any variable cost before Sabotage may be played —
and a test locks that in, instead of the notes claiming the opposite and masking the points as
untested.

## Context

- Rulings check 2026-12-11: authority `docs/rules_tirules/C_action_cards.md:473-477`
  (sabotage/3, 3.1, 3.2, 4, 5) — targets and variable-cost value are announced before Sabotage;
  dice/draws only after all other players declined; the technology is not announced.
- The stale note: `tests/rulings_status.json:190-201` says the Sabotage window opens "before
  deciding targets, technologies, or variable costs" — contradicted by both the ruling and the
  code: `src/core/action_cards.py:338-346` validates `params` (targets/costs) before
  `card_hold.begin`, which stores them (`src/core/card_hold.py:146-153`); only the technology is
  deferred (to `research_offer`, `docs/rules/R54.md:104`).
- Existing coverage: sabotage/4 and sabotage/5 tests at
  `tests/rulings_general/test_rulings_ac_meta_rules.py:109` and `:120`; sabotage/3, 3.1, 3.2 are
  `na` in the status file. Guard: `tests/test_ruling_coverage.py`.
- This matters with the queue work because §54.17/T-0316 put every play through the same
  Sabotage hold; the notes must not misdescribe when targets are fixed.

## Steps

1. `tests/rulings_status.json:190-201` — rewrite the sabotage/3, 3.1, 3.2 notes to match
   `C_action_cards.md:473-475`: targets and variable cost are fixed before the hold opens;
   technology is announced later. No engine behaviour change is expected.
2. `tests/rulings_general/test_rulings_ac_meta_rules.py` — add a test asserting that playing an
   action card with targets/variable cost fixes those params before the Sabotage hold, and that
   the hold's stored params are the played ones (sabotage/3). Follow the file's existing
   sabotage/4/5 test patterns.
3. Update the three status entries to the coverage the new test actually provides, per the
   conventions `tests/test_ruling_coverage.py` enforces.

## Done when

- No status note claims targets/costs are decided after the Sabotage window opens.
- The new test fails if params were deferred into the hold (verify by anti-vacuity: temporarily
  reverting the params-first order in a scratch run makes it fail; restore before finishing).
- Guard: `tests/test_ruling_coverage.py` green; if the new test exposes a real code deviation,
  stop and report instead of changing engine behaviour in this ticket.

## QA

```bash
uv run pytest -q tests/rulings_general/test_rulings_ac_meta_rules.py tests/test_ruling_coverage.py tests/test_tickets.py
uv run ruff check tests/rulings_general/test_rulings_ac_meta_rules.py
uv run mypy tests/rulings_general/test_rulings_ac_meta_rules.py
```

## Out of scope

- Engine changes to `action_cards.py` params handling or `card_hold.py` (code already agrees
  with the ruling; a deviation found by the test is reported, not fixed here).
- §54.17 ordering text (T-0335) and the queued-plays implementation (T-0316).
- Any other `rulings_status.json` entries.

## Result

- Changed files:
  - `tests/rulings_general/test_rulings_ac_meta_rules.py` — new test
    `test_targets_and_variable_cost_are_fixed_before_the_sabotage_hold` tagged
    `@ruling("C_action_cards/sabotage/3", "C_action_cards/sabotage/3.1", "C_action_cards/sabotage/3.2")`,
    following the sabotage/4/5 patterns (`_held`/`_release`). It asserts: a target
    (Spy `player="p2"`) is validated and stored in `held_play.params` before the effect runs,
    and an invalid target (self) raises before any hold opens; a variable cost
    (Impersonation `trade_goods=4`, at least 3 influence) is validated, stored, and unpaid
    during the hold, an underpaid cost (2) raises before any hold opens, and on release
    exactly the announced 4 TG are paid and the stored params run. Technology deferral is
    already covered by the existing sabotage/5 test. No engine deviation found — no engine
    files changed.
  - `tests/rulings_status.json` — removed the three stale `na` entries for
    `C_action_cards/sabotage/3`, `3.1`, `3.2` (the "window opens before deciding targets,
    technologies, or variable costs" notes). Per the either/or convention in
    `tests/test_ruling_coverage.py` (a ruling has an `@ruling` test or a status entry, as
    sabotage/4 and sabotage/5 already do), the new test is the coverage, so the entries go
    rather than being rewritten as `na` notes. The unrelated `plagiarize/3` entry is untouched.
- QA (exact ticket commands, all run in this session):
  - `uv run pytest -q tests/rulings_general/test_rulings_ac_meta_rules.py tests/test_ruling_coverage.py tests/test_tickets.py`
    → **80 passed**.
  - `uv run ruff check tests/rulings_general/test_rulings_ac_meta_rules.py` → no issues.
  - `uv run mypy tests/rulings_general/test_rulings_ac_meta_rules.py` → no issues.
- Skipped checks: none of the ticket QA commands. No backend/frontend suites beyond the
  ticket QA were run (scope is the two test-data files above).

### Anti-vacuity

- Scratch revert (edit tool only, both hold paths in `src/core/action_cards.py`): passing
  `{}` instead of the played params to `card_hold.begin` (params deferred into the hold),
  then `uv run pytest -q tests/rulings_general/test_rulings_ac_meta_rules.py::test_targets_and_variable_cost_are_fixed_before_the_sabotage_hold`
  → **1 failed**: `assert held.held_play is not None and held.held_play.params == {"player": "p2"}`
  with `held_play.params={}` (`{} == {'player': 'p2'}`).
- Restored the original `params`/`params or {}` arguments; `git diff -- src/core/action_cards.py`
  is empty (no scratch changes remain) and the same test passes again (1 passed), before the
  full QA run above (80 passed).
