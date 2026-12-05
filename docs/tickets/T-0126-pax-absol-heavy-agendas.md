---
id: T-0126
title: Code the heavy Absol agendas, including Emergency Session and Pax Magnifica Bellum Gloriosum
status: open
owner: builder
scope: backend
created: 2026-12-05
---

## Goal

In a PAX game the remaining Absol agendas work by their Absol text, while an official game is unchanged:
Anti-Intellectual Revolution, Affirmation of Divine Right, Discretionary Spending, Emergency Session (4 copies),
Hyperlane Development Program, Pax Magnifica Bellum Gloriosum, Preservation of Historical Sites, Homeland Defense
Act, Rearmament Agreement. Covert Legislation stays inert (user decision).

## Context

- Depends on T-0122..T-0125. Read T-0122 `## Context` and the earlier `## Result` sections.
- M6 extra agenda (new): `AGENDAS_PER_PHASE = 2` (`agenda_phase.py:61`, `:1040`). Gap reading: each Emergency
  Session in play adds one more agenda after the phase's agendas; several stack, one each.
- Cards (official id or none → Absol core): revolution (return the tech with the most prerequisites, double all
  prerequisites; Against destroy units worth 6 — combo with PAX tech requirements, plan ch. 11); absol_affirmation
  (Mecatol legendary, notes each strategy phase; Against custodians token on the law, −1 VP, no Imperial VP for
  Mecatol); absol_spending (TG by planet count, then a paid menu: production / research / structure / action card /
  explore); absol_emergency1-4 (M6); absol_hyperlane (propulsion tech; empty non-anomaly systems cost no movement
  and may be passed through — `R67.md:135-136`); absol_pax (For: exhaust Warfare, tokens, Ceasefires revealed /
  given; Against: exhaust Diplomacy, fleet tokens, all may PRODUCE, skip to Ready Planets — `R_agenda_phase.md:16`
  ⇒ the second agenda is skipped); absol_sites (2 TG per legendary or attachment; 1-2 influence to explore by
  trait); defense_act (2 PDS per placement; Against 1 PDS each + notes to "For" voters); rearmament (1 mech home;
  top "For" +1 mech and fleet token; Against mechs → infantry).
- Rules `docs/rules/R67.md` §67.8 and ~219 order; `R51.md`; rulings `C_agendas.md`, `R_agenda_phase.md`. The
  Absol-only cards have no ruling — the card text in `assets/` is the source; write each one into R67/R51 (§67.8
  point 1).
- **Gap policy (user decision 2026-12-05):** text silent ⇒ closest official ruling, record in `## Decisions for
  review`. A card with no reasonable analogue stays `text-only` (explain in `## Result`); the batch goes on.
- Kit `tests/pax_kit.py`; Activity; bot uses the same offers; production / research menus reuse the existing
  windows.

## Steps

1. M6 in `agenda_phase.py` with tests.
2. `src/core/hooks/agendas_*.py` — `variant=` registrations, Absol-only cards registered under their `absol_*` ids.
3. `tests/test_pax_agendas_4.py` (new) — one `PaxCardCase` per card, every outcome.
4. R67 / R51 entries for the Absol-only cards.

## Done when

- The coded cards show `coded`; official agenda tests green.

## QA

During the batch:

```bash
uv run pytest -q tests/test_pax_agendas_4.py tests/test_pax_agendas_0.py tests/test_agenda_phase.py tests/test_pax_literal_guard.py
```

Once at the end:

```bash
uv run pytest -q -n auto --dist worksteal --ignore=tests/engine
uv run ruff check src tests
uv run mypy src tests
uv run python -m src.audit.pax_coverage --write
```

Night lanes as in T-0117. Never push.

## Out of scope

- Covert Legislation, earlier Absol batches, frontend.

## Decisions for review
