---
id: T-0164
title: Redraw The Blade's Orchestra - the Obsidian's defining moment, made significant
status: done
owner: designer
scope: frontend
created: 2026-12-07
---

## Goal

When the Firmament player becomes the Obsidian, The Blade's Orchestra plays as the most significant moment of
that faction: the home system turns over into its Obsidian side, the hidden plots are revealed, and every
puppeted player is struck in one rhythm. It must read as a turning point of the game - heavier and longer than an
ordinary signature - while staying grounded (tone rule), not a firework.

## Context

- User (2026-12-07, verbatim, `docs/ANIMATIONS_PLAN.md` and `docs/ANIMATIONS_FEEDBACK.md`): "REDRAW - IT'S THE
  MOST IMPORTANT ACCION FIRMAMENT PLAYER COULD DO WE NEED TO MAKE IT SIGNIFICATNT"; chat: "weźmy ją w tej
  [sesji]" (exception to the units-and-heroes-only rule).
- **Tone rule (binding):** `docs/ANIMATIONS.md`. This is the one place allowed to be big - by weight, darkness,
  duration and sound, not by sparkle, rainbow light or bounce.
- Card (`assets/data/abilities/te_abilities.json:114-122`): "When this faction comes into play: Flip your home
  system, double-sided faction components, and all of your in-play plot cards. Then, ready Cronos Hollow and
  Tallin Hollow if you control them." Lore (`frontend/src/entities/lore/cardLore.ts:519`): "Silent strikes timed to
  the exact second across separate sectors. When the Obsidian reveal their hand, every cut falls in rhythm."
- Facts the frontend gets (explore, file:line): `obsidian_fx` per area (`obsidian_orchestra` = home,
  `obsidian_marionette` = each puppeted home; `src/core/activity.py:1327-1336`), `faction_flipped`
  (`:1320-1325`), `tile_replaced` for the home tile (`:1450-1456`), `plot_revealed` / `plot_token`
  (`:1312-1319`); readied hollows from `src/core/hooks/factions/firmament.py:355-357` (check whether a fact
  reaches the frontend; if not, do not draw the readying - note it in `## Result` as a builder follow-up).
  Frontend assembly: `obsidianMoments()` `KeyMoments/keyMoments.ts:597-624`.
