---
id: T-0247
title: Trailer capture harness and the animation shots (heroes, Star Forge, War Sun, Stellar Converter)
status: done
owner: builder
scope: frontend
created: 2026-12-08
---

## Goal

The user is cutting a trailer for the group in DaVinci Resolve (`docs/trailer/SCENARIUSZ.md`). One command
renders every animation shot of the trailer as a clean, artifact-free 1920x1080 30 fps video file, numbered
like the shot list, ready to drop on the Resolve timeline. No game has to be running by hand; nothing in
`saves/` or on ports 8000/5173 is touched. Re-running it gives the same frames.

## Context

- Shot list and order: `docs/trailer/SCENARIUSZ.md` (column `#`). This ticket covers only the shots the dev
  animation pages can play without a game:
  - 15 Star Forge — `signature:abilities:star_forge`
  - 16 (insert) Prototype War Sun firing — `frontend/src/pages/DevUnitHardwarePage.tsx` (war sun shot)
  - 20 Muaat Nova Seed — `hero:muaathero`
  - 21 Mahact Benediction — `hero:mahacthero`
  - 22 Creuss Singularity Reactor — `hero:ghosthero`
  - 23 Letnev Void Transference — `hero:letnevhero`
  - 24 L1Z1X Dark Space Navigation — `hero:l1z1xhero`
  - 25 Firmament The Blade's Orchestra — `moment:orchestra`, both `&scene=1` (portrait scene) and the board effect
  - 26 Stellar Converter — the `relic` entry in `frontend/src/pages/DevFxPage.catalog.ts`
  Confirm every exact `?fx=` id in `DevFxPage.catalog.ts`; the list above names the intent.
- `frontend/src/pages/DevFxPage.tsx` header: `/dev/fx?fx=<id>&at=<ms>` freezes the animation at `at` ms and
  sets `data-frozen` on the stage when ready; `&camera=board` shows the whole excerpt. `/dev` is dev-server only.
- Existing Playwright setup: `frontend/playwright.config.ts`, `frontend/e2e/fixtures.ts` (own backend :8100 and
  frontend :5273). Reuse its server startup; do not add trailer specs to the normal `npm run e2e` run.
- ffmpeg 9 is installed and on PATH.
- Quality requirement: Playwright's built-in `recordVideo` is too lossy for dark space gradients — do not use it.
  Render frame by frame instead: for each shot step `at` from 0 to the recipe duration at 1000/30 ms, wait for
  `data-frozen`, screenshot the stage at 1920x1080 (PNG), then encode with ffmpeg
  (`-framerate 30 -c:v libx264 -crf 12 -preset slow -pix_fmt yuv420p`). If changing `at` needs a reload per
  frame, that is acceptable (slow but deterministic). If a frozen frame cannot reproduce part of an effect
  (e.g. WAAPI/canvas not driven by `at`), stop and write it into `## Result` with the shot number.
- Hide dev chrome (menus, switches, labels) in the captured frames — via a query flag the page already has, or a
  new `&clean=1` flag on `DevFxPage` that only hides the dev UI. No change to production components.
- Output: `trailer-out/<NN>-<slug>.mp4` at the repo root (plus the PNG frames in a temp dir that is deleted after
  encoding). Add `trailer-out/` to `.gitignore`.
- No game rules are involved (presentation capture only); the rulings step is skipped.

## Steps

1. `+frontend/trailer/playwright.trailer.config.ts` — separate config (viewport 1920x1080, deviceScaleFactor 1,
   one worker, long timeout), same web servers as `playwright.config.ts`.
2. `+frontend/trailer/shots.ts` — the shot table above (number, slug, url, duration ms, camera), one place to edit.
3. `+frontend/trailer/capture.trailer.ts` — the frame-stepping capture + ffmpeg encode per shot; a `SHOT=21`
   env var renders one shot only.
4. `frontend/package.json` — script `"trailer:capture": "playwright test -c trailer/playwright.trailer.config.ts"`.
5. `frontend/src/pages/DevFxPage.tsx` (and `DevUnitHardwarePage.tsx` if needed) — `&clean=1` hides dev chrome;
   test in `DevFxPage.test.tsx`.
