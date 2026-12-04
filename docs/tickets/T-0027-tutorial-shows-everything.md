---
id: T-0027
title: A tutorial that shows every part of the screen and lets you try it
status: done
owner: designer
scope: frontend
created: 2026-12-02
---

## Goal

A new player learns the whole screen from the tutorial: where everything is, how to move around, how
to hold pieces, what each tab is for, and the nice things that are easy to miss (lore on cards,
faction voices, the chronicle, searching the board). Short chapters can be played one by one, and the
tour lets you do the thing instead of only reading about it.

## Context

- Today: one tour of 8 steps on the map (`tourSteps.ts`), the guide "How to play"
  (`tutorialContent.ts`), milestone tips (`milestones.ts`), help buttons (`microHelps.ts`).
- Known mistakes: the tour and the guide say "scroll to zoom", but the wheel scrolls and
  Ctrl + wheel zooms. The tabs Objectives, General, Player and Players, the search, Ctrl+click and
  lore are not mentioned at all.
- Texts are English, short and without numbers from cards. Every sentence about the interface must be
  checked in the code or the running game.
- Needs T-0021, T-0022, T-0024, T-0025 and T-0026 finished: the tutorial describes their result.

## Steps

1. `tourSteps.ts` - the tour becomes chapters with their own steps; the offer and the guide can start
   one chapter or all of them, and finished chapters are remembered (`tutorialStore.ts`):
   - **The board**: pan, zoom (Ctrl + wheel, + / -, 0), systems and planets, hover cards, right click
     for system details, lenses.
   - **Getting around**: click a player's field, keys 1-8, seat bar, "Back to map", G, search (/).
   - **Your pieces**: drag the command token to activate, drag ships, scoop cargo with right click or
     Ctrl, the free cargo strip, flight plan, undo.
   - **Your turn**: What now?, turn panel, strategy card, component, transaction, pass, hold.
   - **Cards**: the hand, dragging an action card, secret objectives, promissory notes.
   - **The tabs**: Objectives, General (technologies and decks), Player (your faction sheet: units,
     abilities, leaders, what you can build), Players (everyone).
   - **The story**: lore on cards and planets, the Lore button on the faction sheet, faction voice
     lines, the event log and the Chronicle of the Empire.
   - **At the table**: the others' hands, chat and whispers, settings for pointer, sound and theme,
     clean view (H), bug report.
2. A step can open the tab it describes and return to the map afterwards (a small navigation store
   that `GameMapPage` reads, the way `deckSearchStore` works).
3. A step can wait for the player to do it ("Press 1", "Press B", "Open a card"): the callout shows
   the task, ticks it off when it happens, and Next is always available. Such steps never need a legal
   game action and never change the game state.
4. `targets.ts` - ids for the new regions (tabs, seat bar, own stat hex, faction sheet, lore button,
   search, chat). A test checks that every id used by a step exists in a component.
5. `tutorialContent.ts` - fix the mistakes; new chapters "Moving pieces", "Tabs and panels",
   "Shortcuts" and "Lore and sound" with "Show me" buttons that start the matching tour chapter.
6. `milestones.ts`, `microHelps.ts`, `coachHint.ts` - align with the token drag and the cargo strip;
   new first-time tip when the player first holds a ship with cargo space.
7. Tests: chapter order and memory, steps that switch tabs, tasks ticking off, missing targets
   skipped, guide content.

## Done when

- Every tab, floating panel, toolbar button and shortcut is mentioned in a tour chapter or the guide;
  the result lists what is where.
- The whole tour runs in the strategy phase and in the action phase, as host, as guest and solo,
  without a dead end.
- Esc, arrow keys, reduced motion and screen readers work as before.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/tutorial src/pages
npx vitest --run src/domains/tutorial src/pages
npm run build
```

## Out of scope

- A scripted practice game, translations, the phone layout, changing the features it describes.

## Result

- New: `navigation/mainTabStore.ts`, `tutorial/{tourPlace,tourTasks,useTourStep}.ts`, `TourChapterList`. Changed: the whole
  `domains/tutorial`, the tab switch in `GameMapPage`, and `tutorialTarget` ids on 23 existing components.
- Tour: 8 chapters, 47 steps, 10 of them with something to try. Finished chapters are remembered; a chapter ends with "Stop
  here" or the next one. Steps open their tab or the areas; afterwards tab, scroll and lens are as before (a changed zoom stays).
- Guide: new chapters Tour of the screen, Tabs and panels, Moving pieces, Shortcuts, Lore and sound; "Show me" buttons.
- Found and fixed: no component carried the `coach` target; "Restart tour" in the main menu started a tour without a game;
  the tour was offered on top of the setup window; long guide chapters ran under the footer.
- Decided: the Strategy Card table is hidden during tour steps that are not about it; the toolbar button "Restart tour" is
  now "Tour of the screen" and opens the list of chapters; Esc first closes what the player opened, then the tour.
- QA: `tsc`, `eslint src`, full vitest (216 files, 1339 tests) and `npm run build` green; two text edits after that
  were checked with `tsc`, `eslint` and the tutorial tests. Whole tour walked by script: strategy phase as host (1366,
  1920), action phase as host (1366) and as guest (1920); every task done for real at 1920.
- Skipped: E2E, reduced motion and a screen reader by hand, status and agenda phase, the phone layout.
