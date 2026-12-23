---
id: T-0837
title: Login, invite registration and lobby screens - working logic on design-system primitives
status: done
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

## Finishing pass (Attempt 6)

Attempt 5 (the extra round allowed by the user): QA green, code review APPROVE, ponytail review CHANGES_REQUESTED with one Should fix.
User decision 2026-12-23: one more small round by the same Opus builder. Scope: only the four points below.

1. Should fix (code review: NIT): a host whose login has expired and who reloads at `/?table=` sees the own waiting table as a guest, with no
   hint to sign in; the test (`StartScreen.test.tsx:383-389`) proves only a refetch, not the way to `/login`.
2. Nice: a deleted public table, or a removed player, lands in the LAN lobby list instead of `/lobby`.
3. Nice (both reviews): `SetupWizard` and `LobbyRoom` decide "network lobby" differently when `/network/me` fails, so Start waits without Try again.
4. Nice: clear `bootTableId` in the recovery branch; wording of two comments.

## Open points for Attempt 5

The rework limit was used up and Attempt 4 is not accepted. The user allowed one more round, built by Opus (2026-12-23).

Open after Attempt 4 (both re-reviews, CHANGES_REQUESTED; items 1 and 3 found by both):

1. Must (confirmed in the code): `bootArrivalTableId` in `frontend/src/api/actorIdentity.ts` is set for any boot URL with a table and a
   token, also `/game?table=`, and is not cleared by VictoryScreen, the game tabs, SpectatorPill or leaving a table. After a refresh in
   the game, "Main menu" on the victory screen leads straight back into the finished game.
2. "Return to current table" (`LobbyPage.tsx:197-210`) trusts a stored token on a running table, so a kicked player enters without a seat.
3. The unknown-table recovery clears the current table without checking that it is still the one the request was sent for.
4. The start gate is open while `/network/me` is pending or failed, although a current table exists.
5. The recovery also runs for lobby polling in mid-session: a table deleted while its lobby is open shows the default table's lobby.
6. QA red: `PublicModeGuard.test.tsx:169` is flaky (reported as passing); it checks before the account answer has settled.
7. The start gate still accepts a cached waiting lobby (`LobbyRoom.tsx:73,89`): after Back from a quickly started game the host can press
   Start before the fresh answer, or for as long as `/lobby` fails, and replace the running game. Only a fresh answer may open it.
8. Item 1 also hits a plain reload of the menu: the snapshot falls back to the table remembered in `sessionStorage`, not to the URL.
9. Smaller: `/lobby` failing without any earlier answer, or the host's login expiring inside the table lobby, leaves the host on a waiting
   text with no way on (retry / sign in again); recovery should require that the request really carried the table header; "Back to game"
   from the rules (`useReturnTarget.ts:27`) drops `?table=`.

Direction accepted by the user: one round that simplifies instead of adding cases: the arrival is decided once at boot and forgotten, so no exit
to the menu needs to know about it, and the recovery runs only for that arrival.

## Result

### Changed files

- `+frontend/src/pages/LoginPage.tsx` - nick + password on the T-0836 hooks; backend errors
  inline; success (or arriving already logged in) lands in `/lobby`; double submit sends one
  login (pending button + ref guard).
- `+frontend/src/pages/InvitePage.tsx` - `/invite/:token` registration; used / expired /
  unknown invite and nick-taken messages show inline as the backend sends them; success
  lands in `/lobby`; double submit sends one register.
- `+frontend/src/pages/LobbyPage.tsx` - signed-in header + logout; create table (name,
  public/private chips, auto-join after create); table list with Join / Resume / Open by
  state; invite-by-nick box on private tables the account creates/hosts; current-table
  "Return" shortcut after a refresh at `?table=`; players online; lobby chat. An account
  without a seat stays here (join failure keeps the player in the lobby; nothing opens
  `/ws`); the session is re-checked every 30 s and an expired one goes to `/login`.
- `+frontend/src/domains/account/PublicModeGuard.tsx` - game-route gate: no `public` flag
  renders children exactly as before and never asks for the account; public mode sends an
  account-less visitor without a game token (host-token link and seated players pass) to
  `/login`. No loop with `/lobby`: `/login` only sends account holders onward.
- `frontend/src/main.tsx` - routes `/login`, `/invite/:token`, `/lobby`; `PublicModeGuard`
  wraps `/`, `/game`, `/game/:mapid`, `/system/:systemId` (public reference routes stay open).
