---
id: T-0625
title: Home setup unit keys and structure limits come from web-data, not a client copy
status: open
owner: builder
scope: mixed
created: 2026-12-16
---

## Goal

The home setup panel shows exactly the unit kinds and per-planet structure limits the engine enforces. Today the
frontend keeps its own copy, which can drift from the rules referee.

## Context

- `frontend/src/domains/setup/HomeSetupPanel.tsx:28` `HOME_UNIT_TYPES = ["infantry", "mech", "pds", "spacedock"]`,
  `:42-45` `HOME_STRUCTURE_LIMIT = { pds: 2, spacedock: 1 }`; comments `:25-26`, `:39-40` say web-data does not carry
  them yet.
- Payload `src/api/web_setup.py:156-168` sends `planets, placement, spaceOnly, techOptions, techAmount, techChosen,
  ready`; `_HOME_PLACEMENT_KEYS` `web_setup.py:22-30` is internal only (`:123`).
- Engine source of the limits: `src/core/strategy_cards/common.py:87` `STRUCTURE_LIMIT_PER_PLANET`
  (used by setup validation `src/core/game_setup.py:254,297`). Read it there; do not add a second constant.
- Frontend type `frontend/src/entities/data/types.ts:1445-1460` `GameSetupHome` (+ `GameSetupPlacement` `:1437-1442`).
- Backend tests for the setup payload: grep `web_setup` / `"setup"` in `tests/test_web_data.py` and `tests/test_game_setup.py`.

## Steps

1. `src/api/web_setup.py` - add `placementKeys` (from `_HOME_PLACEMENT_KEYS`, ordered) and `structureLimits`
   (from `STRUCTURE_LIMIT_PER_PLANET`) to the home payload.
2. `frontend/src/entities/data/types.ts` - extend `GameSetupHome` with both fields.
3. `frontend/src/domains/setup/HomeSetupPanel.tsx` - read both from the payload; delete the local constants and the
   "not yet" comments.
4. Tests: backend payload test asserts both fields; `HomeSetupPanel` test uses the payload values (e.g. a fixture
   with a different limit changes the UI).

## Done when

- `HOME_UNIT_TYPES` / `HOME_STRUCTURE_LIMIT` are gone from the frontend; the panel behaves as before.
- Backend and frontend tests green.

## QA

```bash
uv run pytest -q tests/test_web_data.py tests/test_game_setup.py
uv run ruff check src/api/web_setup.py
uv run mypy src/api/web_setup.py
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/setup src/entities/data
npx vitest --run src/domains/setup
```

## Out of scope

- Look of the panel (T-0596), the setup validation rules themselves.
