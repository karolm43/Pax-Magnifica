# Recording the trailer's animation shots

One command renders every animation shot of `SCENARIUSZ.md` that the dev pages can play without a
game (T-0247) as a clean 1920×1080 30 fps mp4, ready to drop on the Resolve timeline.

## Requirements

- `ffmpeg` (and `ffprobe`) on `PATH`.
- Python + Node set up as in `AGENTS.md` (`uv sync --extra dev`, `cd frontend && npm install`).

The capture starts its **own** servers — backend `:8100` (`scripts/e2e_server.py`) and Vite
`:5273` — so a game on `:8000`/`:5173` and everything in `saves/` is left alone.

## Render everything

```powershell
cd frontend
npm run trailer:capture
```

Files land in `trailer-out/` at the repo root, named after the shot number:
`15-star-forge.mp4`, `16-war-sun.mp4`, `20-nova-seed.mp4`, … `26-stellar-converter.mp4`.
`trailer-out/` is git-ignored; the PNG frames live in `trailer-out/.frames/` only while a shot is
being encoded and are deleted afterwards.

## Render one shot

```powershell
cd frontend
$env:SHOT="20"; npm run trailer:capture
```

`SHOT` is the `#` column of `docs/trailer/SCENARIUSZ.md`, not the file order — shot 20 is Nova Seed.
Without `SHOT` every shot runs.

## How it works

For every frame the harness reloads the dev page with `&at=<ms>` — the page freezes its animation
at that millisecond and sets `data-frozen` when the frame is painted — screenshots the 1920×1080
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

## Add a shot

Edit `frontend/trailer/shots.ts` — one row (this is Mahact's Benediction):

```ts
{
  number: 21,                     // # of SCENARIUSZ.md, two digits in the file name
  slug: "benediction",            // file: 21-benediction.mp4
  path: "/dev/fx?fx=hero:mahacthero",  // dev page address without `at`/`clean`
  durationMs: 7200,               // the recipe's own length
  stage: "fx",                    // "fx" = /dev/fx, "unit" = /dev/units
},
```

For `/dev/fx` the harness checks `durationMs` against the page's own `data-duration` and fails if
they differ, so a changed recipe cannot silently truncate a clip; update the table then.

Shots that need a live game (01–14, 16 battle, 17–19, 27–31) are not covered here — they come with
the game-capture ticket.
