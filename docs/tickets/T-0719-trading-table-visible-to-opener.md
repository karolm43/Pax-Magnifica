---
id: T-0719
title: An open trading table is on screen for both parties (T-0574 O7)
status: open
owner: builder
scope: frontend
created: 2026-12-18
---

## Goal

When a player opens a trading table with another player, both of them see it: the partner as an invite, the
opener as their own open table waiting for the partner. Today the sweep found transaction tables in state and no
trading table on screen at every width.

## Context

- Report `docs/audit/2026-12-15/WINDOWS_VERIFY.md` O7 (`expected-surface` + `window-present` red). Sidecar
  `fuzz_reports/windows/shots/flows/transactionTables-c4e9b1ea__tests-factions-test_flows_action_cards.py-test_black_market_-56d641d9-gw3-10__2560.json`:
  seat `p1`, `expected_marker` `[data-decision-zone][aria-label^='Trading table']`. Save:
  `fuzz_reports/windows/flows/transactionTables-*-56d641d9-gw3-10.db`, where table `opener p1, partner p2, prefilled false`.
  Also `...gw3-14` and `test_lie_in_wait_t-...gw3-11`.
- Gate: `frontend/src/domains/offers/TransactionOfferPrompt.tsx:32-34` invites only the **partner** (or the opener
  when `prefilled`), `:38-40` owner, `:74-82` `useTransactionState` + `me` lookup. Mounted in the Decisions column
  `frontend/src/domains/offers/AbilityPrompts.tsx:297-301`. `handOwners` = `frontend/src/domains/offers/handReactions.ts:28-36`.
  Server view: `GET /transactions/state?player=` (`src/api/routers/transactions.py:120-156`).
- Explore note: the same save rendered the partner invite in a T-0496 after-shot
  (`fuzz_reports/windows/t0496/flows__transactionTables-...-gw3-10__1366.png`). Confirm whether the sweep seat is
  now the opener, or whether `!me` / `tables` filtering (`:79-82`) returns null. Write the cause in `## Result`.
- Find where the opener sees their open table today (the trading window opened from the player panel?). If such a
  surface exists, the fix may be that it is not shown on load. If none exists, the opener gets a Decisions-column
  row "Trading table with <partner> - waiting" with Leave / Open the table, reusing the invite row
  (`DecisionFrame`). Same game object = same component (AGENTS.md).
- Activity: no new event.

## Steps

1. Reproduce on the save as seat p1 and as seat p2. Record the cause.
2. `frontend/src/domains/offers/TransactionOfferPrompt.tsx` (and the trading surface if one exists) - the opener
   sees the open table.
3. `frontend/src/domains/offers/TransactionOfferPrompt.test.tsx` or `+frontend/src/domains/offers/TransactionOfferPrompt.test.tsx`
   - the opener and the partner each get a `getByRole("region"|"group", { name: /Trading table/ })`.
4. Narrowed sweep on the 3 keys (QA).

## Done when

- The 3 transactionTables keys have `expected-surface` green at all widths.
- New test fails with the fix reverted.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/offers
npx vitest --run src/domains/offers
$env:AUDIT_ONLY="transactionTables"; npx playwright test -c e2e/audit/playwright.audit.config.ts windows.audit.ts
```

Back up `fuzz_reports/windows/shots/catalogue.json` before narrowed runs and restore it after.

## Out of scope

- Backend transactions logic.
- Trading table look (designer later, Backlog).
- `frontend/src/entities/lore/**`.
