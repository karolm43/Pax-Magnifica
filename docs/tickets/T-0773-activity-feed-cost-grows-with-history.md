---
id: T-0773
title: Activity feed cost does not grow with game length - parse only new rows, memoize rows and filter counts
status: done
owner: builder
scope: mixed
created: 2026-12-19
---

## Goal

In a long game the Activity feed stays as fast after action 1000 as after action 10: the server parses only
the newly added feed entries, and the panel does not re-describe every row on each keystroke or broadcast.

## Context

- Source: director audit 2026-12-19 (`ponytail-audit` of `activity.py` finding 8 and `describeActivity.tsx`
  finding 7). The backend part was re-read by the director; the frontend part is a judgement call - measure
  before/after (Step 4).
- Backend: `src/api/state_service.py:314-335` `activity_feed` caches by `current_seq`, but every commit changes
  `current_seq`, so the next `/history/activity` read (`frontend/src/api/boardQueries.ts:791-799`,
  `staleTime: 0`, invalidated on every push) re-runs `Activity.model_validate_json` for EVERY stored row.
  Entries are immutable (comment `:317-319`, `:49-51`), but history can move: undo / `history goto`
  (`src/api/routers/history.py`) changes `current_seq` and a commit after an undo may drop or replace later
  rows. The incremental cache must stay correct for that (key the parsed rows by `seq`; if the store's row
  set no longer extends the cached prefix, rebuild; `is_current` is recomputed from `current_seq` every
  read).
- Frontend: `frontend/src/domains/game-shell/components/ActivityPanel/ActivityPanel.tsx:100-134` `Row` calls
  `describeActivity(a, ctx)` on every render (not memoized); `:215-220` `counts` scans all entries once per
  filter on every render. `RecentActivity.tsx:99` does the same per row. `displayName` (`ActivityPanel.tsx:48-52`)
  duplicates `playerName` (`describeActivity.tsx:128-135`) - reuse `playerName`.
- `describeActivity.tsx` itself is T-0769's file; do not edit it here.
- Ponytail: no virtualization library, no new dependency; `useMemo` / `React.memo` and a seq-keyed dict.

## Steps

1. `src/api/state_service.py` - incremental parse: keep parsed entries by `seq`; parse only rows not seen
   yet; rebuild when the stored rows are not a continuation of the cache (undo/goto then commit).
2. `+tests/test_activity_feed_cache.py` (new module; `tests/test_activity.py` belongs to T-0768) - note
   `state_service.py:241` already resets the cache on some path, read it first.
   (a) after N commits, one more commit parses exactly one new row (count calls to
   `Activity.model_validate_json` via monkeypatch); (b) undo then a new commit returns exactly the rows the
   uncached path returns.
3. `ActivityPanel.tsx`, `RecentActivity.tsx` - memoize the described view per entry + context (`React.memo`
   on `Row` / `RecentRow` with stable props, or `useMemo`), `counts` in `useMemo` on `data`; `displayName` ->
   `playerName`.
4. `ActivityPanel.test.tsx` - typing in the search box does not call `describeActivity` again for unchanged
   rows (spy), and filter counts stay correct. Record a before/after timing of a 2000-entry render in
   `## Result` (a quick vitest benchmark or `performance.now()` around render is enough).

## Done when

- Backend test (a) fails with Step 1 reverted (anti-vacuity); test (b) passes with and without the cache.
- Frontend test fails with Step 3 reverted; all ActivityPanel tests green.

## QA

```bash
uv run pytest -q tests/test_activity_feed_cache.py
uv run pytest -q -n auto -k "activity or history or state_service" tests --ignore=tests/engine
uv run ruff check src/api/state_service.py tests/test_activity_feed_cache.py
uv run mypy src/api/state_service.py tests/test_activity_feed_cache.py
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components/ActivityPanel
npx vitest --run src/domains/game-shell/components/ActivityPanel
```

## Out of scope

- `src/core/activity.py` (T-0768), `describeActivity.tsx` (T-0769), the event store schema.
- Default-folding or virtualizing old groups (only if Step 4's timing shows it is still needed - then a
  follow-up ticket).

## Result

