---
id: T-0000
title: Template — replace id, title, status, owner, scope and date
status: open
owner: builder
scope: backend
created: 2026-12-02
---

## Goal

One paragraph in terms of what the player sees or does. No implementation talk.

## Context

- Rules: `docs/rules/R<NN>.md` §<section> — the source for every number and rule.
- Rulings: `docs/rules_tirules/<C_|F_|R_>.md` — the matching entries.
- Files to read: `src/core/<module>.py`, `frontend/src/<path>`, the guard that
  applies (`tests/test_actor_guard.py`, `test_flow_coverage.py`,
  `test_ruling_coverage.py`, `test_activity.py`).
- Assumptions: `⚠️ ASSUMPTION` — question for the user, if any.

## Steps

1. `<file>` — what changes and why.
2. `<file>` — what changes and why.
3. `<test file>` — the case that proves it.

A file this ticket creates is written `+<path>` (for example `+tests/test_new.py`); `## QA` may then name it.

## Done when

- Observable behaviour: <what the player sees>.
- Test: `<test name>` covers <case>.
- Guard: <which guard stays green and why>.

## QA

```bash
uv run pytest -q tests/<file>.py
uv run ruff check <changed>
uv run mypy <changed>
```

Frontend tickets instead:

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint <changed>
npx vitest --run <folder>
```

## Out of scope

- <Files or features the worker must not touch.>

<!-- Blocked only: add `## Question` with the exact decision needed; do not leave it in `## Result`. -->
<!-- One `## Result` per ticket; later rounds go under it as `### Attempt 2 — <reason>`. -->
