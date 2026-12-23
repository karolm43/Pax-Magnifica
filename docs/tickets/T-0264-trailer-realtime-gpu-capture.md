---
id: T-0264
title: Record trailer shots in real time from the live window with GPU capture
status: done
owner: orchestrator
scope: frontend
created: 2026-12-09
---

## Goal

A trailer shot is recorded from the real game, in real time, at 2560x1440 and 60 fps: ffmpeg grabs the
headed Chromium window with `gfxcapture` (or `ddagrab` in kiosk mode) and encodes it with `h264_amf`. The
camera push-in runs inside the page on `requestAnimationFrame`. The first proof shot is 20 (Nova Seed):
it must fill the frame, show no HUD and play with no repeated frames.

## Context

- Binding rules: `docs/trailer/RULES.md` (user decision 2026-12-09), sections 1 and 3.
- Banned: `frontend/trailer/live/frameClock.ts` (frame stepping), CDP `Page.startScreencast`
  (`frontend/trailer/live/capture.ts`), ffmpeg `zoompan`.
- Reusable: the eased `zoomLevel` + `[data-table-scroller]` tween in `frontend/trailer/live/capture.ts`
  (around line 240), the cinema view (`html[data-cinema]`, `data-board-hud`, `frontend/src/styles/cleanView.css`),
  fixtures `frontend/trailer/fixtures/{table,heroes,muaat-nova}.ts`, scene builders in
  `frontend/trailer/cinema.trailer.ts`.
- Machine: ffmpeg 9.0.2 with `gfxcapture`, `ddagrab`, `h264_amf`, `hevc_amf`; AMD RX 6750 XT; display
  2560x1440 at 60 Hz.
- Trailer work stays on Opus (user decision 2026-12-08); no DeepSeek workers.

## Steps

1. `+frontend/trailer/live/gpuCapture.ts`: launch headed Chromium as a borderless 2560x1440 window
   (`--kiosk` or `--app` plus `--window-position=0,0`), find its window, start ffmpeg
   `gfxcapture` on it (fallback `ddagrab` on the output), `-c:v h264_amf -rc cqp -qp_i 16 -qp_p 16
   -quality quality -r 60 -pix_fmt yuv420p`, and stop it cleanly (`q` on stdin) when the scene ends.
2. `+frontend/trailer/live/camera.ts`: in-page camera moves (push-in, pan, hold) as one
   `requestAnimationFrame` loop with easing, driving `zoomLevel` and the table scroller. Lift the tween out
   of `capture.ts`.
3. `frontend/trailer/cinema.trailer.ts`: shot 20 records through `gpuCapture.ts` + `camera.ts`; the
   frame-clock path is removed from the spec.
4. `frontend/trailer/playwright.trailer.config.ts`: viewport 2560x1440 for the live kind.
5. Verify: `ffprobe` reports 2560x1440, 60/1; `mpdecimate` on the effect section reports no dropped
   duplicates beyond the static portrait hold; a contact sheet from `trailer-out/.stills/` shows the effect
   filling at least a quarter of the frame height.

## Done when

- `$env:KIND="cinema"; $env:SHOT="20"; npm run trailer:capture` writes
  `trailer-out/20-nova-seed-1440p60.mp4` in roughly real time (shot length plus setup, not minutes per
  second of footage).
