---
id: T-0708
title: Floating windows keep their height when the map tab is hidden (T-0574 O4)
status: done
owner: builder
scope: frontend
created: 2026-12-18
---

## Goal

With the Player tab open, the strategy secondary window (Follow / Don't follow) and any other floating window
shows its full content and buttons. Today it collapses to a 120 px header and both buttons are cut at every width.
High severity.

## Context

- Report: `docs/audit/2026-12-15/WINDOWS_VERIFY.md` O4. Sidecar:
  `fuzz_reports/windows/shots/flows/pendingWindow-STRATEGY_SECONDARY-board-heavy-tokens-3543bc50__tests-factions-test_flows_board_states.py-test_heavy_token_b-bd45361f-gw3-74__1366.json`
  (window 391x102 = 120 layout px x 0.85; `no-clipped-button` red; same at 1920 and 2560).
- Cause (explore, confirm it): `BottomHandDock` lives in the map tab panel
  (`frontend/src/domains/game-shell/components/layouts/PannableMapView.tsx:296-299`, `GameMapPage.tsx:249-257`,
  tabs `keepMounted` `:210`). With the Player tab selected the map panel is `hidden`
  (`frontend/src/ds/forms.tsx:101-105`, `frontend/src/ds/ds.module.css:260-261`), so the dock rect top is 0.
  `useHandDockClear` (`BottomHandDock.tsx:667-670`, `frontend/src/domains/game-shell/components/BottomHandDock/useHandDockClear.ts:18-30`)
  then writes `--hand-dock-clear` = full viewport height, and `.modalFloating` (`ds.module.css:152-158`) hits its
  `max(120px, ...)` floor.
- Window: `frontend/src/domains/game-shell/components/SecondaryDecisionModal.tsx:312-329` (AppModal floating),
  buttons `:462-489`. AppModal: `frontend/src/shared/ui/AppModal.tsx:47-51,266-278`.
- Same variable feeds the battle / invasion scenes' bottom padding (`BattleOverlay.module.css:22-24`,
  `InvasionOverlay.module.css:21-23`) and `FullscreenWindow.module.css:31-36`; the fix must keep their values when
  the dock is visible.
- Tests: `frontend/src/shared/ui/AppModal.test.tsx:178,190,213`; no test for `useHandDockClear` today.

## Steps

1. `frontend/src/domains/game-shell/components/BottomHandDock/useHandDockClear.ts` - a dock that is not rendered
   (hidden ancestor, zero-size rect, `offsetParent === null`) clears 0, not the viewport height. Re-measure when it
   becomes visible again (tab switch).
2. `+frontend/src/domains/game-shell/components/BottomHandDock/useHandDockClear.test.ts` - hidden dock -> 0;
   visible dock -> viewport height minus its top; switch back -> remeasured.
3. Narrow sweep on the O4 key (QA); paste the `no-clipped-button` verdicts at 1366/1920/2560 in `## Result`.

## Done when

- The O4 key shows the whole secondary window with Follow and Don't follow at all widths.
- With the map tab visible, `--hand-dock-clear` is unchanged against today (battle and invasion bottoms intact).
- New test fails with the fix reverted.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components/BottomHandDock src/shared/ui
npx vitest --run src/domains/game-shell/components/BottomHandDock src/shared/ui
$env:AUDIT_ONLY="3543bc50"; npx playwright test -c e2e/audit/playwright.audit.config.ts windows.audit.ts
```

Back up `fuzz_reports/windows/shots/catalogue.json` before the narrowed run and restore it after.

## Out of scope

- The 120 px floor and window look in `ds.module.css` (designer).
- Strategy window placement O5 (T-0711).
- `frontend/src/entities/lore/**`.

## Result

- Changed: `frontend/src/domains/game-shell/components/BottomHandDock/useHandDockClear.ts` - `publish` now detects an
  all-zero dock rect (hidden ancestor, e.g. the hidden map tab panel keeping the dock mounted) and writes `0px`
  instead of the viewport height. `offsetParent` was not used because the dock is `position: fixed` and its
  `offsetParent` is null even when visible. Existing visible-dock math is unchanged.
- Changed: `frontend/src/domains/game-shell/components/BottomHandDock/useHandDockClear.test.tsx` - the ticket asked
  for a new `useHandDockClear.test.ts`, but `useHandDockClear.test.tsx` already existed (added with T-0703); the
  new cases were added there instead of creating a second test file for the same hook. Added: hidden dock -> `0px`,
  visible -> `101px`, hidden/show folded switches; and observer re-measure of a re-shown dock without a React commit.
- QA:
  - `npx tsc --noEmit -p tsconfig.app.json` -> TypeScript: No errors found.
  - `npx eslint src/domains/game-shell/components/BottomHandDock src/shared/ui` -> No issues found.
  - `npx vitest --run src/domains/game-shell/components/BottomHandDock src/shared/ui` -> 38 files / 317 tests passed.
  - Narrow sweep (`$env:AUDIT_ONLY="3543bc50"; npx playwright test -c e2e/audit/playwright.audit.config.ts windows.audit.ts`)
    -> 2 passed (2.3 m). `catalogue.json` backed up to `%TEMP%` before and restored after.
- `no-clipped-button` verdicts (key `pendingWindow=STRATEGY_SECONDARY|board=heavy-tokens`, files gw3-74 and gw3-83):
  - 1366x768 -> `true` - "4 enabled button(s) fully inside their window" (window 391x325).
  - 1920x1080 -> `true` - "4 enabled button(s) fully inside their window" (window 460x382).
  - 2560x1440 -> `true` - "4 enabled button(s) fully inside their window" (window 498x413).
  - (1280x720 also `true`, same detail, window 391x325.)
- Skipped checks: other keys/windows were not run (narrowed sweep only), backend QA skipped (frontend-only change).

### Anti-vacuity

- With `useHandDockClear.ts` reverted to the original `top = clientToLayoutPx(rect.top)` formula,
  `npx vitest --run src/domains/game-shell/components/BottomHandDock/useHandDockClear.test.tsx` failed 2/6:
  - `clears 0 when the dock is hidden and re-measures when it becomes visible (T-0708)` -
    `AssertionError: expected '768px' to be '0px'`.
  - `re-measures a re-shown dock when the resize observer reports it (T-0708)` -
    `AssertionError: expected '768px' to be '0px'`.
- After restoring the fix: 6/6 passed.
