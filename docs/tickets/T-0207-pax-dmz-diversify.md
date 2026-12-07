---
id: T-0207
title: Demilitarized Zone placement rules and Diversify Research spend form
status: open
owner: builder
scope: mixed
created: 2026-12-07
---

## Goal

Demilitarized Zone: ground forces may always move to the space area of that system and no unit can be produced or
placed on the DMZ planet; Diversify Research can be scored from the game window, not only through the API.

## Context

- Rulings: `docs/rules_pax/C_exploration_cards.md#Demilitarized Zone`, `docs/rules_pax/C_objectives.md#Diversify Research`.
- Gaps: `src/core/exploration.py:986-987`, `:1015-1018` (space refused, ground forces removed);
  `src/core/production.py:586-600` (DMZ planet still offered; the ban is enforced for commits only,
  `src/core/invasion.py:314-315`); `frontend/src/domains/game-shell/components/StatusPhasePanel/ObjectiveSpendForm.tsx:286-299`
  (no `planet_traits` branch; backend `src/core/objective_payment.py:245-263` works).
- Lane D, after T-0206 (shares `production.py`). The form is a plain logic branch reusing the existing planet picking
  on the map; a visual polish, if any, is a later designer ticket.

## Steps

1. DMZ: exploration allows the space area; production and any placement refuse the DMZ planet (one central check).
2. Diversify: `ObjectiveSpendForm` branch for `planet_traits` (planets picked on the map, as the other spend forms).
3. Tests: `tests/test_pax_relics_a.py` (DMZ explore case) or `tests/test_exploration.py`, `tests/test_production.py`;
   vitest next to `ObjectiveSpendForm`; update the gap entries.

## Done when

- Both gaps gone; tests green.

## QA

```bash
uv run pytest -q tests/test_exploration.py tests/test_production.py tests/test_pax_relics_a.py tests/test_pax_objectives_public.py tests/test_tickets.py
uv run ruff check src/core/exploration.py src/core/production.py
uv run mypy src/core/exploration.py src/core/production.py
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx vitest --run src/domains/game-shell/components/StatusPhasePanel
```

## Out of scope

- Other spend forms.
