---
id: T-0145
title: U1 heavy ships - Exotrireme, Prototype War Sun
status: done
owner: designer
scope: frontend
created: 2026-12-06
---

## Goal

Each of these faction units, version I and II, is recognisable in the battle window and on the map flight by its
own motion, and version II is clearly the bigger show. Units: Exotrireme I/II (Sardakk, `sardakk_dreadnought`/`2`, the live sacrifice animation stays), Prototype War Sun I/II (Muaat, `muaat_warsun`/`2`, an existing proto look in `domains/battle/protoWarSun.ts` and `WarSunGates.tsx`: rework into the U1 grammar, do not duplicate).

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
- Notes: Both are big ships next to the Super Dreadnought: the three must not read alike. Note from T-0137: Prototype War Sun shows version II without player data (pre-existing bug in `BattleFleet.tsx`); fix it with the T-0138 resolver.

## Steps

1. Per unit: row in `engines.ts`, engine look, shot I and II, entrance, II aura/halo; add the units to `/dev/units`.
2. Tests (vitest): each unit resolves I vs II from `unitsOwned`; the effect is present only for that unit;
   reduced motion turns the new motion off.
3. Stills into `frontend/test-results/T-0145/`: per unit, battle I and II (entrance, shot in flight, impact) and,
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

- Findings: card data `assets/data/units/pok.json:594-639` (PWS I/II: 3 dice @3, bombard 3x3, sustain, move 1/3)
  and `:996-1037` (Exotrireme I/II: 1 die @5, bombard 4x2, sustain, move 1/2; II sacrifice ability = T-0147
  signature `exotrireme`, untouched). Lore `cardLore.ts:617` sardakk_dreadnought, `:344` exo2, `:648` muaat_warsun,
  `:385` pws2. PWS II-without-player bug: `BattleFleet.tsx:729` and `WarSunGates.tsx:50` use `lookupUnit`.
- Design: `data-exo="1|2"` (dreadnought) and the existing `data-proto="1|2"` (war sun, now from the resolver).
  Exo: ember drive, carapace slug from the ventral bay, fracture hit; II ram lunge (WAAPI) with mandible muzzle,
  collision-vector aura, bow-shock entrance. PWS: aperture muzzle + prominence stream of plasma blobs on a curved
  offset-path; II slag rain from above the target; entrance glare (I) / gantry break + slag (II); II containment ring.
- Done (tsc + eslint clean): factionUnit.ts (`EXOTRIREME`, `PROTOTYPE_WAR_SUN`, `exotriremeLevel`, `protoWarSunLevel`
  moved here; `domains/battle/protoWarSun.ts` + test deleted), engines.ts 3 rows, BattleFleet (`data-exo`, `.exoFx`,
  `.pwsFx`, `.pwsContain`, proto from resolver), BattleVolley (`exoOf`, `protoOf`, `exoOrigin`, `protoOrigin`, `ram`,
  `PROMINENCE`, `prominencePath`, `.prominence` render), BattleOverlay CSS block + last reduced-motion block, old proto
  ball/muzzle/impact rules replaced; WarSunGates (resolver, I/II css); FlightEngines(+css) `data-exo`; UnitStack halos;
  dev page `view=heavy|all145|heavyflight|heavyrest`.
- Done: test `domains/battle/heavyFx.test.tsx` (15 pass), WarSunGates.test still passes.
- Done: 22 stills in `frontend/test-results/T-0145/`, servers :8145/:5345 stopped. Tuned: denser prominence with
  tails (7/11 blobs), visible gantry struts (battle + map gate), ram lunges the whole `.hull` (composite add, one at
  a time per hull: `RAM_UNTIL`). Fixed the T-0144 test the orchestrator flagged: impacts now carry `data-relay-hit`
  (only T-0145 units), not `data-off-hull` (`BattleVolley.tsx` impact span).
- Done: full ticket QA + eslint dev page (all green), Result.

## Result

