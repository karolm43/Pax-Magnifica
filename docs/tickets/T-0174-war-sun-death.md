---
id: T-0174
title: War sun death - its own heavy death, then nothing
status: done
owner: designer
scope: frontend
created: 2026-12-07
---

## Goal

A war sun (plain and Prototype War Sun, I and II) dies with its own animation, different from the dreadnought's:
something happens on the hull before the main explosion, then its core goes up, and after that nothing is left.

## Context

- User (2026-12-07): see T-0173 `## Context` (verbatim quote, "kaĹĽdy inna animacja", about 2.5 s).
- Builds on the T-0173 scaffold: work only in the war sun death CSS module and its branch of the heavy-death
  component; read T-0173 `## Result` first. If T-0173 is not `done`/`review`, stop.
- A war sun is a moving star-fortress; the Prototype War Sun has a corona (`.corona`, `coronaCollapse` on death,
  `warSunEmergence.test.tsx:153`). The death must be clearly different from the dreadnought's, within
  `DYING_MS` 2450, no lingering smoke or wreck. Direction (designer owns it): the core destabilises - light leaks
  through seams of the hull, the corona/ring falters - then one heavy implosion-then-burst.
- **Tone rule (binding):** `docs/ANIMATIONS.md`.

## Steps

1. Draw the war sun death in its own module; plain and Prototype War Sun (corona collapses into it), both sides.
2. Reduced motion: gone, as today.
3. Tests: recipe chosen for both war sun kinds; ends within `DYING_MS`; nothing left; reduced motion.
4. Frames into `frontend/test-results/T-0174/` via `/dev/units?view=death`.

## Done when

- War sun death reads as its own heavy death, clearly unlike the dreadnought; QA green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/battle
npx vitest --run src/domains/battle src/pages
```

## Out of scope

- Dreadnought and flagship deaths, emergence, map, backend.

## Progress

- Done: `deaths/WarSunDeath.tsx` + `.module.css` (seams, core, implosion, shell burst, corona falter
  override), `deaths/WarSunDeath.test.tsx` (12 tests), `heavyDeath.test.tsx` war sun lines updated
  (`:73`, the fallback loop at `:276`). `vitest src/domains/battle/deaths` green.
- Done: `?view=death&unit=pws` (`WarSunDeathRow`, PWS I left / II right) in `DevUnitHardwarePage.tsx`, its
  test; heavy-row label "War Sun". Full QA green (tsc 0, eslint 0, vitest 46 files / 444 tests).
- Done: frames (vite :5374, stopped); seams thickened and the burst shell shortened after the first frames;
  QA re-run green.

## Result

**What a dying war sun does now.** This covers the plain war sun and the Prototype War Sun I/II, on both
sides. Times are ms after `dying`, plus `dieDelay`. The motif is the war sun's containment core
(`cardLore.ts` pws2, `ANIMATIONS_LORE.md` `units:muaat_warsun`). It fails from the inside out; the
dreadnought fails outside-in.
- 1100-1980: the sprite heats from the inside with a warmer, brighter `filter`. There is no jolt and no
  translate, because a war sun is too heavy to shake. Five seams of white-hot light open one after
  another (0.1 s apart) from the core out through the hull, mirrored per side through `--dir`.
- 1100-1980: the Prototype War Sun corona falters, dims and flares unevenly, then is drawn into the core.
  This replaces the shared `coronaCollapse` (0.3-1.1 s) through a selector of specificity (0,6,0).
  The II containment ring sits inside the corona and goes with it.
- 1400-1820: the core destabilises as an uneven white-hot glow in the middle.
- 1720-1980: implosion. A ring of light contracts onto the core; the dreadnought's ring expands instead.
- 1980: the hull flares out (`--death-hull-at: 1.98s`). One shell of light bursts out (rim brighter than
  the middle, 2x the shared size) with a white core flash.
- 2450 (= `DYING_MS`): the shell is gone and the slot is empty. No smoke, no debris, no wreck.
- Sounds use existing samples: `impact` at 1100, `sunfire` at 1720, `explosionHeavy` at 1980.
- Reduced motion: every layer and the corona are `display: none`, and the shared rule hides the hull.
  A live probe confirmed this.

**Tone rule:** one idea (the core fails), shown with warm white/amber light only. Easing is plain, with
no bounce or overshoot and no loop. Nothing is left behind (the test bans
`smoke|debris|infinite|hue-rotate|translate`). The burst was toned down after the first frames, because a
pale lingering "bubble" read as too soft.

**Files**
- `frontend/src/domains/battle/deaths/WarSunDeath.tsx`: the recipe, `WAR_SUN_SEAMS`.
- `frontend/src/domains/battle/deaths/WarSunDeath.module.css`: the layers, the corona override and the
  reduced-motion block.
- `frontend/src/domains/battle/deaths/WarSunDeath.test.tsx` (new, 12 tests). It covers:
  - the recipe picked for `ws`, separate from the dreadnought's;
  - the phase order;
  - the end at `DYING_MS`;
  - fade-to-0, `--die-delay` and the corona specificity;
  - reduced motion;
  - sounds with stagger;
  - plain, PWS I and PWS II rendered on both sides, with no dreadnought or shared layers.
- `frontend/src/domains/battle/deaths/heavyDeath.test.tsx`: two war sun lines changed (`ws` now has a
  recipe; it was dropped from the fallback loop). The flagship lines, owned by T-0175, are untouched.
- `frontend/src/pages/DevUnitHardwarePage.tsx` (outside the stated file scope, needed for step 4):
  - new `WarSunDeathRow` on `?view=death&unit=pws`, with PWS I on the left (Muaat) and PWS II on the right
    (a player owning `muaat_warsun2`);
  - the heavy-row label changed from "War Sun (slot T-0174)" to "War Sun";
  - one doc line.
  The default `?view=death` is unchanged.
- `frontend/src/pages/DevUnitHardwarePage.test.tsx`: one test for `?unit=pws`.

**QA** (in `frontend/`)
- tsc: exit 0.
- eslint `src/domains/battle src/pages`: exit 0.
- vitest `src/domains/battle src/pages`: 46 files, 444 tests, all passed.

**Frames** (`frontend/test-results/T-0174/`, git-ignored)
- Contact sheets: `sheet-left-plain.png`, `sheet-left-1.png`, `sheet-right-2.png`.
- Single frames: `heavy-*`, `pws-*` and `reduced-*` PNGs from 1000 to 2500 ms, plus `frames.json`.
- Method: every animation was paused and scrubbed by `currentTime`, as in T-0173.
- In the heavy row the plain war sun is second, so its frames run 280 ms behind their labels. This shows
  the stagger works, but its tail after 2500 is not captured.

**Skipped**
- Backend QA (frontend only), `npm run build` (no import or asset changes) and `npm run e2e`.
- No frames of the plain war sun on the right side: the dev page has no such row. Its side mirroring is
  the same `--dir` rule that the PWS II on the right exercises.

**For the orchestrator**
- The dev page edit was outside the stated file scope. Accept it, or move the row.
- On the gold PWS I sprite the seams read weaker than on the plain or red hull.
