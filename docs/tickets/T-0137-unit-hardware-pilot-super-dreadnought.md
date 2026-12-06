---
id: T-0137
title: Unit hardware pilot - L1Z1X Super Dreadnought I and II
status: done
owner: designer
scope: frontend
created: 2026-12-06
---

## Goal

The L1Z1X player's dreadnoughts look like Super Dreadnoughts: physical hardware on the hull (extra barrels,
armour plates, antennae) on the map and in the battle window, with version II clearly more upgraded than
version I, and each version has its own shot effect in the battle window. This is the pilot of rule U1; the
user judges it before the other seven faction units are done.

## Context

- Rule U1 and its "How": `docs/ANIMATIONS_PLAN.md` § "Shared rules from the user's answers". Look = SVG parts
  over the existing sprite (`shared/ui/Unit.tsx` stacks overlays; anchored per base unit type like
  `shared/ui/Unit/engines.ts`); sprite sheets are not redrawn; parts tinted to the player colour and the L1Z1X
  palette (`assets/factions/l1z1x.png`); chunky enough at map size; motion only in the battle shot effect.
- User 2026-12-06: "do all of the plan" — the pilot is accepted as the first step of U1.
- How the frontend knows the version (researched `sdn2` or not; faction unit): `T-0132` `## Result`, table "New".
- Card: `assets/data/technologies` / `assets/data/units` entries for `sdn2` and the L1Z1X dreadnought (quote, never invent).
- Battle window: `domains/battle/BattleOverlay`, `useBattleFx` (beams, missiles); unit icon fit via `--unit-fit`.

## Steps

1. Hardware overlay parts for the L1Z1X dreadnought, version I and II, map and battle window, all zoom levels.
2. Shot effect per version in the battle window (version II stronger), within the existing battle fx grammar.
3. Tests: overlay present only for the L1Z1X dreadnought, I vs II chosen by the researched tech; other factions'
   dreadnoughts unchanged; reduced motion handled.
4. Stills into `frontend/test-results/T-0137/`: map at 100 % and 40 %, battle window both sides, I and II side by side,
   next to a plain dreadnought of another faction.

## Done when

