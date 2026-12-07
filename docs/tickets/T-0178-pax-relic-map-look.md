---
id: T-0178
title: PAX relic units on the map - obsidian hull, relic aura, owner ring
status: done
owner: designer
scope: frontend
created: 2026-12-07
---

## Goal

On the map, Tyrant's Lament and Plenary Orbital are recognisable at a glance as relics, unlike any player's
units, and the owner can still be read. The same look is used wherever the `Unit` component draws them (map,
battle hull, hover).

## Context

- User decision (2026-12-07): obsidian hull + an aura in a colour no player has + a small ring in the owner's
  colour. Black alone was rejected because `blk` is a player colour. Watch the dark player colours too:
  `blk`, `nm` nightmare, `bld` bloodred, `ero` riftset, `chk`, `nvy` (`entities/data/colors.ts`, 80 aliases).
  The aura must not read as a player colour; the owner ring carries ownership. Suggested direction: a
  crimson-gold glow; the designer owns it.
- Lore: `entities/lore/cardLore.ts:669,862` ("dark dreadnought", "black silhouette dropping out of warp"),
  `:646,846` (Plenary Orbital, a ring of drydocks).
- Builds on T-0177 (`RELIC_UNITS`, `data-relic`, `--owner-rgb`, `overlays/RelicOwnerRing.*`). Stop if T-0177 is
  not `review`/`done`.
- The sprite sheet art is not in the repo: recolour with CSS (filter / mask / overlay) on the existing frame.
- **Tone rule (binding):** `docs/ANIMATIONS.md`. A slow, quiet aura is fine; no sparkle, no rainbow, no
  hue-rotate cycling.

## Steps

1. Obsidian treatment of both sprites (`data-relic` on the `Unit` root), with a relic aura and a restyled owner
   ring. It must stay readable at map zoom levels and in a stack.
2. Reduced motion: static aura.
3. Tests: both relics get the treatment, normal units do not, reduced-motion rule present.
4. Frames into `frontend/test-results/T-0178/` from `/dev/units?view=relic`, including the `blk` owner, next to
   ordinary black and dark-red player units.

## Done when

