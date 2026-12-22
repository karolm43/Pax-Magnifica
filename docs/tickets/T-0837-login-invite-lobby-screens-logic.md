---
id: T-0837
title: Login, invite registration and lobby screens - working logic on design-system primitives
status: open
owner: builder
scope: frontend
created: 2026-12-21
---

## Goal

A friend opening the public address sees a login screen; an invite link opens a registration screen (nick +
password); after login the player lands in the lobby with the table list (create public / private, join, resume,
invite to a private table), players online and the lobby chat. Choosing a table opens the existing in-table lobby
and then the game. Everything works; the final look comes in T-0838.

## Context

- Plan: `docs/plans/online-beta.md` (Solution rows After login / Tables). Depends on T-0836 (hooks) and T-0831
  (`/network/me` reports public mode).
- Routing: `frontend/src/main.tsx:110+` (`createBrowserRouter`). New routes: `/login`, `/invite/:token`, `/lobby`.
  In public mode a visitor without a session is sent to `/login` from any game route; local mode (no public flag)
  keeps today's `/` main menu with no login.
- Existing pieces to reuse, not rebuild: `MainMenu.tsx` `ProfileChip` (`frontend/src/pages/MainMenu.tsx:103-120`,
  today "Guest" + a dead "Sign in") - wire it to the account; the in-table lobby
  `frontend/src/domains/setup/room/LobbyRoom.tsx` and `frontend/src/domains/network/LobbyScreens.tsx` stay the
  per-table room; `LobbyRow.tsx` / `LobbyBrowser.tsx` patterns for the table list; `ChatPanel`
  (`frontend/src/domains/chat/ChatPanel.tsx`) message rendering for the lobby chat if it fits.
- Design system only: `frontend/src/ds/` primitives, `frontend/src/ds/STYLE.md`, 12 px font floor; no new CSS
  beyond plain layout - the designer owns the look (T-0838).
- Unavoidable lists (tables, players, invitees) are large clickable chips/rows (AGENTS.md frontend conventions).
- Errors from the API (wrong password, used invite, nick taken, throttled) show as readable inline messages.
- `/network/me` (from T-0832): `authenticated` means "has a game token" (host, seat, lobby member, spectator); the login
  state is the separate `account` / `admin` fields. An account without a seat must not open `/ws` or count as joined.
- Tests query by ARIA roles (`getByRole`).

## Steps

1. `+frontend/src/pages/LoginPage.tsx`, `+frontend/src/pages/InvitePage.tsx`, `+frontend/src/pages/LobbyPage.tsx`
   (+ components under `+frontend/src/domains/account/`) - forms and lobby sections wired to the T-0836 hooks.
2. `frontend/src/main.tsx` - routes + public-mode redirect to `/login`.
3. `frontend/src/pages/MainMenu.tsx` - `ProfileChip` shows the account nick and logout; "Sign in" goes to `/login`
   in public mode.
4. `+frontend/src/pages/LoginPage.test.tsx`, `+frontend/src/pages/InvitePage.test.tsx`,
   `+frontend/src/pages/LobbyPage.test.tsx` - login success / error, invite registration (used / expired invite
   message), lobby: create public and private table, join, resume a table in progress, chat send, online list.

## Done when

- Observable behaviour: invite -> register -> lobby -> create table -> in-table lobby works in the browser with
  plain styling.
- Test: the three page tests pass.
- Guard: `MainMenu` tests and `frontend/src/pages/public/routes.test.tsx` stay green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/pages src/domains/account src/*.tsx
npx vitest --run src/pages src/domains/account
```

## Out of scope

- Visual design, motion, layout polish (T-0838).
- Admin screens (T-0839); history panel (T-0841).
