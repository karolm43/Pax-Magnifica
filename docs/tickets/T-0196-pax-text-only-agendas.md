---
id: T-0196
title: PAX agendas that resolve as text only - Unconventional Measures, Wormhole Reconstruction, Wormhole Research
status: open
owner: builder
scope: backend
created: 2026-12-07
---

## Goal

In a PAX game the three Absol agendas that today resolve with no effect do what their cards say, each outcome
through the engine, with the decisions popping up for the right players.

## Context

- Rulings (in force, read first): `docs/rules_pax/C_agendas.md` sections `## Unconventional Measures`,
  `## Wormhole Reconstruction`, `## Wormhole Research` (incl. the [C] points: Enforced Travel Ban makes the swap
  moot; prerequisite count = one per wormhole type in the systems with your ships). Card texts:
  `assets/data/agendas/absol.json`. Absol FAQ: `docs/rules_pax/SOURCE_absol_faq.md`.
- `docs/PAX_COVERAGE.md` marks all three `text-only`; only the official hooks exist
  (`src/core/hooks/agendas_directives.py:826`, `:861-879`, `:1078`; `src/core/hooks/agendas_laws.py:341`).
- Pattern to follow: the Absol agendas already coded in `src/core/hooks/agendas_pax_1.py` .. `agendas_pax_4.py`
  (variant registration, numbers from the card text via `src/core/card_amounts.py`, offers for "may").
- Lane A of `docs/tickets/QUEUE.md`; does not touch `agenda_phase.py`, `agendas_pax.py`, `exhaust.py`.

## Steps

1. Register the PAX effects (new module `src/core/hooks/agendas_pax_5.py` or the agenda module that fits), every
   number from the card text, every "may" as an offer, every choice on the map or as chips.
2. Wormhole Reconstruction law: movement adjacency through the swap (central movement graph hook, no
   `if card ==`), the commodity gain for the token holder, the Against token placement.
3. Wormhole Research: research gate (prerequisite cap per wormhole type) through `technology` central points;
   Against destruction and token removal.
4. Unconventional Measures as its card says.
5. Tests: one API flow per card in `tests/factions/test_flows_absol.py`; unit tests in `tests/test_pax_agendas_4.py`
   (or a new `tests/test_pax_agendas_5.py`); Activity feed lines in `tests/test_activity.py` (append only).
6. `uv run python -m src.audit.pax_coverage --write`: the three rows leave `text-only`.

## Done when

- The three cards are `coded` in `docs/PAX_COVERAGE.md`; flows and units green; no `text-only` agenda left.

## QA

```bash
uv run pytest -q tests/test_pax_agendas_4.py tests/factions/test_flows_absol.py tests/test_activity.py tests/test_pax_literal_guard.py tests/factions/test_flow_coverage.py tests/test_tickets.py
uv run ruff check src/core/hooks
uv run mypy src/core/hooks
```

## Out of scope

- `src/core/agenda_phase.py`, `src/core/hooks/agendas_pax.py`, `src/core/exhaust.py` (T-0189, T-0197), `frontend/**`.
