---
id: T-0173
title: Dreadnought death - small hull blasts, then the reactor, then nothing; scaffold for heavy deaths
status: done
owner: designer
scope: frontend
created: 2026-12-07
---

## Goal

A dreadnought (every dreadnought look, the Super Dreadnought included) dies in the battle window with weight:
a short chain of small blasts along the hull, then its reactor goes up in one main explosion, and after that
nothing is left. Small ships keep today's flash-and-gone. This ticket also builds the per-class slot that the
war sun (T-0174) and flagship (T-0175) deaths plug into, each in its own file.

## Context

- User (2026-12-07, verbatim): "ta animacja śmierci trochę do poprawy małe jednostki spoko ale takie duże i słońca
  wojny trochę epickości jakieś małe eksplozje potem wybuch reaktora itd po tym ma nie być nic ale przed główną
  eksplozją coś". Follow-up answers: dreadnought, flagship and war sun, **each a different animation**; length
  about 2.5 s (same as today, the battle does not slow down).
- Today (T-0165 `## Result`): at the hit the sprite flares warm white and is gone in 0.2 s; fireball, one shock
  ring and smoke follow; the unit is dropped at `DYING_MS` = 2450 (`useBattleFx.ts:24`), deaths staggered by
  `DIE_STAGGER_MS` 280 (`:29`). Death markup `BattleFleet.tsx:~620-645` (`.explosion`, `.deathSmoke`, a `heavy`
  branch), CSS in `BattleOverlay.module.css` (`[data-dying]` rules), tests `unitDeath.test.ts`.
- New shape for heavy deaths: the hull stays visible while 3-5 small blasts pop at points on it (~1.2 s, hull
  darkening, a little shake), then the reactor: one main explosion bigger than today's, then empty space - no
  smoke cloud lingering, no debris, no wreck. All inside 2450 ms; `DYING_MS` does not change.
- **Tone rule (binding):** `docs/ANIMATIONS.md` - physical fire and light, no sparkle, no bounce, no rainbow.
- Preview: `/dev/units?view=death` (T-0166). Add a heavy row (dreadnought I, Super Dreadnought II; leave slots
  for war sun and flagship). T-0171 (`/dev/units/wall`) edits `DevUnitHardwarePage.tsx` - check `git status`;
  touch only the death view there.
- Map removal (360 ms flare, `MAP_UNIT_REMOVED_MS`) is out of scope.

## Steps

1. Scaffold: a heavy death is chosen by class (`dreadnought`, `warsun`, `flagship`) as a data attribute on the
   dying ship, rendered by one small component; each class has its own CSS module
   (`deaths/DreadnoughtDeath.module.css`, `deaths/WarSunDeath.module.css`, `deaths/FlagshipDeath.module.css`
   or similar). War sun and flagship files exist but fall back to today's death until T-0174/T-0175.
2. Dreadnought: hull blasts then reactor then nothing, as above; both sides; respects `dieDelay` stagger.
3. Reduced motion: the ship is just gone (as today).
4. Tests: class picks the recipe; small ships unchanged; dreadnought ends within `DYING_MS`; no element left
   after; reduced motion.
5. Frame sequences into `frontend/test-results/T-0173/`.

## Done when

- A dying dreadnought shows blasts, reactor, nothing, within 2.45 s; small ships unchanged; scaffold ready for
  T-0174/T-0175; QA green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/battle src/pages