- The clip is 2560x1440 at 60 fps with no seat stat areas, laws, effects tray, tutorial card or cursor.
- The camera push-in is smooth and happens in the page, not in ffmpeg.
- The user has watched the clip and accepted it before any other shot is recorded.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.node.json
npx eslint trailer
```

Then the capture command above, `ffprobe` on the output and a contact sheet of the clip.

## Out of scope

- Other shots, the script (T-0265), title cards, music and the final edit.
- Changes to the hero effects themselves; defects seen while recording are reported with a still.

## Result

Shot 20 is recorded: `trailer-out/20-nova-seed-1440p60.mp4`, 2560x1440, 60/1, 21.3 s, yuv420p BT.709
limited range (`tv`), recorded in 45 s end to end. Waiting for the user's review.

Changed files:

- `+frontend/trailer/live/gpuCapture.ts`: fullscreen headed Chromium at device scale 4/3 (CSS layout
  1920x1080), `LiveRecorder` (`start`/`hold`/`until`/`mark`/`stop`), sidecar JSON with `marks`,
  `stalls` (long tasks in clip time) and `maxLagMs`.
- `+frontend/trailer/live/camera.ts`: `placeCamera`, `armCamera` + `playCamera` (zoom switch behind a
  cover, then a compositor animation that ends on the real zoom), `moveCamera`, `cameraDone`.
- `+frontend/trailer/fixtures/names.ts`; `fixtures/table.ts`, `fixtures/muaat-nova.ts` name the seats.
- `frontend/trailer/cinema.trailer.ts`: every cinema shot on the live recorder; 2 s handles; hover off
  during takes; medium (0.85) to close (1.0) push on the focus system; Nova Seed ends the tactical action
  after the effect, not during the portrait.
- `frontend/trailer/playwright.trailer.config.ts`: `KIND=cinema` injects no viewport or device scale
  (step 4 changed: the window, not the config, sets the size).
- `docs/trailer/RULES.md`, `docs/trailer/NAGRYWANIE.md`.

Measurements (ffmpeg `mpdecimate` per half second, sidecar `stalls`):

- Recorder: a page clock drawn into the frames advanced 8003 ms over 8 s of clip under load; a canvas
  animating every frame kept 296/300 frames unique. Encoder backlog peaked at 0.6-1.1 s and is flushed
  before the stop.
- Push-in: 30/30 unique frames per half second; the main thread kept 58 fps during the move.
- Portrait 4.5-9.5 s: 30/30. Two hitches remain inside the game itself: the portrait's first second
  (3.5-4.5 s, ~14 fps; long tasks 89/97/56/240 ms as the scene mounts) and the board effect's first half
  second (~36 fps; 161/82 ms as the portrait unmounts and the effect mounts). Both need a frontend
  performance ticket; the edit can cut around them.

Findings that shaped the code: `zoomLevel` tweened per frame costs 93 ms a frame (8 fps camera);
Windows.Graphics.Capture sends nothing while the window is still, which stalled `q` for four minutes and
cut 1.8 s off the clip (fixed with a one-pixel heartbeat in the black corner); AMF flags its limited
output as full range (fixed with `setparams` + `h264_metadata`); a nameless seat printed "Player p1"
under the hero card.

QA: `npx tsc --noEmit -p tsconfig.node.json` clean; `npx eslint trailer` clean. Not run: vitest and the
app build (no `frontend/src` change). The other cinema shots compile on the new recorder but were not
recorded (ticket: user review of shot 20 first).

### Attempt 2 - every cinema shot (user: "cut around the hitches, record the rest")

All 17 clips recorded at 2560x1440 60 fps with sidecars: 04 galaxy, 05-10 faction portraits, 16
battle, 20 Nova Seed, 21-24 heroes, 25 Orchestra, 26 Stellar Converter, 27 council, 29 victory.
Fixes found on the contact sheets:

- Portraits arrived seconds late in real time (3-4 MB PNGs): `warmPortraits` loads all six before
  the takes; the pick screen gives the figure the full frame height (hidden list `display: none`,
  name bar hidden; names become title cards).
- Second take on one page: the title lock swallowed the new window title (`delete document.title`
  first); the long-task observer was added once per take (now once per page).
- Galaxy wide shot: `placeGalaxy` centres the whole galaxy with a resting translate the push-in eases
  out.
- Battle 16: unit tables, round log with Roll buttons, tech bar, Sound/Hide hidden (`BATTLE_CSS`).
- Council 27: ballot, prompt row, warnings and header buttons hidden (`COUNCIL_CSS`); a seat whose
  last planet cannot vote abstains.
- Orchestra 25: the "stray diagonal" is the scene's marionette strings and their slash (hairlines
  entering from off-frame); hidden for the trailer only (`ORCHESTRA_CSS`), the game keeps them.
- "Player p6" on the Obsidian reveal is gone with the seat names.
- Victory 29 failed once (ffmpeg killed at the stop); the retake passed.

### Anti-vacuity

No unit test: the module drives a real window and GPU. The checks are the recorder's own assertions
(2560x1440 layout, 60/1, frame size) and the measurements above, each of which failed before its fix
(full-range tag, 18.9 s clip, 8 fps camera, "Player p1").

### Closed 2026-12-23

Closed without further work (queue clean-up, user decision 2026-12-23). The trailer has been stopped since 2026-12-10 and
its footage shows the game screen from before T-0867. The code in `frontend/trailer/` and `docs/trailer/` stays. When the
user returns to the trailer, one new ticket starts from `docs/handoff/TRAILER.md`.
