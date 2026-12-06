---
id: T-0142
title: U1 destroyers - Strike Wing Alpha, Exile, Linkship
status: review
owner: designer
scope: frontend
created: 2026-12-06
---

## Goal

Each of these faction units, version I and II, is recognisable in the battle window and on the map flight by its
own motion, and version II is clearly the bigger show. Units: Strike Wing Alpha I/II (Argent, `argent_destroyer`/`2`), Exile I/II (Crimson, `crimson_destroyer`/`2`), Linkship I/II (Ral Nel, `ralnel_destroyer`/`2`).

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
- Notes: Three destroyers side by side must not read alike: different engine colour/shape, different shot, different entrance. Anti-fighter barrage of Strike Wing Alpha may get its own barrage look.

## Steps

1. Per unit: row in `engines.ts`, engine look, shot I and II, entrance, II aura/halo; add the units to `/dev/units`.
2. Tests (vitest): each unit resolves I vs II from `unitsOwned`; the effect is present only for that unit;
   reduced motion turns the new motion off.
3. Stills into `frontend/test-results/T-0142/`: per unit, battle I and II (entrance, shot in flight, impact) and,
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

## Progress

- Design (lore: cardLore.ts argent_destroyer/swa2, crimson_destroyer/exile2, ralnel_destroyer/linkship2):
  key `data-dd="swa|exile|link:<level>"` on ship/beam/muzzle/impact and on the FlightEngines group;
  `destroyerLookOf` in factionUnit.ts; `destroyerOrigin` in BattleVolley.tsx; `.ddFx` span in BattleFleet
  (::before entrance, ::after II aura); CSS block at the end of BattleOverlay.module.css.
- Done: code (factionUnit.ts, engines.ts, BattleFleet, BattleVolley, BattleOverlay CSS block before the last
  reduced-motion block, which now holds both infFx and ddFx rules), FlightEngines(+css), UnitStack.module.css halos,
  dev page `view=destroyer|ddflight`, test `destroyerFx.test.tsx` (16 pass), tsc clean.
- Done: stills, full QA, Result.

## Result

Motion only, no hull parts. Each destroyer has its own drive, shot, entrance and II aura. Each II also fires
every second shot from somewhere off the hull (`destroyerOrigin`, muzzle `data-relay`). There is a battle-only
size step (I ×1.04, II ×1.10) and a faint static II halo on the map. Motif sources are the flavour texts in
`frontend/src/entities/lore/cardLore.ts` (`argent_destroyer`, `swa2`, `crimson_destroyer`, `exile2`, `ralnel_destroyer`, `linkship2`).

| | Strike Wing Alpha (Argent) | Exile (Crimson) | Linkship (Ral Nel) |
|---|---|---|---|
| Drive | steady gold, **no flicker**, ×1.2 (II ×1.45 + glow) | baffled: short, dim iron-red, no glow, ×0.6 (II ×0.45, dimmer) | longest, thin signal-green, fast stepped flicker ×1.45 (II ×1.8, faster); dashed wake |
| Shot I | twin gold autocannon tracers side by side, twin muzzle flash, raking hit = three small gold flashes | thin crimson-magenta slash out of a breach slit that tears open at the hull; the hit is a crossed-slash cut, no fireball | a train of green data packets, square handshake ping at the muzzle; the hit is target-lock brackets snapping shut |
| Shot II | longer, hotter tracers; every 2nd shot from a **wingman**: a gold chevron dives in ahead and beside the ship, fires and pulls out | longer slash with a dark wake; every 2nd shot leaves a big **breach that opens near the target** | longer packet train; every 2nd shot from **the batteries behind the line**, where a telemetry dish ping fires it |
| AFB | short twin flak darts, a gold starburst on the fighter | (generic flak) | (generic flak) |
| Entrance | a gold formation chevron streaks in from behind and folds onto it (II bigger, brighter) | a crimson breach tears open where it settles and seals (II taller, more glow) | green telemetry rings ping out (II: an extra ring, plays twice) |
| II aura | faint gold chevron under the hull, breathing | **cloak**: the hull fades to a shadow every ~6 s with a crimson rim | telemetry sweep wedge turning around the hull |
| Map flight | gold steady flame, gold chevron flash at launch | dim short flame, crimson breach slit at launch | green flickering flame, dashed wake, telemetry ring at launch |
| Map at rest | II: faint gold halo | II: dark shadow with a faint crimson edge | II: faint green halo |

Timing: the entrance is `.ddFx::before` while `.formation:not([data-entered])`, keyed to the SDN settle time
(`--rank*0.32s + --ph*0.16s + 2.2s`). The Strike Wing Alpha chevron starts 0.25 s earlier and the Exile breach
0.55 s earlier, so the ship comes out of it. Relay muzzles open 0.25 s before their shot (the existing `s.relay` delay).
Reduced motion: `.ddFx::before/::after` and the Exile II cloak get `animation: none`, and the entrance is hidden.
The rule sits in the LAST reduced-motion block of `BattleOverlay.module.css`, merged with the infantry rules
because both tests read the last block. Shots live in the volley layer, which is already hidden. The flight
engine group is already hidden.

