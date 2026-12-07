---
id: T-0165
title: Unit death in the battle window - a short heavy flash and the unit is gone, no falling or sinking
status: done
owner: designer
scope: frontend
created: 2026-12-07
---

## Goal

When a unit is destroyed in the battle window, it goes in one short, heavy flash and is simply gone - ships,
fighters, war suns, infantry and mechs alike. No sinking, tumbling, crumpling, kneeling or slow fade.

## Context

- User (2026-12-07, verbatim): "przyjrzyj się animacji jak jednostki giną, bo nie jestem pewny, czy mi się podoba
  ... wolałbym rozbłysk i nie ma jednostki, a nie jakieś opadanie".
- **Tone rule (binding):** `docs/ANIMATIONS.md` - weight, not a firework: one flash in warm white/amber, a brief
  shock, a little smoke that thins out. No confetti debris storm, no board-wide light show for a fighter.
- Today (explore, file:line, current HEAD + T-0160 tree):
  - Lifecycle: `useDyingShips` `frontend/src/domains/battle/useBattleFx.ts:57-152` - `DYING_MS = 3800` (`:19`),
    stagger `DIE_STAGGER_MS = 280`, max 6 (`:24-25`, `:112-114`), removal `:130`. Every death keyframe starts at
    `calc(1.1s + var(--die-delay))` (the bolt's hit time).
  - Ships: `.ship[data-dying]` -> `shipDie 2.6s` (`BattleOverlay.module.css:942-972`, keyframes `:3286-3313`:
    jitter, red flash, scale 1.03 -> 0.8 fade = the slow "dying"); `.explosion` `explode 2.2s` + `coreFlash`
    0.45 s + `shockwave` 1.4 s (`:1050-1154`, `:3315-3327`); heavy (`ws`, `fs`, `dn`, `BattleFleet.tsx:65`):
    3x `.chain`, `.lightFlash` 900x900 px (`:1093-1181`), 14 debris (7 otherwise, `debrisFly 2.2s`,
    `:1184-1210`; `BattleFleet.tsx:607-647`). Prototype War Sun corona collapse `:2371-2373`.
  - Ground: `infantryFall 2.7s` (knocked back, crumples, `:1226-1247`), `mechDie 2.7s` (sinks on its knees,
    `:1232-1263`); layers `GroundDeathFx.tsx` (+ `GroundCombat.module.css`, budget "fits 3.8 s DYING_MS").
  - Sounds: ships `BattleFleet.tsx:336-357`; ground `scheduleGroundDeathSounds` `GroundDeathFx.tsx:59-94`.
  - Reduced motion: `BattleOverlay.module.css:3434-3475`, `GroundCombat.module.css:227-231`; the unit is still
    kept 3.8 s (not animated).
  - Sustain damage (`justSustained`, `sustainFlash`) is NOT death - keep it as it is.

## Steps

Direction from the orchestrator; the designer owns the exact look and timing.

1. One death recipe for every unit: at the hit (`1.1s + --die-delay`), a short core flash (~0.3-0.5 s) and a
   brief shock ring; the sprite is gone at the flash peak (no scale-down, no jitter, no sink, no knock-back); a
   thin smoke puff that fades within ~1 s. Size scales with the unit: fighter/infantry small, dreadnought/flagship/
   war sun larger and a beat longer (the heavy chain may stay as ONE extra pop at most; the 900 px `lightFlash`
   goes or becomes much smaller). Debris: few and short, or none.
2. Ground: infantry and mech use the same flash-and-gone idea (a mech may have a slightly bigger, darker blast);
   remove the fall/crumple/kneel keyframes and the layers only they used.
3. Shorten `DYING_MS` (and the ground budget comment) to the new total so dead units do not linger; keep the
   stagger. Sounds: keep the existing explosion / ground samples, retimed to the flash; no fall/body-fall sound.
4. Reduced motion: the unit disappears at the hit time with no animation; it is not kept on screen longer than
   the new total.
5. Faction units keep their special cases only where they matter (Exile II cloak off while dying, Prototype War Sun
   corona) - adapt them to the new timing.
6. Tests: no dying keyframe moves the unit (transform translate/rotate/scaleY) after the flash; `DYING_MS` equals
   the CSS total; reduced-motion stops (equal-or-higher specificity, last block); sounds at the flash.
   Frames into `frontend/test-results/T-0165/` (`npm run fx:sheets` if T-0163 is in, otherwise by hand): one
   space battle with a fighter, a cruiser and a dreadnought dying, one ground battle with infantry and a mech.
7. `## Result`: R64 row text for unit death, how the tone rule is kept.

## Done when

- Every unit type dies as a flash and is gone; no falling/sinking anywhere in the battle window; QA green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/battle src/pages
npx vitest --run src/domains/battle src/shared/ui src/pages
npm run build
```

8. Map too (user 2026-12-07: "też"): the board-side removal `mapUnitRemoved` (`UnitStack.module.css:289-296`,
   `:339-350`, 780 ms tumble by `--map-tumble` 210deg and scale 0.58; `transition.ts:14-20`, `:79-81`) becomes a
   small flash-and-gone in the same language, sized for the map; no tumble, no shrink. Residual removals
   (`.mapTransitionResidualRemoved`) and retreats stay. Reduced motion already hides the map transition layer.
   Test the new keyframes (no rotate/scale-down) and add a map still.

## Progress

- Done: battle CSS death block rewritten (`.explosion`/`.deathSmoke`/one `.chain`, `unitFlashOut`, last
  reduced-motion stop), `BattleFleet.tsx` death layers, `GroundDeathFx.tsx` sounds only (component +
  `GroundCombat.module.css` removed), `DYING_MS` 2450 exported, map `mapUnitRemoved` flash, `--map-tumble`
  dropped, tests `unitDeath.test.ts` + edits in `groundCombatFx.test.ts`, `manoeuvres.test.ts`.
- QA green (below). Frames skipped, see Result.

## Result

Files (all `frontend/src/`):
- `domains/battle/BattleOverlay.module.css` - `shipDie`, `infantryFall`, `mechDie`, `debrisFly`, `.debris`,
  `.lightFlash` removed. New death block: `.explosion` (fireball 0.5 s, heavy 0.7 s) + `::before` core flash
  0.3 s + `::after` shock ring 0.6 s (scale 2.6, was 4.2) + `.deathSmoke` 1.2 s puff + ONE heavy `.chain` pop;
  `--blast` sizes it (fighter/infantry 0.7, heavy 1.25, mech 1.1 with a darker fireball and black smoke,
  infantry puff in dust colour). `unitFlashOut` (0.2 s, opacity + filter only) on `.hull`/`.pips`/`.unitTag`/
  `.markBadge` at `1.1s + --die-delay`, selector (0,8,0) placed after the flying-drift stop. `.ship[data-dying]`
  = `animation: none` (the slot never moves). Prototype War Sun `coronaCollapse` 1.4 s -> 0.8 s (spent by the hit).
  Reduced motion: same selectors in the LAST block, `animation: none; visibility: hidden` (placed before the
  T-0160 fleet-entry stop, which `fleetEntry.test.tsx` requires to close the block).
- `domains/battle/BattleFleet.tsx` - death layers for every unit (ground too), debris/lightFlash/3x chain gone.
- `domains/battle/GroundDeathFx.tsx` - sounds only: infantry cry / mech `groundBlast` at 1100 ms + stagger; no
  `bodyFall`, `mechPowerDown`, `mechCollapse`. The `GroundDeathFx` component and `GroundCombat.module.css`
  are deleted.
- `domains/battle/useBattleFx.ts` - `DYING_MS` 3800 -> 2450, exported; stagger unchanged.
- `domains/map/components/UnitStack.module.css` - `mapUnitRemoved` 780 ms tumble/shrink -> 360 ms flare-and-gone
  (rotation fixed at `--map-start-rotation`); `UnitStack/transition.ts` drops `--map-tumble`.
- Tests: new `domains/battle/unitDeath.test.ts` (no transform in `unitFlashOut`; old keyframes gone; DYING_MS =
  max end of the CSS death layers = `.deathSmoke` end; last-block reduced-motion stop; `useDyingShips` drops the
  unit at DYING_MS + stagger; ground sounds at 1100 ms + offset; map keyframes without scale/tumble).
  Updated `groundCombatFx.test.ts`, `manoeuvres.test.ts` (keyframe list).

QA (frontend/): `tsc` clean; `eslint src/domains/battle src/domains/map src/pages` clean; `vitest --run
src/domains/battle src/domains/map src/shared/ui src/pages` 85 files / 658 tests passed; `npm run build` ok.

Skipped: frames. No `/dev/units` preview shows a dying unit (every view has `dying: false`), so
`fx:sheets` cannot capture one, and a hand-driven battle to a kill was too expensive for the limit. No servers
were started.

Orchestrator decides:
- Add a `?view=death` preview (fighter, cruiser, dreadnought; infantry + mech) to `DevUnitHardwarePage` so
  the frames can be taken, or accept the change without stills.
- `entities/replay/historicalMapTransitions.ts:88` still budgets 780 ms for a map removal (out of my scope).
  The unit is gone at about 200 ms, so the board waits about 0.4 s longer than it needs to. Shorten it to 360?
- `docs/ANIMATIONS.md:88` still names `battle/GroundCombat`: change it to `BattleOverlay.module.css` (death block).

R64 row (unit death): "Unit destroyed (any type, battle window + board) - tier B, never blocks. At the hit
(1.1 s + 280 ms stagger) the sprite flares warm white and is gone in 0.2 s. A fireball with a white core
(0.5 s, heavy 0.7 s) and one thin shock ring follow, then a smoke puff that thins out by 2.45 s (`DYING_MS`).
Heavy hulls add one secondary pop. A mech's blast is darker and the infantry puff is dust. Board: a 360 ms
flare-and-gone. Reduced motion: the unit is not drawn."

Tone rule: one flash in warm white/amber, a brief ring (2.6x rather than 4.2x), a little smoke. There is no
debris, the 900 px panel light is gone, and heavy ships keep a single extra pop. The size scales with the
unit, so a fighter's flash stays small.

## Out of scope

- Sustain damage; retreat; the volleys; backend.
