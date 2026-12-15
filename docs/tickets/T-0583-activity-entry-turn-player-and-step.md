---
id: T-0583
title: Activity entries carry whose turn it was and which tactical step
status: open
owner: builder
scope: mixed
created: 2026-12-14
---

## Goal

Every feed entry knows whose turn it happened in and, during a tactical action, in which step (Activation, Movement,
Space cannon, Space combat, Invasion, Production). The feed (T-0584) needs this to group lines as "Sol's turn ->
Movement -> ..." the way the reference log does - including other players' secondaries and reactions, which belong to
the turn holder's turn.

## Context

- `src/core/activity.py:246-259` `Activity` dataclass (`kind, action, actor_id, target_id, subject, detail, round,
  phase, facts`); every constructor in `derive_activity` gets `**base`, built once at `:2268`
  (`{"round": after.round_number, "phase": after.phase.value}`) - add the new keys there and they reach every entry.
- Entries are derived at commit time (`src/api/state_service.py:136-142`) and stored as JSON per snapshot
  (`src/core/event_store.py:166-175`); old saves have no new keys -> defaults `None` must parse
  (`state_service.activity_feed()` `:293-304`).
- Turn holder: use the same source as web-data `activeTurnPlayer` (grep `activeTurnPlayer` in
  `src/api/web_game.py`), falling back to `active_player_id` (`src/core/game_state.py:1789`); only in the action
  phase, else `None`.
- Step: `before.tactical_step` (`src/core/game_state.py:29-44`); the `tactical.activate` entry (`activity.py:395-400`)
  gets `"ACTIVATION"`; outside a tactical action `None`.
- API: `src/api/schemas/common.py:123-132` `ActivityEntry.activity: Activity` serialises the dataclass; frontend type
  `frontend/src/api/boardQueries.ts:743-761` (`Activity`).
- Guard `tests/test_activity.py`; no time calls in core.

## Steps

1. `src/core/activity.py` - `Activity` gets `turn_player: str | None = None` and `step: str | None = None`; fill them
   in `base` (`:2268`) from `before` (turn holder + `tactical_step.value`), override `step="ACTIVATION"` for
   `tactical.activate`.
2. `frontend/src/api/boardQueries.ts:743` - `turn_player?: string | null; step?: string | null` on `Activity`.
3. `tests/test_activity.py` - cases: activation entry has `step == "ACTIVATION"` and `turn_player == <active>`; a
   movement commit has `step == "MOVEMENT"`; a strategy-phase pick has `turn_player is None`; another player's
   secondary during A's strategic action has `actor_id == other`, `turn_player == A`; an old JSON entry without the
   keys still parses.

## Done when

- New fields present on every new entry; tests red on HEAD, green after; full `tests/test_activity.py` green.

## QA

```bash
uv run pytest -q tests/test_activity.py
uv run ruff check src/core/activity.py tests/test_activity.py
uv run mypy src/core/activity.py tests/test_activity.py
cd frontend && npx tsc --noEmit -p tsconfig.app.json
```

## Out of scope

- Feed rendering (T-0584, T-0585), new facts, `describeActivity.tsx`.
