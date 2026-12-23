---
id: T-0839
title: Admin screens - create / copy / revoke invite links, block, unblock, delete, reset password, close tables
status: done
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

## Result

Takeover of an unverified draft (7 of its 15 panel tests failed). `AdminPanel.tsx` and its tests were rewritten.

### Changed files

- `+frontend/src/domains/account/AdminPanel.tsx`, `+frontend/src/domains/account/AdminPanel.test.tsx` (18 tests)
- `frontend/src/pages/LobbyPage.tsx`, `frontend/src/pages/LobbyPage.test.tsx` (4 new tests)

### Changed against the draft

- The new password stayed in the TanStack mutation cache after `reset()`; its entry is now removed once the request settles.
- The password is shown once after a successful reset, until the next action. The field is plain text: the admin
  must pass it on, and a password field makes the browser offer to save it. A refused password stays in the field.
- Refusals and "copied" use the existing toast (`setNotice` + `PhaseNoticePanel`). The confirm dialog closes
  before the request, so a refusal is not hidden behind it.
- A 401/403 on an action, or resetting your own password, re-checks the session at once (then `/login`).
- The second click of a double click is dropped even if the first was already answered (Block must not become Unblock).
- On localhost every address from `inviteOrigins` gets its own link; the draft took the first one.
- Revoking an invite removes its link from the screen. An unused invite past its expiry reads "expired" (the backend keeps "open").
- The panel opens from an "Admin" button in the lobby and sends no admin requests until then.

### Backend behaviour shown as is

- Blocking or deleting your own account: 422 "You cannot do that to your own account." There is no separate
  last-admin rule; the acting admin always remains because of this one. Resetting your own password is allowed.

### QA

- `npx tsc --noEmit -p tsconfig.app.json`: no errors
- `npx eslint src/domains/account src/pages`: no issues
- `npx vitest --run src/domains/account src/pages`: 27 files, 420 passed
- `uv run pytest -q tests/test_tickets.py`: 6 passed

### Anti-vacuity

Each behaviour was removed with the edit tool, the test failed, and the file was put back from a copy (no git); then the green run above.

| Removed | Failing test | Assertion |
|---|---|---|
| "copied" toast | creates an invite and copies its link | text "Invite link copied." not found |
| lobby addresses | on localhost offers a link for every address | length 2, got 1 |
| `select()` | clipboard missing / refused (2) | selection [38, 38], not [0, 38] |
| clearing the link on revoke | revokes an invite | link input not null |
| "expired" status | past its expiry as expired | text not found |
| block/unblock without a dialog | blocks and unblocks without asking | dialog not null |
| delete dialog | delete asks first | dialog not found |
| error toast | own block, own delete, 403, refused password | refusal text not found |
| closing the dialog first | own delete, no dialog over it | dialog not null |
| mutation cache removal | new password kept nowhere else | dump contains the password |
| clearing the shown password | same test | password alert not null |
| keeping a refused password | refused password stays in the field | value not "shorty" |
| running-table dialog | closing a running table asks first | dialog not found |
| waiting table without a dialog | closes a waiting table at once | dialog not null |
| list error alert | 403 on a list and on an action | "Invites refused." not found |
| in-flight guard | two clicks before the answer | length 1, got 2 |
| second-click filter | second click of a double click | two requests, not one |
| (added a write on mount) | StrictMode double mount | writes not empty |
| `account.admin` on the button | non-admin sees no admin entry | button not null |
| admin section | an admin opens the admin tools | region not found |
| session re-check on 401 | expired session leads to /login | "Login home" not found |
| session re-check on own reset | admin who resets their own password | "Login home" not found |

### Skipped checks

- No browser, Playwright or server run (as instructed): the look and the toast position are not checked by eye.
- Backend QA: no backend change.

### Open notes

- An admin who opens the lobby on `localhost` gets LAN/ZeroTier links from `inviteOrigins`. For friends on the
  internet the invite has to be made from the public address, as `docs/ONLINE_HOSTING.md` already says. This also
  holds in public mode: an admin account is host there, so `/lobby` returns the addresses.
- The list hooks use the default query retries, so a refused list shows "Loading" for a few seconds before its error.

### Orchestrator reading (written before the Muse reviews were opened)

QA repeated: tsc 0, eslint 0, vitest `src/domains/account src/pages` 27 files / 420 tests, `test_tickets.py` 6 passed. The whole of `AdminPanel.tsx` read.

1. Should fix: an admin who opens the lobby on `localhost` in public mode (the usual case on the hosting PC) gets LAN links, or a
   `localhost` link when there is no address, without any warning. A friend on the internet cannot open them. The panel should say so.
2. Nice: the header comment says the raw invite token lives only in component state, but the `useCreateInvite` result stays in the
   mutation cache for minutes. Clear it like the password, or correct the comment.
