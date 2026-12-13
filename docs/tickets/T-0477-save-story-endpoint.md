---
id: T-0477
title: Read a saved game's story (players, standings, activity) without loading it
status: done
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

## Result

- `src/api/saves.py`: `SaveManager.story(name, limit=400) -> SaveStory | None` (plus
  `SaveStoryPlayer`/`SaveStoryEntry` dataclasses). Opens the save SQLite read-only
  (`mode=ro` URI — no `EventStore` schema init, no writes, no lock past the call), checks the
  name against the existing pattern and that the resolved file sits directly in the saves
  directory, reads the current snapshot through `save_migrations.load_state` (old saves
  migrate, never spuriously "broken") and the last `limit` activity rows at or before
  `current_seq`, in order. Unknown/invalid/traversal names return `None`; an existing but
  unreadable file returns `SaveStory(broken=True)`. Only public facts are copied out
  (player id/name/faction/color/VP/`is_bot`, round, phase, `vps_to_win`, activity entries —
  the same feed `/history/activity` serves); nothing from `private` state is read.
- `src/api/routers/network.py`: `GET /saves/{name}/story` (HostOnly, like `/saves`) →
  `SaveStoryResponse{name, broken, round_number, phase, vps_to_win, players[], activity}`
  where `activity` is the exact `ActivityFeed` DTO (`entries`/`players`/`current_seq`), so
  `buildChronicle` runs unchanged on T-0478's side. Unknown name (or saves disabled) → 404;
  broken save → 200 with `broken: true`. `phase` uses the same casing as the `/saves` list.
- `tests/test_save_story.py` (new, 6 tests): story facts + feed order/shape, no-secret leak,
  running game and save-file bytes unchanged, `limit`, unknown/traversal → 404, broken save,
  legacy (pre-versioning) save, guest → 403.

### QA

- `uv run pytest -q tests/test_save_story.py tests/test_save_resume.py tests/test_save_migrations.py tests/test_actor_guard.py tests/test_network_game.py`
  → **409 passed** (run twice: before and after the anti-vacuity restore).
- `uv run ruff check src/api/saves.py src/api/routers/network.py tests/test_save_story.py` → no issues.
- `uv run mypy src/api/saves.py src/api/routers/network.py tests/test_save_story.py` → no issues.
- Skipped: frontend QA (out of scope, T-0478/T-0479).

### Anti-vacuity

- Disabled the route by editing only `src/api/routers/network.py` (temporary
  `raise HTTPException(404, "ANTI-VACUITY DISABLED")` at the top of `get_save_story`), then:
  `uv run pytest -q tests/test_save_story.py::test_story_returns_public_facts_and_leaves_running_game_and_file_untouched`
  → **1 failed**: `AssertionError: {"detail":"ANTI-VACUITY DISABLED"}` at
  `assert res.status_code == 200, res.text` (tests/test_save_story.py:114), `assert 404 == 200`.
- Restored the route (edit back) and re-ran the full QA set → **409 passed**, ruff/mypy clean.
  No git stash/checkout/restore was used.

### Open questions

- None. Host-only access follows the ticket (`GET`, HostOnly like `/saves`; guest → 403 test).
