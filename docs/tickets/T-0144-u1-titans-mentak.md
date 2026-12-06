---
id: T-0144
title: U1 Titans and Mentak - Saturn Engine, Hel-Titan, Corsair
status: done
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

## Progress

- Findings: Corsair `mentak_cruiser3` upgrades from GENERIC `cruiser2` in `assets/data/units/te_units.json:345`
  (see the correction below: the frontend record does not).
  Hel-Titan (`pok.json:1249-1289`) is a structure + ground force: ground battle only (defender, asyncId `pd`, generic
  `shell` weapon); its SPACE CANNON fires on the MAP (`entities/replay/cannonVolley.ts`, laser `color: "cannon"`,
  effects `cannonFlash`/`cannonImpact` in `layers/MapUnitTransitionLayer.tsx`), not in the battle window.
  Cruisers fire missiles by default (`BattleVolley.tsx` `MISSILE_BASES`): the new looks skip the missile like the SDN.
- Design: key `data-ca="se:1|se:2|corsair"` (cruisers) and `data-pd="ht:1|ht:2"` (Hel-Titan ground) on ship/beam/
  muzzle/impact; `cruiserLookOf`/`titanLookOf` in factionUnit.ts; `.caFx`/`.pdFx` spans; `cruiserOrigin`/`titanOrigin`;
  map cannon `look` on `MapCombatLaser`/`MapFlightEffect`; dev page `view=cruiser|titan|caflight|cannon|all144`.
- Done (tsc clean): factionUnit.ts (`factionUnitOf` generic-upgrade fix, `FACTION_CRUISERS`, `cruiserLookOf`,
  `HEL_TITAN`, `titanLookOf`); engines.ts 3 rows; BattleFleet (`data-ca`/`data-pd`, `.caFx`/`.pdFx`); BattleVolley
  (`caOf`, `pdOf`, `cruiserOrigin`, `titanOrigin`, `originOf`, no missile for `ca`, no recoil for `pd`, beam
  `data-off-hull`, muzzle `--angle`, impact `--back`); BattleOverlay CSS block + last reduced-motion block;
  FlightEngines(+css); UnitStack.module.css halos; cannonVolley.ts (`cannonLookOf`, open flash, II twin barrels);
  types.ts `look`; MapUnitTransitionLayer (`MapLaser`, `MapFlightEffectMark` extracted, `data-look`) + css.
- Correction: the FRONTEND record `entities/data/units.ts:4305` has no `upgradesFromUnitId`, so the Corsair
  already resolves as `mentak_cruiser3` (level 1); the `factionUnitOf` change was reverted. Instead
  `UNLOCKED_ONLY` keeps the no-player fallback from picking the Corsair, and the Corsair look/halo ignore level.
- Done: dev page views, test `domains/battle/cruiserTitanFx.test.tsx` (17 pass), tsc + eslint clean.
- Done: 27 stills in `frontend/test-results/T-0144/` (script piped to `node -`, no file), servers :8144/:5344
  stopped. Tuned after the first look: thicker Saturn Engine entrance streaks, bigger Hel-Titan flakes.
- Done: full ticket QA, Result.

## Result

Motion only, no hull parts, plain sprites at rest. Every look below is new: no shot, entrance or aura repeats one
from T-0138, T-0141, T-0142 or T-0143. Motif sources are the flavour texts in `frontend/src/entities/lore/cardLore.ts`
(`titans_cruiser`, `se2`, `mentak_cruiser3`, `mentakbt`, `titans_pds`, `ht2`). Palettes come from
`assets/factions/titans.png` (magenta on silver) and `mentak.png` (amber on black iron). Card data checked:
`assets/data/units/pok.json:1178-1289`, `te_units.json:345`.

