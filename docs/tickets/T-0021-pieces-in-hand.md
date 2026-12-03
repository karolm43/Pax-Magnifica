---
id: T-0021
title: Hold real pieces in your hand - ships, cargo and the command token
status: done
owner: designer
scope: frontend
created: 2026-12-02
---

## Goal

Moving things on the map feels like a board game. Ships you drag are visible in your hand as the
real ship sprites. While you hold them, a right click (or sweeping with Ctrl) scoops up more units
from the same system. If you drop a carrier with empty cargo space, the game points at the fighters
and ground forces you left behind. To activate a system you can drag a command token from your
tactic pool next to the board and put it on the system.

## Context

- Today the drag ghost is a text chip ("CV 2"): `UnitStack.tsx` never passes `imageUrl`, so
  `UnitDragGhost` falls back to the async id. Screenshot: `13-drag-over.png` (see "QA").
- Rules: `docs/rules/R32.md` (movement, transport), `docs/rules/R31.md` §31.7 (activation). The
  backend stays the judge; the frontend only previews.
- User decision 2026-12-02: cargo is never loaded automatically. The player scoops it up, or answers
  the prompt after the drop. "Auto" stays allowed only for spending and combat.
- Files to read: `frontend/src/domains/map/components/hooks/useUnitDrag.ts`, `UnitStack.tsx`,
  `UnitDragGhost.tsx`, `MultiSelectHud.tsx`, `UnitStack/selectionCapacity.ts`, `MapTile.tsx`
  (`dragOver` highlight), `PlayerStatsArea.tsx`, `CommandTokenStack.tsx`, `FleetTokenStackBase.tsx`,
  `frontend/src/domains/movement/{MoveUnitPicker.tsx,useLegEditor.ts}`,
  `frontend/src/domains/game-shell/components/TurnControls/TurnControls.tsx` (`canActivate`),
  `frontend/src/hooks/useViewerSeat.ts`.
- The map pans through `dragscroll` on native `mousedown`; every drag source must stop it in the
  capture phase, as `useUnitDrag` does.

## Steps

1. `frontend/src/domains/presence/heldStore.ts` (new) - the one source of "what is in my hand",
   later also sent to the other players (T-0024):
   `HeldPiece = { kind: "unit"; id: string; count: number } | { kind: "token"; id: "tactic"; count: 1 }`,
   `useHeldStore` with `faction`, `pieces`, `setHeld`, `clearHeld`.
2. `frontend/src/domains/presence/HeldPieces.tsx` + css (new) - draws pieces with the existing
   `Unit` and `CommandCounter` components in the owner's colour: a small fan (at most 5 sprites, then
   a count per type), lifted by a shadow. Pure and reusable: T-0024 draws the hands of other players
   with it.
3. `UnitDragGhost.tsx` uses `HeldPieces`. Sprite size follows the map zoom, never below 44 px. The
   hand tilts slightly with the movement (at most 8 degrees, none under reduced motion). The source
   stack is dimmed while its units are in the hand. Cursor `grabbing`. Keep the LOAD tag.
4. `useUnitDrag.ts` - scooping while the left button is down, in the MOVEMENT step and in
   `effectMove` drags, only units of the same owner in the SAME source system:
   - right click on a stack: +1; Shift + right click: as many as fit;
   - moving over a stack with Ctrl held: as many as fit, once per entry;
   - Esc drops everything back (clears hand and selection) without a move.
   The result is the same `multiSelect` group as Ctrl+click, so drop, legality and the route box do
   not get a second code path. "Fit" = free capacity for cargo, the whole stack for ships.
5. `MultiSelectHud.tsx` - cargo space as pips (filled / free) next to the number, and one line of
   help under it while a ship with free capacity is in the hand: "Right-click units to take them
   along". The same HUD for drag and for Ctrl+click.
