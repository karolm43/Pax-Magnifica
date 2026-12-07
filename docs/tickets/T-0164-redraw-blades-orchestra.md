---
id: T-0164
title: Redraw The Blade's Orchestra - the Obsidian's defining moment, made significant
status: open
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
