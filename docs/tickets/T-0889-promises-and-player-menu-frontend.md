---
id: T-0889
title: Click a player's portrait to talk, trade, promise or ask for a boost; promise cards and proposals on screen
status: open
owner: builder
scope: frontend
created: 2026-12-23
---

## Goal

Everything two players can settle starts in one place: a click on the other player's portrait. A promise lies beside the promissory notes and says "Not binding".
A proposal in the chat has Agree, Decline and Change.

## Context

- Spec: `docs/plans/promises-and-deals.md` sections 1 to 4. Backend: T-0888. User decisions 2026-12-23.
- **Portrait menu**: Message, Trade, Promise, Ask for a boost. Today a click on a seat jumps to the player's area and Shift + click to the home system (`GameScreen/Seats.tsx:65`). The click opens
  the menu now; the jump becomes an entry of it ("Show their area"), Shift + click stays. Own portrait: as today.
  - Trade: `setTransactionOpen` (`TurnControls/useTurnActions.ts:50`) has no partner; `openTable(me, partner)` is called inside `TransactionModal.tsx:94`. Open it with the partner chosen.
  - Message: `ChatPanel.tsx:125` keeps the whisper target in its own state; it needs a way to be set from outside (`useAppStore.setChatOpen` opens the panel).
  - Ask for a boost: `BoostsButton.tsx:123` keeps its open state to itself; open it filtered to this player.
  - One small signal in `appStore` for all of them, not three.
- **Promise form**: text, ready-made texts the player can edit (commodity refresh, a vote, not attacking, handing over commodities), debt in trade goods and commodities, "Public" (default) or "Private". It says in one
  line that the game remembers the promise and does not enforce it.
- **Promise card** beside the notes in play: `PlayerCardShared/ObjectivesRack.tsx:179` draws the notes for every player's panel. The promise is its own small component in the same size, clearly not a note, with "Not binding".
  The holder gets "Kept" and "Broken" (with "show the text to everyone" for a private one); the giver sees what they promised and to whom. Others see a public one in full and a private one only as "Private deal".
- **Proposal** in `frontend/src/domains/chat/ChatPanel.tsx`: compose "I give / You give", three answers, the state (open, agreed, declined, replaced, no longer possible). Agree opens the filled-in transaction.
- From T-0888: list open proposals from `gameState.proposals` in web-data, not only from the chat. The message can be gone (500 newer ones, or a loaded bug report) while the proposal is still open and counts towards the
  limit of 5 per pair. `give` / `get` are missing there when a private proposal belongs to two other players. `gameState.promises` has no TypeScript type yet. Components may be proposed at any time; a refused Agree leaves the proposal open.
- `DebtTokens.tsx` stays the display of debt. Player lists are large clickable chips; no planet lists. Texts without icons (T-0876). Desktop only.
- The look of the transaction belongs to T-0866, which follows and takes over the parts made here. Use `frontend/src/ds/` parts, ARIA roles, 12 px floor, layers from `zIndexVariables.css`.

## Steps

1. `GameScreen/Seats.tsx`, `+GameScreen/PlayerMenu.tsx`, `frontend/src/state/appStore.ts`, and the three targets above.
2. `+frontend/src/domains/player/components/PromiseCard/PromiseCard.tsx`, `PlayerCardShared/ObjectivesRack.tsx`, the promise form, the requests in `frontend/src/api/`.
3. `frontend/src/domains/chat/ChatPanel.tsx` and its types in `frontend/src/api/boardQueries.ts`.
4. Tests by role for every part; tutorial targets that point at a seat still work.
5. `+frontend/e2e/promises.e2e.ts`: two seats: propose, change, agree, both Ready, keep; a private promise that the third seat cannot read.

## Done when

- From a portrait each of the four things opens for that player with one more click; the keyboard reaches the menu and Escape closes it.
- A promise given to me stands beside my notes and cannot be taken for one. Kept and Broken work and the others see what the spec allows.
- A proposal can go back and forth and ends in promises plus a filled-in transaction, without typing anything twice.
- Undo by the other side while my panel is open shows the new state, not an error.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src e2e
npx vitest --run src/domains/game-shell src/domains/chat src/domains/player src/api src/state
npm run build
npx playwright test e2e/promises.e2e.ts e2e/network-game.e2e.ts
```

## Out of scope

- Backend changes; a missing field goes back to T-0888.
- The transaction window itself (T-0866) and the content of the Boosts panel (T-0890).
