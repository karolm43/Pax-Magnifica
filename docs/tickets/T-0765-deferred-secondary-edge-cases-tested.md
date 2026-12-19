---
id: T-0765
title: Deferred strategy secondary - edge cases pinned by tests
status: done
owner: builder
scope: backend
created: 2026-12-19
---

## Goal

The strategy card flow stays correct in three rare cases found in review: another kind of window open when the
primary ends, a step offer that comes with a payment, and a restored game whose first responder cannot pay.

## Context

- Backlog 2026-12-19, T-0716 review NITs.
- `src/core/strategic_action.py:224` `_finish_primary`; pending window branch `:301-315` parks the secondary via
  `timing.park_deferred_secondary` (`src/core/timing.py:147-176`), which raises for anything but a REACTION
  window (`:166-171`) - "unreachable today".
- Step offers fired with `open_window=False` (e.g. `src/core/strategy_cards/imperial.py:101-107`; after-primary
  fire `strategic_action.py:265-268`); collected `:250-255`, `:275-277`; deferral `:318-342`.
- Review concerns: (a) a non-REACTION pending window at `_finish_primary` raises - prove unreachable or handle;
  (b) a step offer with `open_window=False` plus a payment reaction could resolve after the secondary (order
  bug?); (c) no test for an unpayable first responder after save/restore.
- Rules: `docs/rules/R54.md` / strategy sections cited in T-0716; do not change rules.

## Steps

1. Tests in the existing strategic-action test module (`rg -ln "_finish_primary|park_deferred_secondary" tests`):
   (a) a test that shows which windows can be pending at `_finish_primary` (if another type is reachable, a
   test that fails today); (b) step offer + payment reaction: the step resolves before the secondary;
   (c) save/restore with an unpayable first responder: the window skips or offers correctly.
2. `src/core/strategic_action.py` / `src/core/timing.py` - fix only what a test in step 1 shows broken; if all
   pass, no code change (write that in `## Result`).

## Done when

- Three named tests exist and pass; any code fix has anti-vacuity.

## QA

```bash
uv run pytest -q tests/test_tickets.py
uv run pytest -q -n auto -k "strategic or secondary or timing" tests --ignore=tests/engine
uv run ruff check src/core/strategic_action.py src/core/timing.py
uv run mypy src/core/strategic_action.py src/core/timing.py
```

## Out of scope

- Strategy card texts; frontend.

## Result

Changed files:

- `src/core/strategic_action.py`
  - `submit_primary_step` now calls the central `timing.require_no_limit_window`: a pending
    FLEET_POOL / CAPACITY window blocks the last primary step instead of reaching
    `_finish_primary` and failing in `park_deferred_secondary` (the only non-REACTION window
    reachable on a final step).
  - `_finish_primary` records still-pending primary-step offer ids on the parked deferred
    secondary when a payment-triggered REACTION window is open (e.g. Imperial's paid objective
    + Custodian's Favour).
  - New `resume_deferred_secondary` (called by `timing` on restore) opens the REACTION window for
    those step offers before the secondary, and otherwise runs the head-of-queue cannot-pay skip
    (`_skip_unpayable_at_head`, RULES.md 30.1a) after the reaction has had its chance to grant a
    token.
- `src/core/timing.py` - shared `_restore_suspended` used by `set_pending_window(None)` and
  `close_window`: restores the suspended window, strips the deferred marker, and resumes a
  restored deferred secondary.
- `tests/test_strategic_action_steps.py` - the three named tests:
  `test_non_reaction_window_blocks_the_last_primary_step`,
  `test_step_offer_resolves_before_secondary_with_payment_reaction`,
  `test_deferred_secondary_skips_unpayable_first_responder_after_save_restore`.
- `tests/test_strategy_diplomacy_politics_imperial.py` - updated the existing deferred-Favour
  test: its tokenless first responder is now skipped per RULES.md 30.1a and p3's queued pass
  closes the window (previously it asserted the stale behavior of prompting p2).

QA (run this session):

- `uv run pytest -q tests/test_tickets.py` -> 6 passed in 0.71s.
- `uv run pytest -q -n auto -k "strategic or secondary or timing" tests --ignore=tests/engine`
  -> 276 passed in 50.06s.
- `uv run ruff check src/core/strategic_action.py src/core/timing.py` -> No issues found
  (also clean on the two changed test files).
- `uv run mypy src/core/strategic_action.py src/core/timing.py` -> No issues found
  (also clean on the two changed test files).
- Directed regression run
  `uv run pytest -q tests/test_strategic_action_steps.py tests/test_strategy_diplomacy_politics_imperial.py tests/test_secondary_queue.py tests/test_timing.py tests/test_strategic_action.py`
  -> 104 passed in 7.92s.

Skipped checks: full backend suite, e2e, fuzz and arena (per orchestrator instruction).

### Anti-vacuity

- (a) Temporarily commented out `timing.require_no_limit_window(state)` in `submit_primary_step`
  and ran `uv run pytest -q tests/test_strategic_action_steps.py::test_non_reaction_window_blocks_the_last_primary_step`:
  FAILED at `tests/test_strategic_action_steps.py:377` - `Regex pattern did not match` /
  `Actual message: 'A deferred secondary parks behind a reaction window only.'` (the old crash).
  Restored the gate; same test passed (`1 passed in 1.19s`).
- (b) Temporarily disabled storing step-offer ids (`if False and step_offers:`) in
  `_finish_primary` and ran
  `uv run pytest -q tests/test_strategic_action_steps.py::test_step_offer_resolves_before_secondary_with_payment_reaction`:
  FAILED at `tests/test_strategic_action_steps.py:457` -
  `AssertionError: assert <WindowType.STRATEGY_SECONDARY> is <WindowType.REACTION>` (secondary
  opened before the Favour). Restored; green with the other two (`3 passed in 1.34s`).
- (c) Temporarily commented out the `_skip_unpayable_at_head` call in
  `resume_deferred_secondary` and ran
  `uv run pytest -q tests/test_strategic_action_steps.py::test_deferred_secondary_skips_unpayable_first_responder_after_save_restore`:
  FAILED at `tests/test_strategic_action_steps.py:502` - `AssertionError: assert 'p2' in []`
  (tokenless head was not skipped). Restored; the three new tests passed (`3 passed in 1.34s`)
  and the full ticket QA above passed.

Open questions: none.

### Orchestrator close

- Code Review + Ponytail Review: APPROVE. Open NITs for the director (not fixed here): limit-window gate only at the submit entry, not inside `_finish_primary` (latent: no live primary effect opens a limit window mid-step); resumed deferred secondary does not auto-resolve free (Trade) respondents (pre-existing); `timing.py` module docstring still says it never imports a higher layer; no save round-trip test with `deferred_step_offers`.