Motion only, no hull parts, plain sprites at rest. No shot, entrance or aura repeats a look from T-0138, T-0141,
T-0142, T-0143 or T-0144. Motifs come from the flavour texts in `frontend/src/entities/lore/cardLore.ts`
(`sardakk_dreadnought`, `exo2`, `muaat_warsun`, `pws2`). Palettes: `assets/factions/sardakk.png` (steel on an ember-red
glow) and the existing Muaat forge orange. Card data checked in `assets/data/units/pok.json:594-639` and `:996-1037`
(Exotrireme 1 die @5, bombard 4x2, sustain; Prototype War Sun 3 dice @3, bombard 3x3, sustain). The Exotrireme II
sacrifice stays T-0147's signature `exotrireme`; I did not touch it. The old Prototype War Sun look (forge portal,
corona, cinders) is reworked in place, not duplicated. `domains/battle/protoWarSun.ts` and its test are deleted, and
the level now comes from the resolver.

| | Exotrireme I / II (Sardakk dreadnought) | Prototype War Sun I / II (Muaat war sun) |
|---|---|---|
| Drive | I: short, heavy ember drive with a smoke-grey tail; it heaves slowly (×1.05). II: "locked to full burn", the longest dreadnought flame (×2.1), white-hot and rigid, with only a fast heat shimmer | none (a war sun comes through its forge) |
| Shot I | **carapace slug**: a blunt dark-steel slug with an ember nose. It drops out of a **ventral bomb-bay** slot under the hull, then drives in. Hit = a dark crater whose ember **fracture lines hold for a beat**, plus a dust-grey ring. Never the dreadnought missile | the main **aperture** opens: dark iris blades turn on a white-gold core, and a white **thermal glare** blooms. Then a **prominence** of 7 rough orange-red plasma blobs loops high out of the sun and pours onto the target. Hit = the target **boils**: bubbles swell round a molten core and a steam puff rises (no fireball) |
| Shot II | bigger slug with a full-burn flame behind it. Its ring **caves in** (the superstructure crumples) | 11 white-gold blobs, closer together and brighter, and a bigger boil |
| Off-hull (II) | every 2nd slug is a **ram**: the whole hull lunges at the target, and two steel **mandibles** with ember edges snap shut at the bow as the slug leaves from the ram point. The ram hit is the largest | every 2nd shot is **slag rain**: a molten ring arc opens high above the target, crusted slag drops fall straight onto it, and they hit with a flat splash |
| Entrance | an ember **bow shock** (re-entry heat cone) in front of the bow flattens as it settles. II: whiter, and the thrusters **lock**: the flame jumps past twice its length and holds | the star forge stays. I: a white **thermal glare** blooms over the fleet as it breaks out. II: four **gantry struts** snap away outward and **slag** drops fall from it |
| Aura | II: the **collision vector**, a dashed ember course line from the bow at the enemy, its dashes flowing forward | I: the corona **flickers** unevenly (rough-welded). II: a whiter core that pulses faster, inside a **tilted containment ring** with a white-hot point racing round it |
| Battle size | ×1.08 / ×1.17 (the largest dreadnought, above the Super Dreadnought's 1.06 / 1.14) | ×1.04 / ×1.12 |
| Map flight | ember drive I / full-burn white II; launch accent: an ember bow shock at the **bow** (II whiter) | war sun gates: I = the forge flickering with glare, II = a whiter, faster forge whose gantry struts break away and drip slag |
| Map at rest | II: faint steel halo with an ember edge | II: faint white-gold halo |

**Timing**:
- Exotrireme entrance: the bow shock is `.exoFx::before`, keyed to `--exo-at` = `rank*0.32s + ph*0.16s + 2.2s`. It
  starts 0.55 s earlier and lasts 1.1 s. The II engine lock starts at the same base + 2.1 s and lasts 1.2 s.
- Slugs keep the 0.9 s hit. The bay muzzle (0.6 s) opens at the shot.
- Ram: the lunge (820 ms) starts 344 ms before its shot and peaks as the slug leaves. Each hull runs one lunge at a
  time; a ram that would cut the running one short keeps only its shot.
- Mandibles: they open 0.25 s before the shot (the `s.relay` lead) and shut at it.
- Prototype War Sun entrance: the existing 10 s forge emergence stays. The I glare plays at 3.5 s for 1.6 s. The II
  struts play at 3.3 s for 1.3 s, and the slag at 3.5 s for 1.8 s.
- Prominence: the aperture (1.2 s) opens 0.6 s before the shot (the war sun charge lead). The first blob leaves at the
  shot and lands at 0.9 s, and the others follow 30 ms (I) or 20 ms (II) apart. The slag ring opens 0.6 s before the
  shot.
- Map gate: the I glare flickers 4 × 0.34 s from the gate's start, and the II struts follow the gate's own duration.

**Reduced motion**: these rules are in the LAST reduced-motion block of `BattleOverlay.module.css`:
- `.exoFx`/`.pwsFx` ::before/::after, `.pwsContain`, `.corona[data-pws-corona]` and
  `.ship[data-exo]:not([data-damaged]) .engine` get `animation: none`.
- The entrances (`.exoFx::before`, `.pwsFx::before/::after`) are hidden.

Everything else was already hidden or static:
- The corona, cinders and portal were already in the first block.
- Shots and the prominence live in the volley layer, which is hidden.
- The gates and flight engines are hidden under reduced motion. The halos are static.

**Files** (all under `frontend/src/`):
- Changed: `shared/ui/Unit/factionUnit.ts` (`EXOTRIREME`, `PROTOTYPE_WAR_SUN`, `exotriremeLevel`, `protoWarSunLevel`)
  and `shared/ui/Unit/engines.ts` (`sardakk_dreadnought`, `muaat_warsun`, `tf-pws` rows).
- Changed: `domains/battle/BattleFleet.tsx`:
  - the Prototype War Sun level comes from `resolveFactionUnit`, which fixes the T-0137 "II without player data" bug;
  - new `data-exo`, `.exoFx`, `.pwsFx`, `.pwsContain` and `data-pws-corona`;
  - `--sdn-scale` is set for these units too;
  - the `proto` prop is removed.
- Changed: `domains/battle/BattleVolley.tsx`:
  - new `exoOf`, `protoOf`, `exoOrigin`, `protoOrigin`, `EXO_RAM`, the `ram` lunge, `PROMINENCE`, `prominencePath`
    and the `.prominence` render;
  - `data-exo` on beam, muzzle and impact, and `data-relay-hit` on the impact of T-0145 off-hull shots;
  - the Exotrireme never fires a missile.
- Changed: `domains/battle/BattleOverlay.module.css`: the old proto ball, muzzle and impact rules are replaced (the
  ball is now hidden); new U1 block before the last reduced-motion block, plus rules in that block.
- Changed: `domains/map/components/layers/WarSunGates.tsx` (resolver, `data-proto="1|2"`) and `.module.css` (I glare,
  II gantry and slag).
- Changed: `domains/map/components/UnitStack/FlightEngines.tsx` and `.module.css` (`data-exo`, bow-shock launch), and
  `domains/map/components/UnitStack.module.css` (II halos).
- Changed: `pages/DevUnitHardwarePage.tsx`, new views:
  - `view=heavy&unit=exo|pws|all&version=1|2&at=<ms>[&entry=1]`
  - `view=all145&version=1|2&at=<ms>[&entry=1]`: Exotrireme vs Prototype War Sun, both firing, with the Super
    Dreadnought vs plain ships below
  - `view=heavyflight&at=<ms>`
  - `view=heavyrest`
- New: `domains/battle/heavyFx.test.tsx` (15 tests).
- Deleted: `domains/battle/protoWarSun.ts` and `protoWarSun.test.ts`; their cases are now in `heavyFx.test.tsx`.

**Stills** (`frontend/test-results/T-0145/`, 22 files):
- Exotrireme: `exo-<I|II>-entrance|flight|impact.png` and `exo-II-ram.png`.
- Prototype War Sun: `pws-<I|II>-entrance|flight|impact.png`, `pws-II-slag.png` and `pws-I-aperture.png`.
- All units of this ticket in one battle: `all-<I|II>-flight|entrance.png`.
- Map: `map-flight-launch|cruise.png` (plain dreadnought, Exotrireme I/II; plain, PWS I and PWS II gates) and
  `map-rest.png`.

The stills were taken against a temporary `scripts/e2e_server.py --port 8145` and vite :5345. Both are stopped. The
Playwright script was copied into `node_modules/` for the run and deleted afterwards. The tree held T-0147's parallel
edits, so the stills show the combined tree.

**QA** (frontend/, final tree):
- `npx tsc --noEmit -p tsconfig.app.json`: no errors.
- `npx eslint src/shared/ui src/domains/battle src/domains/map src/domains/game-shell src/pages/DevUnitHardwarePage.tsx`:
  clean.
- `npx vitest --run src/shared/ui src/domains/battle src/domains/map src/domains/game-shell src/styles`: 143 files,
  927 passed. This includes `cruiserTitanFx.test.tsx` (T-0144), which is green again: the impact span now uses
  `data-relay-hit` instead of `data-off-hull`.
- `npm run build`: built (only the existing chunk-size warning).
- Skipped: backend QA (frontend only), e2e, and a live game (dev page and unit tests only).

**Row text for R64 64.6 / `ANIMATIONS_LORE.md`** (draft; those files are not edited):
- "Exotrireme I/II (Sardakk N'orr): plain sprite. Heavy ember drive that heaves slowly (II: thrusters locked to full
  burn, the longest dreadnought flame, white-hot and rigid). Shot: a blunt carapace slug drops out of the ventral
  bomb-bay and drives in; the hit cracks the hull with ember fracture lines that hold (II: the ring caves in); never a
  missile. Entrance: an ember bow shock flattens in front of the bow as it settles (II: whiter, and the drive locks to
  full burn). II: every second slug is a ram, as the whole hull lunges at the target while two steel mandibles snap shut
  at the bow; a dashed ember collision vector runs from its bow at the enemy; faint steel halo with an ember edge on the
  map. Source: sardakk_dreadnought 'Carapace-thick armor plates and oversized ventral bomb-bays ... a blunt instrument
  built to crack planetary fortresses'; exo2 'locked the main thrusters to full burn and set a collision vector straight
  into the opposing dreadnought's superstructure ... the brood-crew clamped their mandibles shut and held course'."
