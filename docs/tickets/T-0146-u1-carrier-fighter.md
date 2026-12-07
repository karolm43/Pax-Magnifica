---
id: T-0146
title: U1 carrier and fighter - Advanced Carrier, Hybrid Crystal Fighter
status: done
owner: designer
scope: frontend
created: 2026-12-06
---

## Goal

Each of these faction units, version I and II, is recognisable in the battle window and on the map flight by its
own motion, and version II is clearly the bigger show. Units: Advanced Carrier I/II (Sol, `sol_carrier`/`2`), Hybrid Crystal Fighter I/II (Naalu, `naalu_fighter`/`2`).

## Context

- **Tone rule (user, 2026-12-07) - binding:** `docs/ANIMATIONS.md` "Tone rule". Not "mobile", not candy: slow and
  heavy, one clear idea per effect, single faction-palette light, quiet loops. Fighters especially: calm, no
  swarming sparkle (see also T-0154). `## Result` says how the work follows the rule.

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
- Notes: Fighters are many and small: the effect must stay cheap with 10+ fighters on screen (CSS only, no per-fighter heavy filters). Advanced Carrier must not read like the Spec Ops of the same faction.

## Steps

1. Per unit: row in `engines.ts`, engine look, shot I and II, entrance, II aura/halo; add the units to `/dev/units`.
2. Tests (vitest): each unit resolves I vs II from `unitsOwned`; the effect is present only for that unit;
   reduced motion turns the new motion off.
3. Stills into `frontend/test-results/T-0146/`: per unit, battle I and II (entrance, shot in flight, impact) and,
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

- Findings: card data `assets/data/units/pok.json:657-690` (Hybrid Crystal Fighter I: 1 die @8; II: @7, move 2,
  "may move without being transported", half a ship in the fleet pool) and `:1074-1109` (Advanced Carrier I: @9,
  move 1, capacity 6; II: move 2, capacity 8, sustain). Lore `cardLore.ts:592` sol_carrier, `:321` ac2, `:627`
  naalu_fighter, `:353` hcf2. Palettes: `assets/factions/sol.png` (blue disc + yellow sun disc; Spec Ops took cyan,
  so the carrier takes the yellow), `naalu.png` (deep green crystal with a gold rim).
- Design: `data-cv="1|2"` (carrier) / `data-hcf="1|2"` (fighter). Carrier: sun-yellow hauler drives (8 s
  breath), entrance = full-burn drives burning down as it settles, shot = assault boat (never the missile),
  breach hit; II = drop pod from below the hull through two flak puffs (`carrierOrigin`), drop-bay hatch muzzle,
  II aura = bay-light cone under the hull. Fighter: green silent wake, shot = thin crystal sliver (also on
  strafe), facet hit; entrance = unison glow per rank; II = hard-turn arc beside the target (`fighterOrigin`),
  II aura = unison resonance glow (6 s). Map: carrier flight engines + launch wash; II halos (carrier stack,
  fighter BADGE via new `data-faction-unit` on `.badgeContainer`); crystal trail on a fighter badge flying alone.
- Done: factionUnit.ts, engines.ts, BattleFleet, BattleVolley, BattleOverlay CSS (+ last reduced block),
  UnitStack(.tsx/.module.css), FlightEngines(.tsx/.css).
- Done: dev page views `view=cvhcf|all146|cfflight|cfrest` (+ UNIT_VIEWS), test
  `domains/battle/carrierFighterFx.test.tsx` (15 pass). Dev colours: Sol blue, Naalu lightgray (so the faction
  light reads against the sprite), plain Letnev purple.
- Done: full QA green; 30 stills in `frontend/test-results/T-0146/`; servers :8146/:5346 stopped. Tuned after
  the first stills: the fighter glow was hidden behind the sprite (wider now), the carrier II bay light was under
  the unit tag (now a belly glow behind the hull), and the flak puffs were grey on grey (darker smoke now).
- Done: Result.

## Result

These are motion-only looks. There are no hull parts, and both sprites stay plain at rest. The motifs come from the
flavour texts in `frontend/src/entities/lore/cardLore.ts` (`sol_carrier`, `ac2`, `naalu_fighter`, `hcf2`), and I
checked the card data in `assets/data/units/pok.json:657-690` and `:1074-1109`. Palettes:
- Sol: the yellow sun disc of `assets/factions/sol.png`. Spec Ops already uses cyan, so the carrier and the Spec Ops
  never share a colour or a motif.
- Naalu: the deep green crystal with a gold rim of `naalu.png`.

No shot, entrance or aura repeats a look from T-0138 or T-0141..T-0145.

