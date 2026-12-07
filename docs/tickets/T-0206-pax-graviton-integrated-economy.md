---
id: T-0206
title: Graviton Laser System planetary-shield sustain and Integrated Economy adjacent placement
status: open
owner: builder
scope: backend
created: 2026-12-07
---

## Goal

With PAX Graviton Laser System, units with PLANETARY SHIELD gain SUSTAIN DAMAGE and may cancel hits against any of
your units in the same system; with PAX Integrated Economy, for every 2 of your structures on the board one produced
unit may be placed in an adjacent system that contains your units.

## Context

- Rulings: `docs/rules_pax/C_technology.md#Graviton Laser System` ([C] any hit against any of your units in that
  system), `#Integrated Economy` ([C] floor(structures/2) units, adjacent to the producing system, systems with your
  units).
- Gaps: `src/core/hooks/technologies_pax.py:239-243` (no structure hit-assignment model),
  `:1332-1337` (no production-window placement field). Central points: `src/core/battle.py` hit assignment,
  `src/core/production.py` placement.
- Lane D, after T-0205 (shares `battle.py`), before T-0207 (shares `production.py`).

## Steps

1. Graviton: a sustain option for planetary-shield units in the hit assignment (central, hook-driven).
2. Integrated Economy: a placement field in the production window plan (`production.produce`), validated by the count.
3. Remove both `declare_partial`; regenerate `docs/PAX_COVERAGE.md`; tests in `tests/test_pax_tech_generic_a.py`,
   `tests/test_pax_tech_generic_b.py`; the window data the UI needs is listed in the Result for phase 5.

## Done when

- Both `coded`; tests green.

## QA

```bash
uv run pytest -q tests/test_pax_tech_generic_a.py tests/test_pax_tech_generic_b.py tests/test_battle.py tests/test_production.py tests/test_tickets.py
uv run ruff check src/core/hooks/technologies_pax.py src/core/battle.py src/core/production.py
uv run mypy src/core/hooks/technologies_pax.py src/core/battle.py src/core/production.py
```

## Out of scope

- `frontend/**` (the production window and hit-assignment UI for these go to phase 5).
