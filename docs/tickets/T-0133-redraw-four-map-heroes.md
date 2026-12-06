---
id: T-0133
title: Redraw four map heroes - Argent, Letnev, Saar, Ral Nel
status: done
owner: designer
scope: frontend
created: 2026-12-06
---

## Goal

Four heroes that already animate on the map get the drawings decided in T-0043, each telling its card's
story with the faction's own motifs instead of a stock icon.

## Context

- Decisions and motifs: `docs/ANIMATIONS_PLAN.md` (the `🔁 REDRAW (T-0043) — planned:` line of each) and
  `docs/ANIMATIONS_LORE.md`; verdicts in `docs/tickets/T-0043-faction-animation-review.md`.
  - **Argent — Mirik Aun Sissiri**: a flock of ships swirling as one and settling on each command token (no DNA helix).
  - **Letnev — Darktalon Treilla**: rank after rank of ship shadows filling the system (no reticle; the shadows stay).
  - **Saar — Gurno Aggero**: the dock relay firing, a ring of vitrified rock spreading (no abstract blast ring).
  - **Ral Nel — Director Nel**: the pass marker burning out in carrier noise (no padlock).
- Facts and `file:line` of every current recipe, drawing, caption and test: `T-0132` `## Result`, table "Redraw".
- Drawing rules (top of `docs/ANIMATIONS_PLAN.md` and `docs/handoff/ANIMATIONS_PAUSED.md` § Decyzje):
  strength follows the card, never more pieces than the card moves; colours from `assets/factions/<faction>.png`;
  real unit sprites in the player's colour; T-0063 is the measure for calm. Recipe grammar: `docs/ANIMATIONS.md` §3
  (12-beat clock, shared looks/motions, no new colours, no fixed ms). Reduced motion guard `styles/reducedMotion.test.ts`.

## Steps

1. Redraw the four recipes and glyphs; remove what the old drawings used and nothing else uses.
2. Tests: one per hero for the new glyph/recipe shape (counts follow the real units/tokens of the fact).
3. Stills at `/dev/fx` into `frontend/test-results/T-0133/`, large and at 40 % zoom.
4. In `## Result`: the new one-line text for each `docs/rules/R64.md` §64.4 row and each `docs/ANIMATIONS_LORE.md`
   entry (the scribe pastes them; the designer does not edit those files).

## Done when

- Each of the four plays the planned motif at `/dev/fx` and in a real fact replay; stills saved.
- QA green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components/KeyMoments src/shared/ui/SignatureMarks src/domains/map/components/layers src/pages
npx vitest --run src/domains/game-shell src/shared/ui src/domains/map src/pages src/styles
```

## Out of scope

- `src/` (backend), `docs/rules/`, `docs/ANIMATIONS_LORE.md`, other heroes.

## Result

Opus redraw, 2026-12-06 (replaces the rejected Sonnet result; Sonnet's plumbing kept: mark names `flock` /
`legion` / `relay`, `flockKeys`, neighbours for `relay`, the carrier-ring fill fix).

**What each hero draws now** (`/dev/fx?fx=hero:<id>`, map only):

- **Argent - Mirik Aun Sissiri** (`flock`): the ships the card really moved (`hero_ship`, at most 6 per system)
  swirl in from outside the system as one flock and settle round a small command-token hex at the centre. Each
  ship has a short tapered tail that goes with it: one smooth filled shape in the turning frame, longest at full
  speed and gone when the ship lands. The full-spiral polylines are gone, so no line stays on the board. Sprites
  are real and upright.
- **Letnev - Darktalon Treilla** (`legion`): the board-wide ship shadows stay. Behind the Letnev fleet of each
  system, two ranks of its own shadows come out of the dark: two per real non-fighter ship there (at most 8).
  Each shadow is the sprite of the ship it follows, black with a thin red rim; rank 1 is at 0.9 opacity, rank
  2 at 0.55. They stand only in free space (`legionSpots`: planet discs, name/value boxes, unit stacks and the
  system number are kept clear, and a shadow with no free place is left out). No pool of darkness, no reticle.
- **Saar - Gurno Aggero** (`relay`, rework 3): the relay hexes tighten on the dock's real spot (the planet it
  stands on, `dockPlanet`; in /dev/fx that is Lisis II in the Saar home next door), and a lance with a soft
  glow crosses to the system, with a brief small flash at impact (radius 40). The blast leaves a band of
  glassed rock along the system's edge (`saarGlassRim`): 60 short pieces round the hex rim, about 26 px wide
  (4-30 px inside the edge), sharing their corners. A piece that would touch a planet disc, a name or value
  box or the system number is left out. The band passes under unit stacks: those pieces stay, drawn at 0.6 so
  the units read through (the effect layer is drawn above the map). In the /dev/fx stage system 38 of 60
  pieces remain, one mostly continuous band with gaps only at the two planets and the number. The band
  glasses from the lance's side round to the far side (760-1460 ms). Each piece is white-hot, then Saar
  orange, then cools to bright amber glass (`#fxSaarGlass`, about twice the earlier alpha) with a light warm
  line along the rim, a fine crack on 1 piece in 8 and a glint on 1 in 12. No centre ring, no ash scorch, no
  piece outlines. Without a dock nearby (an old entry), the lance falls from above.
