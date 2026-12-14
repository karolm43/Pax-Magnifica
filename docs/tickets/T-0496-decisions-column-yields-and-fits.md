---
id: T-0496
title: Decisions column yields to the strategy table and Game setup, clears the banner, never cuts cards
status: done
owner: designer
scope: frontend
created: 2026-12-13
---

## Goal

The Decisions column collapses to its pill while the strategy-card table (H) or the Game setup window (I) is open;
the strategy-card table clears the reaction banner (D); and when the column is short it never runs under the turn
panel or cuts a card under its sticky footer without a scroll cue (E, N7).

## Context

- Findings: `docs/audit/2026-12-13/WINDOWS_VERIFY.md` D, E, H, I (shots listed there); playtest recurrence pax-3p
  seq 94.
- Column collapse: `frontend/src/domains/offers/DecisionColumn.tsx:37-38` `OTHER_WINDOW_SELECTOR`, `:41-62`
  `useOtherWindowOpen`, `:108-124`, peek `:141-156`. Markers: `frontend/src/hooks/useDecisionZone.ts:17,22-27`.
- Strategy table: `frontend/src/domains/game-shell/components/StrategyCardTable/StrategyCardTable.tsx:126-130`
  (plain `<div data-chrome>`, no marker), CSS `StrategyCardTable.module.css:19-26` (inset from
  `--map-viewport-top` only). Add a marker the column yields to (`data-decision-zone` or `data-fullscreen-overlay`;
  pick the one whose other effects fit - check `NotificationArea.module.css` and `HeldPlayBanner.module.css` rules
  keyed on `data-fullscreen-overlay` first) and inset the top by max(`--map-viewport-top`, `--banner-slot-h` + gap).
- Game setup: `frontend/src/domains/setup/GameSetupOverlay.tsx:228` `<FullscreenWindow ...>` without
  `data-fullscreen-overlay` (other callers pass it: `ProductionOverlay.tsx:380`, `InvasionOverlay.tsx:330`,
  `BattleOverlay.tsx:510`).
- Column height: `frontend/src/domains/offers/AbilityPrompts.module.css:7-27` (`max-height: max(240px, ...)` - the
  240 px floor can exceed the free slot), collapsed `:51-60`. Add a scroll cue (`frontend/src/shared/ui/MoreBelow/`).
- Tests: `frontend/src/domains/offers/DecisionColumn.test.tsx`, `AbilityPrompts.test.ts`,
  `StrategyCardTable/StrategyCardTable.test.tsx`.

## Steps

1. `StrategyCardTable.tsx` / `.module.css` - marker + banner-aware top inset.
2. `GameSetupOverlay.tsx` - `data-fullscreen-overlay`.
3. `DecisionColumn.tsx` / `AbilityPrompts.module.css` - no 240 px floor over the turn panel (the column may shrink
   to its header + one card, then scrolls), scroll cue when cards are cut.
4. Tests: `DecisionColumn.test.tsx` (collapses when the strategy table and Game setup are present);
   `StrategyCardTable.test.tsx` (marker present).
5. Visual check with the D, E, H, I saves at 1366; shot paths in `## Result`.

## Done when

- D, E, H, I gone in the step-5 shots; tests green; `### Anti-vacuity`: the strategy-table collapse test fails
  with step 1 reverted.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/offers src/domains/setup src/domains/game-shell/components/StrategyCardTable
