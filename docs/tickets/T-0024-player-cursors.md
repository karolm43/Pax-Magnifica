---
id: T-0024
title: See the other players' hands over the board
status: done
owner: designer
scope: frontend
created: 2026-12-02
---

## Goal

In a game with friends you see where everybody is looking: a hand in the player's colour with the
name moves over your map, like in Tabletop Simulator. When a player drags ships or a command token,
you see those pieces in that hand. You can switch off your own pointer or the others' in Settings.

## Context

- Needs T-0020 (server relay) and T-0021 (`heldStore`, `HeldPieces`).
- Contract: `docs/rules/R44.md` §44.8.
- Every viewer has another zoom, scroll and board rotation (`GameData.boardTurns`), so screen pixels
  are useless: a pointer travels as tile + offset, or as a vector from the lattice pivot when it is
  not over a tile, and that vector is turned by each viewer's `boardTurns`.
- Files to read: `frontend/src/domains/network/useBackendPush.ts` (every message it does not know
  refetches the whole game - presence must not), `NetworkPanel.tsx`,
  `frontend/src/domains/map/{useBoardTurns.ts,boardRotation.ts}`,
  `frontend/src/entities/geometry/{latticeRotation,tilePositioning}.ts`,
  `frontend/src/domains/map/components/renderer/MapRenderLayer.tsx`,
  `frontend/src/domains/settings/components/SettingsModal.tsx`, `frontend/src/state/appStore.ts`.

## Steps

1. `frontend/src/domains/presence/boardPoint.ts` - pure conversion between a client point and the
   contract's pointer, both ways, with zoom and `boardTurns`.
2. `frontend/src/domains/network/useBackendPush.ts` - presence messages go to the presence store and
   never invalidate queries; the open socket is offered to the sender. Reconnect clears all hands.
3. `frontend/src/domains/presence/usePresenceSender.ts` - sends at most every 50 ms with a trailing
   message, only when something changed, only when the viewer has a seat in a network game, the tab
   is visible and the setting is on. Leaving the map, hiding the tab and opening another tab send a
   null pointer.
4. `frontend/src/domains/presence/presenceStore.ts` - last pointer and pieces per player. A hand
   fades after 5 s without movement and disappears with a null pointer.
5. `frontend/src/domains/presence/PlayerHands.tsx` + css - the layer above units and below windows,
   constant screen size, no pointer events. An open hand, a closed hand while holding, a name tag in
   the player's colour, pieces from `HeldPieces`. Movement is interpolated between messages with
   `transform` in one animation frame loop, outside React renders. Reduced motion: no interpolation.
6. Settings, "Display": "Show other players' hands" and "Show my hand to other players", both on.
7. Tests: conversion round trip for zoom 0.4 / 1 and all six turns, throttle and trailing send, no
   query invalidation on presence, fade and removal, both settings.
8. `frontend/e2e/network-game.e2e.ts` is outside this role's write access: report the scenario (two
   browsers, A moves over tile X, B sees A's hand on tile X) to the orchestrator.

## Done when

- Two browsers with different zoom and rotation show the hand over the same spot of the same tile.
- Dragging ships shows the same ships in the other browser.
- With five moving hands the map does not re-render (React Profiler: no commits of
  `InteractiveMapRenderer`) and no `web-data` request is sent.
- Solo and local games send nothing and show nothing.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/presence src/domains/network src/domains/settings src/domains/map src/state
npx vitest --run src/domains/presence src/domains/network src/domains/settings src/domains/map src/state
```

## Out of scope

- The backend, pointers outside the map tab, drawing or pinging on the board, hands for bots.

## Result

- New in `domains/presence/`: `boardPoint.ts`, `presenceStore.ts`, `usePresenceSender.ts`, `PlayerHands.tsx` + css,
  three test files. Changed: `useBackendPush.ts`, `MapRenderLayer.tsx`, `SettingsModal.tsx`, `appStore.ts`.
- QA: `tsc`, `eslint` clean; vitest for the ticket's folders and `src/styles` 41 files / 223 tests passed. Two
  browsers with zoom 0.4 and 0.75 and a rotated board: same spot on tiles 000, 101 and 301, dragged ships and the
  token visible, about 19 messages a second, no map commits, no `web-data` requests.
- Decided: units of another faction dragged in God-Mode are not shown to the others (the message has no owner
  field; God-Mode is not normal play).
- Skipped: five hands at once, reconnect and reduced motion by hand (unit tests only). E2E scenario: T-0030.