- `frontend/src/pages/MainMenu.tsx` - `ProfileChip`: local mode unchanged (local name,
  disabled "Sign in", no account request); public mode shows the account nick + "Signed in"
  with a working logout, or an enabled "Sign in" to `/login`.
- `frontend/src/domains/network/useNetworkMe.ts` (extra file, named here) - `NetworkMe` gains
  optional `account` / `admin` / `public` fields (the backend already sends the first two).
  **Backend gap:** `/network/me` does not report `public` yet (T-0831 follow-up,
  `src/api/routers/network.py` verified) — the frontend reads it when present and treats its
  absence as local mode, so the redirect activates the moment the backend adds the field.
- `frontend/src/domains/setup/room/LobbyRoom.tsx` (extra file, named here) - in public mode
  the back button reads "← Leave lobby", never "← Close lobby".
- Tests: `+LoginPage.test.tsx`, `+InvitePage.test.tsx`, `+LobbyPage.test.tsx`,
  `+PublicModeGuard.test.tsx`, `frontend/src/pages/MainMenu.test.tsx` (profile-chip cases).
  No T-0836 hook changes were needed.
- Not touched: the T-0872 files (`ds/overlays.tsx`, `ds/index.ts`, `SmoothPopover.tsx`,
  `Token.*`, `e2e/popover-scale.e2e.ts`) — their working-tree changes are still intact.

### QA (in `frontend/`)

- `npx tsc --noEmit -p tsconfig.app.json` - clean (no output).
- `npx eslint src/pages src/domains/account src/*.tsx` - clean after fixing one
  unnecessary assertion it found in `main.tsx`.
- `npx vitest --run src/pages src/domains/account` - **25 files, 348 tests passed**
  (includes `MainMenu.test.tsx` and `public/routes.test.tsx`). Targeted re-run of the new
  files + MainMenu + public routes after the anti-vacuity restores: **6 files, 70 passed**.
- `npm run build` - built (new `LoginPage` / `InvitePage` / `LobbyPage` chunks; only the
  pre-existing chunk-size warning).
- Browser flow (Playwright, headless Chromium; backend `create_app(public=True)` on
  :8137 with its own temp saves/accounts under the OS temp dir, Vite on :5274 with
  `CUSTODIAN_BACKEND=http://127.0.0.1:8137`; never :8000/:5173 or `saves/`, no e2e suite):
  open `/invite/<token>` -> register -> lobby with "Signed in as BrowserGuest3" -> create
  table -> joined -> main menu at `/` with the Play button. Output: `STEP
  lobby-after-register OK`, `STEP signed-in-text count= 1`, `STEP after-create url=
  http://127.0.0.1:5274/`, `STEP main-menu-play-button count= 1`, `BROWSER FLOW PASS`.
  Servers stopped afterwards. Caveat: the backend does not report `public` yet, so the
  guard's redirect is covered by unit tests, not by this run (the flow navigated to
  `/invite`, `/lobby` and `/` explicitly).
- Skipped: full frontend suite beyond the QA scope above; backend QA (no backend change);
  visual polish (T-0838).

### Anti-vacuity

- Guard redirect disabled (`if (false && ...)` in `PublicModeGuard.tsx`): 
  `PublicModeGuard > public mode without an account or game token` failed at
  `PublicModeGuard.test.tsx:92` (`findByRole("heading", { name: "Login home" })` timed out
  — the game table rendered instead). Restored; green.
- Lobby expiry redirect pointed at `/lobby` instead of `/login`:
  `LobbyPage > sends an account-less visitor to /login` and
  `LobbyPage > goes to /login when the session expires while on the lobby` both failed at
  `LobbyPage.test.tsx:329` (`findByRole("heading", { name: "Login home" })`). Restored;
  green (70 passed targeted re-run).
- During development the new tests also caught and failed on two real bugs before their
  fixes: the create->auto-join busy flag blocking the join (create-table tests timed out
  waiting for the menu), and reading `event.currentTarget` inside a setState updater
  (invite-input test crashed). Both fixed in `LobbyPage.tsx`; the same tests then passed.

### Open questions / notes

- Backend follow-up (T-0831 note): add `public` to `NetworkMe` in
  `src/api/routers/network.py` from `app.state.public`. Until then a public-mode visitor is
  not auto-redirected from `/` (direct `/lobby` still bounces account-less visitors to
  `/login`, and the pages work end to end as the browser run shows).
