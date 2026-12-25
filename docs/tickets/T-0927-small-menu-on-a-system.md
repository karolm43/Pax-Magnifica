---
id: T-0927
title: A click on a system opens the small menu again, and outside your turn only System details
status: done
owner: builder
scope: frontend
created: 2026-12-25
---

## Goal

A click on a system opens the small menu "Activate system / System details", also on your own turn, in place of the newer bubble. The system stays highlighted while the menu is open. When you cannot activate the system, the menu holds only "System details".

## Context

- The user (2026-12-25): "jak nie jest twoja tura i klikniesz na system to pojawia się stare okno activate system / system details, ja bym chciał żeby to stare okno było też jak jest twoja tura, nie to nowe, ale podświetlenie systemu zostaw, a jak nie jest twoja tura to jest dostępne tylko system details".
- It replaces the look of the bubble from `docs/UI_DECISIONS.md` (b) and decision 53 of `docs/plans/ui-refactor.md`. The rule that no path activates a system by itself stays: the menu is the question.
- Today there are two windows:
  - the bubble, `frontend/src/domains/map/components/ActivationConfirm.tsx`: name, token cost, Activate, More info. Every path asks through it (`useConfirmAndActivate.ts`: map click, token drag, the button Activate system; and `frontend/src/domains/strategy/cards/Warfare.tsx`);
  - the menu, `frontend/src/domains/map/components/MapTile.tsx:223-243` with `frontend/src/shared/ui/ContextMenu/ContextMenu.tsx`: it opens only where a direct activation is not possible, and still offers "Activate system" there, on the turn of another player too.
- The highlight comes from `activationAsk` (`MapTile.tsx:328`), so it stays as long as the menu is driven by the same ask.

## Steps

1. `ActivationConfirm.tsx` draws the small menu in the look of `ContextMenu` (its rows, icons and styles, no copy of them): "Activate system" and "System details". A click on the first activates at once, without a second question. The paths, the ask, the legality check, Escape, Enter, a press outside, zoom and the clamp to the window work as before.
   - Il Na Viroset keeps its text "Activate again (Il Na Viroset: both tokens return, your turn ends)"; Warfare says that no token is placed.
2. `MapTile.tsx`: where the system cannot be activated by the viewer now (not their turn, action used, own token there, a window open), the menu holds only "System details". Nothing there calls `confirmAndActivate`. Right click opens the details as before.
3. Remove what is no longer used: the bubble's markup and CSS, the disabled row "Activate system (no active player)".
4. Texts of the tutorial that say "confirm the bubble" (`frontend/src/domains/tutorial/{tutorialContent,tourSteps,microHelps,coachHint}.ts`, `guides/tacticalAction.ts`) say what to click now.
5. The e2e selectors in `move-ships`, `tactical-flow` and `popover-scale` use the dialog "Activate system" with the button "Activate". `popover-scale.e2e.ts` belongs to T-0926: list the line for the orchestrator, change the other two.
6. `docs/UI_DECISIONS.md` (b): the new rule with date and ticket.
7. Tests: own turn, legal system: the menu with both rows, the highlight, one request after one click; not your turn, own token there, action used, a window open: only System details and no request; token drag, the button Activate system, Warfare and Il Na Viroset; Escape and a press outside send nothing and drop the highlight.

## Done when

