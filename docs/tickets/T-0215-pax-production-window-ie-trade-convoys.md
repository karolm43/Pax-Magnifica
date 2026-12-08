---
id: T-0215
title: PAX production window - Integrated Economy adjacent placement and Trade Convoys (logic + plain UI)
status: done
owner: builder
scope: frontend
created: 2026-12-08
---

## Goal

In a PAX game, a player producing in their home system with Integrated Economy can send some of the produced units
to adjacent systems that contain their units: the production window shows how many may go out, and the player
picks each destination system on the map. A player holding Trade Convoys sees it in the production window and can
play it there instead of hunting for it in the hand dock.

## Context

- Phase 5 of the PAX plan (`docs/handoff/ACTIVE.md`). Logic and a plain working UI; the look comes later.
- Backend (T-0206, in the tree): the production view serves
  `integratedEconomy: { allowance: number, destinations: { position: string, planets: string[] }[] }` (empty / 0
  outside the home system); `useBoardEditor.produce(faction, orders, spend, ..., adjacent)` already sends
  `adjacent: [{ position, baseType, count, zone }]` to `POST /tactical/produce` (`frontend/src/api/useBoardEditor.ts`).
  Ships cannot go to a blockaded system (the backend refuses); a ground force goes onto a planet the player controls
  in the destination system (`zone` = planet id; marked ⚠️ ASSUMPTION in `docs/rules_pax/C_technology.md`).
- Trade Convoys: condition `src/core/hooks/promissory_pax.py:1310-1320` (`GameEvent.PRODUCTION_USED`), number
  input `reduce` `:1323-1332`, effect `:1335-1358`. Today only the generic hand reaction path
  (`frontend/src/domains/offers/HandReactionPrompts.tsx:43`, `TurnControls/ActionCardPlayModal.tsx:63`).
  The Military Support row in the strategy window (`frontend/src/domains/strategy/cards/MilitarySupport.tsx`, T-0214)
  is the pattern to follow.
- Production window: `frontend/src/domains/production/ProductionOverlay.tsx`.
- Systems are picked only on the map (AGENTS.md); units are large clickable chips. Tests query by ARIA roles.

## Steps

1. Types for `integratedEconomy` on the production view (match the backend keys exactly).
2. Production window: when `allowance > 0`, a section "Integrated Economy: up to N units may go to adjacent
   systems"; for a produced unit the player marks it for an adjacent system and picks the system on the map among
   `destinations` (and the planet for a ground force); the order is sent through `produce(..., adjacent)`.
3. A Trade Convoys row in the production window, opening the usual note form (as `MilitarySupport.tsx`).
4. Tests: `+frontend/src/domains/production/IntegratedEconomy.test.tsx` and
   `+frontend/src/domains/production/TradeConvoys.prompt.test.tsx`.

## Done when

- A home-system producer with Integrated Economy can place the allowed number of units in adjacent systems from the
  production window; nothing changes elsewhere or in an official game.
