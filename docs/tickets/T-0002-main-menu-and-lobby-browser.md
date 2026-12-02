---
id: T-0002
title: Main menu for everyone and the Play screen with a lobby browser
status: done
owner: orchestrator
scope: frontend
created: 2026-12-02
---

## Goal

Whoever opens the game - their own copy or a friend's link - lands in the main menu. "Play"
opens one screen: your name, "Create lobby", "Solo vs bots", a live list of lobbies in the
network and "Join by address". Joining from the list puts the player straight into that lobby;
leaving brings them back to their own game.

## Context

- Rules: `docs/rules/R44.md` §44.5b, §44.5a.
- API contract: `docs/tickets/T-0001-lobby-discovery-api.md`.
- Files to read: `frontend/src/pages/StartScreen.tsx`, `MainMenu.tsx`,
  `frontend/src/domains/network/{LobbyScreens.tsx,useLobby.ts,setupSync.ts}`,
  `frontend/src/api/actorIdentity.ts`, `frontend/e2e/{fixtures,network-game.e2e}.ts`.

## Steps

1. `frontend/src/domains/network/playerName.ts` - name remembered in localStorage.
2. `frontend/src/domains/network/lobbyNavigation.ts` - join URL, `?join/name/home` parsing,
   loopback-only `home`, address normalisation for "Join by address".
3. `frontend/src/domains/network/useLobby.ts` - `useLobbies`, `open` options, `leave`.
4. `frontend/src/domains/network/LobbyBrowser.tsx` + `.module.css` - the Play screen.
5. `frontend/src/pages/{StartScreen,MainMenu}.tsx` - third view, menu for guests,
   "Return to lobby/game", return to the browser when the lobby disappears.
6. `frontend/src/domains/network/LobbyScreens.tsx` - drop `JoinScreen`.
7. `frontend/src/domains/network/lobbyNavigation.test.ts`, `LobbyBrowser.test.tsx`,
   `frontend/src/pages/MainMenu.test.tsx`; update `frontend/e2e/*.ts`.

## Done when

- A guest sees the main menu first, without Continue / Load game, and no join form.
- The list shows open, full and running lobbies; only open ones can be joined.
- `home` outside loopback is ignored.
- Closing or leaving a lobby returns to the Play screen with a short reason.
- The view change reuses the existing warp transition and respects reduced motion.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/network src/pages e2e
npx vitest --run src/domains/network src/pages src/domains/setup
npm run build
npm run e2e
```

## Out of scope

- The lobby room itself (T-0003), `src/**` backend, accounts and game history.

## Result

- Changed as listed in Steps, plus `frontend/src/api/actorIdentity.ts` (`clearSeatToken`),
  `SetupWizard.tsx` (`live`: the wizard follows the lobby only while it is on screen) and
  `packaging/JAK_GRAC.txt`.
- Review fixes: starting a new lobby over a running game with friends asks first; entering the game
  from the menu refreshes the cached identity (a guest could look like a spectator for a minute).
- QA: `tsc`, `eslint`, vitest for the touched folders and `npm run build` green. E2E: both network
  scenarios pass; the remaining failures are T-0004, T-0005 and the intermittent shortcuts scenario
  (see `docs/PROGRESS.md`).
- Known limit: a guest who came through a plain link has no "Back to my game" (no remembered home).