3. Nice: the header comment says a 401/403 re-checks the session; that is true for actions only, a refused list just shows its error.
4. Nit: buttons are disabled while a request runs, so a keyboard user loses focus after each action.
5. Nit: "Close" stays active for a table that is already closing.

### Reviews of Attempt 1 (both Muse Ember): CHANGES_REQUESTED

Muse as a reviewer: good. It found points 2 and 3 of the list above on its own, plus real ones the orchestrator had not listed: the
link shown before (or without) the lobby answer, buttons released before the list refresh, "Close" decided from a stale state, no way
to retry a failed list. No false alarm. Missed: LAN links are useless to a friend on the internet (point 1).

Rework, round 1:

1. Invite link: nothing to copy until the lobby answered; a failed lobby is said aloud and recovers. On a loopback page say that these
   links work only in the home network / ZeroTier and that friends on the internet need one made at the public address.
2. Admin hooks wait for the list refresh, so a row that is gone cannot be pressed again.
3. A failed invites / accounts list offers "Try again".
4. Closing any table asks first; the text depends on the state known at that moment.
5. The raw invite token leaves the mutation cache; the header comment matches the code.
6. Tests: value of the second origin; no Revoke on an expired or used invite; lobby pending and failed.

### Attempt 2

Rework, round 1, points 1-6. Changed files: `AdminPanel.tsx`, `AdminPanel.test.tsx` (27 tests), the admin hooks in
`accountApi.ts`, `accountApi.test.ts` (4 new tests). The lobby page is unchanged.

1. On a loopback page a created link shows only once the lobby gave an address. Pending: a status line; failed or no
   address: an alert, the token is kept and the lobby is asked again every 3 s until an address is known, then no more.
   The home network / ZeroTier sentence is always there. On any other page the page origin is used and the lobby is never
   asked. `inviteOrigin.ts` is unchanged; its own rule decides what loopback is.
2. Create, revoke, block, unblock and delete end after the list refresh. `invalidateQueries` never rejects, so a failed
   refresh shows on the list and the action still succeeds. Password reset refreshes nothing: no list shows it, and
   waiting for a list that your own reset has just locked you out of would delay `/login`.
3. A failed list offers "Try again" (all three lists share the component).
4. Closing any table asks first; the text depends on the state at that moment. Replaces "waiting tables close at once".
5. `gcTime: 0` on create invite and reset password plus `reset()` in the panel: token and password leave the mutation
   cache once the request has ended. The header comment now matches, also on the session re-check (actions only).
6. Tests: value of both origins, lobby pending / failed / empty / recovering, no Revoke on an expired or used invite.

QA:

- `npx tsc --noEmit -p tsconfig.app.json`: no errors; `npx eslint src/domains/account src/pages`: no issues
- `npx vitest --run src/domains/account src/pages`: 27 files, 433 passed
- `uv run pytest -q tests/test_tickets.py`: 6 passed
- Skipped: browser, Playwright, servers (as instructed); backend QA (no backend change).

Anti-vacuity (reverted and put back with the edit tool; file hashes equal before and after):

| Removed | Failing test | Assertion |
|---|---|---|
| second origin | on localhost offers a link for every address | 1 link, not 2 |
| waiting for an address | nothing to copy before the lobby answers; lobby fails; lobby knows no address | status / alert text not found |
| repeated lobby request | lobby fails / knows no address (2) | link not found after recovery |
| stop once an address is known | same two tests | 6 lobby requests, not 3 |
| no lobby request before a link (added one) | nothing to copy before; public address | 1 lobby request, not 0 |
| loopback check | at a public address | home network sentence present |
| waiting for the refresh | 4 hook tests; buttons stay off until the list is refreshed | ended already true; button enabled |
| never rejecting (`throwOnError`) | 4 hook tests; failed refresh is the list's error | promise rejected; "Account Bob deleted." not found |
| "Try again" action | a failed list can be tried again (2) | row not found |
| dialog for a waiting table | closing a waiting table asks first | dialog not found |
| `reset()` after create | the raw token leaves the mutation cache | dump contains the token |
| `reset()` after password reset | new password kept nowhere else; refused password | dump contains the password |
| Revoke only when open | expired or used invite; revokes an invite | Revoke button present |

Known limit: with the default query retries, an action whose list refresh fails keeps the buttons off for about 7 s, and a
new invite link waits for the invites refresh.

### Reviews of Attempt 2 (both Muse Ember): APPROVE

Orchestrator QA repeated: tsc 0, eslint 0, vitest `src/domains/account src/pages` 27 files / 433 tests, `test_tickets.py` 6 passed; the new
code read in full, nothing to add. Left as nits: a revoked link stays on screen until the list refresh; closing a table does not wait for
its refresh; a few untested variants of the address search. Not seen in a browser by anyone yet: the look belongs to T-0838.
