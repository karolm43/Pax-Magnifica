---
id: T-0520
title: HUD bottom stack fits at 1280 px - hand, strategy slot, turn panel, chip and toast never overlap
status: done
owner: designer
scope: frontend
created: 2026-12-14
---

## Goal

T-0491..T-0493 cleared most overlaps around the hand dock, but their reviewers measured what is left: at 1280 px with the
tactical dock and two strategy cards the hand still overlaps the slot by about 124 px; the "Your cards" chip still covers
the turn panel by about 6 px because it is measured before the panel finishes rising; a tall turn panel can push the hand
panel above the top of the screen; the dice toast uses a different fallback offset from everything else and can reach the
strategy slot. After this ticket the bottom of the screen reads cleanly at 1280, 1366 and 1920 px.

## Context

- T-0492 nits (`docs/tickets/QUEUE.md` T-0492 row): 1280 px + tactical dock + two cards overlap ~124 px; slot hide keyed on
  the table `aria-label`, also while minimised; tour step rings a hidden slot; `--hand-dock-clear` one frame late; "+N" not
  re-measured on tab switch. Files `TurnControls/{TurnControls.tsx,TurnControls.module.css}`, `BottomHandDock/*`.
- T-0493 nits (`docs/tickets/T-0493-*.md:85-91`): chip ~6 px overlap - `useHudMetric` (`frontend/src/hooks/useHudMetric.ts:64`)
  never re-measures after the 18 px zoneRise (re-measure on `transitionend`/`animationend` or keep an 18 px gap); hand
  panel `max(240px, ...)` (`TurnControls.module.css:362`) can leave the viewport top; toast fallback 84 px vs 54 px
  elsewhere; toast right edge can reach the strategy slot (`frontend/src/domains/dice/{TableRollWatcher.tsx,TableRoll.module.css}`).
- T-0491 nit: Council rule `top: 62px` ignores `--banner-slot-h` (`Notifications/**`).
- Layout rules: `AGENTS.md` "Window layout"; layers only from `frontend/src/styles/zIndexVariables.css`.
- Runs after the designer chain T-0494 -> T-0499 (one designer at a time).

## Steps

1. Fix each item above in its file; one shared bottom-stack variable set (`--hand-dock-clear`, `--hud-*`) instead of
   per-component fallbacks.
2. Slot hide keyed on a state flag, not an `aria-label`; tour step skips a hidden slot.
3. Tests: `cardZoneLayering.test.ts`, `useHudMetric.test.tsx` (re-measure after transition), dice toast offset test.
4. Visual check at 1280x720, 1366x768 and 1920x1080 with the playtest saves (`fuzz_reports/playtest/`), shots listed in
   `## Result`.

## Done when