- "Prototype War Sun I/II (Embers of Muaat): plain sprite. It comes out of its star forge with a white thermal glare
  (II: the gantry struts snap away and slag falls from it). Battle: a corona that flickers unevenly (II: a whiter,
  faster core in a tilted containment ring with a racing white-hot point). Shot: the main aperture opens and a
  prominence of plasma loops out of the sun onto the target, which boils with bubbles and steam (II: brighter, denser;
  every second shot is slag raining onto the target from a molten ring above it). Map: the forge gate flickers with
  glare (II: whiter, its struts breaking away, dripping slag); II faint white-gold halo at rest. Source: muaat_warsun
  'Rough-welded and radiating enough thermal glare to blind standard optics ... boils an ocean dry the moment its main
  aperture opens'; pws2 'Slag rained from the orbital rings of Muaat as the refined sphere broke clear of the gantry,
  its containment core burning brighter and faster'."

**For the orchestrator**:
- Bombardment: both units bombard (Exotrireme 4x2, PWS 3x3; the sardakk_dreadnought lore names the "bomb-bays").
  The BOMBARDMENT volley draws one generic orbital lance from the top of the ground field, and its bolts do not say
  which faction unit fired. A per-unit bombard look needs that information on the bolt. Open a ticket, or leave the
  generic lance?
