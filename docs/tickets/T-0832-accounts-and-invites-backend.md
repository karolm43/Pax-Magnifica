---
id: T-0832
title: Accounts and invite links - backend (register by invite, login session, admin tools)
status: done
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

## Resolved question

2026-12-22 (orchestrator): two rework rounds used, both final reviews still request changes, only in the login throttle
(`src/api/accounts.py` `_reserve_attempt` / `_apply_failure`). Everything else in the ticket is verified.
1. An expired 60 s lock resets the counter, so the lock never grows: 5 guesses per minute for ever.
2. A reservation that is never finalised (crash, or the right password on a blocked account) freezes the nick at the
   threshold for up to 1 h, also after unblock.

Options: (a) one extra round by DeepSeek that replaces the reservation row with a per-nick in-process lock around
check -> verify -> record (one server process, so no half-finished rows can exist); (b) commit as it is and fix the
throttle in its own ticket before the server goes online.

**Answer (user 2026-12-22): (a), one extra round.**

## Result

### Paused 2026-12-21

- Changed files: only this ticket file (pause note). No code or test files edited yet.
- Done so far: read the ticket, plan (`docs/plans/online-beta.md`), `src/api/app.py`, `src/api/actor.py`, `src/api/seats.py`, `src/api/context.py`, and guard tests (`test_actor_guard.py`, `test_public_mode.py`); confirmed T-0831 commit `ba709456`.
- Left: everything in `## Steps` — `+src/api/accounts.py` (SQLite store, scrypt hashes, sessions, invites, admin ops, `create-admin` CLI), `+src/api/routers/accounts.py`, wiring in `src/api/app.py` (`_public_paths`, session cookie resolution in `_seat_identity`), `AdminOnly` in `src/api/actor.py`, `Identity` fields in `src/api/seats.py`, `+tests/test_accounts.py`, `+tests/test_accounts_api.py`; then targeted QA and status `review`.

### Implemented 2026-12-22

- Changed files: `+src/api/accounts.py` (SQLite store: scrypt password hashes with stored
  parameters, single-use expiring/revocable invites, hashed-token sessions, per-nick login
  throttle on the injected clock, block/delete/reset, `create-admin` CLI with `--db` override),
  `+src/api/routers/accounts.py` (register/login/logout/me + admin invite/account tools;
  session cookie httpOnly + SameSite=Lax, `Secure` behind `x-forwarded-proto: https`),
  `src/api/app.py` (`accounts_path` injection — default `saves_dir/accounts.db`, in-memory when
  no saves dir; account/account-admin paths public and never hold-blocked; session cookie merged
  into the seat identity: seat token still decides the player, an account alone is a seatless
  lobby identity in network/public mode, admin accounts carry host rights in public mode;
  local play stays login-free), `src/api/actor.py` (`AdminOnly` + `AccountPublic` markers;
  `AdminOnly` passes trusted local mode, otherwise requires an admin account),
  `src/api/seats.py` (`Identity.account_id` / `Identity.admin` only),
  `tests/test_actor_guard.py` (learns the two new markers, `/admin/*` and `/account/*` only),
  `+tests/test_accounts.py`, `+tests/test_accounts_api.py`, this ticket. No new dependencies;
  no other tree files touched.
- Decisions made explicit in tests: password reset revokes all old sessions (old password dies,
  blocked stays blocked); blocking/deleting kills sessions at once; register logs the new
  account in; invite raw tokens and passwords never appear in the DB, logs or any response
  beyond the one that must return them.
- QA (exactly the ticket commands, final run):
  - `uv run pytest -q tests/test_accounts.py tests/test_accounts_api.py tests/test_actor_guard.py tests/test_network_game.py` → `461 passed in 44.61s`
  - `uv run pytest -q -k public_mode tests` → `15 passed, 12488 deselected in 16.86s`
  - `uv run ruff check src/api/accounts.py src/api/routers/accounts.py src/api/app.py src/api/actor.py src/api/seats.py tests/test_accounts.py tests/test_accounts_api.py` → `All checks passed!`
  - `uv run mypy src/api/accounts.py src/api/routers/accounts.py src/api/app.py src/api/actor.py src/api/seats.py tests/test_accounts.py tests/test_accounts_api.py` → `Success: no issues found in 7 source files`
- Skipped: full suite (per ticket QA; `tests/engine/` untouched), frontend QA (no frontend files).
  Open questions: none.

### Anti-vacuity

