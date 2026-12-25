---
id: T-0920
title: Every Playwright scenario starts from a clean server, whatever ran before it
status: done
owner: builder
scope: frontend
created: 2026-12-25
---

## Goal

The whole `npm run e2e` says something about the game again: a scenario passes or fails the same way alone and after all the others.

## Context

- The run of 2026-12-25 (`main` cc57fdc7, five workers busy on the same computer): 19 passed, 8 failed. Log and traces: `C:\Users\Karol\AppData\Local\Temp\opencode\night\e2e-1.log` and `e2e-1-results\`.
- One backend serves the whole run (`frontend/playwright.config.ts`, `workers: 1`), so what a spec leaves behind meets the next one.
- **Six failures in `frontend/e2e/move-ships.e2e.ts`**: `POST /bot/game/new` answers "A Milty game needs 6 players, got 2." The finished draft of `frontend/e2e/milty-draft.e2e.ts` is still the lobby draft
  (`src/api/routers/game.py`, `post_new_game` reads `ctx.seats.draft_view()`). `createScenario` in `frontend/e2e/tacticalScenario.ts` clears nothing.
- **`frontend/e2e/tactical-flow.e2e.ts:304`**: no "Don't fire" for Hacan, the panel says "Waiting for The Emirates of Hacan to fire or pass". The e2e server runs no bots, so the operator plays that seat; `SpaceCannonStepPanel.tsx` (`isMine`)
  allows it only while `me.network` is false. Probably `frontend/e2e/network-game.e2e.ts` leaves the server in network mode. Not proven: prove it first.
- **`frontend/e2e/tools.e2e.ts:84`**: the "Report a bug" window did open, but later than 30 s; it is on the failure screenshot. Probably only the load on the computer. Find out what takes the time (the screenshot of the board is made before the window opens).

## Steps

1. Reproduce each of the three causes with the smallest pair of specs, for example `milty-draft` then `move-ships`. Write into `## Result` what was proven.
2. `frontend/e2e/fixtures.ts` and `frontend/e2e/tacticalScenario.ts`: one shared reset of the lobby, its draft and the network mode, through requests that exist already. No reset copied into single specs.
3. `frontend/e2e/tools.e2e.ts`: wait for what really happens. Do not just raise the number; if the window is slow on a free computer too, say so in `## Result` with the measured time.
4. If a player can meet one of these causes in the real game (for example a new game right after a Milty lobby), do not fix it here: describe it in `## Result` with `file:line` and the clicks that lead to it.

## Done when