Changed files:
- `src/api/state_service.py` - `_activity_cache` now stores parsed rows keyed by their `seq` prefix; `activity_feed()` parses only rows past the cached prefix, rebuilds when stored rows do not extend it (undo/goto then commit), and recomputes `is_current` from `current_seq` on each read. `swap_store` still clears the cache.
- `tests/test_activity_feed_cache.py` (new) - incremental parse count per new commit; undo + new commit equals uncached feed and flags.
- `frontend/src/domains/game-shell/components/ActivityPanel/ActivityPanel.tsx` - `Row` wrapped in `memo` + `useMemo(describeActivity)`, `counts` in `useMemo` on `data`, `displayName` removed in favour of `playerName`.
- `frontend/src/domains/game-shell/components/ActivityPanel/RecentActivity.tsx` - `RecentRow` wrapped in `memo` + `useMemo(describeActivity)`.
- `frontend/src/domains/game-shell/components/ActivityPanel/ActivityPanel.test.tsx` - describeActivity spy test (typing search does not re-describe unchanged rows; filter counts stay correct).

Measurements (vitest/jsdom, temporary 2000-entry bench render, temp file removed):
- Before (Step 3 reverted): render 1428.7 ms, search keystroke 705.8 ms.
- After: render 976.0 ms, search keystroke 111.2 ms.

QA:
- `uv run pytest -q tests/test_activity_feed_cache.py tests/test_activity.py tests/test_http_audit.py` -> 198 passed (includes legacy saved `activity_json` load test).
- `uv run pytest -q -n auto -k "activity or history or state_service or chronicle" tests --ignore=tests/engine` -> 258 passed.
- `uv run ruff check src/api/state_service.py tests/test_activity_feed_cache.py` -> no issues.
- `uv run mypy src/api/state_service.py tests/test_activity_feed_cache.py` -> no issues.
- `npx tsc --noEmit -p tsconfig.app.json` -> exit 0, no errors.
- `npx eslint` on changed ActivityPanel files -> no issues.
- `npx vitest --run src/domains/game-shell/components/ActivityPanel` -> 42 files, 218 tests passed.

Skipped:
- `tests/test_state_service*.py` does not exist in the repo; state-service tests live in `tests/test_http_audit.py` and `tests/test_activity.py` (both run above).
- Full suite / `tests/engine` not run (out of scope per ticket).

### Anti-vacuity
- Backend: with Step 1 reverted to the per-`current_seq` cache, `test_one_new_commit_parses_only_the_new_row` failed at `assert parsed == [_activity_json(6)]` (`at index 0 diff: ... "subject": "1" != ... "subject": "6"`, 6 parses); `test_undo_then_commit_matches_uncached_feed` passed both with and without the cache. Restored -> 2 passed.
- Frontend: with Step 3 reverted (plain `Row`/`RecentRow`, inline `counts`), `ActivityPanel.test.tsx` failed at `expect(describeSpy.mock.calls.length).toBe(callsAfterRender)` with `expected 8 to be 4`; restored -> 218 passed.

Note: backend code changed, so the running API server needs a restart to pick up the new cache behaviour.

### Attempt 2

Review fixes:
- `src/api/state_service.py` - `activity_feed()` captures `store = self._store` once and uses it for both reads; cache is tagged with its store so a read racing `swap_store` cannot serve or write the old game's entries; assignment happens only when `self._store is store`. Full cache hits return without rebuilding or reassigning the seqs tuple.
- `tests/test_activity_feed_cache.py` - added `test_swap_store_with_same_seq_count_serves_new_game_feed` (warm A then swap to B with the same row count, different labels) and `test_in_flight_read_during_store_swap_does_not_poison_new_game` (blocked parse in a reader thread, `swap_store` mid-read, new feed is B's).
- `ActivityPanel.tsx` / `RecentActivity.tsx` - removed the inner `useMemo(describeActivity)` inside memoized `Row`/`RecentRow` and the double blank line.

QA (Attempt 2):
- `uv run pytest -q tests/test_activity_feed_cache.py tests/test_activity.py tests/test_http_audit.py` -> 200 passed.
- `uv run pytest -q -n auto -k "activity or history or state_service or chronicle" tests --ignore=tests/engine` -> 260 passed.
- `uv run ruff check src/api/state_service.py tests/test_activity_feed_cache.py` -> no issues.
- `uv run mypy src/api/state_service.py tests/test_activity_feed_cache.py` -> no issues.
- `npx tsc --noEmit -p tsconfig.app.json` -> no errors.
- `npx eslint` on changed ActivityPanel files -> no issues.
- `npx vitest --run src/domains/game-shell/components/ActivityPanel` -> 42 files, 219 tests passed.

Attempt 2 anti-vacuity:
- With the Attempt 2 `state_service.py` fix reverted to the Attempt 1 read/assign, `test_in_flight_read_during_store_swap_does_not_poison_new_game` failed at `assert [entry[1] for entry in fresh] == ["new-1", "new-2"]` (`['initial', 'old-game'] == ['new-1', 'new-2']`). Restored -> 200 passed.
