---
id: T-0047
title: A training game to click around in without anybody waiting
status: done
owner: builder
scope: frontend
created: 2026-12-04
---

## Goal

"Training game" in the main menu and in the guide starts a small game against bots with one click: an easy faction, the player is the speaker, the live guide
is on and undo is there. Here a new player can move, build and make mistakes for as long as they like, before they sit down with friends.

## Context

- User, 2026-12-04: "it would be good if the player could also move and click around, but when it is not their turn, tough, we have to think of something".
  In a shared game the tutorial can only show things outside the player's turn (T-0044), so practice gets its own table.
- Solo games exist: the "Solo vs bots" wizard (`domains/setup`, `POST /game/new`), `startSoloGame` in `frontend/e2e/fixtures.ts` shows the flow. The first speaker is drawn;
  `/bot/speaker/set` is a host route.
- A running game must never be overwritten without a question (see how the menu handles a new game today).

### Facts collected by `explore` (2026-12-04)

- Path today: `LobbyBrowser.tsx:184-199` -> `StartScreen.tsx:157-165` (`setup.reset`, `applyControlPreset("BOT")`, `POST /lobby/open` with `reset: true, listed: false`) ->
  wizard -> `POST /game/new` (`api/useNewGame.ts:169-193`, mapping `useSetupStore.ts:679-716`) -> `POST /lobby/seat` (`setupSync.ts:349-352`) -> intro
  (`SetupWizard.tsx:208-235`). Without the lobby calls the host has no seat.
- `/game/new` accepts per player `faction_id`, `color`, `home_position`, `control_type`, `difficulty`, `personality`; also `map_string` and `seed`.
  Sources are global, there is no field for them.
- The speaker is drawn (`core/new_game.py:251-255`). `POST /speaker/set` is `HostOnly` and allowed for a host outside of tests.
- Confirmation: only in `LobbyBrowser.tsx:159-160, 393-415`, and only when other people are in the running game. A running solo game is replaced without a
  question. `POST /game/new` starts a new save file; the old game can be loaded.
- Bot speed: `assets/config/engine_config.json` (1 s per move, 4 s between combat rounds), for the whole server, no setting in the interface.
- `adminFastMode` skips the intro in `SetupWizard.tsx:224-234`. "Seen" tips are global `localStorage` keys (`tutorialStore.ts:8-14`).
- No tests exist for `GameIntro`, `SetupWizard` and `StartScreen`.

Decisions: use the same calls as the wizard, in the same order, then `POST /speaker/set`. Ask before replacing ANY running game, also a solo one,
and say that it stays in the saves. Bot speed stays as it is.

## Steps

1. The button with one sentence of explanation; it uses the existing creation of a solo game with fixed choices (three players, bots, a faction with a simple start) and
   skips the wizard and the long intro.
2. The live guide starts by itself with the setup window, everything "seen" counts again for this game only.
3. Bots play at a speed at which a beginner can follow; use the existing setting if there is one, else leave it and say so in the report.
4. If a game is running: the same confirmation as for any new game; saves are not touched.
5. Tests for the choices sent and the confirmation; one E2E scenario that starts the training game and picks a Strategy Card with the guide.

## Done when

