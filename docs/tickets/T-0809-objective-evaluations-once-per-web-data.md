---
id: T-0809
title: Objective progress is evaluated once per player and objective in one web-data build
status: open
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
