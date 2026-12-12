---
id: T-0432
title: API flow scenarios for untested technologies and unit upgrades
status: open
owner: builder
scope: backend
created: 2026-12-12
---

## Goal

Every technology (7) and unit upgrade (8) the gate lists as "untested" is shown working in a real flow: an
offered ability is offered and used at its moment; a passive one changes the outcome it should (cost, capacity,
combat, production, move) in a scenario driven through the API.

## Context

- List: `uv run python -m src.audit.compliance_sweep` -> `## Untested` -> `### technologies`, `### units`, both
  content sets. Official today - technologies: bs (Bio-Stims), dxa (Dacxive Animators), inf2 (Infantry II),
  md_c1 (Magen Defense Grid Ω), sd2 (Space Dock II), ws (War Sun), x89 (X-89 Bacterial Weapon Ω); units:
  argent_destroyer2, crimson_destroyer2, l1z1x_dreadnought2, mahact_infantry2, muaat_warsun2, naalu_fighter2,
  nomad_flagship2, sardakk_dreadnought2.
- Patterns: `tests/factions/test_flows_generic_tech.py` (T-0308) for technologies; faction unit upgrades can live
  in the faction's own `tests/factions/test_flows_<faction>.py` or one new file. Keys:
  `@covers("technologies:<id>")`, `@covers("units:<id>")` - confirm the prefixes in `src/audit/compliance_sweep.py`.
- Known open item: Space Dock II text vs corpus (`space-dock-ii/1` strict xfail, "eight" per T-0417) - assert the
  card text from `assets/`, keep that xfail as is.
- Numbers from `assets/` via the registry; rules `docs/rules/R<NN>.md` for the matching section.
- Failures: strict xfail with reason, no `src/` change, list in `## Result`.

## Steps

1. `tests/factions/test_flows_generic_tech.py` - the 7 technologies.
2. `+tests/factions/test_flows_unit_upgrades.py` - the 8 unit upgrades (official + PAX ids).
3. Re-run sweep and gate with `--write`; counts in `## Result`.

## Done when

- Both categories leave `## Untested` in both sets, or each leftover has a strict xfail in `## Result`.

## QA

```bash
uv run pytest -q tests/factions/test_flows_generic_tech.py tests/factions/test_flows_unit_upgrades.py tests/factions/test_flow_coverage.py tests/test_activity.py
uv run python -m src.audit.compliance_sweep --write
uv run python -m src.audit.gate --write
uv run ruff check tests/factions
uv run mypy tests/factions/test_flows_generic_tech.py tests/factions/test_flows_unit_upgrades.py
```

## Out of scope

- `src/` changes; T-0429..T-0431 categories.
