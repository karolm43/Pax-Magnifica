---
id: T-0208
title: Components library shows the three Shard of the Throne copies of the PAX relic deck
status: open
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