- The in-table "Leave lobby" button still routes through `StartScreen.leaveLobby`, which
  closes the (single-table) lobby for a non-guest; in public mode that close is refused /
  harmless on the backend (`SeatRegistry` keeps network on), but a follow-up should make
  leaving a table in public mode go back to `/lobby` instead. Out of this ticket's files.
- No commit made (orchestrator owns it); working tree also carries another builder's
  T-0872 changes, untouched.

### Attempt 2

Point 1 — backend reports `public`. `NetworkMe` gains `public: bool` in
`src/api/routers/network.py`, set from `request.app.state.public` in both branches of
`get_me` (network and local). Frontend type/comments updated (`useNetworkMe.ts`,
`PublicModeGuard.tsx` no longer say "until the backend reports it"). Tests in
`tests/test_public_mode.py`: public anonymous (`public` true, account/authenticated/host
false), public with a logged-in account (`public`/`account`/`admin` true), and
not-public in network and in local mode (`public` false).

Point 2 — local mode exactly as before. `PublicModeGuard` no longer replaces the children
while `/network/me` is pending or when it fails: both render the children, as before this
ticket. Only once public mode is known does the account check gate (brief loading
placeholder while `/account/me` is in flight — no menu/game flash, no login flash — then
`/login` for account-less visitors without a game token). **What a local player sees with
the backend down, vs the previous commit:** identical to pre-ticket behaviour — the
StartScreen boot/menu renders and its own queries show their existing loading/error/retry
states; there is no guard loading wall and no guard error screen, and the player is never
sent to `/login` (local mode never asks for the account). When the backend is merely late,
the menu/boot simply appears as before; the gate acts only after `/network/me` answers
public. Guard tests cover: pending -> children, backend error -> children (no alert),
known-public + account loading -> placeholder only, plus the attempt-1 redirect cases.

Point 3 — leaving a table in public mode. `StartScreen.leaveLobby`: in public mode it
leaves the current table with `useLeaveTable` (once, ref-guarded against double clicks)
and lands in `/lobby` — it never closes the table for the others; local/LAN paths
(host close / guest leave) are unchanged. Supporting fixes found in the browser: (a)
`LobbyPage` join/return navigations now carry `?table=<id>` explicitly; (b) `StartScreen`
opens the setup (in-table lobby) view directly when arriving at `/` with a current table
that has a stored seat token — this covers join, "Return to current table" in `/lobby`,
and a refresh at `/?table=<id>` (previously the creator/host landed on the menu with no
way into the in-table lobby, which the browser flow exposed); (c) game routes moved under
a guard parent route with `<Outlet/>` in `main.tsx`, so the gate mounts before the lazy
game chunk (anonymous `/game` redirected only after the chunk downloaded). New
`frontend/src/pages/StartScreen.test.tsx` (wizard stubbed to its `onExit`): public leave
sends one `POST /tables/t1/leave`, lands in `/lobby`, never `/lobby/close`; local host
still closes; arrival at a joined table opens the setup view directly.

QA (attempt 2, real output):

- `uv run pytest -q tests/test_public_mode.py` — **16 passed**; shape neighbours
  `tests/test_network_game.py tests/test_accounts_api.py` — **84 passed**.
- `uv run ruff check src/api/routers/network.py tests/test_public_mode.py` — no issues;
  `uv run mypy` on both — success.
- `npx tsc --noEmit -p tsconfig.app.json` — clean.
  `npx eslint src/pages src/domains/account src/domains/network src/domains/setup/room
  src/main.tsx` — clean.
- `npx vitest --run src/pages src/domains/account src/domains/network src/domains/setup`
  — **66 files, 743 tests passed**. `npm run build` — built (pre-existing chunk warning).
- Browser flow (Playwright; `create_app(public=True)` on :8137 with temp
  saves/accounts under the OS temp dir, Vite on :5274 via `CUSTODIAN_BACKEND`; never
  :8000/:5173 or `saves/`; servers stopped after). Live `/network/me` now ends
  `...,"admin":false,"public":true}`. Steps, all OK: anonymous `/` -> `/login`;
  anonymous `/game` -> `/login`; invite register -> `/lobby`; create public table ->
  `/?table=`; in-table lobby; refresh at `?table=` -> in-table lobby again; second
  account in a separate browser context joins the same table; first account "Leave
  lobby" -> `/lobby` with the table still listed; second account still in the in-table
  lobby after the first left; logout -> `/login`. Final: `BROWSER FLOW 2 PASS`.

Anti-vacuity (attempt 2):