6. `.gitignore` — `trailer-out/`.
7. `+docs/trailer/NAGRYWANIE.md` — short English how-to: the command, one shot, where files land, how to add a shot.

## Done when

- `npm run trailer:capture` produces one mp4 per shot listed above in `trailer-out/`, 1920x1080, 30 fps,
  no dev UI visible, length = recipe duration.
- `SHOT=20 npm run trailer:capture` renders only Nova Seed.
- `npm run e2e` does not pick up the trailer spec.
- Test: `DevFxPage.test.tsx` covers `&clean=1` hiding the dev controls.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/pages trailer
npx vitest --run src/pages
$env:SHOT="20"; npm run trailer:capture
```

Report the duration and size of `trailer-out/20-*.mp4` (`ffprobe`) and attach 3 PNG stills (start, middle,
end) of shot 20 in the scratch dir for the orchestrator to look at.

## Out of scope

- Shots that need a live game (01–14, 16 battle, 17–19, 27–31) — next ticket.
- Any change to animation recipes, timing or production components.
- Music, editing, Resolve project files.

## Result

### Changed files

- `frontend/trailer/playwright.trailer.config.ts` (new) — own Playwright config: testDir `.`, testMatch
  `capture.trailer.ts`, one worker, no timeout (a 9 s shot is ~270 reloads), viewport 1920×1080,
  deviceScaleFactor 1; the same two isolated servers as `playwright.config.ts` (backend `:8100`,
  Vite `:5273`), with `cwd` pinned from `import.meta.url` because the config lives one level deeper.
  Artifacts go to `frontend/test-results/trailer/`, so `npm run e2e` (testDir `e2e`, `*.e2e.ts`) never
  sees the trailer spec.
- `frontend/trailer/shots.ts` (new) — the one shot table: `number`, `slug`, `path` (dev page address),
  `durationMs` (the recipe's own length), `stage` (`fx` / `unit` for the ready signal) and an optional
  `skip` reason for an effect with a known defect. Shots 15, 16 (insert), 20–24, 25 (board + `&scene=1`),
  26 (`relic:stellarconverter`). Helpers `shotFileName`, `shotUrl` (adds `clean=1&at=<ms>`),
  `frameCount`, `frameMs`.
- `frontend/trailer/capture.trailer.ts` (new) — one Playwright test per shot (`SHOT=20` filters):
  navigate at `at = round(i·1000/30)`, wait for the page's `data-frozen` (the time on `/dev/fx`, a flag
  on `/dev/units`), check `data-duration` against the table, wait for `document.fonts.ready`,
  `page.screenshot` as PNG (`animations: "allow"`, never disabled), then ffmpeg
  `-framerate 30 -c:v libx264 -crf 12 -preset slow -pix_fmt yuv420p -movflags +faststart` into
  `trailer-out/<NN>-<slug>.mp4`; the frame dir under `trailer-out/.frames/` is deleted after encoding.
  Before the first navigation it installs a **seeded `Math.random`** (mulberry32, one seed per shot)
  in every document — attempt 2, see below. A frame that misses `data-frozen` within 60 s is reloaded
  once (the portrait scene needed it).
- `frontend/src/pages/DevFxPage.tsx` / `.module.css` — `&clean=1`: no back link, list, header,
  controls or scrub; the stage takes `CLEAN_STAGE` 1920×1080 (16:9, the video frame) instead of
  960×600, so the browser paints the board at video resolution. `cameraFor`, `MapStage` and
  `BattleStage` take the stage box; at 960×600 the battle scale/offset are bit-identical to before.
  The stage also exposes `data-duration={ms}` for the harness' duration guard.
- `frontend/src/pages/DevFxPage.test.tsx` — new test `&clean=1` hides the dev UI and sets the stage
  to 1920×1080 while the effect still plays.
- `frontend/src/pages/DevUnitHardwarePage.tsx` — `&clean=1` drops the back/Replay bar and hides the
  battle window's HUD on the dev page (fleet heads, HP meters + HP pips, unit tables, unit name tags;
  `data-caption` on the eleven battle-row captions, one page-level rule). Needed by the shot 16
  insert; production components untouched. Attempt 2, see below.
- `frontend/package.json` — `"trailer:capture": "playwright test -c trailer/playwright.trailer.config.ts"`.
- `frontend/tsconfig.node.json` — `trailer` added to `include`, so typed ESLint and `tsc` see the new
  files (immediate neighbour, not in `## Steps`).
