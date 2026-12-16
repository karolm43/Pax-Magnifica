---
id: T-0569
title: A battle or Galactic Council hidden under the production window shows a "waiting" pill that brings it forward
status: done
owner: builder
scope: frontend
created: 2026-12-14
---

## Goal

When a production grant opens while a space combat or the Galactic Council is pending, the fullscreen production
window covers that window completely and nothing on screen says a battle or the council is waiting. After this ticket
the covered window shows its pill in the shared tray ("Battle waiting" / "Council waiting"); clicking it hides the
production window to its existing "Open production" pill and shows the covered window. Nothing is resolved
automatically.

## Context

- Findings `docs/audit/2026-12-14/SHELL_REVIEW.md`: SC-17 (`:92`), SC-18 (`:93`); pattern 4 (`:133-134`).
  The audit sidecar `stacked` passes by design, so only shots and tests prove this.
- Production already hides to a tray pill: `frontend/src/domains/production/ProductionOverlay.tsx:940-972`
  (`setHidden`, `ReturnPill` via `usePillTray`, "Open production").
- Battle already has a tray pill when minimized / not joined: `frontend/src/domains/battle/BattleOverlay.tsx:826-855`
  (`DraggablePill`, T-0515/T-0521) - reuse it with a "waiting" title instead of a new component.
- Council (`frontend/src/domains/agenda/AgendaOverlay.tsx`) has no pill yet - use `frontend/src/shared/ui/DraggablePill.tsx`
  the same way the battle does.
- Pill tray: `frontend/src/shared/ui/PillTray.tsx:37` (`usePillTray`), `:112` (`usePillKey`, unique numbers, T-0521).
- Scene signal pattern: `frontend/src/hooks/useBlockingScene.ts:20,29` (`[data-blocking-scene]`,
  `useBlockingSceneOpen`). The covering signal must be a similar small shared hook/selector, not a prop chain through
  the game shell; production publishes it only while its window is visible (not while hidden to the pill).
- Layers only from `frontend/src/styles/zIndexVariables.css`. Tests query by role.
- Runs after the designer tickets that own these files: T-0565 (production), T-0567 (battle), T-0568 (agenda).
- Director 2026-12-16: T-0641 moves production out of its fullscreen window into the action panel. Run this
  ticket after T-0641 and start with a re-check: if the production panel no longer covers a pending battle or
  council at 1366 and 1920, close the ticket as superseded (shots in `## Result`); otherwise apply the steps with
  "production panel" in place of "production window".

## Steps

1. `frontend/src/hooks/` - a hook that reports "a covering production window is visible" (attribute selector like
   `useBlockingSceneOpen`), with tests in `+frontend/src/hooks/useCoveringWindow.test.tsx`.
2. `ProductionOverlay.tsx` - mark its visible window with the covering attribute; expose hide-to-pill so a click on a
   waiting pill can hide it (existing `setHidden`).
3. `BattleOverlay.tsx` - while a pending battle is covered, render its `DraggablePill` titled "Battle waiting"; click
   hides production and shows the battle.
4. `AgendaOverlay.tsx` - same with a "Council waiting" pill.
5. Tests: battle and council pills appear only while covered and disappear when the production window is hidden or
   closed; click shows the covered window (by role).

## Done when

- With a production grant over a pending combat or council, a named pill is in the tray; one click shows the waiting
  window; production returns from its own pill. Shots of both cases at 1366 in `## Result`.
- `useBlockingScene.test.tsx` and `PillTray` tests stay green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/hooks src/domains/production src/domains/battle src/domains/agenda src/shared/ui
npx vitest --run src/hooks src/domains/production src/domains/battle src/domains/agenda src/shared/ui
```

## Out of scope

- Which decision the engine waits on (no backend change), the order of windows other than production over
  battle/council, visual restyling of the pills.

## Result

### Re-check after T-0641 (2026-12-16)

Applied the steps with "production panel" in place of "production window": something was still overlapped after
the re-check, and the waiting pill is the chosen fix for it.

Code evidence:
- The granted-production panel is now a 620 px action-panel frame at the fixed top-left anchor
  (`TacticalActionWindow.module.css:35-36`, `ProductionOverlay.tsx:92-116`), layered on
  `--z-grant-window` 3180 (`zIndexVariables.css:56`, `ProductionOverlay.module.css:11-13`).
- `BattleOverlay` renders through `FullscreenWindow` (`BattleOverlay.tsx:506`; import at `:5`) into
  `#ds-portal-root`, whose stacking context is `--z-app-modal` 3500 (`ds/base.css:74-77`). The battle
  therefore sits ABOVE the production panel (`z-battle-overlay` 2900 inside the portal root). At 1366 and 1920
  the battle is fully visible and the production panel is behind it; a production grant during combat was
  actually covered by the battle.