| | Advanced Carrier I / II (Sol carrier) | Hybrid Crystal Fighter I / II (Naalu fighter) |
|---|---|---|
| Drive | four steady, dull sun-yellow hauler drives that breathe over 8 s, the slowest of any ship. ×1.15 (I), ×1.45 (II) | no engines. The wake is a faint crystal green with no white-hot core ("silent") |
| Shot I | **assault boat**: a blunt stone-grey hull with one dim yellow drive point. It replaces the carrier missile. Muzzle: a yellow launch slot. Hit = a **breach**, a dark hole with a yellow rim that holds, plus a grey smoke ring (no fireball) | **crystal sliver**: a thin pale-green needle with no glow. It replaces the plasma blob and the dive tracer. The muzzle is only a small green point. Hit = a small green **facet** (diamond) that cuts in and shrinks |
| Shot II | a larger boat and a larger breach | a longer sliver with a faint gold edge and a larger facet |
| Off-hull (II) | every 2nd shot is a **drop pod**. A stone-framed **drop-bay hatch** opens below the hull, and the pod drops from it and crosses two dark **flak** bursts on its way ("punch them straight through planetary flak"). Its breach is the largest | every 2nd shot is a **hard turn**. The sliver leaves from beside the target, across its beam, where a thin green arc traces the turn the fighter just made ("turns that would shear a metal airframe in two") |
| Entrance | the carrier flies in under **full burn**: the drives trail at 2.2× their length (II 2.7×) and **burn down** slowly to cruise as it settles | "silent unison": as the wave settles, every crystal hull of that rank glows once at the **same** moment, then fades |
| Aura | II: the **drop-bay light**, a warm yellow belly glow behind the hull that breathes over 7 s | II: the **resonance** of the crystal, the same soft glow kept low and breathing over 6 s in unison across the wing |
| Battle size | ×1.05 / ×1.12 | ×1.03 / ×1.08 |
| Map flight | sun-yellow drives with a slow swell (II longer). Launch: the four drives light together as one dim yellow wash | only II, which "may move without being transported" (hcf2), trails a thin green line with a gold tail on a flight of its own; a group of I or riding a carrier shows nothing |
| Map at rest | II: faint static sun-yellow halo | II: faint static green halo on the fighter **badge** |

**Tone rule** (`docs/ANIMATIONS.md`):
- Weight over speed: the slowest loops in the battle window (8 s drive, 7 s bay light, 6 s resonance). The carrier's
  entrance is a 2.2-2.8 s burn-down, and the boat flies slow-in, slow-out. Nothing uses overshoot or bounce: every
  keyframe moves one way.
- One idea per effect: boat → breach, pod → flak, sliver → facet, turn → arc, burn → burn-down, unison glow.
- One light per unit, from the faction palette and dimmer than the sprite: a dull sun-yellow for the carrier and a
  crystal green for the fighter. Hits are a dark breach or a small shrinking facet, never a flash burst.
- No sparkle: the flak is dark smoke and the fighter look has no particles.
- Fighters stay cheap: each fighter gets one span with two gradient pseudo-elements and opacity-only animations,
  with no per-fighter `filter`. A test pins that.

**Timing**:
- Carrier burn-down: starts at `rank*0.32s + ph*0.16s + 1.6s` and lasts 2.2 s (II 2.8 s).
- Fighter glow: at `rank*0.32s + 2.4s`, lasting 1.8 s. It has no per-ship phase, so the whole rank glows together.
- Hatch and arc muzzles: they open 0.25 s before their shot (the existing `s.relay` lead).
- Flak: the two bursts bloom at `delay + 0.36s` and `delay + 0.56s`, as the pod passes 40 % and 62 % of its 0.9 s
  path.
- Map trail: it follows `--map-flight-duration`.

**Reduced motion**: the last block of `BattleOverlay.module.css` repeats every animated selector of both looks
verbatim with `animation: none`. That covers the drives, the 2 burn-down selectors, `.cvFx`, and the `.hcfFx`
before, after and II-after selectors. In that block the fighter entrance is hidden and the fighter II glow stays
still at 0.3. The shots live in the volley layer, which reduced motion hides as a whole. The map trail is hidden,
and the flight engines were already hidden.

**Files** (all under `frontend/src/`):
- `shared/ui/Unit/factionUnit.ts`: `ADVANCED_CARRIER`, `HYBRID_CRYSTAL_FIGHTER`, `advancedCarrierLevel`,
  `crystalFighterLevel`. Mod copies are matched by `endsWith`.
- `shared/ui/Unit/engines.ts`: rows `sol_carrier` and `naalu_fighter`.
- `domains/battle/BattleFleet.tsx`: `data-cv`, `data-hcf`, `.cvFx` (II), `.hcfFx` and `--sdn-scale`.
- `domains/battle/BattleVolley.tsx`: `cvOf`, `hcfOf`, `carrierOrigin` and `fighterOrigin`, with
  `data-cv`/`data-hcf` on beam, muzzle and impact. `data-relay-hit` now also marks the T-0146 off-hull hits. The
  carrier never fires a missile.
