---
id: T-0866
title: Transaction rebuilt - pick a player by portrait card, then a clear give / get table with small real cards
status: open
owner: designer
scope: frontend
created: 2026-12-21
---

## Goal

Trading is one window over the gently dimmed board, not a full screen. First you see the players as large portrait cards
with what they have and whether you can trade with them. You click one, and the same window shows "You give" and "You get"
side by side, with small cards that look like cards. It is clear at a glance who gives what and who is ready.

## Context

- Spec: `docs/plans/ui-refactor.md`, decisions 13-46; behaviour: `docs/plans/trades-rework.md`; rules: `docs/rules/R47.md`
  §47.1c and §47.3. Look: style D as it stands in the merged game screen (T-0867).
- Worktree `..\pax-game-screen-proto`, branch `ui-refactor`. The user judges the running game before tests and reviews.
- References, local and git-ignored, never committed or copied as art:
  - Players: `fuzz_reports/ui-refactor/ref-user-trades-players.jpg` (tionline.app). The user wants the choice of partner
    roughly like this, with our portraits, made nicer in style D and **not full screen**.
  - Table: `fuzz_reports/prototype_game_screen/b-transaction.png` in the worktree. Its structure is right, its cards are far
    too big: they print full rules text and lore. The transaction of the style D prototype (`TradeD.tsx`) was rejected.
- Portraits are for the player choice. In the give / get table a small head beside each name is enough, and cards carry no
  faction art (decisions 15, 19, 45).
- Player card facts, all in the client today: name in the player's colour, trade goods, commodities x / max, number of
  promissory notes, relic fragments. State comes from `noteFor` in `TransactionModal.tsx`: at the table, already traded this
  turn / this agenda, only promises possible (not a neighbour). An offer waiting for you stands out most.
- Code in `frontend/src/domains/game-shell/components/TurnControls/`: `TransactionModal.tsx` (player choice, state, debt
  ledger), `TradingTable.tsx` (both columns, `TradingFooter`), `transactionItems.tsx` (`TradeCard`), `TransactionModal.module.css`.
  Keep the request guard and stale lock (`useTableGuard`, T-0751) and the `tableStamp` on Ready.
- The table also opens from `frontend/src/domains/agenda/CouncilWindow.tsx`, `frontend/src/domains/strategy/cards/Trade.tsx`
  and `frontend/src/domains/offers/TransactionOfferPrompt.tsx`; it is the same component in every place.
- Card look to share: `frontend/src/domains/game-shell/components/BottomHandDock/HandCard.tsx`; full text in the same info bar
  as in the hand, on hover, focus or click.
- **Debt is a main part of the table (user, 2026-12-22)**: you promise what you do not have now, or deal with a player who is not
  your neighbour. One clearly named Debt section in **both** columns, with trade goods and commodities, shown as debt tokens in
  the giver's colour. It is always there and never limited by what the giver owns. With a non-neighbour it is the main content,
  not an empty table with a note.
  - Today two controls do this: "Promised for later" (`promisedTg`, `promisedCommodities`, both columns) and "Debt tokens"
    (`debtTokens`, own column only, counted as trade goods: `src/core/transaction_table.py:467-471`). The Debt section writes the
    promise fields. A bot or an old save may still place `debtTokens`: show them there too and let the player clear them.
- **Promises have a text (user, 2026-12-23)**, `docs/plans/promises-and-deals.md`, built in T-0888 and T-0889: a debt in the table can carry a
  promise with its own words, public (default) or private, and a promise may stand without any debt. The Debt section shows the text, "Not binding" and whether it is
  private; the ready-made texts are one click away. A table opened from an accepted proposal comes filled in and is recognisable as that deal.
  The parts made by T-0889 (promise card, form, proposal in the chat, portrait menu) are plain: they get their look here, so that transaction, promise and proposal read as one thing.
  A window opened from a portrait starts with that partner chosen.
- **Trade card and wash are a main case (user, 2026-12-22)**, rules `docs/rules/R47.md` §47.4, code
  `frontend/src/domains/strategy/cards/Trade.tsx` and the `tradeHolder` / `tradePartner` / `wash` / `prefilled` parts of
  `TradingTable.tsx`:
  - The holder offers the free Trade secondary; the other player gives a price: debt, components or a wash with a discount.
  - Both players must see the wash as numbers before Ready: who gives how many commodities, who gives how many trade goods, and
    that it happens after replenishing and is not binding. With a non-neighbour only debt is possible.
  - After replenishing, the table opens filled in with the deal; it must be recognisable as that deal, and both confirm it.
  - In Trade the holder picks players for free or negotiates with several in turn; it is clear who has a deal and who is free.
- Portrait files are large (up to 1792x2400) and faces sit at different heights; a faction without a portrait falls back to its
  emblem. Reuse what T-0867 built for the player list.
- Tutorial targets `transaction-table`, `transaction-side`, `transaction-ready` (`frontend/src/domains/tutorial/targets.ts:107-110`)
  move to the new parts.
- Hard limits: `docs/UI_DECISIONS.md`, `frontend/src/ds/STYLE.md`, layers only from `frontend/src/styles/zIndexVariables.css`,
  12 px font floor, ARIA-role tests, no backend or request changes. Planets are picked on the map, never from a list.

## Steps

1. Look once in the running game, without saved shots: choosing a player, empty table, full table, incoming offer, trade in the council, a debt-only table with a
   non-neighbour, and Trade: negotiating, a wash with a discount, the filled-in table after replenishing.
2. Player choice and give / get table in one window, with an obvious way back to the players. The old look is deleted.
3. Less text: the long explanation on top goes; a rule is said where it matters, in a few words (for example on a player you can
   only make promises to).
4. The debt ledger (who owes whom, Return) stays reachable from the window without filling it.
5. One final set of shots (`docs/tickets/README.md`, `### Screenshots`). The other states, also 2 and 8 players, many notes, relics, fragments, captured units, deal terms and a requested note
   the giver does not hold, are checked by tests or one look. The orchestrator starts the game and the user judges it.
6. After the yes: tests and selectors, and `+frontend/e2e/trades.e2e.ts` (two seats: request a note, counter-offer, both
   Ready; debt with a non-neighbour; a Trade wash from the deal to the exchange).

## Done when

- The user accepts the window in the running game.
- The window leaves the top bar, players, activity and hand dock visible at 2560x1440 and 1920x1080.
- For every player it is clear what they have and whether you can trade with them, only promise, or have already traded.
- Every tradeable item is a recognisable small card or token; its full text is reachable by mouse and keyboard.
- An ordinary deal (trade goods, commodities, promises, one note each way) needs no scrolling at 2560x1440 and 1920x1080.
- Debt can be offered and asked for in both columns, with any player and with nothing in stock, and is clearly not binding.
- A promise with a text, public and private, can be added, read and taken back in the table; the user accepts the look of the promise card and of the proposal in the chat.
- A Trade deal, a wash with a discount included, can be agreed and finished without reading an explanation.
- It is clear who is Ready. The partner's hand stays hidden.
- Rare items (relics, fragments, action cards, planets, captured units, deal terms) appear only when they can be traded now.
- The same table works from the action phase, the council, the Trade card and an incoming offer.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src
npx vitest --run src
npm run build
npx playwright test e2e/window-slots.e2e.ts e2e/trades.e2e.ts
```

## Out of scope

- Trade rules, requests, limits and bots (T-0864, T-0888), the hand dock, the chat apart from proposals, other windows.
