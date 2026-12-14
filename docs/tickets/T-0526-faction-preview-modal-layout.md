---
id: T-0526
title: Faction preview window - near-fullscreen layout with the big portrait, lore beside it, one scroll
status: open
owner: designer
scope: frontend
created: 2026-12-14
---

## Goal

Clicking a faction in the lobby opens a window that fills about 94 % of the screen: the character portrait is big and
flush with the left and bottom edges, the name, quote and voice lines sit at the top, the lore reads in comfortable
columns beside the figure (not on it, never shrunk), leaders appear as large art, and the abilities/tech/units summary
is a calm glass panel. One scroll area at most. A centred "Choose for seat N" bar is pinned at the bottom with
previous/next arrows on the sides. It must look great at 1920x1080 and still work at 1366x768.

## Context

- Logic and structure come from T-0525: `frontend/src/domains/setup/preview/FactionPreviewModal.tsx`,
  `FactionPreview.tsx` (+ their `.module.css`).
- The look the user liked is the old fullscreen scene removed in `19aea1f3` (T-0474). Read it with
  `git show 19aea1f3^:frontend/src/domains/setup/steps/Step_Faction.tsx` and
  `git show 19aea1f3^:frontend/src/domains/setup/steps/Step_Faction.module.css`: portrait
  `--portrait-w: clamp(340px,58%,980px)` flush left/bottom, lore in two columns beside the portrait,
  `--detail-w: clamp(280px,18.5vw,350px)` glass summary panel, centred pick button pinned at the bottom.
- What went wrong in the current picker (do not repeat): fixed 240 px stage + 150 px lore slot + scrolling summary =
  three nested scroll areas (`frontend/src/domains/setup/room/FactionPickerModal.module.css:212-241`); `FactionLore`
  font-fit shrinks to 12 px in a small box (`frontend/src/domains/setup/FactionBackdrop.tsx:407-443`) - give the lore
  room instead.
- Codex sizing that works: `frontend/src/pages/public/codex/FactionCodexPage.module.css:53-66` (stage
  `clamp(340px,54vh,540px)`), `:78-87`.
- Design system `frontend/src/ds/`; z-index only from `frontend/src/styles/zIndexVariables.css`; 12 px text floor
  (`frontend/src/styles/minFontSize.test.ts`); unit/leader art fits by `object-fit: contain`.
- Missing art falls back (own portrait -> hero leader -> faction icon); the layout must still look intended with the
  icon fallback.

## Steps

1. `frontend/src/domains/setup/preview/FactionPreviewModal.module.css` (+ the modal's markup only as needed for
   layout) - window `min(94vw, 1760px)` x `92dvh`, centred both axes; pinned bottom pick bar (centred primary button,
   previous/next arrow buttons at the sides, "Taken by ..." state styled as a disabled chip); close button top-right.
2. `frontend/src/domains/setup/preview/FactionPreview.module.css` - modal variant: portrait layer flush left/bottom,
   header (name, symbol, quote, voice strip) top-left over a gradient, lore in 2 columns (1 column under 1500 px wide)
   beside the portrait, summary as a right glass panel, leaders strip with large art; one scroll container (the right
   column) and no scroll in the lore at 1920x1080 for an average-length lore. The Codex page variant must not change.
3. Under 1100 px wide: portrait as a top band, everything else stacked in one scroll.
4. Subtle enter animation (fade + slight scale) honouring `prefers-reduced-motion`.

## Done when

- At 1920x1080: no nested scrolling, lore readable at body size, portrait dominant, pick bar always visible.
- At 1366x768: nothing clipped, pick bar visible, one scroll area.
- `/codex/<faction>` unchanged.
- Visual check (screenshots at both widths, Sol + one PAX faction + one with the icon fallback) attached to the
  ticket result.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/setup/preview
npx vitest --run src/domains/setup src/styles
```

## Out of scope

- Modal logic (T-0525), the lobby board (T-0527, T-0528).
- `frontend/src/pages/public/**` beyond keeping the Codex unchanged.
