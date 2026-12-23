---
id: T-0836
title: Frontend plumbing - account session, table id on every request and the WebSocket, API hooks
status: done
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

## Decision

Two rework rounds are used (Attempts 2 and 3) and the closing ponytail review still requests changes. QA is green (tsc,
eslint, 188 tests), so the tests miss these:

1. Must fix: `useJoinTable` keeps the account id in a variable of the render. With a real, slow answer the next render's
   `onSuccess` runs, sees `undefined` and throws the join away: the server seats the player, the browser never enters the
   table. Use the mutation context (`onMutate`), treat "account not loaded yet" as unknown, add a slow-join success test.
2. Should fix: account A's session expires, the page reloads, B logs in in the same tab: nothing is cached, so A's
   table token stays and B can enter as A. Remember which account owns the table tokens.
3. Should fix: after a backend restart with an empty hub chat the old chat stays on screen.

User decision 2026-12-23: Opus builds one more round, limited to these three points (`builder` with the model
`claude-agent/opus#high`); the usual reviewers review it. All three are fixed here, nothing moves to a new ticket. The uncommitted work in the
tree is the starting point, do not start over. Each point gets a test that fails without its fix.

User decision 2026-12-23, after Attempt 4: one more small round (Attempt 5, Opus) for the token without a recorded owner.
`JoinResponse` in `src/api/routers/tables.py` returns the `account_id` that joined, and `useJoinTable` records that owner before it
stores the token. This adds `src/api/routers/tables.py` and `tests/test_tables_api.py` to the files of this ticket.

## Result

Changed files:

- `frontend/src/api/actorIdentity.ts` — current table id from the page URL `?table=<id>`
  (documented in the module header; mirrored in sessionStorage, empty `?table=` clears,
  `setCurrentTableId(...)` writes it back into the URL so a refresh lands at the same table);
  `X-Table-Id` header on `/bot` requests (`TABLE_HEADER`, matching `src/api/context.py`);
  `?table=` (URL-encoded via `URLSearchParams`) on `backendSocketUrl()`; per-table seat tokens
  under `custodian.token.<encoded table id>` — no table keeps the exact old `custodian.token`
  behaviour, and a table's token is only sent while that table is current. (Attempt 2 correction:
  no `credentials` override in `withActorHeader` — same-origin requests already send the httpOnly
  account cookie — and no install guard: `installActorIdentity` runs once at module scope in
  `main.tsx`, outside React, so StrictMode never repeats it.)
- `+frontend/src/domains/account/accountApi.ts` — `useAccountMe` (401 → `null`, other statuses throw),
  `useLogin`, `useRegister` (maps `inviteToken` → wire `invite_token`), `useLogout`, admin
  `useInvites`/`useCreateInvite`/`useRevokeInvite`, `useAccounts`/`useBlockAccount`/`useUnblockAccount`/
  `useResetPassword`/`useDeleteAccount`. All via `fetchJson`, `credentials: "include"`, `/bot` prefix;
  errors surface as `FetchJsonError` (backend detail + `.status`).
- `+frontend/src/domains/account/tablesApi.ts` — `useTables` (3 s poll), `useCreateTable`, `useJoinTable`
  (stores the per-table seat token, makes the table current incl. URL), `useLeaveTable`, `useDeleteTable`,
  `useInviteToTable`, `useLobbyChat` + `useSendLobbyChat` (hub chat, 3 s poll), `useOnlineAccounts`.
  Table ids are URL-encoded in paths. (Delete-table hook added beside the ticket's list — same file family,
  the screens in T-0837 need it.)
- `frontend/src/api/actorIdentity.test.ts` (extended), `+frontend/src/domains/account/accountApi.test.ts`,
  `+frontend/src/domains/account/tablesApi.test.ts`.