- **Ral Nel - Director Nel** (`signal`, rework 2): passed, then back in. No text and no lock. While passed
  (0-2.95 s), a dead, pale flat trace lies across the system with a cursor sweeping it twice, and the four
  signal bars are empty grey stubs. The intrusion's noise eats the trace from the ends inwards (1.5-2.95 s).
  At the 3 s flash the dead trace is gone and the carrier jolts back to life in the Ral Nel green (`liveHalf`):
  one sharp beat in the middle (40 px), then a strong steady wave (13 px, stroke 4 with a soft glow) running
  out to both ends by 3.35 s, like a revived flatline. The bars fill one by one (3.05-3.5 s); the wave and the
  bars hold until about 4.9 s and fade with the layer. The static bits are gone. The fog is lower (at most
  0.15, 0.45 at the flash), and the carrier ring is thinner.

**Files** (`frontend/src/`):
- `domains/map/components/layers/legionSpots.ts` (new: `legionSpots`, `takenBoxes`, `SHADOW`, `LEGION_RANKS`,
  `LEGION_MAX`).
- `domains/map/components/layers/saarGlassRim.ts` (new, rework 2: `glassRim`, `RIM`, `RimPiece`).
- `domains/map/components/layers/HeroFxMarks.tsx`: `Legion`, `Flock` (+ `flockOrbit`, `FLOCK_TAIL`; `flockPath`
  removed), `Relay` (rim band, `dockPlanet`, `dockReach` to the planet; the `VITRIFIED` crust and the
  `fxSaarAsh` scorch were removed in rework 2), `MarkDefs` gradients `fxFlockTail`, `fxSaarGlass`; `Mark` passes
  `shadows`, `rim`, `rimShift`.
- `domains/map/components/layers/HeroFxMarks.module.css`: `legionShadow`, `flockTail`, `relayBeam`, `crustHeat`
  / `crustPlate` / `crustHot` / `crustCrack`, `glint`, keyframes `rimIn`, `plateCool`, `seamCool`. Removed:
  `legionPool`, `legionRank`, `legionShip`, `flockWake`, `flockTokenCore`, `glass`, `relayScorch`, `crust`,
  `crustSpread`.
- `domains/map/components/layers/RalNelFxMarks.tsx`, `RalNelFx.module.css`: `DEAD_TRACE`, `traceBlip`,
  `liveHalf` + `BEAT` (revived carrier), bars `barIdle` / `barFill` / `barFade`, `liveGlow`. Removed: the
  `PASSED` plate and text, `BURN_BITS` static, `LIVE_WAVE`.
- `domains/game-shell/components/KeyMoments/heroBoardFx.ts`: recipe comments of `letnevhero` and `ralnelhero`
  only.
- Tests: `layers/redrawnHeroMarks.test.tsx` (13 tests). Argent: ships = moved, one closed tail each, orbit
  numbers. Letnev: 2 per real ship and never a fighter, nothing in a planet box or a stack box, shadows never on
  each other, cap. Saar: lance from the neighbour dock and from the dock's planet; in an empty system the band
  runs round the rim with one gap at the system number, every corner lies near the edge, few cracks and glints;
  in a busy system no piece touches a planet disc, a name or value box, a stack or the number.
  `layers/RalNelFxMarks.test.tsx`: trace unbroken on one line, noise reaches the middle last and ends before
  the flash, 4 bars, two revived halves each starting at the middle with the beat and reaching the end, no
  static, no `<text>`, no lock.

