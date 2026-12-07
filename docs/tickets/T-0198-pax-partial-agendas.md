---
id: T-0198
title: PAX partial agendas - Minister of Antiquities, Minister of Policy, Search Warrant, Shared Research
status: open
owner: builder
scope: backend
created: 2026-12-07
---

## Goal

The four Absol agendas that are `partial` today do everything their cards say, with every choice popping up for
the right player.

## Context

- Rulings: `docs/rules_pax/C_agendas.md` `## Minister of Antiquities`, `## Minister of Policy`, `## Search Warrant`,
  `## Shared Research`. Cards: `assets/data/agendas/absol.json`.
- Declared partials: `src/core/hooks/agendas_pax_2.py:177-182` (Antiquities: draw a relic instead of scoring),
  `:433-438` (Policy: status-phase action-card deal needs a peek inside `status_phase._deal`),
  `src/core/hooks/agendas_pax_3.py:840-845` (Search Warrant: hand a discarded secret to a token holder),
  `:969-974` (Shared Research: several frontier tokens and the frontier-token movement exception).
- Lane A, after T-0197 and T-0189 (T-0189 owns `status_phase.py` first).

## Steps

1. Each missing clause through the central point it touches (status-phase deal hook, relic draw, secret hand-over,
   exploration of frontier tokens), no `if card ==` in core; numbers from the card text.
2. Remove the `declare_partial` of each finished card; `uv run python -m src.audit.pax_coverage --write`.
3. Tests: units in `tests/test_pax_agendas_2.py` / `test_pax_agendas_3.py`; API flows in
   `tests/factions/test_flows_absol.py`; Activity lines (append only in `tests/test_activity.py`).

## Done when

- The four cards are `coded`; flows green.

## QA

```bash
uv run pytest -q tests/test_pax_agendas_2.py tests/test_pax_agendas_3.py tests/factions/test_flows_absol.py tests/test_status_phase.py tests/test_activity.py tests/test_tickets.py
uv run ruff check src/core/hooks/agendas_pax_2.py src/core/hooks/agendas_pax_3.py src/core/status_phase.py
uv run mypy src/core/hooks/agendas_pax_2.py src/core/hooks/agendas_pax_3.py src/core/status_phase.py
```

## Out of scope

- `frontend/**` (any window these need is listed in the Result for phase 5).
