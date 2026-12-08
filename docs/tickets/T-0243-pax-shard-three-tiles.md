---
id: T-0243
title: PAX Components view shows each Shard of the Throne copy as its own tile with its own lore
status: done
owner: builder
scope: mixed
created: 2026-12-08
---

## Goal

In a PAX game the Components (decks) view shows one tile per Shard of the Throne copy in the relic deck (3 by
default, fewer if the game was created with fewer copies), each with its own name suffix (1), (2), (3) and its own
lore, instead of one tile "×3".

## Context

- User report 2026-12-08. Explore report (2026-12-08, orchestrator session):
  - View: `frontend/src/domains/library/ComponentsLibrary.tsx:60, 245` (contract "copies shown once with ×N");
    pool `frontend/src/domains/cards/model/cardPoolBrowser.ts:189-209` (`relicPool` collapses by alias);
    test `cardPoolBrowser.test.ts:8-23` pins the ×3 tile.
  - Payload: `src/core/variants.py:870-891` `ui_payload`, decks `:881-885` (`game_deck_ids` → `shard` ×N);
    route `src/api/routers/game.py:79-110`.
  - Assets: `assets/data/relics/absol.json:84-108` - three entries, identical rules text, different `flavourText`,
    all `homebrewReplacesID: shard`; frontend lore `frontend/src/entities/lore/cardLore.ts:848-850` already has
    per-copy lore (dead data today), alias `:1451`.
- Game state keeps ONE id `shard` repeated (T-0121 decision, `docs/tickets/T-0121-pax-relics-b.md:86-93`) so every
  Shard hook works. This ticket does NOT change state ids or hooks.
- Design: the UI payload carries the per-copy slot ids for the PAX relic deck (e.g. `absol_shardofthethrone1..N`
  for N = copies) only for display, or a `copies` list the pool expands; `relicPool` builds one tile per copy, each
  resolving lore via `lookupLoreOr` with that copy's id. Official games unchanged (one Shard tile).

## Steps

1. `variants.py` `ui_payload` (display only) - expose the per-copy ids for the repeated relic.
2. `cardPoolBrowser.ts` - one tile per copy with its own name suffix and lore; keep "×N" for every other card.
3. Tests: backend payload test (PAX default 3, game with 1 copy, official game); vitest for the pool (3 distinct
   lores) replacing the ×3 expectation.

## Done when

- PAX Components view: 3 Shard tiles with three different lore texts; official: 1 tile.

## QA

```bash
uv run pytest -q tests/test_variants.py tests/test_tickets.py
uv run ruff check src/core/variants.py
uv run mypy src/core/variants.py
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/cards/model src/domains/library
npx vitest --run src/domains/cards src/domains/library
```

If `tests/test_variants.py` does not exist, use the file that tests `ui_payload` and say so in `## Result`.

## Out of scope

- Distinct ids in game state / drawn copies keeping their own lore (would split every Shard hook; separate
  decision), visual redesign of the tile.

## Result

### Changed files

- `src/core/variants.py` — new `relic_copy_slots()`; `ui_payload()` takes the game's `shard_copies` and
  adds the display-only `relic_copies` map (`repeat_relic` -> one id per physical copy). The game deck
  (`game_deck_ids`, `GameState`) is untouched and keeps the single `shard` id.
- `src/api/routers/game.py` — the game-scoped `/variant-data` route passes
  `state.decks.pax_shard_copies`, so a PAX game created with fewer copies advertises fewer copy ids.
- `frontend/src/entities/lookup/variantData.ts` — optional `relic_copies` field on `VariantPayload`.
- `frontend/src/domains/cards/model/cardPoolBrowser.ts` — `relicPool()` emits one tile per copy id
  (`slots.length >= 1`, so a 1-copy game also shows "Shard of the Throne (1)" with its own lore);
  every other relic keeps the collapsed `×N` tile.
- `frontend/src/domains/cards/model/cardPoolBrowser.test.ts` — 3 tiles / 3 distinct lores, a 1-copy
  game expanded to `(1)` with its lore, and `×N` preserved for a normal relic.
