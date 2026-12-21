---
id: T-0836
title: Frontend plumbing - account session, table id on every request and the WebSocket, API hooks
status: open
owner: builder
scope: frontend
created: 2026-12-21
---

## Goal

The browser keeps the player logged in, sends every game request and the live connection to the table the player
is at, and gives the screens simple hooks for login, register, lobby and tables. Local play without login (exe,
`start.cmd`) keeps working with no table id.

## Context

- Plan: `docs/plans/online-beta.md`. Depends on T-0832 and T-0835 (API shapes - read their routers and tests).
- One fetch wrapper covers all HTTP: `installActorIdentity()` wraps `window.fetch`
  (`frontend/src/api/actorIdentity.ts:150-167`) via `withActorHeader` (`:114-123`). Add `X-Table-Id` there for
  `/bot` URLs when a table is selected.
- One WebSocket URL builder: `backendSocketUrl()` (`actorIdentity.ts:185-189`), used by
  `frontend/src/domains/network/useBackendPush.ts:86` - append `?table=`.
- Seat tokens live in `sessionStorage` (`actorIdentity.ts:40-76`); with several tables a token is stored per table
  id. The account session is an httpOnly cookie (never readable from JS); requests must send cookies (same origin).
- The current table id comes from the URL (`/game?table=<id>` or a route param - pick one, document it in the
  module) so a refresh lands back at the same table.
- Reuse the query layer the app already uses (`frontend/src/api/boardQueries.ts`, `fetchJson.ts`); no new
  dependency.

## Steps

1. `frontend/src/api/actorIdentity.ts` - current table id, per-table seat token storage, `X-Table-Id` header, WS
   `?table=`.
2. `+frontend/src/domains/account/accountApi.ts` - hooks: `useAccountMe`, `useLogin`, `useRegister`, `useLogout`,
   admin `useInvites` / `useAccounts` + actions.
3. `+frontend/src/domains/account/tablesApi.ts` - `useTables`, `useCreateTable`, `useJoinTable`, `useLeaveTable`,
   `useInviteToTable`, `useLobbyChat`, `useOnlineAccounts`.
4. `frontend/src/api/actorIdentity.test.ts`, `+frontend/src/domains/account/accountApi.test.ts`,
   `+frontend/src/domains/account/tablesApi.test.ts` - header present only with a table, WS URL carries the table,
   tokens kept per table, no table = old behaviour.

## Done when

- Observable behaviour: none visible yet; the hooks and transport are ready for T-0837.
- Test: the three test files pass.
- Guard: existing `useBackendPush.test.ts`, `useNetworkMe.test.ts` stay green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/api src/domains/account
npx vitest --run src/api src/domains/account src/domains/network
```

## Out of scope

- Any page or visual (T-0837, T-0838).
