---
id: T-0809
title: Objective progress is evaluated once per player and objective in one web-data build
status: done
owner: builder
scope: backend
created: 2026-12-19
---

## Goal

Building the web-data document after every action does not re-evaluate the same objective for the same player
several times: objective progress, score breakdowns and the status-phase panel share one evaluation per
(player, objective) per build, so the document stays fast with 8 players and many revealed objectives.

## Context

- Source: director audit 2026-12-19 wave 1 (`objective_progress.py` finding 6). Judgement call - **measure
  first** (Step 1) and record the numbers in `## Result`.
- Callers per build: `src/api/web_objectives.py:42-58` (`progress` per player per objective), `:146-180`
  (`evaluate` per option), `:205-212` (`scoreable_public_objectives`); `src/api/web_points.py:212-236`
  (`scoreable_public_objectives`, `evaluate` per unscored objective, `scoreable_secret_objectives`);
  `src/api/web_data.py:341-346, 364-386` builds both in one document. Every call builds a new
  `objective_progress.View` (`src/core/objective_progress.py:328-340`, `__post_init__` scans all systems);
  `_beats_n_neighbours` / `_p_push_boundaries` build more Views per neighbour (`:528-537, 1147-1157`).
- Ponytail: a per-build memo (a dict passed down, or one cache object created in `_build_web_data_uncached`)
  keyed by `(player, objective)`; no global cache, no change to scoring semantics; `core/` stays pure.

## Steps

1. Measure: time `build_web_data` on an 8-player mid-game state with ~10 revealed objectives (a save or a test
   fixture); count `View` constructions (monkeypatch). Record both.
2. `src/api/web_data.py`, `src/api/web_objectives.py`, `src/api/web_points.py` - one evaluation memo per build
   shared by the three users.
3. `+tests/test_web_objectives_memo.py` - one build evaluates each (player, objective) at most once (count calls
   via monkeypatch), and the payload equals the un-memoized one.

## Done when

- The count test fails with Step 2 reverted and passes with it (anti-vacuity in `## Result`); before/after timing
  recorded; web-data and web-points tests green.

## QA

```bash
uv run pytest -q tests/test_web_objectives_memo.py tests/test_web_points.py
uv run pytest -q -n auto -k "web_data or web_points or objective" tests --ignore=tests/engine
uv run ruff check src/api/web_data.py src/api/web_objectives.py src/api/web_points.py tests/test_web_objectives_memo.py
uv run mypy src/api/web_data.py src/api/web_objectives.py src/api/web_points.py tests/test_web_objectives_memo.py
```

## Out of scope

- `src/core/objective_progress.py` (T-0807, T-0808).

## Result

### Measurement (Step 1)

Fixture: synthetic 8-player mid-game state (8 factions with controlled home planets, 8 home
systems + Mecatol, 10 revealed public objectives, 1 secret objective per player, scored public
objectives, `StatusPhaseState(step=SCORE_OBJECTIVES)`), built through `build_web_data` with
`viewing_player="p1"`. View constructions counted by monkeypatching `objective_progress.View`;
timing is the median of 15 runs on the same state.

| | `View` constructions / build | build time median |
|---|---:|---:|
| Before (memo disabled / original behaviour) | 371 | 116.94 ms |
| After (per-build memo) | 149 | 72.58 ms |

### Changed files

- `src/api/web_points.py` — `ObjectiveMemo` keyed `(player_id, objective_id)` + memoized
  scoreable public/secret lists; `objective_memo` / `current_memo` context scope; used by
  `build_score_breakdowns`.
- `src/api/web_objectives.py` — `build_objectives`, `_objective_entry` and
  `build_status_payload` accept/use the shared memo.
- `src/api/web_data.py` — `_build_web_data_uncached` creates one memo per build
  (`with web_points.objective_memo(projected, registry, grid) as memo`) and passes it to
  objectives/score breakdowns; the status panel picks it up via the active build scope.
- `tests/test_web_objectives_memo.py` — new tests: at-most-once evaluation count, full payload
  equality vs uncached build, and fresh memo after a state change (no stale results across builds).

