---
id: T-0161
title: Redraw three map heroes - Xxekir Grom, Rin, Conservator Procyon
status: done
owner: designer
scope: frontend
created: 2026-12-07
---

## Goal

Three hero animations that play on the map get the drawings decided in T-0043, so each shows what its card and
lore describe instead of a generic symbol.

## Context

- User decision 2026-12-07: this session works only on units and heroes; these three hero items move here from
  T-0134 (Xxekir Grom, Rin) and T-0135 (Conservator Procyon). The non-hero items of those tickets stay frozen.
- **Tone rule (binding):** `docs/ANIMATIONS.md` "Tone rule" - slow and heavy, one clear idea, single faction-palette
  light, no sparkle or bounce. `## Result` says how it is kept.
- Motifs (`docs/ANIMATIONS_PLAN.md` "REDRAW (T-0043) - planned", `docs/ANIMATIONS_LORE.md`):
  - **Xxcha - Xxekir Grom** (`xxchahero-te`): the dome as a Xxcha shell with growth rings (no generic force dome).
  - **Jol-Nar - Rin, the Master's Legacy**: a laboratory tank, technology cards swapping through the water; the card
    count follows the real number of swapped technologies.
  - **Empyrean - Conservator Procyon**: a leathery wing folding over the frontier token, no eye (the mist and the
    frontier token stay; the eye is the Obsidian's emblem, the Empyrean are faceless).
- Facts and `file:line`: T-0132 `## Result`, table "Redraw"; recipes in `HERO_BOARD_FX`
  (`frontend/src/domains/game-shell/components/KeyMoments/heroBoardFx.ts`), glyphs in `frontend/src/shared/ui/SignatureMarks`;
  drawing rules and recipe grammar as in T-0133 (the last hero redraw) Context and `## Result`.
- Status list: `docs/ANIMATIONS_UNITS_HEROES.md` section 2.

## Steps

1. Redraw the three recipes and glyphs; remove what only the old drawings used.
2. One test per hero for the new shape (Rin: card count from the fact).
3. Stills into `frontend/test-results/T-0161/`, full and at 40 % zoom; they play at `/dev/fx`.
4. `## Result`: R64 64.4/64.5 row texts and `docs/ANIMATIONS_LORE.md` entries for the scribe.

## Done when

- The three play the planned motif at `/dev/fx`; stills saved; QA green; tone rule followed.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components/KeyMoments src/shared/ui/SignatureMarks src/domains/map/components/layers src/pages
npx vitest --run src/domains/game-shell src/shared/ui src/domains/map src/pages src/styles
```

## Out of scope

- `src/`, `docs/rules/`, `docs/ANIMATIONS_LORE.md`, every non-hero animation, the Watcher (mech) and any flagship.

## Progress

- Designer (Opus), 2026-12-07: plan. Facts: Rin's swaps leave one `tech` + one `tech_lost` fact per swap in
  the entry (`src/core/activity.py:580-585`, `src/core/hooks/factions/jolnar.py:784-801`) -> new
  `heroTechs` count on the hero moment (`keyMoments.ts`), through `HeroFxRun` to the mark. Xxcha: the shell
  stands on each planet of `run.planets` with one growth ring per unit placed there (`heroUnits`). Empyrean:
  `VoidEyeMark` -> `VoidWingMark` (mist + token kept; sigil stars, rune, eye, flare, rays removed). Marks
  renamed `aegis`->`carapace`, `circuit`->`labtank`, `voideye`->`voidwing`.
- Code + tests done: `HeroFxMarks.tsx` (`Carapace`, `LabTank`, `tankLayout`), `EmpyreanFxMarks.tsx`
  (`VoidWingMark`, `WING`), CSS, recipes, `heroTechs` plumbing (keyMoments, KeyMomentStage, HeroFxRun,
  layer, DevFx catalog `jolnarhero: { heroTechs: 4 }`). Tests: `layers/shellTankHeroMarks.test.tsx` (new),
  `EmpyreanFxMarks.test.tsx`, `empyreanFx.test.ts`, `keyMoments.test.ts`, `signatureMarks.test.tsx`. tsc +
  eslint clean; vitest layers/KeyMoments/pages: 373 green, `pages/fxSheetsViews.test.ts` fails to load
  (`new URL` scheme on `DevUnitHardwarePage.tsx`, not touched here). Next: stills on :8161/:5361.
- Stills looked at and tuned: the hex-ring shell read as a target -> redrawn as a top-down tortoise
  carapace with growth lines inside each scute; wing scaled to 0.74 (stayed outside its hex), bones darker,
  disc rim softer. Final stills (30, 0 errors), servers stopped, full QA green, Result written, status review.
- Follow-up (orchestrator decisions): Rin = one tank over the Jol-Nar home; new `home` target in `fxTargets`
  (`heroBoardFx.ts`), test in `shellTankHeroMarks.test.tsx` green, tsc clean. Next: Rin stills, full QA.
- Follow-up done: 10 Rin stills re-shot (0 errors), servers stopped, full QA green (722), Result updated.

## Result

Opus designer, 2026-12-07. All three play at `/dev/fx?fx=hero:<id>` on the map.

**What each hero draws now**

- **Xxcha - Xxekir Grom** (`carapace`, was `aegis`): over each planet that got pieces, a tortoise carapace seen
  from above settles (dark shade, a central scute, six costal scutes, twelve marginal scutes on the rim, slightly
  oval), then growth rings appear inside every scute one by one: one ring per unit the card really placed on that
  planet (`heroUnits`, at most 4; an old entry draws one). In /dev/fx: Arinam and Meer, 2 rings each. 4.8 s.
- **Jol-Nar - Rin** (`labtank`, was `circuit`): over each Jol-Nar system a steel-capped laboratory tank fills with
  water; for each technology swapped the old card (an outline) sinks away and darkens while the new card settles
  down through the water into the same place; four slow bubbles. Card count = `heroTechs` = the number of `tech`
  facts of the hero's player in the entry (one per swap, `src/core/activity.py:580-585`); none swapped = an empty
  tank. Up to 3 cards a row, the tank grows with the count. The board-wide scan sweep is gone. /dev/fx: 4 cards. 5.2 s.
- **Empyrean - Conservator Procyon** (`voidwing`, was `voideye`): the mist, the motes and the frontier token stay;
  the token now settles (no overshoot) on a plain dark disc (the twinkling stars and the spinning rune are gone).
  Where it explores, a leathery wing (arm, four bowed finger bones, a membrane with a scalloped trailing edge)
  folds slowly over the token from above (2.1-3.7 s, lands with a 2 px quake), holds, its trailing edge lights
  faintly and the wing and the token beneath dissolve (4.3-6.4 s). No eye, iris, pupil, flare or rays; the
  board flash (`flashAt`) is removed. 7 s.

**Tone rule**: every move is a slow ease-out or heavy ease-in-out with no overshoot (the old `domeRise`,
`chipIn`, `voidSigil` and `voidToken` overshoot curves are gone from these three); one light per hero from its
existing faction tone, dimmer than the sprites (shell fill 0.2, water 0.22, wing membrane near-black with a 0.3
rim); no sparkles (stars, blinking nodes, pulsing chip, twinkle, flare, rays all removed), no loops, no
board flash. Sounds were lowered and made duller (Jol-Nar: no laser/plasma zaps, a water swell instead;
Empyrean: the `sunfire` flare sound removed).

**Files** (`frontend/src/`):
- `domains/map/components/layers/HeroFxMarks.tsx`: `Carapace` (+ `CARAPACE_MAX`, `SHELL`, `SCUTES`,
  `MARGINALS`, `inset`), `LabTank` (+ `TANK_CARD`, `tankLayout`); `Mark`/`TileMarks` take `placed` (from
  `heroUnits`) and `heroTechs`. Removed `Aegis`, `Circuit`.
- `domains/map/components/layers/HeroFxMarks.module.css`: carapace and tank classes, keyframes `shellIn`,
  `tankFill`, `tankBubble`, `cardSink`, `cardSettle`. Removed `domeHex`, `trace`, `node`, `chip`, `chipCore`,
  keyframes `flicker`, `nodeBlink`, `chipIn`.
- `domains/map/components/layers/HeroBoardFxLayer.module.css`: removed `dome`, `domeBase`, keyframes `domeRise`, `pop`.
- `domains/map/components/layers/EmpyreanFxMarks.tsx`: `VoidWingMark` (+ `WING`, `fingerBone`), replaces
  `VoidEyeMark`; removed `STARS`, `RAYS`, `lid`, gradients `fxVoidIris`, `fxVoidFlare`.
- `domains/map/components/layers/EmpyreanFx.module.css`: wing classes and keyframes; removed the eye, stars,
  rune, flare and ray rules and keyframes (`voidToken` kept for the Void Tether).
- `domains/map/components/layers/HeroBoardFxLayer.tsx`: `voidwing` routing, passes `heroUnits`, `heroTechs`.
- `domains/game-shell/components/KeyMoments/heroBoardFx.ts`: the three recipes and `FxMark` names,
  `HeroFxRun.heroTechs`.
- `domains/game-shell/components/KeyMoments/keyMoments.ts`: `JOLNAR_HERO`, `heroTechs` on the hero moment.
- `domains/game-shell/components/KeyMoments/KeyMomentStage.tsx`: passes `heroTechs` to the run.
- `pages/DevFxPage.catalog.ts`: `heroTechs` in the run, `jolnarhero: { heroTechs: 4 }`.
- Tests: `layers/shellTankHeroMarks.test.tsx` (new, 6: rings per planet = units placed, scute counts, cap and
  old entry, no dome; one card slot per swap with old+new, empty tank, layout inside the tank without overlap,
  no circuit/scan), `layers/EmpyreanFxMarks.test.tsx` (wing only where it explores, bones, closed membrane, no
  eye/flare/rays/stars), `KeyMoments/empyreanFx.test.ts` (mark, no flash, quake), `KeyMoments/keyMoments.test.ts`
  (Rin: 3 `tech` facts -> `heroTechs: 3`, another player's fact ignored, none -> absent),
  `layers/signatureMarks.test.tsx` (`aegis` -> `carapace`).

**Stills**: `frontend/test-results/T-0161/<hero>-<large|small>-<ms>.png`, 30 files (large = Stage at 2x,
small = Stage at 0.8x = 40 %). Times: xxcha 600/1400/2200/3200/4400, jolnar 800/1800/2600/3600/4800, empyrean
1800/2900/3700/4700/5600. 0 console or page errors. Servers :8161 and :5361 stopped.

**QA** (in `frontend/`): `npx tsc --noEmit -p tsconfig.app.json` no errors. `npx eslint
src/domains/game-shell/components/KeyMoments src/shared/ui/SignatureMarks src/domains/map/components/layers
src/pages` no issues. `npx vitest --run src/domains/game-shell src/shared/ui src/domains/map src/pages src/styles`
passed: 119 files, 721 tests. (An earlier targeted run saw `pages/fxSheetsViews.test.ts` fail to load on a
`new URL` scheme error reading `DevUnitHardwarePage.tsx`; it passed in the full run - a parallel-session or
env flake, not touched here.)
**Skipped**: `npm run build` (no new module import, tsc covers the edits), a real fact replay in a running game
(/dev/fx plays the same layer), sounds by ear, backend QA (frontend only).

**R64 §64.4 row drafts** (last cell, for the scribe):
- `xxchahero-te`: over each planet that got pieces a tortoise carapace settles, and growth rings appear inside
  its scutes, one ring per PDS or mech really placed there (`carapace`).
- `jolnarhero`: over each Jol-Nar system a laboratory tank fills with water; for each technology swapped the old
  card sinks away and its replacement settles through the water into its place (`labtank`; one card per `tech`
  fact, none = an empty tank).
- `empyreanhero`: the board sinks into a violet void mist; in every planetless system the frontier token settles
  on a dark disc; where the Empyrean have ships a leathery wing folds slowly over the token and dissolves as the
  token is explored (`voidwing`). No eye, no flash.

**`docs/ANIMATIONS_LORE.md` drafts** ("Now" cell; source cell in brackets):
- `hero:xxchahero-te`: A tortoise carapace from above (central, costal and marginal scutes) settles over each
  planet that got pieces; growth rings appear in its scutes, one per unit placed (T-0161).
  [`factions/base.json:938`: the Xxcha are shelled reptiles.]
- `hero:jolnarhero`: A laboratory tank fills with water over each Jol-Nar system; each swapped technology card
  sinks and its replacement settles through the water, one card per real swap (T-0161).
  [`factions/base.json:203`: the aquatic Hylar and their Universities.]
- `hero:empyreanhero`: Void mist and the frontier token on a dark disc; where it explores, a leathery wing folds
  over the token and dissolves as it is read. No eye (T-0161). [`factions/pok.json:76`: mist and frontier;
  the eye is the Obsidian's emblem, `assets/factions/obsidian.png`.]

**Follow-up (orchestrator decisions 2026-12-07)**:
- Decision 1 done: Rin shows ONE tank, over the Jol-Nar home system. New `FxTarget` `"home"` in `fxTargets`
  (`heroBoardFx.ts`): the first tile with a planet whose `factionHomeworld` is the owner's faction (planet data,
  `getPlanetsByTileId`); with no home on the board it falls back to the first system with the owner's units (one,
  never all). `jolnarhero.target` = `"home"`; card count still from `heroTechs`. Test: `shellTankHeroMarks.test.tsx`
  "one tank, over the Jol-Nar home system only" (home picked among unit systems; fallback is one system). The 10
  Rin stills were re-shot (same names, 0 errors; /dev/fx shows one tank over Jol/Nar). QA: tsc no errors, eslint
  no issues, vitest 119 files / 722 tests passed. Servers stopped.
- Decision 2: the Empyrean wing stays unmirrored (no change).
- R64 row update for `jolnarhero`: "over the Jol-Nar home system one laboratory tank fills with water; ..." (the
  rest as drafted above); LORE "Now" cell likewise "over the Jol-Nar home system" instead of "over each Jol-Nar system".
- Still open: `docs/ANIMATIONS_UNITS_HEROES.md` §2 rows for these three are not updated (not my file to edit).

### User verdict (2026-12-07)

- Accepted.
