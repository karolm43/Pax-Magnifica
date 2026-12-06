---
id: T-0141
title: U1 infantry - Letani Warrior, Crimson Legionnaire, Spec Ops
status: done
owner: designer
scope: frontend
created: 2026-12-06
---

## Goal

Each of these faction units, version I and II, is recognisable in the battle window and on the map flight by its
own motion, and version II is clearly the bigger show. Units: Letani Warrior I/II (Arborec, `arborec_infantry`/`2`), Crimson Legionnaire I/II (Mahact, `mahact_infantry`/`2`), Spec Ops I/II (Sol, `sol_infantry`/`2`).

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
- Notes: Ground units have no engines: lean on off-hull shots, entrance on landing/commit, aura for II. Letani Warrior already has a revive roll; Crimson Legionnaire relates to captured commanders: read the card text in `assets/` for the motif.

## Steps

1. Per unit: row in `engines.ts`, engine look, shot I and II, entrance, II aura/halo; add the units to `/dev/units`.
2. Tests (vitest): each unit resolves I vs II from `unitsOwned`; the effect is present only for that unit;
   reduced motion turns the new motion off.
3. Stills into `frontend/test-results/T-0141/`: per unit, battle I and II (entrance, shot in flight, impact) and,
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

- Done: `factionUnit.ts` `FACTION_INFANTRY`/`infantryLookOf`; `engines.ts` rows; `BattleFleet.tsx` `data-inf`,
  `.infFx` span, `--sdn-scale` for infantry; `BattleVolley.tsx` `infOf`, `infantryOrigin`, `data-inf` on
  beam/muzzle/impact, no burst for legion/specops, no recoil for legion; CSS block at the end of
  `BattleOverlay.module.css`; map II halo (`UnitStack.tsx` `data-faction-unit`, `UnitStack.module.css`);
  test `domains/battle/infantryFx.test.tsx`.
- Done: dev page `view=ground`, QA, stills, Result.

## Result

Motion only, no hull parts. All three are ground forces, so there are no engines. Each look has its own shot
(Letani: a burst of thorns; Legionnaire and Spec Ops: one round per die), an entrance on landing, a II aura, a II off-hull
shot (Letani, Spec Ops), a battle-only size step (I ×1.04, II ×1.10) and a faint static II halo on the map.
Motif sources: flavour text in `frontend/src/entities/lore/cardLore.ts` (`arborec_infantry`, `lw2`, `mahact_infantry`,
`cl2`, `sol_infantry`, `so2`).

| | Letani Warrior (Arborec) | Crimson Legionnaire (Mahact) | Spec Ops (Sol) |
|---|---|---|---|
| Shot I | burst of green thorns tipped amber, spore-puff muzzle, splinter splash | ONE sealed crimson pulse ringed in bronze, no burst, **no recoil** | ONE aimed round: a thin cyan laser sight locks on 0.3 s first, then a fast white-cyan round, cross-spark impact |
| Shot II | as I, bigger splash + every second round from a **sprout bursting from the ground behind** the warrior | bigger pulse with a dark wake; the muzzle **cracks**, crimson spikes leak out | as I + every second round from a **flanking operative**: a cyan visor slit glints beside the squad, then fires |
| Entrance | roots spread through the soil under it on touchdown (II wider) | crimson burn flares inside/behind it, two pulses (II bigger) | blue retro-burn under its feet just before touchdown (II bigger) |
| II aura | pollen motes drifting up off it | crimson/bronze dashed rune ring turning on the ground | cyan target-reticle corners closing on it |
| Map at rest | II: faint green halo | II: faint crimson halo | II: faint cyan halo |

Timing: the entrance is `.infFx::before` and plays only while `.formation:not([data-entered])` in the ground battle.
Attacker: on touchdown (`1.5s + rank*0.35s + i*0.14s`, matching `groundDrop`). Defender: at 0.5 s.
Reduced motion: `.infFx::before/::after` get `animation: none`. The entrance is hidden; the auras stay static. Shots live
in the volley layer, which reduced motion already hides.

**Files** (all under `frontend/src/`):
- Changed: `shared/ui/Unit/factionUnit.ts` (`FACTION_INFANTRY`, `infantryLookOf`) and `shared/ui/Unit/engines.ts`
  (3 `FACTION_MOTION` rows).
- Changed: `domains/battle/BattleFleet.tsx` (`data-inf`, `.infFx` span, `--sdn-scale` also for infantry) and
  `domains/battle/BattleVolley.tsx` (`infOf`, `infantryOrigin`, `data-inf` on beam/muzzle/impact, no burst for
  legion/specops, no recoil for legion).
- Changed: `domains/battle/BattleOverlay.module.css` (new block at the end of the file).
- Changed: `domains/map/components/UnitStack.tsx` (`data-faction-unit` on the stack wrapper, a generic hook for the next
  units) and `UnitStack.module.css` (II halos).
