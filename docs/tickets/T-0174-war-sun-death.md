---
id: T-0174
title: War sun death - its own heavy death, then nothing
status: open
owner: designer
scope: frontend
created: 2026-12-07
---

## Goal

A war sun (plain and Prototype War Sun, I and II) dies with its own animation, different from the dreadnought's:
something happens on the hull before the main explosion, then its core goes up, and after that nothing is left.

## Context

- User (2026-12-07): see T-0173 `## Context` (verbatim quote, "każdy inna animacja", about 2.5 s).
- Builds on the T-0173 scaffold: work only in the war sun death CSS module and its branch of the heavy-death
  component; read T-0173 `## Result` first. If T-0173 is not `done`/`review`, stop.
- A war sun is a moving star-fortress; the Prototype War Sun has a corona (`.corona`, `coronaCollapse` on death,
  `warSunEmergence.test.tsx:153`). The death must be clearly different from the dreadnought's, within
  `DYING_MS` 2450, no lingering smoke or wreck. Direction (designer owns it): the core destabilises - light leaks
  through seams of the hull, the corona/ring falters - then one heavy implosion-then-burst.
- **Tone rule (binding):** `docs/ANIMATIONS.md`.

## Steps

1. Draw the war sun death in its own module; plain and Prototype War Sun (corona collapses into it), both sides.
2. Reduced motion: gone, as today.
3. Tests: recipe chosen for both war sun kinds; ends within `DYING_MS`; nothing left; reduced motion.
4. Frames into `frontend/test-results/T-0174/` via `/dev/units?view=death`.

## Done when

- War sun death reads as its own heavy death, clearly unlike the dreadnought; QA green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/battle
npx vitest --run src/domains/battle src/pages
```

## Out of scope

- Dreadnought and flagship deaths, emergence, map, backend.
