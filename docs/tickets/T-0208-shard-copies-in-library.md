---
id: T-0208
title: Components library shows the three Shard of the Throne copies of the PAX relic deck
status: done
owner: builder
scope: mixed
created: 2026-12-07
---

## Goal

With PAX 1.0 on, the Components library shows Shard of the Throne with its 3 copies (the same "xN" form used for
Direct Hit x4), because the PAX relic deck has three.

## Context

- User report 2026-12-07. Builder finding: `assets/config/pax.json:471` holds one `"shard"`, extra copies come from
  `repeat_relic`; they are appended for play in `game_deck_ids` (`src/core/variants.py:831`) but the UI payload
  collapses repeats at `src/core/variants.py:882` (`decks[...] = sorted(set(ids))`).
- Frontend: `frontend/src/domains/cards/model/cardPoolBrowser.ts:187-202` `relicPool` iterates components, not deck
  slots; the copy pattern is `actionCardPool` (`:102-127`) + `CardPoolBrowser.tsx:72` (`xN`).
- Lane D.

## Steps

1. Backend: the variant-data payload carries deck slot counts (or keeps repeats) without changing game decks.
2. Frontend: `relicPool` counts copies like action cards.
3. Tests: `tests/test_variants.py`; vitest next to `cardPoolBrowser.ts`.

## Done when

- The library shows "Shard of the Throne x3" in PAX; official unchanged.

## QA

```bash
uv run pytest -q tests/test_variants.py tests/test_tickets.py
uv run ruff check src/core/variants.py
uv run mypy src/core/variants.py
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx vitest --run src/domains/cards
```

## Out of scope

- Game deck composition (already correct).

## Result

Changed files:

- `src/core/variants.py` — `ui_payload` builds each variant deck with `game_deck_ids`, so the
  payload keeps deck slots (PAX relic: 27 distinct + 2 repeat Shard = 29) instead of collapsing
  ids with `set`. Official registry still advertises `decks == {}`; game deck building untouched.
- `frontend/src/domains/cards/model/cardPoolBrowser.ts` — `relicPool` counts copies from
  `variant-data.decks.relic` (same `xN` path as action cards) and sets `copies` on each entry.
- `tests/test_variants.py` — new UI-payload tests (PAX slots, official empty).
- `frontend/src/domains/cards/model/cardPoolBrowser.test.ts` (new) — copy counting, group total,
  official unchanged.

QA (all run in this session, all green):

- `uv run pytest -q tests/test_variants.py tests/test_tickets.py` → 26 passed.
- `uv run pytest -q tests/test_variants.py tests/test_tickets.py tests/test_pax_content_set.py`
  → 45 passed (neighbour check for the payload shape).
- `uv run ruff check src/core/variants.py tests/test_variants.py` → no issues.
- `uv run mypy src/core/variants.py tests/test_variants.py` → no issues.
- `npx tsc --noEmit -p tsconfig.app.json` → no errors.
- `npx eslint src/domains/cards/model/cardPoolBrowser.ts src/domains/cards/model/cardPoolBrowser.test.ts`
  → no issues.
- `npx vitest --run src/domains/cards` → 6 passed (2 files).

Skipped: full backend suite and `tests/engine/` (not needed for this scope; other lanes hold
uncommitted work in unrelated files). No commit made.

### Anti-vacuity

- Backend, `test_ui_payload_keeps_the_relic_deck_slots`: temporarily restored the collapsed
  payload (`sorted(set(game_deck_ids(...)))`); the test failed at
  `assert len(relic) == 29` → `AssertionError: assert 27 == 29`. Restored the change; test green
  in the 45-passed run above.
- Frontend, `relicPool ... PAX: trzy kopie Shard of the Throne liczone ze slotów talii`:
  temporarily fixed `copies: 1`; vitest failed at
  `expect(shard?.copies).toBe(3)` → `AssertionError: expected 1 to be 3`. Restored
  `copies.get(r.alias) ?? 1`; test green in the 6-passed run above.

Open questions:

- The PAX errata overlay renames the official `shard` to "Shard of the Throne (1)", so the
  library now renders "Shard of the Throne (1) ×3". The ticket's "Shard of the Throne x3" is
  read as the count; renaming the card is a separate data decision (out of scope here).
- The payload uses the manifest default `shard_copies` (3). A game created with
  `pax_shard_copies` 1 or 2 would still show ×3 in the static Components library; the
  game-scoped route currently takes no game state. Out of scope for this ticket.
