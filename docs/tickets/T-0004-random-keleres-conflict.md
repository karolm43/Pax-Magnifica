---
id: T-0004
title: Random factions never draw a Keleres hero whose faction is in the game
status: open
owner: builder
scope: frontend
created: 2026-12-02
---

## Goal

Starting a game with random factions always works. Today the draw can give one player the
Mentak Coalition and another the Council Keleres with the Mentak hero; the server then refuses
to start with "choose the hero of an unused faction (The Tribunii)".

## Context

- Rulings: `docs/rules_tirules/F_keleres.md` (The Tribunii). The server check that refuses the
  game is in `src/core/setup_service.py` (search "choose the hero of an unused faction").
- Files to read: `frontend/src/domains/setup/useSetupStore.ts` (`resolveRandomFactions`),
  `factionVariants.ts` (Keleres variants and their parent factions).
- Seen in an E2E run on 2026-12-02: random draw `mentak` + `keleresm`, `/game/new` -> 422.

## Steps

1. `frontend/src/domains/setup/useSetupStore.ts` - the draw skips a Keleres variant whose parent
   faction is taken (picked or already drawn), and a faction that is the parent of a Keleres
   variant already in the game.
2. `frontend/src/domains/setup/useSetupStore.test.ts` - both draw orders, for every variant.

## Done when

- Neither order of drawing produces a variant next to its parent faction.
- Keleres can still be drawn with a hero of an unused faction.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/setup
npx vitest --run src/domains/setup
```

## Out of scope

- The server check, which is correct, and the manual faction choice.
