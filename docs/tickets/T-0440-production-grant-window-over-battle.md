---
id: T-0440
title: A production grant opened during combat shows its production window above the battle
status: open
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
