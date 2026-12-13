---
id: T-0496
title: Decisions column yields to the strategy table and Game setup, clears the banner, never cuts cards
status: open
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

## Out of scope

- `AppModal.tsx` / `ds.module.css` (T-0495); `GameStatePanel.tsx` (T-0502); the own strategy-card slot (T-0492).
