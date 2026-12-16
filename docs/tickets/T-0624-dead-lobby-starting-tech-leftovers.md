---
id: T-0624
title: Remove the dead lobby starting-tech leftovers after T-0595
status: done
owner: builder
scope: mixed
created: 2026-12-16
---

## Goal

After T-0595 the lobby no longer chooses starting technologies (they are chosen in the in-game setup window). The
code still carries a few lobby/setup-wizard leftovers of the old chooser; remove them so nobody wires them back.

## Context

- `frontend/src/domains/network/setupSync.ts:86` - `GUEST_FIELDS` still contains `"startingTech"` (used `:663`); the
  backend twin `src/api/lobby_draft.py:43` already dropped it (guarded by `tests/test_lobby_draft_settings.py:459-484`).
- `src/api/routers/network.py:521` - `"startingTech": []` in the bot-seat patch of the deal endpoint (comment
  `:517-518`).
- `frontend/src/domains/setup/setupSteps.ts:28` `SlotConfig.startingTechAmount` (only doc comments `:38-39`), label
  `:59` `"Faction & starting technologies"`, unused optional `isApplicable` `:45`; `useSetupStore.ts:14` only reads
  `SETUP_STEPS.length`. Check `setupSteps.test.ts`.
- **Keep (alive, not lobby):** in-game setup `src/api/routers/setup.py:36`, `src/api/schemas/setup.py:89-95,634`,
  `src/api/web_setup.py:150-155`, `StartingTechChoice.tsx`, `FactionSummary.tsx` read-only starting techs, god-mode
  `useBoardEditor.ts:1184-1189`, bot `src/api/bot_http.py:48`, the legacy `/game/new` `starting_tech` request field
  (`schemas/setup.py:239,264`, `useNewGame.ts:73`), the tolerated stored key note `lobby_draft.py:430-431`.

## Steps

1. `frontend/src/domains/network/setupSync.ts` - drop `"startingTech"` from `GUEST_FIELDS`; adjust its test if one
   pins the set.
2. `src/api/routers/network.py` - drop the `"startingTech": []` line and the comment that justifies it; make sure
   the deal endpoint test still passes (`tests/test_network_game.py`, `tests/test_lobby_draft_settings.py`).
3. `frontend/src/domains/setup/setupSteps.ts` - remove `startingTechAmount` and the unused `isApplicable`; label
   becomes `"Faction"` (or the existing step wording without technologies); update `setupSteps.test.ts`.

## Done when

- No lobby/wizard code path mentions `startingTech` except the kept list above (grep listed in `## Result`).
- Tests green.

## QA

```bash
uv run pytest -q tests/test_network_game.py tests/test_lobby_draft_settings.py
uv run ruff check src/api/routers/network.py
uv run mypy src/api/routers/network.py
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/network src/domains/setup
npx vitest --run src/domains/network src/domains/setup
```

## Out of scope

- The legacy `/game/new` field, the in-game setup window, bots, god-mode.

## Result

Changed files:
- `frontend/src/domains/network/setupSync.ts` â€” dropped `"startingTech"` from `GUEST_FIELDS`; exported the set for the test.
- `frontend/src/domains/network/setupSync.test.ts` â€” added `GUEST_FIELDS` test (backend parity, no legacy `startingTech`).
- `src/api/routers/network.py` â€” bot-seat deal patch writes only `factionId`; removed `"startingTech": []` and its justifying comment sentence.
- `tests/test_network_game.py` â€” deal test now asserts a legacy `startingTech` on a bot slot is left untouched instead of reset to `[]`.
- `frontend/src/domains/setup/setupSteps.ts` â€” removed `SlotConfig.startingTechAmount`, unused `isApplicable`, related doc mentions; faction label is `"Faction"`.
- `frontend/src/domains/setup/setupSteps.test.ts` â€” did not exist; created with step-sequence/label and `insertStep` tests.

Grep (`rg -n "startingTech" src/api/routers/network.py frontend/src/domains/network/setupSync.ts frontend/src/domains/setup/setupSteps.ts frontend/src/domains/setup/setupSteps.test.ts`): no matches in production code; only test files under `frontend/src/domains/setup/` (`useSetupStore.test.ts`, `room/useLobbyRoom.test.ts`, `room/LobbyRoom.test.tsx`) assert the legacy key is ignored, plus in-game `GameSetupOverlay.tsx` (kept, out of scope).

QA:
- `uv run pytest -q tests/test_network_game.py tests/test_lobby_draft_settings.py` â€” 120 passed.
- `uv run ruff check src/api/routers/network.py` â€” clean.
- `uv run mypy src/api/routers/network.py` â€” clean.
- `cd frontend && npx tsc --noEmit -p tsconfig.app.json` â€” clean.
- `cd frontend && npx eslint src/domains/network src/domains/setup` â€” clean.
- `cd frontend && npx vitest --run src/domains/network src/domains/setup` â€” 371 passed, 0 failed.

### Anti-vacuity
- `setupSync.test.ts` "matches the backend guest fields and carries no legacy startingTech": re-adding `"startingTech"` to `GUEST_FIELDS` failed at `setupSync.test.ts:204:38` (`expected [ 'color', 'factionId', 'name', 'seat', 'startingTech' ] to deeply equal [ Array(4) ]`); restored â†’ green (20 passed).
- `setupSteps.test.ts` "lists the three stepsâ€¦" and "insertStep insertsâ€¦": restoring label `"Faction & starting technologies"` failed at `setupSteps.test.ts:10:74` and `:22:69`; restored â†’ green.
- `tests/test_network_game.py::test_draw_two_deal_guest_picks_only_from_own_offers`: restoring `"startingTech": []` to the bot patch failed at `tests/test_network_game.py:562` (`assert [] == ['zz_tech']`); restored â†’ green. Removed fields (`SlotConfig.startingTechAmount`, `isApplicable`) are type-only removals verified by `tsc`.

Skipped: none. Open questions: none (ticket named `setupSteps.test.ts`, which was absent â€” created rather than updated).