**Stills**: `frontend/test-results/T-0133/<hero>-<large|small>-<ms>.png`, 40 files. Large = the middle of the
stage at 2x; small = the whole excerpt at 0.8x (about 40 % of large). Times: argent 600/1300/2000/2800/3800,
letnev 800/1500/2400/3400/4600, saar 500/800/1200/1900/3200, ralnel 800/2300/3050/3400/4300. There were 0
console or page errors. The script was piped to node from stdin because the edit tool may not write there.
`stills.mjs` in that folder is Sonnet's old script and is stale. Servers :8133 and :5333 have been stopped.
Rework 2: only the 20 Saar and Ral Nel stills were re-shot (same names, overwritten, 0 errors); Argent and
Letnev stills are unchanged.

**QA** (in `frontend/`, rework 2): `npx tsc --noEmit -p tsconfig.app.json` reported no errors. `npx eslint
src/domains/game-shell/components/KeyMoments src/shared/ui/SignatureMarks src/domains/map/components/layers
src/pages` reported no issues. `npx vitest --run src/domains/game-shell src/shared/ui src/domains/map
src/pages src/styles` passed: 114 files, 683 tests. `npm run build`: see Progress (new module import).
Rework 3 (Saar only): the 10 Saar stills were re-shot (0 errors). tsc reported no errors on the re-run; the
first run tripped over `domains/battle/protoWarSun*`, which a parallel session deleted mid-run. eslint
reported no issues. vitest passed: 115 files, 697 tests (the suite now includes the parallel tickets'
tests). `npm run build` was skipped: no new module, only imports inside existing files, which tsc checks.
**Skipped**: a real fact replay in a running game (/dev/fx plays the same layer and recipes through
`useHeroFx`), sounds by ear, backend QA (frontend only).

**R64 §64.4 row drafts** (last cell, for the scribe):
- `argenthero`: the ships the card really moved (`hero_ship`, at most 6 per system) swirl in as one flock, each
  with a short soft tail that goes with it, and settle round the command token at the system centre (`flock`).
- `letnevhero`: the board darkens under drifting ship shadows. Behind the Letnev fleet of each system, two ranks
  of its own shadows come out of the dark: two per real non-fighter ship (at most 8), black with a red rim, only
  in free space. Planets, names, values and counts stay uncovered (`legion`).
- `saarhero`: the relay of the Saar dock next to the system fires from the dock's planet, and a lance crosses to
  the system with a brief flash. A band of glassed rock forms along the whole edge of the system from the
  lance's side round, glowing white and cooling through orange to amber glass with a few fine cracks and
  glints. It passes faintly under unit stacks; planets, names, values and the system number stay uncovered
  (`relay`). Without a dock nearby, the lance falls from above.
- `ralnelhero`: passed, then back in. Over each Ral Nel system a dead flat carrier trace (the passed state)
  lies under empty signal bars, and the intrusion's noise eats it. At the flash the carrier jolts back to life:
  one sharp beat, then a strong green wave spreading out to both ends, while the bars fill one by one
  (`signal`). No text, no lock.

**`docs/ANIMATIONS_LORE.md` drafts** ("Now" cell; source cell in brackets):
- `hero:argenthero`: The ships the card moved spiral in as one murmuration with short soft tails and settle on
  the command token (T-0133). [`factions/pok.json:3`: the Shikrai are birds.]
- `hero:letnevhero`: Board-wide ship shadows. Two ranks of black, red-rimmed shadows of the real fleet (2 per
  non-fighter ship, at most 8) come out of the dark in the free space of each Letnev system (T-0133).
  [`factions/base.json:341`: an armada blotting out a sun.]
- `hero:saarhero`: The dock's relay fires a lance from the dock's planet, and a band of glassed rock forms
  along the edge of the system, cooling from white-hot through orange to amber glass. It passes faintly
  under units and never lies over planets, names or values (T-0133). [`cardLore.ts:49`: "scoured down to
  ash and bedrock".]
- `hero:ralnelhero`: Passed, then back in. The passed player's dead flat carrier is eaten by noise, and at the
  flash it jolts back as a beat and a strong green wave while the empty signal bars fill (T-0133).
  [`te_factions.json:308`: signal intrusion; the card: "no longer be passed".]

**User verdict 2026-12-06**: Argent and Letnev accepted (Letnev keeps two shadows per real ship, at most 8).
Saar and Ral Nel were reworked as above (rework 2). Second verdict: Ral Nel accepted; Saar was too weak, so
rework 3 made the band twice as wide and as bright and lets it pass under stacks.

**Questions for the orchestrator**:
1. Saar: the effect layer is drawn above the map, so the band cannot truly go under a stack. The pieces that
   cross a stack's footprint are drawn at 0.6 instead (26 of the 38 in the /dev/fx stage system, because ship
   footprints are large). Ships stay readable but slightly amber-tinted for about 3 s.