- No overlap among hand, slot, turn panel, chip, toast at the three widths (shots); tests green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components/TurnControls src/domains/game-shell/components/BottomHandDock src/domains/game-shell/components/FloatingMapToolbar src/domains/dice src/hooks
npx vitest --run src/domains/game-shell/components src/domains/dice src/hooks
```

## Progress

- Diagnosis (code read 2026-12-14): `useHudMetric.ts:79-82` re-measures only on ResizeObserver/resize -
  a transform-only change (`zoneRise` translateY 18px, TurnControls.module.css:362,664) never fires either.
  Dock width floor 560px (`BottomHandDock.module.css:35`) beats the left clamp at 1280 with tactical dock
  (`--hud-left-w` ~396) + two cards (`--hud-right-w` ~564): available between slots ~296px, dock runs under slot.
  Slot hide keys on the table `aria-label` (TurnControls.module.css:39); table root already carries state flags
  `data-decision-zone` / `data-collapsed` / `data-tutorial-id="strategy-cards"`
  (StrategyCardTable.tsx:148-153, read-only for this ticket). Hand panel height floor 240px
  (FloatingMapToolbar.module.css:159-162) can exceed room above a tall turn panel. Toast fallback 84px vs 54px
  everywhere else (TableRoll.module.css:7); centred toast right edge passes the slot when the dock is folded.
  Council rule `top: 62px` (NotificationArea.module.css:39) ignores `--banner-slot-h` (mantra of the other rules).
  `useHandDockClear` layout effect deps `[dock, open]` miss tab-switch height changes (RO is a frame late);
  `HandFan` effect deps `[size]` miss same-count tab switches.
- Plan: (1) useHudMetric re-schedules on animationend/transitionend of the measured element;
  (2) dock width capped by space between slots (`--dock-avail`, floor 260px), header tightens at <=420px container;
  (3) slot hide via state flag: TurnControls `useDomPresence('[data-decision-zone][data-tutorial-id="strategy-cards"]:not([data-collapsed])')`
  -> `data-strategy-table` (visibility hidden + inert + no tutorial target while up; visible again when minimised);
  (4) hand panel hard `max-height` cap under the top bar; (5) toast fallback 54px + centre shifted left of the slot
  via `--hud-right-w`; (6) council top = max(62px, banner slot + 8) with bottom edge preserved;
  (7) useHandDockClear publishes every commit; HandFan re-measures every commit + observes its frame.
  Visual check deferred (ports busy with the narrowed sweep) - code + tests only this run.
- Done: diagnosis + plan; steps 1-7 implemented (useHudMetric animationend/transitionend, dock
  `--dock-avail` cap + 420px container tightening, state-flag slot hide + inert/no tour target,
  hand-panel `max-height` cap + 140px floor, toast 54px fallback + `--hud-right-w` shift,
  council top/max-height banner-slot aware, useHandDockClear + HandFan per-commit measures).
  Targeted tests green (7 files, 26 tests after fixing one over-broad assertion). Next: full QA
  (tsc, eslint, vitest folders), then status review - visual check pending (ports busy).

## Out of scope

- Decision windows, battle, Technology overlay; backend.

## Result

Files (frontend only, in-scope folders only):
- `frontend/src/hooks/useHudMetric.ts` - re-measures on `animationend`/`transitionend` of the measured
  element (the 18px `zoneRise` is transform-only: no ResizeObserver, no resize), and documents the one
  canonical bottom-stack fallback set (`--hand-dock-clear` 54px, `--hud-*-w` 0px, `--banner-slot-h` 0px).
- `BottomHandDock/useHandDockClear.ts` - publishes on EVERY commit (layout effect without a dep list):
  tab-switch / hand-limit-row height changes land in the same frame, not a frame late via the observer.
  Exports `HAND_DOCK_CLEAR_FALLBACK_PX = 54`.
- `BottomHandDock/BottomHandDock.tsx` - `HandFan` re-measures every commit (`useLayoutEffect(measure)`)
  and observes its frame too: a same-count tab switch no longer keeps the previous tab's "+N".
- `BottomHandDock/BottomHandDock.module.css` - `--dock-w` is now also capped by `--dock-avail`
  (room between `--dock-left-min` and `--dock-right-clear`, floor 260px): at 1280 + tactical dock +
  two cards the dock shrinks into the ~296px between the slots instead of running ~124px under the
  strategy slot (both clamps held at once). Header sheds emblem + separator at <=420px container.
  Drop-zone fallback unified to 54px.
- `TurnControls/TurnControls.tsx` + `.module.css` - slot hide keyed on the table's state flags
  (`[data-decision-zone][data-tutorial-id="strategy-cards"]:not([data-collapsed])`, exported as
  `STRATEGY_TABLE_UP_SELECTOR`), never the aria-label. While up: `visibility: hidden` (metric stays
  true), `inert`, and NO tutorial target - the tour skips the hidden slot. Minimised table ->
  selector excludes it and the slot is back.
- `FloatingMapToolbar/FloatingMapToolbar.module.css` - hand panel: height floor 240px -> 140px plus a
  hard `max-height` cap so its top edge never crosses `--map-viewport-top` + 8px under a tall turn panel.
- `domains/dice/TableRoll.module.css` - toast fallback 84px -> canonical 54px; the centred toast now
  shifts left by the amount its right edge would pass the strategy slot (`--hud-right-w`, clamped to
  keep an 8px left margin), so it never reaches the slot when the dock is folded.
- `Notifications/NotificationArea.module.css` - Council column: `top: max(62px, --banner-slot-h + 8px)`
  and a `max-height` that preserves the old bottom edge when the banner pushes the column down.

Tests (new/extended): `useHudMetric.test.tsx` (re-measure on animationend/transitionend after a
transform-only rise), `useHandDockClear.test.tsx` (same-commit tab-switch height), `BottomHandDock.test.tsx`
(HandFan same-count tab switch without scroll), `cardZoneLayering.test.ts` (state-flag selector, inert +
no tour target while hidden, `--dock-avail` cap), `FloatingMapToolbar.test.tsx` (hand-panel top cap),
`TableRoll.layout.test.ts` (54px fallback + slot shift), new `NotificationArea.layout.test.ts` (Council clears
`--banner-slot-h`, bottom edge preserved).

QA (in `frontend/`):
- `npx vitest --run src/domains/game-shell/components src/domains/dice src/hooks` - 109 files, 666 tests passed.
- `npx eslint` on TurnControls, BottomHandDock, FloatingMapToolbar, Notifications, dice, useHudMetric - clean.
- `npx tsc --noEmit -p tsconfig.app.json` - FAILS only on a parallel session's in-flight files
  (`src/domains/network/setupSync.test.ts`, missing `factionPicked` on LobbyRole; `git status` shows that
  session editing `setupSync.ts` now). Filtered output contains ZERO errors in this ticket's files.
- Anti-vacuity: removing the `animationend` listener (1 failed/3), the HandFan per-commit layout effect
  (1 failed/3) and the per-commit publish in useHandDockClear (1 failed/2) each fail their new test; restored, green.

Skipped:
- Visual check at 1280x720 / 1366x768 / 1920x1080 - visual check pending: ports :8100/:5273 are held by the
  narrowed sweep; orchestrator to take the shots when free (1280 + tactical dock + two cards is the key frame).
- `npm run build` - not run (no imports/assets/Vite config moved; one new import of the existing
  `useDomPresence` hook in TurnControls).

For the orchestrator:
- The squeezed dock at 1280+tactical+two cards is ~296px wide with the emblem hidden; confirm in the shots
  that the header reads acceptably (tabs are icon-only there by the existing container queries).
- The toast shift assumes its 520px max-width, so a short toast shifts slightly further left than strictly
  needed when the slot is close - confirm it still reads as "centred over the hand" in the shots.
- Tone/motion: no new animations added; the only motion change is measuring AFTER the existing zoneRise
  finishes, so panels land on their final edges instead of jumping 18px later.

### Attempt 2

Reviewer CHANGES_REQUESTED (4 items) + visual check (ports free). All four addressed, visual check done:

1. `FloatingMapToolbar.module.css` - hand panel no longer declares height/max-height at all: it STRETCHES
   between `top: max(--map-viewport-top + 8px, 100vh - panel-bottom - 520px)` and
   `bottom: max(8px, min(chip-bottom + 54px, 100vh - viewport-top - 128px))`, so no calc can go
   negative/invalid. Decided placement: normally the panel opens above the chip (shrinking as the chip
   rises, body scrolls); only when the chip is within ~120px of the top bar does the bottom cap engage and
   the panel anchor under the top bar at >=120px height, extending down over the chip. Test rewritten for
   the tall-panel case (+ anti-vacuity by construction: the old max-height/140px-floor assertions inverted).
2. `hooks/useDecisionZone.ts` - MutationObserver attributeFilter gains `data-collapsed` and
   `data-tutorial-id`, so a CSS-only collapse re-checks slot-presence selectors. New test toggles exactly
   those attributes; removing them from the filter fails it (1 failed/5, restored).
3. `BottomHandDock.module.css` - 260px floor dropped: `--dock-w` capped by `max(0px, --dock-avail)`, so
   the clamp holds even when avail < 260px.
4. `hooks/useHudMetric.ts` - fallback comment softened: the variables are the shared set; older consumers
   (StatusPhasePanel 6px/0px, MoveRouteBox, TutorialTour 0px) still carry their own fallbacks.

Visual check (narrowed sweep `AUDIT_ONLY=phase=strategy,pendingStrategy=tactical_action`, 10 tests passed,
plus a temporary 1280 spec, since deleted):
- `fuzz_reports/windows/shots/official/phase-strategy-c0c1bd3a__official-random-seed1__1366.png` and `__1920.png`
  (+ mixed-seed2 and the flows/pax variants from the same run): strategy table up, own slot hidden,
  hand folded to its bar, chip clear above the turn panel.
- `fuzz_reports/windows/shots/official/pendingStrategy-tactical_action-76b05161__official-random-seed1__1366.png`
  and `__1920.png`: tactical dock left, hand open between it and the two PLAYED strategy slots - no overlap.
- `fuzz_reports/windows/shots/official/t0520-tactical__1280.png`: at 1280x720 the squeezed dock (~285px,
  icon tabs, 3 tiles + tools) fits between the tactical window and the slot; chip sits 12px above the
  turn panel (measured in-page: chip css bottom 366px = turn panel top 366px - the post-zoneRise
  re-measure works live).
- `fuzz_reports/windows/shots/official/t0520-tactical-cardspanel__1280.png`: "Your cards" panel rect
  top 112 / bottom 300 / height 188, chip top 303 - panel ends just above the chip, top stays under the
  top bar. Its header's top-right corner sits under the Warfare prompt / zoom float at this size (the
  prompt docks top-centre and the panel opens at the right edge) - body fully readable; flagged below.
- `fuzz_reports/windows/shots/official/t0520-strategy-up__1280.png` + `t0520-strategy-minimised__1280.png`:
  slot hidden while the table is up; minimised, the empty slot ("Pick a Strategy Card") reappears and
  the hand expands - the state-flag selector (incl. the new attributeFilter) works live.
- Dice toast: no save shows it at load (the watcher only toasts rolls that happen live), so no shot -
  covered by the CSS contract test (54px fallback + `--hud-right-w` shift).

QA attempt 2: `npx vitest --run src/domains/game-shell/components src/domains/dice src/hooks` - 109 files,
667 tests passed. `npx eslint` on TurnControls/BottomHandDock/FloatingMapToolbar/Notifications/dice/hooks -
clean. `npx tsc --noEmit -p tsconfig.app.json` - still red ONLY on the parallel session's setup files
(this run: `setup/room/FactionBoard.tsx` unused imports); filtered output has zero errors in this ticket's files.

For the orchestrator: (a) the cards-panel header corner under the Warfare prompt at 1280 - pre-existing
overlap zone (panel always opened at the right edge under the top bar), now bounded by the top bar;
decide if it wants a follow-up ticket. (b) tsc stays red on the other session's files - not this ticket's.
Tone/motion unchanged from attempt 1 (no new animations; measurements settle after existing entrances).

### Attempt 3

Orchestrator visual check of `t0520-tactical__1280.png`: at ~290px the header row collides (pause button,
"6"/"0" chips and undo squeezed/overlapping x≈510-590). Diagnosis: at <=420px the five icon+count tabs
alone are ~255px of the ~278px row, and the tools column (`minmax(max-content, 1fr)`) overflows its grid
track over them; `SecondaryQueueChip`'s button also lacks `data-tone`, so its long label never hides at
<=700px. Fix: two-row header at <=420px (tabs row 1 - relics/techs counts shed, actions/secrets/notes
counts kept; tools row 2 right-aligned: undo, hold/pause, boosts without count, queue icon-only, expand -
both rows wrap instead of overflowing, no text below 12px), plus `data-tone="queue"` on the queue chip so
the existing <=700px label-hide covers it. Then re-shoot 1280 + 1366 tactical with a temporary spec.

Done: `BottomHandDock.module.css` <=420px container now lays the header out as two grid rows (tabs /
right-aligned tools, both `flex-wrap: wrap`), sheds relics+techs tab counts and the boosts count (aria-labels
keep them), keeps actions/secrets/notes counts + pause + expand; `SecondaryQueueChip.tsx` button gains
`data-tone="queue"`. New layout tests in `BottomHandDock.test.tsx` pin the two-row rule, the shed counters
and the queue chip's data-tone; breaking the single-column rule fails the test (1 failed/6, restored).

Re-shot (temporary spec, deleted after; servers :8100/:5273):
- `fuzz_reports/windows/shots/official/t0520-tactical__1280.png` - dock 289px at x408-697: row 1 tabs
  (3 / 3 / 6 counts + icon-only relics/techs), row 2 Undo / Hold (pause) / Boosts / expand, all cleanly
  separated (measured in-page: bar 78px tall, no two header buttons overlap). Fan unchanged below.
- `fuzz_reports/windows/shots/official/t0520-tactical__1366.png` - same two-row header, clean; dock still
  ends before the PLAYED slots, tactical window clear on the left.

QA attempt 3: `npx vitest --run src/domains/game-shell/components src/domains/dice src/hooks src/styles` -
112 files, 684 tests passed. `npx eslint src/domains/game-shell/components/BottomHandDock` - clean.
`npx tsc --noEmit -p tsconfig.app.json` - no errors in this ticket's files (remaining errors are the other
worker's `setup/**`, per instructions ignored). No commit. Status back to review.
