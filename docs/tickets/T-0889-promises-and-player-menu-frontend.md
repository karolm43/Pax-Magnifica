---
id: T-0889
title: Click a player's portrait to talk, trade, promise or ask for a boost; promise cards and proposals on screen
status: done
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

## Result

### Risk list

| What can break | Covered by |
|---|---|
| Tutorial targets on the seats column | `phasePanel` stays on the section and its edge tab; `Seats.test.tsx`, `src/domains/tutorial` tests |
| Escape in the menu also skips a pending decision | the menu is a layer of `useEscapeLayer`; `PlayerMenu.test.tsx` tests Escape and the focus, no test with a decision open |
| StrictMode or a double click sends a request twice | `TransactionModal.test.tsx` "once, also under StrictMode"; double click in `PlayerMenu.test.tsx`, `Proposals.test.tsx`, `PromiseCard.test.tsx` |
| Trade while the window is open already, or its view is stale | `TransactionModal.test.tsx` "waits for the fresh view" |
| Two uses in a row: message one player, then pick another target | `Proposals.test.tsx` "Message from the portrait menu" |
| Boosts filter stays on after closing the panel | `BoostsButton.test.tsx` "the button then opens everything again" |
| The other side undoes a step while the panel is open | `Proposals.test.tsx` "an Undo by the other side", `PromiseCard.test.tsx` "an undone promise" |
| Agree is refused | `Proposals.test.tsx` "a refused Agree" |
| The message is gone (500 newer, a loaded report), the proposal is open | `Proposals.test.tsx` "whose message is gone" |
| A third player reads a private deal | screen: `PromiseCard.test.tsx`, `Proposals.test.tsx`; everything the server sends to the third browser: `e2e/promises.e2e.ts`; projections: `tests/test_promises.py`, `tests/test_proposals.py` (T-0888) |
| A watcher, or a host without a seat, gets a menu or buttons | `PlayerMenu.test.tsx` "a watcher without a seat" |
| Change asks for something only the owner may offer | `Proposals.test.tsx` "Change leaves out" |
| Save and load, bots | no frontend state is saved; the bot's answer is a proposal state like any other (backend tests of T-0888). No own test |

### Anti-vacuity

Nine hunks were disabled together with the edit tool, the five test files run (18 failed, 49 passed), then all restored. First failing line of each:

- Seats, menu does not open: `PlayerMenu.test.tsx` - Unable to find role "menuitem" and name "Message" (7 tests)
- TransactionModal, no `pick`: "sits down with that player once" - expected [] to have a length of 1 but got +0
- BoostsButton, no filter: "opens the panel with that player's boosts only" - expect(element).not.toBeInTheDocument()
- PromiseCard, everybody is the holder: "read in full by a third player, without the buttons" - Found multiple elements with the role "button"
- ProposalCard, `gone` ignored: "an Undo by the other side closes it" - expect(element).not.toBeInTheDocument()
- ProposalCard, no transaction after Agree: expected null to deeply equal { partner: 'p2', topic: 'trade' }
- ProposalForm, no `askable`: "Change leaves out" - expected "spy" to be called with arguments
- ChatPanel, no whisper target: expect(element).toHaveAttribute("aria-pressed", "true")
- ChatPanel, no list of open proposals: Unable to find role "list" and name "Open proposals"
- PlayerDeckRow, no promise cards (added later, run on its own): "also lies in the player areas under the board" - Unable to find role "group" and name "Promises" (1 failed, 7 passed). A first attempt of this check stayed green because the edit and the run overlapped; repeated in sequence.

After restoring: all green, see QA.

### Changed files

- Signal: `state/appStore.ts` (`playerTalk`, `talkTo`, `endTalk`).
- Menu: `GameScreen/PlayerMenu.tsx`, `Seats.tsx`; targets `ChatPanel.tsx`, `TransactionModal.tsx`, `BoostsButton.tsx`.
- Promises: `player/components/PromiseCard/`, `PaxHoldings.tsx`, `PlayerCardDeck.tsx`, `deck/PlayerDeckRow.tsx`.
- Proposals: `chat/ProposalCard.tsx`, `ProposalForm.tsx`, `proposalSides.ts`, `ChatPanel.tsx`.
- Requests and types: `api/useDeals.ts`, `api/useBoardEditor.ts` (exports `post`), `api/boardQueries.ts`, `entities/data/types.ts`.
- Tests beside them, `e2e/promises.e2e.ts`.

Outside the listed scope, one or two lines each: `deck/PlayerDeckRow.tsx` (it draws the player areas under the board; without it promises were missing there) and `entities/data/types.ts` (`gameState.promises` had no type).

### QA

