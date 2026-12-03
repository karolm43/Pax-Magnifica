---
id: T-0030
title: Browser test - the other player's hand points at the same tile
status: open
owner: builder
scope: frontend
created: 2026-12-02
---

## Goal

A browser test proves that in a network game the guest sees the host's hand over the same spot of the
same tile, although the guest has another zoom and a rotated board, and that the hand disappears when
the host leaves the map.

## Context

- Contract: `docs/rules/R44.md` §44.8. Feature: T-0020, T-0021, T-0024 (`frontend/src/domains/presence/`).
- Files to read: `frontend/e2e/network-game.e2e.ts` (the two-browser lobby flow to reuse),
  `frontend/e2e/fixtures.ts`, `frontend/e2e/board-rotation.e2e.ts`.
- `#tile-<position>` is an element without its own size: its top left corner is the tile's corner, and
  the tile centre is that corner plus (172.5, 149.5) times the zoom. Wait for it with
  `state: "attached"`.

## Steps

1. `frontend/e2e/network-game.e2e.ts` - new scenario:
   - host: `enableSkipShortcuts(host)` before the first `goto`; guest: localStorage `zoomIndex` = `"5"`
     and `ti4_settings` with `rotateBoardToSeat: true` before the first `goto`;
   - start the two-player game as the existing scenario does (move shared steps to a helper instead of
     copying them), both skip the intro, the host clicks "Skip setup (random)";
   - the host moves the mouse over the centre of `#tile-000`;
   - the guest sees `getByRole("group", { name: "Host's hand" })`, its top left corner within 3 px of
     the centre of the guest's own `#tile-000` (use a retrying assertion: the hand glides);
   - the host opens the "Objectives" tab (`exact: true`); the guest's hand count becomes 0.
2. Read the zoom from the page instead of hard-coding it.

## Done when

- The new scenario passes three times in a row, the other scenarios of the file still pass.
- No fixed sleeps in the test.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint e2e
npx playwright test e2e/network-game.e2e.ts --repeat-each=3
```

## Out of scope

- Everything outside `frontend/e2e/`. A failure caused by the application is reported, not fixed here.
