---
id: T-0625
title: Home setup unit keys and structure limits come from web-data, not a client copy
status: done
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

## Result

Changed files:

- `src/api/web_setup.py` â€” `_home_payload` now sends `placementKeys` (`list(_HOME_PLACEMENT_KEYS)`)
  and `structureLimits` (`dict(STRUCTURE_LIMIT_PER_PLANET)` imported from
  `src.core.strategy_cards.common`, the existing single source used by setup validation).
- `frontend/src/entities/data/types.ts` â€” `GameSetupHome` extended with `placementKeys: string[]`
  and `structureLimits: Record<string, number>`.
- `frontend/src/domains/setup/HomeSetupPanel.tsx` â€” deleted `HOME_UNIT_TYPES` and
  `HOME_STRUCTURE_LIMIT`; keys and structure limits now read from `home.placementKeys` /
  `home.structureLimits` in the panel and `validateHomeDraft`; placement cloning/totals are
  dynamic over the payload keys; display label/plural maps kept as presentation only with
  fallbacks. Removed the stale "not yet in web-data" comments.
- `frontend/src/domains/setup/HomeSetupPanel.test.tsx` â€” fixture updated; new test proves a
  payload with a different key list (`mech` absent) and a different PDS limit (3) drives the
  rendered rows, the `(max 3)` label, validation and the over-limit message.
- `frontend/src/domains/setup/GameSetupOverlay.test.tsx` â€” `home()` fixture updated with the
  two new fields.
- `tests/test_web_data.py` â€” setup payload test asserts `placementKeys` and `structureLimits`
  and that placement keys match `placementKeys`.

Old saves in the HOME stage: `build_setup_payload` computes the `home` block from live state
on every web-data request, so a loaded old save receives the new fields without migration
(existing setup/save tests in `tests/test_game_setup.py` and `tests/test_web_data.py` pass).

QA (run after restoring production hunks):

- `uv run pytest -q tests/test_web_data.py tests/test_game_setup.py` â€” 93 passed.
- `uv run ruff check src/api/web_setup.py` â€” No issues found.
- `uv run mypy src/api/web_setup.py` â€” No issues found.
- `npx tsc --noEmit -p tsconfig.app.json` â€” No errors found.
- `npx eslint src/domains/setup src/entities/data` â€” No issues found.
- `npx vitest --run src/domains/setup` â€” PASS (287) FAIL (0).

Skipped: none.

### Anti-vacuity

- Backend: temporarily removed `placementKeys`/`structureLimits` from `_home_payload`;
  `tests/test_web_data.py::test_setup_home_payload_shows_viewer_home_and_drops_legacy_fields`
  failed with `KeyError: 'placementKeys'` at `tests/test_web_data.py:1218`. Restored; full
  targeted pytest run green (93 passed).
- Frontend: temporarily forced `HomeSetupPanel`'s validation and component to the old
  hardcoded keys `["infantry", "mech", "pds", "spacedock"]` and limits `{pds: 2, spacedock: 1}`;
  `HomeSetupPanel.test.tsx` new test failed at `HomeSetupPanel.test.tsx:139`
  (`expect(screen.queryByLabelText("Mech on Jord")).toBeNull()` found the hardcoded Mech row).
  Restored; `npx vitest --run src/domains/setup` green (287 passed, 0 failed).

Open questions: none.
