---
id: T-0753
title: Sustain trace records are validated when a state enters the game (no 500 on malformed records)
status: done
owner: builder
scope: backend
created: 2026-12-19
---

## Goal

A loaded save or an uploaded state with a broken Direct Hit / sustain record is refused with a clear error,
instead of the game answering every later request (hand edit, tech exhaust, player edit, epilogue) with a
server error.

## Context

- Source: `docs/audit/2026-12-19/API_SCHEMA_FUZZ.md` rows `/epilogue/open`, `/player/hand/set`,
  `/player/tech/toggle-exhaust`, `/player/{player_id}/edit` - all `KeyError: 'player'` from
  `src/core/hooks/reactions_combat.py:1170` (`sustain_outside_combat`), 4 of the 7 distinct 5xx.
- `src/core/game_state.py:2018` - `sustain_trace: list[dict[str, Any]]`, no shape check, so `[{}]` validates.
- Writers in core always write the full shape (`player`, `base_type`, `by`, `position`, optional `zone`,
  `count`, optional `galvanized`): `src/core/invasion_defense.py:266-279`, `src/core/space_cannon.py:1308-1317`,
  both via `battle.sustain_records` (`src/core/battle.py:2606-2614`).
- Readers that index keys directly: `reactions_combat.py:1160-1177`, `1193-1197`, `1378-1395`, `1467-1470`.
- Only ingestion paths can put a malformed record in: `PUT /state` (`src/api/routers/history.py:24-30`, body
  is `GameState`) and save load (`src/core/event_store.py:441-443` -> `save_migrations.load_state`;
  `POST /saves/load`, `src/api/routers/network.py:1053`). `POST /god-mode/patch` cannot (no such field,
  `src/api/schemas/common.py:186-213`).
- One central point: validate at the model, not in each reader (AGENTS.md "Central points").

## Steps

1. `src/core/game_state.py` - add a field validator on `GameState.sustain_trace` that requires every record
   to carry `player`, `base_type`, `by`, `position` (str) and `count` (positive int); a record missing one
   raises a `ValueError` naming the missing key. Keep the field type `list[dict[str, Any]]` (no save format
   change); valid saves load unchanged.
2. `tests/test_game_state.py` (or the existing test module for `game_state.py`; find it with
   `rg -l "GameState.model_validate" tests`) - `[{}]` and a record without `player` are rejected; a record
   produced by `battle.sustain_records` passes; a JSON round-trip of a state with a valid trace is unchanged.
3. API test in the same module or `tests/test_history.py` (find the existing `PUT /state` test with
   `rg -n "put\(\"/state\"" tests`): `PUT /state` with a malformed `sustain_trace` answers 422, not 500.

## Done when

- `PUT /state` with `sustain_trace: [{}]` -> 422; the four routes above can no longer reach the `KeyError`.
- Tests named in Steps 2-3 pass; with the validator removed they fail (anti-vacuity).
- `tests/test_actor_guard.py` and the save/load tests stay green.

## QA

```bash
uv run pytest -q tests/test_actor_guard.py tests/test_tickets.py
uv run pytest -q -n auto -k "sustain or direct_hit or save or state" tests
uv run ruff check src/core/game_state.py
uv run mypy src/core/game_state.py
```

## Out of scope

- Changing readers in `reactions_combat.py`; a typed Pydantic model for the record (save format change);
  the other three 5xx (T-0754).

## Result

### Changed files

- `src/core/game_state.py` â€” `GameState._validate_sustain_trace` field validator (`mode="after"`) on
  `sustain_trace`: every record must carry `player`, `base_type`, `by`, `position` (str) and `count`
  (positive int, bool rejected); missing key raises `ValueError` naming the key. Field type stays
  `list[dict[str, Any]]`.
- `tests/test_game_state.py` â€” rejects `[{}]`, rejects a record without `player`, parametrized bad
  field values, accepts `battle.sustain_records` output, valid trace JSON round-trip unchanged.
- `tests/test_api.py` â€” `PUT /state` with `sustain_trace: [{}]` returns 422 (the existing `PUT /state`
  test module; `tests/test_history.py` does not exist).

### QA

- `uv run pytest -q tests/test_actor_guard.py tests/test_tickets.py` â€” 354 passed.
- `uv run pytest -q -n auto -k "sustain or direct_hit or save or state" tests` â€” 359 passed in 132.48s.
- `uv run ruff check src/core/game_state.py` â€” no issues.
- `uv run mypy src/core/game_state.py` â€” no issues.
- Targeted new tests: `uv run pytest -q tests/test_game_state.py tests/test_api.py -k "sustain_trace or malformed_sustain"` â€” 13 passed.
- Not run (per orchestrator lane constraint): full suite, e2e, fuzz/schemathesis, arena.

### Anti-vacuity

Temporarily disabled `@field_validator("sustain_trace", mode="after")` in `src/core/game_state.py`, ran
the targeted new tests: 11 failed, 2 passed (the 2 passing are the positive acceptance/round-trip tests).
Failures: `tests/test_game_state.py::test_sustain_trace_rejects_empty_record` (`DID NOT RAISE ValueError`),
`test_sustain_trace_rejects_record_without_player`, all 8 `test_sustain_trace_rejects_bad_field_values[...]`,
and `tests/test_api.py::test_put_state_rejects_malformed_sustain_trace` (`assert 200 == 422` at line 277).
Restored the validator; same command 13 passed.

No open questions.
