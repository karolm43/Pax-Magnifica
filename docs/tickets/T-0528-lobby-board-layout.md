---
id: T-0528
title: Draft-table look - seat list left, portrait tiles centre, large map right, settings/chat under it
status: open
owner: designer
scope: frontend
created: 2026-12-14
---

## Goal

The lobby looks like a draft table. The faction board in the centre has large portrait tiles (portrait, symbol, name,
complexity, a "taken" overlay in the seat's colour). The narrow seat list on the left reads at a glance: colour,
name, faction, map position, speaker, with the active seat clearly highlighted. The right column shows a large,
readable map preview with home positions and the speaker, and settings/chat tabs under it. A slim top strip is
reserved for the Milty pick order. Everything fits one screen at 1920x1080 and 1366x768 without page scroll (only the
board and the side tabs scroll), and the Start button is always visible.

## Context

- Logic and markup from T-0527: `frontend/src/domains/setup/room/{DraftTable,FactionBoard,SeatRow,LobbyRoom}.tsx`
  and their structural `.module.css`; the map is `SeatBoard.tsx` (moved out of settings).
- User decisions 2026-12-14: tabs in the centre + fixed map on the right + pick-order strip on top; seats as a narrow
  list on the left; settings and chat under the map. Milty will add "Slices" and "Positions" tabs and fill the strip -
  the layout must already look right with 1 tab (no tab bar) and with 3 tabs (render a dev-only 3-tab story in the
  test or a temporary local check, not shipped).
- Current styles: `frontend/src/domains/setup/room/LobbyRoom.module.css:8-25` (100dvh stage), `:186-191` (old
  three-column grid), `:220-229` (seat list scroll), `:336-382` (tabs under 1100 px); `SeatRow.module.css`,
  `SettingsColumn.module.css`, `SeatBoard.module.css`.
- Portrait fallback may show the faction icon when art is missing (`frontend/src/domains/setup/FactionBackdrop.tsx:35-46`)
  - tiles must still look intended.
- Preview window look (T-0526) - tiles feel like the same family (glass, gradients, typography).
- Design system `frontend/src/ds/`; z-index from `frontend/src/styles/zIndexVariables.css`; 12 px floor.
- T-0524 `docs/audit/2026-12-14/SHELL_REVIEW.md` has the "before" lobby findings - fix every lobby item listed there.

## Steps

1. `DraftTable.module.css` - grid: seats `clamp(240px, 17vw, 300px)` | centre `1fr` | right `clamp(340px, 26vw, 480px)`;
   order strip row on top (height 0 when absent); full `100dvh`, no page scroll.
2. `FactionBoard.module.css` - tiles `repeat(auto-fill, minmax(clamp(150px, 11vw, 210px), 1fr))`, 3:4 portrait crop
   with a name band, hover lift + focus ring, taken overlay (seat colour + label), "Choosing for" chip; expansion
   groups with sticky small headers; draw two shows the two tiles large and centred.
3. `SeatRow.module.css` + the seat list part of `LobbyRoom.module.css` - compact rows, active seat highlight, Start
   button pinned at the bottom of the column.
4. `SeatBoard.module.css` - map preview scales to the right column width, readable seat labels and speaker mark.
5. `SettingsColumn.module.css` - fits under the map as a tab with its own scroll.
6. Under 1100 px: tabs Board / Seats / Map / Settings / Chat (keep the existing fallback working).
7. Screenshots at 1920x1080 and 1366x768 (host with 2 bots; guest; draw two live) in the ticket result.

## Done when

- The board is the visual centre, the map is large and readable, the seat list shows every seat's picks at a glance.
- No page scroll at both widths; Start always visible; nothing clipped; all SHELL_REVIEW lobby findings closed.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/setup/room
npx vitest --run src/domains/setup src/styles
```

## Out of scope

- Table/board logic (T-0527), preview window (T-0526), main menu (separate ticket after T-0524).
- Milty slices/positions content and the pick-order strip content (next block).
- Backend.