- `.gitignore` — `trailer-out/`.
- `docs/trailer/NAGRYWANIE.md` (new) — English how-to: command, one shot, where files land, how the
  frames are made, how to add a shot, the seeded random and the flagged shot 23.
- `docs/tickets/T-0247-trailer-capture-fx-shots.md` — this Result.

### Attempt 2 — random flicker

Defect the orchestrator saw on `16-war-sun.mp4` frames 30–53 (attempt 1): the impact flashes jumped
between the top dreadnought, the war sun and the bottom dreadnought from one frame to the next.

Cause: `BattleVolley.tsx:1051` and `:1089` pick the victim of every shot with
`targets[Math.floor(Math.random() * targets.length)]` (plus `Math.random` jitter at `:1012`,
`:1053-1055`, `:1092-1095`, `:1152`). A reload per frame re-rolled those numbers on every mount, so
each frame came from a different random run. No `crypto.getRandomValues` anywhere in `src/`, and the
map effects (`game-shell/components/KeyMoments`) use no `Math.random` at all; the battle page's own
`performance.now()`/`Date.now()` are only used for mount keys and animation anchors, which the freeze
already moves to `at`, so only `Math.random` needed pinning.

Fix (harness only): `capture.trailer.ts` installs a mulberry32 PRNG as `Math.random` via
`page.addInitScript` before the first navigation of a shot, seeded per shot (`shotSeed`, FNV-1a of
number + slug). Every reload of the same shot replays the same sequence, so frame `at=1000` is the same
in every render.

Verification (shot 16, re-rendered): a 4×6 contact sheet of frames 30–53 shows one projectile leaving
the war sun, one hit flashing on the same target (the top dreadnought) and the plume fading — the
target no longer changes between frames. Still: `…\shot16-frames30-53.png`.

### Shot 16 — dev HUD hidden

The first clean frame still showed the battle window's HUD from the dev page: both fleet heads
("ATTACKER", the raw ids `muaat`/`letnev`, unit/dice counts), the HP bars, the unit tables and the
ship name tags. Under `&clean=1` `DevUnitHardwarePage.tsx` now renders one page-level `<style>`
(scoped by `[data-clean] [data-kind]`) that hides `header`, `[role="meter"]`, `[aria-label$="hit
points"]` (the HP pips), `table` and `[class*="unitTag"]`. Production components untouched.

A first attempt used `[title]` for the name tag — every ship element carries a `title` too
(`BattleFleet.tsx:714`), so it hid all ships; the rule now matches the tag class only. Re-rendered
frame: ships, the planet and the war sun's salvo only (`…\shot16-clean.png`).

Duration stays **3 s**: the page cannot fire the Prototype War Sun twice in one mount. `HEAVY_SHIPS.pws`
is `count: 1` and `salvoBolts` (`DevUnitHardwarePage.tsx:404`) emits one bolt per ship, so
`?view=heavy&unit=pws` and `?view=all145` both give exactly one war-sun salvo; there is no second shot
to extend into 8 s.

### Shot 23 — game bug

The large dark rectangles over the map in Void Transference were **not** a capture artefact and **not**
sprite-atlas bleed. They were the **missing-asset placeholder**, blackened and blown up:

1. `frontend/src/domains/map/components/layers/HeroBoardFxLayer.tsx:383` — the five board-wide drifting
   shadows are `<Unit unitType={unit} colorAlias={run.color} scaleSprite />`. `run.color` is the player's
   colour **name** (`"blue"` on the dev page, `DevFxPage.board.ts:24`; in the game `KeyMomentStage.tsx:980`
   passes `owner?.color`), not a sprite alias.
2. `frontend/src/shared/ui/Unit.tsx:65` — `getUnitSprite("blue", "dn")` looks the alias up in
   `COLORED_SPRITE_COLORS` (`unitSprites.ts:7-107`, which holds `blu`, not `blue`) → `undefined`.
3. `frontend/src/shared/ui/Unit.tsx:124-131` — falls back to `BaseUnitImage`, which requests
   `/units/blue_dn.png` (`BaseUnitImage.tsx:15`).
