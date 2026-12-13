---
id: T-0492
title: Hand dock area - own strategy card slot, hand-limit hint and long hands never overlap
status: done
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

## Progress

- Diagnosis: at 1366x768 the slot is ~129 px wide at `right: 306px` -> `--hud-right-w` ~435 px; the dock's
  symmetric `--dock-side` leaves 472 px so the 560 px floor wins and the centred dock runs ~30 px under the slot
  (two cards: ~170 px). At 1920 one card fits, two cards overlap the same way. Fix = dock shifts left (clamped
  between the left and right HUD slots) only when the centred position would cut the slot.
- Plan: TurnControls CSS hides the slot (`visibility: hidden`, keeps the HUD metric valid) while
  `[aria-label="Strategy Cards on the table"]` is in the page; dock CSS placement; `HandFan` with right fade + "more"
  button; hand-limit hint as a row in the dock header; card name `min-content` tile width, no mid-word breaks
  (12 px floor = no font step down).
- Done: all steps 1-4 implemented, QA green; step 5 deferred by the orchestrator (see Result).

## Result

Files (frontend only):
- `TurnControls/TurnControls.module.css` - `:global(body:has([aria-label="Strategy Cards on the table"])) .cardZone
  { visibility: hidden }`: the slot steps out while the strategy table is on the page. `visibility`, not `display`,
  so `--hud-right-w` stays valid and the dock does not jump. `TurnControls.tsx` needed no change.
- `BottomHandDock/BottomHandDock.module.css` - `.dock` no longer `margin-inline: auto`: `--dock-w` (same width rule)
  plus `left: max(--dock-left-min, min(centred, 100% - --dock-right-clear - --dock-w))`. The dock stays centred while
  that fits and otherwise slides left to end 12 px before the slot (PT-04/PT-08: at 1366 the 560 px floor used to
  centre it ~30 px under the slot, ~170 px with two cards). Also: new `.fanFrame` / `[data-more]::after` fade /
  `.fanMore` cue; `.discardBanner` is a header row in the normal flow (no absolute); `.card` is
  `width: min-content; min-width: 84px (68 px low screens); max-width: 128px`; `.cardName` is
  `overflow-wrap: normal; hyphens: manual`; `.cardTag` is `contain: inline-size`; mobile `.dock` gets `left: 0`.
- `BottomHandDock/BottomHandDock.tsx` - new exported `HandFan` (measures tiles past the right edge on scroll, resize
  and ResizeObserver; "+N" button `Show N more cards` scrolls one page, smooth unless reduced motion). The hand-limit
  `role="status"` hint moved between the header bar and the body, so it counts in `--hand-dock-clear` and every
  window above the hand (AppModal, Status, overlays) clears it (PT-07).
- Tests: `TurnControls/cardZoneLayering.test.ts` (+2: slot hidden by the table marker, and the marker exists in
  `StrategyCardTable.tsx`; dock clears `--hud-right-w`). New `BottomHandDock/BottomHandDock.test.tsx` (HandFan cue
  appears for 10 tiles in a 560 px strip, click scrolls, goes away at the end; the full dock with mocked hooks puts the
  hint inside "Your hand" between the tablist and the tabpanel). `BottomHandDock/HandCard.test.tsx` long-name test
  updated: it asserted the old `hyphens: auto` and `width: 84px`.

QA (in `frontend/`):
- `npx tsc --noEmit -p tsconfig.app.json` - exit 0.
- `npx eslint src/domains/game-shell/components/TurnControls src/domains/game-shell/components/BottomHandDock` - clean.
- `npx vitest --run src/domains/game-shell/components/TurnControls src/domains/game-shell/components/BottomHandDock`
  - 23 files, 119 tests passed.

### Anti-vacuity
- With the step 1 rule renamed (`.cardZoneUnused`), `cardZoneLayering.test.ts` "hides the Strategy Card slot while
  the table marker is on the page" fails (1 failed / 2 passed). File restored, test green again.
- With `.discardBanner` back to `position: absolute` and the fade selector renamed, 2 of 3 tests in
  `BottomHandDock.test.tsx` fail. File restored, 3/3 green.

Skipped / deferred:
- Step 5 visual check (1366x768, 1920x1080, 9+ cards, pending discard): deferred by the orchestrator to the one
  narrowed sweep after T-0500. No Playwright run, no shots.
- `npm run build`: not run (no imports, assets or Vite config moved).

For the orchestrator:
- The 12 px floor leaves no smaller font role for long names. Long words widen the tile instead (up to 128 px), so
  "Archaeological" / "Representative" never break. The sweep should confirm the tile widths look right.
- The slot keys on the table's `aria-label`. If T-0496 adds `data-fullscreen-overlay` / `data-decision-zone`, the
  selector can switch to it; the test reads `StrategyCardTable.tsx` and fails if the label is renamed. While the
  table is minimised the slot stays hidden too (the table is still "up").
- If the tactical-action dock (`--hud-left-w`) and two strategy cards are both up at 1280, the left clamp wins and
  the dock can still reach the slot. The slot then stays below the dock (z 200 < 3050). Confirm this in the sweep.
