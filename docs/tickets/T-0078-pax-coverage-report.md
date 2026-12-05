---
id: T-0078
title: PAX coverage report and per-card coded status
status: open
owner: builder
scope: backend
created: 2026-12-05
---

## Goal

The user and the agents can see at a glance which PAX cards already work and which do not, and the game can
mark a PAX card that is not coded yet so nobody plays it believing it is automated.

## Context

- Rules: `docs/rules/R67.md` §67.8 (definition of a finished card).
- Existing report pattern: `src/audit/hook_coverage.py --write` and `src/audit/timing_catalog.py --write`
  (regenerated files, never edited by hand).
- Depends on T-0075 (`assets/config/pax.json`) and T-0077 (`inherit_official` flag). Read both `## Result`.
- Change classes from the plan (`docs/plans/pax-dodatek-plan.md` chapter 1 table): numbers only / official text
  plus a condition or effect / partly changed / mostly new / no official counterpart. Compute them from the text
  diff of `assets/data` official vs PAX entry; the split is approximate, say so in the report header.

## Steps

1. `src/audit/pax_coverage.py` (new) — for every card in `pax.json`: category, chosen source, change class,
   status: `coded` (a PAX hook/effect exists), `inherits-official` (flag set, no delta yet), `text-only`
   (nothing coded), `official` (choice O). `--write` writes `docs/PAX_COVERAGE.md`, sorted by stage P3-P7.
2. Per-card status into the web-data document (one field per PAX component, e.g. `pax_status`), so the
   frontend (T-0080) can show a "not automated yet" marker. Only in PAX games.
3. `tests/test_pax_coverage.py` — report generation is deterministic; a card with a fake PAX hook counts as
   `coded`; the 12 numbers-only cards are listed as such; an official game has no `pax_status` field.

## Done when

- `uv run python -m src.audit.pax_coverage --write` produces `docs/PAX_COVERAGE.md` with all ~224 items plus relics.
- The report names the numbers-only cards (input for the next ticket).
- Tests pass.

## QA

```bash
uv run python -m src.audit.pax_coverage --write
uv run pytest -q tests/test_pax_coverage.py tests/test_pax_content_set.py
uv run ruff check src tests
uv run mypy src tests
```

## Out of scope

- Coding cards, frontend rendering of the marker (T-0080), `docs/rules/*`.
