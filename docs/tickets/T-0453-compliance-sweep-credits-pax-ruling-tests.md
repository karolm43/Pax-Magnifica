---
id: T-0453
title: Compliance sweep credits PAX ruling tests in the PAX content set
status: open
owner: builder
scope: backend
created: 2026-12-13
---

## Goal

A PAX card whose PAX rulings are tested (`@pax_ruling`) counts as tested in the PAX row of the gate. Today the
sweep ignores those tests, so after per-set coverage (T-0452) PAX cards with good ruling tests would still show
as untested.

## Context

- `@pax_ruling`: `tests/test_pax_ruling_coverage.py:95-103`; marks and statuses `:399-415`; status file
  `tests/pax_rulings_status.json`; corpus `docs/rules_pax/` (`:60`).
- Sweep today: official `@ruling` marks only (`src/audit/compliance_sweep.py:300-304` -> `tests/test_ruling_coverage.py:69-80`),
  mapped through `_ruling_prefixes(registry)` (`:376-397`) and `_named_by` (`:400-413`). PAX marks feed only the
  corpus counts (`pax_corpus()` `:364-373`, report `:1291-1294`).
- A status (`covered-by-flow`, `todo`, `not-engine`) is not a test and gives no credit.
- Precedent for the mapping: `section_components(registry, stem)` for `CARD_FILES` stems
  (`tests/rulings.py:155-164`); the PAX sections live in `docs/rules_pax/C_*.md` / `F_*.md` / `R_*.md`.
- Example to prove: `explores:aw1` has `@pax_ruling` tests (`tests/test_pax_exploration.py:190-247`).

## Steps

1. `src/audit/compliance_sweep.py` - read the `@pax_ruling` marks (reuse the reader in
   `tests/test_pax_ruling_coverage.py`, do not re-parse) and map their section ids to PAX components the same way
   official marks are mapped; credit them in the PAX set only.
2. `tests/test_compliance_sweep.py` - cases: `explores:aw1` is credited in PAX by its `@pax_ruling` test; the same
   mark gives no credit in the official set; a `covered-by-flow` status alone gives no credit.
3. Run both `--write` commands locally; put the PAX row B counts before/after in `## Result`; do not stage the
   generated files.

## Done when

- PAX components named by a `@pax_ruling` test are `ok` in PAX; official counts are unchanged.
- `### Anti-vacuity`: the step-2 cases fail with step 1 reverted.

## QA

```bash
uv run pytest -q tests/test_compliance_sweep.py tests/test_pax_ruling_coverage.py tests/test_gate.py
uv run python -m src.audit.compliance_sweep --write
uv run python -m src.audit.gate --write
uv run ruff check src/audit/compliance_sweep.py tests/test_compliance_sweep.py
uv run mypy src/audit/compliance_sweep.py tests/test_compliance_sweep.py
```

## Out of scope

- Writing PAX tests; `tests/pax_rulings_status.json` edits; the per-set `@covers` rule (T-0452).
