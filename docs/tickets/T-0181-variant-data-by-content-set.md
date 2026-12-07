---
id: T-0181
title: Public variant-data endpoint by content set (no running game needed)
status: done
owner: builder
scope: backend
created: 2026-12-07
---

## Goal

The main-menu Components library and the game-setup faction picker must be able to show PAX 1.0 card texts
before any PAX game exists. Today the only source is `/api/public/game/{id}/variant-data`, which answers with
the registry of the game currently in memory, so outside a running PAX game the PAX texts never reach the UI.

## Context

- User bug report 2026-12-07: components changed by PAX do not appear in the main-menu "Components" library
  nor in faction selection in the lobby.
- `src/api/routers/game.py:79-89` `get_variant_data` returns `annotate_variant_payload(ctx.registry)`.
- `src/api/pax_status.py:14-24` `annotate_variant_payload(registry, payload=None)` — needs a registry.
- `src/api/context.py:127-144` `registry_for(content_set)` builds/caches a registry for a content set without a
  game (used by `/game/new`, `game.py:410`). `src/core/variants.py:55-56` `OFFICIAL = "official"`,
  `PAX = "pax-1.0"`; `variants.validate_content_set`.
- Existing test of the game-scoped route: `tests/test_pax_content_set.py:229-240`.
- No rules involved (static card data delivery only) — no rulings step.

## Steps

1. `src/api/routers/game.py` — add `GET /api/public/variant-data/{content_set}` returning
   `annotate_variant_payload(ctx.registry_for(content_set))`. Read-only and public like the game-scoped route
   (static card data, no state) — no `actor`. Unknown content set → HTTP 422 (map the `ValueError` from
   `validate_content_set`, or the existing error mapping if it already does). Docstring in English.
   The payload shape is identical to the game-scoped route (`variants`, `badges`, `entries`, `decks`, with
   `pax_status` on PAX entries).
2. Make sure the new route does not change the registry of the running game (`ctx.registry` stays the
   registry of the game state) — `registry_for` must not swap the current one.
3. `tests/test_pax_content_set.py` — new cases: `/api/public/variant-data/pax-1.0` returns PAX entries with
   `pax_status` while the game in memory is official; `/api/public/variant-data/official` returns empty
   `entries`; an unknown set returns 422; after the call the game-scoped route still answers for the game's
   own content set.

## Done when

- `GET /api/public/variant-data/pax-1.0` answers with the same payload a PAX game gets, with an official
  game (or none) loaded.
- Tests above pass; `tests/test_actor_guard.py` stays green (GET route, not mutating).

## QA

```bash
uv run pytest -q tests/test_pax_content_set.py tests/test_actor_guard.py
uv run ruff check src/api/routers/game.py tests/test_pax_content_set.py
uv run mypy src/api/routers/game.py tests/test_pax_content_set.py
```

## Out of scope

- `frontend/**` (T-0182), any `src/core/**` change, `/factions` and `/components` routes.
- The uncommitted PAX work in the tree (T-0116, T-0119, T-0126, T-0130, T-0176): do not touch those files.

## Result

Changed files:

- `src/api/routers/game.py` — new public `GET /api/public/variant-data/{content_set}` returning
  `annotate_variant_payload(ctx.registry_for(content_set))`; `VariantConfigError`/`ValueError` → HTTP 422.
  English docstring. `ctx.registry_for` only builds/caches a per-set registry, so the bound registry of the
  game in memory is untouched (`src/api/context.py` needed no change).
- `tests/test_pax_content_set.py` — three new cases: PAX payload with no PAX game (official game in memory),
  including `pax_status` on every entry and equality with what a PAX game's game-scoped route returns;
  the game-scoped route keeps the game's own content set; the bound `rules_hooks` registry stays the official
  game's registry; unknown set → 422.

QA (all run in this session):

```text
uv run pytest -q tests/test_pax_content_set.py tests/test_actor_guard.py   -> 347 passed
uv run ruff check src/api/routers/game.py tests/test_pax_content_set.py    -> No issues found
uv run mypy src/api/routers/game.py tests/test_pax_content_set.py          -> No issues found
```

Skipped: full test suite, `tests/engine/` (out of scope), frontend QA (no frontend change).

Open questions: none. No commit made.

