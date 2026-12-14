---
id: T-0509
title: Imperial secondary deferred behind Custodia Vigilia goes through the timing API, with a declined-Favour test
status: open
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