- From the main menu to the first guided decision in at most two clicks.
- The E2E scenario passes; the normal solo and lobby paths are unchanged.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/pages src/domains/setup src/domains/tutorial
npx vitest --run src/pages src/domains/setup src/domains/tutorial
npm run e2e
```

## Out of scope

- Scripted opponents, a fixed story, new backend routes, `docs/`. If the existing API is not enough: report it, do not work around it.

## Result

### Changed files

New (`frontend/src/domains/setup/`):
- `trainingGame.ts` - fixed choices for the training table (reset, three seats, human first on `sol`, bots on the other seats with random factions), the same lobby calls as the wizard in the same order (`/lobby/open` -> `/lobby/draft` -> `/game/new` -> `/lobby/seat`), then `POST /speaker/set` (`p1`); `hasRunningGame()` reads the current save; enters `/game` with a full reload.
- `trainingGameStore.ts` - one request shared by the menu and the guide: asks first when any game runs, starts at once otherwise, keeps server errors in the question.
- `TrainingGamePrompt.tsx` + `.module.css` - the question ("A game is already running... stays in your saves"), Keep / Start buttons, error line.
- Tests: `trainingGame.test.ts` (three players, first HUMAN on `sol`, two BOT slots with random factions, no fixed difficulty, home positions, call order, speaker, live-guide reset, server error), `trainingGameStore.test.ts` (ask for a solo game too, start without one, confirm/cancel, error, no double request), `TrainingGamePrompt.test.tsx` (text, buttons, error).

Changed:
- `frontend/src/pages/MainMenu.tsx` + `MainMenu.test.tsx` - "Training game" entry for the host with the one-sentence caption; guest menus get neither.
- `frontend/src/pages/StartScreen.tsx` - the menu entry calls the shared request.
- `frontend/src/domains/tutorial/tutorialStore.ts` + `.test.ts` - `beginTrainingGame()` turns tips on and counts every live guide as unseen again (same `tutorial:tips-seen` / `tutorial:tips-off` keys the old tips use).
- `frontend/src/domains/tutorial/HowToPlayModal.tsx` + `.module.css` + `.test.tsx` - a "Training game" call to action in the default "Goal of the game" chapter (host only), and one mount of `TrainingGamePrompt` so the menu and the guide use the same question.
- `frontend/e2e/training-game.e2e.ts` - new scenario: starts a solo game (so a game runs), back to the menu, menu and question pictures at 1366 x 768, confirms, finishes the in-game setup window, sees the live "Pick a Strategy Card" guide and picks the first card.
- `frontend/test-results/T-0047/menu-1366.png`, `confirmation-1366.png`.
- `docs/tickets/T-0047-training-game.md` - this result.

### QA (run in this session, `frontend/`)

- `npx tsc --noEmit -p tsconfig.app.json` - "TypeScript: No errors found", exit 0.
- `npx eslint src/pages src/domains/setup src/domains/tutorial/tutorialStore.ts src/domains/tutorial/HowToPlayModal.tsx src/domains/tutorial/HowToPlayModal.test.tsx src/domains/tutorial/tutorialStore.test.ts e2e/training-game.e2e.ts` - no issues, exit 0.
- `npx vitest --run src/pages src/domains/setup src/domains/tutorial` - 22 files, 234 tests passed, exit 0.
- `npx tsc` + `npx vite build --outDir test-results/T-0047/dist` - built in 3m 19s, exit 0 (only the usual chunk-size warnings); the `dist` folder was removed afterwards, the two pictures stay.
- `npx playwright test e2e/training-game.e2e.ts --output <temp outside frontend/test-results>` - 1 passed (1.2m), exit 0. Own servers :8100 / :5273; no `:8000` / `:5173`, no `saves/`.
- `uv run pytest -q tests/test_tickets.py` - 3 passed (ticket format).

### Skipped

- The full `npm run e2e` (as instructed). The normal solo and lobby paths were not touched: `e2e/solo-game.e2e.ts` and `e2e/network-game.e2e.ts` stay as they were and are the tests that prove them; the new scenario only adds a running game through the existing `startSoloGame` helper.
- Backend QA - frontend-only change.

### Open questions / notes

- "For this game only" (step 2) is implemented as a reset of the seen live guides, written to the same `localStorage` keys as "Restart tour"; the game id of the local table is always `local`, so a later normal game also sees those guides again. Isolating the reset would need a per-game seen key and a place to end the training mode.
- Bot speed: there is no interface setting (`assets/config/engine_config.json` is the only source: 1 s per move, 4 s between combat rounds). It was left unchanged, as decided.
- In the E2E at 1366 a Strategy Card needs two presses: the first closes the card's hover details, the second picks it. That is the existing card tooltip, not this ticket.
- Starting from the guide while a game is on screen reloads `/game` (fresh state); the main menu path goes through the same reload and shows the in-game setup window before the first Strategy Card pick.
- The screen tour is not reset by the training start; only the live guides. With a fresh browser the tour offer still comes once its own gate allows it.