- Disabled the production throttle (`THROTTLE_THRESHOLD = 9999` in `src/api/accounts.py`),
  ran `tests/test_accounts.py::test_login_throttle_backs_off_on_injected_clock` and
  `tests/test_accounts_api.py::test_login_throttle_over_http_on_injected_clock`:
  both failed — `tests/test_accounts.py:126: Failed: DID NOT RAISE ThrottledError` and
  `tests/test_accounts_api.py:238: assert 200 == 429` (`2 failed in 5.33s`).
- Restored the threshold to 5 and reran the same two tests: `2 passed in 5.09s`;
  then the full ticket QA above stayed green.

### Attempt 2 (2026-12-22, both reviews CHANGES_REQUESTED)

- 1. Default store moved out of the save glob: `saves/accounts.sqlite` (server default derives
  from `DEFAULT_ACCOUNTS_PATH.name`); `test_accounts_file_is_not_a_game_save` asserts
  SaveManager latest/list/story/load never see it. `test_save_resume.py` green again.
- 2. scrypt hash/verify run outside the store lock and transaction (register/reset hash first,
  login verifies first); the write transaction re-checks the stored hash unchanged, account
  present and unblocked. `/account/*` + `/admin/*` bypass `ctx.game_lock` entirely
  (`_ACCOUNT_PATHS` in `_game_lock`). Proven by `test_scrypt_runs_outside_the_store_lock`.
- 3. `resolve_session` is one read-only JOIN (no lock, no `BEGIN IMMEDIATE`), called from
  `_seat_identity` via `asyncio.to_thread`; parent dir created once in `__init__`; dummy hash
  built lazily. Proven by `test_resolve_session_uses_no_write_transaction`.
- 4. Throttle keys normalised/capped via `clean_nick` (NFKC, 32 chars); every write transaction
  prunes expired sessions and attempt rows stale beyond the window; delete/re-register clear a
  nick's rows; exponent clamped (`min(..., 10)`, counter capped) — no OverflowError. Smallest
  sound bound against a stranger locking a victim forever: the lock window is capped at
  `THROTTLE_WINDOW_SECONDS` (1 h) from the first lock and the counter then decays to a fresh
  start. Remaining limit (documented in `src/api/accounts.py`): throttling is per nick, not per
  source address — the store never sees client IPs — so a determined stranger can re-lock a
  nick in each new window; an admin password reset clears the counter. A per-source throttle
  belongs to the network layer (T-0834).
- 5. `_is_https` takes the LAST `X-Forwarded-Proto` entry, like `_is_local`; tested both chains.
- 6. `/network/me` reports a logged-in account as `authenticated: true` (non-admin `host: false`).
- 7. `test_seat_token_and_account_cookie_merge` (seat decides player, non-admin never host,
  admin host) and `test_captured_cookie_replay_after_logout_is_401`.
- 8. `CUSTODIAN_ACCOUNTS_DB` deleted; CLI and server share `DEFAULT_ACCOUNTS_PATH`, tested with
  the env var set to a decoy (decoy file never created).
- 9. Login cleans the nick exactly like registration; `clean_nick` NFKC-normalises (fullwidth
  register/login test).
- 10. Reset validation errors return 422 (unknown account 404 via `AccountNotFoundError`);
  `/account/*` + `/admin/*` bodies excluded from playtest capture, tested at the ASGI harness.
- 11. Actor guard: AdminOnly/AccountPublic branches assert no conflicting `get_actor`/
  `require_host`/marker dependency hides alongside; new public-mode outsider sweep over every
  `/admin/*` mutating route (anonymous 401, non-admin never 2xx/500).
- 12. `register` creates account + first session in one transaction and returns both
  (`create_session` gone); dead `path` property dropped; new code English; tests typed with
  `Account`/`Invite`/`FastAPI` instead of `object` + type ignores.
- Deferred (documented, not fixed): blocking an account does not close a live WebSocket or
  invalidate its seat token, and deleting one does not either — accounts are not linked to
  seats until T-0834, so there is no account→seat mapping to revoke through yet. Account
  sessions still die at once (cookie layer).

#### Anti-vacuity (attempt 2)

- Item 1: `DEFAULT_ACCOUNTS_PATH` temporarily back to `saves/accounts.db` →
  `test_accounts_file_is_not_a_game_save` failed (`assert '.db' == '.sqlite'`, line 97). Restored → passed.
- Item 2: verify temporarily wrapped in `with self._lock:` →
  `test_scrypt_runs_outside_the_store_lock` failed (`{'verify': False} != {'verify': True}`, line 311). Restored → passed.