- `CouncilWindow` portals to `document.body` (`CouncilWindow.tsx:233,350`) at `--z-overlay-window` 2700
  (`AgendaOverlay.module.css:25`), BELOW the production panel 3180. At REVEAL the panel overlaps 620 px of the
  Council (15% of its area at 1366, 18% at 1920); at 1366 it overlaps the left part of the "Reveal agenda 1"
  button box (x 558..808 vs panel right edge 640; button centre 683 remains clickable) and at 1920 it covers
  the lower-left seat/history area. At VOTE the overlap is 4% (1366, panel only 58 px tall) / 12% (1920). The
  council centre and primary button centre are not covered, but the window is still overlapped at both widths.

Re-check shots (before the change, same save + free production grant):
- `fuzz_reports/windows/shots/official/T-0569-combat__1366.png` and `__1920.png` - battle fully visible, panel hidden
  behind it (`#ds-portal-root` 3500 above grant 3180).
- `fuzz_reports/windows/shots/official/T-0569-council__1366.png` and `__1920.png` - council visible, panel overlaps
  its lower-left (15% / 18%).
- `fuzz_reports/windows/shots/official/T-0569-council-vote__1366.png` and `__1920.png` - VOTE overlap 4% / 12%;
  `T-0569-council-reveal__*` are the same REVEAL frames.

### Changed files

- `+frontend/src/hooks/useCoveringWindow.ts` - `COVERING_WINDOW_SELECTOR = "[data-covering-window]"` and
  `useCoveringWindowOpen()` (MutationObserver, same DOM-read pattern as `useBlockingSceneOpen`).
- `+frontend/src/hooks/useCoveringWindow.test.tsx` - marker enters/leaves, already-present mount, attribute toggle.
- `frontend/src/domains/production/ProductionOverlay.tsx` - the visible grant frame carries
  `data-covering-window`; hidden state returns the existing "Open production" `ReturnPill` (no marker).
- `frontend/src/domains/battle/BattleOverlay.tsx` - while `useCoveringWindowOpen()` and a pending battle is
  active, renders `.BattleReturnPill` (existing `DraggablePill` in the tray) labelled "Battle waiting"; click
  sets `productionHidden` true and `battleHidden` false.
- `frontend/src/domains/agenda/AgendaOverlay.tsx` - same with `DraggablePill` in the tray, storage key
  "Galactic Council", labelled "Council waiting"; click hides production and shows the Council.
- `frontend/src/domains/agenda/AgendaOverlay.module.css` - `.waitingPill` (shadow only; tray owns layout).
- `frontend/src/domains/production/ProductionOverlay.grantLayer.test.tsx` - marker appears on the visible frame,
  disappears on Hide, returns on "Open production".
- `+frontend/src/domains/battle/BattleOverlay.waiting.test.tsx` - pill in tray while covered, click effects,
  pill disappears when coverage ends.
- `frontend/src/domains/agenda/AgendaOverlaySpecial.test.tsx` - "Council waiting" only while covered, click
  hides production and shows the Council dialog by role, no pill without coverage.

After shots (1366; 1920 counterparts exist with `__1920`):
- `fuzz_reports/windows/shots/official/T-0569-after-combat-covered__1366.png` - production panel + "Battle waiting"
  pill in the tray.
- `fuzz_reports/windows/shots/official/T-0569-after-combat-shown__1366.png` - after click: battle back, production
  hidden to "Open production".
- `fuzz_reports/windows/shots/official/T-0569-after-council-covered__1366.png` - production panel + "Council waiting"
  pill in the tray.
