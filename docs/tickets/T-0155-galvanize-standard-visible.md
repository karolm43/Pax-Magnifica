---
id: T-0155
title: Galvanize standard - clearly visible, on ground forces and ships
status: open
owner: designer
scope: frontend
created: 2026-12-06
---

## Goal

A galvanized unit is recognisable at a glance in the battle window: the white iron standard it carries is
clearly visible next to the sprite, on ground forces in ground combat and on ships in space combat.

## Context

- User verdict 2026-12-06 on T-0147: the standard is too small (a tiny white pennant beside the sprite,
  `frontend/test-results/T-0147/galvanize-2-flare.png`); show it in space combat too, not only on the ground.
- Current implementation: T-0147 `## Result` (Galvanize): `data-galvanized` attribute + span in
  `frontend/src/domains/battle/BattleFleet.tsx`, its CSS in `BattleOverlay.module.css`, dev page `/dev/scene-fx`.
- Card and motif: Galvanize ability in `assets/data/abilities/te_abilities.json`; the white iron standard from the
  Bastion lore (`docs/ANIMATIONS_LORE.md` Last Bastion section). Strength follows the card; T-0063 is the measure
  for calm. Keep the existing sway and the flare when the side fires.

## Steps

1. Make the standard bigger and readable at battle size (pole + pennant scaled to the sprite, white with the gold
   edge), never covering the unit's HP/sustain marks.
2. Show it on galvanized ships in space combat as well (check what the backend sends for galvanized ships; if
   nothing, stop and write a builder follow-up into `## Result`).
3. Tests (vitest): standard present on galvanized ground units and ships, absent otherwise; reduced motion
   stops the sway/flare.
4. Stills into `frontend/test-results/T-0155/`: ground and space, rest and flare.

## Done when

- The standard reads at a glance on the stills, on the ground and in space; QA green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/battle
npx vitest --run src/domains/battle src/styles
```

## Out of scope

- Backend, Proxima Targeting VI, other T-0147 items, U1 unit looks.
