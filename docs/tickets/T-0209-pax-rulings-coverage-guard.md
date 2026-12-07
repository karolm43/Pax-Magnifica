---
id: T-0209
title: PAX rulings coverage guard - every point has a test or an explicit status
status: open
owner: builder
scope: backend
created: 2026-12-07
---

## Goal

Like the tirules guard, every in-force point of `docs/rules_pax/*.md` ([A], [B], [C], [U]) has a test that cites it or
an explicit status, and every `src` token resolves; a new or changed point without coverage fails the suite.

## Context

- Promised in `docs/rules_pax/README.md` "## Coverage" (after the pilot, T-0185). Model: `tests/test_ruling_coverage.py`
  and `tests/rulings_status.json` for `docs/rules_tirules/`; `uv run python -m tests.rulings <area>` previews a contract.
- The corpus: 10 files, ~1150 points (`66e2c416` and the relics pilot). Point ids: derive stable ids from file +
  heading + index (or add explicit ids) - decide and document in the README.
- Lane D, last (after the fix tickets have added their tests, so the initial status file is small).

## Steps

1. A parser for `docs/rules_pax` points (class, text, src tokens) and a resolver for every src token kind (card,
   tirules heading, rules section, ticket, user date, absol-faq heading).
2. `+tests/test_pax_ruling_coverage.py`: every in-force point is cited by a test (`@pax_ruling("<id>")` marker or
   similar) or listed in `tests/pax_rulings_status.json` with a status (`covered-by-flow`, `not-engine`, `todo`).
3. Seed the status file honestly (`todo` where no test exists) and report the counts; README "Coverage" updated.

## Done when

- The guard runs green with an honest status file; a deliberately broken src fails it (shown in the Result).

## QA

```bash
uv run pytest -q tests/test_pax_ruling_coverage.py tests/test_ruling_coverage.py tests/test_tickets.py
uv run ruff check tests/test_pax_ruling_coverage.py
uv run mypy tests/test_pax_ruling_coverage.py
```

## Out of scope

- Writing the missing tests themselves (they stay `todo` for later tickets).
