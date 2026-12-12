---
id: T-0430
title: API flow scenarios for every untested agenda (official + PAX)
status: open
owner: builder
scope: backend
created: 2026-12-12
---

## Goal

Every agenda the release gate lists as "untested" (6 official, 14 PAX) is resolved once in a real agenda phase
through the API: revealed, voted, outcome resolved, and its lasting effect (law) or one-time effect (directive)
observed later in play where the text says so, with Activity entries.

## Context

- List: `uv run python -m src.audit.compliance_sweep` -> `## Untested` -> `### agendas` of both content sets.
  Official today: conscription (Regulated Conscription), incentive (Incentive Program), minister_antiquities,
  minister_sciences, rep_govt (Representative Government), unconventional (Unconventional Measures).
- Harness: `tests/factions/flow_harness.py` (`Flow`, `covers`); the agenda flow helpers used by existing
  scenarios (grep `agenda` in `tests/factions/test_flows_*.py` and `tests/test_agenda_phase*.py` for how a test
  stacks the agenda deck and drives `/agenda/*` routes). Key: `@covers("agendas:<id>")`.
- Rules: `docs/rules/R51.md`, `docs/rules_tirules/C_agendas.md`, `docs/rules_pax/C_agendas.md`; numbers from
  `assets/`. Laws must be shown working at the moment they matter (e.g. Regulated Conscription on the next
  production, Minister of Sciences on the next research, Representative Government on the next vote).
- Failures: strict xfail with reason, no `src/` change, list in `## Result`.

## Steps

1. `+tests/factions/test_flows_agendas.py` - one scenario per id (official + PAX), `@covers("agendas:<id>")`.
2. Re-run sweep and gate with `--write`; new counts in `## Result`.

## Done when

- `### agendas` gone from `## Untested` in both sets, or each leftover has a strict xfail listed in `## Result`.

## QA

```bash
uv run pytest -q tests/factions/test_flows_agendas.py tests/factions/test_flow_coverage.py tests/test_activity.py
uv run python -m src.audit.compliance_sweep --write
uv run python -m src.audit.gate --write
uv run ruff check tests/factions/test_flows_agendas.py
uv run mypy tests/factions/test_flows_agendas.py
```

## Out of scope

- `src/` changes; the Galactic Crisis Pact exclusivity conflict (separate decision).
