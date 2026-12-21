---
id: T-0832
title: Accounts and invite links - backend (register by invite, login session, admin tools)
status: open
owner: builder
scope: backend
created: 2026-12-21
---

## Goal

A friend opens an invite link from the admin, picks a nick and a password, and from then on logs in with them to
every game. The admin can create and revoke invites, block or delete an account and set a new password for
someone who forgot theirs. Nobody without an account gets in through the public address.

## Context

- Plan: `docs/plans/online-beta.md` (Solution rows Accounts / Admin, Implementation decisions 2-3, Testing seams
  "Accounts"). User decisions 2026-12-21: own accounts, no Supabase, no e-mail; **only the admin** creates invites;
  admin can block / delete; password reset is an admin action.
- Depends on T-0831 (public mode, same `src/api/app.py`).
- Storage: one SQLite file next to the saves (portable to a VPS), e.g. `saves/accounts.db`; path injectable for
  tests. Standard library only: `sqlite3`, `hashlib.scrypt` (random 16-byte salt per password, parameters stored
  with the hash so they can be raised later), `secrets` for tokens, `hmac.compare_digest` for comparisons (as
  `src/api/seats.py:87-92`).
- Session: random token in an httpOnly, `SameSite=Lax` cookie (`Secure` when the request came over https); the
  DB stores only a hash of it. Inject `now` (`create_app(now=...)`, `src/core/game_clock.py`) for expiry - no
  `time.time()` in testable logic.
- Invite: single use, expires (default 7 days), revocable; registering consumes it.
- Admin bootstrap: the first admin account is created from the command line on the host PC
  (`uv run python -m src.api.accounts create-admin <nick>`, password prompted), never over HTTP.
- Identity: the `_seat_identity` middleware (`src/api/app.py:413-465`) resolves the session cookie into the request
  identity (new field `account_id`, plus `admin`). Admin = host rights in public mode until tables exist (T-0834).
  Seat tokens (`src/api/seats.py`) stay the in-game layer: an account does not replace a seat.
- Public paths: register / login must be reachable without a session (`_public_paths`, `app.py:359-363`).
- Brute force: failed logins per nick are throttled (simple counter + backoff on the injected clock).
- Guard: every new mutating route takes `actor: ActorId` or an admin-only dependency; extend
  `tests/test_actor_guard.py` only if the guard needs to learn the new dependency (`src/api/actor.py:51-55` is the
  `HostOnly` pattern to copy as `AdminOnly`).

## Steps

1. `+src/api/accounts.py` - account store: create admin, register with invite, verify password, sessions
   (create / resolve / revoke), invites (create / list / revoke), block, delete, admin password reset; CLI
   `create-admin`.
2. `+src/api/routers/accounts.py` - `POST /account/register` (invite token + nick + password), `POST /account/login`,
   `POST /account/logout`, `GET /account/me`; admin: `POST/GET/DELETE /admin/invites`, `GET /admin/accounts`,
   `POST /admin/accounts/{id}/block`, `.../unblock`, `.../reset-password`, `DELETE /admin/accounts/{id}`.
   A blocked or deleted account loses its sessions at once.
3. `src/api/app.py`, `src/api/actor.py`, `src/api/seats.py` (Identity fields only) - mount the router, resolve the
   session cookie into the identity, `AdminOnly` dependency.
4. `+tests/test_accounts.py` - store unit tests: hash never stored plain, invite single use / expiry / revoke,
   nick unique (case-insensitive), wrong password, throttle, block kills sessions, reset works.
5. `+tests/test_accounts_api.py` - HTTP flow: register via invite -> login -> me -> logout; non-admin gets 403 on
   admin routes; in public mode (T-0831) a request without a session is refused.

## Done when

- Observable behaviour: invite -> register -> login works over HTTP; admin tools work; no password is stored or
  logged in plain text.
- Test: `tests/test_accounts.py` and `tests/test_accounts_api.py` pass.
- Guard: `tests/test_actor_guard.py`, `tests/test_public_mode.py`, `tests/test_network_game.py` stay green.

## QA

```bash
uv run pytest -q tests/test_accounts.py tests/test_accounts_api.py tests/test_actor_guard.py tests/test_network_game.py
uv run pytest -q -k public_mode tests
uv run ruff check src/api/accounts.py src/api/routers/accounts.py src/api/app.py src/api/actor.py src/api/seats.py tests/test_accounts.py tests/test_accounts_api.py
uv run mypy src/api/accounts.py src/api/routers/accounts.py src/api/app.py src/api/actor.py src/api/seats.py tests/test_accounts.py tests/test_accounts_api.py
```

## Out of scope

- Any screen (T-0837, T-0838).
- Tables, lobby, history (T-0834, T-0835, T-0841).
- E-mail, OAuth, third-party auth, new dependencies.

## Result

### Paused 2026-12-21

- Changed files: only this ticket file (pause note). No code or test files edited yet.
- Done so far: read the ticket, plan (`docs/plans/online-beta.md`), `src/api/app.py`, `src/api/actor.py`, `src/api/seats.py`, `src/api/context.py`, and guard tests (`test_actor_guard.py`, `test_public_mode.py`); confirmed T-0831 commit `ba709456`.
- Left: everything in `## Steps` — `+src/api/accounts.py` (SQLite store, scrypt hashes, sessions, invites, admin ops, `create-admin` CLI), `+src/api/routers/accounts.py`, wiring in `src/api/app.py` (`_public_paths`, session cookie resolution in `_seat_identity`), `AdminOnly` in `src/api/actor.py`, `Identity` fields in `src/api/seats.py`, `+tests/test_accounts.py`, `+tests/test_accounts_api.py`; then targeted QA and status `review`.
