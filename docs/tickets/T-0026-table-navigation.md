---
id: T-0026
title: Jump between the map and the player areas with one click
status: done
owner: designer
scope: frontend
created: 2026-12-02
---

## Goal

Click a player's field next to the board (or their row in the turn order) and the view glides to
that player's area under the board, exactly like pressing 1-8. A bar at the top then shows all
players and a clear "Back to map" button. The floating panels step aside, so the area you jumped to
is fully visible. For recording, one key hides the whole interface and leaves the board.

## Context

- The keyboard part exists: `frontend/src/hooks/useKeyboardShortcuts.ts` (1-8, Shift+1-8, `[`, `]`,
  `G`, `B`, `Home`) with `domains/search/searchHits.ts` (`jumpToSearchHit`).
- The problem (screenshot `06-area1.png`): after pressing 1 the phase panel covers the player's name
  and leaders, and the turn panel, strategy card and hand dock cover the planets.
- Files: `PannableMapView.tsx`, `BoardHud.tsx`, `PlayerStatsArea.tsx`, `PlayerStatsHex.tsx`,
  `GameStatePanel.tsx` (turn order), `TurnControls`, `TacticalActionWindow`, `BottomHandDock`,
  `ResourceBar`, `KeyboardShortcutsModal.tsx`, `frontend/src/hooks/useScrollToPlanet.ts`.
- Needs T-0021, T-0024 and T-0025 finished (shared files).

## Steps

1. `frontend/src/domains/navigation/tableNav.ts` (new) - one module for "jump to seat / seat on the
   board / objectives / back to map"; the shortcuts hook, clicks and the seat bar all call it. It
   remembers the last seat, so the same key or a second click goes back.
2. `frontend/src/domains/navigation/useTableView.ts` (new) - `"board"` or `"areas"` from the map
   scroller's position (IntersectionObserver, no scroll handler that renders).
3. `SeatBar.tsx` + css (new) - visible in the `"areas"` view at the top of the map viewport:
   "Back to map (B)", one chip per player (key, emblem, name, VP, active mark), "Objectives (G)". The
   current seat is marked. Reachable by keyboard.
4. `PlayerStatsArea.tsx` - the name hex is a button "Go to <faction>'s player area" with a hover
   state. The strategy card number, the Say button, the token drag (T-0021) and panning keep working
   (a click that travelled is a pan).
5. `GameStatePanel.tsx` - a row in the turn order jumps to the area, Shift+click to the seat on the
   board.
6. In the `"areas"` view the phase panel, turn panel, strategy card, tactical window and lenses fold
   to slim edges and the hand dock to its header; back on the board everything is where it was. The
   decision centre and any window that needs an answer from the viewer never fold.
7. Jumps align the row under the seat bar with its left edge visible.
8. `ResourceBar` - the tactic count is a second source for dragging a command token (T-0021's
   `useTokenDrag`), for when the own stat hex is off screen.
9. Clean view for recording: `H` hides header, panels, dock, toolbar and chat and leaves the board,
   the pieces and the players' hands; `H` or Esc brings everything back. If a decision for the viewer
   arrives, the interface comes back by itself.
10. Left over from T-0025, small screens (1366 x 768):
    - the resource bar shows no planet resources and influence there. Make room in the tab bar (for example
      the seven theme swatches behind one button) so that resources and influence stay visible;
    - the tactical window covers the lower part of the phase panel. When the two would overlap, the phase
      panel folds to its header for the tactical action and unfolds afterwards.
11. `KeyboardShortcutsModal.tsx` - new entries. Tests: `tableNav`, `SeatBar`, stat hex click vs pan,
    folding with and without an open decision, `H` while typing.

## Done when

- From the map: one click to any player's area, one click or key back; works at zoom 40 % and 100 %.
- At 1920 x 1080 the whole row of the chosen player is visible after the jump.
- Nothing the viewer must answer is ever hidden.
- Reduced motion: jumps are instant.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/navigation src/domains/map src/domains/game-shell src/hooks
npx vitest --run src/domains/navigation src/domains/map src/domains/game-shell src/hooks src/domains/search
npm run build
```

## Out of scope

- The content of the player areas, phone layout, the tutorial (T-0027), the backend.

## Result

- New `domains/navigation/`: `tableNav` (one module for every way around the table), `useTableView`, `SeatBar`, `FoldTab`,
  `cleanView`, `hudRoom`, `usePanSafeClick`, tests; `styles/cleanView.css`. The shortcuts hook, stat hexes, turn order and
  seat bar all use `tableNav`.
- Keys and clicks: `1`-`8`, click on a name hex or a turn order row = that player's area (the same key again = back);
  with Shift = their field on the board; `[` `]` = previous / next area; `G` = objectives; `B`, `Home`, "Back to map" =
  the exact spot on the board that was left; `H` = clean view (`Esc` leaves it); dragging the `T` count of the resource
  bar = command token; theme button = the seven swatches.
- In the areas view the phase panel, turn panel, strategy card and tactical window fold to tabs, the hand to its header.
  Decision centre, status panel, Space Cannon response, the viewer's own strategy pick and a hand over the limit never
  fold. With little height the phase panel folds during a tactical action.
- The player rows fit the screen width (were fixed at 2150 px). Resources and influence are visible at 1366 px.
- Decided: the clean view also hides the tactical window in the viewer's own turn (made for recording; `H` brings the
  next step back). It ends by itself when a decision arrives or the turn begins.
- QA: `tsc`, `eslint src e2e`, full vitest (216 files, 1318 tests) and `npm run build` green. Sheets at 1366, 1920, 2560 px.
- Skipped: other players' hands in the clean view with two real clients, a real decision ending the clean view (simulated
  only), E2E (at the end of the block).