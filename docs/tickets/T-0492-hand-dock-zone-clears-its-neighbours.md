---
id: T-0492
title: Hand dock area - own strategy card slot, hand-limit hint and long hands never overlap
status: open
owner: designer
scope: frontend
created: 2026-12-13
---

## Goal

Around the bottom hand dock nothing overlaps: the player's own strategy-card slot is never under the dock or
sliced by the strategy-card table (PT-04); the hand-limit hint sits in a reserved place instead of over a decision
window's Confirm row (PT-07); with 9+ cards the last card does not run under the strategy-card slot and a scroll cue
shows there are more (PT-08); hand card names do not break mid-word (G, hand part).

## Context

- Findings: `docs/audit/playtest_2026-12-13/REPORT.md` PT-04 (`official-4p/000370.png`), PT-07
  (`official-4p/000753.png`), PT-08 (`official-6p/000391.png`); `docs/audit/2026-12-13/WINDOWS_VERIFY.md` group G.
- Strategy slot: `frontend/src/domains/game-shell/components/TurnControls/TurnControls.tsx:440-452` (`.cardZone`),
  `TurnControls.module.css:17-27` (fixed, `right: 306px; bottom: 20px; z-index: 200`), `:31-33`. Strategy table
  slices it in official-6p (`StrategyCardTable.tsx:126`, owned by T-0496 - only read its marker; hide the slot while
  the table is up).
- Dock: `frontend/src/domains/game-shell/components/BottomHandDock/BottomHandDock.module.css:8-42` (z 3050, width
  floor 560 px, `--dock-side` reserves the HUD columns), fan `:243-252` (horizontal scroll, no cue), tiles `:287-294`,
  `:311-315`; card name `:383-395` (3-line clamp, `hyphens: auto`).
- Hand-limit hint: `BottomHandDock.tsx:562-572` `.discardBanner`, CSS `:530-547` (absolute, above the dock).
- Helpers: `frontend/src/hooks/useHudMetric.ts` (`--hud-*-w`, `--hand-dock-clear`); `useMoreBelow` is vertical only
  (`frontend/src/shared/ui/MoreBelow/useMoreBelow.ts:21`) - a horizontal edge fade/cue may be new.
- Tests: `TurnControls/cardZoneLayering.test.ts`, `BottomHandDock/HandCard.test.tsx`, `useDockCovered.test.tsx`.

## Steps

1. `TurnControls.tsx` / `TurnControls.module.css` - the slot sits beside the dock (never under it, any width >=
   1280) and hides while the strategy-card table is shown.
2. `BottomHandDock.module.css` / `BottomHandDock.tsx` - fan ends at the slot's edge; right-edge fade + "more" cue
   while scrolled content remains; hint moves into the dock header (reserved space), not floating over windows.
3. `BottomHandDock.module.css` - card names wrap at word boundaries (no mid-word break; step the font down one role
   for long names instead).
4. Tests: `cardZoneLayering.test.ts` (slot hidden while the table marker is present); a dock test for the hint in
   the header and the cue appearing when the fan overflows.
5. Visual check at 1366x768 and 1920x1080 with 9+ cards and a pending discard; shot paths in `## Result`.

## Done when

- Slot, hint, fan and window rows never overlap at 1366 and 1920; names do not break mid-word.
- Tests of step 4 green; `### Anti-vacuity`: the slot-hidden test fails with step 1 reverted.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components/TurnControls src/domains/game-shell/components/BottomHandDock
npx vitest --run src/domains/game-shell/components/TurnControls src/domains/game-shell/components/BottomHandDock
```

## Out of scope

- `StrategyCardTable.*` (T-0496), `HeldPlayBanner.module.css` (T-0494), `ReactionPauseBanner.tsx` (T-0484/T-0485),
  "Your cards" chip and dice toast (T-0493).