- Point 1: forced `is_public = False` in `get_me` — `test_network_me_reports_public_for_anonymous_in_public_mode`
  and `..._for_an_account_in_public_mode` failed at `tests/test_public_mode.py:76`
  (`assert False is True` on `me["public"]`). Restored; 16 passed.
- Point 2: temporarily restored the attempt-1 pending/error screens in the guard —
  `backend not answering yet` and `backend error` tests failed at
  `PublicModeGuard.test.tsx:104` (`findByRole("heading", { name: "Game table" })` timed
  out behind the loading/error wall). Restored; green.
- Point 3: disabled the public branch in `leaveLobby` (`false && me?.public`) —
  `public mode: leaves the current table once and lands in /lobby` failed at
  `StartScreen.test.tsx:137` (`findByRole("heading", { name: "Lobby home" })` timed
  out; the old close path ran instead). Restored; green (guard + StartScreen re-run:
  11 passed).

### Attempt 3

1. Join routing by the server's answer (`LobbyPage.enterTable`). Verified in
   `src/api/routers/tables.py:706-763`: before the start a member's `player_id` is
   `null` (seats bind at `/lobby/seat` after `/game/new`) and `spectator` is false; a
   running game answers the existing member its seat (`player_id` set) and a new
   account `spectator: true` with `player_id: null`. So `player_id` staying null holds,
   and the destination is: `spectator || player_id != null` -> `/game?table=<id>`
   (refresh-safe), else `/?table=<id>` (waiting in-table lobby). Tests use the real
   shapes: running member (`player_id: "p1"`) and spectator (`spectator: true`) both
   land in `/game`; the waiting stubs still land in the in-table lobby.
2. Started-table arrival (`StartScreen`). On the first lobby answer after arriving at
   a joined table (join/return with `?table=` in the URL, browser Back, refresh),
   public mode now routes host, member and spectator straight to `/game?table=<id>`
   when `game_started`, and to `/lobby` (forgetting the stale token) when `you` is
   absent (stale/kicked) — never an inactive room with an enabled Start. It fires
   once per mount (`arrivalChecked` ref): the host's own start flow in the same mount
   evaluated the waiting lobby first, so it cannot steal the intro; members present
   at the start still get the intro through setupSync's guest-started path. The menu's
   "Return to lobby" also goes straight to `/game` for a started table. Two arrival
   guards keep local/LAN and leaving-the-game intact: the joined-table arrival
   requires the `?table=` parameter in this arrival's URL (the in-game Logo navigates
   to plain `/`, which must show the menu — otherwise a started table traps the
   player in a menu<->game loop; found in the browser), and the whole check is
   public-only. **Server check (no backend change):** `POST /game/new`
   (`src/api/routers/game.py:455-572`) has no `game_started` guard — it is HostOnly
   only, so a second `/game/new` from the host on a running table would be accepted
   and replace the live game via `start_new_save` (the 409 started-game guards cover
   join/chat/draft/milty, not `/game/new`). Tests: started arrival for member, host
   and spectator -> `/game`; stale token (`you: null`) -> `/lobby`; waiting arrival
   stays in setup; setupSync unchanged.
3. Guard uses the backend rule `me.authenticated === true` (host/seat/member/
   spectator) instead of host-or-player_id. Tests: member before the start and
   spectator without an account pass — hardened to assert after the account probe
   settles (the pending flash made the first version pass under the old rule too).
4. Known-public `/account/me` error no longer opens the gate: without a game token
   it sends to `/login` (no loop — `/login` only forwards account holders); with a
   game token the children render. Tests for both.
5. `main.tsx` comment corrected: React Router loads the lazy chunk before the
   guard parent renders, so the attempt-2 claim "without downloading the game" was
   wrong — the gate guarantees the visitor never sees or joins the game, not that
   the chunk is not downloaded. No new loading mechanism built.
6. Fake-timer session test: fake timers installed before mount; after 24 s of 3 s
   polls (which re-render but do not reset the interval) no new `/account/me` call;
   crossing 30 s sends the 401 to `/login`.
7. `usePublicMode` deleted (no remaining usages).
8. "Return to current table" without a stored seat token now joins through
   `enterTable` (test: join POST fires, lands per its answer). Host-token operator
   (`me.host && !me.account`) pressing Leave lobby in public mode goes back to the
   main menu view — never the tables API, never `/login` (test).
