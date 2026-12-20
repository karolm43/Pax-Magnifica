---
id: T-0828
title: Compliance sweep and release gate row B report components whose text is unverified or changed
status: open
owner: builder
scope: backend
created: 2026-12-20
---

## Goal

The release gate ("card does what its text says") turns red when any official card, ability or leader has text
that was never verified or changed since verification, and names those components, so "green" means the game was
checked against the current card wording.

## Context

- Spec: `docs/plans/architecture-deepening.md` § "Phase 09". Depends on T-0827 (`src/audit/text_pins.py`,
  `docs/audit/text_pins.json`).
- `src/audit/compliance_sweep.py`: classes incl. `INLINE` (`:130`), `_classify` (`:1101-1141`), `collect(...)`.
- `src/audit/gate.py`: row B `_compliance_row(sweeps)` `:143-185` (counts `broken`/`untested`, offenders
  `f"{label} {row.component_id} - {row.severity}"` `:149-154`, `_capped` `:96-97`, red only for `RELEASE_SETS`
  `:179-182`); `_collect_sweeps` `:188-197`. Official decides the row; PAX column is informational (user decision
  2026-12-19).
- Generated reports are regenerated, never hand-edited: `uv run python -m src.audit.gate --write` writes
  `docs/audit/GATE.md`.

## Steps

1. `src/audit/compliance_sweep.py` - each sweep row also carries the pin state from `text_pins.check` for its key
   (`ok` / `unverified` / `text_changed`); keep the existing classes unchanged (a pin issue is a separate column,
   not a new class, so `broken`/`untested` counts do not move).
2. `src/audit/gate.py` - row B also counts `unverified` and `text_changed`; red if either > 0 in a release set;
   offenders name the key and the pin state; PAX counts shown, informational.
3. Tests: extend `tests/test_compliance_sweep.py` and `tests/test_gate.py` (pin issue surfaces; row B red on an
   official issue, not on a PAX-only one; offenders capped).
4. Regenerate `docs/audit/GATE.md` with `uv run python -m src.audit.gate --write`.

## Done when

- `GATE.md` row B shows the unverified / text-changed counts; with the T-0827 seed it is honest (red if any official
  component is unverified), and the offenders list names them.
- Existing `broken`/`untested` numbers unchanged.

## QA

```bash
uv run pytest -q tests/test_compliance_sweep.py tests/test_gate.py
uv run python -m src.audit.gate --write
uv run ruff check src/audit/compliance_sweep.py src/audit/gate.py tests/test_compliance_sweep.py tests/test_gate.py
uv run mypy src/audit/compliance_sweep.py src/audit/gate.py tests/test_compliance_sweep.py tests/test_gate.py
```

## Out of scope

- Re-verifying components; changing pin data except through regeneration.
- Rows A, C-F.
