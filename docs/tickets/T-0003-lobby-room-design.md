---
id: T-0003
title: Turn the first setup step into a proper lobby room
status: done
owner: orchestrator
scope: frontend
created: 2026-12-02
---

## Goal

After creating or joining a lobby the player is in a room that looks like one: the lobby's name
on top, who hosts, how many seats are taken, every seat as a card (player, bot or an open seat
waiting for a friend), an invite panel that is easy to find, and the game settings on the side.
The host can remove a guest or turn an open seat into a bot with one click.

## Context

- Rules: `docs/rules/R44.md` §44.5a-44.5b.
- Files to read: `frontend/src/domains/setup/steps/Step_Players.tsx` + `.module.css`,
  `SeatBoard.tsx`, `frontend/src/domains/network/{setupSync,useLobby}.ts`.
- Depends on T-0002 (lobby name and host name in `LobbyView`).

## Steps

1. `frontend/src/domains/network/setupSync.ts` - lobby name, host name and listed flag in
   `useLobbyRole`.
2. `frontend/src/domains/setup/steps/Step_Players.tsx` + `.module.css` - header, seat cards with
   three states, invite panel, kick; solo (unlisted, no guests) keeps the invite panel compact.
3. `frontend/src/domains/setup/steps/Step_Players.test.tsx` - the cases below.

## Done when

- Header shows the lobby name, host and taken / human seats.
- An open seat reads as open and offers "Add bot" to the host only.
- A guest's card offers "Remove" to the host only; a guest sees neither.
- Existing labels used by E2E ("Choose factions", "Me vs. bots", "Number of players") stay.
- Card entrance reuses the current `cardIn` animation and respects reduced motion.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/setup src/domains/network
npx vitest --run src/domains/setup src/domains/network
npm run e2e
```

## Out of scope

- Faction and color steps, drafts ("Soon" options), lobby chat, backend.

## Result

- Changed as listed in Steps. The seat hint now says the first speaker is drawn at random.
- Found by E2E: a click made while a lobby request was on its way was undone by the answer (for
  example "Choose factions" right after opening the lobby). `setupSync.ts` now puts later local
  changes back on top (`rebase`); `setupSyncRace.test.tsx` fails on the old behaviour.
- QA: as in T-0002.
