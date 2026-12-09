# Recording the trailer's shots

> Superseded 2026-12-09 by `docs/trailer/RULES.md`. Frame-stepped capture (`frameClock.ts`) and CDP
> screencast (`capture.ts`) are banned. Everything below the next section describes the retired
> pipelines and is kept only as reference for the fixtures and scene builders.

## Real-time capture (T-0264) - use this

```powershell
cd frontend
$env:KIND="cinema"; $env:SHOT="20"; npm run trailer:capture
```

- Chromium opens fullscreen on the 2560x1440 display for the take (about 45 s for shot 20); leave the
  mouse and keyboard alone meanwhile. The cursor is not recorded and hover is switched off.
- Output: `trailer-out/<NN>-<slug>-1440p60.mp4` (H.264, BT.709 limited range, 60 fps CFR), a sidecar
  `<NN>-<slug>-1440p60.json` with `marks` (moments in clip time, for the edit), `stalls` (the page's long
  tasks: where the picture may freeze) and `maxLagMs` (encoder backlog), and 12 stills in
  `trailer-out/.stills/`.
- Every clip has 2 s of handle before and after the action.

## Cinema shots (trailer v2, T-0251) — retired

The real game, frame-stepped on a virtual clock: 3840x2160 at 60 fps, every frame exact, no
dropped or repeated frames however slow the machine is. Nothing but the galaxy is in frame.

```powershell
cd frontend
$env:KIND="cinema"; $env:SHOT="20"; npm run trailer:capture                      # 1080p30 preview (~3 min)
$env:KIND="cinema"; $env:SHOT="20"; $env:SCALE="2"; $env:FPS="60"; npm run trailer:capture   # 4K60 master
```

- `frontend/trailer/live/frameClock.ts`: Playwright's `page.clock` drives `Date`,
  `performance.now`, timers and `requestAnimationFrame`; every CSS / Web Animation is paused and
  seeked to its virtual age before each screenshot. PNG frames go straight into ffmpeg.
- Cinema view: the harness sets `html[data-cinema]` on top of the clean view; every element marked
  `data-board-hud` (seat stat areas, laws and effects trays) is hidden (`styles/cleanView.css`).
- Output: `trailer-out/<NN>-<slug>-cinema-<height>p<fps>.mp4` plus stills in `trailer-out/.stills/`.
- Camera framing (push-ins, crops, pans) is done in DaVinci Resolve on the 4K master.

The sections below describe the T-0247/T-0250 captures, kept for reference; their clips are not
used in the trailer.

Two kinds of shot, one command each. Both write clean 1920×1080 30 fps mp4 files into
`trailer-out/` at the repo root, named after the shot number (`20-nova-seed.mp4`), ready to drop on
the Resolve timeline.

- **Animation shots** (`kind: "fx" | "unit"`): a dev page freezes an effect frame by frame and the
  harness screenshots it (T-0247).
- **Live shots** (`kind: "live"`): the real game, recorded in real time through CDP
  `Page.startScreencast` (T-0250).

## Requirements

- `ffmpeg` (and `ffprobe`) on `PATH`.
- Python + Node set up as in `AGENTS.md` (`uv sync --extra dev`, `cd frontend && npm install`).
- A **headed** Chromium is launched by Playwright for the live shots: the headless software
  renderer draws the map at ~13 fps, under the 30 fps the trailer needs. The window may be covered
  by other work - only the page is recorded, never the desktop.

The capture starts its **own** servers - backend `:8100` (`scripts/e2e_server.py`) and Vite
`:5273` - so a game on `:8000`/`:5173` and everything in `saves/` is left alone.

## Render the animation shots

```powershell
cd frontend
npm run trailer:capture
```

Files land in `trailer-out/` at the repo root, named after the shot number:
`15-star-forge.mp4`, `21-benediction.mp4`, … `26-stellar-converter.mp4`.
`trailer-out/` is git-ignored; the PNG frames live in `trailer-out/.frames/` only while a shot is
being encoded and are deleted afterwards.

## Render the live game shots

```powershell
cd frontend
$env:KIND="live"; npm run trailer:capture
```

One shot:

```powershell
cd frontend
$env:KIND="live"; $env:SHOT="20"; npm run trailer:capture
```

