---
id: T-0138
title: Super Dreadnought rework - look that blends with the unit sprites
status: done
owner: designer
scope: frontend
created: 2026-12-06
---

## Goal

The L1Z1X Super Dreadnought I and II still read as different from a plain dreadnought and from each other, but
the difference no longer looks pasted on: it belongs to the same art style as the raster unit sprites. The user
rejected the T-0137 look (flat solid black/grey plates, thin antennae with dots, sticker-like rings) because it
stands out from the sprite style.

## Context

- User verdict 2026-12-06 and the updated rule U1: `docs/ANIMATIONS_PLAN.md` § "Shared rules from the user's
  answers" → "Pilot verdict". User's words: make something that does not stand out; if that is not possible,
  play with scale, engine colour and animations.
- What exists (T-0137 `## Result`, status `review`): `frontend/src/shared/ui/Unit/hardware/` (resolver
  `unitHardware.ts`, `useUnitHardware.ts`, `SuperDreadnoughtHardware.tsx`, `UnitHardwareOverlay.tsx`,
  `unitHardware.css`), `Unit.tsx` `hardware` prop, `SpriteUnitImage` children slot, `BattleFleet.tsx` `data-sdn`,
  `BattleVolley.tsx` shot effect per version (the red plasma bolts stay unless they also clash), dev page `/dev/units`.
  Keep the resolver (version from `playerData.unitsOwned`) and the tests around it.
- Rejected look for reference: `frontend/test-results/T-0137/zoom-gallery.png`, `gallery.png`, `map-40-crop.png`.
- Engine flames per ship type: `frontend/src/shared/ui/Unit/engines.ts` (battle overlay and map flight replay).
- Sprite style to match: textured, shaded raster hull in the player colour with a white sticker outline
  (`shared/ui/Unit/unitSprites.css`, the `dn` frame is 77x77).

## Steps

1. **Variant A — sprite-native hardware.** Parts that look like part of the sprite: same texture (e.g. fill from
   the sprite itself or a matching noise/shade), soft shading instead of flat fills, colours taken from the hull
   (darker/lighter player colour, L1Z1X red/black only as accents), no thin lines or dots, and protrusions sitting
   *inside* the shared white sticker outline (e.g. parts behind the hull with an outline made the same way, so the
   silhouette reads as one object). Fewer, bigger parts beat many small ones.
2. **Variant B — no parts.** Tell versions apart with scale (I slightly larger than a plain dreadnought, II larger
   again, without crowding the units in a system on the map), engine colour and length (`engines.ts`; I red, II
   hotter/longer), and animation: subtle, in the battle window and the flight replay (e.g. engine flicker, a slow
   glow of the red optical array on II). The map at rest stays static.
3. Both variants switchable on `/dev/units` (one constant or prop, not a user setting). After the user picks,
   the other one is deleted in a follow-up; do not ship both to the game — the game uses the variant set as default
   (A if you judge it blends in, otherwise B).
4. Tests: the version still resolves from `unitsOwned`; other factions' dreadnoughts unchanged; scale/engine/animation
   of variant B present only for L1Z1X; reduced motion turns the new animations off (vitest).
5. Stills into `frontend/test-results/T-0138/`: for each variant, plain dreadnought | SDN I | SDN II at 77/44/26 px
   and at 4x; map at 100 % and 40 % with other units in the same system; battle window with engines and a shot.

## Done when