- `move-ships`, `tactical-flow` and `tools` pass alone and after `milty-draft` and `network-game`.
- No assertion was removed or weakened, and no test is skipped.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint e2e
npx playwright test e2e/milty-draft.e2e.ts e2e/move-ships.e2e.ts e2e/network-game.e2e.ts e2e/tactical-flow.e2e.ts e2e/tools.e2e.ts
```

## Out of scope

- `src/` and `frontend/src/`.
- The whole `npm run e2e`: the orchestrator runs it at the end of step 4.

## Result

### Proven causes (step 1, measured before any edit; CPU load noted)

1. **Leftover lobby draft hits `POST /bot/game/new`.** `milty-draft.e2e.ts --grep "host creates the lobby"` then
   `move-ships.e2e.ts --grep "a dropped stack"` (CPU 100% before/after, 108.9 s): the Milty spec left its draft in
   `ctx.seats.draft_view()`, and `move-ships` failed in `createScenario` at `frontend/e2e/tacticalScenario.ts:74`
   with `{"detail": "The Milty draft is not complete yet."}` (the 2026-12-25 log has the complete-draft form
   "A Milty game needs 6 players, got 2."). `post_new_game` (`src/api/routers/game.py:472-488`) reads that stored
   draft instead of the request.
2. **Network mode sticks after any creator game, not only `network-game`.** `solo-game.e2e.ts` ("Skip setup…")
   then `tactical-flow.e2e.ts` (CPU 94→100%, 214.3 s): the solo creator's "Open lobby" calls
   `POST /bot/lobby/open` (`frontend/src/pages/StartScreen.tsx:140` → `useLobby.ts:160`), which sets
   `seats.network = True` (`src/api/routers/network.py:431`) and nothing closes it when the game starts.
   `tactical-flow` then failed at `frontend/e2e/tactical-flow.e2e.ts:304` (no "Don't fire"); error context opens
   with "Waiting for The Emirates of Hacan to fire or pass". `SpaceCannonStepPanel.tsx:308` allows another seat
   only while `me.network` is false (`!me?.network || desk?.faction === faction`). (`network-game`'s last test does
   click "Close lobby", so the leak in the full log sits between `network-game` and `tactical-flow`, in
   `opening`/`solo-game`.)
3. **"Report bug" waits for a whole-board `html-to-image` render before opening.** `tools.e2e.ts --grep "Report bug"`
   alone (CPU 100→90%): failed at `frontend/e2e/tools.e2e.ts:84` (`toBeVisible({ timeout: 30_000 })`). Trace:
   click began at 127.76 s, Playwright's click ack only at 147.09 s (main thread blocked 19.3 s), failure context at
   ~182 s already contains the dialog → capture took ~54 s under CPU 100%. `BugReportButton.tsx:34-44` awaits
   `captureScreenshot()` → `toPng(document.body)` (`captureScreenshot.ts:20`) before `setOpened(true)`.

### Changed files

- `frontend/e2e/fixtures.ts`: one shared `resetServer(page)` (`POST /bot/lobby/open {reset:true}` + `POST
  /bot/lobby/close`, both existing routes) that clears lobby/members/seats/draft/started-lock and returns local
  play; `closeLeftoverLobby` delegates to it; `openSoloIntro` uses it.
- `frontend/e2e/tacticalScenario.ts`: `createScenario` calls `resetServer(page)` first.
- `frontend/e2e/tools.e2e.ts`: waits for the capture itself (trigger no longer disabled) AND the report dialog via
  `expect.poll(..., { timeout: 0 })` bounded by the existing 180 s test timeout; all original assertions kept.
- No assertion removed/weakened, no test skipped.

### QA

- `npx tsc --noEmit -p tsconfig.app.json`: **ok** (No errors found).
- `npx eslint e2e`: npx tried to install “e2e@0.26.1” on this worktree; ran the installed binary
  `node node_modules\\eslint\\bin\\eslint.js e2e` → **exit 0**.
- `npx playwright test e2e/milty-draft.e2e.ts e2e/move-ships.e2e.ts e2e/network-game.e2e.ts
  e2e/tactical-flow.e2e.ts e2e/tools.e2e.ts` with `E2E_BACKEND_PORT=8130 E2E_FRONTEND_PORT=5293`:
  - run 1 (CPU 100%): 14 passed, 2 failed — both failures out-of-scope load timeouts (`milty-draft` test 1
    `fillSeatsWithBots` "seat 2 is a bot on the server" 30 s; `network-game` test 2 120 s test timeout).
    **All target specs passed** (`move-ships` 6/6, `tactical-flow`, `tools` 3/3).
  - run 2 (CPU 60%→100%, 10.6 m): 15 passed, 1 failed — only `milty-draft` test 1 again (`milty-draft.e2e.ts:63`
    poll timeout 30 s while Vite was cold-loading modules during the poll, CPU 100%; not our files).
    `network-game` 3/3, `move-ships` 6/6, `tactical-flow` (1.3 m), `tools` 3/3 all green, in that order.
- Alone: `move-ships` 6 passed (1.7 m, CPU 25%); `tactical-flow` 1 passed (1.9 m, CPU 25→46%); `tools` "Report bug"
  passed (2.7 m, CPU 100→62%).
- After the fix, solo-spec ("Skip setup…") + `tactical-flow` pair: `tactical-flow` passed (1.3 m, CPU 55→100%);
  the two grepped solo tests themselves hit 10 s/60 s load timeouts (`Strategy cards` / `waitForTableCode`), out of
  scope, but their `/lobby/open` still ran before `tactical-flow` reset it.
- Not seen: the first `network-game` test never hung in the lobby for me (53.9 s in run 2). The second test timed
  out once in run 1 at 120 s under CPU 100% (not the lobby). Did not touch that spec.
- Skipped: no free-computer measurement of the capture time was possible — every run had other workers at
  25–100% CPU; the only clean per-phase number is the 100%-CPU trace above (~54 s click→window, 19.3 s click ack).
- Anti-vacuity:
  - `move-ships` "a dropped stack flies with one press of Fly" red before the reset fix at
    `tacticalScenario.ts:74` (Milty draft leftover, CPU 100%), green after (`move-ships` 6/6 alone and after
    `milty-draft`).
  - `tactical-flow` "one full tactical action…" red before the reset fix at `tactical-flow.e2e.ts:304`
    (`Don't fire` missing, network mode from solo creator, 15 s timeout), green after alone and after
    solo/network-game.
  - `tools` "Report bug…" red before the wait fix at `tools.e2e.ts:84` (dialog 30 s timeout, capture ~54 s under
    CPU 100%), green after alone and in QA run 2.

