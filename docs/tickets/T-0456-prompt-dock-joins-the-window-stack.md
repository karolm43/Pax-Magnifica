---
id: T-0456
title: Strategy primary dock steps join the floating window stack
status: done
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

## Progress

- Done: `useWindowStack` + exported `WaitingWindows` in `AppModal.tsx`; `PromptDock.tsx` uses them
  (data-ds-window, hidden while waiting, pill); CSS top clears top bar/banner; `PromptDock.test.tsx` written.
- QA green (see Result).

## Result

Approach: step 1 option B (register with the same stack) - rendering through `AppModal` would replace the
dock's own top-centre frame and PromptShell-hosted controls with a modal header. One stack only: the stack
membership logic moved out of `AppModal` into a shared hook, used by both.

Files:
- `frontend/src/shared/ui/AppModal.tsx` - new exported `useWindowStack(shown, label, minimizable)` (the former
  inline raise/drop/rename/front/waiting logic, unchanged behaviour); `WaitingWindows` exported; `AppModal` uses them.
- `frontend/src/domains/strategy/PromptDock.tsx` - registers in the stack while not minimized; stamps
  `data-ds-window` (Decisions column yields); while waiting it stays mounted with `hidden` (picks survive) and
  shows its pill; front-window handles (`WaitingWindows`) sit next to the "−" in the hosted header or dock bar;
  restoring the pill raises it to the front.
- `frontend/src/domains/strategy/StrategyPrompt.module.css` - `.topDock` top = max(70px, top bar + 8px,
  banner slot + 8px); `.topDock[hidden] { display: none }`; `.dockBar` gap/align for the handle chips.
  z-index unchanged (`--z-app-modal`).
- `+frontend/src/domains/strategy/PromptDock.test.tsx` - 4 tests: dock waits behind fleet pool (concealed,
  named in front header + pill, picks kept, back on close); handle swaps front; minimize leaves/restores the
  stack; Decisions column collapses while the dock is open.

QA (frontend/):
- `npx tsc --noEmit -p tsconfig.app.json` - no errors.
- `npx eslint src/domains/strategy src/shared/ui` - no issues.
- `npx vitest --run src/domains/strategy src/shared/ui src/domains/offers src/domains/game-shell/components`
  - 134 files, 820 tests passed.

Skipped / deferred: visual check at 1280x800 deferred to T-0459. `npm run build` not run (no import/asset/Vite
change outside typed modules). Backend QA not applicable.

For the orchestrator: minimizing the dock still unmounts its content (pre-existing behaviour, unchanged);
only the *waiting* state keeps picks. Say if minimize should keep picks too.
(Orchestrator: routed to T-0457, not changed here.)

### Attempt 2

Reviewer SHOULD_FIX: anti-vacuity record. No code changes in this attempt.

### Anti-vacuity

Reverted `frontend/src/domains/strategy/PromptDock.tsx` and `StrategyPrompt.module.css` to `HEAD`
(`git show HEAD:<file> > <file>`, `git diff --stat` empty for both; `AppModal.tsx` kept, since the test imports
only `AppModal` / `useFloatingStack`, which exist at HEAD too). `npx vitest --run src/domains/strategy/PromptDock.test.tsx`:
4 of 4 failed:
1. "waits behind a newer window..." - `AssertionError: expected <div class="_topDock_…"> to be null`: the old dock
   stays a visible `dialog` behind the fleet pool (the overlap this ticket fixes).
2. "the front window's handle brings the dock to the front..." - `TestingLibraryElementError: Unable to find …
   button "Show waiting window: Construction - place a structure"`: the old dock is not in the stack, so the
   front window does not name it.
3. "minimizing the dock leaves the stack; restoring..." - `AssertionError: expected [] to deeply equal
   [ 'Construction - place a structure' ]`: the old dock never registers.
4. "the Decisions column collapses..." - `Expected the element to have attribute: data-collapsed`: the old dock
   has no `data-ds-window`.

Restore: both files copied back from a scratchpad backup; SHA-256 equal to the pre-revert values
(PromptDock.tsx `C4BC7789…CCE70`, StrategyPrompt.module.css `C0AB4C95…3DFB`).
`npx tsc --noEmit -p tsconfig.app.json` - no errors (exit 0).
`npx vitest --run src/domains/strategy/PromptDock.test.tsx` - 1 file, 4 tests passed.

## Out of scope

- Pill positions (T-0457), the Trade table (T-0458), any backend change.
