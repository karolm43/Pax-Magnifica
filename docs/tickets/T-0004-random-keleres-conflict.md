---
id: T-0004
title: Random factions never draw a Keleres hero whose faction is in the game
status: done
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
- The server's own draw is already right and is the model to mirror: `_fitting_variant` and
  `variant_mentor` in `src/core/setup_service.py`. A drawn Keleres switches to a sibling variant
  whose mentor is unused; the mentor of a seated variant is skipped.
- Seen in E2E runs on 2026-12-02: random draws `mentak` + `keleresm` and `xxcha` + `keleresx`,
  `/game/new` -> 422.
- The mentor comes from data, not from a new hardcoded table: a variant is named
  "The Council Keleres - Mentak" and the suffix, lower-cased, is the mentor's faction id
  (`mentak`, `xxcha`, `argent`). Check this against the `/factions` data in the tests' fixtures.

## Steps

1. `frontend/src/domains/setup/factionVariants.ts` - `variantMentor(faction, factions)`: the
   mentor's id or `null`, derived as described above.
2. `frontend/src/domains/setup/useSetupStore.ts` (`resolveRandomFactions`) - the draw skips a
   Keleres variant whose mentor is taken (picked or already drawn), and a faction that is the
   mentor of a Keleres variant already in the game.
3. `frontend/src/domains/setup/useSetupStore.test.ts` - both draw orders for every variant, an
   explicitly picked variant plus a random player, and many seeded draws for 6 players.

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

## Result

Changed files:

- `frontend/src/domains/setup/factionVariants.ts` — new `variantMentor(faction, factions)`:
  the mentor is the lower-cased suffix after `" - "` in the faction name, resolved to a
  playable faction in the `/factions` list and never to a sibling variant. Mirrors
  `variant_mentor` in `src/core/setup_service.py`; `null` for plain factions, names without
  the separator, or a suffix that matches no faction.
- `frontend/src/domains/setup/useSetupStore.ts` — `resolveRandomFactions` now mirrors the
  server draw (`_fitting_variant`): a faction that is the hero of a seated variant is skipped,
  and a drawn variant switches to a sibling variant whose hero is unused (family order decides
  which), or the family sits the game out when no sibling fits. Explicit picks and earlier
  draws both count as seated.
- `frontend/src/domains/setup/useSetupStore.test.ts` — real `/factions` names for the three
  Keleres variants (checked against `assets/data/factions/keleres.json` + `base.json`/`pok.json`
  through `StaticDataRegistry`: "The Council Keleres - Mentak/Xxcha/Argent", mentor ids
  `mentak`/`xxcha`/`argent`). New tests: direct `variantMentor` cases; both draw orders for
  every variant; an explicitly picked variant plus a random player; an explicitly picked hero
  plus random players; 200 seeded 6-player draws (mulberry32) asserting unique factions, no
  variant next to its hero, and that Keleres is still drawn (hero of an unused faction).

QA (inside `frontend/`):

- `npx tsc --noEmit -p tsconfig.app.json` — exit 0, no output.
- `npx eslint src/domains/setup` — exit 0, no output.
- `npx vitest --run src/domains/setup` — 2 files, 34 tests, all passed.
- `uv run pytest -q tests/test_tickets.py` (repo root, ticket touched) — 3 passed.

Old-draw evidence: temporarily restored only the pre-change `resolveRandomFactions` body (the
new `variantMentor` kept in place) and ran `npx vitest --run src/domains/setup`: the 9 new
tests failed with exactly the reported bug, e.g.
`expected [ 'keleresm', 'mentak' ] to not include 'mentak'`,
`expected [ 'mentak', 'keleresm', 'xxcha' ] to not include 'keleresm'` and
`expected 'mentak' not to be 'mentak'`. The implementation was then restored and the suite is
green.

Skipped checks: Playwright/E2E (not run, per instructions), no servers started, no backend QA
(`src/**` untouched).

Open questions:

- Only the random draw is fixed (ticket scope). A map-home assignment or a manual pick can
  still seat a variant next to its parent faction; `validateFactions` does not know The Tribunii
  rule, so the wizard would send it and the server would answer 422. Worth a separate ticket if
  the UI should warn before "Start".
- The draw takes its pool from the `/factions` response, so `variantMentor` resolves a variant's
  hero only when that faction is in the list. The full list is what the wizard passes; a partial
  list would treat an unresolved variant as a plain faction (same fallback as the server).

### Verified by the orchestrator

Diff read, QA re-run. One correction: a drawn variant was always replaced by the first fitting
sibling, so random Keleres would nearly always have had the Mentak hero; now it changes only when its
own hero is in the game (test "keeps the drawn %s when its hero is free").
