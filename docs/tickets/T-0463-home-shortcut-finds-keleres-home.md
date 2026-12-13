---
id: T-0463
title: The M (home) shortcut centres the map on a Keleres player's home system
status: open
owner: builder
scope: frontend
created: 2026-12-13
---

## Goal

Pressing M centres the map on the viewer's home system for every faction, including the three Council Keleres
variants, whose home system is another faction's home tile (Argent, Mentak or Xxcha) chosen at setup.

## Context

- Shortcut: `frontend/src/domains/map/components/hooks/useMapKeyboardShortcuts.ts:12-23` `homeSystemPosition(tiles,
  faction)` finds the tile whose planet has `factionHomeworld === faction`; `:64-68` `jumpToMyHome` passes the viewer
  seat's faction. Keleres seats are `keleresa` / `keleresm` / `keleresx`; their home planets carry the borrowed
  faction's `factionHomeworld`, so the lookup returns null (T-0425 nit).
- Rules for the Keleres home: `docs/rules/R62.md:385-389` (one hook module serves the three variants).
- Find how the viewer's home system is known elsewhere before writing a new rule: the backend's home-system data in
  web-data (grep `home` in `src/api/web_game.py` and `frontend/src/entities/game/types.ts`) and `jumpToSeatOnBoard`
  (named in the comment at `useMapKeyboardShortcuts.ts:64-65`). Prefer the engine's home position over any
  faction-name mapping in the frontend; never hardcode the Keleres-to-faction table.
- Test the pure helper (`homeSystemPosition` or its replacement); tests query by role where UI is involved.

## Steps

1. `frontend/src/domains/map/components/hooks/useMapKeyboardShortcuts.ts` - resolve the viewer's home position from
   the engine's home data when present; keep the homeworld-planet lookup only as a fallback.
2. `+frontend/src/domains/map/components/hooks/useMapKeyboardShortcuts.test.ts` - a Keleres seat whose home tile is
   the Mentak home resolves to that tile; a normal faction still resolves as today.
3. If the engine sends no home position for a seat, stop and set the ticket `blocked` with the exact web-data field
   needed (a backend change is a separate ticket).

## Done when

- M centres on the Keleres home tile; other factions unchanged.
- `### Anti-vacuity`: the Keleres test fails with step 1 reverted.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/map/components/hooks
npx vitest --run src/domains/map src/hooks
```

## Out of scope

- Other shortcuts, Keleres setup, backend.
