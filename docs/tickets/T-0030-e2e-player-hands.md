---
id: T-0030
title: Browser test - the other player's hand points at the same tile
status: done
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

## Result

**Changed files**

- `frontend/e2e/network-game.e2e.ts` — new scenario "host + gość: ręka gospodarza nad tym samym
  kaflem, choć gość ma inny zoom i obróconą planszę"; the lobby/faction/start/intro/secret-objective
  steps of the first scenario moved into a shared `joinTwoPlayerGame(host, guest, link)` helper (only
  the body moved, every assertion kept). New local helpers: `guestLooksFromTheirSeat` (localStorage
  `zoomIndex` = 5, `ti4_settings.rotateBoardToSeat`), `boardZoom` (reads the applied CSS `zoom` or the
  `matrix()` scale of the board ancestor from the page), `tileCentre` (`#tile-000` corner + half a tile
  times that zoom; waits with `state: "attached"`, reads `getBoundingClientRect` — the element has no
  size of its own). The hand position is checked with a retrying `expect.poll` (< 3 px), the "hand is
  gone" step with `toHaveCount(0)`. No fixed sleeps.

**QA (ran in this session)**

- `cd frontend; npx playwright test` at HEAD before any edit — **10 passed** (3.2 min); no failures to
  classify.
- `cd frontend; npx tsc --noEmit -p tsconfig.app.json` — clean.
- `cd frontend; npx eslint e2e` — clean.
- `npx playwright test e2e/network-game.e2e.ts --repeat-each=3` — **9 passed** (2.9 min), i.e. the new
  scenario passed three times and the two existing scenarios still pass.
- `npx playwright test` after the edit — **11 passed** (3.2 min).

**Failures found and how each was classified**

- No application failure found; `frontend/src`, `src` and `tests` were not touched.
- During development the new scenario failed twice on its own setup, both times because the host's
  pointer at the centre of `#tile-000` was covered by interface the tests predate:
  1. the first-visit "Screen tour" offer (`aria-label="Screen tour"`) lay over the tile — the test now
     declines it with "Not now" (the documented first-visit offer, T-002x);
  2. after that, the "Strategy Cards on the table" overlay covered the tile centre — the test now
     collapses it with its own "Collapse strategy cards" control (the documented way to see the map
     during the strategy pick, T-002x).
  Both are test-side adaptations of the changed interface, not weakened assertions.

**Skipped checks**

- None. (`--network` LAN link was available, so neither network scenario skipped itself.)

**Open questions**

- None. The scenario follows the ticket literally: the host points at the centre of `#tile-000`, the
  guest checks its own `#tile-000`. Note that rotation pivots on tile 000 (`latticePivot`), so the
  rotation itself is proven by `board-rotation.e2e.ts`; this test proves the zoom/viewport-independent
  mapping of the hand to the same tile.
