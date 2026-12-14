---
id: T-0536
title: Milty draft in the lobby - Slices / Factions / Positions tabs, order strip, bans, picks, live map, start
status: open
owner: builder
scope: frontend
created: 2026-12-14
---

## Goal

In a Milty lobby everyone sees the accepted slices, the faction pool and the map from the moment they join. Seats fill
as people join; the host can set seats to bots and presses "Start draft" once all six are filled. Then the order strip
on top shows the draft order and whose turn it is (ban round first when bans are on, then the snake). On your turn you
ban a faction, or pick a slice (Slices tab), a faction (Factions tab, through the faction preview window) or a position
(Positions tab, 1 = Speaker, or by clicking a home on the map). Taken things show who took them. The seat list shows
each seat's slice, faction and position; the map on the right fills in each seat's slice around its home as soon as
it has both slice and position. When the draft is complete the host starts the game as usual.

## Context

- Rules: `docs/rules/R44.md` §44.5d (T-0530) - start condition, ban round, snake, kinds, position -> home, host picks
  for an absent player, bots act at once.
- API (T-0534): lobby view `milty` (slices with values / features, factions, bans, picks, order, current turn, phase)
  and `miltyMap`; `POST /lobby/milty/start`, `/lobby/milty/ban`, `/lobby/milty/pick`. Lobby polling every 1 s
  (`frontend/src/domains/network/useLobby.ts:116-121`); sync model `frontend/src/domains/network/setupSync.ts`.
- Draft table ready for this: `frontend/src/domains/setup/room/DraftTable.tsx:1-35` (slots `orderStrip`, `seats`,
  `tabs`, `map`, `side`; "Milty adds Slices/Positions"), `frontend/src/domains/setup/room/LobbyRoom.tsx:284-410`
  (Factions tab `:329-357`, map `:358-373`), `SeatRow.tsx:5-6` (reserved slice field), `SeatBoard.tsx` (map, home
  corners `:18-25`, `onPickSeat`), `FactionBoard.tsx` + `factionBoard.ts` (tiles, taken marks), faction preview
  `frontend/src/domains/setup/preview/FactionPreviewModal.tsx` (`onPick`, `seatLabel`).
- Slice cards and mini map from T-0535: `frontend/src/domains/setup/creator/SliceCard.tsx`, `SliceMiniMap.tsx`
  (reuse, add a "taken by" state and a pick action). Tile art: `frontend/src/entities/lookup/systems.ts:9`.
- Start blockers today: `useLobbyRoom.ts` `computeStartBlockers` (`:118-140`) - add "draft not complete" for Milty.
- UI rules (AGENTS.md): reuse components; large chips; a choice on the map is a click on the map; `getByRole`.

## Steps

1. `+frontend/src/domains/setup/room/milty/miltyView.ts` - pure: from the lobby view + my seat -> phase label, order
   strip items (seat, label, colour, current, done), what I may do now (`ban` | `pick` kinds left | nothing), per slice
   / faction / position the taker, seat summaries; unit tests `+frontend/src/domains/setup/room/milty/miltyView.test.ts`.
2. `+frontend/src/domains/setup/room/milty/OrderStrip.tsx` - phase + order chips + "Your turn: ban a faction / pick a
   slice, faction or position" line; host "Start draft" button (disabled with the reason until 6 seats are filled).
3. `+frontend/src/domains/setup/room/milty/SlicesTab.tsx` (slice cards with pick when legal), `+PositionsTab.tsx` (six
   large chips, 1 = Speaker, taker shown). Factions tab reuses `FactionBoard` with the Milty pool: banned marked,
   taken marked, the preview window's action = "Ban" during the ban round and "Choose" in the snake.
4. `frontend/src/domains/setup/room/LobbyRoom.tsx` - for `lobbyType === "milty"`: order strip, tabs Slices / Factions /
   Positions, map = `SeatBoard` showing `miltyMap` tiles (extend it with an optional tile layer; home click = position
   pick when legal), seat rows show slice letter + faction + position; seat home position / faction / speaker controls
   hidden (the draft decides them); colour and name stay.
5. `frontend/src/domains/setup/room/SeatRow.tsx`, `SeatBoard.tsx`, `useLobbyRoom.ts` - the slice field, tile layer,
   Milty start blocker.
6. Tests: `frontend/src/domains/setup/room/LobbyRoom.test.tsx` (Milty: before start everyone sees slices / factions,
   Start draft disabled with an empty seat; guest on turn picks a slice -> POST pick; not on turn -> pick controls
   disabled; ban round shows "Ban"; positions tab marks Speaker; draft done -> Start game enabled for the host); e2e
   `+frontend/e2e/milty-draft.e2e.ts` - host creates a Milty lobby with 5 bots, generates, accepts, starts the draft,
   makes its three picks, starts the game, the board shows the drafted factions.

## Done when

- A Milty lobby can be played from accept to a started game in the browser, with bots and with a second human.
- Taken / banned items can't be chosen; the order strip always shows whose turn it is.
- Tests above green; `npm run e2e` green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/setup e2e
npx vitest --run src/domains/setup
npm run e2e
```

## Out of scope

- Backend (T-0534), creator and preview (T-0535), visual design (T-0537).
- Undo, timers, colour draft, a bots-only lobby type.
