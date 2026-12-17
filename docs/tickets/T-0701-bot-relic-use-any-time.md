---
id: T-0701
title: Bots can use an "at any time" relic (/relic/use mapped) and are never offered a RelicPlay the core rejects
status: done
owner: builder
scope: backend
created: 2026-12-17
---

## Goal

In a PAX game a bot holding an "at any time" relic (Lightrail Ordnance) can use it like a human through
`/relic/use`, and the bot never tries to "play" such a relic as an ACTION (which the core refuses with a 422).

## Context

- Backlog 2026-12-17 engine suite item 5: `tests/engine/test_route_coverage.py:80` -
  `actor-bearing POST routes neither mapped in bot_http.HTTP nor exempt: ['/relic/use']`. Route since `24749fe1`.
- Route: `src/api/routers/relics.py:80-107` `post_use_any_time_relic` -> `relic_actions.run_any_time_effect`
  (`src/core/relic_actions.py:316-353`); Lightrail hook `src/core/hooks/relics_pax_b.py:737`
  (`relic_actions.declare_any_time`).
- Bot side: `src/api/bot_http.py:39-452` maps `relic_play` (`:299-305`) and `relic_forge` (`:306-312`), no
  `relic_use`. `src/engine/actions.py` has no `RelicUse`; `src/engine/legal_components.py` `any_time()`
  (`:262-271`) has no relic branch; `_relics` (`:129-143`) emits `RelicPlay` from `relic_cards.playability`.
- Latent bug: `relic_cards.playability` returns `kind="passive", playable=True` for a usable any-time relic
  (`src/core/relic_cards.py:54-60`); `_relics` does not filter on kind, so it can offer `RelicPlay` that the core
  rejects at `src/core/relic_cards.py:106-108` ("has no ACTION - it works on its own.").
- Decision (director): **map, not exempt** - it is a real player decision. Follow the existing component-action
  pattern (`src/engine/actions_components.py`; same shape as `RelicPlay`).
- Guards: `tests/engine/test_route_coverage.py`, `tests/engine/test_actions_parity.py` (new kind must be in
  `SCENARIO_KINDS | TARGETED_KINDS`; T-0700 edits the same file - run after T-0700), `tests/test_actor_guard.py`.

## Steps

1. `src/engine/actions_components.py`, `src/engine/actions.py` - `RelicUse` action (kind, params as the route
   takes them, handler calling the same core function as the route).
2. `src/api/bot_http.py` - `"relic_use": ("/relic/use", ...)`.
3. `src/engine/legal_components.py` - emit `RelicUse` from `any_time()` when the relic is any-time and usable;
   `_relics` emits `RelicPlay` only for `kind == "action"` rows.
4. `tests/engine/test_parity_components.py` - PAX state with Lightrail Ordnance + a space dock: `RelicUse`
   offered, applied through the catalog and `POST /relic/use` with no parity diff; `RelicPlay` not offered for it.
5. `tests/engine/test_actions_parity.py` - `relic_use` in `TARGETED_KINDS`.

## Done when

- `test_route_coverage.py` green without an exemption; the new parity test green and red on old code
  (anti-vacuity: drop the `_relics` filter -> the "not offered" assertion fails).

## QA

```bash
uv run pytest -q tests/engine/test_route_coverage.py tests/engine/test_actions_parity.py tests/engine/test_parity_components.py tests/test_actor_guard.py
uv run pytest -q tests/test_relics.py tests/test_pax_relics_b.py
uv run ruff check src/engine src/api/bot_http.py tests/engine
uv run mypy src/engine src/api/bot_http.py tests/engine
```

## Out of scope

- Bot strategy for *when* to use the relic beyond legality (greedy/random may use it like any other action);
  core relic rules; frontend.

## Result

Changed files:

- `src/engine/actions_components.py` - new `RelicUse` (`kind="relic_use"`, `relic_id`, `params`);
  handler `_use_relic` mirrors `POST /relic/use` (`claimed("Use a relic")` guard, clone +
  `relic_actions.run_any_time_effect`, `ValueError` when not implemented), registered in `HANDLERS`.
- `src/engine/actions.py` - `cmp.RelicUse` added to the `Action` union (`ACTION_KINDS` follows).
- `src/api/bot_http.py` - `"relic_use": ("/relic/use", ...)` mapped (not exempt).
- `src/engine/legal_components.py` - `_relics` now emits `RelicPlay` only for `kind == "action"`
  rows; new `_any_time_relics` emitted from `any_time()` for rows with `any_time` + `playable` +
  `implemented`, params variants from `relic_actions.form` (same shape as `_relics`).
- `tests/engine/test_actions_parity.py` - `relic_use` in `TARGETED_KINDS`.
- `tests/engine/test_parity_components.py` - `relic_use` in `COMPONENT_KINDS`; new
  `test_relic_use_any_time`: PAX `BotTable` (`pax_registry`, `pax=True`), active player holds
  `lightrailordnance` + a `spacedock` on a home planet; asserts `RelicUse` offered with a dock
  param, `RelicPlay` for that relic NOT offered, catalog vs `POST /relic/use` parity via
  `BotTable.check` (no diff), relic purged after.

QA (run in this session):

- `uv run pytest -q tests/engine/test_route_coverage.py tests/engine/test_actions_parity.py tests/engine/test_parity_components.py tests/test_actor_guard.py`
  -> `380 passed in 116.86s`.
- `uv run pytest -q tests/test_relics.py tests/test_pax_relics_b.py` -> `250 passed in 11.54s`.
- `uv run ruff check src/engine src/api/bot_http.py tests/engine` -> `All checks passed!`
  (one E501 in the new docstring was shortened, then re-checked green).
- `uv run mypy src/engine src/api/bot_http.py tests/engine` -> `Success: no issues found in 44 source files`.
- After the docstring-only ruff fix: re-ran `test_relic_use_any_time` + route-coverage guards ->
  `6 passed in 9.07s`.

Skipped: none of the ticket QA commands. No full `tests/engine` run (per instructions), no frontend QA (out of scope).

Open questions: none.

### Anti-vacuity

- Temporarily dropped the `_relics` kind filter in `src/engine/legal_components.py`
  (`row["kind"] != "action"` removed) and re-ran
  `uv run pytest -q tests/engine/test_parity_components.py::test_relic_use_any_time`:
  FAILED at `tests/engine/test_parity_components.py:157` -
  `AssertionError: RelicPlay not offered assertion: an any-time relic must not be offered as a turn action`
  (`assert not True`).
- Restored the filter (edit tool only, no git revert) and re-ran the same test: `1 passed`.