- On the stills the user can tell plain / I / II apart at 100 % map zoom, and nothing looks pasted on.
- QA green; `## Result` names the default variant, the stills, and the R64 / `ANIMATIONS_LORE.md` row text.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/shared/ui src/domains/battle src/domains/map src/pages/DevUnitHardwarePage.tsx
npx vitest --run src/shared/ui src/domains/battle src/domains/map src/styles
npm run build
```

## Progress

- Done: switch `frontend/src/shared/ui/Unit/hardware/superDreadnoughtLook.ts` (`SdnLook` "parts"=A / "scale"=B,
  `DEFAULT_SDN_LOOK`, `SdnLookContext`, `SDN_SCALE`, `sdnScaleOf`). A = `SuperDreadnoughtHardware.tsx` rewritten:
  pieces of the sprite itself (`background: inherit`, clip to the stern block, scaled, darkened) behind a hull copy.
  B = `Unit.tsx` scales the wrapper (`data-unit-look`), `BattleFleet.tsx` `data-sdn-look` + longer engines + `--rear`
  × scale + `.sdnArray` glow (II), CSS in `BattleOverlay.module.css`; flight: `FlightEngines.tsx` `sdn` prop +
  `data-sdn` red flames, `UnitStack.tsx` passes the level. Dev page `?look=parts|scale`.
- Done: tuned A in the browser (bigger pods, light shade only - darker filters grey the white outline);
  default = "parts". Tests extended (`unitHardware.test.tsx`, `superDreadnoughtFx.test.tsx`, new
  `FlightEngines.test.tsx`); `?raw` CSS imports are empty under vitest, tests read CSS with `readFileSync`.
  Targeted QA green (tsc, eslint, vitest 70 files / 452 tests).
- Done: final stills, `npm run build`, Result.
- Decision round (motion only, then widened): deleted `shared/ui/Unit/hardware/` (A parts, look switch, scale),
  `Unit.tsx`/`SpriteUnitImage.tsx` back to pre-T-0137. New `shared/ui/Unit/factionUnit.ts` (+ `useFactionUnit.ts`,
  `factionUnit.test.tsx`): faction unit + level keyed by the version-I id. `engines.ts` `FACTION_MOTION`
  (engine length, battle-only scale). Battle: entrance sweep (`.sdnArrive`), ignition, II aura + bow glow, II relay
  shots (`relayOrigin`, `.muzzle[data-relay]`). Map: II static halo (`UnitStack.module.css`), flight ignition
  (`FlightEngines`). Dev page: `view=flight`, `entry=1`. Targeted QA green (70 files / 447 tests).
- Done: widened round (battle-only scale, II aura, II relay shots, II map halo), final-* stills, build, Result.

## Result

Final look (user decision + "Widened" bullet, `docs/ANIMATIONS_PLAN.md` U1): no hull parts. Super Dreadnought I and II
are told apart by motion, a battle-only size step and one static halo. II is the bigger show at every step.
Motif source throughout: the sdn2 flavour text (`entities/lore/cardLore.ts`): "black iron and red optical arrays ...
plasma batteries".

| | I | II |
|---|---|---|
| Map at rest | plain sprite | plain sprite + faint static red halo (`UnitStack.module.css`, `data-sdn="2"`) |
| Map flight replay | red plasma flames ×1.3, red ignition ring at launch | hotter white-amber flames ×1.75, faster flicker, bigger ignition |
| Battle size (battle window only) | ×1.06 | ×1.14 |
| Battle engines | red, restless flicker, ×1.3 | hotter, longer ×1.75, glow |
| Battle aura | none | red bow glow (`.sdnArray`) + faint red field under the hull (`.sdnAura`), slow breathing |
| Entrance | one red optical sweep bow → stern as it settles, then the drive ignites long | two sweeps (brighter) + the bow array flares |
| Shot | red plasma-battery twin bolt (T-0137) | triple bolt + ion wake + shock ring (T-0137); **every second bolt fires from a "Mindnet relay"**: a red optical eye opens in empty space beside the hull (alternating flanks, a little behind), stares, fires, closes |

**Entrance**: a bright red scan band sweeps the hull from bow to stern, with a red glow. It plays as the ship
settles at the end of its own `fleetFly` wave (`--rank`/`--ph` timing, 2.2-3.0 s after its wave starts, 0.8 s in all),
followed by an engine ignition burst (×1.9 flame, then the flicker). It plays only while the formation is arriving
(`.formation:not([data-entered])`), so it is never replayed. Map flight replay: a red ignition ring at the stern
when the ship launches (`.ignite`, 0.7 s / 0.85 s).

**Reduced motion**: `.sdnArray`, `.sdnArrive`, `.sdnAura` were added to the battle's `animation: none` list (`.engine`
was already in it; `.sdnArrive` stays invisible without its animation). The relay eye lives in the volley layer,
which is hidden as a whole. Flight: `.engines` (with `.ignite`) is hidden. The map halo is static.

**Battle unit table overflow**: fixed by design. The size step is a CSS `scale` on the battlefield ship's sprite only
(`.ship[data-sdn] .shipSprite .unit-sprite`, `--sdn-scale`), so the table and `<Unit>` stay plain. The stern
offset (`--rear`) follows the scale, so the engines stay on the stern.

**Generalised resolver** (reused by the other units): `shared/ui/Unit/factionUnit.ts`. `resolveFactionUnit(unitType,
faction, player)` returns `{unitId, level}`, keyed by the version-I id from `unitsOwned` (Nekro assimilation works
too). Outside a game it falls back to the faction's own version I. Flagships and mechs are excluded (out of U1).
`useFactionUnit` is the hook, `superDreadnoughtLevel` the SDN key. Motion numbers per unit id: `FACTION_MOTION`
in `shared/ui/Unit/engines.ts` (`engine` length, `battleScale`), read by `engineLengthFactor` / `battleScaleOf`.
`BattleFleet` puts `data-faction-unit="<id>:<level>"` on every faction-unit ship, so CSS can key on any unit.

**Pattern for the other 15 faction units** (reuse in this order):
1. `resolveFactionUnit` + a `FACTION_MOTION` row (engine length, battle scale). Data only, works for every ship.
2. Engine colour/flicker under the unit's data attribute (battle `.engine`, flight `.flame`/`.wake`). Ships only.
3. Shot per version via the `shotKind`/`data-*` beam-muzzle-impact grammar (as `data-sdn`/`data-proto`). Every unit,
   ground forces included.
4. **Shots from unexpected points** (`relayOrigin` pattern: a pure origin function + a muzzle variant). The most
   distinctive tool, and it also works for infantry, PDS and docks that have no engines.
5. Entrance on `.formation:not([data-entered])` timed to `--rank`/`--ph` (or the ground drop for ground forces).
6. Aura (`.sdnAura` pattern) for the upgraded version only, and at most a static halo on the map.

**Deleted**: `frontend/src/shared/ui/Unit/hardware/` (`SuperDreadnoughtHardware.tsx`, `UnitHardwareOverlay.tsx`,
`unitHardware.css`, `unitHardware.ts`, `useUnitHardware.ts`, `unitHardware.test.tsx`, and the uncommitted
`superDreadnoughtLook.ts`). `Unit.tsx` and `components/SpriteUnitImage.tsx` are back to their pre-T-0137 content
(no `hardware` prop, no children slot).
**New**: `shared/ui/Unit/{factionUnit.ts, useFactionUnit.ts, factionUnit.test.tsx}`,
`domains/map/components/UnitStack/FlightEngines.test.tsx`.
**Changed**: `shared/ui/Unit/engines.ts`, `domains/battle/{BattleFleet.tsx, BattleVolley.tsx, BattleOverlay.module.css,
superDreadnoughtFx.test.tsx}`, `domains/map/components/{UnitStack.tsx, UnitStack.module.css, UnitStack/FlightEngines.tsx,
UnitStack/FlightEngines.module.css}`, `pages/DevUnitHardwarePage.tsx` (all under `frontend/src/`).

**Dev page** `/dev/units`: `view=battle&version=1|2&side=left|right&at=<ms>[&entry=1]` (`entry=1` plays the arrival),
`view=flight&at=<ms>` (production `Unit` + `FlightEngines` over the map, Sol dn next to the Super Dreadnought),
`view=map&zoom=1|0.4`. The look switch and the gallery are gone.

**Stills** (`frontend/test-results/T-0138/`; the older A-/B- stills were deleted):
`final-battle-{I,II}-entrance.png` + `-entrance-zoom.png` (sweep + ignition, at 3080 ms), `final-battle-{I,II}-flight.png`
(salvo in flight; II shows two relay eyes beside the lower ship), `final-battle-{I,II}-impact.png`,
`final-map-flight-ignition.png` + `-zoom.png` (I panel | II panel, Sol dn flying next to it), `final-map-flight-cruise.png`,
`final-map-rest-100.png` + `-zoom.png` and `final-map-rest-40.png` (plain sprites; II with its faint halo).

**QA** (frontend/): `npx tsc --noEmit -p tsconfig.app.json`: no errors. `npx eslint src/shared/ui src/domains/battle
src/domains/map src/pages/DevUnitHardwarePage.tsx`: clean. `npx vitest --run src/shared/ui src/domains/battle src/domains/map
src/styles`: 70 files, 447 passed. `npm run build`: built (only the existing chunk-size warning). `uv run pytest -q
tests/test_tickets.py`: 3 passed. Skipped: backend QA (frontend only), full vitest suite, e2e.

**Row text for R64 / `ANIMATIONS_LORE.md`** (draft; I did not edit those files): "Super Dreadnought I/II (L1Z1X):
plain sprite. Red plasma drive (II hotter, longer). Battle window: slightly larger hull (II more). Entrance: a red
optical-array sweep runs bow to stern as it arrives, then the drive ignites (II: two sweeps and a bow flare).
Shot: red plasma-battery bolts (II triple with ion wake and shock ring); II fires every second bolt from a red
optical eye that opens in space beside it (Mindnet relay). II: red bow glow and a faint red field in battle,
a faint static red halo on the map. Source: sdn2 flavour text, `entities/lore/cardLore.ts`, 'black iron and red
optical arrays ... plasma batteries'."

**For the orchestrator**:
- `resolveFactionUnit` now returns a value for every faction unit (e.g. Sol carriers). Only `data-faction-unit` and the
  table lookups react to it, and units without a `FACTION_MOTION` row are unchanged.
- The map halo shows only through `UnitStack` (board stacks). Other `<Unit>` places (hand, panels, table) stay plain.
- Found earlier: a CSS `?raw` import is empty under vitest. The tests read CSS with `readFileSync(resolve(__dirname, ...))`.

## Decision (user, 2026-12-06)

Neither A nor B as built. Hull parts are dropped for every unit (they cannot work for infantry, fighters, PDS,
docks), and scale too. Ship variant B **without the scale**: engine colour/length/flicker per version, the shot
effect per version, the II bow glow in battle, plus one special entrance for the Super Dreadnought in the battle
window (and, if it fits, on the map flight replay). Delete variant A, the scale code and the look switch; the map
at rest shows the plain sprite. Update the tests and stills (`frontend/test-results/T-0138/final-*`).

## Out of scope

- `src/` (backend), sprite sheets, the other seven U1 units and The Table's Grace (they follow the accepted variant).
- The T-0137 side notes (Super Dreadnought II card outside a game, Prototype War Sun without player data).