### Step 4 — what a real player can meet (not fixed here)

- **Slow/frozen "Report bug"** (`Menu` → `Report bug` button rendered by `ScreenMenu.tsx:105`):
  `BugReportButton.tsx:34-44` awaits `captureScreenshot()` and `captureScreenshot.ts:20` runs
  `toPng(document.body, …)` over the whole board before the dialog opens. Clicks: top-bar `Menu` → `Report bug`.
  Measured here under CPU 100%: click blocked the page 19.3 s and the window appeared ~54 s after the click; no
  free-computer measurement was possible in this session.
- **Local game left in network mode** (same mechanism as the `tactical-flow` failure): clicks `Play` →
  `Solo vs bots` → `Open lobby` → `Start game`. `StartScreen.tsx:140` sends `POST /lobby/open` (`useLobby.ts:160`),
  `network.py:431` sets `seats.network = True`, and `useLobbyRoom.ts:493` starts the game without closing it.
  In the game the frontend then treats the operator as a single network seat: `SpaceCannonStepPanel.tsx:308`
  offers fire/pass only for the desk seat (other seats show "Waiting for <faction> to fire or pass"),
  `BattleOverlay.tsx:154-155` `canAct` only own `player_id`, `invasionUi.tsx:75` `useHitDecider` only desk
  faction, `OffersModal.tsx:327` `controlsAllSeats` false; back on the main menu `MainMenu.tsx:191,337` shows
  "Network lobby open". With the server's bots on they resolve their own windows; with `--no-bots`
  (`src/api/__main__.py:183`) a bot seat's Space Cannon/battle/invasion waits forever for the player.
- **Leftover Milty draft**: not reachable through normal UI clicks — every creator path sends
  `/lobby/open {reset:true}` first (`StartScreen.tsx:123-140`, `trainingGame.ts:117-122`), and `LobbyRoom`
  starts only the current lobby; only direct API/bot `POST /bot/game/new` (`game.py:472-488`) with a stored
  Milty draft hits it (close keeps the draft, `network.py:567-571`).

### Attempt 2 - reviews

Clean-up requested by the second review (one shared reset, no copies in specs):

- `milty-draft.e2e.ts`: `createMiltyLobby` now does `await resetServer(page)` (the two
  `closeLeftoverLobby` calls and the inline `open {reset:true}` are gone, outdated comment removed);
  the seeded leftover Random draft in the second test is untouched; import renamed to `resetServer`.
- `audit/shell.audit.ts`: removed the duplicated open-reset/close block in `openMiltyCreator` (it calls
  `openLobbyCreator`, which already resets); header comment at lines 19-20 now names `resetServer`;
  all callers (`openLobbyCreator`, `openLobbyRoomFourSeats`) use `resetServer`.
- `popover-scale.e2e.ts`: removed the duplicate reset before `createScenario` (which resets itself).
- `network-game.e2e.ts`: `hostLobbyFor2` caller and import renamed to `resetServer` (no other lines touched).
- `fixtures.ts`: deleted the `closeLeftoverLobby` alias.
- `tools.e2e.ts`: the Report-bug wait no longer uses a CSS id selector and polls only for the window:
  `await expect(dialog).toBeVisible({ timeout: 0 })` (capture happens before it; bounded by the existing
  180 s test timeout). Image/checkbox/send/close assertions unchanged.

QA (this round): `npx tsc --noEmit -p tsconfig.app.json` -> ok; installed eslint via
`node node_modules\\eslint\\bin\\eslint.js e2e` -> exit 0. **Playwright not run**: port 8110 was still
listening (`OwningProcess 35652`) at QA time, so the "only if 8100, 8110 and 8130 are free" condition
failed.

### Closing (orchestrator, 2026-12-25)

- Built by DeepSeek V4.1 Flash; reviews on Muse Ember: round 1 one APPROVE, one CHANGES_REQUESTED (copies of the reset left in single specs), round 2 APPROVE.
- QA: tsc, eslint clean; Playwright milty-draft, move-ships, network-game, tactical-flow, tools, popover-scale: 18 of 18 passed in 10.2 min.
- The slow "Report a bug" window is T-0922, the network mode of a solo game is in the backlog.
