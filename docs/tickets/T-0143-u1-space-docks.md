---
id: T-0143
title: U1 space docks - Floating Factory, Dimensional Tear, Helios
status: done
owner: designer
scope: frontend
created: 2026-12-06
---

## Goal

Each of these faction units, version I and II, is recognisable in the battle window and on the map flight by its
own motion, and version II is clearly the bigger show. Units: Floating Factory I/II (Saar, `saar_spacedock`/`2`), Dimensional Tear I/II (Cabal, `cabal_spacedock`/`2`, the existing Dimensional Tear token stays), 4X41C "Helios" V1/V2 (Bastion, `bastion_spacedock`/`2`).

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
- Notes: Docks do not fire in combat: the look lives in a light aura (II only on the map), the production moment and the map flight (Floating Factory moves). Keep the map calm.

## Steps

1. Per unit: row in `engines.ts`, engine look, shot I and II, entrance, II aura/halo; add the units to `/dev/units`.
2. Tests (vitest): each unit resolves I vs II from `unitsOwned`; the effect is present only for that unit;
   reduced motion turns the new motion off.
3. Stills into `frontend/test-results/T-0143/`: per unit, battle I and II (entrance, shot in flight, impact) and,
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

- Findings: no dock has a combat value (`assets/data/units/pok.json` `saar_spacedock`/`2`, `cabal_spacedock`/`2`;
  `te_units.json` `bastion_spacedock`/`2`), and the battle unit row needs `hitsOn: int` (`src/api/schemas/combat.py:203`),
  so docks never appear in the battle window: no shot, no battle entrance. Floating Factory is not `isShip`
  (generic `sd`), so `UnitStack.tsx:160-164` gives it no flight engines today.
- Production moment = the `added` map transitions (`entities/replay/transitionPlanning.ts:207`) in a system that holds the
  faction's dock: rendered in `MapUnitTransitionLayer.tsx` over the dock, plus a per-look pop of the produced stack.
- Design: key `dockLookOf` in factionUnit.ts (`ffac|tear|helios:<level>`); `DockForge` (map layer); Floating Factory
  thrusters in flight (new `DockThrusters`); II static halo in `UnitStack.module.css`; dev page `view=dock`.
- Done (tsc clean): `factionUnit.ts` FACTION_DOCKS/dockLookOf; `engines.ts` 3 rows; `layers/dockForgePlan.ts`
  (planDockForges, forgeLookFor), `layers/DockForge.tsx` + `.module.css`; `MapUnitTransitionLayer.tsx` renders forges and
  passes `dockForge`; `UnitStack.tsx` `data-dock-forge` + `DockThrusters` for a flying Floating Factory;
  `UnitStack/DockThrusters.tsx`, `FlightEngines.module.css` `.dockEngines`; `UnitStack.module.css` halos + pops.
- Done: dev page `view=dock&unit=ffac|tear|helios|all&version=1|2&at=` and `view=dockflight&at=`; test
  `domains/map/components/layers/dockForge.test.tsx` (15 pass).
- Done: stills (26 files, `frontend/test-results/T-0143/`), servers :5343/:8143 stopped. Fixed a mojibake "Skip"
  glyph my PowerShell rewrite introduced in `MapUnitTransitionLayer.tsx`.
- Done: final QA re-run, Result.

## Result

Motion only, no hull parts. **No dock has a combat value** (`assets/data/units/pok.json` `saar_spacedock`/`2`,
`cabal_spacedock`/`2`; `te_units.json` `bastion_spacedock`/`2`), and the battle unit row needs `hitsOn: int`
(`src/api/schemas/combat.py:203`). So docks never appear in the battle window: there is no shot, battle entrance or
battle size step. The look lives in three places:
1. The **production moment** on the map. When `added` map transitions (`entities/replay/transitionPlanning.ts:207`)
   put units of a faction into a system that holds that faction's own dock, the dock plays its forge and the new units
   appear in that dock's own way.
2. The **Floating Factory's map flight**.
3. A faint static **II halo** on the map.

Motif sources are the flavour texts in `frontend/src/entities/lore/cardLore.ts`: `saar_spacedock`, `ffac2`,
`cabal_spacedock`, `dt2`, `bastion_spacedock`, and `helios2` (technology and feature lore).