2. Ral Nel (accepted): the signal bars stand where they always stood (above the system centre), and on the home system
   they touch a planet's flag counter for about 2 s. That is unchanged from before this ticket.
3. Argent (open from Sonnet): `hero_ship` facts are not per system, so every target system shows the same
   moved set.

## Progress

- Opus designer, 2026-12-06: status in-progress. Plan: keep Sonnet's plumbing (mark names, recipe, `flockKeys`,
  `dockReach`, neighbours for `relay`, carrier-ring fill fix). Redraw: Argent = smooth tapered comet tails that
  travel with each ship (no full-spiral polylines); Letnev = two receding ranks of shadows per real non-fighter
  ship, placed only in free space (`podSpots`-style search with the board's reserved boxes); Saar = a closed
  crust of cracked glass plates (shared edges) that the shock front heats and that cools to dark glass, no
  flying shards; Ral Nel = no text: the "passed" state as a flat, dead carrier line that the noise eats and
  burns out at the flash. Next: code, tests, stills.
- Code done: `layers/legionSpots.ts` (new), `HeroFxMarks.tsx` (`Legion`, `Flock` + `FLOCK_TAIL`, `Relay` +
  `VITRIFIED` crust, `dockPlanet`), `HeroFxMarks.module.css`, `RalNelFxMarks.tsx` (`DEAD_TRACE`, `BURN_BITS`,
  `LIVE_WAVE`), `RalNelFx.module.css`, recipe comments in `heroBoardFx.ts`. Tests rewritten
  (`redrawnHeroMarks.test.tsx` 12, `RalNelFxMarks.test.tsx` 4) - green; tsc + eslint clean. Next: stills on
  :8133/:5333, look, tune, full QA.
- Stills looked at and tuned: Letnev shadows larger with a crisper red rim; Argent tails longer; Saar classes
  renamed `crust*` (`.plate` collided with the Titans' plate class), glass = gradient body `#fxSaarGlass` under
  a cooling hot layer; Ral Nel flatline thicker with a cursor blip. Stills script is piped to node from stdin
  (edit tool may not write outside `frontend/src`). Next: final still run, full QA, Result.
- Done: final stills (40, 0 errors), QA green, build OK, servers stopped, Result written, status review.
- Rework 2 (user verdict: Argent + Letnev accepted; Saar, Ral Nel again). Code + tests done: Saar = thin band of
  glass along the free hex rim (`layers/saarGlassRim.ts`, `takenBoxes` shared from `legionSpots.ts`), no centre
  ring/scorch; Ral Nel = dead trace eaten by noise, at the flash revived into a beat + strong green wave from the
  middle out (`liveHalf`), bars empty -> fill, fog lower. Targeted tests/tsc/eslint green. Next: Saar + Ral Nel
  stills, full QA, Result.
- Rework 2 done: stills looked at and tuned (60 short rim pieces, round test for planet discs, edge line only,
  no piece outlines; bar stubs 0.6). 20 Saar/Ral Nel stills re-shot (0 errors), servers stopped, full QA green
  (683 tests), `npm run build` OK, Result updated, status review.
- Rework 3 (Ral Nel accepted; Saar too weak): band 26 px wide (`RIM` 4-30 px), brighter `#fxSaarGlass` and edge
  line, stacks no longer excluded (`takenBoxes(..., { stacks: false })`); pieces under a stack are marked
  `under` and drawn at 0.6. Saar stills re-shot, QA green, servers stopped, Result updated, status review.

## Orchestrator verdict (2026-12-06)

The Sonnet attempt above is **rejected by the user**; the ticket goes back to `open` for an Opus designer, who
starts from Sonnet's code and tests but redraws every look. Problems seen on the stills:
- Letnev: 19 fixed black blobs per system cover planets, names and counts; the count does not follow the card.
- Saar: the "vitrified rock" ring reads as confetti squares.
- Ral Nel: a white "PASSED" plate in green fog reads as a debug label, not a marker burning out in noise.
- Argent: the swirl idea reads, but the thin, ragged orange wakes look cheap.
