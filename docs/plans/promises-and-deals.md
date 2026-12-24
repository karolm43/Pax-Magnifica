# Promises and table talk - promise cards, private deals, proposals in the chat

Status: AGREED with the user (2026-12-23, Q16-Q18 and Q20). Tickets: T-0888 (engine), T-0889
(screens), then T-0866 (transaction window).

## Problem

At a real table players agree on things freely. Here an agreement must be a transaction or a boost. Debt tokens
exist (`docs/rules/R47.md` 47.3) but are only a number of trade goods or commodities: nobody can see what a debt is
for, and a promise such as "I will not attack you this round" has no place at all.

## Rules frame

- `docs/rules_tirules/R_deals.md`: players may make deals at any time, also with non-neighbours. A deal whose terms
  cannot be resolved immediately is non-binding. A promise card is always non-binding: the engine remembers it and
  never enforces it. Binding terms stay as they are (R47 47.7).
- A promise card is a table aid, not a TI4 component. It is not a promissory note: it does not count towards the
  limit of one note per transaction and no card or objective sees it.
- `docs/rules/R47.md` gets its own section for promise cards and proposals before any code.

## Solution

### 1. Promise card

1. Written by the player who promises and given to one other player, in any phase and turn, neighbour or not.
2. Holds: from, to, own text, and optionally debt tokens (trade goods, commodities). Text alone is enough.
3. Ready-made texts the player can edit: commodity refresh, a vote, not attacking, handing over commodities.
4. The holder sees it beside their promissory notes, with a different look and the words "Not binding".
5. The giver sees what they have promised and to whom.
6. Debt given without a text works as today.

### 2. Public and private

1. The giver chooses for each promise or proposal: public (default) or private.
2. Public: everyone sees the text and the debt.
3. Private: only the two players see the text, the amounts and the negotiation. The others see only that the two
   have a private deal, like a whisper today (R47 47.6).
4. Components that change hands in a transaction stay as public as they are today.
5. Private content must not leak through web-data, Activity, WebSocket messages or error texts. A server test
   checks it for a third player and for a spectator.

### 3. How a promise ends

1. Only the holder closes it. "Kept" returns the debt tokens to the giver; "Broken" is reported in Activity.
2. A private promise marked as broken does not reveal its text unless the holder chooses to.
3. The game punishes nobody.
4. Debt tokens returned by hand pay loose debt first, then the oldest open promise (user decision 2026-12-24).

### 4. Talking and proposing

1. A click on a player's portrait opens one place with: Message, Trade, Promise, Ask for a boost.
2. A chat proposal, "I give ... / You give ...", has Agree, Decline and Change. Change sends a counter-proposal.
3. On Agree, promises are created at once. Whatever can be exchanged now opens as a filled-in transaction that both
   still confirm; the transaction rules do not change (R47 47.1, 47.1c).
4. A proposal that is no longer possible says so when somebody clicks Agree; nothing is half-done.
5. The Trade card deal for the free secondary and the wash keep their own flow (R47 47.4).
6. At most 5 open proposals between two players (user decision 2026-12-24).
7. At most 10 promises in one proposal (user decision 2026-12-24).

### 5. Bots

Bots do not write promises or proposals. A bot judges a proposal like a transaction table: a promise is worth 0
(R47 47.1c).

## Implementation notes

- Debt lives in `GameState.debt_tokens` (`core/debt.py`); the chat lives outside the game state and Undo does not
  touch it (`core/chat.py`). Promises belong to the game state. An accepted proposal must stay consistent with the
  promise when a step is undone.
- `web_players.py:668` sends debt to every viewer today; private amounts need a per-viewer view.
- Existing pieces to reuse: `transaction_table.py` promise rows, `ChatPanel`, `DebtTokens`, `PromissoryNote` chip.
- Old saves without promises load unchanged.
- The logic comes before T-0866 (the new transaction window), so its Debt section has a place for the text. T-0866
  is updated when the tickets are cut.

## Testing decisions

- Core: give, keep, break, privacy per viewer, old save, Undo.
- API: actor guard on every new endpoint; a third player never receives private content.
- Activity: an entry for given, kept and broken, in a public and a private version.
- Frontend by ARIA role; one two-seat e2e: propose, change, agree, keep.

## Out of scope

- Voice chat and a Discord link (user decision 2026-12-23: not now).
- Enforcing promises, reputation scores, automatic reminders.
