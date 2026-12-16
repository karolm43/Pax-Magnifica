---
id: T-0595
title: Lobby no longer asks for starting technologies (the choice moved into the game's setup window)
status: done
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

## Result

Status: **review**. No commit made.

### Changed files

- Backend: `src/api/lobby_draft.py` (removed `"startingTech"` from `GUEST_FIELDS`; random-faction-mode normalization no longer resets/requires the old key, old payloads tolerate it), `tests/test_lobby_draft_settings.py` (old draft with `startingTech` loads, guest patch of `startingTech` is 403).
- Frontend production:
  - `frontend/src/domains/setup/FactionSummary.tsx` — removed `startingTech` prop and `StartingTechChoice`; tech-choosing factions now show read-only named tech chips and "Chooses N of these technologies at the start of the game." Deferred notice unchanged.
  - `frontend/src/domains/setup/preview/FactionPreview.tsx`, `FactionPreviewModal.tsx` — removed the `startingTech` prop.
  - `frontend/src/domains/setup/room/LobbyRoom.tsx` — removed `onStartingTech` / `stayOpenForStartingTech` wiring.
  - `frontend/src/domains/setup/room/useLobbyRoom.ts` — removed `startingTech` from guest fields/sync and bot-offer reset.
  - `frontend/src/domains/setup/useSetupStore.ts` — dropped `startingTech` from `SetupSlot` and all slot helpers; removed `validateStartingTech`; `toNewGameRequest` omits `starting_tech` (the backend new-game schema still accepts it for tests/lab/bots).
  - `frontend/src/domains/setup/room/FactionBoard.tsx` — needed immediate-neighbour edit (outside the ticket's listed files): removed the chooser props, keep-open-for-tech behaviour and `startingTech` prop passed to the modal; it is the sole consumer that would not compile otherwise.
- Frontend tests: `FactionSummary.test.tsx`, `preview/FactionPreview.test.tsx` (also fixed the pre-existing stale Hacan lore expectation to "Soon the Hacan became masters of trade"), `preview/FactionPreviewModal.test.tsx`, `room/LobbyRoom.test.tsx` (Winnu read-only/no chooser/Start enabled, Argent no blocker, Keleres deferred, Milty assertions), `room/useLobbyRoom.test.ts`, `room/SeatBoard.test.tsx`, `useSetupStore.test.ts`.

### Notes

- **Server restart needed**: `src/api/lobby_draft.py` changed (guest allowed fields / random-mode normalization).
- `frontend/src/domains/network/setupSync.ts:86` still lists `"startingTech"` in its client `GUEST_FIELDS` mirror; it is outside this ticket's allowed file list and now dead (slot type no longer has the field). Flagged for the orchestrator.
- `frontend/src/domains/setup/setupSteps.ts` still has the legacy `startingTechAmount` / "Faction & starting technologies" step label; untouched (outside scope, not a lobby input).
- No e2e selectors clicked the starting-tech chooser (`rg -n "starting" frontend/e2e` showed none).

### QA results

- `uv run pytest -q tests/test_lobby_draft_settings.py tests/test_api.py tests/test_network_game.py` → **169 passed**.
- `uv run ruff check src/api/lobby_draft.py tests/test_lobby_draft_settings.py` → **No issues**.
- `uv run mypy src/api/lobby_draft.py tests/test_lobby_draft_settings.py` → **No issues**.
- `cd frontend && npx tsc --noEmit -p tsconfig.app.json` → **No errors**.
- `cd frontend && npx eslint <changed files>` → **No issues**.
- `cd frontend && npx vitest --run src/domains/setup` → **279 passed**.
- `cd frontend && npm run e2e` → **7 passed, 8 failed (15.0m)**. Failures are unrelated to this ticket and point at parallel work in HEAD/working tree: briefing modal/footer intercepting clicks (`_modalFooter_135d2_373`, `briefing-section-sol-watch_out` in `board-rotation`, `tools` overlays) and the Game setup window missing the `Secret objective` region/`Skip setup (random)` in `solo-game`/`network-game`. None mention starting technologies; lobby pick tests reached `Start game` and the setup window before failing. e2e is therefore **not green** in this tree.

### Anti-vacuity

Temporarily reverted the production hunks by editing only my own files, ran the new tests (captured failures), then restored and re-ran green:

- `test_old_draft_with_starting_tech_loads_and_guest_cannot_patch_it` — restoring `"startingTech"` to `GUEST_FIELDS` made the guest patch return `200`, failing `tests/test_lobby_draft_settings.py` assertion `assert refused.status_code == 403`; restored → `53 passed` in that file.
- `FactionSummary starting technologies (T-0595) > shows a tech-choosing faction's options read-only...` — old text branch failed `FactionSummary.test.tsx` on missing `/chooses 1 of these technologies at the start of the game/i`.
- `FactionPreviewModal ... > shows a tech-choosing faction's options read-only in the modal (T-0595)` — same missing read-only text.
- `useSetupStore.test.ts`: resolve-random test failed `.not.toHaveProperty("startingTech")`; `validateSetup no longer blocks...` failed `expected 'Player 1: choose exactly 1 starting technologies.' to be null`; `toNewGameRequest no longer sends starting_tech` failed `.not.toHaveProperty("starting_tech")` with the legacy slot.
- `useLobbyRoom.test.ts`: `a tech-choosing faction never blocks the start (T-0595)` failed `expected [ Array(1) ] to deeply equal []`; `guest seat edits ignore a legacy startingTech field (T-0595)` failed `expected true to be false`.
- `LobbyRoom.test.tsx`: Winnu/Argent tests failed on the missing read-only text; Keleres test failed because status contained `starting technologies`; restored → `npx vitest --run src/domains/setup` **279 passed**.

Reviewer APPROVE. Orchestrator: vitest src/domains/setup 283/283 green after T-0614 commit; e2e 15/15 after 52a7d3de. Follow-ups: dead startingTech in setupSync.ts:86 GUEST_FIELDS, routers/network.py:521 bot deal, setupSteps.ts startingTechAmount + label.