- The user picks both relics out of a crowded map and names the owner; QA green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/shared/ui src/pages
npx vitest --run src/shared/ui src/pages
```

## Out of scope

- Battle entrance, shot and death (T-0179, T-0180), `deaths/`, backend.

## Progress

- T-0177 is `done`; plumbing read (`Unit.tsx:80-112`, `overlays/RelicOwnerRing.*`).
- Plan: obsidian filter on the sprite (`.relic :global(.unit-sprite)`, specificity 0,2,0 so the battle's
  hit/death filters at 0,4,0 still win); a static relic-gold rim drop-shadow on the silhouette; a separate
  aura span behind the hull that breathes with opacity only (no filter animation, so it never fights
  battle filters); owner ring = owner colour band framed by gold hairlines (readable for `blk`).
- Preview: vite :5377 with `CUSTODIAN_BACKEND=:8177`, backend `scripts/e2e_server.py --port 8177`
  (sheets come from the backend `/static`).
- DONE: `overlays/RelicLook.module.css` (new: `.relic` hull filter + `.aura`), `RelicOwnerRing.tsx` (SVG band
  + `RelicAura`), `RelicOwnerRing.module.css`, `Unit.tsx` (class + aura). Dev page: `RelicLineup`, crowd doc,
  three map panels. Frames 02-05 shot; browser: aura opacity 0.67 -> 0.92 in 4 s, reduce = none / 0.80.
- DONE: tests (`relicLook.test.tsx` new, dev page test extended), QA green, frames final. Result below.

## Result

Status: `review`.

**Look** (one idea: a relic does not wear a player's paint; the light comes from behind it)

- Hull: the shared sprite goes obsidian (`grayscale(1) brightness(.72) contrast(1.2)`), with a hairline and
  a 3 px glow of relic light that follow the silhouette. Static.
- Aura: a disc of relic light behind the hull, brightest just outside the ring. Colour = `--ds-sig-relic`
  (212 167 44), the colour of every relic card in the app, one tone. No player unit has an aura at all,
  so the aura is never read as an owner. I chose this over the suggested crimson-gold because crimson sits
  next to `bld`, `nm`, `mgm` and `rby`. Motion: opacity 0.62 -> 0.95, 8 s per half-cycle, alternate.
- Owner ring: an SVG band in `--owner-rgb` between a relic-light hairline (outside) and an obsidian one
  (inside), drawn behind the hull. `blk` reads as a dark band on a lit edge and white as a light band.
  It scales with the unit (28 px roster icon up to the battle hull). The Plenary Orbital is itself a ring
  of docks, so its band and aura sit outside the docks.
- Tone rule: no sparkle, no hue change, nothing pops; the hull never animates. The only loop is the slow
  aura breath. Reduced motion: the aura stands at 0.80 (checked in Chromium: `animation-name: none`).
- Battle safety: the hull filter has specificity 0,2,0, so the battle's hit, sustain and death filters
  (`.ship[...] .shipSprite .unit-sprite`, 0,4,0) still win. The look keys off a module class, not
  `[data-relic]`, so the battle `.ship` element that also carries `data-relic` is untouched.

**Files**

- `frontend/src/shared/ui/Unit/overlays/RelicLook.module.css` (new): `.relic` (hull, `isolation`), `.aura`,
  keyframes, reduced-motion block.
- `frontend/src/shared/ui/Unit/overlays/RelicOwnerRing.tsx`: SVG band + new `RelicAura`.
- `frontend/src/shared/ui/Unit/overlays/RelicOwnerRing.module.css`: band look, Orbital override.
- `frontend/src/shared/ui/Unit.tsx`: relic branch only (root class, `<RelicAura />`).
- `frontend/src/pages/DevUnitHardwarePage.tsx` (relic view only): `relicDocument(crowd)` (the black owner's
  dn/cv/ff around the Tyrant, a bloodred rival's dn/ca, gf + PDS with the Orbital), `RelicLineup` (dreadnoughts
  in blk/nm/ero/bld/chk/nvy/gld next to the Tyrant in blk/bld/lgy and the Orbital in blk), three map panels
  (at rest, crowded 100 %, crowded 55 %).
- Tests: `frontend/src/shared/ui/Unit/relicLook.test.tsx` (new, 7 tests: both relics get the class, aura and
  band; normal units do not; reduced-motion rule; opacity-only keyframes >= 6 s, no hue-rotate; hull not
  animated; band = owner colour, aura = relic signal). `pages/DevUnitHardwarePage.test.tsx`: +1 test
  (line-up and crowded panels).

**Frames** (`frontend/test-results/T-0178/`, from `/dev/units?view=relic&entry=1`)

- `00-before*.png`: before (T-0177 plain ring).
- `01-battle.png`, `01-roster.png`: battle hull and 28 px roster icon.
- `02-lineup.png`: the `blk` owner next to black, nightmare, riftset, bloodred, chocolate, navy and gold
  dreadnoughts.
- `03-crowd-100.png`, `04-crowd-55.png`: crowded stack at 100 % and 55 %.
- `05-lineup-reduced-motion.png`, `06-full-page.png`.

**QA** (`frontend/`)

- `npx tsc --noEmit -p tsconfig.app.json`: clean.
- `npx eslint src/shared/ui src/pages`: clean.
- `npx vitest --run src/shared/ui src/pages src/domains/map src/styles`: 57 files, 412 tests passed.
- Extra, read-only: `npx vitest --run src/domains/battle` gives 386 passed and 3 failed, all in T-0180's
  untracked work in progress, not caused by this ticket: `deaths/tyrantDeath.test.ts` (2, they parse
  `TyrantDeath.module.css`) and `battle/tyrantRelic.test.tsx:107` (expects the death slot still `null`).

**Skipped**: `npm run build` (no Vite config or asset change), backend QA (frontend only).

**For the orchestrator**

- T-0180: its recipe cuts "the aura" through `.dying [data-relic-ring]`. The aura is now its own element,
  `[data-relic-aura]`, so T-0180 should fade that too, or the gold halo stays during the death.
- Weak spot: on a bright planet the Orbital's halo is faint. It is told apart from an ordinary black dock
  mainly by its band and grey hull (`03-crowd-100.png`). If the user wants it louder, the lever is the
  aura alpha in `.relic[data-relic="plenaryorbital"] > .aura`.
