---
id: T-0833
title: Process-global game state in core becomes per-task, so two tables in one process never mix
status: done
owner: builder
scope: backend
created: 2026-12-21
---

## Goal

Two games running at the same time in one server (one official, one PAX) each see their own cards, map and
trigger state. Nothing a player does at one table changes what the engine computes at the other.

## Context

- Plan: `docs/plans/online-beta.md` Decision D1 = A (many tables in one process), "Effort" paragraph. This is the
  first D1 ticket; T-0834 builds the table registry on top of it.
- Process-global state found by explore (2026-12-21):
  - `src/core/rules_hooks.py:1514-1527` `_BOUND_REGISTRY` + `bind_registry()` / `bound_registry()` - rebound on
    every `AppContext.registry` access (`src/api/context.py:141-142`); 193 readers in 72 core files call
    `bound_registry()` with no argument. Two tables with different content sets would read each other's registry.
  - `src/core/rules_hooks.py:1654-1660` `_unit_sources_cached` (`lru_cache(512)`) keyed without the registry, reads
    `_BOUND_REGISTRY`, cleared only in `bind_registry`.
  - `src/core/board_graph.py:32-44` `_PROVIDER` bound per `AppContext` creation (`src/api/context.py:129`) - the last
    table wins; `src/api/app.py:292` unbinds on shutdown.
  - `src/core/triggers.py:69,74` `_depth` and `_RESOLVING` - mutated in `fire()` (`:94-107,202-213`); sync code, low
    risk, but shared.
  - Safe (static or keyed by registry instance) - do not touch: the caches listed in the plan's explore notes
    (`achievements.py:20`, `unit_catalog.py:149`, `objective_progress.py:1837`, import-time registration dicts).
- Fix direction: `contextvars.ContextVar` holding the bound registry / grid provider / trigger depth, set per
  request (and per bot task) by the API layer; the public functions (`bound_registry()`, `bind_registry()`,
  board graph provider accessors) keep their signatures, so the 193 readers do not change. The unit-sources cache
  key gains the registry identity (or the cache moves onto the registry object). Copy how ContextVars are already
  used (`src/core/spend_scope.py:27-32`, `src/core/triggers.py:78`).
- Single-table behaviour must stay byte-identical: this ticket changes no rules.

## Steps

1. `src/core/rules_hooks.py` - registry binding and the unit-sources cache become ContextVar-backed /
   registry-keyed; the module-level default still works for scripts and tests that bind once.
2. `src/core/board_graph.py` - grid provider ContextVar-backed, same accessors.
3. `src/core/triggers.py` - `_depth` / `_RESOLVING` ContextVar-backed.
4. `src/api/context.py` - binds through the new per-context API (no behaviour change for one table).
5. `+tests/test_table_isolation_core.py` - two registries (official and PAX content sets) and two grids bound in
   two concurrent asyncio tasks: each task reads only its own registry, grid and unit sources; a trigger firing in
   one task does not change the other's depth. Red on `main` first (record it in `## Result`).

## Done when

- Observable behaviour: none for one table; two tables are isolated (test).
- Test: `tests/test_table_isolation_core.py` passes and failed before the change.
- Guard: full backend suite without `tests/engine` stays green (this touches the most-read function in core).

## QA

```bash
uv run pytest -q tests/test_table_isolation_core.py tests/test_triggers.py
uv run pytest -q -n auto --dist worksteal --ignore=tests/engine
uv run ruff check src/core/rules_hooks.py src/core/board_graph.py src/core/triggers.py src/api/context.py tests/test_table_isolation_core.py
uv run mypy src/core/rules_hooks.py src/core/board_graph.py src/core/triggers.py src/api/context.py tests/test_table_isolation_core.py
```

## Out of scope

- The table registry, routing, WebSocket, bot runner (T-0834).
- Changing any of the 193 `bound_registry()` call sites.

## Result

### Changed files

- `src/core/rules_hooks.py` - `_BOUND_REGISTRY` is a `ContextVar`; `bind_registry()`/`bound_registry()`
  keep signatures and default `None`; `_unit_sources_cached` is keyed by the registry object
  (no clear-on-bind); internal direct reads use `_BOUND_REGISTRY.get()`.
- `src/core/board_graph.py` - `_GRID_PROVIDER` `ContextVar`; `grid_provider()`/`bind_grid_provider()`/
  `bound_grid()` same signatures. Module `__getattr__` keeps the read-only `_PROVIDER` alias because
  64 existing out-of-scope tests read it directly.
- `src/core/triggers.py` - `_depth` and `_RESOLVING` are `ContextVar`s (`fire`, `_resolving`,
  `is_resolving`).
