---
id: T-0765
title: Deferred strategy secondary - edge cases pinned by tests
status: open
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