### Anti-vacuity

Temporarily disabled caching inside `ObjectiveMemo` (recomputing every call) and ran
`uv run pytest -q tests/test_web_objectives_memo.py`:
`test_one_build_evaluates_each_player_objective_at_most_once` failed at
`tests/test_web_objectives_memo.py:143` with `AssertionError: objective evaluated more than once
in one build: [('p1', 'ancient_monuments'), ...]` (2 passed, 1 failed). Restored caching and ran
green: `3 passed` in the memo file (and `101 passed` across memo + web_points +
objective_progress + pax_gate_objectives).

### QA run

- `uv run pytest -q tests/test_web_objectives_memo.py tests/test_web_points.py` → 8 passed.
- `uv run pytest -q -n auto -k "web_data or web_points or objective" tests --ignore=tests/engine`
  → 1188 passed.
- `uv run ruff check src/api/web_data.py src/api/web_objectives.py src/api/web_points.py
  tests/test_web_objectives_memo.py` → no issues.
- `uv run mypy src/api/web_data.py src/api/web_objectives.py src/api/web_points.py
  tests/test_web_objectives_memo.py` → no issues.

Skipped: full suite / `tests/engine/` (out of scope for this ticket; targeted suite covers all
web-data/web-points/objective tests). No open questions.

### Attempt 2

Review fixes:
- Rerouted `scoreable_public_objectives` / `scoreable_secret_objectives` through the memo:
  `src/core/objectives.py` gained an optional `evaluator` callback (default = `evaluate`);
  `ObjectiveMemo` passes its own evaluator adapter. `ObjectiveMemo` returns copies of the
  cached scoreable lists and documents that it is default-phase only (`ignore_phase=False`).
- Removed the ContextVar machinery: `ObjectiveMemo` is now created in
  `_build_web_data_uncached` and passed explicitly through `_build_game_state`
  (`src/api/web_game.py`) to objectives/score breakdowns. Standalone entry points create a
  fresh memo; `resolve_memo` ignores a memo whose state/registry/grid identity differs.
- Undid the `web_data.py` re-indent churn.
- Counting test patches both `objective_progress.evaluate` and `objectives.evaluate`; added
  a test that a foreign state/grid memo is ignored.

Files added to the change set in Attempt 2: `src/core/objectives.py`, `src/api/web_game.py`
(plus the earlier `web_data.py`, `web_objectives.py`, `web_points.py`,
`tests/test_web_objectives_memo.py`).

Re-measured on the same 8-player / 10-revealed-objective fixture (`View` count via
monkeypatch; median of 15 solo builds):

| | `View` constructions / build | build time median |
|---|---:|---:|
| Before (memo disabled / original behaviour) | 371 | 114.52 ms (min 102.44, max 156.13) |
| After (final design, both evaluate bindings patched) | 81 | 42.27 ms (min 29.91, max 53.11) |

Anti-vacuity on the final design:
- Disabled `ObjectiveMemo` caching: `test_one_build_evaluates_each_player_objective_at_most_once`
  failed at `tests/test_web_objectives_memo.py:163` (`objective evaluated more than once in one
  build`); restored → `4 passed`.
- Dropped the `evaluator` routing from the scoreable memo methods (same failure at line 163);
  restored → `4 passed`.

QA (final):
- `uv run pytest -q tests/test_web_objectives_memo.py tests/test_web_points.py
  tests/test_objective_conditions.py tests/test_objective_events.py
  tests/test_objective_progress.py tests/test_objective_rulings.py` → 148 passed.
- `uv run pytest -q -n auto -k "web_data or web_points or objective" tests --ignore=tests/engine`
  → 1189 passed.
- `uv run ruff check src/api/web_data.py src/api/web_objectives.py src/api/web_points.py
  src/api/web_game.py src/core/objectives.py tests/test_web_objectives_memo.py` → no issues.
- `uv run mypy src/api/web_data.py src/api/web_objectives.py src/api/web_points.py
  src/api/web_game.py src/core/objectives.py tests/test_web_objectives_memo.py` → no issues.

Skipped: full suite / `tests/engine/`. No open questions.
