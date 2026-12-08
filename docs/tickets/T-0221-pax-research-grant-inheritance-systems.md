---
id: T-0221
title: PAX Research Grant Reallocation lets the elected player use Inheritance Systems
status: done
owner: builder
scope: backend
created: 2026-12-08
---

## Goal

In a PAX game, the player elected by Research Grant Reallocation may skip prerequisites with Inheritance Systems
(L1Z1X), paying that technology's own price (exhaust + 2 resources) as usual. The research itself stays free.

## Context

- User decision 2026-12-08 (final): Inheritance Systems may be used during this research.
- Card: `assets/data/agendas/absol.json:470` ("The elected player researches any 1 non-faction technology. ...").
  Inheritance Systems: `assets/data/technologies/pok.json:868`.
- Rulings: `docs/rules_tirules/F_lizix.md:31,34,35` (the skip price is paid in addition to and separately from
  other costs) supports the decision. Today's opposite reading: `docs/rules_pax/C_agendas.md:537,539`,
  `docs/rules/R51.md:165-167`, ticket T-0197.
- Engine today: `src/core/hooks/agendas_pax.py:545-551` (`_pays_for_a_skip` rejection), `:571-581` (`paid_skips`
  blanked, paid-only techs locked); payment path `src/core/technology.py:1271-1278`; research gate
  `src/core/research_offer.py:216-253`.
- Payment: the 2 resources are paid through the normal research payment (planets / trade goods, central
  `payment` point). A player who cannot pay keeps the technology locked.

## Steps

1. `src/core/hooks/agendas_pax.py` — drop the paid-skip rejection; keep `paid_skips` in the window; lock a
   technology only when no affordable skip reaches it. Cost of the research itself stays 0.
2. `docs/rules_pax/C_agendas.md` — replace the point at :539 with a `[U]` point (`src: ...; user 2026-12-08`),
   same position so ids do not shift; reword :537 ("the research costs nothing; a skip's own price is paid").
   `docs/rules/R51.md` §51.7 — same.
3. `tests/test_pax_agendas_0.py` — invert the case at :953-999 (skip allowed, Inheritance Systems exhausted, 2
   resources paid) and add "cannot pay 2 resources → still locked". Cite `@pax_ruling` and update
   `tests/pax_rulings_status.json`.
4. `tests/factions/test_flows_absol.py` — API flow: elected L1Z1X player researches with the skip.

## Done when

- The elected player can pick a technology they lack prerequisites for, by exhausting Inheritance Systems and
  paying 2 resources; without the means the technology stays locked.
- Tests above green; `tests/test_pax_ruling_coverage.py` green.

## QA

```bash
uv run pytest -q tests/test_pax_agendas_0.py tests/factions/test_flows_absol.py tests/test_pax_ruling_coverage.py tests/test_tickets.py
uv run ruff check src/core/hooks/agendas_pax.py tests/test_pax_agendas_0.py tests/factions/test_flows_absol.py
uv run mypy src/core/hooks/agendas_pax.py tests/test_pax_agendas_0.py
```

## Out of scope

- The decline question (`C_agendas.md:541`), other agendas, `research_offer.py`, `frontend/**`.

## Result

### Changed files

- `src/core/hooks/agendas_pax.py` — removed the `_pays_for_a_skip` rejection from
  `grant_reallocation`; `_grant_tree` keeps `paid_skips` in the window and locks a row only when no
  free or affordable paid skip reaches it (`_affordable_paid_skips` probes with every ready planet +
  spendable trade good, so `plan_research` still validates the exact payment the player sends).
- `docs/rules_pax/C_agendas.md` — point 2 replaced in place with `[U]` (user 2026-12-08,
  `F_lizix.md#Inheritance Systems`, T-0221); point 1 reworded ("the research itself costs no
  resources"). IDs unchanged.
- `docs/rules/R51.md` §51.7 — Research Grant Allocation paragraph: paid skip allowed, research free,
  skip's price separate.
- `tests/test_pax_agendas_0.py` — old rejection test inverted into two: the paid skip is offered and
  paid (card exhausted, 2 TG spent, no planet), and an unaffordable skip leaves the row locked and
  the accept at 422; both `@pax_ruling("C_agendas/research-grant-reallocation/2")`.
- `tests/factions/test_flows_absol.py` — appended API flow: elected L1Z1X researches through the
  real offer with `paid:is||2`.
- `tests/pax_rulings_status.json` — point 2 changed from `todo` to `covered-by-flow` naming the unit
  test.
- `tests/test_activity.py:2178` — one-line mypy fix requested by the orchestrator
  (`# type: ignore[union-attr, misc]`).

### QA (all run in this session)

- `uv run pytest -q tests/test_pax_agendas_0.py tests/factions/test_flows_absol.py tests/test_pax_ruling_coverage.py tests/test_tickets.py` → **74 passed** (27.39s).
- `uv run ruff check src/core/hooks/agendas_pax.py tests/test_pax_agendas_0.py tests/factions/test_flows_absol.py tests/test_activity.py` → clean.
- `uv run mypy src/core/hooks/agendas_pax.py tests/test_pax_agendas_0.py tests/test_activity.py` → clean.
- `uv run mypy tests/factions/test_flows_absol.py` → clean (extra, file touched).
- Targeted `-k research_grant` reruns after restoring the production change: `tests/test_pax_agendas_0.py` 4 passed, `tests/factions/test_flows_absol.py` 2 passed.

Skipped: full suite, frontend QA, engine tests — out of scope for this backend-only change.

### Anti-vacuity

Temporarily reverted the production change (re-added the `pays no resources` rejection and blanked
`paid_skips` / dropped the paid probe in `_grant_tree`), ran the new tests, restored the change.

- `tests/test_pax_agendas_0.py::test_research_grant_uses_a_paid_prerequisite_skip` — failed at
  `assert [skip["card"] for skip in view["paid_skips"]] == ["is"]` (`AssertionError: assert [] == ['is']`).
- `tests/test_pax_agendas_0.py::test_research_grant_locks_a_paid_skip_it_cannot_afford` — failed at
  the `pytest.raises(..., match="Not enough trade goods")`: actual message
  `This research pays no resources - ...`.
- `tests/factions/test_flows_absol.py::test_research_grant_uses_inheritance_systems_through_the_api`
  — failed at `assert [...] == ["is"]` in the offer's `paid_skips`.
- Restored, reran: 4 passed (`test_pax_agendas_0.py -k research_grant`), 2 passed
  (`test_flows_absol.py -k research_grant`), then the full QA block 74 passed.

### Notes / open questions

- The old unit test names are gone (inverted in place); the status JSON now names the new test.
- Not touched: `research_offer.py`, other agendas, frontend, `production.py`/engine files (parallel builder).
