---
id: T-0509
title: Imperial secondary deferred behind Custodia Vigilia goes through the timing API, with a declined-Favour test
status: done
owner: builder
scope: backend
created: 2026-12-14
---

## Goal

When a rival scores with Imperial and Custodia Vigilia's Favour is offered first, the Imperial secondary waits until the
Favour is resolved (T-0447). That wait is stored by writing the suspended window directly instead of through the timing
module, so the window-invariant check flags a legal state and one path (Favour declined + a queued secondary) has no
test. A player who declines the Favour must still get the Imperial secondary normally. This ticket routes the deferral
through the timing API and proves the declined path.

## Context

- T-0447 result notes: `docs/tickets/T-0447-*.md:118-130` - "The deferred secondary reuses `suspended_window`, whose
  `timing.py` invariant text describes limit windows only; transiently ... `window_invariant_violations` would flag it";
  "In the deferred case `_auto_resolve_free` does not run at secondary-open"; step-offer snapshot
  "`strategic_action.py:238` takes every pending offer" (`docs/tickets/QUEUE.md:213-218`).
- Code: `src/core/strategy_cards/imperial.py`, `src/core/strategic_action.py` (~`:238`), `src/core/timing.py:127-160`
  (`set_pending_window`, `suspended_window`, `window_invariant_violations`).
- Tests: `tests/test_strategy_diplomacy_politics_imperial.py`, `tests/factions/test_flows_planets.py` (Custodia
  Vigilia flow, T-0447).

## Steps

1. `src/core/timing.py` - a named helper to park / restore a deferred secondary window (or generalise the
   `suspended_window` invariant to cover it) so `window_invariant_violations` accepts the deferred state.
2. `src/core/strategy_cards/imperial.py` / `src/core/strategic_action.py` - use that helper instead of writing
   `suspended_window` directly; the step-offer snapshot at `strategic_action.py:~238` takes only the offers of this step.
3. `tests/test_strategy_diplomacy_politics_imperial.py` - (a) Favour declined -> secondary opens for every other player
   in order; (b) Favour accepted -> same; (c) `window_invariant_violations` is empty at every step of both.

## Done when

- No direct write to `suspended_window` outside `timing.py`; invariant check clean during the deferral.
- Tests (a)-(c) pass; (c) fails with the old direct write restored (Anti-vacuity).

## QA

```bash
uv run pytest -q tests/test_strategy_diplomacy_politics_imperial.py tests/factions/test_flows_planets.py tests/test_timing*.py tests/test_secondary_queue.py
uv run ruff check src/core/timing.py src/core/strategy_cards/imperial.py src/core/strategic_action.py
uv run mypy src/core/timing.py src/core/strategy_cards/imperial.py src/core/strategic_action.py
```

## Out of scope

- Other strategy cards, frontend, Custodia Vigilia's own text.

## Result

Changed files (only the in-scope ones; `src/core/strategy_cards/imperial.py` needed no change -
T-0447 already fires `IMPERIAL_VICTORY_POINT` with `open_window=False`):

- `src/core/timing.py` - new public helpers `park_deferred_secondary` / `restore_deferred_secondary`:
  the single writer of the deferred-secondary stack shape. A parked `STRATEGY_SECONDARY` carries a
  `deferred_behind_reaction` context marker (stripped on restore by `set_pending_window(None)` and
  `close_window`), and `window_invariant_violations` accepts exactly that sanctioned shape - a
  secondary suspended behind a REACTION window without the marker (a direct write) is still a
  violation. The limit-window shape is unchanged.
- `src/core/strategic_action.py` - `_finish_primary` now parks the deferred secondary via
  `timing.park_deferred_secondary` instead of assigning `suspended_window` directly (no
  `.suspended_window =` writes remain outside `timing.py` in `src/`). The step-offer snapshot now
  takes only this step sequence's offers: `submit_primary_step` records the offers pending before
  the first step in the draft baseline (`_step_offer_baseline`, recorded at first submission -
  not in `_begin_steps`, because an empty draft is how `declared_strategic_action` recognises an
  announced strategic action; a baseline there hid its pause, caught by `test_reaction_pause.py`
  during QA). Without a baseline (no-step cards, older saves) the previous behaviour is kept.
  `step_options` hides the baseline key from the owner's draft view.
- `tests/test_strategy_diplomacy_politics_imperial.py` - new tests: (a) Favour answered without a
  strategy-pool token (see open question) with a queued "Don't follow" from p3 ->
  secondary opens for p2, p3 in order and the queued pass applies; (b) Favour accepted into the
  strategy pool -> same order, holder pays the gained token; (c) `window_invariant_violations`
  asserted empty at every step of both, plus a focused test that the same stack without the
  deferred marker is flagged; plus a snapshot test (a pre-existing pending offer does not defer
  the secondary).

QA (this session; the `tests/test_timing*.py` glob expanded by hand):

- `uv run pytest -q tests/test_strategy_diplomacy_politics_imperial.py tests/factions/test_flows_planets.py tests/test_timing.py tests/test_timing_emissions.py tests/test_timing_reach.py tests/test_timing_spec.py tests/test_timing_spec_mapping.py tests/test_timing_spec_props.py tests/test_timing_view.py tests/test_secondary_queue.py tests/test_reaction_pause.py tests/engine/test_legal_windows.py`
  -> `234 passed in 24.95s` (plus `tests/test_state_invariants.py` green in a follow-up targeted run, 29 passed together with the imperial file)
- `uv run ruff check src/core/timing.py src/core/strategy_cards/imperial.py src/core/strategic_action.py`
  -> `Ruff: No issues found` (also clean on the test file)
- `uv run mypy src/core/timing.py src/core/strategy_cards/imperial.py src/core/strategic_action.py`
  -> `mypy: No issues found` (also clean on the test file)

### Anti-vacuity

- Restored the old direct write (`opened.suspended_window = secondary_window`, via edit) in place
  of `park_deferred_secondary`, keeping the new invariant: the (a), (b) and (c) tests FAILED -
  `tests/test_strategy_diplomacy_politics_imperial.py:249: AssertionError` in `_healthy` ("left
  contains one more item: 'suspended_window is set but pending_window is not a limit window or a
  reaction window over a parked deferred secondary'"). Restored the helper call: all green again
  in the QA runs above.
- Snapshot: temporarily forced `baseline = None` in `_finish_primary` (ignoring the recorded
  baseline): `test_imperial_secondary_not_deferred_by_pre_existing_offer` FAILED -
  `AssertionError: assert 'REACTION' == 'STRATEGY_SECONDARY'` at line 380 (the pre-existing offer
  deferred the secondary again). Restored: green.

Open questions / notes for the reviewer:

- "Favour declined" (test a): the Custodian's Favour offer is a mandatory `decide` offer - the
  holder must choose pools, and `triggers.decline_offer` raises "This decision is mandatory"
  (verified in-session; also asserted in the test). Making it declinable would change the Custodia
  Vigilia hook, which is out of this ticket's scope. Test (a) therefore answers it with both
  tokens into tactical/fleet (no strategy token gained) - the legal end state of "declined for
  the secondary" - and proves the secondary opens in order with the queued pass applied. If the
  director wants a literal decline path, that is a separate ticket on the hook.
- `timing.interrupt` still no-ops while anything is suspended (pre-existing QUEUE nit): a limit
  window during the Favour REACTION window would be dropped. Unreachable today (only Sabotage
  plays in an open window) and out of this ticket's steps; noted, not changed.
- Backend restart is needed for manual play to pick up the change.
