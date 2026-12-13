---
id: T-0452
title: Flow scenario coverage is counted per content set
status: open
owner: builder
scope: backend
created: 2026-12-13
---

## Goal

"Tested" in the PAX content set means a scenario actually ran that card with its PAX text. Today one scenario in
the official set also marks the PAX card as tested, even when the PAX text differs (259 PAX-changed components),
so the PAX row of the gate looks better than the truth.

## Context

- `@covers`: `tests/factions/flow_harness.py:48` (`COVERS_ATTR`), `:62-69` (`covers(*component_keys)`); key shape
  `"<category>:<id>"` (`:9`). PAX runs are `Flow(..., pax=True)` (`flow_harness.py:141`) with a `pax_registry`
  fixture (example `tests/factions/test_flows_agendas.py:25-32`; per-set pairs `:121-127` PAX vs `:157-164`
  official; `tests/factions/test_flows_unit_upgrades.py:425-435`).
- Guard: `tests/factions/test_flow_coverage.py:73-80` `scenario_covers()` unions all keys into one set.
- Sweep: `src/audit/compliance_sweep.py:292-296` reads the guard; credits both sets at `:1030-1032` and
  `flow=component.key in covers` at `:1074`.
- Same-text check already exists: `src/audit/component_windows.py:716-724` (`same_as_official`) and
  `src/audit/text_vs_code.py:1348-1362`. Reuse it; if it has to be shared, move it into one helper in `src/audit/`
  and import it from both - never a third copy.
- Rule after this ticket:
  - official set: credited by unprefixed keys only;
  - PAX set: credited by `pax:<category>:<id>` keys, and by unprefixed keys only when the component's PAX text is
    identical to the official one (or the component is official-only data the PAX set inherits unchanged).

## Steps

1. `tests/factions/flow_harness.py` - `covers` accepts `pax:<category>:<id>`; document it in the module docstring.
2. `tests/factions/test_flow_coverage.py` - `scenario_covers()` returns keys per set; catalog validation strips
   `pax:` and checks the id against the PAX catalog. New guard test: a scenario whose body builds
   `Flow(..., pax=True)` must carry at least one `pax:` key (AST check, like the other guard tests in the file).
3. Relabel: every scenario under `tests/factions/test_flows_*.py` that runs with `pax=True` gets `pax:` keys
   (grep `pax=True`). A scenario that is parametrised over both sets lists both keys. Keys only; no scenario
   logic changes.
4. `src/audit/compliance_sweep.py` - apply the rule above in `collect()` (`:1030-1032`, `:1074`).
5. `tests/test_compliance_sweep.py` - cases: a PAX-changed component covered only by an official scenario is
   `untested` in PAX; the same with a `pax:` key is `ok`; an identical-text component covered by an official key
   is `ok` in both sets.
6. Run both `--write` commands locally; list the new PAX untested components in `## Result` (expected to rise -
   that is the point). Do not stage the generated files.

## Done when

- The guard rejects a PAX scenario without a `pax:` key; all relabelled scenarios pass unchanged.
- PAX row B counts only PAX-text scenarios (or identical text); the untested list is in `## Result`.
- `### Anti-vacuity`: the sweep cases of step 5 fail with step 4 reverted.

## QA

```bash
uv run pytest -q tests/factions/test_flow_coverage.py tests/test_compliance_sweep.py tests/test_gate.py
uv run pytest -q -n auto --dist worksteal tests/factions
uv run python -m src.audit.compliance_sweep --write
uv run python -m src.audit.gate --write
uv run ruff check tests/factions src/audit/compliance_sweep.py tests/test_compliance_sweep.py
uv run mypy tests/factions src/audit/compliance_sweep.py tests/test_compliance_sweep.py
```

## Out of scope

- Writing new scenarios for the newly untested PAX components (the director tickets them from `## Result`).
- `@pax_ruling` credit (T-0453), objectives and superseded ids (T-0451).