- `tests/test_variants.py` — payload tests for PAX default 3, PAX with 1 copy, official game; a
  game-route test (`POST /game/new` with `pax_shard_copies=1` → `/variant-data` returns one
  `shard` slot and `relic_copies: {shard: [absol_shardofthethrone1]}`).
- `src/api/routers/game.py` — the `/variant-data` docstring now states that the route sizes the
  repeated relic deck from THIS game's `pax_shard_copies` and the display-only `relic_copies`.
- `docs/WARIANTY.md` — "Text in UI" documents `relic_copies` (one id per physical copy, display
  only, game-scoped route vs manifest default) next to `entries`/`badges`/`decks`.

### QA (run in this session)

- `uv run pytest -q tests/test_variants.py tests/test_tickets.py` — 23 variants tests pass; the
  combined command currently fails ONLY on `tests/test_tickets.py` because the parallel T-0246
  ticket file was written with a UTF-8 BOM (`docs/tickets/T-0246-...md` starts `\xef\xbb\xbf---`).
- `uv run pytest -q tests/test_variants.py tests/test_tickets.py tests/test_pax_content_set.py` —
  48 passed (neighbour guard for the payload/route change; run before T-0246's file appeared).
- `uv run ruff check src/core/variants.py tests/test_variants.py src/api/routers/game.py` — clean.
- `uv run mypy src/core/variants.py src/api/routers/game.py` — clean.
- `cd frontend && npx tsc --noEmit -p tsconfig.app.json` — no errors.
- `npx eslint src/domains/cards/model src/domains/library src/entities/lookup/variantData.ts` — clean.
- `npx vitest --run src/domains/cards src/domains/library` — 22 passed.
- End-to-end route check (`TestClient`, PAX game with `pax_shard_copies=1`): `/variant-data` returns one
  `shard` slot and `relic_copies = {"shard": ["absol_shardofthethrone1"]}`; default PAX game returns 3 ids.

Skipped: full backend suite and `tests/engine/` (slow, unrelated); `npm run build` (no imports/assets
changed).

### Anti-vacuity

1. Backend payload — disabled `payload["relic_copies"] = copies` (guarded by `if False`):
   - `test_ui_payload_shard_copies_are_individual_tiles` — `KeyError: 'relic_copies'`
     (`tests/test_variants.py:243`).
   - `test_ui_payload_shard_copies_follow_the_game_setting` — `KeyError: 'relic_copies'`
     (`tests/test_variants.py:258`).
   - Restored, reran: 47 passed.
2. Backend 1-copy input — ignored `shard_copies` in the `game_deck_ids` call:
   - `test_ui_payload_shard_copies_follow_the_game_setting` — `AssertionError: assert 3 == 1`
     (`tests/test_variants.py:257`).
   - Restored, reran: 47 passed.
3. Frontend expansion — disabled the `if (slots && slots.length >= 1)` branch:
   - `PAX: każda kopia Shard of the Throne to osobny kafelek z własnym lore` —
     `AssertionError: expected [] to deeply equal [ 'absol_shardofthethrone1', …(2) ]`
     (`cardPoolBrowser.test.ts:33`).
   - Restored, reran: 22 passed.
4. Review fixes (this round):
   - 1-copy tile — reverted the guard to `slots.length > 1`:
     `PAX z jedną kopią: jeden kafelek Shard of the Throne (1) z własnym lore` —
     `AssertionError: expected undefined to be 'Shard of the Throne (1)'`
     (`cardPoolBrowser.test.ts:61`). Restored, reran: 22 passed.
   - Game-route sizing — passed `None` to `ui_payload`:
     `test_variant_data_route_uses_the_games_shard_copies` —
     `AssertionError: assert 3 == 1` (`tests/test_variants.py:279`). Restored, reran green.

### Open questions

- None blocking. `relic_copies` is documented in `docs/WARIANTY.md`; T-0245 (in-game drawn Shard
  copies keeping their lore) is untouched.