- Today: board recipe `OBSIDIAN_BOARD_FX.orchestra` (`heroBoardFx.ts:296-319`, 6.2 s, mist sweep, quake, mark
  `orchestra`), drawing `OrchestraMark` (`domains/map/components/layers/FirmamentFxMarks.tsx:187-236`,
  `FirmamentFx.module.css:184-308`: black-glass hex, nine cracks, turn-over, puppeteer bar, strings, jerking
  puppets), portrait scene `ObsidianScene` (`KeyMomentStage.tsx:234-326`, 5.2 s, caption "The puppets take the
  stage"). Reduced motion: `FirmamentFx.module.css:396-401`; the portrait scene has no reduced-motion branch.
- Rulings: `docs/rules_tirules/F_firmament.md:23-24` (Orchestra section empty), `:17-18` (units move to the
  Hollows on the flip). No rule change here - drawing only.

## Steps

Direction from the orchestrator; the designer owns the drawing and timing.

1. A clear three-beat structure on the board: (a) the home tile physically turns over to its Obsidian side
   (`tile_replaced`), (b) the revealed plot cards turn face up (real count from `plot_revealed`), (c) "every cut
   falls in rhythm": the strings tighten and each puppeted home (`obsidian_marionette`) takes one blade cut on the
   SAME beat, whatever the number of puppets. Low, heavy sound on each beat (existing samples only).
2. The portrait scene matches the same beats and reads as the faction's turning point (caption may stay).
3. Keep the dim and the mist; drop anything that looks generic (if the nine-crack hex or the jerking cross-bars
   fight the three beats, replace them). Longer than today is fine (aim 7-9 s), but no idle loops.
4. Reduced motion: board parts end at their final frame; the portrait scene gets a static branch.
5. Tests: beats in order; cut count = puppet count and all on one beat; plot count from facts; reduced motion.
   Stills / frames into `frontend/test-results/T-0164/` (play it at `/dev/fx`); also run
   `npm run fx:sheets` only if it supports `/dev/fx` by then (T-0163), else frames by hand.
6. `## Result`: R64 / `docs/ANIMATIONS_LORE.md` row text (the LORE row now says "Keep" - replace), how the tone
   rule is kept.

## Done when

- The Blade's Orchestra plays the three beats on the board and in the portrait scene at `/dev/fx`; QA green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components/KeyMoments src/domains/map/components/layers src/pages
npx vitest --run src/domains/game-shell src/domains/map src/shared/ui src/pages src/styles
npm run build
```

## Out of scope

- Backend (a missing fact becomes a builder follow-up), Marionettes / Puppets of the Blade / other Obsidian
  moments, battle window, units.

## Progress

- Plan (designer): board 8000 ms, beats at 2200 (tile turn, edge-on = `revealAt`, landing 2700), 3600+
  (plots turn face up, stagger 200 ms), 5600 (strings snap taut at 5300, ONE cut on every puppet home at
  5600). No board flash, no cracks, no cross-bars. Portrait scene 6000 ms with the same beats (portrait
  turns at 1800-2400, plot cards face up 3000+, strings + one cut 4400); copy swap pure CSS so `/dev/fx`
  can freeze it; `static` branch for reduced motion. New data: `plots` on the obsidian moment and
  `HeroFxRun.plots` (count of `plot_revealed`).
- Done: `keyMoments.ts` (plots), `heroBoardFx.ts` (`HeroFxRun.plots`, `ORCHESTRA_BEATS`,
  `ORCHESTRA_SCENE_MS`, recipe), `FirmamentFxMarks.tsx` + `FirmamentFx.module.css` (new OrchestraMark),
  `HeroBoardFxLayer.tsx` (passes plots), `KeyMomentStage.tsx/.module.css` (ObsidianScene + preview),
  `DevFxPage.tsx/.catalog.ts` (`&scene=1`, `&still=1`). Tests written and green (targeted). Frames in
  `frontend/test-results/T-0164/` checked (board + scene, stills + real time). Next: full QA, Result.
- Finding: `vector-effect: non-scaling-stroke` makes Chrome ignore `pathLength`, so a dash-drawn line
  shows as dashes from frame 0 - the scene's slash/strings use scale/opacity instead (guarded in
  `KeyMomentStage.obsidian.test.tsx`).
- Finding: no fact for readied Hollows (`exhaust.ready_planets`, `src/core/hooks/factions/firmament.py:355`;
  `src/core/activity.py` has no planet-ready fact) -> not drawn, builder follow-up.
- Full QA green (below). Done.

## Result

**What plays now.** Board (`OBSIDIAN_BOARD_FX.orchestra`, 8000 ms, dim 0.6 + mist, beats in
`ORCHESTRA_BEATS`): (1) a slab of black glass settles on the home, rises and turns over; edge-on at
2200 ms the real tile swaps to its Obsidian side (`revealAt`), and the slab drops flat at 2700 ms with a quake,
a low thud and one dust ring, then clears; (2) one card per `plot_revealed` fact rises out of the home face
down and turns face up from 3800 ms, 200 ms apart (the whole row within 800 ms), showing the blade; (3) a
string runs from the home to every puppeted home, they all snap taut at 5300 ms, and at 5600 ms ONE blade
cut with a dark gash falls on every puppet: the same keyframes, no per-puppet delay, a second quake and one
heavy sound, however many puppets there are. The scene is clean by about 7400 ms, with no loops. Portrait scene
(6000 ms, `ObsidianScene`): the Firmament portrait turns edge-on (1600-2000) and the Obsidian side comes
down (2000-2400, stage shake); the copy swaps on the same beat; the plot cards turn face up in the copy
from 3200; one string per puppet runs from the vortex off-stage and snaps taut at 4600, and a single slash
cuts them all at 4800 (second shake). Caption kept. Removed: the nine-crack hex, the white flip glow, the
board flash, the puppeteer cross-bars and the jerking puppets, plus the portrait burst and cracks.

**Data.** `plots` on the obsidian moment (`keyMoments.ts`, count of the owner's `plot_revealed`),
`HeroFxRun.plots` (`heroBoardFx.ts`), passed by `KeyMomentStage` → `HeroBoardFxLayer` → `OrchestraMark`.

**Tone rule.** It is big by weight, not by sparkle. It is the darkest dim of any moment (0.6), lasts 8 s,
lands on two quakes, and every beat has a low sample (rate ≤ 0.6). There is no flash at all: `flashAt` was
removed and there is no white burst. Light is the single Obsidian violet, used on edges and the cut only.
The easing is heavy: a slow lift, a fall that speeds up, and no overshoot or bounce. One idea per beat.

**Reduced motion.** Board: every Orchestra part has 1 ms / 0 delay, so it jumps to its final frame and
the board is left clean. Scene: `still` (= `useMotionPolicy().reduced`) renders a static
picture (Obsidian portrait and copy, cards face up, no strings) with `animation: none`.

**/dev/fx.** `?fx=moment:orchestra` plays the board (3 plots, 2 puppets; the empty system stands
in for a second home). `&scene=1` shows the portrait scene full screen (portal), `&still=1` its
reduced-motion picture; `&at=` freezes both.

**Frames:** `frontend/test-results/T-0164/` - `board-stills.png`, `board-realtime.png` (20 frames
over 8 s, unfrozen), `scene-stills.png`, `scene-realtime.png` (unfrozen), `still-at-01000.png`
(reduced motion), `console-errors.txt` (none). `npm run fx:sheets` only films `/dev/units`, so the
frames were taken by hand with Playwright (script piped to node; writing a script file into
`test-results/` was denied).

**Proposed text for the orchestrator** (I did not edit docs):
- `docs/ANIMATIONS_LORE.md:461`, last two columns: Drawing - "Three beats: a black-glass slab turns
  over the home (the tile flips edge-on), one card per revealed plot turns face up, strings snap taut to
  every puppeted home and one blade cut falls on all of them at once." Verdict - "Redrawn (T-0164):
  card text (flip home + plots) and lore `cardLore.ts` bladesorchestra 'every cut falls in rhythm'."
- `docs/rules/R64.md` 64.4 table, new row after `firmamenthero`: `| orchestra (moment) | The Blade's
  Orchestra - flip the home system and all plot cards | the home slab turns over, the revealed plots turn
  face up, one simultaneous cut on every puppeted home; portrait scene with the same three beats
  (`orchestra`) |`

**QA** (in `frontend/`): `npx tsc --noEmit -p tsconfig.app.json` clean. `npx eslint
src/domains/game-shell/components/KeyMoments src/domains/map/components/layers src/pages` clean.
`npx vitest --run src/domains/game-shell src/domains/map src/shared/ui src/pages src/styles`: 121
files, 763 tests passed. `npm run build`: OK (only the old chunk-size warning). Skipped: backend QA
(frontend only). An earlier tsc run failed in `battle/shotOrigin.test.tsx`, which belongs to the parallel
shot-geometry ticket; it was clean on the final run.

**For the orchestrator to decide.**
1. Builder follow-up: no Activity fact for the readied Cronos/Tallin Hollow
   (`firmament.py:355-357`), so the readying is not drawn.
2. The full moment is now 6 s scene + 8 s board = 14 s, against 11.4 s before. Cut the scene if that
   is too long.
3. Plot cards show a blade glyph, not the plot's name. The ids are in `plot_revealed.value`, so a
   name label would be possible if wanted.
4. `DevFxPage.test.tsx:33` (the `Record<string, unknown>` cast in `boardRecipes`) is not my edit. It
   arrived while I worked, and it is what keeps tsc clean now that `heroBoardFx.ts` exports numbers
   (`ORCHESTRA_SCENE_MS`, my export, and possibly T-0162's).

### Orchestrator decision (user, 2026-12-07)

- Accepted as is ("jest dobrze"): 14 s total (6 s scene + 8 s board), plot cards show a blade, no name.
- Hollows readying stays undrawn until the engine emits a fact; builder follow-up, not ticketed yet.
- Committed together with T-0162: both edit `heroBoardFx.ts`, `HeroBoardFxLayer.tsx` and `DevFxPage*`.