- Changed: `pages/DevUnitHardwarePage.tsx` (`view=ground&unit=letani|legion|specops|all&version=1|2&at=<ms>[&entry=1]`).
- New: `domains/battle/infantryFx.test.tsx` (14 tests: I vs II resolution, effect only on that unit, burst/single, off-hull
  origins, CSS presence, reduced motion).

**Stills** (`frontend/test-results/T-0141/`):
- Per unit and version (`letani|legion|specops` × `I|II`): `<unit>-<V>-entrance.png`, `-flight.png` (420 ms) and
  `-impact.png` (1080 ms).
- Comparison: `all-I-flight.png`, `all-II-flight.png`, `all-II-entrance.png` (the three looks stacked).
- There are no map-flight stills because these are not ships.

**QA** (frontend/):
- `npx tsc --noEmit -p tsconfig.app.json`: clean.
- `npx eslint src/shared/ui src/domains/battle src/domains/map src/domains/game-shell src/pages/DevUnitHardwarePage.tsx`:
  clean.
- `npx vitest --run src/shared/ui src/domains/battle src/domains/map src/domains/game-shell src/styles`: 136 files,
  820 passed. Re-run after the final CSS tuning: `src/domains/battle src/domains/map`, 56 files, 345 passed.
- `npm run build`: built (only the existing chunk-size warning). It ran before the last CSS-only tuning.
- Skipped: backend QA (frontend only), e2e.

**Row text for R64 64.6 / `ANIMATIONS_LORE.md`** (draft; those files are not edited):
- "Letani Warrior I/II (Arborec): plain sprite. Shot: a burst of green thorns tipped amber. Entrance: roots spread through
  the soil under it on touchdown. II: every second thorn comes from a sprout that bursts from the ground behind it, pollen
  drifts up off it, faint green halo on the map. Source: arborec_infantry 'takes root wherever its sap spills'; lw2 'fine
  pollen ... taking root in the shell craters behind the advance'."
- "Crimson Legionnaire I/II (Mahact): plain sprite. Shot: one sealed crimson pulse ringed in bronze, no burst, and it never
  recoils. Entrance: a crimson burn flares inside it as it lands. II: bigger pulse, the muzzle cracks and leaks crimson
  spikes, a crimson-bronze rune ring turns under it, faint crimson halo on the map. Source: mahact_infantry 'burn crimson
  inside bronze-sealed armor ... until their containment shells crack'; cl2 'marches through artillery fire without breaking
  stride ... runic armor'."
- "Spec Ops I/II (Sol): plain sprite. Shot: one aimed round after a thin cyan laser sight locks on. Entrance: a blue
  retro-burn under its feet just before touchdown. II: every second round comes from a flanking operative whose visor glints
  cyan beside the squad, a cyan reticle closes on it, faint cyan halo on the map. Source: sol_infantry 'First through the
  cloud deck'; so2 'Black-visored Federation drop-troopers ... cutting through the perimeter wire'."

**Feedback round (user, 2026-12-06): Legionnaire darker and muffled, dev opponent coloured**
- Shot: the pulse is now dark red (deep crimson core fading to near-black) with a muted glow, not a bright one.
  The muzzle is a **dark-red dimming veil** around the shooter (`infVeil`, 0.7 s): 90 px for I, 140 px for II, and
  on II crimson crack spikes run through it. The impact is dark red with no screen blend.
- Entrance: a dark-red veil damps the light around the trooper as it lands, and the crimson burn smoulders
  through it (II wider).
- II rune ring: deeper red on a dark disc.
- Sound: muffled through the existing per-call `gain`/`rate` (`legionMuffle` in `BattleVolley.tsx`), so no new
  plumbing. I plays at gain 0.12 and rate 0.62; II at 0.18 and 0.55. The plain rifle plays at 0.45 and rate 1.
- `/dev/units` ground view: the Letnev opponent is now `purple` (was `gray`).
- New test: Legionnaire sound is muffled and II is louder than I. Full QA again: tsc and eslint clean; vitest 136
  files, 821 passed; build passed. All stills regenerated.
- Row text update (Crimson Legionnaire): "Crimson Legionnaire I/II (Mahact): plain sprite. Shot: one sealed dark-red
  pulse with a muted glow, no burst, no recoil, and a muffled, dull report. As it fires and as it lands, a dark-red
  veil damps the light around it. II: a bigger, deeper pulse, a wider veil with crimson cracks, and a dark-red rune
  ring turning under it; a faint crimson halo on the map. Source: mahact_infantry 'burn crimson inside bronze-sealed
  armor ... in eerie silence until their containment shells crack'; cl2 'marches through artillery fire without
  breaking stride ... runic armor'."

**For the orchestrator**:
- Sound: the Legionnaire shot is muffled (feedback round above). The other two units keep their sounds.
- `infantryOrigin` reuses `data-relay` on the muzzle. The more specific `[data-relay][data-inf=…]` rules override the
  Super Dreadnought eye.
- The ground-battle infantry sprites are small (~35 px), so auras and entrances are sized as multiples of
  `--ship-size`.

## Out of scope

- `src/` (backend), sprite sheets, hull-attached parts, other U1 units, flagships and mechs.
