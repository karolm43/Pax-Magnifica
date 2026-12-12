---
id: T-0440
title: A production grant opened during combat shows its production window above the battle
status: done
owner: builder
scope: frontend
created: 2026-12-12
---

## Goal

When a card gives a player a production during combat (e.g. Crimson Subatomic Splicer after a ship is
destroyed), the battle status line says "<player>: producing units" AND that player actually sees the
production window on top of the battle. After producing, the battle window is back.

## Context

- Finding item 9 (`docs/audit/2026-12-09/WINDOWS_REVIEW.md:50`): shots 18.2 `COMBAT_ASSIGN_HITS|productionGrant`,
  19.3 `COMBAT_RETREAT|productionGrant`.
- Grant model: `src/core/game_state.py:1192-1211` (`ProductionGrant`); web-data `src/api/web_game.py:548-552`;
  example `src/core/hooks/factions/crimson.py:408-412` (free grant at the home dock mid-combat).
- Wait reason: `src/core/actor.py:277-278` (correct, keep). Status line `frontend/src/domains/battle/BattleStatusLine.tsx:28-47` (display only).
- Overlay: `frontend/src/domains/production/ProductionOverlay.tsx:890-895,920-922` - `grantOpen` makes it active;
  no combat check. Not visible because of layering: mounted before the battle in
  `frontend/src/pages/GameMapPage.tsx:324` vs `:335`; `ProductionOverlay.module.css:14`
  `z-index: var(--z-overlay-window, 2700)` vs `BattleOverlay.module.css:15` `var(--z-battle-overlay, 2900)`.
- Backend view already returns the grant (`src/core/production.py:252-267`, `src/api/routers/production.py:47-50`).
  Known caveat (not this ticket): a non-free, non-standalone grant whose position differs from the active system
  (`production.py:230-243`).
- Depends on T-0426 (same production folder) and T-0434 (`zIndexVariables.css`).

## Steps

1. `ProductionOverlay.module.css` / `ProductionOverlay.tsx` - while `gameState.productionGrant` is set and the
   viewer can act for it, the production layer sits above the battle layer (new token in
   `frontend/src/styles/zIndexVariables.css`, e.g. `--z-grant-window` between battle and app modal); normal
   PRODUCTION-step behaviour unchanged.
2. Other players keep seeing the battle with the status line.
3. Test: role-based vitest - state with `activeCombat` + `productionGrant` for the viewer -> the production dialog
   is present and is the topmost dialog (check DOM order / z token class), battle still mounted.

## Done when

