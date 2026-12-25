---
id: T-0927
title: A click on a system opens the small menu again, and outside your turn only System details
status: open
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
