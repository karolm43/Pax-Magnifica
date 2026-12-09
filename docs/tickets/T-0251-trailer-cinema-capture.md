---
id: T-0251
title: Trailer v2 — frame-stepped cinema capture (4K 60 fps) and the cinema view
status: done
owner: orchestrator
scope: frontend
created: 2026-12-08
---

## Goal

Every live trailer shot is recorded from the real game on the full map, at 3840x2160 and 60 fps,
with no dropped or repeated frames whatever the machine's speed, and with nothing in frame but the
galaxy and the effect: no seat stat areas, score tracks, VP, laws or effects trays. Camera moves are
then framed in DaVinci Resolve on the 4K master.

## Context

- User decision 2026-12-08: every T-0247/T-0250 clip is rejected as amateur (dev-page clips are a toy
  7-hex map on black; the live shot 20 is small, HUD-cluttered and recorded in real time at 42 fps with
  14 % repeated frames). Nova Seed stays the face of the trailer. DeepSeek workers do not take trailer
  work; this block is done on Opus.
- New script: `docs/trailer/SCENARIUSZ.md` v2 (~2:25, the Firmament/Obsidian betrayal as the spine,
  heroes and the battle; feature-list shots dropped; dev pages out of the trailer).
- Free DaVinci Resolve edits UHD 3840x2160 at 60 fps.
- Existing harness: T-0250 (`frontend/trailer/live/capture.ts`, `fixtures/muaat-nova.ts`).

## Steps

1. `+frontend/trailer/live/frameClock.ts` — the page runs on Playwright's `page.clock` (Date,
   performance.now, timers, rAF); CSS/Web Animations are paused and seeked to their virtual age before
   every frame; one PNG screenshot per frame piped into ffmpeg at a fixed rate.
2. `+frontend/trailer/cinema.trailer.ts` — shot 20 (Nova Seed) on the frame clock; `SCALE`/`FPS` env.
3. `frontend/trailer/playwright.trailer.config.ts` — `KIND=cinema` selects the cinema spec.
4. `frontend/src/styles/cleanView.css`, `PlayerStatsArea.tsx`, `BoardEffectsZone.tsx` — board HUD is
   marked `data-board-hud`; `html[data-cinema]` (set only by the trailer harness) hides it.
5. `frontend/trailer/live/capture.ts` — `installCaptureCss(page, true)` also sets `data-cinema`.
6. Next shots (21–26, 16, 27, 29, …) as cinema scenes, one fixture each, after the user reviews 20.

## Done when

- `KIND=cinema SHOT=20 SCALE=2 FPS=60` writes `trailer-out/20-nova-seed-cinema-2160p60.mp4`,
  3840x2160, 60/1, frame count = recorded frames; motion frames during the board effect are all unique.
- No seat stat area, laws or effects tray in frame.
- Test: `BoardEffectsZone.test.tsx` "the tray is board HUD, hidden by the trailer's cinema view".

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx tsc --noEmit -p tsconfig.node.json
npx eslint trailer src/domains/map/components src/domains/effects
npx vitest --run src/domains/effects src/domains/map
```

Then `$env:KIND="cinema"; $env:SHOT="20"; npm run trailer:capture` and a contact sheet of the clip.

## Out of scope

- The final edit, transitions and grading (Resolve, user decision 2026-12-08: "I edit it myself,
  make me the DaVinci file").
- Changing the effects themselves; defects found while recording are reported with a still.

## Result

In progress (session 2026-12-08). Built so far:

- `frontend/trailer/live/frameClock.ts` — virtual clock + animation seek + PNG→ffmpeg pipe. Measured:
  shot 20 at 1080p30 = 496 frames, ~0.33 s/frame (~3.5 min); 4K60 = 990 frames, 1.87 s/frame
  (34 min). Motion frames during the board effect all unique (mpdecimate).
- `frontend/trailer/cinema.trailer.ts` — shots 04 (galaxy), 20 (Nova Seed), 21–24 (heroes);
  `KIND=cinema`, `SHOT`, `SCALE`, `FPS`.
- `frontend/trailer/fixtures/table.ts` (six-seat presentation table) and `fixtures/heroes.ts`
  (Benediction `{source,destination}`, Singularity Reactor `{first,second}`, Void Transference `{}`,
  Dark Space Navigation `{moves}` read from `/faction-component/leader/l1z1xhero/form`).
- Cinema view: `data-board-hud` on seat stat areas and laws/effects trays, hidden under
  `html[data-cinema]`; capture CSS also hides the tour offer, every `role="dialog"` (tutorial guide
  cards) and, in hero shots, the battle window (`visibility`, not `display` — the key moment waits
  for the window's entry animation to end).
- `frontend/trailer/timeline.mjs` (cut + English lore captions, user decision 2026-12-08),
  `captions.mjs` (captions as ProRes 4444 alpha overlays: Handel Gothic titles, Ambroise Firmin
  narration), `davinci.mjs` → `trailer-out/davinci/PAX-trailer.fcpxml` (1080p60, V1 shots or
  cards, V2 captions, A1 cut "Victory"), `napisy.srt`, `ANIMATIK.mp4`. Import into an empty
  Resolve project set to 1920x1080 / 60 fps first.

Recorded: 04 (4K60, running), 20 (4K60), 21–24 (1080p60, running). Still cards: L1, L2 (user logos),
05–10 (faction portraits), 06/25 (Firmament → Obsidian), 14, 15, 17, 18, 27, 16 (big battle), 26,
29, 30, 33, 31.

QA: `tsc -p tsconfig.app.json`, `tsc -p tsconfig.node.json`, `eslint trailer src/domains/map/components
src/domains/effects`, `vitest src/domains/effects src/domains/map` (231 passed) — green.

### Closed as superseded (2026-12-09)

User decision: `docs/trailer/RULES.md` replaces this ticket's approach. Frame-stepped capture, CDP
screencast, `zoompan` camera moves, bottom-third captions and the ~2:25 cut are all out. What carries over:
the cinema view (`data-board-hud`, `html[data-cinema]`), the fixtures (`table.ts`, `heroes.ts`,
`muaat-nova.ts`) and the scene builders in `cinema.trailer.ts`. Follow-ups: T-0264 (real-time GPU capture),
T-0265 (script v3).