| | Floating Factory (Saar) | Dimensional Tear (Cabal) | 4X41C "Helios" (Bastion) |
|---|---|---|---|
| Production I | arc welds stutter at 3 points around the hull, sparks fall | a jagged violet wound (zig-zag slit) opens above the dock, its rim swirls, 4 debris specks spiral in, then it seals | 2 plasma gantry rails light under the dock, a plasma bead cycles along each |
| Production II | 5 bigger welds + the ore smelters glow molten under it | wider, longer wound, 7 debris specks, violet haze bleeds out | 4 rails ("redundant conduits") + two hex shield pylons flare at the rail ends |
| Produced units appear | welded out hot: white-orange glow that cools | crawl out: squeezed thin, violet-to-flesh glow, then whole | dropped onto the rails from above with a plasma-blue flash |
| Map flight | I: two mismatched salvaged thrusters, sooty orange, one sputters. II: five even long white-orange burners on the ring + an asteroid-gravel wake. Burners sit on the rim that trails the course; the art stays upright (a dock is not a ship) | does not move | does not move |
| Map at rest | II: faint molten-orange halo | II: faint violet halo (the Dimensional Tear token stays) | II: faint plasma-blue halo |

The plain dock keeps the generic gold pop and plays no forge. This is shown first in `all-*` stills.

**Timing**: the forge starts `FORGE_LEAD_MS` = 320 ms before the first produced unit of that system and faction
(`delayMs` of the earliest `added` transition). It runs once: I is about 1.5-1.7 s, II about 2.1-2.6 s. The units keep the
existing 760 ms `added` slot with a per-look keyframe. The forge is in the map replay layer, so it never blocks, and
Skip/Esc ends it with the replay. Flight: `dockBurn` for `--map-flight-duration` (history), or `[data-thrust]` on
routed live flights, the same as the ship engines.

**Reduced motion**: `DockForge.module.css` has its own block that hides `.forge`. The produced-unit pop is inside
`.mapTransition`, which reduced motion already hides (`UnitStack.module.css`). The thrusters carry the `.engines`
class, which reduced motion already hides (`FlightEngines.module.css`). The halos are static.
**Not** in the last reduced-motion block of `BattleOverlay.module.css`: nothing of the docks is in the battle window.

**Files** (all under `frontend/src/`):
- Changed: `shared/ui/Unit/factionUnit.ts` (`FACTION_DOCKS`, `dockLookOf`) and `shared/ui/Unit/engines.ts` (3 rows: Floating
  Factory drive I ×1 / II ×1.6; scale 1).
- New: `entities/replay/dockForges.ts` (`planDockForges`, `forgeLookFor`, `FORGE_MS`, `forgesEndMs`; moved here from
  `layers/dockForgePlan.ts` in the review fixes), `layers/DockForge.tsx` and
  `.module.css`, `UnitStack/DockThrusters.tsx`, and the test `layers/dockForge.test.tsx` (15 tests).
- Changed: `layers/MapUnitTransitionLayer.tsx` (renders the forges, passes `dockForge`) and `UnitStack.tsx` (`dockForge`
  prop → `data-dock-forge` on both wrappers; `DockThrusters` for a flying Floating Factory).
- Changed: `UnitStack.module.css` (II halos, three produced-unit pops) and `UnitStack/FlightEngines.module.css`
  (`.dockEngines`, `.gravel`).
- Changed: `pages/DevUnitHardwarePage.tsx` (`view=dock&unit=ffac|tear|helios|all&version=1|2&at=<ms>`,
  `view=dockflight&at=<ms>`). The dock view runs the real `planDockForges` over a one-tile board.

**Stills** (`frontend/test-results/T-0143/`, 26 files, taken against temporary vite :5343 and backend :8143, both stopped):
- Per unit and version: `<ffac|tear|helios>-<I|II>-forge-start.png` (650 ms), `-forge-peak.png` (1050 ms) and `-produced.png` (3200 ms).
- Comparison: `all-<I|II>-forge-start|forge-peak|rest.png` (plain dock + the three).
- Flight: `ffac-flight-launch.png` and `ffac-flight-cruise.png` (I and II, flying east and north-west).

**QA** (frontend/, re-run on the final tree):
- `npx tsc --noEmit -p tsconfig.app.json`: no errors.
- `npx eslint src/shared/ui src/domains/battle src/domains/map src/domains/game-shell src/pages/DevUnitHardwarePage.tsx`:
  clean.
- `npx vitest --run src/shared/ui src/domains/battle src/domains/map src/domains/game-shell src/styles`: 140 files,
  863 passed.
- `npm run build`: built (only the existing chunk-size warning).
- Skipped: backend QA (frontend only), e2e, and the live production flow in a real game. The production moment was
  checked only through the dev page and unit tests.

**Row text for R64 64.6 / `ANIMATIONS_LORE.md`** (draft; those files are not edited):
- "Floating Factory I/II (Saar): plain sprite; no combat value, so not in the battle window. Production: arc welds
  stutter around the hull and sparks fall, and the new units appear welded out hot (II: more welds and the ore smelters
  glow molten under it). Map flight: thrusters on the rim that trails its course: I two mismatched salvaged burners, one
  sputtering; II five even, long burners and a wake of asteroid gravel. II: faint molten-orange halo on the map. Source:
  saar_spacedock 'Welded from stripped freighter hulls and propelled by salvaged thrusters'; ffac2 'Massive maneuvering
  thrusters ignited along the lower ring ... gantries, ore smelters ... out of the asteroid belt'."