- `src/api/context.py` - new `AppContext.bind_current_context()` binds the grid provider and the
  current game's registry in the current task; called from `__init__` and from `get_ctx`
  (now `async def`, same dependency contract).
- `tests/test_triggers.py` - `test_rekurencja_jest_ograniczona` sets/resets the `_depth` ContextVar
  instead of `monkeypatch.setattr(triggers, "_depth", int)` (the QA file named in the ticket).
- `tests/test_table_isolation_core.py` - new test: two registries (official/PAX), two grids and
  unit sources across concurrent asyncio tasks; trigger depth across two concurrent fires.

### QA

- `uv run pytest -q tests/test_table_isolation_core.py tests/test_triggers.py` -> 54 passed in 3.35s.
- `uv run ruff check src/core/rules_hooks.py src/core/board_graph.py src/core/triggers.py src/api/context.py tests/test_table_isolation_core.py tests/test_triggers.py` -> no issues.
- `uv run mypy src/core/rules_hooks.py src/core/board_graph.py src/core/triggers.py src/api/context.py tests/test_table_isolation_core.py tests/test_triggers.py` -> success (no issues in 6 files).
- `uv run pytest -q -n auto --dist worksteal --ignore=tests/engine` -> 11812 passed, 112 skipped,
  6 failed, all in `tests/test_text_pins.py` (out-of-scope untracked file owned by a parallel
  builder; `src/audit/text_pins.py` mtime 09:48:48 during the 7:50 run). Re-run alone and under
  xdist `uv run pytest -q -n auto --dist worksteal tests/test_text_pins.py` -> 8 passed.
- Also ran `tests/test_api_double_submit.py`, `tests/test_action_card_windows.py` -> 29 passed in 73.56s.
- Skipped: `tests/engine` (per ticket), arena runs.

### Anti-vacuity

New tests written and run before the production change (red on `main`):

- `test_registry_grid_and_unit_sources_are_per_task` failed at `tests/test_table_isolation_core.py:113`
  (`assert bound_reg is bound`: official task read the PAX registry).
- `test_trigger_depth_is_per_task` failed at `tests/test_table_isolation_core.py:166`
  (`assert [2, 2] == [1, 1]`: both tasks saw the shared depth).
- After the production change, both pass in the 54-passed run above.

### Open questions / notes

- No unsourced rules touched; no behaviour change for one table.
- `bind_current_context()` is called per request in `get_ctx`; app.py middleware/WebSocket paths are
  untouched (owned by T-0834 / parallel builders).

### Attempt 2

Already in the working tree from earlier builder sessions (verified, not redone):

- `_BOUND_REGISTRY`, `_GRID_PROVIDER`, `_depth`, `_RESOLVING` are `ContextVar`s; unit-sources cache
  keyed by registry; `bind_current_context()` called from `AppContext.__init__`, `get_ctx`,
  `BotRunner.step()` and the mutating-request middleware before `settle_due`; `Executor.context()`
  and `simulate.Table.context()` bind registry (+ grid copy for `Table`); `lifespan` no longer calls
  `bind_grid_provider(None)`; the T-0028 comment lives once in `bind_current_context`; `board_graph`
  has no `__getattr__` / `_PROVIDER` alias and all ~40 tests use the public accessors; the 7 tests in
  `tests/test_table_isolation_core.py` include the seams (table, executor, bot runner, middleware)
  and cover `_depth.get()`, `temporary_hooks()` and resolving-set isolation across threads.

Added in this attempt: nothing in `src/` or tests - all checklist items were present and green.
Re-verified anti-vacuity of the four seam tests by disabling the four bind hunks at once:
`test_simulate_table_context_binds_own_registry_and_grid`,
`test_executor_inline_context_binds_registry` (`assert seen == [pax_registry]` -> `[None]`),
`test_bot_runner_step_binds_context_in_fresh_task` (`assert bound_grid is not None`),
`test_middleware_settle_due_sees_bound_grid` (`assert bound_grid is not None`) all failed; green
after restoring.

QA in this attempt:

- `uv run pytest -q tests/test_table_isolation_core.py tests/test_triggers.py tests/engine/test_bot_runner.py`
  -> 78 passed in 242.46s.
- `uv run ruff check` on `src/api/{app,bot_runner,context}.py`, `src/core/{board_graph,rules_hooks,triggers}.py`,
  `src/engine/{compute,simulate}.py`, `tests/test_table_isolation_core.py`, `tests/test_triggers.py`
  -> All checks passed.
- `uv run mypy` on the same files -> Success: no issues found in 10 source files.
- `uv run pytest -q -n auto --dist worksteal --ignore=tests/engine`
  -> 11856 passed, 112 skipped in 350.02s.
- Skipped: `tests/engine` (per ticket), arena runs.
- Status: review; no commit made.
