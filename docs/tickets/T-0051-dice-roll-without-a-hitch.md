---
id: T-0051
title: A roll of many dice does not freeze the battle for a moment
status: done
owner: builder
scope: frontend
created: 2026-12-04
---

## Goal

In a very large battle (about 50 ships) the dice fly in and settle smoothly. Today the page stops once for about
0.5-0.8 s during the roll. The dice look exactly as they do now.

## Context

- User, 2026-12-04: "let DeepSeek fix that hitch".
- Measured in T-0041, 25 v 25 ships: dice phase mean 26 ms, worst frame 430-730 ms, long tasks up to 0.8 s, the same in the old
  code. The CPU profile of the dice window is led by `DicePainter.finish` (410-464 ms).
- `frontend/src/domains/battle/dicePainter.ts`: `pattern()` makes a texture per side, face and finish the first time it is drawn, so
  in the middle of the throw. `finish()` (`bright` and `miss`) reads the pixels back with `getImageData`, probably a wait for
  the GPU each time, and loops over them. The textures live in the instance, and `DicePool.tsx:73` and `DiceTray.tsx:91` make
  instances, so later rolls may pay again.
- Why a canvas at all: `docs/tickets/T-0032-smooth-large-battles.md`. Do not go back to DOM faces.
- Dice rules of the interface: `AGENTS.md` "Frontend conventions" (physical d10, the engine computes the result).

## Steps

1. Measure the old state first: 25 v 25 ships, own servers, at least 3 runs: longest task, worst frame, number and time of
   `finish` calls, for the first and for the second roll of the battle. Name any other work above 50 ms in the dice phase.
2. Remove the cause, the smallest change that works. Ideas, in this order: make the two finishes without a read-back (compositing
   on the 2D canvas, or the colours computed before drawing); keep the finished textures between rolls (key: colours, font,
   texel size; a limit, so that the cache does not grow); make what is still needed in small portions before the throw.
3. The look stays: compare every face, both sides, the three finishes, before and after, pixel by pixel. Mean difference at most
   2 of 255 per channel, no visible difference in the picture.
4. The textures must still be made again when the font has arrived (`whenFontReady`), and for another size, dpr or colour.
5. Tests in `dicePainter.test.ts` for what can be tested without a canvas (colour maths, cache key, limit).
6. Measure again in the same way, old and new interleaved.

## Done when

- No task longer than 100 ms in the dice phase of a 25 v 25 battle comes from the dice painter, in the first roll too; the worst frame
  of the phase is at most half of the old one. If another cause is left, it is named with numbers.
- Idle and shots are not slower than before (within 10 %).
- The comparison picture of the faces shows no difference.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/battle
npx vitest --run src/domains/battle src/styles
```

## Out of scope

- Flight of the ships (`flightDirector.ts`, `patrols.ts`, `manoeuvres.ts`, `flightMath.ts`), timings and paths of the dice, sounds, backend code.

## Review (2026-12-04): to fix before this ticket closes

The scope is now only the dice painter; the stop that is left in the battle window went to T-0052. No new measurements here.

1. **Wrong font can stay for the whole session.** `whenFontReady`: when the painter is unmounted before `fonts.load()` resolves, `forgetTextures()` never
   runs, and the numbers painted with the fallback font stay in the shared cache under the same key. The shared cache must be emptied (or the
   textures not kept) whether or not that painter still exists; only the repaint depends on it.
2. Test for point 1, and a test that a second painter reuses a kept texture. Deleting `forgetTextures()` from `whenFontReady` must turn a test red.
3. Comments that are not true: "Eight whole sets" (120 / 60 = two) and "a set in use is never the one pushed out" (only `get` marks it). State the memory for
   the largest die at dpr 3 here too (about 25-30 MB by the reviewer's estimate, check it); lower the limit if one set of both sides is enough.
4. Correct the stale line numbers in `### Change`.

## Progress

