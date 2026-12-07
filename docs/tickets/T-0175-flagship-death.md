---
id: T-0175
title: Flagship death - its own heavy death, then nothing
status: open
owner: designer
scope: frontend
created: 2026-12-07
---

## Goal

A flagship (any faction) dies with its own animation, different from the dreadnought and war sun: something on
the hull before the main explosion, then the main blast, and after that nothing is left.

## Context

- User (2026-12-07): see T-0173 `## Context` (verbatim quote, "każdy inna animacja", about 2.5 s). Flagship
  looks were frozen before; this is the user's explicit exception for the death only - one shared flagship death,
  not per faction.
- Builds on the T-0173 scaffold: work only in the flagship death CSS module and its branch of the heavy-death
  component; read T-0173 `## Result` first. If T-0173 is not `done`/`review`, stop.
- Direction (designer owns it): the command ship - bulkheads blowing in sequence along the spine, bridge last,
  then one main blast; a faction-neutral palette (the player's colour may tint it). Within `DYING_MS` 2450, no
  lingering smoke or wreck.
- **Tone rule (binding):** `docs/ANIMATIONS.md`.

## Steps

1. Draw the flagship death in its own module, both sides.
2. Reduced motion: gone, as today.
3. Tests: recipe chosen for flagships; ends within `DYING_MS`; nothing left; reduced motion.
4. Frames into `frontend/test-results/T-0175/` via `/dev/units?view=death` (add the flagship to the heavy row if
   T-0173 left a slot).

## Done when

- Flagship death reads as its own heavy death, unlike the other two; QA green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/battle
npx vitest --run src/domains/battle src/pages
```

## Out of scope

- Dreadnought and war sun deaths, any other flagship animation, map, backend.
