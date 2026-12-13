---
id: T-0476
title: Lobby browser visual pass - rich rows, seat dots, tags and tab styling
status: open
owner: designer
scope: frontend
created: 2026-12-13
---

## Goal

Each lobby or game row reads at a glance:
- Left: lobby name in the display font, host underneath, "moved 5 min ago · created 1 h ago".
- Middle: a strip of overlapping seat dots (human = faction or initial, bot = chip icon, open = hollow) with
  "4/6 seated · 2 free".
- Then: round and phase for running games ("Round 2 · Action"), map kind, content tags as small uppercase
  pills, VP target.
- Right: one clear action, Join / Return / Watch / Load.

Tabs, search and the Filters popover match our style (orange→gold active tab, dark DS surfaces). Inspired by
the tionline.app list, in our look.

## Context

- Visual reference: `docs/tickets/ref/TIONLINE_REFERENCE.md` - read it first, especially "Lead with our strengths": take tionline.app's information layout, not its look; our faction portraits, quotes/lore and existing UI lead (user decision 2026-12-13). You may view https://tionline.app/ read-only in the browser tools; never create lobbies or log in.
- Logic and markup roles come from T-0475 (`frontend/src/domains/network/LobbyBrowser.tsx`,
  `lobbyFilters.ts`). Change presentation only.
- Existing hex `SeatRing` in `LobbyBrowser.tsx:87-109` can stay as the seat glyph if it reads better than
  dots. Pick one, used the same way everywhere.
- Styles: `frontend/src/domains/network/LobbyBrowser.module.css`, DS tokens `frontend/src/ds/tokens.css`,
  fonts and accent as in our DS. 12 px floor (`frontend/src/styles/minFontSize.test.ts`). Relative time
  uses the same formatter the save list uses (`LobbyScreens.tsx` `describeSave`).
- Depends on T-0475 and T-0482 (one designer at a time).

## Steps

1. `frontend/src/domains/network/LobbyBrowser.tsx` — row markup split into `+LobbyRow.tsx` (presentation
   only, props from the listing).
2. `frontend/src/domains/network/LobbyBrowser.module.css` (+ `+LobbyRow.module.css`) — row grid, seat dots,
   tag pills, tab + search + filters styling, hover/focus states, narrow layout under 800 px.
3. `frontend/src/domains/network/LobbyBrowser.test.tsx` — still green; add a check that a row exposes its
   action button by role with the lobby name in the accessible name.

## Done when

- Rows show seats, status, map, tags, VP and age at a glance, in our style, on desktop and narrow widths.
- No behaviour change; tests green; no text below 12 px.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/network
npx vitest --run src/domains/network src/styles
npm run build
```

## Out of scope

- Filtering / tab logic (T-0475). Home screen (T-0472). Lobby room (T-0474).
