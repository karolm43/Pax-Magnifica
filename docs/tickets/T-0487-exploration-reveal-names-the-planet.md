---
id: T-0487
title: An exploration reveal names the planet it was explored on
status: done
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

## Result

- `src/core/activity.py`: the exploration-draw `card_revealed` fact now carries
  `planet=cur.planet or None` and `position=exploring.position` (frontier draws have
  `planet=""` in state, so they carry the position only). The engine-revealed path is untouched.
- `frontend/.../ActivityPanel/describeActivity.tsx`: new `revealPlace` helper adds
  " on <planet>" (Named planet, display name) or " in <system>" (frontier) to both
  `card_revealed` renderings (explicit-fact headline and fact line); facts without a place
  render exactly as before.
- `frontend/.../ActivityPanel/CardRevealBanner.tsx`: `RevealView` gains `planet`/`position`
  (read in `revealFrom` from the placed fact); the banner heading adds " — on <planet name>",
  or " — in <system name>" for a frontier.
- Tests appended: `tests/test_activity.py` (planet fact; frontier position-only),
  `CardRevealBanner.test.tsx` (planet in heading, frontier system, placeless fact),
  `describeActivity.publicActions.test.tsx` (planet line, frontier line, placeless line).

### Anti-vacuity

- Backend: with the two `activity.py` lines temporarily removed (edit tool only),
  `test_exploration_draw_reveal_carries_the_explored_planet` failed with
  `('abandonedkeel1', None, None) != ('abandonedkeel1', 'lodor', '101')`
  (tests/test_activity.py:3349) and the frontier test with
  `('urf1', None, None) != ('urf1', None, '42')` — 2 failed. Restored: green (below).
- Frontend feed: with `revealPlace` temporarily returning null, the two new
  `describeActivity.publicActions` tests failed
  (`expected 'revealed Abandoned Warehouses — drawn' to contain 'on Lodor'`;
  frontier: `... to contain 'in Mecatol Rex'`) — 2 failed. Restored: green.
- Frontend banner: with the heading suffix temporarily commented out, both new
  `CardRevealBanner` tests failed (2 failed, 5 passed). Restored: green.

### QA (final run)

- `uv run pytest -q tests/test_activity.py tests/test_exploration.py` — 180 passed.
- `uv run ruff check src/core/activity.py tests/test_activity.py` — no issues.
- `uv run mypy src/core/activity.py tests/test_activity.py` — success, no issues.
- `npx tsc --noEmit -p tsconfig.app.json` — no errors. (An earlier run briefly showed two
  unused-import errors in the parallel-edited `GameStatePanel.tsx`; gone on re-run, untouched here.)
- `npx eslint src/domains/game-shell/components/ActivityPanel` — no issues.
- `npx vitest --run src/domains/game-shell/components/ActivityPanel` — 31 files, 132 passed.

Skipped: full suite / `tests/engine` per ticket QA scope. No commit (orchestrator owns it).
Note: an exploration draw's own headline (`explore.draw`) already named the planet via
`detail` (T-0274) and still suppresses the duplicate fact lines; the new suffix shows wherever
the `card_revealed` fact itself renders, and always in the banner.