- `domains/battle/BattleOverlay.module.css`: a new U1 block plus rules in the last reduced-motion block.
- `domains/map/components/UnitStack/FlightEngines.tsx` and `.module.css`: `data-cv`, the drive and the launch wash.
- `domains/map/components/UnitStack.tsx` and `.module.css`:
  - a new `data-faction-unit` on `.badgeContainer`;
  - `.crystalTrail`;
  - the II halos (`.stackWrapper[...sol_carrier:2]` and `.badgeContainer[...naalu_fighter:2]`).
- `pages/DevUnitHardwarePage.tsx`: new views, all also in `UNIT_VIEWS`:
  - `view=cvhcf&unit=cv|hcf|all&version&at[&entry=1]`
  - `view=all146` (Advanced Carriers vs crystal fighters, both firing, with plain carriers and fighters firing below)
  - `view=cfflight`
  - `view=cfrest`
- New test: `domains/battle/carrierFighterFx.test.tsx` (15 tests). It covers:
  - I/II resolution, including the mod copies and the version I default without player data;
  - the effect only on these units (plain units, Spec Ops and Sol fighters are excluded);
  - the boat never being a missile;
  - the pod below the hull and the turn beside the target on alternating flanks;
  - the map trail only for an uncarried crystal group;
  - the CSS presence, no per-fighter filter, and slow loops;
  - the reduced-motion cascade.
- Two old tests changed (`shared/ui/Unit/factionUnit.test.tsx:70`, `UnitStack/FlightEngines.test.tsx:45`). They
  used `sol_carrier` as "a faction unit without its own drive", which is no longer true; they now fall back on a
  real unit with no `FACTION_MOTION` row (the Cabal dock) and on a real carrier/type pair (see "Review fixes").

**Stills** (`frontend/test-results/T-0146/`, 30 files):
- Per unit: `cv|hcf-<I|II>-entrance|entrance-settle|flight|impact.png`, plus `cv-II-droppod.png`, `cv-II-flak.png`
  and `hcf-II-turn.png`.
- All units of this ticket in one battle: `all-<I|II>-flight|impact|entrance.png`. The top row is Advanced Carrier
  vs crystal fighters, with plain carriers and fighters below.
- Map: `map-flight-launch|cruise.png` and `map-rest.png`.
- `zoom-<I|II>-rest-in-battle.png`: a 2× crop that compares the II auras with plain version I.

The servers were `scripts/e2e_server.py --port 8146` and vite :5346, and both are stopped. The Playwright script was
piped to `node` on stdin, so nothing was written outside `frontend/src`. Each still uses its own browser context,
because `sessionStorage` would otherwise skip the fleet arrival.

**QA** (frontend/):
- `npx tsc --noEmit -p tsconfig.app.json`: no errors.
- `npx eslint src/shared/ui src/domains/battle src/domains/map src/domains/game-shell src/pages/DevUnitHardwarePage.tsx`:
  clean.
- `npx vitest --run src/shared/ui src/domains/battle src/domains/map src/domains/game-shell src/styles src/pages`:
  147 files, 974 passed.
- `npm run build`: built, with only the existing chunk-size warning. It ran before the last CSS-only tuning; no
  imports changed after it.
- Skipped: backend QA (frontend only), e2e, and a live game (dev page and unit tests only).

**Row text for R64 64.6 / `ANIMATIONS_LORE.md`** (draft; those files are not edited):
- "Advanced Carrier I/II (Federation of Sol): plain sprite. Four steady, dull sun-yellow hauler drives that breathe
  slowly (II longer). Shot: an assault boat, never a missile - a blunt grey hull with one dim yellow drive point; the
  hit is a dark breach with a yellow rim that holds, and grey smoke. Entrance: it flies in under full burn and its
  drives burn down slowly to cruise as it settles (II longer). II: every second shot is a drop pod that falls from a
  lit drop-bay hatch below the hull and punches through two dark flak bursts; a warm yellow drop-bay light under the
  hull; faint sun-yellow halo on the map. Source: sol_carrier 'Built in the orbital yards of Jord to haul entire
  regiments across the frontier ... the backbone of every Sol expedition'; ac2 'patting the reinforced drop-bay hatch
  ... she'll punch them straight through planetary flak'."
