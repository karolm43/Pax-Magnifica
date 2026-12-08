---
id: T-0230
title: The Crown of Thalnos roll gets its relic look in the battle window
status: open
owner: designer
scope: frontend
created: 2026-12-08
---

## Goal

In a space combat, the dice added by The Crown of Thalnos read at a glance as the relic's roll: a small relic
signature on the roll entry and on the dice it throws, in the existing relic voice, so the players see the crown
taking part without reading the log.

## Context

- Logic first: T-0229 gives the roll entry its own source (no ship bolts) and a plain label. Build on it; do not
  change what it computes.
- Card and register: `assets/data/relics/absol.json` (Crown of Thalnos), `docs/ANIMATIONS_PLAN.md:2305-2309`
  (Crown of Thalnos: NONE), `docs/tickets/QUEUE.md:131-132`.
- Tone and limits: `docs/ANIMATIONS.md`; user decision 2026-12-07: animations for units and heroes only — so this is
  a still signature (icon, colour, label on the roll entry / dice tint), not a new animation. Relic visual voice:
  the PAX relic auras from T-0193 and the relic lore texts (T-0083).
- Dice stay physical d10s on the 3D stage (`useDiceStage`); do not invent a dice animation.

## Steps

1. `frontend/src/domains/battle/**` — the relic signature on the Crown's roll entry and its dice (reuse the relic
   chip / PAX seal from `frontend/src/ds/` where it fits).
2. Vitest for the signature (rendered for the crown entry, absent for ship entries).
3. Stills to `frontend/test-results/T-0230/` (one with the crown roll, one plain combat for comparison); servers on
   free ports only, never :5173/:8000.

## Done when

- The crown's roll is visibly the relic's in the battle window; tests and stills exist.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/battle
npx vitest --run src/domains/battle
```

## Out of scope

- `src/**`, other relics, new animations, `frontend/src/domains/battle` logic beyond the look.