- Item 3: `resolve_session` temporarily opened `self._tx()` →
  `test_resolve_session_uses_no_write_transaction` failed (AssertionError "must not open a
  write transaction"). Restored → passed.
- Item 4: decay branch + attempt-prune temporarily disabled →
  `test_throttle_counter_decays_after_the_window` failed (`assert 6 == 1`, line 194). Restored → passed.
- Item 7: account merge in `_seat_identity` temporarily disabled (`and False`) →
  `test_seat_token_and_account_cookie_merge` failed (401 at invite setup). Restored → passed.
  All six targeted tests green together after restoration (`6 passed`).

#### QA (attempt 2, real output)

- `uv run pytest -q tests/test_accounts.py tests/test_accounts_api.py tests/test_actor_guard.py tests/test_network_game.py` → `474 passed in 63.41s`
- `uv run pytest -q -k public_mode tests` → `15 passed, 12501 deselected in 16.13s`
- `uv run pytest -q tests/test_save_resume.py tests/test_save_story.py tests/test_http_audit.py tests/test_flow_window_dump.py tests/test_playtest_watch.py tests/test_public_mode.py` → `70 passed in 24.32s`
- `uv run ruff check <every changed file incl. src/api/routers/network.py and tests/test_actor_guard.py>` → `All checks passed!`
- `uv run mypy <same files>` → `Success: no issues found in 9 source files`
- Skipped: full suite (per instructions). No commit.

### Attempt 3 (2026-12-22, regressions from attempt-2 re-review)

Failing tests were written first for every item (5 red, double-submit guard green), then fixed:

- 1. Presence commit skipped for `_ACCOUNT_PATHS` in `_seat_identity` (account/admin POSTs are
  not game actions and run outside the game lock). Audited the other middlewares for these
  paths: `_block_during_held_play` already excludes them (`_never_blocked`), playtest capture
  already excludes them, `_game_lock` is skipped by design, `_humanize_error_detail` and
  `_revalidate_sockets` only read state / stale-socket-check and mutate nothing,
  `bind_current_context` is not needed (account routes read no registry-bound game state).
  Test: seated p1 (afk_strikes=2, responded=False) + seat token + account cookie POSTs
  `/account/logout` and `/admin/invites` → 2xx, seq unchanged, presence untouched.
- 2. Throttle reserve: login now (a) reserves the attempt atomically in a short write
  transaction (refused when locked or when THROTTLE_THRESHOLD attempts are already counted),
  (b) verifies outside the lock, (c) final transaction re-checks locked/hash/blocked, then
  clears on success or sets the backoff on failure. A crash between (a) and (c) leaves only a
  counted attempt (bounded by prune/decay), never a lock. Barrier tests: 10 concurrent wrong
  logins → exactly 5 verified (Invalid) + 5 Throttled; correct password in flight when the
  lock lands → Throttled; double-submitted correct login → both succeed; sequential unchanged.
- 3. Attempt-2 item 6 reverted: `/network/me` `authenticated` is back to its game-token
  meaning (host/seat/member/spectator); new `account`/`admin` fields report the login.
  Account without a seat → authenticated false, account true, admin false, host false.
- 4. `register` does a read-only invite check before hashing (bogus/used/expired/revoked cost
  no scrypt); the in-transaction check stays authoritative.
- 5. Leftovers: unused `revoke_account_sessions` deleted; one shared `Clock` in
  `tests/setup_helpers.py` (both account test files import it); the two Polish comments added
  in attempt 2 in `tests/test_actor_guard.py` translated to English.

#### Anti-vacuity (attempt 3)

- Item 1: presence skip temporarily removed → `test_account_and_admin_posts_do_not_commit_presence`
  failed (`assert 2 == 1` on `current_seq()`, line 316). Restored → passed.
- Item 2: `_reserve_attempt` temporarily disabled (`return None` first) →
  `test_concurrent_wrong_logins_verify_at_most_threshold` and
  `test_correct_login_in_flight_when_lock_lands_is_refused` both failed (in-flight correct
  login returned `ok`, line 476). Restored → passed.
- Item 3: `account_id` temporarily back in `authenticated` →
  `test_public_mode_account_alone_is_seatless_and_admin_is_host` failed
  (`assert True is False` on `authenticated`, line 283). Restored → passed.
- Item 4: register pre-check temporarily disabled → `test_register_rejects_bad_invite_without_hashing`
  failed (`assert ['correct horse battery'] == []`, line 395: scrypt ran for a bogus invite).
  Restored → passed. All six targeted tests green together after restoration (`6 passed`).

#### QA (attempt 3, real output)

- `uv run pytest -q tests/test_accounts.py tests/test_accounts_api.py tests/test_actor_guard.py tests/test_network_game.py` → `479 passed in 67.54s`
- `uv run pytest -q -k public_mode tests` → `15 passed, 12523 deselected in 16.70s`
- `uv run pytest -q tests/test_save_resume.py tests/test_save_story.py tests/test_http_audit.py tests/test_flow_window_dump.py tests/test_playtest_watch.py tests/test_public_mode.py` → `70 passed in 24.77s`
- `uv run ruff check <every changed file incl. tests/setup_helpers.py>` → `All checks passed!`
- `uv run mypy <same files>` → `Success: no issues found in 10 source files`
- Skipped: full suite (per instructions). No commit.

### Attempt 4 (2026-12-22, user-granted extra round: per-nick login lock)

- Changed files: `src/api/accounts.py` (removed `_reserve_attempt` / `_apply_failure`; added
  `_nick_lock` per-nick in-process lock with `_NickLockEntry` refcounted map, dropped on last
  caller; map bounded by in-flight nicks, lock wait bounded by new
  `THROTTLE_LOCK_WAIT_SECONDS = 2.0` after which login raises 429; `login` now check
  locked_until -> verify (still no store lock/tx during scrypt) -> final tx re-checks hash,
  presence, blocked; added `_record_failure` with exponential lock 60/120/240… capped at
  900 s and 1 h from first lock, full decay after the window; blocked right password writes
  nothing; `unblock_account` deletes the nick's throttle row; module docstring rewritten to
  match), `tests/test_accounts.py` (tests for requirements 1-7 + per-nick/wait-bound test;
  rewritten serialization tests; removed reservation-only barrier test), `tests/test_accounts_api.py`
  (HTTP throttle test extended for exponential 120 s lock), this ticket.
- Requirement coverage: 1 `test_login_lock_grows_exponentially_and_decays_after_the_window`,
  `test_throttle_counter_decays_after_the_window`; 2 `test_login_throttle_backs_off_on_injected_clock`,
  `test_login_throttle_over_http_on_injected_clock`; 3
  `test_verification_exception_leaves_no_count_and_no_lock`; 4
  `test_blocked_account_right_password_counts_nothing_and_unblock_clears_row`; 5
  `test_concurrent_wrong_logins_verify_at_most_threshold`,
  `test_correct_login_in_same_burst_is_refused_once_locked`,
  `test_double_submitted_correct_login_still_works`,
  `test_per_nick_lock_blocks_only_that_nick_and_bounds_the_wait`; 6
  `test_final_transaction_rechecks_hash_changed_during_verification`,
  `test_final_transaction_rechecks_block_during_verification`,
  `test_final_transaction_rechecks_deletion_during_verification`; 7
  `test_attempt_rows_and_lock_map_are_bounded_for_random_nicks`,
  `test_many_failures_do_not_overflow_the_backoff`.

#### Anti-vacuity (attempt 4)

Each production hunk was temporarily disabled by editing `src/api/accounts.py`, the listed
test run red, then the hunk restored (final full QA below is after restoration):

- Growth/decay: forced `failures, first_lock_at = 0, 0.0` in `_record_failure` →
  `test_login_lock_grows_exponentially_and_decays_after_the_window` failed
  `tests/test_accounts.py:192: assert (1, 0.0, 0.0) == (5, 1000060.0, 1000000.0)`;
  `test_throttle_counter_decays_after_the_window` failed `line 231: DID NOT RAISE ThrottledError`.
- Lock check: `if False and ...` on locked_until check → `test_login_throttle_backs_off_on_injected_clock`
  `line 173` and growth test `line 193` failed `DID NOT RAISE ThrottledError`;
  `test_login_throttle_over_http_on_injected_clock` failed `tests/test_accounts_api.py:251: assert 200 == 429`.
- Exception during verify: inserted pre-verify failure record (old reservation shape) →
  `test_verification_exception_leaves_no_count_and_no_lock` failed `tests/test_accounts.py:612: assert 1 == 0`.
- Blocked counts nothing: recorded failure in blocked branch →
  `test_blocked_account_right_password_counts_nothing_and_unblock_clears_row` failed
  `line 630: assert 1 == 0`; disabling the unblock DELETE line failed the same test
  `line 643: assert 1 == 0`.
- Serialisation: made `_nick_lock` a no-op (`yield; return`) →
  `test_concurrent_wrong_logins_verify_at_most_threshold` failed `line 507: assert 10 == 5`;
  `test_correct_login_in_same_burst_is_refused_once_locked` failed `line 564: assert 0 == 1`;
  keying the lock globally (`"*"`) → `test_per_nick_lock_blocks_only_that_nick_and_bounds_the_wait`
  failed `tests/test_accounts.py:776: ThrottledError` on Alice.
- Map bound: disabled entry deletion in finally → `test_attempt_rows_and_lock_map_are_bounded_for_random_nicks`
  failed `line 736: assert {'nick-…': …} == {}`.
- Exponent clamp: removed `min(..., 10)` → `test_many_failures_do_not_overflow_the_backoff`
  failed `tests/test_accounts.py:271: OverflowError: int too large to convert to float`.
- Final tx re-checks: disabled hash/presence condition → hash test failed `line 673: DID NOT RAISE
  InvalidCredentialsError`, deletion test failed `line 722: TypeError: 'NoneType' object is not
  subscriptable`; disabled blocked branch → block test failed `line 696: DID NOT RAISE BlockedAccountError`.

#### QA (attempt 4, real output)

- `uv run pytest -q tests/test_accounts.py tests/test_accounts_api.py tests/test_actor_guard.py tests/test_public_mode.py tests/test_network_game.py` → `500 passed in 78.77s`
- `uv run ruff check src/api/accounts.py tests/test_accounts.py tests/test_accounts_api.py` → `Ruff: No issues found`
- `uv run mypy src/api/accounts.py tests/test_accounts.py tests/test_accounts_api.py` → `Success: no issues found in 3 source files`
- Skipped: full suite / `tests/engine/` (per instructions), frontend QA (no frontend files). No commit.

#### Closing fixes (2026-12-22, ponytail review item 1)

- Waiter bound: `_nick_lock` now checks `entry.users >= 2` under the meta lock
  before incrementing; extra arrivals on a nick with one holder + one waiter get
  `ThrottledError` (429) at once. Double-submitted login (holder + one waiter)
  still works, and different nicks are independent.
- `_nick_lock` cleanup is one `try/finally` around acquire + yield; the lock is
  released only if acquired, and the map entry is dropped once its last caller
  leaves.
- `login` final transaction raises/returns directly (no error/result staging);
  success writes commit on return.
- Schema adds `CREATE INDEX IF NOT EXISTS sessions_expires_at ON
  sessions(expires_at)` and `login_attempts_prune ON
  login_attempts(locked_until, updated_at)`.
- Module docstring lines 19-20 now state the exact guarantee: at most two
  threads per nick (one running + at most one waiter); many different nicks are
  left to per-source throttling.
- Tests: `test_concurrent_wrong_logins_verify_at_most_threshold` asserts
  `1 <= verified <= THROTTLE_THRESHOLD`;
  `test_five_serial_failures_lock` covers 5 serial failures -> 60 s lock;
  `test_double_submitted_correct_login_still_works` is a deterministic
  holder-blocked + one-waiter check;
  `test_per_nick_lock_bounds_waiters_and_other_nicks_are_unaffected` blocks the
  holder, queues one waiter, checks extra Root attempts return 429 in <0.5 s
  (bound 2.0 s) and count nothing while Alice logs in freely.

##### Anti-vacuity (closing fixes, item 1)

- Disabled the new waiter-bound branch (`elif entry.users >= 2: raise ...`) in
  `src/api/accounts.py`; ran
  `tests/test_accounts.py::test_per_nick_lock_bounds_waiters_and_other_nicks_are_unaffected`
  → failed `tests/test_accounts.py:843: assert (13672.8236185 - 13670.8231172) < 0.5`
  (the extra attempt waited the full 2 s bound instead of refusing immediately).
- Restored the branch; reran
  `test_per_nick_lock_bounds_waiters_and_other_nicks_are_unaffected` and
  `test_double_submitted_correct_login_still_works` → `2 passed in 2.00s`.

##### QA (closing fixes, real output)

- `uv run pytest -q tests/test_accounts.py tests/test_accounts_api.py tests/test_actor_guard.py tests/test_public_mode.py tests/test_network_game.py tests/test_tickets.py` → `507 passed in 87.56s`
- `uv run ruff check src/api/accounts.py tests/test_accounts.py tests/test_accounts_api.py` → `Ruff: No issues found`
- `uv run mypy src/api/accounts.py tests/test_accounts.py tests/test_accounts_api.py` → `Success: no issues found in 3 source files`
- Skipped: full suite / `tests/engine/` (per instructions), frontend QA (no frontend files). No commit.