| | Saturn Engine I / II (Titans cruiser) | Corsair (Mentak, one version) | Hel-Titan I / II (Titans PDS + ground force) |
|---|---|---|---|
| Where it shows | space battle, map flight | space battle, map flight | ground battle (defender) and the MAP Space Cannon volley |
| Drive | magenta-white fusion drive with a slow core throb, ×1.25 (II ×1.6, faster throb, glow) | hot amber over black iron, afterburner kicks with the nozzles out of step, ×1.5 | none (monolith) |
| Shot | **fusion lance**: a broad beam that pushes out from the bow and bites at the 0.9 s hit, then thins; the bow blooms; hit = stone-grey shards from a magenta flash. Never the cruiser missile | dark dart with an amber tip; hit = amber flash plus **three brass "prize" glints flying back** to the Corsair's side. Never the cruiser missile | ground: the magenta seam **charges** for about 1 s, then a flat **rail round** streaks out (no arcing shell, no recoil) and its rail line lingers; hit = a magenta plasma spike with shale chips |
| Off-hull (II / Corsair) | II: every 2nd lance fires from a point **ahead on the line**, reached by a stone-grey closing dash ("keep closing") | every 2nd dart from the target's **blind spot behind it**: a black-iron shadow with an amber rim opens there, the dart waits in it, then strikes fast | II: every 2nd round from a **plasma barrel raised above a shoulder**, left and right in turn |
| Map Space Cannon | - | - | before the first bolt the monolith **splits open** on a magenta seam (stone halves part). Bolts are magenta rail rounds with a glowing rail line, hits a magenta burst with a stone-grey ring. II: **twin barrels** beside the planet (bolts alternate left and right), thicker rounds, wider split, bigger burst |
| Entrance | **flank-speed streaks** behind the stern collapse into it as it brakes (II: denser, plays twice) | a black-iron **slash with amber edges** draws itself diagonally across where it settles | the monolith **wakes**: lichen, moss and shale chips peel off and fall, a magenta seam glows down its middle (II wider) |
| Aura | II: a stone-grey **brace arc** on the bow, flaring now and then as if a broadside breaks on it | three **brass glints** slowly circling it | II: a **stone stamp** presses down at its foot every ~3 s ("bays stamping out fresh infantry") |
| Battle size | ×1.05 / ×1.12 | ×1.12 | ×1.06 / ×1.14 |
| Map flight launch | magenta speed streaks shoot out behind it | black slash with amber edges | - |
| Map at rest | II: faint magenta halo | faint amber halo on black iron | II: faint stone-grey halo with a magenta seam |

**Timing**: the cruiser entrance is `.caFx::before` while `.formation:not([data-entered])`. It is keyed to the settle
time `--ca-at` = `rank*0.32s + ph*0.16s + 2.2s`. Saturn Engine streaks start 0.4 s earlier (II: 0.6 s, ×2) and the
Corsair slash 0.35 s earlier. The Hel-Titan entrance plays at 0.5 s (defender), or on touchdown if it is ever on the left.
Shots keep the existing hit times. The lance reaches the target at 76 % of 1.15 s. The Corsair blind-spot dart
leaves 0.56 s after its delay and flies 0.34 s, so it still lands at 0.9 s; its muzzle opens 0.25 s earlier (`s.relay`).
The Hel-Titan rail leaves at 72 % of the 1.5 s shell time. On the map, the cannon "open" flash starts 360 ms before the
first bolt of each Hel-Titan roll group and lasts 900 ms, and the rail line lasts the bolt plus 700 ms.
**Reduced motion**: `.caFx`/`.pdFx` ::before/::after and `.ship[data-ca]:not([data-damaged]) .engine` get
`animation: none` and the entrances are hidden. These rules are in the LAST reduced-motion block of
`BattleOverlay.module.css`. Shots are in the volley layer, and the map cannon is in `.laserPath`/`.flightEffect`;
both are already hidden. Flight engines are already hidden.

**Files** (all under `frontend/src/`):
- Changed: `shared/ui/Unit/factionUnit.ts` (`FACTION_CRUISERS`, `cruiserLookOf`, `HEL_TITAN`, `titanLookOf`, `UNLOCKED_ONLY`
  so the no-player fallback never picks the Corsair) and `shared/ui/Unit/engines.ts` (3 rows).
- Changed: `domains/battle/BattleFleet.tsx` (`data-ca`/`data-pd`, `.caFx`/`.pdFx`, `--sdn-scale`) and
  `domains/battle/BattleVolley.tsx` (`caOf`, `pdOf`, `cruiserOrigin`, `titanOrigin`, a shared `originOf`, no missile
  for `ca`, no recoil for `pd`, `ca` in `shotKind`, attributes on beam/muzzle/impact, beam `data-off-hull`, muzzle
  `--angle`, impact `--back`).
- Changed: `domains/battle/BattleOverlay.module.css` (new block before the last reduced-motion block, plus rules in that block).
- Changed: `domains/map/components/UnitStack/FlightEngines.tsx` + `.module.css` (`data-ca`, `.ignite` per look) and
  `domains/map/components/UnitStack.module.css` (halos).
- Changed: `entities/replay/types.ts` (`look?` on `MapCombatLaser`/`MapFlightEffect`) and `entities/replay/cannonVolley.ts`
  (`cannonLookOf`, open flash, II twin barrels, `TITAN_*` constants).
- Changed: `domains/map/components/layers/MapUnitTransitionLayer.tsx`: `MapLaser` and `MapFlightEffectMark` are now
  exported components (same markup plus `data-look`), so the dev page draws the production marks. `.module.css` has the
  Hel-Titan cannon rules.
- Changed: `pages/DevUnitHardwarePage.tsx`, new views:
  - `view=cruiser&unit=se|corsair|all&version=1|2&at=<ms>[&entry=1]`
  - `view=titan&version=1|2&at=<ms>[&entry=1]`
  - `view=all144&version=1|2&at=<ms>[&entry=1]`
  - `view=caflight&at=<ms>`
  - `view=cannon&at=<ms>`, which runs the real `buildCannonVolley`.
