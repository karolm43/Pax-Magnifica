---
id: T-0212
title: PAX Support for the Throne tokens and placed relics in the player panel (logic + plain UI)
status: done
owner: builder
scope: frontend
created: 2026-12-08
---

## Goal

In a PAX game every player can see who holds Support for the Throne tokens (and whose they are), and a relic that
was placed next to the board (Luxarch Treatise) shows in the owner's panel as "placed next to the board", beside
the relics in play. No map marker: the backend stores `placedRelics` as bare relic ids, not a system.

## Context

- Phase 5 of the PAX plan (`docs/handoff/ACTIVE.md`). Logic and a plain working UI only; the look comes in a
  later designer ticket.
- Backend already exposes the data, no backend change needed:
  - `promissoryTokens` in web-data: `src/api/web_players.py:583-589` (from `state.promissory_tokens`); token
    state in `src/core/hooks/promissory_pax.py:14`, `:1420-1509`.
  - `placedRelics`: `src/api/web_players.py:520-523` (comment reserves a phase-5 marker);
    `PlayerState.placed_relics`; rule `docs/rules/R59.md:58`.
- Frontend today: `PlayerData` (`frontend/src/entities/data/types.ts:1105-1219`) has neither field. Notes in play
  render at `frontend/src/domains/player/components/PlayerTab/TablePanels.tsx:197-205` and
  `frontend/src/domains/player/components/composition/PlayerCardSidebar.tsx:160-171`.
- Decision (user, 2026-12-08): no map marker and no system name. A placed relic reads "placed next to the board"
  in the owner's panel, beside the relics in play.
- Rules: `docs/rules_pax/C_promissory_notes.md` (Support for the Throne), `docs/rules_pax/C_relics.md`.
- Reuse the existing `PromissoryNote` chip and relic card components; same object, same component everywhere.
  Tests query by ARIA roles.

## Steps

1. `frontend/src/entities/data/types.ts` — `promissoryTokens` and `placedRelics` on `PlayerData` with the exact
   backend shapes (read `src/api/web_players.py`).
2. `TablePanels.tsx` / `PlayerCardSidebar.tsx` — a plain token row (whose token, count) and the placed relic
   labelled "placed next to the board", beside the relics in play. Self-hiding when both are empty.
3. Vitest: `+frontend/src/domains/player/components/PlayerTab/TablePanels.paxTokens.test.tsx` covers the PAX
   row and the official game (nothing renders).

## Done when

- Tokens and placed relics are visible to every player in the owner's panel; nothing renders in an official game.
- Tests: the new vitest file passes.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/player
npx vitest --run src/domains/player
```

## Out of scope

- Any `src/**` backend file; `frontend/src/domains/map/**`; animations and styling beyond existing components
  (designer ticket later).

## Result

### Decision applied

User decision 2026-12-08: option (a) — no map marker and no system name. A placed relic reads
"placed next to the board" in the owner's panel, beside the relics in play. The Goal, Steps, Done when and QA
were rewritten to this scope; the map is now explicitly out of scope.

### Changed files

- `frontend/src/entities/data/types.ts:1198-1222` — `promissoryTokens?: Record<string, string[]>` (note id →
  player ids) and `placedRelics?: string[]` on `PlayerData`, matching `src/api/web_players.py:523,585-589`.
- `frontend/src/domains/player/components/PlayerCardShared/PaxHoldings.tsx` (new) and `.module.css` (new) —
  shared block: placed relics with the existing `Relic` chip + "placed next to the board"; Support for the
  Throne rows with the existing `PromissoryNote` chip + the holder's table name and token count. Uses
  `getTableName`, hides itself when both fields are empty.
- `frontend/src/domains/player/components/PlayerTab/TablePanels.tsx:188-224` — notes with tokens move from the
  rack to `PaxHoldings`; placed relics make the rack visible; `TablePieces` passes the seat list down.
- `frontend/src/domains/player/components/PlayerTab/PlayerTab.tsx:108` — passes `players` to `TablePieces`.
- `frontend/src/domains/player/components/composition/PlayerCardSidebar.tsx:55,162-176` — the same block under
  the "Holdings" block, with the players from `useGameData`.
- `frontend/src/domains/player/components/PlayerTab/TablePanels.paxTokens.test.tsx` (new).

### QA

- `cd frontend && npx tsc --noEmit -p tsconfig.app.json` — **one error, not from this ticket**:
  `src/domains/map/components/layers/HeroFxMarks.tsx(978,7): Property 'warsunnova' is missing ...`. That file is
  the parallel T-0213 map lane and `frontend/src/domains/map/**` is out of this ticket's scope; no error names a
  file changed here.
- `npx eslint src/domains/player` — `ESLint: No issues found`.
- `npx vitest --run src/domains/player` — `PASS (49) FAIL (0)`.

### Anti-vacuity

Temporarily removed `<PaxHoldings ... />` from `TablePanels.tsx` (the production render). The new test failed at
`TablePanels.paxTokens.test.tsx:126` on `screen.getByRole("group", { name: "PAX holdings" })`; the official-game
case stayed green. Restored the render: `TablePanels.paxTokens.test.tsx` 2/2 green, full
`npx vitest --run src/domains/player` `PASS (49) FAIL (0)`.

### UI for the designer

- Shared component: `frontend/src/domains/player/components/PlayerCardShared/PaxHoldings.tsx:39-70`.
- Placement: in the "Cards in play" piece, directly below the holdings rack
  (`frontend/src/domains/player/components/PlayerTab/TablePanels.tsx:224`), and under the "Holdings" block in
  `PlayerCardSidebar.tsx:176`.
- Current plain look:
  - "PAX holdings" group → "Placed relics" row: the normal gold `Relic` octagon chip and the sentence
    "placed next to the board".
  - "Control tokens" row: the normal `PromissoryNote` ticket chip and a plain line
    "The Federation of Sol: 2 control tokens" (several holders are joined with " · ").
  - Plain flex rows, no icon or colour of its own beyond the reused chips; no interaction was added.
