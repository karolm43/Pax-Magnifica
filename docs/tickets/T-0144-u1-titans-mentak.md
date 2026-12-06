---
id: T-0144
title: U1 Titans and Mentak - Saturn Engine, Hel-Titan, Corsair
status: open
owner: designer
scope: frontend
created: 2026-12-06
---

## Goal

Each of these faction units, version I and II, is recognisable in the battle window and on the map flight by its
own motion, and version II is clearly the bigger show. Units: Saturn Engine I/II (Titans, `titans_cruiser`/`2`), Hel-Titan I/II (Titans, `titans_pds`/`2`, a PDS that is also a ground force), Corsair (Mentak, `mentak_cruiser3`, from the flipped breakthrough The Table's Grace `mentakbt`; T-0132 New row 15).

## Context

- Rule U1 as decided: `docs/ANIMATIONS_PLAN.md` U1 bullets "Final how", "Widened", "PAX". No hull-attached parts;
  tools are engines (colour, length, flicker), a shot per version that differs from every other unit's shot,
  shots from off-hull points, an entrance timed to the fly-in, an aura for II, a battle-only size step, movement.
  The sprite at rest on the map stays plain (a faint static halo for II at most).
- Pattern and code to reuse: `docs/tickets/T-0138-super-dreadnought-sprite-native-rework.md` `## Result`
  (`shared/ui/Unit/factionUnit.ts` resolver keyed by the version-I id from `unitsOwned`, per-unit row in
  `shared/ui/Unit/engines.ts`, Super Dreadnought blocks in `BattleOverlay.module.css`, `BattleVolley.tsx`,
  `FlightEngines.tsx`). Shots already taken: Super Dreadnought (red plasma bolts, relay eye).
- Engine facts per unit: `docs/tickets/T-0132-engine-facts-for-the-next-animations.md` "New" table.
- Card text and palette: `assets/data/units/*.json`, `assets/factions/<faction>.png`; motifs in
  `frontend/src/entities/lore/cardLore.ts`. Quote, never invent.
- Notes: Saturn Engine and Hel-Titan share the Titans palette but must differ from each other; Hel-Titan fires SPACE CANNON, so its shot is the main tool. Corsair is a third cruiser level: it must look stronger than a Cruiser II.

## Steps

1. Per unit: row in `engines.ts`, engine look, shot I and II, entrance, II aura/halo; add the units to `/dev/units`.
2. Tests (vitest): each unit resolves I vs II from `unitsOwned`; the effect is present only for that unit;
   reduced motion turns the new motion off.
3. Stills into `frontend/test-results/T-0144/`: per unit, battle I and II (entrance, shot in flight, impact) and,
   for ships, the map flight; one still with all units of this ticket in one battle to show they differ.

## Done when

- On the stills each unit and version is told apart from the others and from the plain unit; QA green.
- `## Result` holds the R64 64.6 / `ANIMATIONS_LORE.md` row text per unit.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/shared/ui src/domains/battle src/domains/map src/domains/game-shell
npx vitest --run src/shared/ui src/domains/battle src/domains/map src/domains/game-shell src/styles
npm run build
```

## Out of scope

- `src/` (backend), sprite sheets, hull-attached parts, other U1 units, flagships and mechs.
