---
id: T-0541
title: Lobby faction board scrolls smoothly - no jumping headers, tiles or late images
status: open
owner: designer
scope: frontend
created: 2026-12-14
---

## Goal

Scrolling the faction list in the lobby is smooth: group headers, tiles and portraits do not jump, pop or shift while
the list moves.

## Context

- User report 2026-12-14: "factions on the list jump while scrolling, it is not smooth".
- Board: `frontend/src/domains/setup/room/FactionBoard.tsx:204-280` (all groups rendered, no virtualisation), styles
  `frontend/src/domains/setup/room/FactionBoard.module.css`. Likely causes (explore, 2026-12-14):
  1. sticky group headers inside the scroller `:125-139` (`.sectionHeader { position: sticky; top: 0 }` in `.tiles`
     `:117-123`) popping as each group passes;
  2. hover lift `:169-173` (`.tile:hover { transform: translateY(-3px) }`) firing on tiles passing under a still cursor;
  3. lazy portraits with a fallback chain `frontend/src/domains/setup/room/FactionThumb.tsx:40-46` (`loading="lazy"`,
     `onError` -> next candidate, no size attributes) popping in late; grid columns
     `auto-fill minmax(clamp(150px,11vw,210px),1fr)` `:141-146` reflow when the scrollbar appears.
- Tiles have a fixed `aspect-ratio: 3/4` (`:153`) and absolutely positioned art (`:204-211`).

## Steps

1. Reproduce at 1366x768 and 1920x1080 (scroll the board in the shell audit or by hand) and confirm which causes apply.
2. `FactionBoard.module.css` - stable sticky headers (opaque background, fixed height, no layout change when stuck) or
   non-sticky if they cannot be made stable; hover lift only for `(hover: hover)` and without moving layout (e.g.
   outline / glow, or transform suppressed while scrolling); `scrollbar-gutter: stable` on the scroller.
3. `FactionThumb.tsx` - reserve the art box (width / height or the container size), `decoding="async"`, fade the image
   in on load instead of popping; fallback swaps keep the same box.
4. Add a vitest check that `FactionThumb` renders the image with explicit sizing and `decoding="async"`.

## Done when

- Scrolling the board shows no header pop, no tile jump, no column reflow; images fade in inside a fixed box.
- `npx vitest --run src/domains/setup/room` green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/setup/room
npx vitest --run src/domains/setup/room
```

## Out of scope

- Board behaviour (filters, picking), the Milty tabs (T-0536), the preview window (T-0540).
