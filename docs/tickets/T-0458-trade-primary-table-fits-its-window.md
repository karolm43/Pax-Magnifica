---
id: T-0458
title: The trading table fits the narrow Trade primary window
status: done
owner: designer
scope: frontend
created: 2026-12-13
---

## Goal

On a 1280x800 screen the Trade strategy card's primary window is only 632 px wide, yet the trading table inside it
keeps its three-column wide layout (that layout switches by screen width, not window width). The table lays out by
the width of the window it is in, so nothing is squeezed or cut in the Trade primary window, and the 1080 px
Transaction window looks as it does today.

## Context

- Trade primary width: `frontend/src/domains/strategy/cards/index.ts:65-74`
  (`min(1080px, max(560px, calc(100vw - 2 * SIDE_HUD_CLEAR)))`, = 632 px at 1280), used by
  `frontend/src/domains/game-shell/components/StrategyPrimaryStepModal.tsx:111`; the table is rendered by
  `frontend/src/domains/strategy/cards/Trade.tsx:9-11,108` (`TradingTable`).
- Transaction window: `frontend/src/domains/game-shell/components/TurnControls/TransactionModal.tsx:109-115`
  (`size={1080}`).
- Table layout: `frontend/src/domains/game-shell/components/TurnControls/TransactionModal.module.css:471`
  (3 columns) and `:587-591` (`@media (max-width: 900px)` -> 1 column).
- Container-query precedents in the repo: `PlayerBoard.module.css:75`, `CommandWing.module.css:256`,
  `BottomHandDock.module.css:563`.
- No `TransactionModal` test exists; `dealTerms.test.tsx` covers deal-term helpers only.

## Steps

1. `frontend/src/domains/game-shell/components/TurnControls/TransactionModal.module.css` - make the board a size
   container and replace the viewport media query with a container query (same breakpoint logic, sized for the
   632 px case: one or two columns there, three at 1080).
2. `frontend/src/domains/game-shell/components/TurnControls/TradingTable.tsx` - only if the container element is
   missing.
3. A short note in `## Result` with the column count at 632 px and at 1080 px (screenshot paths if taken).

## Done when

- At 632 px the table has no clipped or overlapping cells; at 1080 px the layout is unchanged.
- Visual check in T-0459 (Trade primary key at 1280x800).

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components/TurnControls src/domains/strategy/cards
npx vitest --run src/domains/game-shell/components/TurnControls src/domains/strategy
```

## Out of scope

- Trade rules, deal terms, the window widths themselves.

## Progress

- Done: container query on the table wrapper, layout test, QA green, anti-vacuity recorded.

## Result

Files:
- `frontend/src/domains/game-shell/components/TurnControls/TransactionModal.module.css` - `.table` (the
  existing wrapper of `.board`, so `TradingTable.tsx` is unchanged) is now the named container
  `trading-table / inline-size`. The `@media (max-width: 900px)` rule is gone; it is replaced by
  `@container trading-table (max-width: 819px)` (2 columns: You | On the table, the partner's seat spans
  the full row below) and `(max-width: 499px)` (1 column).
- `frontend/src/domains/game-shell/components/TurnControls/tradingTableLayout.test.ts` (new) - checks the
  stylesheet: named container, no viewport `@media` on `.board`, 3/2/1 column rules and their breakpoints.
  jsdom does not evaluate container queries, so the test checks the CSS text.

Columns: 1080 px Transaction window (content about 1040 px) -> 3 columns, as before. 632 px Trade primary
(content about 590 px) -> 2 columns, partner seat below. Under 500 px of table width -> 1 column.

QA (frontend/):
- `npx tsc --noEmit -p tsconfig.app.json` -> No errors found
- `npx eslint src/domains/game-shell/components/TurnControls src/domains/strategy/cards` -> No issues found
- `npx vitest --run src/domains/game-shell/components/TurnControls src/domains/strategy` -> 15 files, 59 tests passed

### Anti-vacuity

I put the viewport `@media (max-width: 900px)` back in place of the 819 px container query. The new test
failed (2 of 3, "no longer switches the board by viewport width" among them). After restoring the file the
test passed again (3/3), and `git diff` shows only the intended hunks.

Skipped: visual check (deferred to T-0459, Trade primary at 1280x800), `npm run build` (no imports or
assets changed), backend QA (frontend-only).

For the orchestrator: one behaviour change. Under a 900 px viewport the old rule always forced 1 column;
now only the table's own width decides (2 columns from 500 px of table width).
