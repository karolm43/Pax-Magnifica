---
id: T-0864
title: Trades logic - both columns editable, requests from the partner's note catalogue, promises as debt tokens
status: open
owner: builder
scope: mixed
created: 2026-12-21
---

## Goal

Backend and frontend logic for the new Trades (spec `docs/plans/trades-rework.md`): at a trading table both players
may edit both columns - "you give" (own items) and "you get" (a request for the partner's TG, commodities and at most
one promissory note chosen from the catalogue of notes that partner could own; their hand stays hidden). Any edit
clears both Ready flags; the exchange runs on two Ready. "Promised for later" TG / commodity rows become debt tokens on
exchange. The look comes later (T-0866); this ticket ships working logic with minimal markup.

## Context

- Rules check 2026-12-21 (rulings agent): compatible with tirules (`R_transactions.md:12,16`, `R_promissory_notes.md:16-18,24-28`,
  `R_deals.md:10-18`, `F_hacan.md:13`). The proposed §47.1c text is in the rulings report quoted below in Steps 1.
- **Director decisions (user delegated authority 2026-12-21):**
  1. A player who cannot Ready because a requested note is missing reveals only that; accepted (like refusing a verbal
     request). The 422 text naming the note goes only to the player who clicked Ready.
  2. Catalogue = common notes of the partner's colour + their faction notes (`src/core/game_setup.py:71-95`). Foreign
     notes the partner holds can still be placed by the partner on their own column.
  3. One value per field per side; the last edit wins (no owned / requested split); any edit clears both Ready.
  4. Debt tokens get two kinds, `tg` and `commodities`; old saves load as `tg`.
  5. Bots value promise rows at 0 (non-binding); a bot that is asked for a note it does not hold removes it (counter)
     instead of stalling.
  6. Deal terms (§47.7) stay own-column only, validated against the side owner (no partner-hand dry run).
- Current code: `src/core/transaction_table.py` (`open_table` 85-99, `_validate_place` 113-150, `set_side` 153-168
  writes only `sides[player_id]`, `set_ready` 181-208, `_execute` 226-259, wash check 128-130 requires
  `holder == partner_id`); `src/core/transaction.py` (`TransactionSide` 57-83, `is_empty` 101-109, `validate_own_side`
  253-279, `side_value` / `bot_accepts` 683-712); `src/core/debt.py`; `game_state.py:1511-1526` (`TransactionTable`),
  `:2147` (`debt_tokens`); router `src/api/routers/transactions.py:73-94,120-201`; schemas `src/api/schemas/cards.py:12-138`.
- **Leak to fix:** `src/api/web_game.py:636-637` public `stamp = crc32(repr(sorted(t.sides.items())))` hashes note ids
  -> replace with a counter / salted value that carries no content.
- Bots: `src/engine/legal_social.py:123-273`, `src/engine/actions_social.py:48-99`.
- Frontend: `frontend/src/api/useBoardEditor.ts:42-126,636-701` (types + calls), `TradingTable.tsx`,
  `TransactionModal.tsx`, `transactionItems.tsx` in `frontend/src/domains/game-shell/components/TurnControls/`.
- Guards: `tests/test_actor_guard.py`, `tests/test_activity.py` (a promise adds a debt fact), `tests/test_ruling_coverage.py`.

## Steps

1. `docs/rules/R47.md` - add §47.1c (both columns open, catalogue, one note per side in total, Ready rule, promise rows
   -> debt tokens with kinds, promise-only table is not a transaction), mark 47.1a / 47.1b historical, §47.3 kinds,
   §47.4 wash check "Trade holder is one of the two parties", §47.5 ref -> 47.1c, §47.7 terms own-column only; renumber
   the second `47.6` (Space stations) to 47.8; fix the stale `POST /transactions/resolve` line; add "transactions stay
   legal while the end-of-turn window is open" (for T-0863).
2. `src/core/transaction.py`, `src/core/transaction_table.py`, `src/core/game_state.py`, `src/core/debt.py` - `set_side`
   takes a target side; validation by side owner at Ready / execute; requested note must be in the catalogue; promise
   fields; debt kinds + save migration; wash check fix; empty / value checks count promises.
3. `src/api/routers/transactions.py`, `src/api/schemas/cards.py`, `src/api/web_game.py` - target side in the request,
   `partnerNoteCatalog` in the state view, stamp without content.
4. `src/engine/legal_social.py`, `src/engine/actions_social.py` - bots handle partner edits and missing-note requests.
5. Frontend logic: `useBoardEditor.ts` types / calls; the existing table component gets a "you get" editor (steppers,
   catalogue cards, promise steppers) with plain markup - styling is T-0866.
6. Tests: `tests/test_transaction.py` (partner edits clear Ready, requested missing note blocks Ready, catalogue never
   leaks the hand, one note per side total, promises -> debt kinds, promise-only table across phases, wash by holder
   on partner side), `tests/test_debt.py` or existing debt tests (kinds, old save), `tests/test_transaction_agenda.py`,
   `tests/test_trade_deal.py`, `tests/engine/test_legal_choices.py`, a web-data test that the stamp has no note id;
   frontend vitest for the request editor by ARIA roles.

## Done when

- Two players can ask for and counter each other's items; exchange on two Ready; promises leave debt tokens.
- The partner's hand is never sent to the requester; the public stamp carries no content.
- Backend suite green (`-n auto`, including `tests/engine`), frontend tests green.

## QA

```bash
uv run pytest -q tests/test_transaction.py tests/test_transaction_agenda.py tests/test_trade_deal.py tests/rulings_general/test_rulings_deals.py tests/rulings_general/test_rulings_leaders_2.py tests/test_actor_guard.py tests/test_activity.py
uv run pytest -q -n auto --dist worksteal
uv run ruff check src tests
uv run mypy src tests
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/api src/domains/game-shell/components/TurnControls
npx vitest --run src/domains/game-shell/components/TurnControls src/api
```

## Out of scope

- Trades look and the full-screen players view (T-0866), lobby / online, binding deal term kinds.
