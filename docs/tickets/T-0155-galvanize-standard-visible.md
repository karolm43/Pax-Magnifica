---
id: T-0155
title: Galvanize standard - clearly visible, on ground forces and ships
status: done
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

## Progress

- Done: standard scaled up, space works, tests, stills, QA. Nothing open.

## Result

- **Standard reads at battle size** (`frontend/src/domains/battle/galvanizeFx.module.css`): sized by
  `--gs = clamp(52px, --slot, 130px)`. The pole is ~0.95 slot tall and 0.04 slot thick, with a gold finial.
  The swallowtail pennant is 0.5 × 0.32 slot, white iron cloth with gold edges top and bottom. It stands
  at the unit's rear (0.4 slot from centre), `bottom: 30%`, z-index 2, so it rises above the sprite and the HP
  pips below stay clear. The sway (5.6 s) and the flare when the side fires are unchanged.
- **Space combat**: no backend gap. `src/api/routers/battle.py:94` already sends `galvanized` per unit
  in space combat, and `BattleFleet` renders the standard for any `ship.galvanized`. No builder follow-up needed.
- **Reduced motion**: `flareStandard` (`galvanizeFx.ts`) now skips the flare under `prefers-reduced-motion`
  (the sway was already stopped in CSS).
- **Dev page**: `/dev/scene-fx?show=galvanize-space` shows a space round with galvanized cruisers and a dreadnought
  (`frontend/src/pages/DevSceneFxPage.tsx`, a small touch outside the listed files, needed for the stills).
- **Tests** (`galvanizeProxima.test.tsx`, 13 tests): standard on a galvanized ship in space and absent on a plain
  one, size and anchor in the CSS, flare skipped under reduced motion.
- **Stills** in `frontend/test-results/T-0155/`: `galvanize-1-ground-rest`, `-2-ground-flare`, `-3-space-rest`,
  `-4-space-flare` (.png). Taken on :8155/:5355; both servers are stopped.
- **QA**: `tsc` clean; `eslint src/domains/battle src/pages/DevSceneFxPage.tsx` clean;
  `vitest --run src/domains/battle src/styles`: 32 files, 253 tests passed. Skipped: `npm run build` (no
  import/asset/Vite change) and backend QA (frontend only).
- **R64 / LORE row update text (Galvanize)**: "A galvanized unit carries a white iron standard (gold finial, gold-edged
  swallowtail pennant bearing the Last Bastion emblem, about one slot tall) at its rear, on ground forces and on
  ships. It sways slowly and flares as the unit's side rolls. Reduced motion: still, no flare."

### Follow-up 2026-12-07 (orchestrator, user decision: "the Last Bastion faction symbol on it")

- The pennant carries the Last Bastion emblem (`getFactionImage("bastion")`; `GALVANIZE_FACTION` in
  `galvanizeFx.ts`, sourced from `te_abilities.json` "galvanize" -> `faction: "bastion"`). The emblem is a child
  `.emblem` of the standard sharing the pennant's box and sway; its image is counter-scaled by `--dir` (never
  mirrored) and sits before the swallowtail notch. The cloth grew from 0.5 x 0.32 to 0.58 x 0.4 slot.
- Files: `galvanizeFx.ts`, `galvanizeFx.module.css`, `BattleFleet.tsx`, `galvanizeProxima.test.tsx` (+1 test).
- QA: `npx vitest --run src/domains/battle/galvanizeProxima.test.tsx` 14 passed; eslint clean.
- Stills: `frontend/test-results/T-0155/galvanize-emblem-*.png`.