API shapes taken from `src/api/routers/{accounts,tables}.py` and `tests/test_{accounts,tables}_api.py`;
header/query names cross-checked against `src/api/context.py` (`X-Table-Id`, `table`).
Backend files were only read (concurrent edits there are the other builder's and change no route shapes).

QA (in `frontend/`, real output):

- `npx tsc --noEmit -p tsconfig.app.json` → exit 0 (no output).
- `npx eslint src/api src/domains/account` → exit 0 (no output).
- `npx vitest --run src/api src/domains/account src/domains/network` → `Test Files 22 passed (22)`,
  `Tests 165 passed (165)` — includes the guard files `useBackendPush.test.ts` and `useNetworkMe.test.ts`.
- Skipped: none of the ticket's QA commands. Backend pytest not run (out of scope; no backend file touched).

### Anti-vacuity

Temporarily disabled the production changes by editing only my own files
(no-op `setCurrentTableId` in `actorIdentity.ts`; `invite_token` → `inviteToken` in `accountApi.ts`),
then ran `npx vitest --run src/api/actorIdentity.test.ts src/domains/account`:

- 6 failed / 36 passed, exit 1. Failing assertions included:
  `setCurrentTableId writes ?table= into the URL...` — `expected null to be 't a&b'`;
  `backendSocketUrl carries the table...` — `expected 'ws://localhost:3000/bot/ws?table=t1' not to contain 'table='`;
  `useRegister sends invite_token on the wire...` — `expected { inviteToken: 'raw-invite', … } to deeply equal { invite_token: 'raw-invite', … }`;
  `useJoinTable...` — `expected null to be 'a b&c'`;
  `useLeaveTable...` — `expected 'tok-1' to be null`.

Restored both hunks and re-ran the full QA trio above: tsc 0, eslint 0, vitest 165/165 green.

Attempt 2 anti-vacuity (real disable-and-fail runs, own files only, all restored after):

- (1) No-op `resetIdentityScopedQueries` → `npx vitest --run src/domains/account`: 8 failed / 21 passed —
  e.g. login left `["account","me"]` at the previous account (`expected {id:99…} to deeply equal {id:3…}`),
  join/leave/delete left `["playerData","local"]` not invalidated, cached-me 401 left `["network","me"]` valid.
- (4) Disabled the identity subscription + the 4404 stop in `useBackendPush` →
  `npx vitest --run src/domains/network/useBackendPush.test.ts`: 3 failed / 7 passed — table change and
  token change produced no second socket (`expected [FakeWebSocket] to have length 2 but got 1`), and after
  4404 a retry socket appeared (`expected length 1 but got 2`).
- (8) Reverted `storedTokenFor` to the old single-variable fallback → `npx vitest --run src/api/actorIdentity.test.ts`:
  2 failed / 19 passed — storage-throws switch served table A's token at table B (`expected 'tokA' to be 'tokB'`).

After restoring all three: tsc 0, eslint 0, vitest 176/176 green (see Attempt 2 below).

Open questions: none. Note for T-0837: `useLeaveTable`/`useDeleteTable` forget the table's token but do
not change the current table — screens navigate via `setCurrentTableId(null)` (lobby) when leaving the game page.

### Attempt 2

Both reviews (CHANGES_REQUESTED) addressed; scope extended only to
`frontend/src/domains/network/useBackendPush.ts` + its test.

1. Stale identity/caches: one shared `resetIdentityScopedQueries(queryClient, {accountMe})` in
   `accountApi.ts` invalidates every non-static root (real keys inventoried: `network/me`, `history`,
   `battle`, `chat`, `playerData`/`playerHand`, `tables`, `lobbyHub/*`, `account/*`, `offers`, per-player
   form/playable roots, …) with `refetchType: "active"` — mounted queries refetch, inactive ones are
   marked invalidated (beats `staleTime: Infinity`). Only `STATIC_QUERY_KEYS` (now exported from
   `useBackendPush`, plus `factionBriefing`) survive; `ACCOUNT_ME_KEY` is excluded and re-seeded
   (new account on login/register, `null` on logout/unexpected 401). Wired into login, register,
   logout, join, leave and delete. The shared `accountCall` now lives in `accountApi.ts` and is used
   by `tablesApi.ts` (point 6); the unused `body` option of `useAccountAction` is gone.
2. Logout also calls `clearAllTableSeatTokens()` (new in `actorIdentity.ts`): every
   `custodian.token.<table>` bucket and the remembered/current table (`?table=`) are dropped; the plain
   `custodian.token` stays. `useAccountMe` on 401 resets through the same helper only when a previous
   account was cached — a plain logged-out 401 just returns `null`, no reset, no loop (fetch count
   asserted = 1).
3. `useLeaveTable`/`useDeleteTable`: when the left/deleted table is current,
   `setCurrentTableId(null)` now runs inside the hooks; another current table stays untouched.
   Header comment corrected (the old defer-to-screens note and the Result note above are superseded).
4. `useBackendPush` subscribes via `subscribeIdentityChange` (new in `actorIdentity.ts`, notified on
   current table/token changes): a change closes the old socket and reconnects at once with the new
   URL; close 4404 (unknown/closed table) stops reconnecting entirely until the table itself changes
   (a token-only change for the same dead table does not retry). 4401 backoff and 2 s transient
   retries unchanged; no table = today's behaviour.
5. Hub chat: `useLobbyChat` polls `?after=<last cached seq>` and merges through the exported
   `mergeHubChatMessages` (dedupe by seq across poll/send overlaps; a page whose seqs all run below
   the cached tail = restarted backend → replaces the list; bounded to `HUB_CHAT_LIMIT = 200`,
   mirroring the backend). `useSendLobbyChat` merges its full-history answer the same way.
6. One shared `accountCall`/`jsonInit` (in `accountApi.ts`) for both API modules; duplicates removed.
7. `__custodianActorWrapped` guard and its test removed (`installActorIdentity` runs once at module
   scope in `main.tsx`); redundant `credentials` override removed from `withActorHeader`; Attempt 1
   Result text corrected accordingly.
8. `actorIdentity.ts`: tokens are mirrored in an in-memory per-bucket map (`tokensByTable`), so when
   `sessionStorage` throws a table switch loads that table's own token (or none) — never the previous
   table's. A `?token=` URL without `?table=` is filed under the plain bucket and drops the remembered
   table, so the page acts without a table too.
9. Tests added/updated: cache drops on login/register/logout/join/leave/delete (static roots and the
   me cache asserted untouched where required); other params + hash survive `setCurrentTableId`;
   socket reconnect on table/token change and stop-on-4404-until-table-change; chat `?after=` poll,
   overlap dedupe, seq-reset replacement, bounded merge; storage-throws switch; `useUnblockAccount`;
   accounts list stubbed as a real array (the Attempt 1 stub returned a single object).

QA re-run (in `frontend/`): `npx tsc --noEmit -p tsconfig.app.json` → 0;
`npx eslint src/api src/domains/account src/domains/network` → 0;
`npx vitest --run src/api src/domains/account src/domains/network` → `Test Files 22 passed (22)`,
`Tests 176 passed (176)`. Anti-vacuity runs for points 1, 4 and 8 are recorded under
`### Anti-vacuity` above. Nothing committed; backend files untouched in this attempt.

Append (orchestrator check — points A and B, superseding 1 and 5 above where they differ):

- A. `resetIdentityScopedQueries` now really drops data instead of only invalidating it:
  `cancelQueries` (old-context late responses can no longer write back), inactive queries
  `removeQueries`, mounted ones `resetQueries` back to the initial no-data state with a refetch
  against the new identity/table. `ACCOUNT_ME_KEY` stays excluded from the predicate, so the
  reset from inside `useAccountMe`'s own `queryFn` (401) neither cancels nor loops its own fetch.
  Comments reworded ("invalidate" → cancel/remove/reset). Tests assert `getQueryData` is
  `undefined` for seeded `network/me`, `history/activity`, player data and hub chat after
  login/logout/join/leave (and delete), that a mounted query whose post-login refetch fails
  keeps no data, and that a late old-table response resolving after join never re-enters the cache.
  Anti-vacuity: no-op helper → 10 failed / 22 passed (`expected {stale:true} to be undefined`,
  late-answer and failed-refetch tests among them).
- B. Hub-chat restart detection now works against the real `messages_after`: each poll asks with
  `?after=<lastSeq-1>` so the known tail line must come back; it is verified by `seq` + `at`. On a
  missing/mismatched tail (restarted log, whether still below or already past the old seq) the hook
  does a full `after=0` read and replaces the list. Tests go through the hook with a stub behaving
  like `messages_after` (seq-restarting log): probe path asserted, both restart shapes covered.
  Anti-vacuity: plain `?after=<lastSeq>` poll (probe removed) → 3 failed / 15 passed in
  `tablesApi.test.ts` (probe path `after=2`/`after=3` vs expected `after=1`/`after=2`, no full read).

Final QA after A+B (in `frontend/`): tsc → 0; eslint `src/api src/domains/account src/domains/network` → 0;
vitest `src/api src/domains/account src/domains/network` → `Test Files 22 passed (22)`, `Tests 179 passed (179)`.

### Attempt 3

1. Late `/account/me`: login/register/logout now `cancelQueries({queryKey: ACCOUNT_ME_KEY})` before
   seeding (in the mutations, never from inside the `queryFn`); the `queryFn` captures the cached
   account at fetch start and its 401 branch resets only when `signal` is not aborted and the
   cached account is still that same id (a late 200 after abort also returns the cached value).
   Deferred-me tests: login + late 401 keeps the new account; logout + late 200 keeps logged-out.
2. One rule, in `resetIdentityScopedQueries`: when an account switch is seeded (`accountMe` given),
   per-table tokens + current table are dropped iff `forceDropTables` (logout) or a previous cached
   account's id differs from the next id (401-wipe and different-account login); same-id login and
   nothing-cached keep the table (refresh at `?table=X` → login again → back at X). The plain
   `custodian.token` always stays. Tests: A→401→login B leaves no A token/table; direct
   different-account login drops, same-account keeps; nothing-cached login and nothing-cached 401 keep.
   Anti-vacuity: disabling the drop rule → 3 failures (logout test + both rule tests,
   `expected 'tbl1'/'tblX' to be null`).
3. Late join: `useJoinTable` captures the cached account id at join start and, on success, stores
   nothing and switches nothing when the cached account id has since changed or been logged out.
   Deferred-join tests (logout mid-join, account switch mid-join) assert no token/table. No guards
   were added for late login/logout/leave answers (orchestrator decision). Anti-vacuity: disabling
   the join guard → 2 failures (`expected 'seat-tok-1' to be null` in both late-join tests).
   Anti-vacuity for (1): removing the me-cancel + still-current guard → 2 failures (late 401 wipes
   the new login to `null`; late 200 resurrects the logged-out account).
4. `forgetTable` computes `wasCurrent` first: current → `setCurrentTableId(null)` first (one identity
   notification), then token + cache reset; not current → token drop + `TABLES_KEY` invalidation only,
   caches and current table untouched. The test codifying the over-reset was corrected; leaving the
   current table asserts exactly one identity notification.
5. `useBackendPush`: 4404 now shares the 4401 slow backoff (10 s doubling to 60 s, never stops);
   `stoppedForUnknownTable` deleted, comment fixed. Test rewritten: 4404 retries at 10 s/20 s;
   a table change still reconnects at once.
6. Hub chat re-reads the cached list after each await and merges into the latest (probe path merges
   by-seq only, since a verified tail page below the cached tail is an overlap, not a restart).
   Deferred-poll test: a line sent during the poll survives the poll's late answer.
7. The all-predicate `cancelQueries` in `resetIdentityScopedQueries` was removed — every late-answer
   test (including the Attempt 2 old-table one) stays green without it. `clearAllTableSeatTokens`
   now always calls `setCurrentTableId(null)`. `factionBriefing` static assertion added to
   `useBackendPush.test.ts`.

Final QA (in `frontend/`): `npx tsc --noEmit -p tsconfig.app.json` → 0;
`npx eslint src/api src/domains/account src/domains/network` → 0;
`npx vitest --run src/api src/domains/account src/domains/network` → `Test Files 22 passed (22)`,
`Tests 188 passed (188)`. Disable-and-fail runs for points 1, 2 and 3 recorded above; all restored.
Nothing committed.

### Attempt 4

Limited to the three points in `## Decision`. Changed: `actorIdentity.ts` (+test), `accountApi.ts` (+test),
`tablesApi.ts` (+test). `useBackendPush.ts` and its test were not changed in this attempt.

1. `useJoinTable`: the account id at join start is captured in `onMutate` and read from the mutation context. Not loaded
   (`undefined`) is unknown: the join goes through whether the account loads during the join or later. Still ignored:
   logout, another account, and a session that turns out dead (401) during the join. Ids alone cannot tell "A finished
   loading" from "B logged in" when nothing was loaded at the start, so the context also holds a counter of logins,
   logouts and expiries (`getSessionChanges`, `accountApi.ts`).
2. `claimTableSeatTokens(accountId)` (`actorIdentity.ts`) remembers the owner of the table tokens in `sessionStorage`
   (`custodian.tables.account`), so it survives a reload like the tokens. It runs on login, register and a successful
   `/account/me`. Another account's table tokens and current table are dropped; the same account keeps them. The
   `/account/me` case covers a cookie changed by a login in a second tab. `custodian.token` is not touched.
3. `useLobbyChat`: when the probe shows a restarted log, the full read replaces the old list even when it is empty.
   If a line was sent during that read, the answer is merged so the line stays.

Known limits, not changed:

- Attempt 3 rule 2 still holds: a 401 while the account is cached (no reload) drops the tables at once, so the same
  account has to join again from the list. Keeping the table applies to the reload case.
- Table tokens with no recorded owner are adopted by the next account. That needs a join whose `/account/me` never
  answered on that page, then a session expiry, a reload and a different account.

#### Anti-vacuity

Fixes disabled by editing only the ticket's files, then restored:

- Join start back in a render variable: 3 failures in `slow answers` (`re-renders before the answer`, `the account loads
  while the join is in flight`, `still not loaded when the join answers`), `expected null to be 'tbl1'`.
- "Not loaded" treated as a mismatch: `the account loads while the join is in flight` fails, `expected null to be 'tbl1'`.
- Counter and the "now logged out" check removed: `then another login` and `then the session turns out dead` fail,
  `expected 'tbl1' to be null`.
- Owner check disabled: 3 failures. `A's session expired: B logging in...` and `the cookie already belongs to B...`:
  `expected 'tokX' to be null`; `claimTableSeatTokens keeps the owner's tables...`: `expected false to be true`.
- Owner kept in memory only (not in `sessionStorage`): the same two reload tests fail, `expected 'tokX' to be null`.
- Full chat read always merged: `backend restart with an empty chat` fails, `expected [ ...(2) ] to deeply equal []`.
- Full chat read always replacing: `a line sent during the full read after a restart...` fails,
  `expected [] to deeply equal [ { seq: 1, sender: 'Alice', ...(2) } ]`.

Final QA after restoring (in `frontend/`): `npx tsc --noEmit -p tsconfig.app.json` -> 0;
`npx eslint src/api src/domains/account src/domains/network` -> 0;
`npx vitest --run src/api src/domains/account src/domains/network` -> `Test Files 22 passed (22)`,
`Tests 201 passed (201)`. Skipped: none. Nothing committed.

### Attempt 5

Changed: `src/api/routers/tables.py`, `tests/test_tables_api.py`, `tablesApi.ts` (+test), `accountApi.ts` (+test).

1. `JoinResponse.account_id` is the account that joined; asserted for a normal join, a re-join and a spectator join.
2. `useJoinTable` records that account as the owner (`claimTableSeatTokens`) before it stores the token, so a join token
   always has an owner. This closes the second known limit of Attempt 4.
3. Late-join rule simplified (supersedes Attempt 4 point 1): the answer is ignored when `/account/me` is cached and is not
   `joined.account_id`; logged out is cached as `null`, not loaded is `undefined` = unknown. The `onMutate` context and the
   login/logout counter (`getSessionChanges`) are gone; every existing late-join test passes unchanged. Two results differ
   from before, both without a token reaching another account: logging out and back in as the same account during a join
   now enters the table, and a join made while this tab still has "logged out" cached is ignored.
4. Adoption of tokens without an owner is unchanged; a comment at `refresh at ?table=X with nothing cached` says why.
5. New tests: A joins while `/account/me` fails, reload, then B logs in (no token, no table) or A logs in (keeps both);
   A's session expired, reload, B registers; logout during a slow join that started before the account loaded.
6. Header comment of `accountApi.ts` corrected: mounted queries are reset and refetch, inactive ones are removed.

#### Anti-vacuity

Disabled by editing only the ticket's files, then restored:

- Claim in `useJoinTable` off: `A joined while /account/me was failing: B logging in never gets A's token or table` fails,
  `expected 'tokX' to be null`.
- Late-join check off: 6 failures (both older late-join tests, `then another login`, `then logout`, `then the session
  turns out dead`, `logout or an account switch after re-renders`), `expected 'seat-tok-1' to be null` /
  `expected 'tbl1' to be null`.
- `account_id=0` in `post_join`: `test_rejoin_returns_same_seat_and_token_...` fails, `assert 0 == 3`.
- Test (c), B registers, was not disabled on its own: it goes through the same owner check that Attempt 4 disabled.

Final QA after restoring: `uv run pytest -q tests/test_tables_api.py` -> 55 passed; `ruff check` and `mypy` on
`src/api/routers/tables.py tests/test_tables_api.py` -> no issues; in `frontend/`: tsc -> 0, eslint -> 0,
vitest `src/api src/domains/account src/domains/network` -> `Test Files 22 passed (22)`, `Tests 205 passed (205)`.
Skipped: none. Nothing committed.
