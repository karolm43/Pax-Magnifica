---
id: T-0175
title: Flagship death - its own heavy death, then nothing
status: done
owner: designer
scope: frontend
created: 2026-12-07
---

## Goal

A flagship (any faction) dies with its own animation, different from the dreadnought and war sun: something on
the hull before the main explosion, then the main blast, and after that nothing is left.

## Context

- User (2026-12-07): see T-0173 `## Context` (verbatim quote, "każdy inna animacja", about 2.5 s). Flagship
  looks were frozen before; this is the user's explicit exception for the death only - one shared flagship death,
  not per faction.
- Builds on the T-0173 scaffold: work only in the flagship death CSS module and its branch of the heavy-death
  component; read T-0173 `## Result` first. If T-0173 is not `done`/`review`, stop.
- Direction (designer owns it): the command ship - bulkheads blowing in sequence along the spine, bridge last,
  then one main blast; a faction-neutral palette (the player's colour may tint it). Within `DYING_MS` 2450, no
  lingering smoke or wreck.
- **Tone rule (binding):** `docs/ANIMATIONS.md`.

## Steps

1. Draw the flagship death in its own module, both sides.
2. Reduced motion: gone, as today.
3. Tests: recipe chosen for flagships; ends within `DYING_MS`; nothing left; reduced motion.
4. Frames into `frontend/test-results/T-0175/` via `/dev/units?view=death` (add the flagship to the heavy row if
   T-0173 left a slot).

## Done when

- Flagship death reads as its own heavy death, unlike the other two; QA green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/battle
npx vitest --run src/domains/battle src/pages
```

## Out of scope

- Dreadnought and war sun deaths, any other flagship animation, map, backend.

## Progress

- Done: `deaths/FlagshipDeath.tsx` + `.module.css` (vents stern->bow, keel seam, bridge 1.72 s, keel-long blast 1.95-2.45 s), `deaths/FlagshipDeath.test.tsx`; `heavyDeath.test.tsx` flagship fallback lines removed (:74, :279). Next: QA, frames on :5375/:8375.
- Done: frames, tuning after the first frames (seam thinner and soft-ended, main blast 1.3 -> 1.1 x),
  full QA rerun green, servers stopped.

## Result

**What a dying flagship does now.** This is one death shared by every faction's flagship. Times are ms after
`dying`, plus `dieDelay`:
- 1100-2000: five bulkheads vent, each a narrow jet of fire across the hull. They go one by one from
  the stern to the bow, 130 ms apart, mirrored per side through `--dir`, with a small per-ship
  wobble. Behind them a thin heat crack grows along the keel from the stern (1100-1950). The hull
  darkens, jolts at the vents and settles about 3 px lower (`translate` and `filter` only).
- 1720-2040: the bridge flashes white at the bow. It is the last thing before the break.
- 1950 (`--death-hull-at`): the hull flares out. One blast stretched along the keel follows, with a
  white core and one flattened shock ring.
- 2450 (= `DYING_MS`): the ring is gone and the slot is empty. No smoke, no debris, no wreck.
- Sounds use existing samples only: `explosion` at 1100, 1360 and 1720, then `explosionHeavy` at 1950.
- Reduced motion: the layers are `display: none` and the strain stops, so the flagship is just gone.

**How it differs from the dreadnought.** The dreadnought has round blasts that close in on a central
reactor and a round fireball. The flagship has narrow jets in one line from stern to bow, a keel crack,
the bridge last, and a blast that is elongated along the hull and flattened.

**Tone rule** (`docs/ANIMATIONS.md`): one idea (the ship breaks along its spine) in one warm fire tone.
There is no sparkle, bounce, rainbow or hue-rotate, no loop and no smoke left behind; the test bans
`smoke|debris|infinite|hue-rotate`. The easing is ease-out and ease-in only, with no overshoot. The
palette is faction-neutral; the player colour is not used.

**Files**
- `frontend/src/domains/battle/deaths/FlagshipDeath.tsx`: the recipe and `FLAGSHIP_VENTS`; the `null` slot
  is replaced.
- `frontend/src/domains/battle/deaths/FlagshipDeath.module.css`: the layers, keyframes and the
  reduced-motion block.
- `frontend/src/domains/battle/deaths/FlagshipDeath.test.tsx` (new, 9 tests):
  - the recipe is picked for `fs`;
  - stern-to-bow order, bridge last, then the blast;
  - nothing starts before 1.1 s and the last layer ends at exactly `DYING_MS`;
  - `--die-delay` on all 7 animations;
  - every keyframe ends at opacity 0;
  - reduced motion;
  - staggered sounds;
  - rendering for 3 factions, left and right, with no shared fireball or smoke.
- `frontend/src/domains/battle/deaths/heavyDeath.test.tsx`: two flagship-only lines changed. `heavyDeathOf("fs")`
  is now `flagship`, and the flagship was removed from the "keeps the shared death" list. The war sun
  lines were not touched.

**QA** (in `frontend/`)
- `npx tsc --noEmit -p tsconfig.app.json`: no errors.
- `npx eslint src/domains/battle`: no issues.
- `npx vitest --run src/domains/battle src/pages`: 46 files, 444 tests, all passed.

**Frames** (`frontend/test-results/T-0175/`; servers on :8375/:5375, both stopped)
- `right-1000ms.png` … `right-2500ms.png` in 100 ms steps at 2x. The flagship's animations were paused
  and scrubbed, so t = ms since this flagship's `dying` (its 280 ms dev stagger is added). The frames
  show:
  - 1100: nothing yet;
  - 1400: stern vent;
  - 1700: mid vents and the crack;
  - 1900: bridge glow at the bow;
  - 2000: hull flare;
  - 2100: keel-long blast and ring;
  - 2300: fading;
  - 2500: empty.
- `reduced-motion-1600ms.png`: the flagship is gone and the 8 layers are computed `display: none`.

**Skipped**
- Backend QA (frontend only), `npm run build` (no imports, assets or Vite config moved) and `npm run e2e`.
- No left-side frames: the dev heavy row has its flagship on the right only. The left side is covered
  by the render test and by the same `--dir` mirroring as the dreadnought.

**For the orchestrator to decide**
- The dev page label still reads "Flagship (slot T-0175)" (`DevUnitHardwarePage.tsx:1328`, comment
  `:1319`). That file was out of my scope and T-0174 edits the neighbouring war sun line, so I left
  it. It is a one-word cleanup once both tickets land.
- At about 2300 ms the fading blast leaves a faint brown haze. It comes from the same gradient stop as
  the dreadnought reactor and is gone by 2450.

