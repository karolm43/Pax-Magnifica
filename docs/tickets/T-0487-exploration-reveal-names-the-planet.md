---
id: T-0487
title: An exploration reveal names the planet it was explored on
status: open
owner: builder
scope: mixed
created: 2026-12-13
---

## Goal

When a player explores a planet, the card reveal banner and the Activity feed say which planet: "Dyson Sphere -
attached to Arinam" instead of just "Dyson Sphere". Finding PT-18.

## Context

- Finding: PT-18, `fuzz_reports/playtest/pax-6p/000874.png` (pax-6p seqs 165-874).
- Emission: `src/core/activity.py:2001-2009` - `ActivityFact(type="card_revealed", player_id=..., value=cur.card_id,
  detail="drawn")`; the planet exists at `ExploreCurrent.planet` (`src/core/game_state.py:1265`) and the system at
  `exploring.position` (`:1284`). `ActivityFact` already has `planet` (`activity.py:208`) and `position` (`:204`).
- Engine-revealed path `activity.py:2017-2025` (`RevealedCard`, `game_state.py:1421-1430`, no planet) - leave it
  unless the same exploration flows through it.
- Frontend: `frontend/src/domains/game-shell/components/ActivityPanel/CardRevealBanner.tsx:15-21` (`RevealView`),
  `:33-47` (`revealFrom`); `describeActivity.tsx:510-513` and headline `:1568-1580`.
- Planet name lookup: reuse the existing planet display helper used elsewhere in `ActivityPanel` (`Named.tsx`).
- Guard: `tests/test_activity.py` (every visible effect reaches the feed); tests touching this:
  `CardRevealBanner.test.tsx:25-26,87`, `describeActivity.publicActions.test.tsx:113`.

## Steps

1. `src/core/activity.py` - the exploration-draw `card_revealed` fact carries `planet=cur.planet` and
   `position=exploring.position` (frontier/space exploration: position only).
2. `tests/test_activity.py` - append: exploring a planet emits `card_revealed` with that planet; a frontier
   exploration carries the position and no planet.
3. `frontend/src/domains/game-shell/components/ActivityPanel/CardRevealBanner.tsx` - `RevealView` gets the planet;
   the banner shows "on <planet name>" (or the system name for a frontier).
4. `frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.tsx` - the same suffix in the feed.
5. Tests: `CardRevealBanner.test.tsx` and `describeActivity.publicActions.test.tsx` - a fact with a planet renders
   its display name; a fact without one renders as today.

## Done when

- Reveal banner and Activity line name the explored planet; old facts without a planet still render.
- Tests of steps 2 and 5 green; `### Anti-vacuity`: the step-2 test fails with step 1 reverted.

## QA

```bash
uv run pytest -q tests/test_activity.py tests/test_exploration.py
uv run ruff check src/core/activity.py tests/test_activity.py
uv run mypy src/core/activity.py tests/test_activity.py
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components/ActivityPanel
npx vitest --run src/domains/game-shell/components/ActivityPanel
```

## Out of scope

- The banner's collapse/stacking behaviour (T-0491); other reveal kinds (relics, agendas, objectives).
