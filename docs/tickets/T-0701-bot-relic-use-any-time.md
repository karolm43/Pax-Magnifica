---
id: T-0701
title: Bots can use an "at any time" relic (/relic/use mapped) and are never offered a RelicPlay the core rejects
status: open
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