- The user can tell I from II and from a plain dreadnought at a glance on the stills; QA green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/shared/ui src/domains/battle src/domains/map
npx vitest --run src/shared/ui src/domains/battle src/domains/map src/styles
```

## Progress

- Facts (T-0132 not filled yet, found here): version = the owner's owned dreadnought in web-data
  `playerData.unitsOwned` (`src/api/web_players.py:493`, built by `_units_owned_for_faction`
  `src/api/web_player_units.py:64` via `resolve_unit_variant`): `l1z1x_dreadnought` (I) or
  `l1z1x_dreadnought2` (II, `requiredTechId: "sdn2"`, `assets/data/units/pok.json:375-394`).
  Frontend type `frontend/src/entities/data/types.ts:1172`. Lore motif: `frontend/src/entities/lore/cardLore.ts:401`
  ("Black iron and red optical arrays ... plasma batteries").
- Plan: `shared/ui/Unit/hardware/` (resolver + SVG overlay, nested inside the sprite so it rotates with it in
  battle); battle `data-sdn` on the ship → beam/muzzle/impact like `data-proto` (`BattleVolley.tsx:298,396`).
- Done: `shared/ui/Unit/hardware/` (unitHardware.ts resolver, useUnitHardware.ts, SuperDreadnoughtHardware.tsx,
  UnitHardwareOverlay.tsx, unitHardware.css); `Unit.tsx` `hardware` prop + auto resolve; `SpriteUnitImage` children;
  `BattleFleet.tsx` `data-sdn`; `BattleVolley.tsx` `sdnOf`/`shotKind` + `data-sdn` on beam/muzzle/impact; CSS block
  "SUPER DREADNOUGHT" in `BattleOverlay.module.css`.
- Done: tests (`shared/ui/Unit/hardware/unitHardware.test.tsx`, `domains/battle/superDreadnoughtFx.test.tsx`),
  dev page `/dev/units` (`pages/DevUnitHardwarePage.tsx`, route in `main.tsx`), stills in `frontend/test-results/T-0137/`.
- Done: full QA (see Result).

## Result

**How the version is known** (T-0132 was still empty, so I looked it up): the owner's `playerData.unitsOwned`
(`src/api/web_players.py:493`, filled by `_units_owned_for_faction` `src/api/web_player_units.py:64`) holds
`l1z1x_dreadnought` (I) or `l1z1x_dreadnought2` (II, `requiredTechId: "sdn2"`, `assets/data/units/pok.json:354-395`).
Resolver: `frontend/src/shared/ui/Unit/hardware/unitHardware.ts` (`resolveUnitHardware`, `superDreadnoughtLevel`).
This also covers a Nekro player who assimilated sdn2. With no player data (setup screen, dev pages) an L1Z1X dreadnought
is shown as version I.

**Look (map + battle, every place that draws `<Unit>`)**: static SVG parts drawn on the 77×77 `dn` sprite frame
(`SuperDreadnoughtHardware.tsx`), nested inside the sprite so they scale with `--unit-fit` and the map zoom, and turn with the
sprite in battle. Motif from the sdn2 flavour text (`entities/lore/cardLore.ts:401`: black iron, red optical arrays, plasma batteries).
- I: red hull with one black-iron collar (player-colour stripe), one big twin battery forward, one red eye aft.
- II: armoured spine, a lighter heavy collar, twin battery forward + triple battery aft, a plasma lance past the nose,
  two stern fins with red tips, red optical slits. The outline changes (the lance and fins stick out of the hull).
- No animation in the hull layer, so reduced motion needs nothing there (a test checks the CSS).

**Shot effect (battle window)**: `BattleFleet` puts `data-sdn="1|2"` on the L1Z1X dreadnought. `BattleVolley` turns every die of
that ship into a red plasma-battery bolt (never a missile) and puts `data-sdn` on the beam, muzzle and impact.
CSS block "SUPER DREADNOUGHT" in `BattleOverlay.module.css`: I = twin bolt and a red muzzle flash; II = bigger triple bolt
with a long ion wake, a ringed muzzle flash, and a 128 px impact with a hard shock ring. Under reduced motion the whole
volley layer is already hidden.

**Files**: new `frontend/src/shared/ui/Unit/hardware/{unitHardware.ts, useUnitHardware.ts, SuperDreadnoughtHardware.tsx,
UnitHardwareOverlay.tsx, unitHardware.css, unitHardware.test.tsx}`, `frontend/src/domains/battle/superDreadnoughtFx.test.tsx`,
`frontend/src/pages/DevUnitHardwarePage.tsx` (dev-only `/dev/units`). Changed: `shared/ui/Unit.tsx` (new `hardware` prop, which
is resolved automatically when omitted; pass `null` for no hardware), `shared/ui/Unit/components/SpriteUnitImage.tsx` (children slot),
`domains/battle/BattleFleet.tsx`, `domains/battle/BattleVolley.tsx` (`sdnOf`, `shotKind` exported), `domains/battle/BattleOverlay.module.css`,
`main.tsx` (one dev route).

**Stills** (`frontend/test-results/T-0137/`): `gallery.png` (Sol dn | SDN I | SDN II | the same II with hardware off, at 77/44/26 px),
`zoom-gallery.png` (the same at 4×), `map-100.png` and `map-40.png` + `map-40-crop.png` (I panel | II panel, Sol dn in the
same system), `battle-I-left-flight.png`, `battle-II-left-flight.png`, `battle-I-right-impact.png`, `battle-II-right-impact.png`.
The map stills use the `/dev/fx` board excerpt scaled by a CSS transform, not the live game map.

**QA** (frontend/): `npx tsc --noEmit -p tsconfig.app.json` → no errors; `npx eslint src/shared/ui src/domains/battle
src/domains/map src/pages/DevUnitHardwarePage.tsx src/main.tsx` → clean; `npx vitest --run src/shared/ui src/domains/battle
src/domains/map src/styles` → 69 files, 439 passed; full `npx vitest --run` → 262 files, 1719 passed; `npm run build` → built
(only the existing chunk-size warning). Backend QA skipped (frontend only).

**For the orchestrator**:
- `useUnitHardware` reads `GameDataContext` directly, not through `useGameContext`. `useUnitDrag.test.tsx` mocks that hook module
  with only `useGameData`, and going through it broke 9 tests.
- At 26 px (map 40 %) II mostly reads as "darker, with spikes" and I as "a black band". If the user wants a stronger split at
  that size, the next step is to make the parts bigger, not to add more of them.
- Tech-card and reference icons with no player in context (TechnologyOverlay, setup) show version I for L1Z1X. Pass
  `hardware={{kind:"super-dreadnought",level:2}}` where the Super Dreadnought II card should show II.
- `protoWarSunLevel(lookupUnit(...))` (`BattleFleet.tsx`) shows level II when no player data is loaded, because `lookupUnit`
  then prefers the upgrade. I did not change it; the new resolver avoids that problem.

## Outcome

The user rejected this look on 2026-12-06 (flat parts clash with the sprite style). T-0138 deleted the hull
parts and replaced them with a motion-only look; this ticket is closed as superseded.

## Out of scope

- The other seven U1 units and The Table's Grace (after the user accepts this pilot), `src/`, sprite sheets.