- Mod copies (`absol_*`, `miltymod_*`, `pi_muaat_warsun`) get the looks (`endsWith` match, like the old
  `protoWarSunLevel`). Only `tf-pws` has its own size row; the others keep battle scale and engine length 1 and get
  no map halo, because those tables are keyed by the exact id.
- Sound unchanged: the Exotrireme plays the heavy plasma sound, and the Prototype War Sun keeps `sunfire` + explosion.
- The ram is a WAAPI `translate` on `.hull` with `composite: "add"`. Under StrictMode the volley layout effect runs
  twice, which already doubles `flinch`/`recoil`; the ram guard (`RAM_UNTIL`) skips the duplicate.
- Parallel session: vite showed T-0147 edits to `BattleFleet.tsx`, `BattleSmoke.tsx` and `BattleUnitHover.tsx` during
  my block. `data-galvanized` in `BattleFleet.tsx` is kept.

### Review fixes

Medium (reduced-motion leak) — `domains/battle/BattleOverlay.module.css`, last
`@media (prefers-reduced-motion: reduce)` block: every animated selector of the Exotrireme and Prototype
War Sun looks is now repeated verbatim with `animation: none`, so the II collision vector
(`.exoFx[data-exo-fx="2"]::after`, 0,2,1) and the II engine lock
(`.formation:not([data-entered]) .ship[data-exo="2"]:not([data-damaged]) .engine`, 0,6,0) no longer
outrank the stop. The entrance selectors keep `display: none`. No visible style changed.