- `tsc`, `eslint src e2e`, `npm run build`: exit 0.
- `vitest` on the ticket's folders plus `tutorial`, `navigation`, `styles`: 1593 passed, 0 failed. After it only a comment in `PaxHoldings.tsx` changed.
- `pytest tests/test_proposals.py tests/test_promises.py`: 91 passed (no backend change).
- Playwright, ports 8110 / 5283, 3 runs (the limit): `promises.e2e.ts` red, red (mistakes in the scenario), then **passed**.
- **Red: `network-game.e2e.ts:209`** in all 3 runs, each time in the lobby at another line (guest's `goto`, seat 2 not shown, main menu not shown). The next test uses the same `joinTwoPlayerGame` and passed 3 times. Probably the cold dev server on a busy machine (97% CPU measured); not proven, not compared with the base commit.

Skipped: the whole vitest suite, screenshots at 2560x1440. The new screens were not judged by eye.

### Choices and open points

- Promise cards stand directly under the rack, not inside `ObjectivesRack`: the rack knows no player and is left out when empty. The other good way: a `playerId` prop on the rack at four call sites, one of them in `PlayerTab` (T-0918).
- The proposal window offers trade goods, commodities, a note, own relic fragments and promises. Relics, action cards, planets and captured units are shown but not offered there; the trading table has them.
- For T-0866: a table filled in by a proposal still says "Your Trade deal, filled in after replenishing" (`TradingTable.tsx`, `prefilled`), which is wrong for a proposal. Web-data does not tell the two apart.
- Kept and broken promises stay in the panel, dimmed, after the open ones.

### Attempt 2 - reviews

Must:

1. **Change sends only what the form shows.** Both sides take over trade goods, commodities, a note and promises; everything else is dropped and the form says so. On sending, a fragment no longer held and an asked note outside the partner's catalogue are left out too. `ProposalForm.tsx`.
2. **A minimized transaction window comes back** on Agree and Trade, also from behind another window: new `AppModal` prop `restore`. The promise and proposal forms use it too. `TransactionModal.restore.test.tsx` runs with the real `AppModal`.
3. **An open Change form follows the proposal**: answered, taken back or undone, it says so, locks its fields and cannot send.
4. **The author's way to the transaction**: "Open the transaction" on the agreed proposal, for both players, while their table is open. Nothing opens by itself. The workaround in `promises.e2e.ts` is gone.
5. **No second window from a talk**: `appStore.transactionWindows` counts the mounted `TransactionModal`s; a talk goes to an open one. The other direction is as before: with one window open, the Council's or the prompt's own button can still open another (T-0866).
6. **`playerTalk` ends with the game**: cleared when the game screen unmounts and when another game appears in place (`hooks/useOnNewGame.ts`), which also resets the whisper target and the draft. Web-data has no game id, so the seats (player and faction) decide: two saves with the same seats look like one game.

Should:

7. The second `talkTo` is gone; the test asserts that the talk still waits, then happens on a rerender.
8. A revealed private promise says one thing to a third player: the holder showed the text, not the amounts.
9. A new proposal follows the whisper target until a player is picked in the form; the partner stands in the title.
10. Bot: Trade, Ask for a boost and Show their area only (plan, section 5). A player out of the game: no menu. The engine removes them from `players`, so today they have no portrait; the `eliminated` check is a safeguard (web-data always sends `false`).
11. The boosts panel takes the focus; one Map of proposals; `useMyPlayerId` is gone. `useViewerSeat` alone gives a spectator somebody's seat, so it is used together with `useIsSpectator`. A host without a seat is now treated as the seat the board shows, as elsewhere in the UI.
12. Spectator tests for a promise and a proposal.

Anti-vacuity: 16 hunks broken with the edit tool, run, restored, each step on its own. 17 tests failed, 118 passed. First failing lines:

- 1: "sends nothing that the form does not show", "a fragment I no longer hold" - expected "spy" to be called with arguments
- 2: "comes back from its pill", "comes to the front" - Unable to find role "dialog" and name "Transaction"
- 3: "a Change being written stops" (taken back, undone) - Unable to find text /cannot change this proposal any more/
- 4: Unable to find role "button" and name "Open the transaction"
- 5: "opens no second one" - expected true to be false
- 6: "leaving the game forgets it" - expected { partner: 'p2', topic: 'promise' } to be null; "another game loaded in place" in `PlayerMenu.test.tsx` and `Proposals.test.tsx`
- 7: expected null to deeply equal { partner: 'p3', topic: 'trade' }
- 8: Unable to find text /showed the text to everyone, not the amounts/
- 9: stayed green at first (the form was opened with nobody chosen). Test corrected, then: Unable to find role "dialog" and name "Propose a deal to Cy"
- 10: expected [ 'Message', 'Trade', 'Promise', (2) ] to deeply equal [ 'Trade', 'Ask for a boost', (1) ]; eliminated: expected "spy" to be called with [ 'hacan' ]
- 11: expect(element).toHaveFocus()
- 12, promise: expected 2 groups to have a length of 1. The proposal's spectator test had no break of its own.

QA after restoring:

- `tsc`, `eslint src e2e`, `npm run build`: exit 0.
- `vitest` on the changed folders and every user of `AppModal` / `TransactionModal`: 2325 passed, 0 failed.
- **Playwright not run**: port 8130 was in use at both checks. `promises.e2e.ts` changed (step 4) and has not run since; its last green run was before this attempt.
- `network-game.e2e.ts:209` left to the orchestrator.

Also touched outside the first scope: `shared/ui/AppModal.tsx`, `hooks/useOnNewGame.ts`.

### Closing (orchestrator, 2026-12-25)

- Reviews on Muse Ember: round 1 both CHANGES_REQUESTED (a counter-proposal could send a planet the form did not show; a minimized transaction stayed hidden), round 2 both APPROVE.
- Playwright: promises.e2e.ts passed. network-game.e2e.ts: test 1 (:209) ran out of its 120 s once as the first test on a cold server, then passed twice in a row (96 s cold, 60 s warm) at 100% CPU; tests 2 and 3 passed. It is the load, not the game.
- tsc, eslint, build and 2325 vitest tests were run by the worker; the whole vitest suite and the full pytest run before the merge into main.
