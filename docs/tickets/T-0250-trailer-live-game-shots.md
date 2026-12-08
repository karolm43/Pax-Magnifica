---
id: T-0250
title: Trailer — live game shots (full map, hero portrait scenes, battle, council, victory)
status: open
owner: builder
scope: frontend
created: 2026-12-08
---

## Goal

The trailer shows the real game, not dev excerpts: the full galaxy map with fleets and player panels, each
hero's full-screen portrait scene followed by its board effect, a real space battle with the physical d10s,
the council vote, the victory podium. One command records each live shot as a clean 1920x1080 30 fps clip,
reproducible from a prepared save, without touching `saves/` or ports 8000/5173.

## Context

- Shot list: `docs/trailer/SCENARIUSZ.md`. Live shots: 02–14, 15 (Star Forge in game), 16 (a BIG space
  battle: full fleets on both sides — war sun, dreadnoughts, cruisers, destroyers, fighters — several rounds,
  ending in a victory), 17, 18, 26, 27, 28, 29, 33, 34 (technology tree in `TechnologyOverlay`: research a
  tech, slow pan across the tree), 35 (production window, new ships arriving), 36 (exploration + relic
  reveal), and the hero shots 20–25 recorded IN GAME (portrait scene + board effect on the full map). The
  T-0247 dev-page clips are optional close-up inserts, used only when they look good.
- The trailer is a presentation of the game: every live shot is framed and paced like a game trailer
  (eased camera, nothing cut mid-animation, no empty or half-loaded screens, no loading spinners).
- Factions on the table: Muaat, Firmament/Obsidian, Mahact, Creuss, Letnev, L1Z1X.
- Hero portrait scene + board effect: `KeyMomentStage`, `HeroBoardFxLayer`, `docs/rules/R64.md` §64.4.
- Game state setup: God-Mode (`/god-mode/patch`, `core/board_edit.*`) is allowed here — this is a
  presentation fixture, not bot logic. A hero must still be USED through its normal API route so the real
  Activity entry fires the real moment.
- Existing harness: T-0247 (`frontend/trailer/`, `playwright.trailer.config.ts`, e2e stack :8100/:5273,
  seeded `Math.random`).
- Recording a live app cannot be frame-stepped. Record in real time: a headed Chromium window at exactly
  1920x1080 (kiosk / app mode, no browser chrome, cursor hidden), captured with ffmpeg `gdigrab` (or
  `ddagrab`) at 30 fps, `libx264 -crf 14 -preset veryfast`, then trimmed. Verify no dropped frames
  (ffmpeg `dup`/`drop` counters) and report them per shot. If the machine drops frames, report it — do not
  silently accept a stuttering clip.
- Camera moves on the map (slow pan / zoom to Mecatol Rex for shot 04) use the map's own camera API driven
  by the script with eased timing — no hand-moved mouse.
- Hide anything a viewer must not see: dev menus, God-Mode panels, debug overlays, the OS cursor.

## Steps

1. `+frontend/trailer/fixtures/` — one prepared game per scene (built via the API + God-Mode from a fresh
   game, saved under `trailer-out/saves/`, never in `saves/`).
2. `+frontend/trailer/live.trailer.ts` — per live shot: load fixture, set camera, start ffmpeg capture,
   perform the action (hero use, move, battle roll, vote), stop, trim to the shot length.
3. `frontend/trailer/shots.ts` — live shots added to the same table (`kind: "live"`).
4. `docs/trailer/NAGRYWANIE.md` — how to record live shots.

## Done when

- `npm run trailer:capture` with `KIND=live` produces every live clip listed above in `trailer-out/`,
  1920x1080, 30 fps, 0 dropped frames reported, no dev UI or cursor in frame.
- Each hero shot shows the portrait scene and then the board effect on the full map.
- The orchestrator has reviewed stills of every clip.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.node.json
npx eslint trailer
```

Then render one hero shot (`SHOT=20 KIND=live`) and report ffprobe + dropped-frame count + 4 stills.

## Out of scope

- Fixing animation bugs found while recording: report them with a still, do not fix.
- Music, editing, titles.
