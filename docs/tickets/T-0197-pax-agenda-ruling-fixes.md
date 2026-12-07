---
id: T-0197
title: PAX agenda ruling fixes - Affirmation, Research Grant, Mutiny, Arms Reduction
status: open
owner: builder
scope: backend
created: 2026-12-07
---

## Goal

Four Absol agendas resolve the way our rulings say: Affirmation of Divine Right "Against" still lets the Imperial
player on Mecatol Rex draw a secret objective; Research Grant Reallocation is a normal research; Mutiny counts only
real voters; Arms Reduction "Against" places ships even without a research.

## Context

- Rulings: `docs/rules_pax/C_agendas.md` - `## Affirmation of Divine Right` ([A] absol-faq: the secret objective
  is still drawn; supersedes the T-0126 decision), `## Research Grant Reallocation` ([A] tirules
  `R_technology.md`: research requires prerequisites, usual skips, no cost; supersedes T-0122 "free gain"),
  `## Mutiny`, `## Arms Reduction` ([U] user 2026-12-07: places 1 dreadnought or 2 cruisers even without research).
- Engine gaps: `src/core/strategy_cards/imperial.py:76-90` (blocked branch grants nothing),
  `src/core/hooks/agendas_pax.py:524-551` (`:535` free grant), `src/core/hooks/agendas_pax_1.py:979` (Mutiny compares
  against every player), `src/core/hooks/agendas_pax_1.py:481-490`, `:503-510`, `:552-557` (placement chained to
  research).
- Lane A, after T-0189 (shares `agendas_pax.py`).

## Steps

1. Imperial: when the Mecatol point is blocked, the primary draws a secret objective (same path as without
   Mecatol); `mecatolVPBlocked` stays.
2. Research Grant: the elected player researches through `technology.plan_research`/`apply_research` with skips
   (`technology.skip_choices`), no resource cost; the other top voter's 2 TG per prerequisite stays.
3. Mutiny: "all players voted For" = every player who cast votes or abstained, never players unable to vote.
4. Arms Reduction Against: the placement is its own step after an optional research.
5. Tests: units in `tests/test_pax_agendas_0.py` / `test_pax_agendas_1.py`; an API flow per card in
   `tests/factions/test_flows_absol.py`; R51 §51.10/§51.11 lines corrected.

## Done when

- The four behaviours match the rulings; tests green; R51 updated.

## QA

```bash
uv run pytest -q tests/test_pax_agendas_0.py tests/test_pax_agendas_1.py tests/factions/test_flows_absol.py tests/test_activity.py tests/test_tickets.py
uv run ruff check src/core/strategy_cards/imperial.py src/core/hooks/agendas_pax.py src/core/hooks/agendas_pax_1.py
uv run mypy src/core/strategy_cards/imperial.py src/core/hooks/agendas_pax.py src/core/hooks/agendas_pax_1.py
```

## Out of scope

- The ministers and partial cards (T-0198), `frontend/**`.