9. Ref guards on invite and chat submits (same pattern as login/register/create);
   the guard's loading `<p>` and LobbyPage's loading `<p>`/raw Try-again `<button>`
   are ds `Text`/`Button` now. Also added the missing public-mode "Lobby" entry to
   `MainMenu` (the way back from menu/spectator to `/lobby` did not exist; local
   mode unchanged, tested both ways).

Browser flow (attempt 3; public backend on :8137 with temp saves/accounts, Vite on
:5274, servers stopped after; game started through the same `/bot/game/new` +
`/bot/lobby/seat` calls the wizard makes, from the host's page): anonymous `/` and
`/game` -> `/login`; host creates a public table (waiting room), member joins
(waiting room); game started via API (newGame 200, seat 200); host: direct `/game`,
Back from `/game`, `/?table=` arrival, refresh, Return to current table, Resume —
every path lands on `/game?table=`; member with cookies cleared (expired account
cookie, seat token kept) stays at `/game`, not `/login`; third account joins the
running table as spectator straight into `/game`, then Logo -> menu -> Lobby entry
-> `/lobby`. Final: `BROWSER FLOW 3 PASS`.

QA (attempt 3): `uv run pytest -q tests/test_public_mode.py` — 16 passed; ruff and
mypy on the changed Python files clean (backend unchanged this attempt).
`npx tsc --noEmit -p tsconfig.app.json` clean; `npx eslint src/pages
src/domains/account src/domains/network src/domains/setup/room src/main.tsx` clean
after fixing three `require-await` errors in the new fake-timer test.
`npx vitest --run src/pages src/domains/account src/domains/network src/domains/setup`
— 758/759 passed; the one failure was `DevSoundsPage` ("switches the active set
live...") timing out under parallel load, unrelated to this ticket: isolated re-run
22/22 passed. `npm run build` — built (pre-existing chunk warning).

Anti-vacuity (attempt 3):

- Point 1: `enterTable` temporarily always navigated to `/?table=` — the running
  member and spectator tests both failed at `LobbyPage.test.tsx:279`
  (`findByRole("heading", { name: "Game table home" })` timed out). Restored.
- Point 2: arrival effect disabled (`if (true || ...)`) — the started-arrival tests
  (member/host/spectator) and the stale-token test failed (last at
  `StartScreen.test.tsx:232`, `Lobby home` never appeared). Restored.
- Points 3+4: guard temporarily back to `host || player_id` with error-opens-gate —
  the hardened member, spectator and account-error tests all failed (account-error
  at `PublicModeGuard.test.tsx:203`, `Login home` never appeared; member/spectator
  failed their post-settle assertions). Restored.
- Point 6: session interval callback replaced with a no-op — the fake-timer test
  failed at `LobbyPage.test.tsx:411` (`Login home` never appeared after 30 s).
  Restored; green re-runs of all touched files confirmed.

### Attempt 4

1. Start can never fire on a stale answer. `useLobbyRoom` gained `gameStarted`
   (`false` waiting / `true` started / `null` not here yet): with `networkLobby`,
   `start()` refuses and `canStart` is false unless the role is active AND the
   answer is exactly `false`. `LobbyRoom` passes the lobby view's `game_started`
   (null until it lands), disables the plate under the same rule, and shows
   "The game has already started." / "Waiting for the lobby…". Local/solo play
   (`networkLobby` unset) is untouched and still starts with no role and no lobby
   answer. Real-`LobbyRoom` tests: already-started -> disabled and a forced click
   posts no `/game/new`; role-inactive network lobby -> same; local -> starts and
   `onStarted` fires. The attempt-3 StartScreen test that stubbed the whole wizard
   was renamed/kept only as a routing assertion; the button claim now rests on
   these room tests.
2. Arrival decides only on a fresh answer (`lobby.isFetchedAfterMount`). Test:
   cache seeded with a waiting lobby, invalidation refetch answers started ->
   `/game`; the cached answer alone settles nothing. StrictMode started-arrival
   test also passes (remount keeps the decision single via the ref + fresh flag).
3. Membership before started: `you == null` (or the table dropped mid-arrival) is
   checked first — token forgotten, `/lobby` — even when `game_started` is true.
   Test: `you: null, game_started: true` -> `/lobby`.
4. Unknown-table recovery in the fetch wrapper (`api/actorIdentity.ts`): a GET
   arrival probe (`/network/me`, `/lobby`) that carried a table and answers 404
   "Unknown table." (or 401 on those probes — the anonymous dead-table answer)
   drops the table (token bucket + current table) and retries once without it.
   Network errors throw before recovery, 5xx never reaches it, mutations are
   never retried — the table is kept in all three cases. Tests at wrapper level:
   account 404 -> drop+retry 200; anonymous 401 -> drop+retry; backend down ->
   kept, one call; 503 -> kept, one call; POST 404 -> kept, one call. Arrival at a
   table dropped mid-mount (recovery ran before the check) lands in `/lobby` via
   the current-table-changed branch (new test + browser, below). Note the boot
   arrival snapshot (`getBootArrivalTableId`, set at install from the boot URL,
   cleared by the in-game Logo on a deliberate exit and on logout's table wipe):
   without it, a StrictMode remount after recovery lost the arrival and landed
   on the menu instead of `/lobby` (found in the browser, fixed this way).
5. Menu "Return to lobby": in public mode a spectator (known from `/network/me`,
   so it works while `/lobby` is still pending) or a known-started table goes to
   the game, invalidating `NETWORK_ME_KEY` first like `enterGame`; LAN keeps
   `go("setup")` untouched. Tests: public spectator with a pending lobby answer
   -> `/game`; LAN spectator -> setup view, no redirect.
6. MainMenu "Lobby" entry now requires `me.public && me.account`; tests both ways.
7. One helper `tableDestination(tableId, started)` in `actorIdentity.ts` builds
   `/game?table=` / `/?table=` (plain route without a table) and is used by
   `LobbyPage` (join + Return), the arrival effect, `onReturnToLobby`, the host's
   own start (`SetupWizard.enterGame`, keeping its `newGame` state), `Continue`/
   return-to-game (`StartScreen.enterGame`) and load-a-save (`LobbyScreens`).

Browser flow (attempt 4; public backend :8137 temp folders, Vite :5274, servers
stopped after): anonymous `/` -> `/login`; anonymous stale `/?table=dead-id` ->
`/login` (recovery); host creates + member joins (waiting rooms); a second table
is joined by the member, deleted via the API (200) while the member is at it,
and the member's arrival at `/?table=<deleted>` lands on the `/lobby` page with
the table gone from the list; main game started via the wizard's API calls
(newGame 200, seat 200) — host's direct `/game`, Back right after the quick
start, `/?table=` arrival and refresh all land on `/game?table=`; host kicks the
member (200) and the member's Resume joins as spectator straight into `/game`:
`BROWSER FLOW 4 PASS`. Local once: separate non-public backend on :8138 (temp
folders, `/network/me` public:false) — menu with no login, Training game ->
`/game` rendered: `LOCAL FLOW PASS`.

QA (attempt 4): `uv run pytest -q tests/test_public_mode.py` — 16 passed; ruff +
mypy on the changed Python files clean (backend unchanged this attempt).
`npx tsc --noEmit -p tsconfig.app.json` clean; `npx eslint src/pages
src/domains/account src/domains/network src/domains/setup src/main.tsx
src/api/actorIdentity.ts src/shared/ui/Logo.tsx` clean; `npx vitest --run
src/pages src/domains/account src/domains/network src/domains/setup
src/api/actorIdentity.test.ts` — 795/796 passed, the one failure again the
unrelated `DevSoundsPage` timing flake under parallel load (isolated re-run
22/22 passed, as in attempt 3). `npm run build` — built (pre-existing chunk
warning).

Anti-vacuity (attempt 4):

- Point 1: both network gates forced off (`networkStartBlocked = false` in hook
  and room) — started and role-inactive tests failed (forced clicks posted
  `/game/new`; assertions at `gameNewPosts()` length 0, `LobbyRoom.test.tsx:872`).
  Restored.
- Point 2: fresh-answer gate removed (cached answer accepted) — the cached-waiting
  test failed at `StartScreen.test.tsx:268` ("Game table home" never appeared
  after the started refetch, because the cached waiting answer had settled the
  arrival). Restored.
- Point 3: started checked before membership — `you: null, game_started: true`
  test failed at `StartScreen.test.tsx:245` (landed in `/game`, expected
  `/lobby`). Restored.
- Point 4: recovery condition forced false — the account-404 and anonymous-401
  recovery tests failed at `actorIdentity.test.ts:442` (status stayed 404/401,
  no retry, table kept); the down/5xx/mutation tests kept passing as they should.
  Restored; green re-runs confirmed.

### Attempt 5

One rule per concern, no bookkeeping in the menu exits.

- Arrival (points 1, 8): `StartScreen.tsx` reads it once, on mount, from the address bar only (`tableIdFromUrl`), and
  the first `/lobby` answer fetched after that mount settles it. Every way back to the menu is a plain `/`, so nothing has to
  be cleared. The boot snapshot and `clearBootArrival` are gone; `Logo.tsx` is back to its committed version.
- Return to current table (point 2): `LobbyPage.tsx` always joins (idempotent) and the join answer decides.
- Unknown-table recovery (points 3, 5, 9): `actorIdentity.ts` runs it only for the table the page load started with, only
  until the backend confirms that table once, only if the request carried its header; the table is dropped only while it is
  still the current one. An account holder with a dead link lands in `/lobby` (`PublicModeGuard.tsx`).
- Table deleted while its lobby is open (point 5): a 404 from `/lobby` forgets the table and shows the existing "You are no
  longer in that lobby" notice.
- Start gate (points 4, 7): one rule in `useLobbyRoom.ts` (`networkStartBlocked`): at a table or in a network lobby, only an
  active role plus a waiting answer that was fetched after mount and is not failing opens Start. Having a current table is
  enough to count as a network lobby (`SetupWizard.tsx`), also while `/network/me` is pending or failed. Local play is unchanged.
- Way on (point 9): a failing `/lobby` shows "The lobby is not answering." with Try again; a host whose login expired gets the
  account asked for again (then `/login`); "Back to game" from the rules keeps `?table=`.
- Flaky test (point 6): `PublicModeGuard.test.tsx` now waits until the account query has settled.

Files changed in this attempt: `api/actorIdentity.ts`, `pages/StartScreen.tsx`, `pages/LobbyPage.tsx`,
`domains/account/PublicModeGuard.tsx`, `domains/account/tablesApi.ts`, `domains/network/useLobby.ts`,
`domains/setup/SetupWizard.tsx`, `domains/setup/room/LobbyRoom.tsx`, `domains/setup/room/useLobbyRoom.ts`,
`domains/rules/hooks/useReturnTarget.ts`, `shared/ui/Logo.tsx` (reverted), their tests, and
`+domains/rules/hooks/useReturnTarget.test.tsx` (all under `frontend/src/`).

QA (final code):

- `uv run pytest -q tests/test_public_mode.py tests/test_tickets.py`: 22 passed (no backend change in this attempt).
- `npx tsc --noEmit -p tsconfig.app.json`: clean. `npx eslint` on the ticket's folders + `src/domains/rules/hooks`: clean.
- `npx vitest --run` on the ticket's folders + `src/domains/rules` and `src/domains/game-shell`: 227 files, 1976 passed.
- `PublicModeGuard.test.tsx` run 10 times: 14 passed each time.
- `npm run build`: built (only the chunk-size warning).
- Browser, scratch public backend :8137 + Vite :5299: all steps passed. Stale link: anonymous -> `/login`, account -> `/lobby`.
  Table deleted with host and guest in its lobby -> closed notice for both. Real Start -> intro -> both at `/game?table=`.
  Back with `/lobby` hanging -> Start unusable. Refresh in the game -> Logo -> menu stays, also after a reload. Kicked ->
  Return -> spectator. Refresh -> spectator Leave -> not back in the game. Refresh in a finished game -> real victory screen
  -> Main menu -> menu stays. (Home setup was skipped by the host route; the win and its votes came from a scratch-only route.)
- Browser, scratch local backend :8148 + Vite :5300: solo vs bots -> Start -> `/game` -> menu stays.
- LAN guest join: `npx playwright test network-game`: 3 passed.

### Anti-vacuity

Attempt 5. Each change was undone by editing the file, the tests run, then the change put back. Final green run: the 1976 above.

- Arrival from the remembered table instead of the URL: the four "leaving the game after a refresh" tests (`expected '/game' to
  be '/'`), "reload of the menu ..." and both "Return to lobby" tests failed.
- 404 not forgetting the table: "table deleted while its lobby is open" failed (notice not found).
- Account not asked again: "the host's login expired at the table" failed (`expected false to be true`).
- Recovery: current-table check removed -> `expected null to be 't2'`; header check removed -> `expected [ null, null ] to deeply
  equal [ null ]`; confirmation ignored -> `expected [ 'dead1', 'dead1', null ] to deeply equal [ 'dead1', 'dead1' ]`.
- Start gate accepting any waiting answer, and the wizard ignoring the table: "cached waiting lobby", "... failing refetch" and
  "/network/me pending" failed at `toBeDisabled()`.
- Return without joining: "Return after a kick" and "Return without a stored seat token" failed.
- Guard not redirecting a dead link: "account holder lands ..." failed. "Back to game" without the table: `useReturnTarget` failed.
- Arrival accepting a cached answer: "cached waiting lobby does not decide arrival" failed.
- Guard keyed on the seat instead of `authenticated`: the lobby-member and spectator tests (the formerly flaky one) failed.

### Open questions

- Seen in the browser, not changed (backend is out of scope): at a public table the host account holds two seats, seat 1 as
  `host` (unnamed "Player 1") and seat 2 as the member created by joining. A real game therefore starts with one empty human seat.
- A spectator's Leave on a public table opens the LAN lobby list at `/`, not `/lobby`. This is the pill's existing target.

### Attempt 6

Only the four points of `## Finishing pass (Attempt 6)`. No backend change.

- Point 1: at a waiting public table, a member whose `/network/me` says `account: false` is sent to `/login`; the table and its
  seat token stay remembered, so after signing in `/lobby` offers the way back. Not redirected: spectator, host-token operator,
  LAN and local play (no table), a started game (the seat token is enough there), and `/network/me` loading or failing.
  The server cannot tell the host from another member here, so every signed-out member of a waiting table is asked to sign in.
- Point 2: a deleted public table or a removed player lands in `/lobby` with the "You are no longer in that lobby" notice, shown
  once (`LobbyPage.tsx` takes it from the navigation and drops it from the history entry). The player's own Leave shows no
  notice. LAN lobbies and the host-token operator keep the list at `/`.
- Point 3: `SetupWizard` alone decides "network lobby" (table, `/network/me`, or an open lobby) and hands it to `LobbyRoom`.
  With `/network/me` failing the live sync now runs, so Start opens, and a failing lobby shows Try again. The Start gate itself
  (`useLobbyRoom.ts`) is unchanged.
- Point 4: `bootTableId` is cleared in the recovery branch too. The boot probe is recognised before its answer arrives, so the
  second of two probes sent together still recovers. Both comments corrected.

Files changed in this attempt (under `frontend/src/`): `pages/StartScreen.tsx`, `pages/LobbyPage.tsx`, `api/actorIdentity.ts`,
`domains/setup/SetupWizard.tsx`, `domains/setup/room/LobbyRoom.tsx`, and the tests `StartScreen`, `LobbyPage`, `actorIdentity`
and `LobbyRoom`.

QA (final code):

- `npx tsc --noEmit -p tsconfig.app.json`: clean. `npx eslint` on the nine changed files: clean.
- `npx vitest --run src/pages src/api src/domains/account src/domains/network src/domains/setup src/domains/rules`: 79 files,
  889 passed.
- `uv run pytest -q tests/test_tickets.py tests/test_public_mode.py`: 22 passed.
- `npx playwright test network-game` (LAN): 3 passed.
- Real backend app, scratch test: a host's seat token without the login cookie answers `authenticated: true, host: false,
  account: false, public: true`, and `/lobby` answers `you: <member_id>`, the payload used in the tests.
- Skipped: a browser run of the public flow. The table -> `/login` -> `/lobby` -> table round runs in vitest on the real pages with
  a stubbed server, and visits each page once. `npm run build` not repeated (no new assets or Vite change).

### Anti-vacuity

Attempt 6. Each change was undone by editing the file, the tests run, then the file put back. Final green run: the 889 above.

- No redirect to `/login`: both "reload at the own table after the login expired" and the round trip failed (`Unable to find
  role="heading" and name "Login home"`).
- Guards removed one at a time: account -> "signed-in member"; spectator -> "spectator"; `joined` -> "host-token operator"; table and
  public -> "LAN guest"; started -> "started game with an expired login"; `/network/me` known -> "/network/me failing" failed.
- Public loss sent to the LAN list: "table deleted", "player removed in setup, public table" and "the login expires while the
  table's lobby is open" failed. LAN loss sent to `/lobby`: "player removed in setup, LAN lobby" failed. Own Leave not
  recognised: "leaves the current table once" failed (`no notice` not found).
- Notice not shown, or kept in the history entry: "tells why the player is back, once" failed both ways.
- Wizard ignoring the open lobby: "lobby opened while /network/me fails" failed (no "Try again" button).
- `bootTableId` kept after recovery: "recovery happens once" failed (`expected 200 to be 401`). Probe recognised only after the
  answer: "both boot probes sent together" failed (`expected 404 to be 200`).

### Open questions

- None new. The two notes under Attempt 5 still stand.