6. `MoveUnitPicker.tsx` - when the picked ships have free capacity and cargo stays in the source
   system, show a clear strip above the cards: "6 free cargo slots - load fighters or ground
   forces?" and make the loadable cards stand out. The confirm button then reads "Add 2, no cargo".
   Never preselect cargo. No strip when there is nothing to load.
7. Dragging own ships with no active system: the notice says how to start ("Activate a system first:
   drag a command token from your tactic pool onto it, or press Activate system").
8. `frontend/src/domains/map/useCanActivateSystem.ts` (new) - the `canActivate` condition moved out
   of `TurnControls.tsx`, used by both. Also "which systems are legal": a system with my token is
   not, unless `canActivateOwnTokens` (the same test as in `MapTile.tsx`).
9. `frontend/src/domains/map/components/hooks/useTokenDrag.ts` (new) - the tactic pool in the
   viewer's own stat hex is a drag source when activation is possible: hover lifts the top token
   (title "Drag onto a system to activate it"), dragging puts the token in the hand and removes one
   from the stack, legal systems under the pointer turn green and illegal red (`dragOver`), dropping
   on a legal system calls `activateSystem(position)`, anywhere else the token glides back
   (about 180 ms). A landed token settles with a short press, no loop. Other players' pools and the
   fleet / strategy pools are not sources.
10. Tests next to the files: `HeldPieces.test.tsx`, `useUnitDrag.test.tsx`, `useTokenDrag.test.tsx`,
    `useCanActivateSystem.test.ts`, `MoveUnitPicker` strip, `MultiSelectHud` pips.

## Done when

- Dragging two carriers shows two carrier sprites in the player's colour at the pointer.
- Holding a carrier and right-clicking fighters in the same system adds them, up to the capacity;
  units from another system are refused with a short reason at the pointer.
- Dropping a carrier with free space and fighters at home shows the strip; "Add 2, no cargo" stages
  the leg without cargo; picking cargo changes the label.
- Dragging the token activates the system; dropping it on a system with my token, or off the map,
  changes nothing and no request is sent.
- Ctrl+click, plain drag, God-Mode free drag, LOAD onto a ship and `effectMove` still work.
- Every animation is off under `prefers-reduced-motion`.
- Keyboard and touch users keep the existing ways (Activate system button, unit picker).

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/presence src/domains/map src/domains/movement src/domains/game-shell/components/TurnControls
npx vitest --run src/domains/presence src/domains/map src/domains/movement src/domains/offers src/domains/game-shell/components/TurnControls
```

Reference screenshots of today's state are in the orchestrator's temporary folder; the brief gives
the path.

## Out of scope

- Sending anything to other players (T-0024), `frontend/src/domains/player/components/PlayerTab/**`
  (T-0022), `frontend/src/domains/battle/**` (T-0023), button styles (T-0025), the backend, tutorial
  texts (T-0027).

## Result

- New: `domains/presence/{heldStore,HeldPieces}`, `domains/map/{useCanActivateSystem,unitHandStore}`,
  `map/components/{TacticPool,UnitStack/scoop,hooks/useTokenDrag}` with styles and tests.
- Changed: `useUnitDrag`, `UnitStack`, `UnitDragGhost`, `MultiSelectHud`, `MapTile`, `PlayerStatsArea`,
  the token stack components, `CommandCounterLayer`, `MoveUnitPicker`, `TurnControls` (`canActivate` only).
- Review fix: the "Right-click units" hint disappears when nothing in the system can join the hand.
- QA: `tsc` and `eslint` clean, the ticket's vitest command 45 files / 233 tests passed. Browser check on an
  isolated server: token drop activates once, a drop off the map sends nothing, scooping, Esc, cargo strip.
- Decided: units scooped before an illegal drop stay selected, like Ctrl+click; the "Activate a system first"
  notice shows only to a player who can activate now.
- Skipped: LOAD onto a ship, reduced motion and a network game by hand; `npm run build` and E2E (run with T-0025).