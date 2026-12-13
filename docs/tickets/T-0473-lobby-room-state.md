---
id: T-0473
title: One-screen lobby room - state, settings and start gating
status: open
owner: builder
scope: frontend
created: 2026-12-13
---

## Goal

The data layer for a one-screen lobby room that replaces the 3-step wizard (Players → Faction → Colour).
Every seat's faction, colour and table position, plus all host settings, are editable from one place. Each
guest edits only their own seat, live. The host's Start button says exactly what is still missing. New
settings: VP 10/12/14, first speaker (Random or a seat), undo policy, time-limit preset, random faction pool,
"draw two, pick one".

## Context

- Today: steps `frontend/src/domains/setup/setupSteps.ts:57-61`, wizard `SetupWizard.tsx:97-101,216-256,291-302`,
  store `useSetupStore.ts` (players `:47-52`, map `:285`, seat factions `:267-279`, presets `:472-483`,
  request builder `:714-768`), sync `frontend/src/domains/network/setupSync.ts:24-38,93-95,374-390`.
  Random faction slots are resolved in `steps/Step_SeatColor.tsx:120-123`. Move that into the store so the
  room can call it.
- Backend contracts from: T-0467 (`vps_to_win`, `speaker_index`), T-0468 (`undo_policy`), T-0469
  (`factionPool`, `drawTwo`, `factionOffers`, `POST /lobby/deal-factions`), T-0470 (`/lobby/chat`,
  `chat_seq`). Existing `chess_clock{total_minutes,increment_seconds}` in `NewGameRequest` has no UI today.
- Time presets (user decision 2026-12-13): Off / Blitz 60 min + 30 s / Standard 120 + 60 s /
  Relaxed 240 + 120 s / Custom (minutes 1-1440, increment 0-3600 s). Undo: Everyone / Host only / Off.
- Keleres + pool constraint: `docs/rules/R28.md`, `docs/rules/R62.md:386` (backend validates; the UI only
  mirrors the error text).
- Start gating messages (host): "Seats 2 and 5 need a player or a bot", "Anna has not picked a faction yet"
  (draw two), "Two seats use the same colour". Bots: with draw two on, a bot seat takes its first offer.

## Steps

1. `+frontend/src/domains/setup/room/lobbySettings.ts` — types + constants: VP options, `TIME_PRESETS`,
   `UNDO_POLICIES`, defaults (10, Random, everyone, Off).
2. `frontend/src/domains/setup/useSetupStore.ts` — settings slice (vps, speakerIndex, undoPolicy, clock,
   factionPool, drawTwo); `resolveRandomFactions(pool)` moved from `Step_SeatColor.tsx`; the request builder
   sends `vps_to_win`, `speaker_index`, `undo_policy`, `chess_clock` (omitted when Off).
3. `frontend/src/domains/network/setupSync.ts` — host-only fields for the new settings; read
   `factionOffers`; a guest's faction pick is limited to its offer.
4. `+frontend/src/domains/setup/room/useLobbyRoom.ts` — one hook the room UI renders from: seats (owner,
   control, faction, colour, position, offer), settings + setters (host only), `deal()`, `startBlockers:
   string[]`, `canStart`, `start()` (the current submit path).
5. `+frontend/src/domains/setup/room/useLobbyChat.ts` — polls `/lobby/chat?after=` when `chat_seq` grows;
   `send(text)`; formats system `code`s into English lines.
6. Tests: `+frontend/src/domains/setup/room/useLobbyRoom.test.ts` (blockers, guest cannot edit another
   seat, draw-two pick limited to the offer, bot takes first offer, request body carries the new fields);
   `frontend/src/domains/setup/useSetupStore.test.ts` (random resolution honours the pool).

## Done when

- `useLobbyRoom` exposes everything the room needs. The old steps still work until T-0474 swaps the UI.
- The request to `/game/new` carries VP, speaker, undo policy and clock exactly as chosen.
- Unit tests above are green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/setup src/domains/network
npx vitest --run src/domains/setup src/domains/network
```

## Out of scope

- Any layout, CSS or new visual component (T-0474).
- Milty draft, players-build map, galactic events, 7-8 players.
- Backend files.
