---
id: T-0216
title: Hyperlane Development Program consent offer carries its source and systems; the prompt shows them
status: open
owner: builder
scope: mixed
created: 2026-12-08
---

## Goal

When the Hyperlane Development Program law asks a player whether other players' ships may pass through their ships
in empty systems, the prompt names the law and the systems it concerns, and the map highlights those systems while
the prompt is open.

## Context

- Follow-up of T-0214 step 2; decision there: option 2, a standing consent per player (ruling
  `docs/rules_pax/C_agendas.md` `## Hyperlane Development Program`: "Each player may let other players' ships pass
  through their ships in those systems, and the route opens only when every other player with ships there allows
  it").
- Today the consent offer (`src/core/hooks/agendas_pax_4.py:1105-1133`, `hyperlane_allow_pass`) registers no
  `covers=`, so `OfferView.source` is empty, and the view has no systems (`src/api/routers/offers.py`). Analysis in
  `docs/tickets/T-0214-pax-military-support-hyperlane-prompts.md` `## Decision`.
- Prompt today: generic optional offer, `frontend/src/domains/offers/AbilityPrompts.tsx:87`.

## Steps

1. `src/core/hooks/agendas_pax_4.py` — give the consent hook its `covers=` (the law's component key) so the offer
   view carries `source`; add the systems (the decider's ships in non-anomaly systems without planets) to the offer
   context.
2. `src/api/routers/offers.py` — expose `systems: list[str]` on `OfferView` when present (optional field).
3. Frontend: the Hyperlane consent prompt names the law and lists the systems; the map highlights them while the
   prompt is open (reuse an existing highlight).
4. Tests: an API test in `tests/test_pax_agendas_4.py` (offer has source + systems);
   `+frontend/src/domains/offers/HyperlaneConsent.test.tsx`.

## Done when

- The consent prompt names Hyperlane Development Program and the systems, and the map shows them.
- Tests: the API test and the vitest file pass.

## QA

```bash
uv run pytest -q tests/test_pax_agendas_4.py tests/test_tickets.py
uv run ruff check src/core/hooks/agendas_pax_4.py src/api/routers/offers.py
uv run mypy src/core/hooks/agendas_pax_4.py src/api/routers/offers.py
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/offers
npx vitest --run src/domains/offers
```

## Out of scope

- Per-passage consent (option 1 of T-0214); movement rules; other agendas.
