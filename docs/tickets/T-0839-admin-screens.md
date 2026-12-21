---
id: T-0839
title: Admin screens - create / copy / revoke invite links, block, unblock, delete, reset password, close tables
status: open
owner: builder
scope: frontend
created: 2026-12-21
---

## Goal

The admin (the user) manages the beta from the browser: makes an invite link and copies it to send to a friend,
sees who registered, blocks or deletes an account, sets a new password for someone, and closes any table.

## Context

- Plan: `docs/plans/online-beta.md` (Solution rows Accounts / Admin). User decisions 2026-12-21: only the admin
  creates invites; admin can block / delete; password reset is an admin action.
- Depends on T-0837 (lobby page, routes) and T-0836 (admin hooks); API in T-0832 / T-0835.
- Entry: an "Admin" section reachable from the lobby only for `admin` accounts (`useAccountMe`); hidden otherwise
  and the backend refuses non-admins anyway.
- Invite link = public origin + `/invite/<token>`; the existing `frontend/src/domains/network/inviteOrigin.ts`
  decides the origin to show - reuse it. Copy uses the clipboard with a visible "copied" toast.
- Destructive actions (delete account, close a running table) ask for confirmation with the DS dialog.
- Plain DS styling; T-0838 (designer) may restyle later.

## Steps

1. `+frontend/src/domains/account/AdminPanel.tsx` - invites list (create, copy, revoke, expiry shown), accounts list
   (block / unblock / delete / reset password with a one-time password field), tables list (close).
2. `frontend/src/pages/LobbyPage.tsx` - admin entry for admin accounts only.
3. `+frontend/src/domains/account/AdminPanel.test.tsx` - non-admin sees no entry; create + copy invite; revoke;
   block asks no confirm, delete asks; reset password sends the new password once.

## Done when

- Observable behaviour: the admin runs invites and accounts from the lobby without touching the database.
- Test: `AdminPanel.test.tsx` passes.
- Guard: `LobbyPage.test.tsx` stays green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/account src/pages
npx vitest --run src/domains/account src/pages
```

## Out of scope

- Backend changes; visual polish beyond DS defaults.
