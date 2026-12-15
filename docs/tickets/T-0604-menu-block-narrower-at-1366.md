---
id: T-0604
title: Main menu transmission block narrower at 1366 px and below, so it stays inside the portrait
status: done
owner: designer
scope: frontend
created: 2026-12-15
---

## Goal

On 1280-1366 px screens the main-menu quote block (title, quote, author, speaker) is narrower than today's 520 px so
it never runs past the right edge of the faction portrait. Wider screens look exactly as after T-0601.

## Context

- T-0601 Result (`docs/tickets/T-0601-menu-transmission-polish.md:202-203`): "At 1280 the 520px block is wider than
  some portraits (winnu's image ends at 460px). It stays readable and on the 12px floor; a narrower block at <=1366 is
  possible if wanted." User asked for it 2026-12-15 (handoff open question "menu block width at 1280 px").
- `frontend/src/pages/home/Transmission.module.css:204` - the block: `width: min(520px, calc(100vw - 32px));`.
  `:597-617` - the `max-width: 1100px` layout (`min(92vw, 520px)`), leave it as is.
- T-0601 guarantees that must hold: speaker centred on the text axis, no gap under the block, same author baseline with
  and without a voice line, no layout jump during the reveal (keyframe allowlist test), 12 px floor
  (`frontend/src/styles/minFontSize.test.ts`), portraits flush left.
- Shots of T-0601 at 1280: `fuzz_reports/shell/shots/t0601-menu-{winnu,deepwrought,muaat}__1280.png`.
- T-0573 (open) owns `frontend/src/pages/MainMenu.*` - disjoint from `pages/home/`, but designers run one at a time.

## Steps

1. Shoot the menu at 1280x720 and 1366x768 for winnu, deepwrought, muaat, hacan, nekro (longest quote) and measure the
   portrait's visible right edge vs the block's right edge.
2. In `Transmission.module.css`, add a breakpoint for widths 1101-1366 px that narrows the block (start from about
   `min(520px, 34vw)`, i.e. ~435 px at 1280 and ~465 px at 1366) and tune it so the block stays inside the narrowest
   portrait from step 1 while the longest quote still fits without clipping. Text sizes stay on the 12 px floor.
3. Re-shoot the same factions at 1280, 1366 and 1920 (1920 must be pixel-identical in layout to T-0601) as
   `fuzz_reports/shell/shots/t0604-menu-<faction>__<width>.png`.

## Done when

- At 1280 and 1366 the block ends inside every shot portrait; no clipping, speaker still centred; 1920+ unchanged.
- `npm run e2e:shell` 0 findings; vitest green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/pages/home
npx vitest --run src/pages/home src/styles
npm run e2e:shell
```

## Out of scope

- Quote timing, portrait framing values, blur, anything at 1920+ or below 1100 px.
- `MainMenu.*` (T-0573).

## Result

Not executed. Superseded by T-0608 (user decision 2026-12-15: fold into the pre-game style pass); the narrower block at
1101-1366 px is a T-0608 step. No code changed.
