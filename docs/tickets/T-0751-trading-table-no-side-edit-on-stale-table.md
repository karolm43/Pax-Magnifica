---
id: T-0751
title: Trading table never sends a side edit for a table that is gone (no 422 after Ready / bot accept)
status: open
owner: builder
scope: mixed
created: 2026-12-19
---

## Goal

A player at the trading table clicks Ready (or the bot partner accepts) and the exchange completes; the
table is removed on the server. Today the side controls (e.g. the Debt tokens stepper "Less Debt tokens")
stay enabled for a moment while the window still shows the old table, and a click sends
`POST /transactions/table/side` for a table that no longer exists -> HTTP 422 "There is no transaction table
with this player." (a 4xx the player sees as a failed request). After this ticket no table control can
send a request while another table request is in flight or while the table view is stale; once the table
is gone the window shows the fresh state.

## Context

- Found by the UI monkey (T-0736): `fuzz_reports/monkey/official-4p/failure.json` (game seed 360401,
  monkey seed 736, save `failure.db`): clicks "Transaction", partner chips "... at the table" / "debt only",
  then `failedRequests: POST /bot/transactions/table/side 422 "There is no transaction table with this
  player."` Recorded in `docs/tickets/T-0736-ui-monkey-watchdog-with-live-bots.md:128` as a stale-click; the
  monkey was fixed, the UI was not.
- The backend is right and stays as is: `src/core/transaction_table.py:77-82` (`_require_table` raises when no
  table for the pair), table removed on completion `:206-207` + `_without` `:211-215` / `:258`, passive bot
  auto-Ready `:203-205`, close `:102-110`. Route `src/api/routers/transactions.py:170-180`.
- Frontend, the race:
  - `frontend/src/domains/game-shell/components/TurnControls/TransactionModal.tsx`: own `busy` + `run`
    (`:64`, `:82-88`); footer Ready goes through it (`:117-128`, `:125`); chips `PlayerPick` (`:30-54`,
    rendered `:140-150`) have no `disabled`; `pick` (`:89-92`) opens a table only if `tableWith(id)` is
    falsy - from possibly stale `tradeState`; a chip click while `busy` silently drops the `openTable`
    (`run` early return `:83`) while `partnerId` already changed.
  - `frontend/src/domains/game-shell/components/TurnControls/TradingTable.tsx`: a **separate** `busy`/`run`
    (`:233`, `:240-246`), `put` -> `setTableSide` (`:247`); Debt tokens `Stepper` (`:562-570`) disabled only by
    this local `busy` (`:568`), so the modal's Ready in flight does not disable it.
  - `frontend/src/api/boardQueries.ts:483-495`: `useTransactionState` uses `placeholderData: keepPreviousData`
    (`:489`) - the old table stays rendered while the new key fetches.
  - `frontend/src/api/useBoardEditor.ts:185-213`: `refresh()` awaits only `playerData` and `strategyCards`
    (`:208-212`); `transactionState` is invalidated with `void` (`:198`, `:206`), so `busy` clears before the
    fresh table view arrives. Table calls: `openTable` `:626`, `setTableSide` `:634-658`, `setTableReady`
    `:660`, `closeTable` `:672`. `useBoardEditor` is used widely - do not change `refresh()` for other
    callers; scope any extra await to the four table calls.
  - Second caller: `frontend/src/domains/strategy/cards/Trade.tsx:41-48` (`negotiate`: `openTable` then
    `setTableSide`, no busy guard).
- Reusable pattern (synchronous ref guard, survives same-tick double clicks):
  `frontend/src/domains/production/ProductionPanelBody.tsx:100-101,202-215`,
  `frontend/src/domains/game-shell/components/TacticalActionWindow/TacticalActionPanel.tsx:105-106,128-142`.
- Tests today: no behavioural vitest for `TransactionModal`/`TradingTable` table actions
  (`dealTerms.test.tsx`, `tradingTableLayout.test.ts` only); no backend test asserts the missing-table 422
  (`tests/test_transaction.py` has `_put` helper `:202-204`, table tests `:217-299`).
- UI rules: `docs/UI_DECISIONS.md`; tests query by ARIA role; 12 px floor and DS untouched (no visual change
  in this ticket beyond `disabled` states).

## Steps

1. One in-flight guard for the whole trading window: `TransactionModal.tsx` and `TradingTable.tsx` share a
   single busy state (synchronous ref guard as in `ProductionPanelBody.tsx`), passed down or lifted - every
   table request (open, side, deal, ready, close) goes through it, and while it is set every table control,
   including the partner chips, is `disabled`.
2. Stale view = disabled: while `useTransactionState` shows placeholder data (`isPlaceholderData`) or the
   table request has not yet seen the refetched `transactionState`, side/deal/ready controls are disabled.
   The four table calls in `useBoardEditor.ts` await the `transactionState` refetch before resolving (scoped to
   those calls only; `refresh()` for other callers unchanged).
3. A chip click never drops its request silently: it is disabled while busy (step 1), so `partnerId` and
   the table request stay in sync.
4. `Trade.tsx` `negotiate`: guard against double submit with the same pattern; no new behaviour.
5. Tests:
   - `+frontend/src/domains/game-shell/components/TurnControls/TransactionModal.test.tsx` (mock the
     `useBoardEditor` calls and `useTransactionState`): (a) while Ready is in flight, "Less Debt tokens" /
     "More Debt tokens" and the partner chips are disabled (`getByRole("button", ...)`); (b) when the
     refetched state has no table, no `setTableSide` is called on a click and the table view is gone;
     (c) with placeholder data the side controls are disabled; (d) two same-tick chip clicks send one
     `openTable`.
   - `tests/test_transaction.py`: `table/side` for a pair without a table -> 422 with the message, state
     unchanged (documents the backend contract the UI relies on).
6. Anti-vacuity: revert the shared guard (step 1) temporarily; test (a) must fail. Record in `## Result`.

## Done when

- Ready / bot accept / close never leaves an enabled control that posts to a removed table; the monkey case
  (Ready then "Less Debt tokens") cannot send `table/side`.
- No table request is dropped silently on a chip click.
- New vitest file green; new backend test green; existing `dealTerms.test.tsx`,
  `tradingTableLayout.test.ts`, `TurnControls.test.tsx`, `src/domains/strategy` tests green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components/TurnControls src/api src/domains/strategy/cards
npx vitest --run src/domains/game-shell/components/TurnControls src/domains/strategy src/domains/offers src/api
cd ..
uv run pytest -q tests/test_transaction.py tests/test_tickets.py
uv run ruff check tests/test_transaction.py
uv run mypy tests/test_transaction.py
```

## Out of scope

- `src/core/**`, `src/api/**` (the 422 is correct).
- Layout / look of the trading window (designer); `frontend/e2e/**` (T-0741, T-0748 run e2e).
- Re-running the UI monkey (T-0737 runner does that later).
