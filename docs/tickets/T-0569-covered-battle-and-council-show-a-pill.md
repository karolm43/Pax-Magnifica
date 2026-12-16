---
id: T-0569
title: A battle or Galactic Council hidden under the production window shows a "waiting" pill that brings it forward
status: open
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