- Shots 18.2 / 19.3 states show the production window to the grant owner; vitest green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/production src/styles/zIndexVariables.css
npx vitest --run src/domains/production src/domains/battle src/styles
```

## Out of scope

- Moving the grant to after combat (rules timing - unchanged). Backend. The non-free grant caveat.

## Result

### Changed files

- `frontend/src/styles/zIndexVariables.css` - new `--z-grant-window: 3180` (above the battle
  window 2900 and the hand dock 3050, below modals 3500 and the reaction banner 3550).
- `frontend/src/domains/production/ProductionOverlay.module.css` - `.overlay[data-grant-window]`
  uses `var(--z-grant-window, 3180)`; the normal `.overlay` keeps `--z-overlay-window`.
- `frontend/src/domains/production/ProductionOverlay.tsx` - `ProductionWindow` puts
  `data-grant-window` on the `FullscreenWindow` when `view.grant` is set (the window is only
  rendered for a viewer who `canActAs` the producing player). T-0426 changes kept.
- `frontend/src/domains/production/ProductionOverlay.grantLayer.test.tsx` (new) - role-based
  test: combat state + grant for the viewer -> the production dialog is present, carries the
  grant layer hook, the battle dialog is still mounted underneath and the production dialog is
  the topmost dialog in DOM order; the normal PRODUCTION step has no grant layer hook.
- `frontend/src/styles/zIndexVariables.test.ts` (new) - token ordering (battle/dock < grant <
  modal/reaction banner) and the production CSS rule routing through the token.

### QA (frontend/)

- `npx tsc --noEmit -p tsconfig.app.json` - no errors.
- `npx eslint src/domains/production src/styles` - no issues. The ticket's
  `npx eslint src/domains/production src/styles/zIndexVariables.css` cannot lint the CSS file
  (this ESLint setup only handles TS/TSX; passing the `.css` alone exits 2), so the whole
  `src/styles` folder was linted instead.
- `npx vitest --run src/domains/production src/domains/battle src/styles` - PASS (484), FAIL (0).

### Anti-vacuity

1. `ProductionOverlay.grantLayer.test.tsx > shows the production dialog above a mounted battle
   dialog for the grant owner`: with `data-grant-window={grant ? "" : undefined}` commented out
   in `ProductionOverlay.tsx` the test fails at line 97
   `expect(production).toHaveAttribute("data-grant-window")`; restored -> green.
2. `zIndexVariables.test.ts > puts the granted production window above the battle and its dock`:
   with `--z-grant-window: 2800` the test fails `expected 2800 to be greater than 2900`
   (line 21); restored to 3180 -> green.
3. `zIndexVariables.test.ts > routes the granted production window through the grant token`:
   with the selector renamed to `.overlay[data-grant-window-disabled]` the `toMatch` at line 30
   fails; restored -> green.

### Skipped checks

- `npm run build` - not run: no imports/assets/Vite change.
- CSS linting by ESLint - not possible with this config (see QA).

### Open questions

- None. The window is placed above the hand dock so the production footer stays clickable; the
  reaction/held-play banner (3550) still stays above it, per T-0434.

### Attempt 2 (reviewer CHANGES_REQUESTED)

1. SHOULD_FIX - hidden-grant reopen pill: `ProductionOverlay.tsx` now puts
   `data-grant-window` on the "Open production" pill when `view.grant` is set, and
   `ProductionOverlay.module.css` adds `.returnPill[data-grant-window] { z-index: var(--z-grant-window, 3180) }`.
   New test `keeps the hidden-grant reopen pill above the battle too` (Hide -> pill present,
   on the grant layer, dialog gone).
2. NITs:
   - New test `does not show the grant window to a player who cannot act for it`
     (`useCanActAs` -> false; no production dialog, no reopen pill). This covers the existing
     `canActAs` guard, not new production code, so it has no anti-vacuity run of its own.
   - The `data-grant-window` comment in `ProductionOverlay.tsx` now says it applies to every
     granted production (combat or not), and the test suite is named "production granted by a
     card" instead of "during combat".
   - `zIndexVariables.test.ts` now strips comments and anchors `tokenIn()` to a declaration line
     (`^[ \t]*--name: N;`), plus a test that a token-shaped comment is ignored.

QA (frontend/): `npx tsc --noEmit -p tsconfig.app.json` - no errors;
`npx eslint src/domains/production src/styles` - no issues;
`npx vitest --run src/domains/production src/domains/battle src/styles` - PASS (487), FAIL (0).

Anti-vacuity (attempt 2):

1. `ProductionOverlay.grantLayer.test.tsx > keeps the hidden-grant reopen pill above the battle
   too`: with `data-grant-window={view.grant ? "" : undefined}` removed from the pill, the test
   fails at line 124 `expect(pill).toHaveAttribute("data-grant-window")`; restored -> green.
2. `zIndexVariables.test.ts > routes the granted production window and its reopen pill through
   the grant token`: with `.returnPill[data-grant-window]` renamed to
   `.returnPill[data-grant-window-disabled]` the second `toMatch` fails; restored -> green.
3. `zIndexVariables.test.ts > reads declarations, never a token-shaped comment`: with the
   comment-stripping `replace()` removed from `tokenIn()` the test fails (`expected [Function] to
   throw`); restored -> green.