npx vitest --run src/domains/offers src/domains/setup src/domains/game-shell/components/StrategyCardTable
```

## Progress

- Done: steps 1-4 coded (StrategyCardTable marker `data-decision-zone` + `data-collapsed` when minimized,
  banner-aware inset; GameSetupOverlay `data-fullscreen-overlay`; DecisionColumn body scrolls, 96 px floor,
  MoreBelow cue in its own row; tests in DecisionColumn.test.tsx and StrategyCardTable.test.tsx).
- QA green (tsc, eslint, vitest offers/setup/StrategyCardTable/strategy 245 passed); anti-vacuity done
  (marker revert fails 2 tests, setup attribute revert fails 1). `strategy/cards/layout.test.ts:23` regex
  updated to the `max()` inset (user-approved).
- Visual check done (2 runs; the 2nd after `place-items: safe center` + the refit top guard for D). Evidence
  restored byte-for-byte. Done.

## Result

Files (`frontend/src/`):
- `domains/game-shell/components/StrategyCardTable/StrategyCardTable.tsx`: H. The table box (not the
  full-screen wrapper) is now `role="region"` and carries `data-decision-zone`. That attribute is left off while
  the table is hidden over the player areas, and `data-collapsed` is set while it is minimized, so the column
  comes back when only the bar is left. The on-screen refit no longer pushes the table's top above its slot.
  I chose `data-decision-zone` over `data-fullscreen-overlay`: the second one would collapse the hand
  (`useDockCovered.ts`), hide the notifications (`NotificationArea.module.css:26`) and add 66 px of bottom
  padding (`styles/overlays.css:68`).
- `.../StrategyCardTable.module.css`: D. The top inset is now `max(--map-viewport-top, --banner-slot-h + 8px)`,
  and the overlay uses `place-items: safe center`. A fan taller than its slot starts at the slot's top and only
  its empty bottom padding goes past the screen. Before, it spilled upward under the banner: the first shot
  run showed it moved by just 2 px.
- `domains/setup/GameSetupOverlay.tsx`: I. Added `data-fullscreen-overlay`.
- `domains/offers/DecisionColumn.tsx` + `AbilityPrompts.module.css`: E.
  - The column is now a flex column of bar, body and cue. Only `.body` scrolls; it has `min-height: 0`.
  - The 240 px floor is now 96 px, so the column stays inside the slot above the turn panel.
  - The shared `MoreBelowCue` / `useMoreBelow` sits in its own row under the body, so it never covers a
    card's sticky Skip/Use footer (the finding-B mistake).
  - A ResizeObserver on the body's sections re-measures when rows change size.
- Tests:
  - `DecisionColumn.test.tsx`: 3 new tests. (1) The column yields to the real `StrategyCardTable` and
    comes back when the table is minimized. (2) It yields to the real `GameSetupOverlay`. (3) The cue
    appears, sits outside the body, scrolls the body and goes away at the end.
  - `StrategyCardTable.test.tsx`: 1 new test, marker present and collapsed when minimized.
  - `domains/strategy/cards/layout.test.ts:23`: the T-0435 regex now accepts the `max()` inset and also
    checks `--banner-slot-h`. The top-bar guarantee still holds, so the test was only updated in the same spirit
    (the orchestrator allowed this edit).

QA (frontend/): `npx tsc --noEmit -p tsconfig.app.json` reported no errors. `npx eslint src/domains/offers
src/domains/setup src/domains/game-shell/components/StrategyCardTable src/domains/strategy/cards/layout.test.ts`
reported no issues. `npx vitest --run src/domains/offers src/domains/setup
src/domains/game-shell/components/StrategyCardTable src/domains/strategy`: 39 files, 245 passed.
Skipped: `npm run build` (no asset or Vite change; `MoreBelow` is an existing in-repo import) and backend QA
(frontend only).

### Anti-vacuity

- Step 1 reverted (dropped the `data-decision-zone` line in `StrategyCardTable.tsx`): 2 tests failed,
  "yields to the strategy card table…" (DecisionColumn) and "is a decision window…" (StrategyCardTable).
- Step 2 reverted (dropped `data-fullscreen-overlay` in `GameSetupOverlay.tsx`): 1 test failed, "yields to the
  Game setup window".
- After both were restored, all tests passed.

### Visual check

Ran `AUDIT_ONLY=1f8fa92b,f47b8606,97c282ba,c5184710,c4e9b1ea npx playwright test -c
e2e/audit/playwright.audit.config.ts`: 16 passed. A second run with `AUDIT_ONLY=1f8fa92b,97c282ba` followed the
D fix: 6 passed.
- Before the runs I backed up `shots/catalogue.json`, `shots/index.html` and the 64 matching shot files to the
  session scratchpad. After the runs I restored them and hash-checked them: 0 mismatches. The WINDOWS_VERIFY
  evidence is unchanged.
- After-shots are in `fuzz_reports/windows/t0496/`, named `<content>__<shot name>`. At 1366:
  - D `official__reactionPause-phase.end-1f8fa92b__official-combat-seed10__1366.png`: the "STRATEGY PHASE"
    header and the pick list start under the reaction banner (before, they were behind it).
  - H `flows__pendingWindow-REACTION-reactionPause-phase.start-97c282ba__…gw3-18__1366.png`: the column is only
    its "Decisions +1" pill beside the fan.
  - I `official__pendingWindow-REACTION-setup-OBJECTIVES-c5184710__official-agenda-seed4__1366.png`: only the
    pill shows; the objectives are not covered.
  - E `official__heldPlay-pendingWindow-REACTION-f47b8606__official-combat-seed3__1366.png` and
    `flows__transactionTables-c4e9b1ea__…gw3-10__1366.png`: the column ends above the turn panel, and "More
    below" is in its own row under the card with Skip/Use / Leave/Open fully visible. In the transactionTables
    shot the sidecar confirms the hidden row ("Window open now: Black Market Dealings").

For the orchestrator:
- At 1366 with a banner, the fan's lowest card edges (Leadership/Imperial secondary text) now go past the bottom
  of the screen and under the hand/turn panel. This is the trade-off for keeping the header clear. A real fit
  would mean scaling the fan inside `StrategyCardPicker`, which is outside this ticket.
- The strategy table is now a decision zone, so the hand dock collapses when the fan overlaps its unfolded area.
  The D shot shows the dock folded where it used to be open over the fan. Map tooltips also stay off the fan.
- At 1366, the column's cue row can sit over the "Your cards" hand chip behind it. The cue button is opaque.

## Out of scope

- `AppModal.tsx` / `ds.module.css` (T-0495); `GameStatePanel.tsx` (T-0502); the own strategy-card slot (T-0492).
