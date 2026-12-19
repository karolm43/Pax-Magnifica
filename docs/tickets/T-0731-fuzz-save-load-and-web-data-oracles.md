---
id: T-0731
title: Fuzzer oracles - save/load and web-data must survive a reload unchanged; heavy checks split
status: open
owner: builder
scope: backend
created: 2026-12-19
---

## Goal

A game saved and loaded at any moment looks and plays exactly the same. The fuzzer checks this during every
game: the web-data every player sees is identical before and after a JSON round-trip and before and after a
real save/load through the save file format. Today it only checks the raw `GameState` round-trip and that
web-data answers HTTP 200.

## Context

- `_Probe` (`tests/engine/fuzz.py:1436-1489`): per step `check_invariants(state, round_trip=heavy)`
  (`:1060-1098`, round-trip at `:1092-1097`), `Invariants.check(state, heavy=heavy)` (`:1304-1325`,
  projections when heavy `:1251-1287`), web-data GET per player only checks status 200 when heavy (`:1474-1482`),
  illegal probe (`:1483-1484`). One `heavy_every` flag drives the round-trip, the projection check and web-data
  (backlog 2026-12-17: "`_Probe` couples web-data frequency with the round-trip/projection heavy flag").
- Save format: SQLite `EventStore` (`src/core/event_store.py`; `current()` `:216`); the app loads saves via
  `AppContext.load_state_file` (`src/api/context.py:248`) and `POST /saves/load`
  (`src/api/routers/network.py:1053`). A save/load oracle must go through the same code a user's load goes
  through (the `EventStore` file + migrations), not only `model_validate`.
- Known open finding (backlog 2026-12-17, item 1): `JSON round-trip changes fields ['setup']` while a seat is
  still choosing its setup in round 1. The new oracle will hit it too; report it, do not fix it here.
- Backlog 2026-12-17: `FUZZ_NOT_YET_COVERED` (`fuzz.py:127`) lacks `phase_next` (T-0276), so `--coverage-gate`
  fails; `test_fuzzer_documented_gaps_are_known_here` checks one direction only. Fix both here (same file).
- web-data endpoint: `GET /api/public/game/{id}/web-data?viewing_player=<pid>` (`tests/test_web_data.py:53`).
  Fields that legitimately change on reload (timestamps from the injected clock, connection state) must be
  listed explicitly in one constant with a comment, never silently ignored.

## Steps

1. `tests/engine/fuzz.py` - split the heavy flag: `--web-data-every N` (web-data fetch + parse), new
   `--roundtrip-every N` (GameState JSON round-trip + projections, default = `--web-data-every`), new
   `--reload-every N` (default 0 = off; the save/load oracle below). Keep today's defaults' behaviour.
2. `tests/engine/fuzz.py` - web-data oracle: on a web-data step, also require the body to be valid JSON and,
   on a round-trip step, fetch web-data for every viewer, round-trip the state (`inject` the reloaded
   `GameState`), fetch again and compare (minus the documented volatile fields). A diff names the viewer and the
   first differing JSON paths.
3. `tests/engine/fuzz.py` - save/load oracle (`--reload-every`): write the current state to a temp
   `EventStore` file, load it back the way the app does (migrations included), `inject` it, compare `GameState`
   and every viewer's web-data, and continue the game FROM the reloaded state (so later steps also prove the
   reloaded game plays on).
4. `tests/engine/fuzz.py` - add `phase_next` to `FUZZ_NOT_YET_COVERED` if it is still not reachable by the
   fuzzer (check first; if it is reachable, make it reachable in the catalog list instead) and make
   `test_fuzzer_documented_gaps_are_known_here` check both directions (`tests/engine/test_fuzz_probes.py`).
5. `tests/engine/test_fuzz_probes.py` - cases: a deliberately broken serializer/state (monkeypatch a field that
   does not survive the round-trip) is caught by step 2 and by step 3 with a readable diff; volatile fields do
   not cause a diff; the split flags fire at their own periods.

## Done when

- `uv run python -m tests.engine.fuzz --games 2 --rounds 3 --roundtrip-every 5 --reload-every 20 --seed 11`
  runs; any diff it finds is listed in `## Result` (expected: the known `setup` round-trip finding, maybe more).
- Tests in step 5 pass; anti-vacuity recorded.

## QA

```bash
uv run pytest -q tests/engine/test_fuzz_probes.py
uv run ruff check tests/engine/fuzz.py tests/engine/test_fuzz_probes.py
uv run mypy tests/engine/fuzz.py tests/engine/test_fuzz_probes.py
uv run pytest -q tests/test_tickets.py
```

## Out of scope

- Fixing what the oracles find (the director tickets each finding).
- `src/**` changes; web-data serializer changes.