- New: `domains/battle/cruiserTitanFx.test.tsx` (17 tests).

**Stills** (`frontend/test-results/T-0144/`, 27 files):
- Saturn Engine: `se-<I|II>-entrance|flight|impact.png`.
- Corsair: `corsair-entrance|flight|blindspot|impact.png`.
- Hel-Titan: `ht-<I|II>-entrance|charge|flight|impact.png`.
- All units of this ticket in one battle: `all-<I|II>-flight.png` and `all-<I|II>-entrance.png`.
- Map: `map-flight-launch|cruise.png` (plain cruiser, Saturn Engine I/II, Corsair) and `map-cannon-open|flight|impact.png`
  (plain PDS, Hel-Titan I, II).

The stills were taken against a temporary `scripts/e2e_server.py --port 8144` and vite :5344. Both are stopped. The
Playwright script was piped to `node -`; no file was written.

**QA** (frontend/, final tree):
- `npx tsc --noEmit -p tsconfig.app.json`: no errors.
- `npx eslint src/shared/ui src/domains/battle src/domains/map src/domains/game-shell src/pages/DevUnitHardwarePage.tsx
  src/entities/replay`: clean.
- `npx vitest --run src/shared/ui src/domains/battle src/domains/map src/domains/game-shell src/styles src/entities/replay`:
  144 files, 962 passed.
- `npm run build`: built (only the existing chunk-size warning).
- Skipped: backend QA (frontend only), e2e, and a live game (dev page and unit tests only).

**Row text for R64 64.6 / `ANIMATIONS_LORE.md`** (draft; those files are not edited):
- "Saturn Engine I/II (Titans): plain sprite. Magenta-white fusion drive with a slow core throb (II longer, faster). Shot:
  a fusion lance that pushes out from the bow and bites, with stone-grey shards on the hit; never a missile. Entrance:
  flank-speed streaks collapse into the stern as it brakes. II: every second lance fires from a point ahead on the line,
  reached by a stone-grey closing dash; a stone-grey brace arc on the bow flares now and then; faint magenta halo on the
  map. Source: titans_cruiser 'an ancient fusion core ... at flank speed'; se2 'Stone-gray armor plates ... built to take
  a dreadnought's broadside and keep closing'."
- "Corsair (Mentak, flipped The Table's Grace; one version, the third cruiser level): plain sprite. Hot amber drive on black
  iron with afterburner kicks. Shot: a dark dart with an amber tip; on a hit, three brass glints, its share of the prize, fly
  back to it. Every second dart comes from the target's blind spot behind it, where a black-iron shadow with an amber rim
  opens. Entrance: a black slash with amber edges cuts across where it settles. Brass glints circle it; faint amber halo on
  the map. Source: mentak_cruiser3 'cutting through the blockade's blind spot. We didn't come to trade broadsides';
  mentakbt 'takes a fair share of the prize'."
- "Hel-Titan I/II (Titans PDS, also a ground force): plain sprite. Space Cannon on the map: the monolith splits open on a
  magenta seam, then magenta rail rounds leave glowing rail lines (II: twin barrels beside the planet, firing left and
  right in turn). Ground battle: it charges, then fires a flat rail round with a lingering rail line, with no recoil; a
  magenta plasma spike on the hit. Entrance: lichen, moss and shale peel off while the seam glows. II: every second round
  from a barrel raised above a shoulder, and a stone stamp presses down at its foot now and then; faint stone-grey halo on
  the map. Source: titans_pds 'lichen peel away ... stone shoulders split open, revealing both orbital plasma rails and
  armored legs built to hold the ground'; ht2 'Plasma barrels rose from the collarbone plates while internal bays began
  stamping out fresh infantry'."

**For the orchestrator**:
- Ticket step 1 asks for "I and II" per unit. The Corsair has one version only (`te_units.json`: a third cruiser
  level). It gets one top-level look with every effect a II has (off-hull shot, aura, halo) and the largest cruiser
  size step.
- The Hel-Titan's SPACE CANNON is not in the battle window (`BattleLogEntry.phase` has no Space Cannon). Its main look
  is on the map volley (`cannonVolley.ts`): a planet roll group of a player who owns the Hel-Titan. Space Cannon
  **Defense** during an invasion is not drawn on the map today, so it has no Hel-Titan look. Confirm, or open a ticket.
- Data note: the frontend record `entities/data/units.ts` of `mentak_cruiser3` has no `upgradesFromUnitId` (the
  assets JSON has `cruiser2`). It therefore resolves as its own faction unit, and a test fails if that changes.
- Sound unchanged: the Saturn Engine lance plays the laser sound and the Corsair the plasma sound (cruisers otherwise
  play missiles).
- Parallel session: vite showed a change to `domains/battle/BattleUnitHover.tsx` during my block that I did not make.
  My QA ran on the combined tree.

## Out of scope

- `src/` (backend), sprite sheets, hull-attached parts, other U1 units, flagships and mechs.
