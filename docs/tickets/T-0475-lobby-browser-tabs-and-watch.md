---
id: T-0475
title: Lobby browser tabs (Open / Your games / Watch), search, filters and read-only spectating
status: open
owner: builder
scope: frontend
created: 2026-12-13
---

## Goal

The Play screen gets three tabs with counts:
- **Open lobbies:** listed lobbies you can join.
- **Your games:** our saved games, with Load.
- **Watch:** running games on the network.

A search box filters by lobby, host or player name. A Filters popover narrows by free seats, VP target, map
kind and content tags (PoK, Thunder's Edge, PAX). Watch opens the game read-only. A "Spectating" pill sits in
the top bar, every action control is hidden or disabled, and a Leave button returns to the browser.

## Context

- Visual reference: `docs/tickets/ref/TIONLINE_REFERENCE.md` - read it first, especially "Lead with our strengths": take tionline.app's information layout, not its look; our faction portraits, quotes/lore and existing UI lead (user decision 2026-12-13). You may view https://tionline.app/ read-only in the browser tools; never create lobbies or log in.
- Browser today: `frontend/src/domains/network/LobbyBrowser.tsx` (layout `:1-9`, rows `:78-109`, own-lobby
  actions `:227-265`, create form `:333-391`, join by address `:454-484`), polling
  `frontend/src/domains/network/useLobby.ts:98-111`, navigation `lobbyNavigation.ts:34-42,70-74`, test
  `LobbyBrowser.test.tsx`.
- Saves list: `frontend/src/domains/network/LobbyScreens.tsx:18-88` (`describeSave`, `LoadGameModal`) and
  the menu's recent games (`frontend/src/pages/MainMenu.tsx:104-148`). Reuse the same data source.
- Backend from T-0471: listing fields `vps_to_win, map_kind, tags, round, phase, last_move_at, seats,
  spectators`, `POST /lobby/watch` → spectator token, `Identity.spectator`.
- Read-only game: the server already refuses every action for a seatless member. The UI must not offer
  them. Find the identity/`you` source the game shell reads (`frontend/src/state/appStore.ts`) and add
  `isSpectator`. Hide the hand, turn controls and decision windows behind it.
- Create panel (name, lobby name, Listed / Invite only, Solo vs bots) stays.
- Depends on T-0471. Must not touch `frontend/src/domains/setup/**` (T-0473/T-0474).

## Steps

1. `+frontend/src/domains/network/lobbyFilters.ts` — pure `filterListings(rows, {query, freeSeats, vps,
   mapKind, tags})` and tab partitioning (open / in game / own saves).
2. `frontend/src/domains/network/LobbyBrowser.tsx` — `tablist` with 3 tabs + counts, `searchbox`, Filters
   button + popover, Refresh. Watch rows call `POST /lobby/watch` then navigate to the game.
3. `frontend/src/domains/network/useLobby.ts` / `lobbyNavigation.ts` — watch join + storing the spectator
   token like a member token.
4. `frontend/src/state/appStore.ts` + the game-shell gate that renders hand / controls — `isSpectator` hides
   action UI. Add a top-bar "Spectating · Leave" pill (existing chip/button components).
5. Tests: `+frontend/src/domains/network/lobbyFilters.test.ts`; `LobbyBrowser.test.tsx` (tabs by role,
   search narrows rows, Watch button only on in-game rows); a game-shell test asserting no turn controls for a
   spectator.

## Done when

- Three tabs with live counts; search and filters work together; Your games loads a save.
- Watch enters a running game read-only, with no actionable control visible, and Leave returns to the browser.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/network src/state src/domains/game-shell
npx vitest --run src/domains/network src/state src/domains/game-shell
```

## Out of scope

- Row visual design (T-0476), home hero (T-0472).
- Backend. Accounts or friends.
