---
id: T-0193
title: Relic unit aura - Plenary Orbital reads on bright planets, a hit no longer flashes the Tyrant's aura
status: done
owner: designer
scope: frontend
created: 2026-12-07
---

## Goal

The Plenary Orbital's relic-gold aura is clearly visible on a bright planet as well as a dark one, and when the
Tyrant's Lament is hit in battle only its hull flinches; the gold aura and owner ring stay steady.

## Context

- T-0178 follow-up (`docs/tickets/T-0178-pax-relic-map-look.md:133-135`): "on a bright planet the Orbital's halo is
  faint ... the lever is the aura alpha in `.relic[data-relic="plenaryorbital"] > .aura`". That override does not
  exist yet: `frontend/src/shared/ui/Unit/overlays/RelicLook.module.css:56-58` sets only `inset: -42%`; the shared
  aura (`:36-53`) has gradient alphas 0.1 @30% / 0.58 @68% / 0.26 @84% / 0 @100%, opacity 0.8, breath
  `relicAura` 0.62 -> 0.95 over 8 s (`:60-67`), reduced motion `:69-74`; glow token `--ds-sig-relic`
  (`ds/tokens.css:114`). Owner ring `RelicOwnerRing.module.css:22-44`. Tiles carry a per-image brightness
  correction (`domains/map/components/MapTile.tsx:98-102`).
- T-0179 follow-up (`docs/tickets/T-0179-tyrants-lament-entrance-and-shot.md:143-146`): "Ship hit flinch brightens
  the gold aura ring of a hit Tyrant". The flinch (`domains/battle/BattleVolley.tsx:114-128`, brightness up to 2.6)
  filters `.shipSprite` (`BattleFleet.tsx:518-531`), which wraps the whole `<Unit>` including the aura and ring
  (`shared/ui/Unit.tsx:115-116`).
- Orchestrator design decisions 2026-12-07: Orbital only - add the Orbital alpha override (stronger peak, plus a
  faint dark under-halo for contrast on bright art if alpha alone is not enough); the Tyrant's aura is unchanged.
  The flinch keeps its curve and duration but reaches only the hull for relic units (aura and ring outside the
  filtered element); ordinary ships unchanged. Tone rule `docs/ANIMATIONS.md` binding; no hue change.
- Dev: `/dev/units?view=relic` (`pages/DevUnitHardwarePage.tsx:55-58`, map panels `:1624-1642`, battle
  `RelicBattle` `:1573-1621`), wall `/dev/units/wall`.

## Steps

1. Orbital aura override in `RelicLook.module.css`; check stills on the brightest and darkest tiles of the dev page.
2. Relic units in battle: the flinch filter applies to the hull layer only; aura and ring keep their look.
3. Tests: `shared/ui/Unit/relicLook.test.tsx` (Orbital override present, reduced motion still static);
   a battle test that the flinch target of a relic unit excludes the aura and ring, and ordinary ships keep the
   current target.
4. Stills (before/after, bright and dark planet; Tyrant hit frame) into `frontend/test-results/T-0193/`.

## Done when

- Stills show the Orbital halo on a bright planet and a steady aura on a hit Tyrant; QA green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/shared/ui/Unit src/domains/battle
npx vitest --run src/shared/ui/Unit src/domains/battle src/pages
```

## Out of scope

- `src/**`, the broadside timing (T-0194), other relic or unit looks.

## Progress

- Done: steps 1-4 (Orbital override, relic hull-only flinch, tests, stills). Next: orchestrator review.

## Result

Files:
- `frontend/src/shared/ui/Unit/overlays/RelicLook.module.css:55-80` - Orbital-only aura override: gold peak
  0.9 @62% / 0.45 @76% / 0 @88% (shared aura peaks at 0.58), plus a near-black under-halo
  (`rgb(10 8 4)`, 0.5 @78% / 0.36 @90%) that frames the gold on bright art and disappears on a dark planet.
  Same tone, same breath, no hue change. The Tyrant keeps the shared aura.
- `frontend/src/domains/battle/BattleVolley.tsx:109-170` - new `flinchTarget(el)` + `joltInFrame()`. For a
  ship with `data-relic`, the flinch animates the hull (`.unit-sprite`) and not `.shipSprite`, so the
  aura and owner ring (siblings inside `<Unit>`) never flash or move. It keeps the same curve and durations
  (380/520 ms, brightness 2.6). The hull's static obsidian filter is put before the flash, so the hull does not
  turn back into the raw art during the flinch. The jolt vector is mapped through the `.shipSprite`
  rotation, because a child's `translate` acts inside it. Ordinary ships get the same single animation
  on `.shipSprite` as before.
- Tests: `frontend/src/shared/ui/Unit/relicLook.test.tsx` (Orbital peak > shared peak, dark band, no
  animation/filter/hue in the override, Tyrant has no override, reduced motion still static);
  `frontend/src/domains/battle/tyrantRelic.test.tsx` ("hit flinch target (T-0193)": relic target excludes
  aura and ring, dreadnought keeps `.shipSprite`, jolt mapped through the rotation).
- `BattleFleet.tsx` and `Unit.tsx` were not changed: the layer split already existed (the hull is a sibling of the
  aura and ring).

QA (frontend/): `npx tsc --noEmit -p tsconfig.app.json` - no errors; `npx eslint src/shared/ui/Unit
src/domains/battle` - no issues; `npx vitest --run src/shared/ui/Unit src/domains/battle src/pages` -
52 files, 500 tests passed. Skipped: `npm run build` (no import/asset/Vite change).

Stills: `frontend/test-results/T-0193/` - `{before,after}-orbital-{bright,dark}.png` (Orbital on
`55_Elysium.png`, the brightest planet art at its spot, and on the dev page's `37_Arinam.png`; breath held at
0.8), `{before,after}-tyrant-hit-sheet.png` (right Tyrant, frames 0-3.2 s) and 3 key hit frames each.
Before: the ring goes pale yellow at ~0.9-1.4 s. After: the ring and aura stay gold and only the hull flashes.
Taken with Vite :5393 against `scripts/e2e_server.py --port 8193`. Both servers are stopped, and :5173/:8000 were not touched.

For the orchestrator: in the stills the dark under-halo shows as a soft dark rim around the Orbital's gold on a
bright planet. If it reads as a second ring, the lever is the `rgb(10 8 4 / 0.5) 78%` stop.