- On your turn a click on a legal system highlights it and opens the menu with both rows; "Activate system" activates it with that one click.
- On the turn of another player, and wherever the system cannot be activated, the menu has only "System details".
- Token drag, the button "Activate system" and Warfare ask through the same menu.
- The user accepts it in the running game. `## Result` has `### Anti-vacuity`.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/map src/domains/strategy/cards src/domains/tutorial src/shared/ui/ContextMenu
npx vitest --run src/domains/map src/domains/strategy src/domains/tutorial src/domains/game-shell/components/TurnControls src/shared/ui/ContextMenu
npm run e2e -- tactical-flow.e2e.ts move-ships.e2e.ts
```

## Out of scope

- The system details window, the hover card of a system, which systems are legal.
- `Token*`, `overlays*`, `SmoothPopover*` (T-0926) and `frontend/src/domains/map/components/layers/**` (T-0148).

## Result

### Changed files

- `frontend/src/shared/ui/ContextMenu/ContextMenu.tsx` — extracted `ContextMenuPanel` (title + rows in the context-menu look); `ContextMenu` uses it.
- `frontend/src/domains/map/components/ActivationConfirm.tsx` — draws the question with `ContextMenuPanel`: rows "Activate system" (Il Na Viroset / Warfare wording in its label) and "System details"; click on the first activates at once. Bubble markup, cost display and note paragraph removed.
- `frontend/src/domains/map/components/ActivationConfirm.module.css` — deleted (bubble CSS no longer used).
- `frontend/src/domains/map/components/MapTile.tsx` — tile menu holds only "System details"; old "Activate system" row and disabled "(no active player)" row removed. Click where `canActivateTileNow` still asks through `confirmAndActivate`.
- `frontend/src/domains/map/components/ActivationConfirm.test.tsx`, `MapTile.activation.test.tsx` — updated to the menu, new cases for non-activatable systems and StrictMode.
- `frontend/src/domains/tutorial/{tutorialContent,tourSteps,microHelps,coachHint}.ts`, `guides/tacticalAction.ts` — texts say to choose "Activate system" in the menu.
- `frontend/e2e/{tactical-flow,move-ships,popover-scale}.e2e.ts` — selectors use menu "Activate system" + menuitem "Activate system" (`popover-scale.e2e.ts` only lines 99-101; the rest of that file belongs to T-0926).
- `docs/UI_DECISIONS.md` — section (b) updated with the 2026-12-25 decision (T-0927).

`useConfirmAndActivate.ts` needed no code change (kept as the one gate; cleanup still cancels a pending ask).

### QA

- `npx tsc --noEmit -p tsconfig.app.json` — pass (No errors found).
- `npx eslint src/domains/map src/domains/strategy/cards src/domains/tutorial src/shared/ui/ContextMenu` — pass (No issues found).
- `npx vitest --run src/domains/map src/domains/strategy src/domains/tutorial src/domains/game-shell/components/TurnControls src/shared/ui/ContextMenu` — pass (625 passed, 0 failed).
- `npm run e2e -- tactical-flow.e2e.ts move-ships.e2e.ts` — **skipped**: instruction said no Playwright while another e2e run uses the machine; selectors updated, to be run by the orchestrator.
- `popover-scale.e2e.ts` (also changed by T-0926): lines 99-101 now use the same menu "Activate system" + menuitem "Activate system" selectors as `move-ships.e2e.ts`; the rest of the file was left untouched.

### Risk cases and their tests

- Own turn, legal click: menu with both rows, highlighted system, one `activateSystem` after one click — `MapTile.activation.test.tsx` "own turn, legal system…".
- Not your turn / own token / action used / window open: only "System details", no highlight, no request — same file, parameterized 4 cases + "System details in the activation menu…".
- Token drag still asks first and posts only on confirm — `hooks/useTokenDrag.test.tsx` "takes one token off the pile, asks first, and activates on confirm".
- Button "Activate system" path (`activateMode` → `activateRequest` → `useTurnActions` → `confirmAndActivate`) unchanged; ask point carried — `ActivationConfirm.test.tsx` "pickActivateTile carries…" and `MapTile.activation.test.tsx` activate-mode illegal-target case.
- Warfare — `ActivationConfirm.test.tsx` two "Warfare variant…" tests and `Warfare.test.tsx`.
- Il Na Viroset — `ActivationConfirm.test.tsx` "shows the Il Na Viroset text…".
- Escape / press outside: no request and highlight dropped — `MapTile.activation.test.tsx` Escape and press-outside cases; `ActivationConfirm.test.tsx` Esc/outside-click case.
- Cancel/unmount/game switch: no stale confirm posts — `ActivationConfirm.test.tsx` game-switch and unmount cases; `MapTile.activation.test.tsx` unmounting tile; `useTokenDrag.test.tsx` unmounting pool.
- StrictMode double mount leaves no pre-mount ask and keeps a new one — `ActivationConfirm.test.tsx` "StrictMode double mount…".

### Anti-vacuity

1. Reverted the `MapTile` gate (`canActivateTileNow = false && …`): `MapTile.activation.test.tsx` 5 failed (`expected null not to be null` on the own-turn menu/highlight tests); restored → green (625 pass).
2. Temporarily renamed the second `ActivationConfirm` row to "More info": `ActivationConfirm.test.tsx` (2) and `MapTile.activation.test.tsx` (2) failed with `Unable to find an accessible element with the role "menuitem" and name "System details"`; restored → green.
3. Temporarily restored an old "Activate system" row in `MapTile`'s non-activatable tile menu: the 4 non-activatable cases failed (`expected […] to have a length of 1 but got 2`); restored → green.
4. Removed `cancel()` from `ActivationConfirm`'s outside pointerdown handler: "outside click resolves false…" and MapTile "a press outside closes the menu…" failed (`expected <div class="_menu…"> to be null`); restored → green.
5. Removed the unmount cleanup `return () => cancelActivationAsk()` in `ActivationConfirm`: "unmounting the game view clears the pending ask…" failed; restored → green, then full QA above re-run green.
6. Attempt 3: with the `if (event.detail > 1) return` guard still at the top of `MapTile.handleDossierOpen`, the four new detail-2 tests failed — map pick `expected "spy" to be called once with arguments: ['NE3c', 'system']`, route pick `expected "spy" to be called once with arguments: ['NE3c']`, move pick `expected 'NE3c' to be null`, activate mode `expected null to deeply equal { position: 'NE3c', x: 120, y: 140 }`. Moved the guard below the `mapPick`, `routePick`, `moveMode` and `activateMode` branches (directly before the activation question / tile menu) → `MapTile.activation.test.tsx` 15 passed, `vitest src/domains/map` 283 passed; the double-click on "Activate system" test still passed.

### Running game for the user (5323)

- `node scripts/ui_refactor_dev.mjs action --port=5323` started detached (PID 29700, backend 8150); `http://127.0.0.1:5323/game` answers HTTP 200. Untracked `scripts/ui_refactor_dev.mjs` and `saves/t0867/` left as they were.
- In that save (`action`): action phase, round 2, it is **the Clan of Saar (red, P1, Wojszlob — your human seat)'s turn**, with 1 action left.
  - Own turn: click a legal system on the board → highlight + menu "Activate system / System details"; clicking "Activate system" activates.
  - Not your turn: end/pass the turn (or use God Mode to make another player active); on another player's turn a click opens only "System details". A system that already has your token, an used action or an open window shows the same single row on your own turn.
- Screenshots at 2560x1440: `frontend/test-results/T-0927/own-turn-menu.png` and `frontend/test-results/T-0927/outside-turn-menu.png` (the second taken on a scratch 5324 copy with the turn moved to green, then that scratch server was stopped).

### Attempt 2

- Clamp: one implementation in `ContextMenu.tsx` (`clampMenuStyle` + measurement in `ContextMenuPanel`, margin 8, under `--map-viewport-top` and inside the window). `ContextMenu` and `ActivationConfirm` both pass `position` to the panel; `ActivationConfirm`'s `box` state/measuring effect and `ContextMenu`'s `adjusted` state/clamp effect are gone.
- Tests: clamp test mocks `getBoundingClientRect` as 200x120 and checks right, bottom and top-bar clearance (`ActivationConfirm.test.tsx`); Enter is sent with `userEvent.keyboard("{Enter}")` to the focused menuitem; `MapTile.activation.test.tsx` adds the double-click on "Activate system" case (detail 1 on the row, then detail 2 on the hex below → one request, no new ask). `MapTile` now ignores a map click with `event.detail > 1` so the second click cannot ask again for the hex below.
- Comments: removed "bubble" wording from `appStore.ts` (280, 293, 761), `useConfirmAndActivate.ts` (6-7, also replacing "tile menu" as a path), `PannableMapView.tsx` (303), `ActivatePrompt.tsx` (14), `Warfare.tsx` (74, 83), `MapTile.tsx` (178-189, 206), `useTokenDrag.test.tsx` (89, 106); `docs/UI_DECISIONS.md` (b) lists map click, command-token drag, the Activate system button and Warfare instead of "tile menu".
- QA re-run: `tsc` pass; ticket `eslint` pass; ticket `vitest` pass (626 passed, 0 failed). No Playwright.
- Anti-vacuity (Attempt 2): (1) commented out `if (event.detail > 1) return` in `MapTile.tsx` → double-click test failed (`expected <div class="_menu…"> to be null`), restored → green; (2) made `clampMenuStyle` return the raw point → clamp test failed (`expected 1024 to be 816`), restored → green.
- Preview stopped: listeners on 5323 (node PID 29700) and 8150 (python PID 38776) killed; both ports down, nothing else touched. `scripts/ui_refactor_dev.mjs` and `saves/t0867/` left untracked. Status `review`.

### Attempt 3

- `MapTile.tsx`: moved the double-click guard to directly before the activation question / tile menu, after the `mapPick`, `routePick`, `moveMode` and `activateMode` branches; a detail-2 click now reaches map picks, route picks, move picking and the activate-mode target pick, while the hex-under-the-menu second click after "Activate system" is still ignored.
- Tests in `MapTile.activation.test.tsx`: detail-2 click reaches `mapPick.onPick`, `routePick.onPick`, `pickMoveTile` (deselects the same source) and `pickActivateTile`; the double-click on "Activate system" test stays.
- QA: `npx tsc --noEmit -p tsconfig.app.json` pass; `npx eslint src/domains/map/components/MapTile.tsx src/domains/map/components/MapTile.activation.test.tsx` pass; `npx vitest --run src/domains/map` pass (283 passed, 0 failed). Red run with the guard at the top recorded as `### Anti-vacuity` item 6. No Playwright. Status `review`.