- A Trade Convoys holder can play it from the production window.
- Tests: both new vitest files pass.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/production
npx vitest --run src/domains/production
```

## Out of scope

- Any `src/**` backend file; `frontend/src/domains/map/components/layers/**`, `KeyMoments/**` (designer).

## Result

### Changed files

- `frontend/src/domains/production/useProduction.ts` — added `ProductionDestination`,
  `ProductionIntegratedEconomy` and `ProductionBody.integratedEconomy?`, keys exactly as the backend
  (`allowance`, `destinations: { position, planets }[]`).
- `frontend/src/domains/production/integratedEconomyMath.ts` (new, pure) — `AdjacentMark`, `lineKey` /
  `markKey`, `markOf`, `markedTotal`, `trimMarks` (order + allowance clamp), `adjacentItems` (the
  `POST /tactical/produce` `adjacent` body: `{position, baseType, count, zone?}`).
- `frontend/src/domains/production/IntegratedEconomy.tsx` (new) — the section: the allowance sentence,
  one row per cart line ("Send N× <unit> next door"), the destination system and (for a ground force)
  the controlled planet picked through the shared `useMapTargets` map-pick, a 1..N stepper and a
  "return to this system" button. Renders nothing when `allowance <= 0` (official game, outside the
  home system, card grant).
- `frontend/src/domains/production/TradeConvoysPrompt.tsx` (new) — the Trade Convoys row (template
  `convoys`, `usePromissoryPlayability`) following `strategy/cards/MilitarySupport.tsx`, opening the
  usual note form (`ActionCardPlayModal kind="note"`).
- `frontend/src/domains/production/ProductionOverlay.tsx` — `adjacentMarks` state, `trimMarks` into
  the order, `adjacentItems(adjacent)` as the new last argument of `produce(...)`, marks cleared on
  submit and Clear; `systemNameOf` helper (system names of the destinations); the IE section at the
  end of the Capacity panel; the Trade Convoys row under `ActiveTechs`.
- `frontend/src/domains/production/ProductionOverlay.module.css` — plain styles for the section, the
  chips and the note row.
- `frontend/src/domains/production/IntegratedEconomy.test.tsx` (new, 9 tests) and
  `frontend/src/domains/production/TradeConvoys.prompt.test.tsx` (new, 5 tests).

No backend file touched; `frontend/src/entities/data/types.ts` untouched (its uncommitted `TableRoll`
hunk is the other lane's).

### QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json   # TypeScript: No errors found
npx eslint src/domains/production       # ESLint: No issues found
npx vitest --run src/domains/production # 3 files, 30 tests passed
```

Skipped: `npm run build` (no import/asset/Vite change beyond TSX modules already covered by tsc);
backend QA (no `src/**`/`tests/**` change in this ticket); no e2e (needs a running game).

### Anti-vacuity

1. Map-pick wiring — temporarily `useMapTargets({ systems: [], planets: [] }, …)` in
   `IntegratedEconomy.tsx`:
   - FAIL `sends a produced ship to a destination system, and back` at
     `expect(pick()?.systems).toEqual(["101", "102"])` → `expected undefined to deeply equal [ '101', '102' ]`;
     FAIL `lands a ground force on a planet you control…` at `expect(pick()?.systems).toEqual(["101"])`;
     4 of 9 failed. Restored → 9/9 pass.
2. Allowance gate — `if (allowance < 0) return null;`: FAIL the two "renders nothing…" tests
   (`Unable to find role "group"` inverted: the group appeared), 2 of 9 failed. Restored → green.
3. Allowance clamp — `trimMarks`: `Math.min(mark.count, line.count, room)` → `Math.min(mark.count,
   line.count)`: FAIL `a mark of a unit taken out of the order disappears` at
   `expect(trimMarks(marks, [{count: 2}], 1)[0].count).toBe(1)` → `expected 2 to be 1`. Restored → green.
   Note: dropping the same clamp inside `commit` alone stays green — the window already trims marks
   with `trimMarks`, so the allowance limit is covered there (and by the UI stepper test).
4. Trade Convoys template check — dropping `note.template === TRADE_CONVOYS`: the first version of
   "shows nothing for a different note" stayed green (it queried the row by name). The query was
   strengthened to `/can be played/` (any row); the same revert then FAILED it at
   `expect(screen.queryByRole("group", { name: /can be played/ })).toBeNull()` →
   `expected <div class="_noteRow_…"> to be null`. Restored → 5/5 pass.

Not proven by a test: the one-line wiring `adjacentItems(adjacent)` into `produce(...)` inside
`ProductionOverlay.tsx` (the overlay has no component test in the repo; the payload mapping itself is
unit-tested). Verified by tsc + review only.

### UI for the designer

- Capacity panel, bottom: heading **Integrated Economy**, lead line `Integrated Economy: up to N units
  may go to adjacent systems.` One row per cart line: a dashed pill `Send N× Cruiser next door`; while
  picking, a small hint `Click a highlighted system on the map.` / `…planet you control there.` A marked
  line becomes a filled pill `N× Cruiser → <System> · space|<Planet>` with `−` / `+` / `×` round buttons.
- Under the technologies row: a gold-bordered row `You can play Trade Convoys before the first unit of
  this production.` with a `Play Trade Convoys` button (opens the standard note form).
- Map: destination systems glow while a line is being sent; then the controlled planets of that system
  glow for a ground force. Same highlight mechanism as the strategy windows (no new visuals).
- States to style later: allowance 0 (whole section hidden), no cart units, no destination with your
  units, a ground force with no destination planet, a marked line capped by the allowance.

### Open questions

- None blocking. Backend assumption kept: a ground force goes onto a planet the player controls in the
  destination system (⚠️ ASSUMPTION in `docs/rules_pax/C_technology.md`), and the frontend only offers
  systems with such a planet for ground lines; a blockaded ship destination is refused by the engine
  (422 → notice panel), not pre-filtered in the window.

