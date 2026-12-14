---
id: T-0601
title: Main menu transmission polish - no gap under the block, centred speaker, slower quote, quote further left, portraits flush left without edge lines, lighter blur
status: open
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