- `fuzz_reports/windows/shots/official/T-0569-after-council-shown__1366.png` - after click: Council back,
  "Open production" pill in the tray.
Both sizes verified via a throwaway Playwright driver on the isolated :8100/:5273 stack (ports were free; servers
started by the builder and stopped afterwards; `.mjs` drivers removed).

### QA (inside `frontend/`)

- `npx tsc --noEmit -p tsconfig.app.json` - passed.
- `npx eslint src/hooks src/domains/production src/domains/battle src/domains/agenda src/shared/ui` - passed.
- `npx vitest --run src/hooks src/domains/production src/domains/battle src/domains/agenda src/shared/ui` -
  91 files / 825 tests passed.
- Skipped: backend QA (frontend only), full `npm run e2e` / `e2e:windows` sweeps (targeted Playwright driver and
  unit tests used instead).

### Anti-vacuity

Temporarily reverted the three production hunks with the edit tool (removed `data-covering-window` from
`ProductionOverlay.tsx`; gated the covered branch in `BattleOverlay.tsx` and `AgendaOverlay.tsx` with
`&& false`), then ran the focused suite:
- `ProductionOverlay.grantLayer.test.tsx:210` - `expect(element).toHaveAttribute("data-covering-window")` failed
  ("Expected the element to have attribute: data-covering-window").
- `BattleOverlay.waiting.test.tsx` - both tests failed: `Unable to find role="button" and name "Battle waiting"`
  (the existing return pill "Return to the battle" rendered instead).
- `AgendaOverlaySpecial.test.tsx` - the T-0569 test failed at
  `expect(screen.queryByRole("dialog", { name: "Galactic Council - agenda phase" })).toBeNull()` (the full
  uncovered Council rendered instead of the waiting pill).
Restored the hunks and re-ran the same focused suite: 4 files / 37 tests passed; full QA above green (825 tests).

Open notes:
- In the live combat state the battle portal root (3500) still sits above the grant window (3180); T-0569's
  waiting pill now hides the battle to its tray pill while production is shown, so the production panel is
  reachable during a combat grant and the battle returns on click. The pre-existing T-0440 layer order itself
  (grant window vs `#ds-portal-root`) was not changed (out of scope: `styles/zIndexVariables.css` / `ds/base.css`).
- `CouncilWindow` portals to `document.body` (2700) while `BattleOverlay` portals to `#ds-portal-root` (3500);
  left as is (out of scope), the waiting pills cover both cases.

### Attempt 2

Reviewer CHANGES_REQUESTED addressed.

**Battle half - superseded, pill removed.** The re-check stands: `BattleOverlay` is a `FullscreenWindow`
portaled into `#ds-portal-root` (`ds/base.css:74-77`, `--z-app-modal` 3500) while the production grant frame is
`--z-grant-window` 3180 (`ProductionOverlay.module.css:11-13`, `zIndexVariables.css:56`), so production never
covers a pending battle. Removed `useCoveringWindowOpen` / `setProductionHidden` / the "Battle waiting" pill and
click path from `BattleOverlay.tsx` (`BattleOverlay.tsx:925-934` now just `if (hidden) ...`), deleted
`BattleOverlay.waiting.test.tsx`, and fixed the stale "grant above battle" comments in `BattleOverlay.tsx`,
`ProductionOverlay.tsx`, `ProductionOverlay.module.css` and `ProductionOverlay.grantLayer.test.tsx`.
Added `BattleOverlay.grant.test.tsx`: renders `BattleOverlay` with `activeCombat` and a visible
`data-covering-window` marker, asserts the `Space combat:` dialog is rendered and no "Battle waiting" / return
pill is rendered. Live re-shoot `T-0569-attempt2-combat__{1366,1920}.png`: battle dialog mounted (full size),
battle `z` 2900 in portal `z` 3500, production frame mounted behind at `z` 3180, `waitingPill: false`.