4. `frontend/src/shared/assets/resolveAsset.ts:70-82` — that path is not in the asset manifest (only
   `units/blu_dn.png` exists), so `assetUrl` returns `PLACEHOLDER_URL = "/placeholder.svg"`
   (`frontend/public/placeholder.svg`: an opaque 64×64 `#1b1d23` rect with a dashed border).
5. `frontend/src/domains/map/components/layers/HeroBoardFxLayer.module.css:81-100` — `.shadow` has
   `filter: brightness(0) blur(0.4px)` (line 88), `rotate: 125deg` (91), `scale: 6` / `4.2` (93/99) and
   the `shadowDrift` animation (94-95, keyframes 343-349, `--fx-ms × 1.05` = 5460 ms). The placeholder's
   opaque square becomes solid black, 6× (≈384 px, 556 px as rotated AABB) or 4.2× (≈269 px), sweeping
   left → right over the map at ~50–55 % opacity — the straight-edged dark shapes.

What it is meant to be (RULES.md 64.4 letnevhero): huge black silhouettes of the Baron's armada drifting
over the board; `HookWatch` doc at `HeroBoardFxLayer.module.css:74`. The intended rendering is the ship
sprite in black; the `legionShadow` ranks (`legionSpots.ts`, `HeroFxMarks.tsx:325-343`) do it right —
`Piece` calls `getColorAlias(owner.color)` (`SignatureMarks.tsx:99`) — which is why the small black ship
shapes in the systems look correct and only the big drifting ones are rectangles.
A fix is to pass `getColorAlias(run.color)` at `HeroBoardFxLayer.tsx:383` (and ideally not let a
placeholder go through `brightness(0)`). **Done by the orchestrator** in production after this report:
`HeroBoardFxLayer` now renders the drifting shadows through an exported `BoardShadows` that resolves
the alias (test in `redrawnHeroMarks.test.tsx`). This ticket did not touch those files.

Evidence before the fix (e2e stack, seeded, `&clean=1&at=3500` as asked, plus `at=2000` where a
rectangle is over the map):
- `…\shot23-baseline.png` — the dark band over the left half of the board at 2.0 s.
- `…\shot23-outline.png` — lime `outline` on `[class*="shadow"]` (also blackened by the element's own
  `brightness(0)`, so only the layer edge shows; inconclusive by design).
- `…\shot23-nobg.png` — `[class*="shadow"] .unit-sprite { background-image: none }`: **byte-identical**
  to the outline PNG (same SHA-256) — nothing changed, because there is no `.unit-sprite` in this
  effect at all. The DOM inside each `.shadow` was
  `<div style="position: relative"><img alt="letnev dn" src="/placeholder.svg"></div>` (natural 64×64,
  box 556×556 at scale 6) — no atlas, so the atlas-bleed hypothesis was **no**. No 4xx responses either.

**After the fix** the `skip` flag is gone from `shots.ts` and `SHOT=23` was re-rendered:
`23-void-transference.mp4` (156 frames, 5.2 s). A 5×12 contact sheet of frames 60–119
(`…\shot23-frames60-119.png`) shows no straight-edged rectangle; the board-wide shadows now read as
large ship silhouettes drifting left → right (soft black hulls at ~50 % over the dimmed board), and the
small `legionShadow` ranks in the systems are unchanged. 4 stills: `…\shot23-f60.png`, `…\shot23-f90.png`,
`…\shot23-f112.png`, `…\shot23-f120.png`.

### Full render — every clip

`npm run trailer:capture` (all shots, one worker). All ten clips are **1920×1080, `yuv420p`, 30/1 fps**
and exactly their recipe's length (`ffprobe`, `trailer-out/`):

