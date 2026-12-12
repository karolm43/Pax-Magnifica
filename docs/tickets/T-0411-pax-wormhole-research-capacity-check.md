---
id: T-0411
title: PAX Wormhole Research destruction opens the capacity check
status: done
owner: builder
scope: backend
created: 2026-12-12
---

## Goal

When PAX Wormhole Research (Against) makes a player destroy a carrier or other capacity ship, fighters and ground
forces that no longer fit are dealt with by the normal capacity check: excess ground forces in space are removed
(no "destroyed" triggers), excess fighters are destroyed (they do trigger "destroyed" effects).

## Context

- Ruling: `docs/rules_pax/C_agendas.md:624` (`wormhole-research/4`).
- Card: `assets/data/agendas/absol.json:545`.
- Code: `src/core/hooks/agendas_pax_5.py:849-859` `wh_destroy` calls `destroy_units` and ends; central check
  `src/core/capacity.py:282` `open_capacity_check` (reuse it; check how other "ship destroyed outside combat"
  paths call it - grep callers).
- Strict xfail to flip: `tests/test_pax_agendas_4.py:3251`
  (`test_pax_wormhole_research_against_capacity_causes`).

## Steps

1. `src/core/hooks/agendas_pax_5.py` - after the destruction, open the central capacity check for each affected
   system/player (one call path, same as the other non-combat destroy paths).
2. `tests/test_pax_agendas_4.py` - remove the xfail; the test must show the removed-vs-destroyed cause split.
3. Orchestrator at commit: drop the `todo` for `C_agendas/wormhole-research/4`.

## Done when

- Over-capacity units after the destruction are resolved by the capacity check with the ruled causes; Activity
  shows them (`tests/test_activity.py` stays green).

## QA

```bash
uv run pytest -q tests/test_pax_agendas_4.py tests/test_capacity.py tests/test_activity.py
uv run ruff check src/core/hooks/agendas_pax_5.py
uv run mypy src/core/hooks/agendas_pax_5.py
```

## Out of scope

- `src/core/capacity.py` behaviour changes (call it, do not change it).

## Result

- Changed files: `src/core/hooks/agendas_pax_5.py`, `tests/test_pax_agendas_4.py`, this ticket.
- `wh_destroy`: after `destroy_units`, for each affected position it runs the central
  capacity check - `capacity.remove_forced_excess` (forced removals, `UnitCause.REMOVED`),
  then if players still have excess it opens the `CAPACITY` window. Deviation from the
  literal `capacity.open_capacity_check` call, with reason: the hook fires DURING outcome
  resolution while the agenda `REACTION` window is open, and `open_capacity_check` returns
  the state unchanged while another window is open (verified empirically: pending window
  was `REACTION`, check was a no-op). So the check uses `open_capacity_check`'s own central
  parts plus `timing.interrupt` - the limit window suspends the reaction window (restored
  by `timing.close_window` on resolve) - exactly `reactions_combat._enforce_capacity_now`'s
  call for a ship destroyed outside combat. One limit window at a time; remaining systems
  are re-checked by `limits.enforce_limits` after the window closes.
- Test: strict xfail removed from `test_pax_wormhole_research_against_capacity_causes`.
  The capacity window is resolved before the remaining offers are answered (a limit window
  blocks other offers), then `_answer_all_single` finishes the agenda resolution. Asserts:
  carrier `UnitCause.DESTROYED`, `CAPACITY` window open for system 103, excess space
  infantry `UnitCause.REMOVED`, final `space_units == {dreadnought: 1, fighter: 1}`.
- Orchestrator at commit: drop the `todo` for `C_agendas/wormhole-research/4` (not touched here).

### Anti-vacuity

- Disabled the new loop in `wh_destroy` (edit tool) -> test RED:
  `assert state.pending_window is not None` failed at `tests/test_pax_agendas_4.py:3296`
  (`AssertionError: assert None is not None`), 1 failed.
- Restored the loop -> test GREEN: `1 passed`.
- Baseline before the fix: the strict xfail showed `1 xfailed` (same assertion inside).

### QA

- `uv run pytest -q tests/test_pax_agendas_4.py tests/test_capacity.py tests/test_activity.py`
  -> **235 passed** in 10.41s.
- `uv run ruff check src/core/hooks/agendas_pax_5.py` -> No issues found.
- `uv run mypy src/core/hooks/agendas_pax_5.py` -> No issues found.
- Skipped: full suite (parallel builders; ticket QA only).
- Open questions: none.

### Attempt 2

Reviewer (SubQ) CHANGES_REQUESTED addressed:

- BLOCKER fixed by removing the in-hook capacity code: `timing.interrupt` inside
  `wh_destroy` ran before `accept_offer`'s `_advance_window`, which returns early while a
  limit window is pending; after `resolve_capacity` the restored REACTION window stayed
  on the responder with no offers left -> agenda deadlock. The hook's capacity loop, its
  imports (`capacity`, `timing`, `WindowType`) and the copied `_enforce_capacity_now`
  logic are gone. Production change is now docstring-only: the central path already does
  the work - `step_settle._apply_rules` -> `limits.enforce_limits` ->
  `capacity.open_capacity_check` on the commit that closes the reaction window.
  This is a test-only behavioural fix (the production behaviour already existed in the
  settle path; the xfail test was asserting it at the wrong layer).
- Test rewritten through the real commit path: every offer answer is followed by
  `step_settle.settle_step(..., "agenda:resolve")`. Asserts: carrier `DESTROYED`,
  `CAPACITY` window opens for system 103 (responder p1) after the last offer's settle,
  excess space infantry `REMOVED`, no stuck window (`pending_window`/`suspended_window`
  None, no pending offers), and `agenda_phase.continue_agenda` reaches the next agenda
  step (`AgendaStep.REVEAL`).

#### Anti-vacuity (attempt 2)

- Hook destruction disabled (`destroyed = 0` TEMP in `wh_destroy`, edit tool) -> RED:
  `assert causes.get("carrier") is UnitCause.DESTROYED` failed at
  `tests/test_pax_agendas_4.py:3328` (`assert None is <UnitCause.DESTROYED: 'destroyed'>`).
  Restored.
- Central settle bypassed (`settle` returns state unchanged TEMP in the test) -> RED:
  `assert state.pending_window is not None` failed at
  `tests/test_pax_agendas_4.py:3333`. Restored.
- Restored -> targeted test GREEN (`1 passed`).

#### QA (attempt 2)

- `uv run pytest -q tests/test_pax_agendas_4.py tests/test_capacity.py tests/test_activity.py`
  -> **235 passed** in 9.64s.
- `uv run ruff check src/core/hooks/agendas_pax_5.py` -> No issues found.
- `uv run mypy src/core/hooks/agendas_pax_5.py` -> No issues found.
- Skipped: full suite (parallel builders; ticket QA only).
- Open questions: none. Orchestrator at commit: drop the `todo` for
  `C_agendas/wormhole-research/4`.
