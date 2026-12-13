---
id: T-0474
title: One-screen lobby room layout with portrait faction picker, colour and seat popovers, and chat
status: open
owner: designer
scope: frontend
created: 2026-12-13
---

## Goal

After creating or joining a lobby, players land in one room screen, in our own style:
- **Top bar:** the lobby name (editable by the host), host, Listed/Invite only, copy invite link, Leave.
- **Left column:** the host's settings, laid out as segmented chips:
  - Players
  - Points 10/12/14
  - Speaker
  - Undo
  - Time limit preset, with Custom fields
  - Faction pool ("All N factions · Choose")
  - Draw two
  - PAX and shard copies
  - Map choice and preview
- **Centre:** "Players around the table". One row per seat: position chip, name, Host/You/Bot badge, faction
  plate with portrait art, colour swatch, and "Add bot" on open seats. Below the rows sits a big Start button
  with the blocker text under it.
- **Right column:** the lobby chat with system lines.

Clicking your faction plate opens a large picker modal. The left side is a grid of faction cards: portrait,
symbol, name, ability names and complexity pips. The right side keeps today's rich preview: portrait stage,
quote with author, lore, and the full `FactionSummary`. With draw two on, the grid shows only your two
offers, as large cards. Colour and position open small popovers anchored to the row. The colour popover shows
the unit-sprite preview.

## Context

- Visual reference: `docs/tickets/ref/TIONLINE_REFERENCE.md` - read it first, especially "Lead with our strengths": take tionline.app's information layout, not its look; our faction portraits, quotes/lore and existing UI lead (user decision 2026-12-13). You may view https://tionline.app/ read-only in the browser tools; never create lobbies or log in.
- Logic comes from T-0473: `frontend/src/domains/setup/room/useLobbyRoom.ts`, `useLobbyChat.ts`,
  `lobbySettings.ts`. Do not re-implement state.
- Reuse, do not rebuild (user wants the portraits, quotes and lore kept):
  `FactionPortraitLayer`, `FactionHeader` (quote + author), `FactionLore`
  (`frontend/src/domains/setup/FactionBackdrop.tsx:62,227-239,400-401`; used today at
  `steps/Step_Faction.tsx:382-388`), `FactionSummary` (`frontend/src/domains/setup/FactionSummary.tsx`),
  search + grouping from `Step_Faction.tsx:107-116,462-466` and `factionVariants.ts:197-219`, colour palette
  and sprite preview from `steps/Step_SeatColor.tsx:42-54,107-152`, `SeatBoard`
  (`steps/SeatBoard.tsx`) for the position popover, `ChatPanel` (`frontend/src/domains/chat/ChatPanel.tsx`)
  for the chat column (pass the lobby chat source in, do not fork it), `PaxBadge` / invite panel from
  `steps/Step_Players.tsx:419-455,661-690`.
- Conventions (`AGENTS.md`): the DS is `frontend/src/ds/`; tests query by role; lists of choices are big
  clickable chips; z-layers only from `frontend/src/styles/zIndexVariables.css`; 12 px floor
  (`frontend/src/styles/minFontSize.test.ts`). Style: Ambroise Firmin / Handel Gothic, orange→gold accent,
  dark DS surfaces. Take the layout idea from tionline.app, not its look.
- Guest view: settings read-only (shown, not hidden), only own row editable.
- Depends on T-0473 (hook) and T-0472 being finished first (one designer at a time).

## Steps

1. `+frontend/src/domains/setup/room/LobbyRoom.tsx` + `+LobbyRoom.module.css` — 3-column grid (collapses to
   tabs Settings / Table / Chat under 1100 px).
2. `+frontend/src/domains/setup/room/SettingsColumn.tsx`, `+SeatRow.tsx`, `+FactionPickerModal.tsx`,
   `+ColourPopover.tsx`, `+SeatPopover.tsx`, `+FactionPoolModal.tsx` (+ css modules) — built on the reused
   components above.
3. `frontend/src/domains/setup/SetupWizard.tsx` — render `LobbyRoom` instead of the 3 steps. Keep the
   submit → `GameIntro` → `/game` path. Remove `steps/Step_Faction.tsx` / `Step_SeatColor.tsx` /
   `Step_Players.tsx` from the flow only after their reused pieces are imported from the room, and delete
   dead step files plus their tests in the same change.
4. `+frontend/src/domains/setup/room/LobbyRoom.test.tsx` — by role: host sees enabled settings radios, a
   guest sees them disabled; opening "Faction for seat 1" shows a dialog with faction cards and the quote;
   with draw two only 2 cards; Start disabled with the blocker text in a `status` region.
5. `frontend/e2e` — update any spec that walks the old 3 steps (`npm run e2e` uses its own ports).

## Done when

- Creating a lobby → one room screen. Everything above is editable in place, and guests see changes live.
- The faction picker keeps the portrait, quote, lore and full summary. Draw two shows two big cards.
- Old step components are no longer in the flow. No text below 12 px, no window over the top bar.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/setup src/domains/chat
npx vitest --run src/domains/setup src/domains/chat src/styles
npm run build
npm run e2e
```

## Out of scope

- State/logic changes (back to T-0473 if the hook is missing something).
- Lobby browser and home screen (T-0472, T-0475, T-0476).
- Backend.