- "Dimensional Tear I/II (Cabal): plain sprite, the Dimensional Tear token stays; no combat value, so not in the battle
  window. Production: a jagged violet wound opens above the dock, its rim swirling and pulling debris in, and the new
  units crawl out of it with a violet-to-flesh glow (II: a wider wound bleeding violet haze). II: faint violet halo on
  the map. Source: cabal_spacedock 'A jagged violet wound ... pulling loose orbital debris into its swirling rim while
  fresh flesh-and-steel hulls crawl out of the tear'; dt2 'Violet haze bled from the widening wound'."
- "4X41C "Helios" V1/V2 (Bastion): plain sprite; no combat value, so not in the battle window. Production: plasma gantry
  rails light up under the dock with a plasma bead cycling along them, and the new units drop onto the rails with a
  blue flash (II: doubled rails and two shield pylons flaring). II: faint plasma-blue halo on the map. Source:
  bastion_spacedock 'keeps its plasma gantries cycling'; helios2 'redundant plasma conduits' and 'shrapnel peppered
  the shield pylons ... a fresh cruiser frame dropped onto the assembly rails'."

**For the orchestrator**:
- Ticket step 1 asks for "shot I and II" and an entrance in battle. The data gives docks no combat, so I built the
  production moment instead, following the ticket note and the brief. Confirm this reading.
- The forge triggers on **any** `added` units of the dock owner in that system, so units placed by an ability there
  would also play it. Distinguishing real PRODUCTION would need a production fact from the Activity feed (backend).
- The Floating Factory has no flight engines without this change: generic `sd` is not `isShip`, and
  `UnitStack.tsx` only lights `FlightEngines` for ships. Its art stays upright in flight; only the burners turn with
  the course (the overall start → end direction, also on routed multi-hop flights).
- Sound unchanged (there is no production sound).
- A parallel session edited `domains/battle/*` and the hero layers during this block. My QA ran on the combined tree.

**User verdict (2026-12-06)**: accepted ("doki super"). (1) production moment = right reading; (2) ability
placements triggering it is accepted for now; (3) upright Floating Factory art with turning thrusters is fine.

**Review fixes**:
1. **Replay ends before the forge.** The planner moved to `entities/replay/dockForges.ts`, so the replay plan can
   use it without `entities` importing from `domains`. `FORGE_MS` holds each forge's length (longest part +
   stagger, from the CSS), and `forgesEndMs` gives the last forge's end. `finalizeReplayPlan` takes a new
   `extraEndMs`; `buildAuthoritativeMapReplay` passes `forgesEndMs(planDockForges(transitions, current))`
   (`historicalMapTransitions.ts`). The replay now runs through the forge tail, and the look is unchanged.
   New test: `entities/replay/dockForges.test.ts` (5 tests). A real `buildMapReplayPlan` with a Saar / Cabal /
   Bastion dock lasts at least to the forge's end, which is past the unit's 760 ms slot. A plain dock keeps the
   plain length.
2. **Stagger was dead.** The shared part rule is now `:where(.forge > span)` (zero specificity), so the per-part
   `--k` `animation-delay` of `.weld` / `.debris` / `.rail` applies. A CSS test guards this.
3. **Guards.** `forgeLookFor` uses the same `isProducedUnit` guard as `planDockForges` (`added`, not
   `residualAsset`, `entityType === "unit"`). Tested.
4. **Nits.** Dropped the no-op Cabal / Bastion rows in `engines.ts` and left a comment in their place.
   `UnitStack` `dockForge` is now typed `DockLookKey | null`. `DockThrusters` marks the II gravel
   `data-dock-gravel`, and the test asserts it on II only.
- QA (frontend/): `npx tsc --noEmit -p tsconfig.app.json` no errors; `npx eslint src/shared/ui src/domains/battle
  src/domains/map src/domains/game-shell src/entities/replay src/pages/DevUnitHardwarePage.tsx` clean; `npx vitest --run
  src/shared/ui src/domains/battle src/domains/map src/domains/game-shell src/styles src/entities/replay` 143 files,
  942 passed; `npm run build` built (only the existing chunk-size warning). Stills not re-shot: with the stagger now
  live, the parts start up to 0.56 s later than on the stills, and the shapes and colours are the same.

## Out of scope

- `src/` (backend), sprite sheets, hull-attached parts, other U1 units, flagships and mechs.