| clip | frames | duration | size |
|---|---|---|---|
| `15-star-forge.mp4` | 84 | 2.800 s | 3 477 940 B |
| `16-war-sun.mp4` | 90 | 3.000 s | 1 092 810 B |
| `20-nova-seed.mp4` | 270 | 9.000 s | 8 149 225 B |
| `21-benediction.mp4` | 216 | 7.200 s | 4 245 461 B |
| `22-singularity.mp4` | 228 | 7.600 s | 6 992 283 B |
| `23-void-transference.mp4` | 156 | 5.200 s | 1 964 895 B |
| `24-dark-space.mp4` | 138 | 4.600 s | 2 717 262 B |
| `25-orchestra.mp4` | 240 | 8.000 s | 4 209 579 B |
| `25-orchestra-scene.mp4` | 180 | 6.000 s | 5 738 373 B |
| `26-stellar-converter.mp4` | 246 | 8.200 s | 4 786 354 B |

The portrait-scene shot (`25-orchestra-scene`) occasionally misses `data-frozen` on one reload (5 of
its 180 frames, ~30 s each); the harness now waits 60 s and **reloads that frame once** before failing,
so every frame renders (run time 8.7 min for that clip alone).

### QA (inside `frontend/`)

- `npx tsc --noEmit -p tsconfig.app.json` → **exit 0** (`TypeScript: No errors found`).
- `npx tsc --noEmit -p tsconfig.node.json` → **exit 0** (checks `trailer/`, not in the ticket QA).
- `npx eslint src/pages/DevFxPage.tsx src/pages/DevFxPage.test.tsx src/pages/DevUnitHardwarePage.tsx trailer`
  → **exit 0** (`ESLint: No issues found`; `node_modules/.bin/eslint.cmd trailer` also 0 — bare
  `npx eslint trailer` trips the shell wrapper, as `T-0163` already noted).
- `npx vitest --run src/pages` → **70 tests / 7 files passed**.
- `$env:SHOT="20"; npm run trailer:capture` → **1 passed**, 270 frames; the clip is 1920×1080, 30 fps,
  9.000 s, 8 149 225 B.
- `$env:SHOT="16"; npm run trailer:capture` → **1 passed**, 90 frames, 3.000 s; ships + planet only.
- `$env:SHOT="23"; npm run trailer:capture` (after the production fix) → **1 passed**, 156 frames,
  5.200 s; contact sheet of frames 60–119 shows no rectangle, only ship silhouettes.
- `$env:SHOT="25"` / `SHOT="26"` → **2 passed (12.7 min)** / **1 passed (4.1 min)** (the two clips the
  first full run did not produce).
- `npx playwright test --list` (normal config) → no `trailer` test listed, so `npm run e2e` is unaffected.

### Anti-vacuity

Test `keeps the dev UI off screen and the stage at 1920x1080 with ?clean=1 (T-0247)`.

- Production change temporarily disabled (`const clean = false && params.get("clean") === "1";`),
  `npx vitest --run src/pages/DevFxPage.test.tsx -t "clean=1"`:
  `FAIL src/pages/DevFxPage.test.tsx:122:70 ... assertion at line 122` (`expect(screen.queryByRole("navigation", { name: "Animations" })).toBeNull()` — the dev list was still rendered), 1 failed.
- Change restored, same command: **1 passed**.

### 3 stills of shot 20 (start / middle / end)

- `C:\Users\Karol\AppData\Local\Temp\opencode\t0247\shot20-start.png` (0 s — board at rest)
- `C:\Users\Karol\AppData\Local\Temp\opencode\t0247\shot20-middle.png` (4.5 s — the expanding supernova shell)
- `C:\Users\Karol\AppData\Local\Temp\opencode\t0247\shot20-end.png` (8.9 s — the remnant nebula)
- (also `shot16-fire.png` from shot 16, same folder)

### Open questions / notes

- The map shots show the whole excerpt at 16:9, so the cross-shaped board leaves black side margins;
  the page's own camera (70 px margin, `focus` of the entry) decides the framing. A tighter camera
  would be a change to the page's presentation, not to the capture harness — deliberately not done.
- A reload per frame is slow (~1.4–1.9 s per frame in the dev server; shot 20 alone 9 min). The
  ticket allows it; a live `history.replaceState` scrub would be ~20× faster but was not risked.
- `/dev/units` still shows the production battle-window UI (fleet heads, unit tables) in shot 16 —
  that is the game's own overlay, not dev chrome; only the dev captions and back/Replay bar are hidden.
- KV: nothing in `saves/`, `:8000` or `:5173` is touched; the capture starts its own `:8100`/`:5273`.