`SHOT` is the `#` column of `docs/trailer/SCENARIUSZ.md`, not the file order - shot 20 is Nova
Seed. Without `SHOT` every live shot runs.

### What a live shot does

1. Builds its own game through the real routes: `/game/new` (the trailer's six factions), then
   `/setup/skip`, then a God-Mode presentation patch (fleet, unlocked hero, phase, active player).
   The hero is **used** through the normal routes (`/tactical/activate`, `/tactical/move`,
   `/offers/accept`), so the real Activity entry fires the real key moment.
2. Opens the game at 1920×1080, dismisses the tutorial, switches the game's clean view on with **H**
   (the header and every `[data-chrome]` panel disappear; the board fills the window) and pans the
   map's own scroller to the system the shot is about.
3. Starts recording the **page only**: CDP `Page.startScreencast` (JPEG quality 100, every frame).
   No screen grab, so the cursor, other windows and browser chrome can never reach the clip.
4. Plays the action, stops after the effect, re-samples the frames to a constant 30 fps and encodes
   them with `libx264 -crf 14 -preset veryfast`.
5. Writes `<NN>-<slug>.mp4`, a `<NN>-<slug>.json` sidecar and six review stills under
   `trailer-out/.stills/<NN>-<slug>/`.

The sidecar and the console line report the **source fps** (how fast the renderer really produced
frames) and the number of **duplicated frames** in the 30 fps clip. A static portrait may reuse a
frame; a jumping number means the scene was too heavy and the shot needs another look.

### Clean view: panels or not

- Map/hero shots (04, 20–26, 29): give the scene `cleanView: true` (`trailer/fixtures/` +
  `live.trailer.ts`). The harness presses H and pins the same rules (`styles/cleanView.css`) for
  the take, because the game leaves clean view by itself when a decision window arrives.
- Interface shots (34 tech tree, 35 production, 27 council, player panels): do **not** use the
  clean view - the panels are the shot.

### Add a live shot

1. A fixture in `frontend/trailer/fixtures/` that builds the game and the situation.
2. A scene builder in `frontend/trailer/live.trailer.ts` (`shot.scene` switches to it) that plays
   the action and marks the instant the clip starts at.
3. A row in `frontend/trailer/shots.ts` with `kind: "live"`, `scene` and `durationMs` (the trimmed
   clip length).

## Render one animation shot

```powershell
cd frontend
$env:SHOT="21"; npm run trailer:capture
```

## How the animation shots work

For every frame the harness reloads the dev page with `&at=<ms>` - the page freezes its animation
at that millisecond and sets `data-frozen` when the frame is painted - screenshots the 1920×1080
window as PNG, then encodes the sequence with ffmpeg:

```
-framerate 30 -c:v libx264 -crf 12 -preset slow -pix_fmt yuv420p
```

`&clean=1` is added to every address: it hides the dev UI (menus, switches, captions) and gives the
stage the whole 1920×1080 window, so no chrome reaches the video. The clip is exactly as long as
the effect: `frames = round(durationMs × 30 / 1000)`.

Each reload runs with a seeded `Math.random` (mulberry32, one seed per shot) installed before the
page loads: the effects randomise parts of themselves on mount (which ship a volley aims at), and
without the seed every frame would come from a different random run and flicker.

A row in `shots.ts` may carry `skip: "<reason>"`: a known defect in the effect itself. A full run
leaves such a shot out and logs why; `SHOT=<number>` still films it, for inspection.

A reload per frame is slow (a 9 s shot is ~270 loads) but deterministic: the same tree gives the
same frames.

## Add an animation shot

Edit `frontend/trailer/shots.ts` - one row (this is Mahact's Benediction):

```ts
{
  number: 21,                     // # of SCENARIUSZ.md, two digits in the file name
  slug: "benediction",            // file: 21-benediction.mp4
  kind: "fx",                     // "fx" = /dev/fx, "unit" = /dev/units
  path: "/dev/fx?fx=hero:mahacthero",  // dev page address without `at`/`clean`
  durationMs: 7200,               // the recipe's own length
},
```

For `/dev/fx` the harness checks `durationMs` against the page's own `data-duration` and fails if
they differ, so a changed recipe cannot silently truncate a clip; update the table then.