- Harness first, before touching the painter: own backend on :8151 (`scripts/e2e_server.py`, temp saves) and own Vite on :5324; a page that mounts the real `DiceStageHost` (`frontend/test-results/T-0051/measure.html|.js`) and throws real 25 v 25 rolls through `useDiceStage` -> real `DiceTray` -> real `DicePainter`. The HEAD painter is served into the same page through `page.route` (`build-old.mjs`, esbuild of `dicePainter.old.ts` = `git show HEAD:...`).
- Measured with GPU raster on (headless Chromium needs `--enable-gpu --use-angle=d3d11`; without it `getImageData` reads from software memory and the stall disappears). Renderer: ANGLE (AMD Radeon RX 6750 XT, D3D11).
- Cause found and confirmed by numbers (see Result): the `finish` read-back, and a fresh set of textures per throw.
- Change made: `willReadFrequently` on the texture surfaces + a shared, bounded texture cache keyed by side/number/finish/texel/font/colour.
- Checked: 60 textures old vs new, byte for byte, identical; a second throw makes no textures at all.
- Open for the orchestrator: the worst frame of a **cold page** stays 100-133 ms, but it is not painter work (see Result, "another cause").

## Result

### Cause

- `finish()` read every new texture back with `getImageData` (`dicePainter.ts:368` at HEAD) on a GPU-backed
  canvas. On a real GPU one such call stalls the renderer thread: the first `finish` of a page cost
  **107-290 ms**, and the 40 textures of the first frames of a 50-die throw cost **234-273 ms** in total
  (183-200 ms frame). T-0041 saw 410-464 ms because the full battle overlay draws more before it.
- The textures were made lazily *inside* the throw, and the caches lived in the painter instance while
  `DiceTray.tsx:91` and `DicePool.tsx:73` build a new painter per throw: every salvo of a battle paid all
  60 textures again (second roll at HEAD: 40 `finish` calls, 89-111 ms).

### Change (all in `frontend/src/domains/battle/`)

- `dicePainter.ts:132` `sheet(w, h, readBack = false)`; texture surfaces are created with
  `{ willReadFrequently: true }` (`:138`), so `getImageData` no longer waits for the GPU. Same arithmetic,
  byte-identical output.
- `dicePainter.ts:151` `TextureCache` (LRU) + `TEXTURE_CACHE_LIMIT = 120` (`:148`) + module-level `textures`;
  `textureKey(side, value, finish, texel, font, rgb)` (`:198`) puts the die size and the dpr (through the
  texel, rounded to 4 digits), the colour and the font into the key. 120 keeps two whole sets of both sides
  (2 x 10 x 3 = 60 each): the pool and the table lay the dice out differently, so a 25 v 25 round asks
  for two sizes (84 and 68 px) and the next round wants both again.
  Memory, checked: the largest die (84 px) at dpr 3 is a 249 x 298 canvas, 0.29 MB per texture, so 120
  kept textures are at most ~34 MB (~4 MB at dpr 1, ~15 MB at dpr 2); a 25 v 25 table at dpr 3 asks for
  one 84 px set and one 68 px set, ~28 MB.
- `dicePainter.ts:430` `texture()` -> `keepTexture()` (`:218`, look up in the shared store, else
  `paintTexture()` at `:435` and keep), so a second painter of the same size paints nothing.
  `whenFontReady` (`:302`) -> `onFontReady` (`:232`): it drops every kept texture
  (`forgetTextures`, `:210`) whether or not that painter still exists, and only the repaint waits for the
  painter; the numbers are drawn again when the font arrives.
- `dicePainter.ts:117` `brightShare(alpha)` and `:123` `desaturate(r, g, b)` taken out of `finish` (`:496`) so
  the colour maths is testable without a canvas.
