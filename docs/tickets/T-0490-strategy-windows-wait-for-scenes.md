---
id: T-0490
title: Strategy windows wait until an exploration or relic scene is finished; loading shows the card header
status: open
owner: builder
scope: frontend
created: 2026-12-13
---

## Goal

A strategy primary or secondary window never opens over an unfinished exploration scene ("Done exploring", "Draw
Cultural") or a relic reveal (OK button): it waits, and appears as soon as the scene is closed, with any picks the
player already made kept (PT-03, one decision window at a time). While a primary step loads, the window shows the
card's name and colour header instead of an empty "Loading..." box (PT-09).

## Context

- Findings: `docs/audit/playtest_2026-12-13/REPORT.md` PT-03 (`official-4p/000516.png`, 913, 917-920; pax-6p
  160-161), PT-09 (`official-4p/000158.png`).
- Layout rule: `AGENTS.md` "Window layout" (decision windows never cover each other).
- Exploration: `frontend/src/domains/exploration/ExplorationOverlay.tsx:331-345` (server-driven: active while
  `gameState.activeExploration != null && gameState.productionGrant == null`; "Done exploring" `:301-312` calls
  `actions.finish`); it is a `FullscreenWindow` with `data-fullscreen-overlay` (`:116-119`), not a stack member.
- Relic: `frontend/src/domains/relics/RelicRevealWatcher.tsx:31-98` - local playback of `gameState.relicReveal`
  (grace timer `:57-68`, 16 s auto-close `:70-77`), portal-renders `RelicRevealScene` (`RelicRevealScene.tsx:144`).
- Strategy primary: `frontend/src/domains/game-shell/components/StrategyPrimaryStepModal.tsx:38-43,67,74-93,100-110`
  (AppModal floating minimizable; `shell.title` already built at `:45-57` before the prompt loads).
  Secondary: `frontend/src/domains/game-shell/components/SecondaryDecisionModal.tsx:116-128,303-306`.
- Stack: `frontend/src/shared/ui/AppModal.tsx:53-110` (`useFloatingStack` / `useWindowStack`) has no controlled
  "minimized" prop; DO NOT change `AppModal.tsx` (T-0495 owns it). Keep the strategy window mounted with `hidden`
  (the way `PromptDock.tsx` hides a waiting dock, T-0456) so picks survive.
- DOM-marker pattern to copy: `frontend/src/domains/offers/DecisionColumn.tsx:37-62` `useOtherWindowOpen`
  (MutationObserver on `body`). Do not edit `DecisionColumn.tsx` (T-0496 owns it): write a new hook.
- Tests: `StrategyPrimaryStepModal.test.tsx`, `frontend/src/domains/relics/RelicRevealScene.test.tsx`.

## Steps

1. `+frontend/src/hooks/useBlockingScene.ts` - `useBlockingSceneOpen(): boolean`, true while any element with
   `data-blocking-scene` is in the DOM (MutationObserver, same shape as `useOtherWindowOpen`).
2. `frontend/src/domains/exploration/ExplorationOverlay.tsx` - root carries `data-blocking-scene` while unfinished
   (not while the player has hidden it to the "Exploration - show" button? - keep it while hidden too: the
   exploration is still unfinished).
3. `frontend/src/domains/relics/RelicRevealScene.tsx` - root carries `data-blocking-scene`.
4. `StrategyPrimaryStepModal.tsx`, `SecondaryDecisionModal.tsx` - while `useBlockingSceneOpen()` is true the
   window is mounted but `hidden`; it shows when the scene closes. PT-09: the loading body renders the card header
   (`shell.title`, hue) above "Loading...".
5. `+frontend/src/hooks/useBlockingScene.test.tsx` and `StrategyPrimaryStepModal.test.tsx` - scene marker present
   -> strategy window not visible; removed -> visible with its state; loading body shows the card name.

## Done when

- No strategy window paints over an exploration or relic scene; it appears right after.
- Tests of step 5 green; `### Anti-vacuity`: the "hidden while a scene is open" test fails with step 4 reverted.
- Visual check deferred to the next playtest (say so in `## Result`).

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/hooks src/domains/exploration src/domains/relics src/domains/game-shell/components
npx vitest --run src/hooks src/domains/exploration src/domains/relics src/domains/game-shell/components
```

## Out of scope

- `AppModal.tsx` (T-0495), `DecisionColumn.tsx` (T-0496), the reveal banner (T-0491), backend.