`domains/battle/heavyFx.test.tsx`: the old text regex is replaced by a small CSS parser (`cssRules`,
`mediaBlocks`, `declarations`, `specificity`). The test collects every selector of the two looks that
sets an animation and asserts the last reduced-motion block stops each one with an equal-or-stronger
selector; a second test pins the two findings (the look selector is more specific than the old shorthand
and is repeated in the block). Mutation-checked: deleting either repeated selector fails both tests.

Low (dead rule): deleted `.coronaRing[data-outer]`. Grep confirms nothing renders `data-outer` (one
`coronaRing` left in `BattleFleet.tsx`); the II containment look is `.pwsContain`.

QA (frontend/): `npx tsc --noEmit -p tsconfig.app.json` no errors; `npx eslint src/domains/battle` clean;
`npx vitest --run src/domains/battle` 30 files, 253 tests passed. Skipped: full suite and `npm run build`,
e2e, backend QA and stills (not touched).

## Out of scope

- `src/` (backend), sprite sheets, hull-attached parts, other U1 units, flagships and mechs.

## Review (Savant, 2026-12-06)

Scope: commit 4f5524ae, T-0145 parts only. Ran: `npx vitest --run` on heavyFx (15), cruiserTitanFx, destroyerFx, FlightEngines and map layers (156), shared/ui/Unit (8) - all pass; `npx tsc --noEmit -p tsconfig.app.json` and `npx eslint` on the changed files - clean.

| severity | file:line | issue | fix |
|---|---|---|---|
| Medium | `frontend/src/domains/battle/BattleOverlay.module.css:6922-6929` vs `:6424-6438` and `:6388-6389` | The last reduced-motion block's `animation: none` loses on specificity for two new animations: the II collision vector (`.exoFx[data-exo-fx="2"]::after`, 0,2,0 vs `.exoFx::after`, 0,1,0) and the II engine lock (`.formation:not([data-entered]) .ship[data-exo="2"]:not([data-damaged]) .engine`, 0,6,0 vs 0,4,0) keep playing under reduced motion. `heavyFx.test.tsx:362-373` only regexes the source text, so it passes. | Repeat the exact selectors in the reduced block (or wrap the look selectors in `:where()`); assert the effective cascade, not only the text. |
| Low | `frontend/src/domains/battle/BattleOverlay.module.css:2332-2338` | `.coronaRing[data-outer]` is dead: `BattleFleet.tsx` no longer renders a second `coronaRing` (replaced by `.pwsContain`). | Delete the rule. |
| Low | `docs/rules/R64.md:214-232`, `docs/ANIMATIONS_LORE.md` | No Exotrireme / Prototype War Sun rows, though sibling U1 tickets' rows were pasted into the same commit; the ticket's `## Result` holds only a draft. | Paste the draft rows (or state explicitly that the orchestrator does it). |

Verified clean: `sardakk_dreadnought/2`, `muaat_warsun/2` and `tf-pws` exist in `assets/data/units/*.json` and resolve through `unitsOwned` with the shared resolver; no remaining `protoWarSun.ts` importer; plain dreadnought/war sun and the Super Dreadnought, destroyer and cruiser looks are untouched (their tests are green); no new timers or per-frame state (`RAM_UNTIL` is a WeakMap); no faction `if`s outside `factionUnit.ts`; the dev page's literal stats follow its existing display rows (not game logic).

Not checked: the 22 stills visually (only their presence), the full vitest suite, `npm run build`, e2e and a live game.

Verdict: solid rework - fix the reduced-motion leak and the dead CSS rule before closing.