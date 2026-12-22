# Trades rework - full-screen Trades view, requests on the partner's side, promises as debt tokens

User decisions 2026-12-21. Reference look: the user's two screenshots of the TI online "Trades" screen (players row of
portrait cards with "OFFER WAITS" / "+ OFFER"; a transaction view with two columns "YOU GIVE" / "YOU GET").

## Problem

The current trade window (`TradingTable.tsx` 729 lines, `TransactionModal.tsx`, `transactionItems.tsx`,
`TransactionModal.module.css`) is hard to read and the user wants it replaced. A player can only place their own items;
there is no way to ask for something from the partner.

## Solution

1. **Trades view** - full screen over the map (map visible as dimmed background), opened by the existing Transaction
   button / `R` shortcut / agenda button. Top: a row of player portrait cards (you first): name, faction colour, TG,
   commodities x/max, promissory count, state badge ("OFFER WAITS", "READY", "ONE DEAL DONE"), `+ OFFER` on hover for
   players you may trade with; empty state "No trades yet".
2. **Transaction view** (pick a player): header "Transaction with <player>"; two columns:
   - **YOU GIVE** (your faction art): TG and commodities steppers (with "you have N"), **Promised for later - not
     binding** TG / commodities steppers, **Promissory notes - one at most**: your hand as real cards (click to
     place), plus the hook-gated extras that exist today (relics, fragments, action cards, secrets, planets, captured
     units, deal terms) in the same card style.
   - **YOU GET** (partner art): the same rows as a **request**: TG / commodities steppers ("they have N"), promises,
     and **Promissory notes - one at most - their hand is hidden**: the catalog of notes that partner could own (their
     generic notes in their colour + their faction notes), never their real hand.
   - Footer: summary line, `Ready` toggle (shows both Ready states), `Leave`.
3. **Edit rights** - both players may edit both columns (counter-offer). Any edit clears both Ready flags. The exchange
   runs when both are Ready. A player cannot Ready while their own side asks them to give a note they do not hold
   (clear error: "You do not hold <note> - remove it to continue"). Validation of every side happens against the giver
   at Ready / execute.
4. **Promised for later** = debt tokens (R47 §47.3): on exchange the promiser gives N debt tokens to the partner. They
   enforce nothing. ⚠️ ASSUMPTION - whether TG and commodity promises are separate debt kinds is settled by the rules
   check before T-0864 (default: one debt kind with a TG/commodity label).
5. Same component everywhere the table appears today: action phase, agenda phase (`CouncilWindow.tsx:272-295`), Trade
   primary step 3 (`domains/strategy/cards/Trade.tsx:113-125`), the auto prompt (`TransactionOfferPrompt.tsx`).

## Implementation decisions

- Backend keeps `transaction_table.py` (open / set_side / set_ready / close / execute) and adds editing the partner's
  side: `set_side(player, target_player, side)`; a requested note on the partner's side must be in the partner's
  catalog, not their hand (hand stays hidden; `GET /transactions/state` adds `partnerNoteCatalog`). `set_ready` rejects
  a player whose side holds a note they do not own.
- Promises: two ints per side (`promised_tg`, `promised_commodities`) turned into debt tokens in `_execute`.
- Bots (`src/engine/legal_social.py`, `transaction.bot_accepts`) judge the whole table as today; a request for a note
  the bot does not hold makes the bot remove it (counter-offer) instead of stalling.
- Activity: existing facts; a promise adds a `debt` fact.
- Rules: `docs/rules/R47.md` new §47.1c before code (T-0864).

## Testing decisions

- Backend: `tests/test_transaction.py` - partner edits, Ready clears, missing-note Ready rejected, catalog never leaks
  the hand, promises -> debt tokens; `tests/test_actor_guard.py` stays green.
- Bot: `tests/engine/test_legal_choices.py` and a new probe for a requested note the bot lacks.
- Frontend: vitest by ARIA roles for both views; `+frontend/e2e/trades.e2e.ts` (two seats, request a note, counter,
  both Ready).

## Out of scope

- Binding deal terms logic (§47.7) beyond moving them into the new view; online lobby; chat.