npx vitest --run src/domains/battle src/pages
```

## Out of scope

- War sun and flagship looks (T-0174, T-0175), map removal, ground units, backend.

## Progress

- Read: death markup `BattleFleet.tsx:627-642`, CSS `BattleOverlay.module.css:1100-1295`, hull flash-out
  `:3605`, reduced motion `:7619`; dev death view `DevUnitHardwarePage.tsx:1316`.
- Timing decision: the bolts land at 1.1 s, so blasts + reactor must fit 1.1 s -> 2.45 s (1.35 s). Blasts
  1.10-1.86 s, reactor from 1.86 s, last layer ends 2.45 s. The "~1.2 s" of blasts is compressed to ~0.76 s.
- Done: `deaths/` (heavyDeath.ts contract, index.ts registry, HeavyDeathLayers.tsx, Dreadnought/WarSun/
  Flagship Death .tsx + .module.css), wiring in `BattleFleet.tsx` (`data-death`, recipe class, sounds),
  `--death-hull-at` in the shared hull flash-out, `deaths/heavyDeath.test.tsx`, `unitDeath.test.ts` updated,
  `HeavyDeathRow` in `DevUnitHardwarePage.tsx` death view. Targeted tests green.
- Done: blasts tuned (0.5 x slot + white heart) after the first frames; full QA, build, frames. Servers stopped.

## Result

**What a dying dreadnought does now** (every look: plain, Super Dreadnought I/II, Exotrireme). Times are
ms after `dying`, plus `dieDelay`:
- 1100-1990: four small hull blasts. The first is at the bow, the next at the stern, then two more working
  in towards the middle (0.18 s apart, 0.34 s each, mirrored per side through `--dir`). Meanwhile the sprite
  darkens and jolts a little (`translate`/`filter` only, so rotation and the SDN `scale` stay intact).
- 1450-1880: the reactor charges. A white-amber core grows in the middle of the hull. This is the "something
  before the main explosion".
- 1860: the reactor goes. The hull flares out through the shared `unitFlashOut`, delayed by
  `--death-hull-at: 1.86s`. Then one fireball 1.75/1.25 the size of today's heavy blast, a white core flash
  and one shock ring.
- 2450 (= `DYING_MS`, unchanged): the ring is gone. No smoke, no debris, no wreck.
- Sounds use existing samples only: `explosion` at 1100 and 1460, `explosionHeavy` at 1860.
- Reduced motion: the hull is hidden by the shared rule, the blasts are `display: none` and the strain stops.
- Small ships, ground units, the war sun and the flagship keep today's death unchanged.

**Scaffold API for T-0174 / T-0175** (`frontend/src/domains/battle/deaths/`):
- `heavyDeath.ts` holds the contract. `HeavyDeathClass` is `dreadnought | warsun | flagship`, and
  `heavyDeathClassOf(asyncId)` maps `dn`, `ws`, `fs`. A `HeavyDeathRecipe` has these fields:
  - `shipClass`: a module class put on the dying ship. It sets `--death-hull-at` and can style
    `:global(.unit-sprite)`.
  - `Layers({ shipId })`: rendered inside the ship slot.
  - `sounds: DeathCue[]`: `{ at, sound, gain }`.
  - `endMs`: must be ≤ `DYING_MS`.
- `index.ts` is the only registry (`HEAVY_DEATHS`, `heavyDeathOf`, `scheduleHeavyDeathSounds`).
  `HeavyDeathLayers.tsx` renders the layers. `BattleFleet` never names a class.
- **T-0174 edits only `WarSunDeath.tsx` + `WarSunDeath.module.css`, and T-0175 only `FlagshipDeath.*`.** Each
  slot exports `null` today, which means the shared death. Exporting a recipe switches the class over: it
  gets `data-death`, the shared `.explosion` / `.deathSmoke` / `.chain` are dropped for it, and its own sounds
  replace the shared one.
- Contract for each recipe:
  - every `animation` delay is `calc(<s> + var(--die-delay, 0ms))`;
  - nothing starts before 1.1 s;
  - every layer ends at opacity 0 by 2.45 s;
  - the module ends with its own reduced-motion block.
  `deaths/heavyDeath.test.tsx` shows how to assert this; extend it per class.
- **Tone rule** (binding, `docs/ANIMATIONS.md`): physical fire and light only, meaning warm white/amber fire,
  white core flashes and a shock ring. No sparkle, no bounce, no rainbow/hue-rotate, no looping layer, no
  smoke cloud left behind. The test bans `smoke|debris|infinite|hue-rotate` in the dreadnought module.
- War sun note for T-0174: the Prototype War Sun corona and cinders are still stopped by
  `.ship[data-dying][data-proto] .corona` in `BattleOverlay.module.css`.

**Files**
- New: `frontend/src/domains/battle/deaths/{heavyDeath.ts, index.ts, HeavyDeathLayers.tsx,
  DreadnoughtDeath.tsx, DreadnoughtDeath.module.css, WarSunDeath.tsx, WarSunDeath.module.css,
  FlagshipDeath.tsx, FlagshipDeath.module.css, heavyDeath.test.tsx}`.
- `frontend/src/domains/battle/BattleFleet.tsx`: imports, `heavyDeath`/`deathRecipe`, recipe sounds,
  `HeavyDeath` replacing the shared layers for a recipe class, `className` + `data-death` on the dying ship.
  The T-0170 `caGhost` block is untouched.
- `frontend/src/domains/battle/BattleOverlay.module.css`: the shared hull flash-out delay is now
  `calc(var(--death-hull-at, 1.1s) + var(--die-delay, 0ms))`, plus a comment. The T-0170 rules are untouched.
- `frontend/src/domains/battle/unitDeath.test.ts`: the flash-out assertion now matches the new delay.
- `frontend/src/pages/DevUnitHardwarePage.tsx`: `HeavyDeathRow` was added to `?view=death`. It shows Letnev
  Dreadnought I + war sun slot on the left and L1Z1X Super Dreadnought II + flagship slot on the right.
  Only the death view was edited.
- `frontend/src/pages/DevUnitHardwarePage.test.tsx`: the death-preview test now expects four fleets.

**QA** (in `frontend/`)
- `npx tsc --noEmit -p tsconfig.app.json`: exit 0.
- `npx eslint src/domains/battle src/pages`: exit 0.
- `npx vitest --run src/domains/battle src/pages`: 44 files, 423 tests, all passed.
- `npm run build`: built (only the existing chunk-size warning).

**Frames** (`frontend/test-results/T-0173/`, git-ignored; servers on :8173/:5373, both stopped)
- `left-sheet.png` / `right-sheet.png` and the `left-*ms.png` / `right-*ms.png` frames cover 1000-2600 ms
  in 100 ms steps at 2x scale, with each side's formation cropped.
- Method: all animations were paused at the `dying` mark and scrubbed via `currentTime`, so t = ms since
  `dying`. A plain real-time capture could only manage ~250 ms per screenshot, so `realtime-*` is kept only
  as a cross-check.
- The frames show the following on both sides:
  - 1100: nothing yet;
  - 1200: bow blast;
  - 1300-1400: stern blast;
  - 1600-1900: the hull glowing white-hot;
  - 2000: reactor fireball and ring;
  - 2300 on: empty.
  The war sun and flagship slots die with the shared flash at their +280 ms stagger.
- Live reduced-motion probe: all three dying dreadnoughts had a `visibility: hidden` hull and
  `display: none` blasts (`reduced-motion-1400ms.png`).

**Skipped**: backend QA (frontend only), `npm run e2e`, and `npm run fx:sheets` (replaced by the finer
scrubbed sequence above).

**For the orchestrator to decide**
- The ticket asked for "~1.2 s" of blasts. The bolts land at 1.1 s and `DYING_MS` stays 2450, so blasts +
  charge + reactor have only 1.35 s; the blast phase is ~0.76 s. Lengthening it would mean starting before
  the hit or raising `DYING_MS`.
- The pips, tag and mark badge of a dreadnought stay until the reactor, because they share the hull's
  `--death-hull-at`. Splitting them back to 1.1 s is a one-rule change if preferred.

### User verdict (2026-12-07)

- Accepted ("jest dobrze"): blast phase stays ~0.76 s inside `DYING_MS`; HP pips, tag and badge stay until the
  reactor goes.
