---
id: T-0527
title: Lobby as a draft table - seats left, tabbed centre (Factions board), fixed map right; preview -> pick
status: open
owner: builder
scope: frontend
created: 2026-12-14
---

## Goal

The lobby becomes a draft table that the Milty draft (next block) can fill without another rebuild. Left: a narrow
seat list where each seat shows what it has chosen so far (colour, faction, map position, speaker mark; later slice).
Centre: tabs - today only "Factions", a board of portrait tiles of every faction available for this game; Milty will
add "Slices" and "Positions". Right: a fixed, large map preview (the existing seat board) that shows the chosen map,
the seats' home positions and the speaker; settings and chat sit in tabs under it. Top: a slot for the pick-order
strip (empty and hidden in Standard). Clicking a faction tile opens the big preview window (T-0525/T-0526) where the
player chooses it for the active seat: a guest always for their own seat, the host for the seat selected in the seat
list (own seat by default; bots too). Taken factions show who took them and cannot be chosen again. With draw two
live, the board shows only the active seat's two dealt offers. The old picker modal is removed.

## Context

- User decisions 2026-12-14: lobby + preview now, Milty draft next block; draft-table layout = tabs in the centre +
  fixed map on the right + pick-order strip on top; seats as a narrow list on the left with each seat's picks;
  settings and chat under the map.
- Milty draft shape (for slot names only - no draft rules in this ticket): each player, in snake order, picks one
  faction, one slice and one table position (position 1 = speaker). Source of the rules will be written into
  `docs/rules/` in the Milty block before any draft code.
- Lobby today: `frontend/src/domains/setup/room/LobbyRoom.tsx:248-326` (three columns; `SeatRow onOpenFaction`
  `:276`; `<FactionPickerModal>` `:317-326`); seat faction plate button `SeatRow.tsx:161-166`
  (`aria-label="Faction for seat N: ..."`, disabled when `!seat.canEdit`).
- Map preview today lives inside settings: `frontend/src/domains/setup/room/SettingsColumn.tsx:388-399`
  (`<SeatBoard slots activeIndex onPickSeat={(seat) => room.pickSeatPosition(...)} seatFactions factionName>` + hint
  "click a seat to move your home position there"); map mode choice `:104-121,330-387`; speaker chips `:192-210`
  (`room.setSpeakerIndex`). `SeatBoard.tsx` is the component to move to the right column (it becomes the Milty
  "Positions" target later).
- Room hook: `frontend/src/domains/setup/room/useLobbyRoom.ts` - `LobbySeat` (`:36-52`, `offers` per seat),
  `pickFaction(index, factionId) => boolean` (`:219`), `rollRandomFactions` (`:224`), `factionPool` (`:246`),
  `offers` (`:260`), `applyBotOfferPicks` (`:82-97`), `computeStartBlockers` (`:118-140`), `pickSeatPosition`,
  `setSpeakerIndex`.
- Old picker pieces to move/reuse: `groupByExpansion` (`FactionPickerModal.tsx:155-161`), `cardSummary` (`:43-60`),
  complexity pips (`:34-41`), `CardPortrait` with `onError` fallback (`:63-84`), the Random behaviour (`:268`).
- Preview window: `frontend/src/domains/setup/preview/FactionPreviewModal.tsx` (T-0525): `order`, `takenBy`,
  `onPick`, `seatLabel`, `onNavigate`.
- T-0511 (lobby secret offers, before this ticket) may change how `offers` reach the client - read its result first.
- Tests to rewrite: `frontend/src/domains/setup/room/LobbyRoom.test.tsx:178-223` (guest only own seat, pick Sol,
  draw-two two offers); e2e: `frontend/e2e/fixtures.ts:96-107` (`startSoloGame`), `frontend/e2e/network-game.e2e.ts:52-62`.
- UI rules (AGENTS.md "Frontend conventions"): reuse components, big clickable chips for unavoidable lists,
  `getByRole` queries; planets/systems only via the map.

## Steps

