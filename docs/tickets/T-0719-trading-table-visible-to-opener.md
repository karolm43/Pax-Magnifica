---
id: T-0719
title: An open trading table is on screen for both parties (T-0574 O7)
status: done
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

## Result

### Diagnosis (Step 1, before any code change)

The save `transactionTables-...-gw3-10.db` has `transaction_tables = [{opener: "p1",
partner: "p2", sides: {}, ready: [], prefilled: false}]`, `active_player_id = "p1"`, players
`p1` (sol) and `p2` (letnev). The index `seat: "p1"` is metadata only (the sweep never switches
seats).

Cause of O7: **the sweep ran in host test mode, not as seat p1**. The existing 2560 shot/sidecar
(mtime 18.12 14:37, run before T-0707's narrowed re-shoot of other keys) shows the header
`Test mode · controlling`: `/network/me` answered `{network: true, host: true, player_id: null}`
(the same mode T-0707 documented). In that mode `humanHandOwners` (`handReactions.ts:28-36`)
returns `[]` because `me.player_id` is null, so the `invites` filter (`TransactionOfferPrompt.tsx`
old `:32-34`) produced none, `OwnerTables` never mounted and the `!me` / `tables` filter (old
`:79-82`) was never reached. Nothing in the Decisions column matched the `Trading table` marker
(`expected-surface` red) and there was no window at all (`window-present` red).

Second, independent gap (the ticket's goal, visible with a real seat): the old filter admitted
only the **partner** (or the opener when `prefilled`), and `OwnerInvites` labelled the row as an
invite. A seated opener (`p1`) therefore saw no automatic row for their own open table — the
only entry point was the manual Transaction button (TurnControls / CouncilWindow), which is not
shown on load.

### Changed files

- `frontend/src/domains/offers/TransactionOfferPrompt.tsx`
  - One row per visible party per open table: the partner gets the invite row
    (`Trading table with <opener>`, "sat down to trade with you"); the **opener** gets their own
    row (`kind` `Trading table · waiting`, title "Waiting for <partner> to join your trading
    table") with `Leave` / `Open the table`, reusing the same `DecisionFrame` and
    `TransactionModal`. A prefilled Trade deal keeps "Confirm your Trade deal with <partner>" for
    both sides. When an own side has items on the table, the row shows `You put down …`.
  - Host test mode (`controlsAllSeats(me)` and empty `handOwners`): shows each open table from
    the opener's side (`owner: t.opener`), so the sweep's sealed-host mode has the surface too.
    Local and seated-network behaviour is unchanged per owner (`byOwner` grouping; `several`
    when more than one owner has rows).
- `frontend/src/domains/offers/TransactionOfferPrompt.test.tsx` (new): opener row, partner
  invite, host test mode with no hand owners, prefilled opener confirm, and no row for a non-party
  seat; all assert `role="group"` named `Trading table with …` and `data-decision-zone`.

### QA

- `cd frontend && npx tsc --noEmit -p tsconfig.app.json` — **PASS** (`TypeScript: No errors found`).
- `npx eslint src/domains/offers` — **PASS** (`ESLint: No issues found`).
- `npx vitest --run src/domains/offers` — **PASS**: `22` files, `118` tests passed.

### Anti-vacuity

- Temporarily reverted only the `rows` block in `TransactionOfferPrompt.tsx` to the old
  partner/prefilled-opener filter (kept every other line). `npx vitest --run
  src/domains/offers/TransactionOfferPrompt.test.tsx` failed `2 failed | 3 passed (5)`:
  - `the opener sees their own open table waiting for the partner` —
    `Unable to find an accessible element with the role "group" and name "Trading table with The
    Barony of Letnev"` at `TransactionOfferPrompt.test.tsx:139`.
  - `host test mode (seatless network host, no hand owners) still shows the open table` — same
    error at `TransactionOfferPrompt.test.tsx:176`.
- Restored the fix: `5 passed` in that file, `22` files / `118` tests green in
  `src/domains/offers`.

### Skipped checks

- Narrowed Playwright sweep **not run** (a designer e2e is active; only one e2e at a time). For the
  orchestrator to run later, backing up and restoring `fuzz_reports/windows/shots/catalogue.json`:
  ```bash
  cd frontend
  Copy-Item ../fuzz_reports/windows/shots/catalogue.json $env:TEMP/catalogue.backup.json -Force
  $env:AUDIT_ONLY="transactionTables"; npx playwright test -c e2e/audit/playwright.audit.config.ts windows.audit.ts
  Copy-Item $env:TEMP/catalogue.backup.json ../fuzz_reports/windows/shots/catalogue.json -Force
  ```
  Expect the 3 keys (`black_market_...-gw3-10`, `...-gw3-14`, `test_lie_in_wait_...-gw3-11`) to have
  `expected-surface` green at 1280/1366/1920/2560.
- Backend QA skipped — no backend file touched.

### Notes for the orchestrator

- `frontend/src/domains/offers/AbilityPrompts.tsx` invite count — fixed in Attempt 2 (now uses
  the shared `tradingTableRows` helper).
- In local play (both humans at one screen) and host test mode with both seats, a table now
  renders two rows (partner invite + opener waiting, tagged `· for <player>` when several
  owners); in network play each seat renders its one row. If the designer wants only the
  partner row in local play, that is a look decision for the Backlog.

### Attempt 2

Scope extension: `frontend/src/domains/offers/AbilityPrompts.tsx` + its tests.

- `frontend/src/domains/offers/TransactionOfferPrompt.tsx`: extracted the row derivation into
  exported `tradingTableRows(tables, handOwners, me)` used by both the prompt and the pill
  count. Rules in one place: conservative while `/network/me` loads (`me` undefined) and for a
  spectator (`spectator: true`) → `[]`; opened table included for the opener as well as the
  partner; local play with two human seats → two rows for one table; host test mode
  (`controlsAllSeats(me)` + empty `handOwners`) → one row per table from the opener's side.
- `frontend/src/domains/offers/AbilityPrompts.tsx:234`: `invites =
  tradingTableRows(gameState?.transactionTables, handOwners, me).length` replaces the old
  partner/prefilled-opener-only filter. Minimized now shows the pill `+N` with the opener's row
  counted; yielded behind a phase window shows a pill (previously `waiting === 0` → no pill,
  row suppressed); host test mode counted too.
- `frontend/src/domains/offers/decisionVisible.test.tsx`: the `TransactionOfferPrompt` mock keeps
  the real `tradingTableRows` via `importOriginal` and renders a stand-in row when tables exist;
  added tests: minimized with only the opener's table → pill visible with `+1` and row gone;
  yielded with only the opener's table → pill `+1`, no row; yielded in host test mode → pill
  `+1`. `setState` accepts `transactionTables`.
- `frontend/src/domains/offers/TransactionOfferPrompt.test.tsx` (NIT): added no-row tests for
  spectator (`spectator: true` with hand owners reported) and loading (`me` undefined); plus
  direct `tradingTableRows` tests pinning opener=1 / partner=1, local both seats=2, host test
  mode=one per table, loading/spectator=0.

#### QA (Attempt 2)

- `cd frontend && npx tsc --noEmit -p tsconfig.app.json` — **PASS** (`TypeScript: No errors found`).
- `npx eslint src/domains/offers` — **PASS** (`ESLint: No issues found`).
- `npx vitest --run src/domains/offers` — **PASS**: `22` files, `127` tests passed.

#### Anti-vacuity (Attempt 2)

- Reverted `AbilityPrompts.tsx:234` to the old partner/prefilled-opener filter:
  `npx vitest --run src/domains/offers/decisionVisible.test.tsx` failed `3 failed | 5 passed (8)`:
  - `minimized: only the opener's open table still shows the Decisions pill with +1` — pill
    visible but `Expected element to have text content` `+1` missing, at
    `decisionVisible.test.tsx:240`.
  - `yielded behind a phase window: the opener's open table yields a Decisions pill with +1` —
    `Unable to find role="button" and name /Decisions/` at `decisionVisible.test.tsx:257`.
  - `yielded in host test mode (seatless host) counts one per open table` — same error at
    `decisionVisible.test.tsx:274`.
  Restored: `8/8` green.
- Removed the `if (!me || me.spectator === true) return [];` guard from `tradingTableRows`:
  `npx vitest --run src/domains/offers/TransactionOfferPrompt.test.tsx` failed
  `3 failed | 8 passed (11)` — `shows no row for a spectator...` (line 214),
  `shows no row while /network/me is still loading (me undefined)` (line 220) and
  `returns no rows while loading or for a spectator` (line 259), each with a `<section>` row
  rendered / `expected [ Array(1) ] to deeply equal []`. Restored: `11/11` green; combined
  `src/domains/offers` run `22` files / `127` tests passed.
- No Playwright run (designer e2e active); narrowed sweep command remains in the Attempt 1
  section for the orchestrator.

### Orchestrator sweep (2026-12-19)

`AUDIT_ONLY=transactionTables`: 2 passed (gw3-10, gw3-14; catalogue restored). `expected-surface` and `window-present` green at 1280, 1366, 1920 and 2560 for both saves. The `test_lie_in_wait` gw3-11 save is no longer in the corpus (stale sidecars without `run`, dropped by T-0709). Layout note handed to T-0711: at 1280-1920 the two Trading table rows and the Black Market Dealings window fail `not-covered` (player panel / More below / Activate system over them); 2560 green.
