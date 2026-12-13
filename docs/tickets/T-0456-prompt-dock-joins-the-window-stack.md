---
id: T-0456
title: Strategy primary dock steps join the floating window stack
status: open
owner: designer
scope: frontend
created: 2026-12-13
---

## Goal

When a strategy primary step is shown as a top dock (for example Construction's "place a structure") and another
decision window opens (for example "Fleet pool exceeded"), the two never overlap: the newer window is in front,
the dock waits as a named chip/pill and comes back when the front window is done - the same behaviour every other
floating decision window already has. The Decisions column also collapses while the dock is open.

## Context

- Layout rule (user decision 2026-12-09, `AGENTS.md` "Window layout"): decision windows never cover each other
  or the top bar; stacking layers only from `frontend/src/styles/zIndexVariables.css`.
- Dock: `frontend/src/domains/strategy/PromptDock.tsx:15-31` - a plain `<div role="dialog">` with local
  `useState(minimized)`; CSS `frontend/src/domains/strategy/StrategyPrompt.module.css:549-555`
  (`position: fixed; top: 70px; z-index: var(--z-app-modal, 3500)`). It never registers in the stack and carries
  no `data-ds-window`.
- Reached from `frontend/src/domains/game-shell/components/StrategyPrimaryStepModal.tsx:96`
  (`mode === "dock"`), modes in `frontend/src/domains/strategy/cards/index.ts:48`.
- Stack (T-0435): `frontend/src/shared/ui/AppModal.tsx:47-200` - `useFloatingStack` (`:53`), `raiseWindow` /
  `dropWindow` (`:60`, `:124`), `front` / `waiting` (`:139-141`), `WaitingWindows` chips (`:69-81`), concealed
  frames (`frontend/src/ds/overlays.tsx:306,325`, `frontend/src/ds/ds.module.css:121`).
  Decisions column yields to `[data-ds-window]` (`frontend/src/domains/offers/DecisionColumn.tsx:37,108-113`).
- Overlapping window: `frontend/src/domains/map/components/RemovalWindowModal.tsx:128-138` (AppModal floating
  minimizable, used by `FleetPoolModal.tsx:46-47`).
- Stack tests: `frontend/src/shared/ui/AppModal.test.tsx:40-130`; `DecisionColumn.test.tsx:72`.

## Steps

1. `frontend/src/domains/strategy/PromptDock.tsx` - take part in the floating stack: either render through
   `AppModal` (floating, minimizable, keeping the top-dock position) or register with `useFloatingStack` and stamp
   `data-ds-window` the same way `AppModal` does. Prefer the first if the dock look survives; no second stack.
2. `frontend/src/domains/strategy/StrategyPrompt.module.css` - adjust only what step 1 needs.
3. `+frontend/src/domains/strategy/PromptDock.test.tsx` - dock open, then a floating minimizable AppModal opens:
   the dock is concealed and named in the front window's waiting chip; closing the front window shows the dock
   again with its picks kept; the Decisions column collapses while the dock is open.

## Done when

- Dock + fleet-pool window never paint over each other; the dock's state survives the wait.
- Test of step 3 green; existing `AppModal` / `DecisionColumn` / `StrategyPrimaryStepModal` tests green.
- Visual check at 1280x800 is deferred to T-0459 (say so in `## Result`).

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/strategy src/shared/ui
npx vitest --run src/domains/strategy src/shared/ui src/domains/offers src/domains/game-shell/components
```

## Out of scope

- Pill positions (T-0457), the Trade table (T-0458), any backend change.
