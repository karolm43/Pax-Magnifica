---
id: T-0127
title: Classify the strategy-window reaction-settings commit label
status: done
owner: builder
scope: backend
created: 2026-12-06
---

## Goal

The suite is green again: the commit label `reaction-settings:strategy-window:` added with the 8 s strategy-card
pause (commit `dc87aab4`, T-0106) is classified like the other reaction-settings labels, so the settle-label guard
passes.

## Context

- Failing guard: `tests/test_settle_label_classification.py::test_every_literal_label_is_classified`.
- Source: `src/api/routers/reaction_settings.py:54` emits `reaction-settings:strategy-window:`.
- Ticket of origin: `docs/tickets/T-0106-strategy-card-pause-shorter-and-informative.md`.
- Pure infrastructure: no game rule involved.

## Steps

1. Find how the existing `reaction-settings:*` labels are classified (the guard's table or the settle module it
   reads) and classify the new label the same way.
2. Run the guard.

## Done when

- `tests/test_settle_label_classification.py` passes; no other test changes.

## QA

```bash
uv run pytest -q tests/test_settle_label_classification.py
uv run ruff check <changed>
uv run mypy <changed>
```

## Out of scope

- Any behaviour change of the strategy-card pause; PAX files.

## Result

Changed files:

- `tests/test_settle_label_classification.py` — added `"reaction-settings:strategy-window:"` to
  `SETTLED`, next to the other `reaction-settings:*` prefixes (`quick:`, `watch`, `window:`). The
  label is not in `LIMITS_EXEMPT_LABELS`, so the full settlement classification is correct.
- `docs/tickets/T-0127-settle-label-for-strategy-window.md` — status + this result.

QA (run in this session):

- `uv run pytest -q tests/test_settle_label_classification.py` → 2 passed (was 1 failed before the fix).
- `uv run ruff check tests/test_settle_label_classification.py` → No issues found.
- `uv run mypy tests/test_settle_label_classification.py` → No issues found.
- `uv run pytest -q tests/test_tickets.py` → 3 passed (ticket format after the status change).

Skipped: no other QA needed — the change is one table entry and touches no runtime code.

Open questions: none.

