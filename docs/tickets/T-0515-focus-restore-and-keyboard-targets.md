---
id: T-0515
title: Focus returns where it was after a scene or window pill; checkboxes are not typing targets; M finds Keleres home
status: done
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

## Result

- `frontend/src/hooks/useBlockingScene.ts` - `useBlockingSceneOpen` now tracks the last element focused outside any
  blocking scene (`focusin` + the element focused at mount) and, when the scene closes, re-focuses it if it is still
  in the DOM and focus was lost (body/gone), in a layout effect after the commit that un-hides the waiting windows.
  The mount capture is the `awaitingMapPick` fallback at hook level: an instance that mounts while a scene marker is
  already up (its marker never appeared to it) still releases (`false`) and restores on close. Focus taken inside a
  scene is never remembered.
- `frontend/src/shared/ui/DraggablePill.tsx` (immediate neighbour - the pill button lives here, `PillTray.tsx` only
  holds the tray/keys) - while a blocking scene is open the pill renders `aria-disabled` and ignores pointer down
  and clicks, so it cannot restore its window over the scene. `AppModal` itself untouched.
- `frontend/src/shared/ui/PillTray.tsx` - new `focusFirstFocusable(container)` helper (first enabled, non-hidden
  focusable control).
- `frontend/src/domains/strategy/PromptDock.tsx` - restoring from its pill focuses the dock's first focusable
  control once shown again; returning from behind a newer window does not steal focus.
- `frontend/src/hooks/useKeyboardShortcuts.ts` - typing targets are now only text/search/number inputs, textarea,
  select and contenteditable (also via the `contentEditable` property, which jsdom needs); checkboxes, radios and
  buttons no longer silence the shortcuts.
- M / Keleres: already worked - `homeSystemPosition` in `useMapKeyboardShortcuts.ts` resolves a Keleres seat from
  web-data `homePosition` (T-0463) and `useMapKeyboardShortcuts.test.ts` already covers it (`keleresm` at 301 /
  `94new`). No production change there; test re-run green.
- Tests (by role/name): `useBlockingScene.test.tsx` (restore on close, no-op when the remembered element is gone,
  mount-while-open fallback), `useKeyboardShortcuts.test.ts` (checkbox/radio/button not typing; text/search/number/
  textarea/select/contenteditable still are), `PillTray.test.tsx` (`focusFirstFocusable`), `DraggablePill.test.tsx`
  (inert under a scene, live again after), `PromptDock.test.tsx` (pill restore focuses inside the dock).

### Anti-vacuity

Each production change was temporarily disabled in its own file only (edit tool), the new test run, then restored:

- `useBlockingScene.ts` (restore call disabled): `restores the pre-scene focus...` and the mount-while-open fallback
  test FAILED - `AssertionError: expected <body>...` (activeElement stayed `<body>`, 2 failed / 3 passed).
- `useKeyboardShortcuts.ts` (checkbox/radio treated as typing again): `a focused checkbox, radio or button is not a
  typing target` FAILED - `expected "spy" to be called 1 times, but got 0 times` (1 failed / 9 passed).
- `DraggablePill.tsx` (`sceneBlocked = false`): `is inert while a blocking scene is up` FAILED (1 failed / 1 passed).
- `PromptDock.tsx` (`focusFirstFocusable` call disabled): `restoring the dock from its pill puts keyboard focus
  inside the dock` FAILED - `AssertionError: expected <body>...` (1 failed / 17 passed).
- Restored: all six targeted files pass (50/50; see QA).

### QA (inside `frontend/`)

- `npx tsc --noEmit -p tsconfig.app.json` - exit 0.
- `npx eslint src/hooks src/shared/ui src/domains/strategy` - exit 0.
- `npx vitest --run src/hooks src/shared/ui src/domains/strategy src/domains/exploration src/domains/relics` -
  39 files, 269 tests, all passed.
- Extra targeted re-run after restoring the anti-vacuity disables, incl. the M/Keleres file:
  `npx vitest --run src/hooks/useBlockingScene.test.tsx src/hooks/useKeyboardShortcuts.test.ts
  src/shared/ui/PillTray.test.tsx src/shared/ui/DraggablePill.test.tsx src/domains/strategy/PromptDock.test.tsx
  src/domains/map/components/hooks/useMapKeyboardShortcuts.test.ts` - 6 files, 50 tests, all passed.

### Skipped / open

- No visual/browser check (jsdom covers focus/activeElement; a real-browser check of the hidden-wrapper restore is
  left to the next playtest).
- Interpretation note for review: the `awaitingMapPick` clause was implemented as the hook-level fallback above
  (mount-while-open still releases and restores), since `ExplorationOverlay.tsx` was outside this ticket's file
  scope; if a scene-side fallback was meant, it wants its own ticket.
- `act(...)` warnings on stderr in a few pre-existing `PromptDock` tests (async observer updates); tests pass.

### Attempt 2

Reviewer follow-ups (test-only; no production change):

- SHOULD_FIX `useBlockingScene.ts:56-60` - new test `does not steal focus on close when a live element outside the
  scene already has it`: phase 1 a textbox has focus at scene close, phase 2 a reaction-banner-like button outside
  the scene; both stay focused. The focused element's `focusin` is stopped before it reaches the hook (simulating
  focus another owner claimed), so the hook's memory still points at the pick button and only the `focusLost()`
  check prevents the steal.
  Anti-vacuity: with `focusLost()` removed from the restore condition (edited only in `useBlockingScene.ts`, then
  restored) the test FAILED - `AssertionError: expected <button></button> to be <input type="text" ...>` (focus
  stolen to the remembered pick button; 1 failed / 6 passed). Restored: passes.
- NIT fallback test renamed honestly to `a hook that mounts with the marker already up captures boot focus and
  restores it on close`, and a new test added: `fallback: a scene whose marker never appears never blocks the hook
  and is released (false) throughout` - unmarked scene content comes and goes, the hook stays `false`, and no
  restore is attempted on its removal.
- NIT `DraggablePill.test.tsx` inert test now also asserts pointer behaviour under a scene: pointer down + a long
  move + up neither moves the pill (`style.position` stays `""`) nor stores its position.
  Anti-vacuity: with the `onPointerDown` scene guard removed (edited only in `DraggablePill.tsx`, then restored)
  the test FAILED - `AssertionError: expected 'fixed' to be ''` (1 failed / 1 passed). Restored: passes.

QA re-run (inside `frontend/`): `npx tsc --noEmit -p tsconfig.app.json` exit 0;
`npx eslint src/hooks src/shared/ui src/domains/strategy` exit 0;
`npx vitest --run src/hooks src/shared/ui src/domains/strategy src/domains/exploration src/domains/relics` -
39 files, 271 tests, all passed.
