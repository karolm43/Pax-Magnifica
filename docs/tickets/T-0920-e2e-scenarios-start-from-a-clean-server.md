---
id: T-0920
title: Every Playwright scenario starts from a clean server, whatever ran before it
status: open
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
