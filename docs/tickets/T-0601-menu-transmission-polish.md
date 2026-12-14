---
id: T-0601
title: Main menu transmission polish - no gap under the block, centred speaker, slower quote, quote further left, portraits flush left without edge lines, lighter blur
status: done
owner: designer
scope: frontend
created: 2026-12-14
---

## Goal

The main-menu showcase looks finished: the transmission block sits low with no empty band under it, the speaker
button is exactly centred under the text, the quote appears at a calm pace, the block is a bit further left, every
portrait touches the left edge of the screen with no gap and no thin line on its right edge, and the blur behind the
text is lighter.

## Context

- User decision 2026-12-14 (second message): reassigned from Muse Ember to an Opus Medium designer ("I do not like what
  Ember does"). This block is the most important part of the page: make it professional and beautiful. The quote must
  UNVEIL elegantly (a refined reveal, not the current fast decode), less blur on the right side, the quote a little to
  the left, and polish the whole composition.

- User decision 2026-12-14 (third message, added mid-work): (1) the text entrance must not jump - no
  letter decode/scramble and no layout shift while it runs; reserve the final layout from the first
  frame and animate only opacity / mask / transform that do not affect layout. (2) Without a voice
  line (no speaker button, e.g. Deepwrought) the quote must keep the same vertical position as with
  one (reserve the speaker slot); prove it with shots of a faction with and without a voice at both
  sizes.
- User feedback 2026-12-14 after T-0598 (`60255494`): "the gap under the quote has not disappeared; the speaker is not
  centred; the quote appears too fast; move it a little to the left; some portraits are not flush to the left (a gap)
  and on the right there is sometimes a line; the blur is a bit too strong".
- Files: `frontend/src/pages/home/Transmission.tsx` (overlay, `DecodeQuote` decode animation, speaker button),
  `Transmission.module.css` (`.overlay` bottom offset and `left` anchoring from T-0539, radial scrim / blur, decode
  timing, `.drift` / `.portraitBox` layout, feather masks), `portraitFraming.ts` (per-faction scale / x / y; x values
  may push a figure away from the left edge).
- Previous shots: `fuzz_reports/shell/shots/t0598-menu-*`, `t0539-menu-*`.

## Steps

1. Shoot every faction at 1366x768 and 1920x1080 first and list where each complaint shows (gap height under the
   block, speaker offset in px vs the text centre, left gap px, right-edge line).
2. Gap: the block's bottom offset follows the screen bottom closely (small safe margin only); no empty band.
3. Speaker: exactly centred under the title / quote / author (same centre line, measured).
4. Quote timing: slower decode / fade-in (roughly 2x the current duration, still skippable by reduced motion).
5. Position: move the whole block a little left (keep it under the portrait, keep the 12 px floor, no clipping at
   1280 px).
6. Portraits: flush to the left edge (no gap) for every faction - fix the layout (`.drift` / `.portraitBox`
   alignment) and any `portraitFraming` x that creates a gap; remove the thin line on the right edge (image box edge,
   mask or border - find the cause and name it in the Result).
7. Blur / scrim: lighter (less blur radius / opacity) while the text stays readable (check Muaat, Nekro).
8. Re-shoot every faction at both sizes as `fuzz_reports/shell/shots/t0601-menu-<faction>__<width>.png`.

## Done when

- All seven complaints fixed on the shots (list the shot paths per complaint in the Result); `npm run e2e:shell`
  0 findings; vitest green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/pages
npx vitest --run src/pages/home src/styles
npm run e2e:shell
```

## Out of scope

- Menu buttons, lobby, faction preview window.

## Progress

- Read ticket, AGENTS.md, ANIMATIONS.md, Transmission.tsx/.module.css, portraitFraming.ts + both tests,
  shell.audit.ts; viewed t0598 shots (muaat/nekro/mahact/sol 1920) and t0539 arborec/winnu/deepwrought.
- Initial findings: overlay `bottom: clamp(20px, 4.5vh, 48px)` (Transmission.module.css:182) plus
  `padding: var(--ds-space-lg) var(--ds-space-xl)` (:189) leaves ~70px band under the speaker at 1080p;
  decode delay `i*24ms` capped 1100ms + 0.5s duration (Transmission.tsx:194, CSS :316);
  framing `x - 50*(scale-1)` > 0 (box left edge right of screen) for arborec/bastion/firmament/jolnar/
  l1z1x/winnu/xxcha/yssaril (portraitFraming.ts); alpha insets measured on the PNGs (0% hacan/sol/sardakk
  .. 14.7% nekro, 14.5% winnu, 9.7% ralnel, 9.3% keleres); right-edge line candidates: mask fade at 97%,
  drop-shadow rectangle (CSS :82), wide-canvas letterbox right edge (deepwrought/cabal/titans).
- Next: temp Playwright sweep of every faction at 1366x768 + 1920x1080 on isolated ports 8100/5273
  (free; user's 8000/5173 untouched), measuring gap/speaker centre/left gap/right line; then fix.
- BEFORE sweep done (33 channels x 2 sizes, `t0601-before-menu-*`, metrics JSON in shots dir):
  gap under speaker 68px @1920 / 45.9px @1366 for every faction (overlay bottom 48/25.9 + 20px padding);
  speaker dx = 0.0px vs overlay/title/author/quote boxes everywhere, but title INK sits ~2px left
  (half the 0.22em tracking trailing space, pixel-measured); silhouette-left (alpha>128 bbox of each
  PNG, browser-measured) positive for 20 channels, worst winnu +126px @1920, keleres* +56, yssaril +46,
  mentak +39; right-edge line has TWO causes measured by column scans: (a) overlay scrim radials reach
  the box edge at alpha ~0.16 (right/bottom edges) then clip -> 1px step at overlayR (x=639 @1920,
  median excess 0.7-1.0 in nearly every shot); (b) portrait canvas right-edge texel column bleeds 1px
  at the img layer right edge despite mask alpha 0 (yin: median excess 8.8 at x=795; persists without
  filter/mask-end changes, gone with clip-path inset(0 12px 0 0) probe).
- Fix plan: overlay bottom clamp(12px,2vh,16px) + padding-bottom xs; left calc(35.08svh - 288px)
  clamped >=12px (-28px); scrim pools resized so alpha hits 0 before every edge and lighter
  (0.40/0.18/0.40/0.16 vs 0.5/0.26/0.5/0.22); text-indent 0.11em on kicker/name/author;
  decode delay i*48ms cap 2200 + letter 0.9s + author delay 1.4s (~2x); portrait clip-path
  inset(0 3% 0 0); framing x shifted left by measured silhouette gap for the 20 positive channels
  (negative/cropping ones keep T-0539 values). Then re-sweep as t0601-menu-* and QA.
- 2026-12-14 Opus takeover (user reassigned the ticket): reviewed Ember's diff. Kept: overlay left
  -28px, text-indent tracking compensation (ink centre measured = button centre), portrait
  `clip-path: inset(0 3% 0 0)` (right-edge seam), the per-faction `x` table (re-measured on the
  current PNGs: silhouette left ~0 for winnu/nekro/keleresa/mentak/arborec/hacan). Redone: the
  letter decode is replaced by a line-by-line word unveil (`UnveilQuote`, `REVEAL` timings in
  Transmission.tsx; lines measured in a layout effect), title/divider/author/speaker sequenced by
  CSS vars, text keyed per channel so it replays; one lighter radial scrim shifted left; lighter
  text shadows; no backdrop blur on the speaker; overlay bottom clamp(12px,1.5vh,18px) with no
  bottom padding (speaker 16px above the edge at 1080p); `text-wrap: balance` on the quote.
  Note: `frontend/public/faction_portraits/*.png` are modified in the tree (22:16, minor edge
  re-encode, not by this ticket) - untouched.
  Temp sweep script: `frontend/src/pages/home/tmp-t0601-sweep.cjs` (DELETE before QA/hand-off).
- Done: tests (58 green in src/pages/home), tsc + eslint clean. Third-message requirements done:
  kicker/author `riseIn` (opacity/transform/filter only; letter-spacing anim removed), keyframes
  guarded by a no-layout-property test; `.speakerSlot` reserves the button box when there is no
  voice (or before the bank loads); overlay bottom adds back the hero's overflow past 100svh
  (`max(0px, 100% - 100svh)`, hero is ~777px at 1366x768). Probe: layout drift 0px during the
  reveal, author bottom equal hacan/deepwrought (708 @1366, 1015.8 @1920).
- Done: final sweep, QA, Result below. Temp sweep script deleted; my 8100/5273 servers stopped.
- Attempt 2 (review CHANGES_REQUESTED): speaker/slot keyed per channel; re-timing on ResizeObserver
  (blockquote) + document.fonts.ready, rAF-throttled, started delays never moved; host vars removed
  on unmount; allowlist keyframe guard; `.portraitIcon { clip-path: none }`; kicker comment fixed.
  vitest 76 green, tsc/eslint clean; next: e2e:shell, Result.

## Result

### Attempt 1 (Opus, 2026-12-14)

Files: `frontend/src/pages/home/Transmission.tsx`, `Transmission.module.css`, `Transmission.test.tsx`,
`portraitFraming.ts` + `portraitFraming.test.ts` (Ember's table and test kept as they were).

What changed:
- Reveal: the letter decode is gone. `REVEAL` (Transmission.tsx) sets the order: kicker fades and rises
  (0 ms), the name is swept in left to right by a soft mask with a warm glow (260), the divider draws out
  from the diamond, which glints (620), then the quote appears line by line (980 + 420 per line, all
  line starts within 2.1 s). Each word rises 0.4em out of a 3px blur with an accent glint that settles
  on the quote colour, and the light crosses each line left to right in 520 ms. The author (riseIn)
  follows the last line, then the speaker. `UnveilQuote` finds the real wrapped lines in a layout
  effect (offsetTop) and writes `--d` per word and `--author-d`/`--speaker-d` on the overlay. These
  are DOM writes with no timers and no state, so StrictMode is safe. The text is keyed per channel,
  so the reveal replays on every rotation; the speaker is not keyed. The animations only change
  opacity, transform, filter, mask, colour and text-shadow, and a test enforces that no keyframe
  touches a layout property.
- Reduced motion: the quote renders as plain text (no pieces); every stage has `animation: none`
  (media query and `.reduced`); `data-reveal="static"`.
- Speaker slot: when there is no voice, or before the voice bank loads, `.speakerSlot` (36px + 2px
  margin, the button's box) holds the place.
- Gap: overlay `bottom: calc(max(0px, 100% - 100svh) + clamp(12px, 1.5vh, 18px))` with no bottom
  padding. The `max()` term covers a hero that is about 777px tall at 1366x768, taller than the
  viewport.
- Blur: one radial pool (peak 0.34, centred at 42%, alpha 0 before every edge) replaces two 0.5
  pools. The quote and author shadows are lighter (the 24px smear is gone), the speaker has no
  `backdrop-filter`, and the title has a crisp contact shadow plus a tight halo.
- Typography: `text-wrap: balance` on the quote (no single-word last line such as "Yin!"), divider
  200px, small spacing polish.
- Right-edge line, two causes: (a) the old scrim pools still had about 0.16 alpha at the box's right
  and bottom edges, so the box clipped them into a 1px step (x=639 @1920). Fixed by the new pool.
  (b) Canvases whose art touches their right side (yin, cabal, titans; right-column alpha about 100)
  show that texel column 1px bright at the layer edge. Fixed by Ember's `clip-path: inset(0 3% 0 0)`
  on `.portrait`, which I kept: it cuts only the part the mask already makes transparent.
- Flush left: I kept Ember's per-faction `x` values. Silhouettes differ per PNG, so no layout-only
  rule can find the figure's alpha edge; the existing framing table is the data for exactly this,
  and the test makes sure no box sits right of the screen edge.

Measurements (temp Playwright probe, all 33 channels):
- Gap under the speaker or slot: 12px @1366 and 1280, 16.2px @1920, 18px @2560 (was 68 / 46).
- Speaker centre = overlay centre = title/author ink centre (ink minus the 0.11em indent) at every
  size: 350.9 @1920, 272 @1366, 477.1 @2560.
- Layout drift during the reveal, 41-42 samples over 6.5 s per shot: 0px for every faction and size.
- Author bottom is the same with and without a voice: 708 @1366, 1015.8 @1920, 660 @1280,
  1374 @2560 (hacan and winnu have a voice; deepwrought, bastion, keleres* and ralnel do not).
- Silhouette left edge ≤ 0.9px for every channel (was up to +126px, winnu); negative means the edge
  crops the art.
- Block left: 90.9px @1920 (−28px); at ≤1366 it sits on the 12px floor.

Shots per requirement (`fuzz_reports/shell/shots/`):
- No gap and centred speaker: `t0601-menu-<all 33>__1366.png` and `__1920.png`, e.g. `hacan__1366`
  and `winnu__1920`.
- Elegant sequenced reveal, mid-frames at 2.2 s: `t0601-reveal-nekro__1920.png`,
  `t0601-reveal-mahact__1920.png`, `t0601-reveal-nekro__1366.png`, `t0601-reveal-mahact__1366.png`.
- No jump or size change: the drift probe above, plus the layout-property keyframe test.
- Same height without a voice: `t0601-menu-deepwrought__1920.png` vs `t0601-menu-hacan__1920.png`,
  and the same pair at `__1366`. Also `deepwrought__1280` vs `winnu__1280`.
- Lighter blur, less on the right, readable: `t0601-menu-muaat__1920.png`,
  `t0601-menu-nekro__1920.png`, `t0601-menu-deepwrought__1920.png`.
- Block further left, under the portrait: `t0601-menu-*__1920.png`; `t0601-menu-winnu__2560.png`,
  `muaat__2560`, `deepwrought__2560`.
- Flush left with no right-edge line: `t0601-menu-winnu__1920.png`, `keleresa__1920`, `yin__1920`,
  `cabal__1920`, `titans__1920`.
- 1280 with no clipping: `t0601-menu-{winnu,deepwrought,muaat}__1280.png`.

QA (frontend/): `npx tsc --noEmit -p tsconfig.app.json` exit 0; `npx eslint src/pages` exit 0;
`npx vitest --run src/pages/home src/styles` 8 files, 73 passed; `npm run e2e:shell` 12 passed, gallery
"24 shots / 0 with findings".
Skipped: backend QA (frontend-only change); `npm run build` (no imports, assets or Vite config moved).

For the orchestrator:
- `frontend/public/faction_portraits/*.png` are modified in the working tree (22:16, small edge
  re-encodes with the same dimensions). This ticket did not make or touch those changes, but the
  framing values were measured against them. Find out whose change it is before committing either.
- At 1280 the 520px block is wider than some portraits (winnu's image ends at 460px). It stays
  readable and on the 12px floor; a narrower block at ≤1366 is possible if wanted.

### Attempt 2 (Opus, 2026-12-14) — review CHANGES_REQUESTED fixes

- BLOCKER, the speaker did not replay: the speaker button and the reserved slot are now keyed per
  channel (`speaker-<id>` / `slot-<id>`, Transmission.tsx, the speaker block), like the title,
  divider and quote. On every rotation the button remounts and `speakerIn` starts again after the
  new author. The slot logic is unchanged. Test: "remounts the speaker per channel…" (voice to voice:
  a new element with the same class, and the old one is disconnected). It fails when the key is
  removed (checked).
- SHOULD_FIX, one-shot line timing: `UnveilQuote`'s layout effect now has a `time()` that runs on
  mount, again on a ResizeObserver on the blockquote (the inline layer reports no size), and after
  `document.fonts.ready`. Calls are rAF-throttled, and the observer, the pending frame and the
  `alive` flag are cleaned up on unmount. It never makes a word flicker: a delay that has already
  started (≤ elapsed since mount) is kept, a pending one is re-timed but never set earlier than now,
  and a finished reveal is left as it is. `--author-d` and `--speaker-d` follow the same rule. Test:
  "re-times pending words after a re-wrap, never moves started ones, and cleans up" (fake clock,
  layout, RO and rAF; mid-reveal re-wrap, post-reveal re-wrap gives the same delays, observer on the
  blockquote, disconnect on unmount).
- NIT, author/speaker vars: the effect cleanup removes `--author-d` and `--speaker-d` from the
  overlay, so a channel change never inherits the previous quote's timing. Test: "times the author
  from each channel's own quote…" (hacan 8 lines, then deepwrought with a different count; author =
  last line start + sweep + pause, speaker = author + 380).
- NIT, keyframe guard: now an allowlist (opacity, transform, filter, color, text-shadow, box-shadow,
  mask-image/size/position plus the -webkit- versions). Every declared property in every
  `@keyframes` must be on it, so hyphenated layout properties are caught.
- NIT: `.portraitIcon { clip-path: none; }` (the icon fallback does not inherit the 3% cut); the
  stale kicker comment now describes `riseIn`.

No re-shoot: the visuals are unchanged. The resting state, the delays on a stable layout and all
the CSS for the visible stages are the same. Only the speaker's replay on rotation and re-timing
after a re-wrap are new behaviour.

QA (frontend/): `npx tsc --noEmit -p tsconfig.app.json` no errors; `npx eslint src/pages` no issues;
`npx vitest --run src/pages/home src/styles` 8 files, 76 passed; `npm run e2e:shell` 12 passed, gallery
"24 shots / 0 with findings". Skipped: backend QA and `npm run build` (no imports, assets or config
changed). `frontend/public/faction_portraits/*.png` untouched.

Opus shot check: OK (`fuzz_reports/shell/shots/t0601-menu-mahact__1920.png`, `t0601-menu-deepwrought__1366.png`, `t0601-menu-winnu__1366.png`): block sits on the screen bottom, speaker on the text axis, author baseline equal with and without a voice line, portraits flush left, no right-edge line, lighter haze.
