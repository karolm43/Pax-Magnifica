---
id: T-0156
title: Proxima Targeting VI - send each roll's target and cancelled hits to the battle view
status: open
owner: builder
scope: backend
created: 2026-12-06
---

## Goal

The battle window draws Proxima Targeting VI from real facts: for each Proxima roll the backend says which side
it targets and how many hits galvanized units cancelled, so the animation is right even with hit modifiers.

## Context

- T-0147 `## Result` (Proxima, "Builder follow-up"): the frontend `ProximaVolley.tsx` currently guesses the target
  from the roll label and computes cancelled hits from the dice; with a hit doubler (e.g. X-89 Bacterial Weapon)
  it shows 0 cancelled.
- Existing note: `src/core/hooks/factions/bastion.py:473-476` (`technologies:proxima`, "{hits} bombardment hits",
  position, victim). Galvanize cancel logic: `src/core/hooks/factions/galvanize.py`.
- Rules: Proxima Targeting VI text in `assets/data/technologies/`; check `docs/rules_tirules/F_bastion.md`
  (or the Bastion faction file) before changing behaviour. This ticket adds data only, no rule change.

## Steps

1. Add to the Proxima roll's battle-view record (or its note): `target` (`own` / `enemy`) and `cancelled` (count
   of hits stopped by galvanized units, after modifiers).
2. Frontend: `ProximaVolley.tsx` reads the new fields when present, keeps the current guess as fallback.
3. Tests: backend unit test for both fields (incl. a hit-doubling case); vitest for the reader.

## Done when

- The fields are sent and read; with a hit modifier the cancelled count is right; QA green.

## QA

```bash
uv run pytest -q tests/factions/test_bastion.py tests/test_activity.py
uv run ruff check src tests
uv run mypy src tests
cd frontend && npx tsc --noEmit -p tsconfig.app.json && npx vitest --run src/domains/battle
```

## Out of scope

- Any change to how Proxima or Galvanize resolve; visuals.
