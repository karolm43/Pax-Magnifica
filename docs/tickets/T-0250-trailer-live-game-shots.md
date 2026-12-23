---
id: T-0250
title: Trailer — live game shots (full map, hero portrait scenes, battle, council, victory)
status: done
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

## Result

### What was built (shot 20 first, per the work order)

- `frontend/trailer/live/capture.ts` — recording machinery. The picture is the page only, through
  CDP `Page.startScreencast` (JPEG quality 100, every frame), with reception timestamps; `retime()`
  re-samples to a constant 30 fps and counts repeated source frames. A headed Chromium is used on
  purpose: headless software rendering runs the map at ~13 fps; headed runs at 42–46 fps here.
  No desktop grab, so the cursor, overlapping windows and browser chrome cannot reach a clip.
- `frontend/trailer/live/api.ts` — typed client for the isolated backend (:8100).
- `frontend/trailer/fixtures/muaat-nova.ts` — six-seat fixture (trailer factions) through the real
  routes: `/game/new` → `/setup/skip` → God-Mode presentation patch. War sun on Mecatol Rex, a
  Letnev fleet in the neighbouring system with the most planets, hero unlocked, ACTION phase.
  The hero is then used through `/tactical/activate` → `/tactical/move` → `/offers/accept`, so the
  real Activity entry fires the real key moment.
- `frontend/trailer/live.trailer.ts` — the live spec (`KIND=live`): fixture, clean view, camera,
  screencast, action, trim, encode, sidecar, stills, assertions.
- `frontend/trailer/paths.ts`, `frontend/trailer/live/ports.ts` — shared paths/ports.
- `frontend/trailer/shots.ts` — discriminated `TrailerShot` (`kind: "fx" | "unit" | "live"`); shot
  20 is the first live row (`scene: "nova-seed"`, 15 700 ms trimmed clip).
- `frontend/trailer/capture.trailer.ts` — now renders `fx`/`unit` rows only (dev path unchanged in
  behaviour; verified with SHOT=15).
- `frontend/trailer/playwright.trailer.config.ts` — `KIND=live` selects `live.trailer.ts`, otherwise
  the dev-page spec; ports imported from `live/ports.ts`.
- `docs/trailer/NAGRYWANIE.md` — live-shot section: command, what it does, clean view per shot,
  reports, adding a live shot.

The game's own **H** clean view is used for the hero shot; the harness pins the same rules
(`styles/cleanView.css`: header height 0, `[data-chrome]` hidden) during the take, because the game
leaves clean view by itself when a decision window arrives. Capture-only CSS also hides the moment's
"Skip" buttons and the Decisions column. Panels stay for interface shots (clean view off).

### Shot 20 — Nova Seed, end to end

Command: `$env:KIND="live"; $env:SHOT="20"; npm run trailer:capture`

- Output: `trailer-out/20-nova-seed.mp4`
- ffprobe: **1920x1080, 30/1 fps, 471 frames, 15.700 s**
- Source screencast: 814 frames, 42.16 fps effective, **66 duplicated output frames (14.0%)**
  (the portrait is partly static; no dropped/corrupted frames, `nb_frames` matches the requested
  length exactly)
- Sidecar: `trailer-out/20-nova-seed.json`; stills: `trailer-out/.stills/20-nova-seed/01..06.png`
- Content: map lead (with the fleet in the target system) → full-screen Adjudicator Ba'al portrait
  scene → supernova over the clean full map; tactical panel disappears during the portrait.

The screencast surface in a headed window is 1920x1073 in the 1920x1080 emulated viewport (window
client vs emulated viewport), so the encoder scales to exactly 1920x1080 (0.65% vertical). The
layout itself is 1920x1080.

### QA

- `npx tsc --noEmit -p tsconfig.node.json` — pass (0 errors)
- `npx eslint trailer` — pass; this shell's `npx` intermittently failed to resolve its wrapper
  ("could not determine executable to run"), so the same lint was re-run as
  `npm exec -- eslint trailer` and `node node_modules/eslint/bin/eslint.js trailer` — both exit 0
- Live run above — pass (1 passed, 53 s)
- Dev-page regression: `$env:SHOT="15"; npm run trailer:capture` — pass (`15-star-forge.mp4`,
  84 frames)

### Anti-vacuity

The capture is a recording, not a unit test, so the guard is the run itself: `waitForNovaSeed`
throws if the engine never raises the hero decision, and the test waits for `[data-kind="hero"]`
before marking the scene instant.

1. Temporarily set the fixture's `muaathero` state to `"locked"` (the hero cannot be used):
   `SHOT=20 KIND=live npm run trailer:capture` → **failed** at
   `Error: Nova Seed offer never appeared` (`frontend/trailer/fixtures/muaat-nova.ts:200`).
2. Restored `"unlocked"` and re-ran: **1 passed**, the numbers above.

### Notes / open questions

- Only shot 20 is implemented, as instructed by the work order ("first ONE hero shot end to end …
  then stop"). The remaining live shots (02–19, 26–29, 33–35) need their fixtures/scene builders;
  the harness is table-driven and ready for them.
- The 15.7 s clip is longer than shot 20's 10 s slot in `SCENARIUSZ.md` (the full portrait + board
  effect); the editor cuts it.
- No production animation bug surfaced in shot 20. The portrait scene's translucent board backdrop
  is the designed look, not a capture leak.

### Closed 2026-12-23

Closed without further work (queue clean-up, user decision 2026-12-23). The trailer has been stopped since 2026-12-10 and
its footage shows the game screen from before T-0867. The code in `frontend/trailer/` and `docs/trailer/` stays. When the
user returns to the trailer, one new ticket starts from `docs/handoff/TRAILER.md`.