**Council half - keep the waiting pill, full swap chosen over a partial overlap.** Council (`CouncilWindow`
portals to `document.body`, `z-overlay-window` 2700) is partly covered by the production frame (3180):
15%/18% of its area at REVEAL (1366/1920), 4%/12% at VOTE; at 1366 the panel overlaps the left part of the
Reveal button box (x 558..808 vs panel right 640). I kept the full swap to the "Council waiting" pill instead of
raising the Council layer: putting the fullscreen Council above 3180 (e.g. between `--z-grant-window` and
`--z-minimized-pill`) would cover the whole production grant panel, making it unreachable with no visible pill
back (violating "the production panel stays reachable/visible elsewhere"); leaving the Council below 3180
blocks part of its primary control. The swap keeps the production panel fully usable and gives the Council a
named way back (`Council waiting` -> click hides production to its "Open production" pill and shows the Council).
`AgendaOverlay.tsx` still uses the shared `useCoveringWindowOpen` marker; `waitingPill` is now a non-tray
`DraggablePill` pinned at the top-right below the map tools row: `top: calc(max(--map-viewport-top,
--banner-slot-h) + 48px)`, `left: calc(100vw - 20px)`, `translateX(-100%)`, `z: --z-minimized-pill` (3490)
in `AgendaOverlay.module.css`. Measured with Playwright (attempt 2 shots):
- 1366: pill `(1238,162,109x45)`, production panel `(20,488,620x212)`, Hide `(566,492,65x27)` -> pill overlaps
  production 0x0 and Hide 0x0; pill overlaps top bar 109x0 (y=162 > header bottom 60 and > map viewport top 114).
- 1920: pill `(1792,162,109x45)`, production panel `(20,488,620x524)` -> 0x0 overlap; top bar 109x0.
Why full swap is safe here: the production panel remains completely visible/reachable at both sizes; the pill
clears the panel controls and the map zoom/events/sound row (y 120..148 at both widths).

Added StrictMode double-mount test in `AgendaOverlaySpecial.test.tsx`: one "Council waiting" pill, drag stores the
base pill key and never a `#2` claim. Updated the existing T-0569 agenda test (pill no longer asserts tray group).

Re-shoot (ports :8100/:5273 were busy, never touched; used isolated 8101/5274, stopped afterwards):
- `fuzz_reports/windows/shots/official/T-0569-attempt2-council-covered__1366.png` and `__1920.png` - production
  panel with `Council waiting` pinned top-right below the map tools row, no overlap with Hide/panel/top bar.
- `fuzz_reports/windows/shots/official/T-0569-attempt2-council-shown__1366.png` and `__1920.png` - after click:
  Council dialog full-screen, production hidden to "Open production" pill in the tray.
- `fuzz_reports/windows/shots/official/T-0569-attempt2-combat__1366.png` and `__1920.png` - battle dialog stays
  visible above the production grant panel; no waiting pill.

QA (inside `frontend/`):
- `npx tsc --noEmit -p tsconfig.app.json` - passed.
- `npx eslint src/hooks src/domains/production src/domains/battle src/domains/agenda src/shared/ui src/styles` -
  passed.
- `npx vitest --run src/hooks src/domains/production src/domains/battle src/domains/agenda src/shared/ui
  src/styles` - 94 files / 842 tests passed.
- Skipped: backend QA (frontend only), full `npm run e2e` / `e2e:windows` sweeps.

### Anti-vacuity (Attempt 2)

Temporarily edited production pairs only (edit tool): `BattleOverlay.tsx` returned null when
`[data-covering-window]` existed, and `AgendaOverlay.tsx` gated the covered branch with `&& false`. Focused run
`npx vitest --run src/domains/battle/BattleOverlay.grant.test.tsx src/domains/agenda/AgendaOverlaySpecial.test.tsx -t
"T-0569|production grant panel open|StrictMode|waiting"` failed 3 tests:
- `BattleOverlay.grant.test.tsx` - `Unable to find role="dialog" and name /^Space combat:/`.
- `AgendaOverlaySpecial.test.tsx` "shows 'Council waiting' only while covered..." - the uncovered Council dialog
  rendered instead of the pill (`expected <div class="_overlay_c40177"...> to be null`).
- `AgendaOverlaySpecial.test.tsx` StrictMode test - `Unable to find role="button" and name "Council waiting"`.
Restored both hunks; full QA above green (94 files / 842 tests).