**Files** (all under `frontend/src/`):
- Changed: `shared/ui/Unit/factionUnit.ts` (`FACTION_DESTROYERS`, `destroyerLookOf`) and `shared/ui/Unit/engines.ts` (3 rows).
- Changed: `domains/battle/BattleFleet.tsx` (`data-dd`, `.ddFx` span, `--sdn-scale`) and `domains/battle/BattleVolley.tsx`
  (`ddOf`, `destroyerOrigin`, `dd` in `shotKind`/Shot, `data-dd` on beam/muzzle/impact, `data-afb` on muzzle).
- Changed: `domains/battle/BattleOverlay.module.css` (new block before the final reduced-motion block).
- Changed: `domains/map/components/UnitStack/FlightEngines.tsx` + `.module.css` (`data-dd`, launch accent via `.ignite`)
  and `domains/map/components/UnitStack.module.css` (II halos).
- Changed: `pages/DevUnitHardwarePage.tsx` (`view=destroyer&unit=swa|exile|link|all&version=1|2&at=<ms>[&entry=1][&afb=1]`,
  `view=ddflight&at=<ms>`; player colours orange / red / blue vs purple Letnev).
- New: `domains/battle/destroyerFx.test.tsx` (16 tests).

**Stills** (`frontend/test-results/T-0142/`): `<swa|exile|link>-<I|II>-entrance.png`, `-flight.png` (500 ms) and
`-impact.png` (1150 ms); `all-I-flight.png` and `all-II-flight.png` (the three looks stacked); `swa-II-afb.png`;
`map-flight-launch.png` and `map-flight-cruise.png` (plain destroyer plus all six). Shot against a temporary
backend :8142 and vite :5342, both stopped afterwards. Each entrance still needs a fresh browser context, because
`sessionStorage` `battle:arrived` skips the arrival.

**QA** (frontend/): `npx tsc --noEmit -p tsconfig.app.json` no errors; `npx eslint src/shared/ui src/domains/battle
src/domains/map src/domains/game-shell src/pages/DevUnitHardwarePage.tsx` clean; `npx vitest --run src/shared/ui
src/domains/battle src/domains/map src/domains/game-shell src/styles` 137 files, 837 passed; `npm run build` built
(only the existing chunk-size warning). Skipped: backend QA (frontend only), e2e.

**Row text for R64 64.6 / `ANIMATIONS_LORE.md`** (draft; those files are not edited):
- "Strike Wing Alpha I/II (Argent): plain sprite. Steady gold drive that never flickers. Shot: twin gold autocannon
  tracers, raking hits; anti-fighter barrage as twin flak darts with gold starbursts. Entrance: a gold formation
  chevron streaks in and folds onto it. II: every second shot from a wingman chevron diving in beside it, a gold
  chevron breathing under the hull, faint gold halo on the map. Source: argent_destroyer 'Gull-winged and flown by
  zealots who never break formation'; swa2 'dove in tight formation through the flak bursts, their twin autocannons raking'."
- "Exile I/II (Crimson): plain sprite. Baffled drive: short, dim iron-red. Shot: a thin crimson slash out of a
  breach that tears open at the hull; the hit is a cut. Entrance: a crimson breach opens where it settles and seals.
  II: every second slash leaves a breach that opens near the target, and the hull fades to a shadow now and then
  (cloak); a dark halo on the map. Source: crimson_destroyer 'drops out of a crimson breach, rakes the convoy's
  escorts, and vanishes'; exile2 'baffled exhaust ports ... slip past orbital sensor buoys'."
- "Linkship I/II (Ral Nel): plain sprite. The longest, fastest-flickering signal-green drive. Shot: a train of green
  data packets; target-lock brackets snap shut on the hit. Entrance: telemetry rings ping out. II: every second
  shot fires from the batteries behind the line, where a dish ping fires it; a telemetry sweep turns around the hull;
  faint green halo on the map. Source: ralnel_destroyer 'feeds live targeting telemetry across the entire
  consortium squadron'; linkship2 'telemetry dishes ... feeding unified firing solutions ... to the consortium's heavy batteries'."

**For the orchestrator**:
- Sound unchanged (destroyers play the plasma sound). Muffling the Exile like the Legionnaire is possible if wanted.
- Only Strike Wing Alpha has an AFB look; Exile and Linkship AFB is the generic amber flak (they have AFB too).
- The `.ignite` launch span keeps its `data-sdn-ignite` attribute name for destroyers (no rename, to keep the T-0138 test).
- The Exile II cloak animates the battle sprite's `opacity`/`filter`; a hit flinch (WAAPI `filter`) briefly wins over it.

## Out of scope

- `src/` (backend), sprite sheets, hull-attached parts, other U1 units, flagships and mechs.