- "Hybrid Crystal Fighter I/II (Naalu Collective): plain sprite. A silent, faint crystal-green wake. Shot: a thin
  pale-green crystal sliver with no glow; the hit is a small green facet that cuts in and shrinks. Entrance: as the
  wing settles, every crystal hull of the rank glows once at the same moment ('silent unison'). II: every second
  sliver leaves from beside the target after a hard turn traced by a thin green arc; a low crystal resonance glows
  slowly in unison across the wing; on the map a group flying on its own trails a thin green line, and a faint green
  halo marks the II badge at rest. Source: naalu_fighter 'Grown in resonant crystal vats on Druaa ... Naalu
  interceptors bank in tight, silent unison before an opposing gunner can acquire a lock'; hcf2 'allowing turns that
  would shear a metal airframe in two'."

**For the orchestrator**:
- Pre-existing bug, not fixed (out of scope): the T-0141 infantry II halos (`.stackWrapper[data-faction-unit=
  "*_infantry:2"]`) never show on the map. Infantry render as a badge (`isBadgeUnit`), and `.stackWrapper` is not
  used for badges. The badge now carries `data-faction-unit`, so a `.badgeContainer[...]` rule would fix it.
- The crystal trail uses the straight course (`toX/toY`), like `DockThrusters`, and not the first leg of a routed
  `flightPath`. A multi-leg route trails along the overall direction.
- Fighter strafe runs (the flight director) take the sliver look too: `.beam[data-hcf][data-strafe]` overrides the
  plain dive tracer.
- Sound is unchanged: the carrier boat and the fighter sliver play the existing plasma sound. A quieter "silent" sound
  for the crystal fighter would need a decision.
- The Black Spectrum and Absol II copies upgrade from `sol_carrier` / `naalu_fighter` and get the looks. The
  `miltymod_*` copies match by `endsWith`, but they have no own size row and no map halo (those tables are keyed by
  exact id), as in T-0145.
- `docs/tickets/T-0158-dev-units-replay.md` is untracked and not mine (a parallel session).

### Review fixes

- **Reduced motion, damaged ships** (`BattleOverlay.module.css`): `engineSputter` (`.ship[data-damaged] .engine`,
  0,3,0) outranked every look stop, and the unit stops exclude damaged hulls (`:not([data-damaged])`), so a
  damaged ship kept churning its engines. The last reduced-motion block now ends with that same selector (equal
  specificity, later in the file) and a comment; `carrierFighterFx.test.tsx` checks the stop's specificity
  (a small copy of the `heavyFx.test.tsx` helpers).
- **Tone, fighter entrance** (`BattleOverlay.module.css`): the `hcfSync` peak dropped 0.9 -> 0.6, so the light
  stays dimmer than the sprite. No test pinned the old value.
- **Fighter II turn origin** (`BattleVolley.tsx`): `fighterOrigin` placed "beside the target" by the SHOOTER's
  size, so next to a big hull the turn could start inside its sprite. It now takes the TARGET's size
  (`originOf(..., targetSize)`, measured from the target/victim in `m.placed`; `protoOrigin` and the other looks
  keep the shooter size). New vitest: beside a 200 px hull the origin sits 268 px from its centre - further out
  than beside a 30 px one - and still nearer the target than the shooter.
- **Crystal trail is II only** (`UnitStack.tsx`): only `naalu_fighter2` has "may move without being transported"
  (`assets/data/units/pok.json`), so `crystalTrail` requires level 2. `carrierFighterFx.test.tsx` now expects no
  trail for a I group, and the map row above is updated.
- **Test hygiene** (`carrierFighterFx.test.tsx`): the `HTMLElement.prototype.animate` stub moved out of the map
  test body (it was deleted only when every assertion passed) into the block's `beforeEach`/`afterEach`.
- **Fallback cases** (`factionUnit.test.tsx`, `FlightEngines.test.tsx`): the first now uses `cabal_spacedock` - a
  real dock with no `FACTION_MOTION` row - and the second the real carrier/type pair `morpha_carrier` + `cv`
  (a mod-source carrier with no U1 look). `naalu_fighter` + `cv` was not a real pair.
- **Ticket text**: the flak blooms at 40 % / 62 % of the 0.9 s path (0.36 s / 0.56 s; the bursts sit at 45 % /
  68 % of the beam), and the CSS comment now says both.

**QA after the fixes** (frontend/):
- `npx tsc --noEmit -p tsconfig.app.json`: no errors.
- `npx eslint src/domains src/shared`: clean.
- `npx vitest --run src/shared/ui src/domains/battle src/domains/map src/pages`: 611 passed, 0 failed.
- `npm run build`: built, with only the existing chunk-size warning.
- Not committed; skipped: backend QA, e2e and stills (this pass touched no look numbers except the two above).

## Out of scope

- `src/` (backend), sprite sheets, hull-attached parts, other U1 units, flagships and mechs.