1. `+frontend/src/domains/setup/room/DraftTable.tsx` (+ `+DraftTable.module.css`, structural grid only) - layout
   component with named slots `orderStrip?` (top, not rendered when absent), `seats` (left), `tabs: { id, label,
   content }[]` (centre, DS Tabs; tab list hidden when only one tab), `map` (right, top), `side` (right, under the
   map). Keyboard and ARIA from the DS Tabs.
2. `+frontend/src/domains/setup/room/factionBoard.ts` - pure: `buildFactionBoard({ factions, seats, activeSeat,
   drawTwo, offers, filter })` -> `{ groups: { expansion, tiles: { id, name, taken: { seatIndex, label, colour } | null,
   complexity, summary }[] }[], order: string[] }`; draw two live -> only the active seat's offers; filter by text and
   expansion. Unit tests in `+frontend/src/domains/setup/room/factionBoard.test.ts`.
3. `+frontend/src/domains/setup/room/FactionBoard.tsx` (+ `+FactionBoard.module.css`, structural only) - header
   "Choosing for: <seat label>", search + expansion filter chips (hidden with draw two), "Random faction" button (old
   Random behaviour), tiles as buttons named `<faction name>` (+ ", taken by <seat>") that open `FactionPreviewModal`
   with `onPick` bound to the active seat; preview-only (no `onPick`) when the viewer cannot edit the active seat.
4. `frontend/src/domains/setup/room/SeatRow.tsx` - compact row for the left list: seat colour, name, control
   (human/bot), faction plate (keeps `aria-label="Faction for seat N: ..."`), map position number, speaker mark, an
   empty "slice" field reserved for Milty (not rendered in Standard). Clicking a row (host) or the plate selects that
   seat as active; the plate opens the preview of its faction when set.
5. `frontend/src/domains/setup/room/SettingsColumn.tsx` - remove the map preview block (`:388-399`) from settings; the
   map mode choice and speaker chips stay in settings.
6. `frontend/src/domains/setup/room/LobbyRoom.tsx` - render `DraftTable`: `seats` = seat list + Start button,
   `tabs` = `[{ id: "factions", label: "Factions", content: <FactionBoard/> }]`, `map` = `SeatBoard` (same props as
   before, active index = active seat for the host, own seat for a guest), `side` = settings / chat tabs. Active seat
   state lives here. Keep start blockers and the existing under-1100 px fallback working (tabs Board / Seats / Map /
   Settings / Chat).
7. Remove `frontend/src/domains/setup/room/FactionPickerModal.tsx` and `.module.css` after moving the reused helpers.
8. Tests: `LobbyRoom.test.tsx` - guest picks own seat via tile -> preview -> `Choose for seat 2`; guest cannot pick for
   another seat; host selects a bot seat and picks for it; taken tile shows "Taken by"; draw two shows two tiles;
   Random; map preview still moves the home position; seat row shows faction + position + speaker.
   `+frontend/src/domains/setup/room/DraftTable.test.tsx` - one tab hides the tab list, two tabs switch, order strip
   only when given. `frontend/e2e/fixtures.ts` `startSoloGame` and `frontend/e2e/network-game.e2e.ts:52-62` use the
   board (tile -> dialog `Faction for seat N` -> `Choose for seat N`).

## Done when

- The lobby shows seats left, the faction board in the centre, the map with positions/speaker on the right, settings
  and chat under the map; every faction opens full screen; picking works for own seat (guest) and any seat (host);
  taken factions are marked; draw two shows only the dealt pair.
- `DraftTable` accepts more centre tabs and an order strip without changes (proved by its test).
- `FactionPickerModal` no longer exists; no import left.
- Tests above green; `npm run e2e` solo + network flows green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/setup e2e/fixtures.ts e2e/network-game.e2e.ts
npx vitest --run src/domains/setup
npm run e2e
```

## Out of scope

- Visual design of the table, board and columns (T-0528); preview window look (T-0526).
- Milty draft rules, slices, snake order, position draft (next block, rules first).
- Backend and `FactionPoolModal` behaviour.