- `dicePainter.test.ts`: +7 tests (bright share incl. the dark-edge term and monotonicity; desaturate = the
  CSS `saturate` luma weights; the texture key and its rounding; the cache limit, recency and the size of a
  whole throw; a second painter reuses a kept texture; the font drops the fallback textures when the painter
  is gone; a live painter repaints). 14 tests in the file.

### Numbers, 25 v 25 (mean of 3 interleaved old/new runs, unless ranged)

Warm page (one 1 v 1 throw first), dpr 1, 1600x900:

| | old (HEAD) | new |
|---|---|---|
| worst frame of the dice phase | **50 ms** | **16.8 ms** |
| `finish`: calls / total / worst single | 40 / 94-124 ms / 20.6 ms | 20-40 / 9-10 ms / 1.9 ms |
| creating textures, total | 98-130 ms | 11-13 ms |
| second throw: `finish` | 40 calls, 89 ms | **0 calls, 0 ms** |
| second throw: worst frame | 33.3 ms | 16.8 ms |

Cold page (the page's first canvas), same rolls:

| | old | new |
|---|---|---|
| dpr 1 worst frame | 183.4 ms | 133.4 ms |
| dpr 1 `finish` total / worst call | 234-245 ms / 107-131 ms | 11.5-14.1 ms / 1.8 ms |
| dpr 2 worst frame | 199.9 ms | 100.0 ms |
| dpr 2 `finish` total / worst call | 232-273 ms / 133.9 ms | 29-32 ms / 2.7 ms |
| dpr 2 warm worst frame | 66.6 ms | 16.8 ms |

No single painter call is over 100 ms any more (new: at most 12 ms for a whole 60-texture batch on the
first throw, at most 3 ms per `finish`); at dpr 1 no single call is over 8 ms at all.

**Another cause left, named:** on a cold page the worst frame stays 117-183 ms, but the painter's share of
it is at most 4 ms (old: at least 130 ms). Numbers: a throw of **one** die on a cold page takes 166.7 ms with
both painters; mounting the tray with nothing painted takes 16.8 ms; after one throw the page never pays it
again. It is the first painted full-window (1600x900) accelerated canvas of the page - the surface the dice
are drawn on, not the dice; both painters pay it.

### Look

- 60 textures (2 sides x 10 faces x plain/bright/miss, size 100, dpr 1.5) old vs new, pixel by pixel:
  **0 differing pixels, max channel difference 0, mean 0.0000 / 255**.
- `faces-old.png`, `faces-new.png`, `faces-old-above-new.png` (old row above the new one, same sheet).
- `variants.mjs`: a kept texture is only reused for the same size, dpr, colour and finish (size 200 and
  dpr 3 at the same texel share one, a colour or finish change makes its own).

### QA

- `npx tsc --noEmit -p tsconfig.app.json` - exit 0.
- `npx eslint src/domains/battle` - exit 0.
- `npx vitest --run src/domains/battle src/styles` - 23 files, 145 tests passed.
- Harness and data: `frontend/test-results/T-0051/` (`build-old.mjs`, `dicePainter.old.ts|.mjs`,
  `measure.html|.js`, `run.mjs`, `compare.mjs`, `variants.mjs`, `result-*.json`, `look.json`, pictures).

### Skipped

- A real 25 v 25 battle inside `BattleOverlay`: the same `DiceTray` + `DicePainter` + `planDice` were driven
  on a real game page through the shared dice stage (`useDiceStage.throwDice`), which is the battle's own
  component and paint loop. Reason: no battle fixture survived T-0041, and a fixed phase is what makes old
  and new comparable. **Measured for real later, see `### Attempt 2 — real 25 v 25 battle` below.**
- dpr 1.25 (the user's Windows scaling may not be 1 or 2), other viewports, sound.
- The kept textures cost memory: at most 120 x 0.29 MB (the largest die, 84 px, at dpr 3) = ~34 MB
  while the app runs; ~15 MB at dpr 2, ~4 MB at dpr 1 (checked, see `### Change`).

### Attempt 2 — real 25 v 25 battle

Set-up: own backend :8151 (`scripts/e2e_server.py`, temp saves) and own Vite :5324 with **HMR off**
(`test-results/T-0051/vite.measure.config.ts`). A solo table is created through the UI (`battle.mjs`, the same
clicks as `e2e/fixtures.ts`), then 25 cruisers of p1 and 25 of p2 are put into p1's home system with
`PUT /state` and `POST /tactical/battle/start`, the battle is moved from TRIGGERS to ROLL and the page is
reloaded. Every run = a fresh page, one real hold-Roll + release; the flight and the volley of the battle
window run as usual. 3 runs old / 3 runs new, interleaved, real GPU (ANGLE, Radeon RX 6750 XT). Head:
`battle-real.json`, `battle-real-numbers.json`, pictures `battle-real-*.png`.

Dice phase = `[release, release + 3.2 s]`; shots = `[release + 4.2 s, release + 9 s]`.

| 25 v 25, dpr 1 | old 1 / 2 / 3 | new 1 / 2 / 3 |
|---|---|---|
| worst frame, dice phase | **600 / 333 / 367 ms** | 350 / 550 / 367 ms |
| mean frame, dice phase | 33.0 / 25.7 / 26.5 ms | 26.7 / 29.6 / 25.9 ms |
| longest task, dice phase | 533 / 347 / 339 ms | 326 / 527 / 331 ms |
| `finish` inside the dice phase | **102 / 122 / 179 ms** | **8.8 / 9.6 / 7.3 ms** |
| worst single painter call | 23 / 32 / 44 ms | 3.0 / 5.2 / 2.8 ms |
| textures inside the dice phase | 106 / 125 / 182 ms | 12 / 13 / 10 ms |
| shots: worst frame | 66.7 / 66.8 / 66.6 ms | 66.7 / 83.4 / 66.7 ms |
| shots: mean frame | 16.90 / 16.84 / 16.90 ms | 16.90 / 17.02 / 16.84 ms |
| shots: longest task | 80 / 70 / 72 ms | 72 / 83 / 75 ms |

The painter is out of the dice phase as a cause of a long task: at most 5 ms in one call, at most 13 ms for
all of its textures. Shots are the same within the noise (mean 16.9 both, longest task 70-83 ms both).

**A task of 326-533 ms is left in the dice phase, in the new code too, and it is not the painter.** CPU
profile of one such phase (`profile.cpuprofile`, 4073 ms sampled, `profile.mjs`): `(program)` 2013 ms
(native raster/composite, not JS), then React dev-mode rendering `exports.jsxDEV`
(`react_jsx-dev-runtime.js:240`) 255 ms, `querySelectorAll` 103 ms, `getBoundingClientRect` 91 ms,
`formationLayout.ts:138` 83 ms, `planRank` (`formationLayout.ts:125`) 34 ms,
`groundLayoutScoring.ts:12` 47 ms, `clientWidth` 51 ms; `dicePainter.ts:237 body` 23 ms. That is the battle
window's own layout of 50 ships (formation/ground layout measuring the DOM in a dev build) plus raster - out
of this ticket's scope (flight files) and unchanged by it; both sides pay it.

### Point 2, the first throw of a page: not reached, numbers

Target: 183 -> at most 90 ms for the first throw after a page load (it was 133 ms after the painter fix).
Tried, all on the dice stage page, one throw each:

| what was paid before the throw | first-throw worst frame |
|---|---|
| nothing (cold page) | 133 ms |
| invisible canvas (`opacity: 0`), one die | 133 ms |
| canvas behind the page (`z-index: -1`), one die | 133 ms |
| canvas at `opacity: 0.001` in front, one die | 133 ms |
| visible transparent canvas (cleared only) | 117-200 ms (noisy) |
| all 60 textures of the right texel built first | 33-100 ms (throw then builds 0 textures, 0.4 ms) |

So the cost is the first **visible** full-window canvas of the page: a throw of ONE die pays 166.7 ms with
both painters, mounting the tray with nothing painted pays 16.8 ms, and after one throw the page never pays
it again (16.8 ms). The only variant that removes it is one that puts pixels on a visible canvas for a frame
- which would flash a die. Not implemented: the target needs a visible warm-up or a canvas that survives
between throws, and neither can be done without changing what the player sees. The numbers are above.

### Tests added for this part

None: no code was added for point 2 (nothing to test), and the painter's own tests are unchanged and green
(`dicePainter.test.ts`, 11 tests).

### Attempt 3 — review fixes (2026-12-04)

The four points of `## Review` only; no measurement, no change to what `paintTexture` and `finish` draw.

1. **Font.** The font wait is now `onFontReady` (`dicePainter.ts:232`), which `whenFontReady`
   (`:302`) delegates to. It drops the shared store *before* it looks at `wanted`, so an unmounted
   painter cannot leave fallback numbers in the cache; only the repaint (and the painter's own
   `patterns`/`settled`) waits for the painter. No call site changed.
2. **Tests.** `dicePainter.test.ts` +3 (14 in the file): "a second painter draws over the texture the
   first kept" (through `keepTexture`, the seam all painters share; jsdom has no 2D canvas), "a font
   that arrives after the painter is gone still drops the fallback numbers", "a painter still on
   screen repaints the numbers once the font is there".
   **Red without the fix:** with `forgetTextures()` removed from `onFontReady`, `vitest` exits 1 -
   `the number font and the shared store > a font that arrives after the painter is gone still drops
   the fallback numbers`, `AssertionError: expected 1 to be 2` at `dicePainter.test.ts:198`; the call
   was then put back and the file is green.
3. **Comments and memory.** "Eight whole sets" -> two (120 / 60); "a set in use is never the one
   pushed out" -> `get` marks a texture as used, `set` pushes out the one used longest ago. Checked
   memory: the largest die (84 px) at dpr 3 is 249 x 298 px, 290 KB per texture, 120 = **34 MB**
   (dpr 1: 32 KB / 3.8 MB; dpr 2: 129 KB / 15 MB). The limit stays at 120: one set of both sides is
   not enough, because `poolLayout` insets the same box by 12 % and shrinks it to 76 %, so in a
   25 v 25 round the pool asks for 68 px dice and the table for 84 px, two texels, and the next round
   wants both (a 25 v 25 table at dpr 3 = ~28 MB). The stale `~44 KB (dpr 2) = ~5 MB` line in
   `### Skipped` is corrected above.
4. **Line numbers** in `### Change` re-read from the file after the edits (sheet `:132`,
   `willReadFrequently` `:138`, cache `:151`, limit `:148`, key `:198`, `keepTexture` `:218`,
   `onFontReady` `:232`, `whenFontReady` `:302`, `texture` `:430`, `paintTexture` `:435`,
   `brightShare` `:117`, `desaturate` `:123`, `finish` `:496`).

### QA (this round, in `frontend/`)

- `npx tsc --noEmit -p tsconfig.app.json` - exit 0, "No errors found", after the whole fix. The last
  run, one minute later, exits 2 with 6 errors, **all** in `src/domains/tutorial/gameNeed.test.ts`
  (`OpenWindow.asks`): a file another session is writing in this same tree right now (untracked, mtime
  19:09); none in `src/domains/battle`. The only edit after the green run is a comment line in
  `dicePainter.ts`.
- `npx eslint src/domains/battle` - exit 0, "No issues found".
- `npx vitest --run src/domains/battle src/styles` - exit 0, 23 files, **148 tests** passed
  (145 before; +3).
- Red proof as under point 2 (exit 1, then restored).

Skipped: the browser measurements of the first round were not repeated (out of scope); the
`src/domains/tutorial` tsc errors belong to another session's unfinished work and are out of this
ticket. Open: none for this ticket.


