---
id: T-0595
title: Lobby no longer asks for starting technologies (the choice moved into the game's setup window)
status: open
owner: builder
scope: mixed
created: 2026-12-14
---

## Goal

In the lobby, a faction that chooses starting technologies (Winnu, Argent, TE / PAX choosers) shows its options only
as information ("chooses 1 of these at the start of the game"); nobody has to pick there, and the Start button is never
blocked by a missing tech choice. The pick happens in the game's setup window (T-0594).

## Context

- User decision 2026-12-14: move the starting-tech choice fully into the game setup window. Recorded in R16 / R45 §45.4
  by T-0591.
- Lobby chooser added by T-0527: `StartingTechChoice` rendered in `frontend/src/domains/setup/FactionSummary.tsx`
  (`:920-924`; component moved to `frontend/src/domains/setup/StartingTechChoice.tsx` by T-0594), passed through
  `frontend/src/domains/setup/preview/FactionPreview*.tsx` and `frontend/src/domains/setup/room/LobbyRoom.tsx`
  (`:539`, `:595`); start blocker "choose exactly N starting technologies" (grep in `setup/room/` and `useSetupStore.ts`).
- Data path: slot `startingTech` (`frontend/src/domains/setup/useSetupStore.ts:107`), copied into the new-game request
  only when required (`:870-885`); lobby guest field `"startingTech"` (`src/api/lobby_draft.py:43` `GUEST_FIELDS`),
  synced in `frontend/src/domains/setup/room/useLobbyRoom.ts:400`; any backend lobby start check on it (grep
  `starting_tech` / `startingTech` in `src/api/`).
- The new-game request keeps `starting_tech` (tests, lab, bots) - only the lobby stops sending it.
- `frontend/src/domains/setup/room/**` and `setup/preview/**` are being edited by the parallel Milty session (T-0536,
  T-0537): start only after both are committed.

## Steps

1. `FactionSummary.tsx` / `setup/preview/**` / `LobbyRoom.tsx` - remove the interactive chooser and its props; show
   the options read-only (small tech chips with names, "chooses N at the start of the game").
2. `useSetupStore.ts`, `useLobbyRoom.ts` - drop `startingTech` from slots, sync and `toNewGameRequest`; remove the
   start blocker.
3. `src/api/lobby_draft.py` - drop `"startingTech"` from `GUEST_FIELDS` and any start validation on it; tolerate the
   key in old lobby payloads.
4. Tests: `LobbyRoom.test.tsx` (Winnu seat: no chooser, Start enabled), `useLobbyRoom.test.ts`,
   `tests/test_lobby_draft_settings.py` (or the lobby test that covered `startingTech`), e2e selectors that clicked the
   chooser (`rg -n "starting" frontend/e2e`).

## Done when

- No starting-tech input anywhere in the lobby; Start never blocked by it; tests green; `npm run e2e` green.

## QA

```bash
uv run pytest -q tests/test_lobby_draft_settings.py tests/test_network_game.py
uv run ruff check src/api/lobby_draft.py
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/setup
npx vitest --run src/domains/setup
npm run e2e
```

## Out of scope

- In-game setup window (T-0594), deferred Keleres / Deepwrought flow, faction data.
