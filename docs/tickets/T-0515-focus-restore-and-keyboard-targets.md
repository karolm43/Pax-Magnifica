---
id: T-0515
title: Focus returns where it was after a scene or window pill; checkboxes are not typing targets; M finds Keleres home
status: open
owner: builder
scope: frontend
created: 2026-12-14
---

## Goal

After an exploration or relic scene closes, or a minimized strategy window is restored from its pill, keyboard focus is
lost (it lands on the page body), so keyboard players must click again. While a blocking scene is up, the window pill
underneath stays clickable. A checked checkbox counts as a "typing" field, so single-key shortcuts stop working after
ticking one. The M (home) shortcut does not find the home tile of a Keleres seat. This ticket fixes all four.

## Context

- T-0490 nits (`docs/tickets/T-0490-*.md:112-115`): "dock pill stays clickable; no focus restore on scene close; hero dice
  moment not a blocking scene; `awaitingMapPick` marker has no fallback". Scene hook: `frontend/src/hooks/useBlockingScene.ts`;
  scenes `frontend/src/domains/exploration/ExplorationOverlay.tsx`, `frontend/src/domains/relics/RelicRevealScene.tsx`.
- T-0462 nits (`docs/tickets/T-0462-*.md:72-74`): "PromptDock restore focus, checkbox inputs count as typing targets";
  "chip/pill-restore focus for the dock is not covered". Pills: `frontend/src/shared/ui/PillTray.tsx`,
  `frontend/src/domains/strategy/PromptDock.tsx` (owned by designer T-0497 - this ticket must wait for it).
- Typing-target check: `frontend/src/hooks/useKeyboardShortcuts.ts` (T-0425); Keleres home tile nit (T-0425 row).
- Hero dice moment as a blocking scene: `frontend/src/domains/game-shell/components/KeyMoments/**` uses `useBlockingScene`
  the same way the exploration scene does.

## Steps

1. `frontend/src/hooks/useBlockingScene.ts` - remember `document.activeElement` when a scene opens, restore it on close
   when it is still in the DOM; while a scene blocks, pills are `aria-disabled` and ignore clicks; `awaitingMapPick`
   falls back to releasing after the scene if its marker never appears.
2. `frontend/src/shared/ui/PillTray.tsx` / `PromptDock.tsx` - restoring a window from its pill focuses the window's first
   focusable control.
3. `frontend/src/hooks/useKeyboardShortcuts.ts` - only text-entry inputs (text, search, number, textarea,
   contenteditable) are typing targets; checkboxes/radios/buttons are not. M resolves a Keleres seat's home tile.
4. Tests (by role): `useBlockingScene.test.ts`, `PillTray` / `PromptDock` restore test, `useKeyboardShortcuts.test.ts`.

## Done when

- Focus restored after scene close and pill restore; pills inert during a scene; shortcuts work after ticking a
  checkbox; M works for Keleres - each with a test.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/hooks src/shared/ui src/domains/strategy
npx vitest --run src/hooks src/shared/ui src/domains/strategy src/domains/exploration src/domains/relics
```

## Out of scope

- Visual styling of pills and scenes; new shortcuts.
