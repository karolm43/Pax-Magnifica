---
id: T-0477
title: Read a saved game's story (players, standings, activity) without loading it
status: open
owner: builder
scope: backend
created: 2026-12-13
---

## Goal

The home screen can tell "your saga" from the last saved game: who played which faction, who leads on VP, which
round and phase, and the key moments so far. It does this without loading the save into the running game.

## Context

- Save list today: `GET /saves` (HostOnly) at `src/api/routers/network.py:445-456` returns `SaveEntry`
  (`:424-431`: `name, modified, round_number, phase, players, broken, current`). `SaveManager.list()` reads
  state only for those fields (`src/api/saves.py:64-85`). Loading = `POST /saves/load` (`network.py:459-470`),
  which replaces the running game. Not acceptable for a preview.
- Activity is persisted in the save DB: `activity_json` column, read via `activity_rows()`
  (`src/core/event_store.py:39,92-93,167,273-277`).
- The frontend builds the Chronicle from activity entries + players (`frontend/src/domains/chronicle/buildChronicle.ts:1-71`,
  `useChronicle.ts:13-24`). Return entries in the same shape the Activity feed API already serves (find
  the web-data / activity serializer used by `useActivityFeed`), so `buildChronicle` runs unchanged.
- Guards: `tests/test_actor_guard.py` (GET, HostOnly like `/saves`), `tests/test_save_resume.py`,
  `tests/test_save_migrations.py` (old saves must not crash: a broken or old save returns `broken: true`).

## Steps

1. `src/api/saves.py` — `SaveManager.story(name, limit=400) -> SaveStory | None`: read the last state for
   players (id, name, faction_id, color, victory_points), `round_number`, `phase`, `vps_to_win`, plus the last
   `limit` activity entries, read-only (no write, no lock held across the request).
2. `src/api/routers/network.py` — `GET /saves/{name}/story` (HostOnly) → 404 for an unknown name, `broken:
   true` for an unreadable save.
3. `+tests/test_save_story.py` — a short scripted game saved to a temp dir: the story has its players with
   VP, the round, and activity entries in order; the running game is unchanged after the call; an unknown
   name → 404; a guest → 403.

## Done when

- `GET /saves/<name>/story` returns players, standings, round/phase and recent activity for any save, without
  touching the running game.

## QA

```bash
uv run pytest -q tests/test_save_story.py tests/test_save_resume.py tests/test_save_migrations.py tests/test_actor_guard.py
uv run ruff check src/api/saves.py src/api/routers/network.py tests/test_save_story.py
uv run mypy src/api/saves.py src/api/routers/network.py tests/test_save_story.py
```

## Out of scope

- Frontend (T-0478, T-0479).
- Changing the save format.
