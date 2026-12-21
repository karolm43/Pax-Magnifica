---
id: T-0831
title: Public mode - a request arriving through a tunnel on loopback is never the host
status: done
owner: builder
scope: backend
created: 2026-12-21
---

## Goal

When the host exposes the game through a tunnel (Tailscale Funnel today, Cloudflare Tunnel later), a stranger who
opens the public address gets no host rights and no seat - only what a valid token or, later, a logged-in account
gives them. Local play (`start.cmd`, the exe, LAN) keeps working exactly as today.

## Context

- Plan: `docs/plans/online-beta.md` (Implementation decision 1, Testing seams "Identity"). Online beta block,
  first ticket - nothing is exposed before it is committed.
- The hole: `src/api/app.py:182-193` `_is_local` treats any loopback peer (or the last `X-Forwarded-For` entry)
  as the host's own computer. A tunnel daemon (`tailscaled`, `cloudflared`) connects from `127.0.0.1`, and Funnel /
  Cloudflare may or may not add `X-Forwarded-For`, so remote visitors look local. `SeatRegistry.resolve`
  (`src/api/seats.py:279-328`) then returns the host identity for any tokenless local request (`:325`).
- Fix direction: an explicit **public mode** switch, not header sniffing. In public mode no request is "local":
  `local=False` for every request and every WebSocket, whatever the peer address or headers. Host rights come only
  from the host token now (and from the admin account after T-0832).
- CLI flags live in `src/api/__main__.py:154-180`; `create_app(...)` signature at `src/api/app.py:208`.
  `CUSTODIAN_HOST_TOKEN` pins the host token (`__main__.py:220`) - public mode needs it so the host can still
  open its own link.
- Public mode implies network mode (`--network`): every non-public route needs a token.
- Guards: `tests/test_actor_guard.py` stays green (no new mutating route).

## Steps

1. `src/api/app.py` - `create_app(..., public: bool = False)`; when `public` is true `_is_local` is never consulted:
   HTTP middleware (`_seat_identity`, ~`:413-465`) and the WebSocket handler (~`:619-633`) pass `local=False`.
   Expose the flag on the app context so `/network/me` can report it.
2. `src/api/__main__.py` - `--public` flag: sets network mode, passes `public=True`, refuses to start without a host
   token (generate one and print the host link, as network mode does today).
3. `+tests/test_public_mode.py` - regression first (red on `main`): a loopback request with no token, with a
   spoofed `X-Forwarded-For: 127.0.0.1`, and a WebSocket with no token are all refused (401/403) in public mode;
   the host token still gets the host identity; without `--public` the old behaviour (loopback = host) holds.

## Done when

- Observable behaviour: in public mode a tokenless visitor on loopback is refused; the host link still works; local
  play without `--public` is unchanged.
- Test: `tests/test_public_mode.py` fails on `main` before the change (record it in `## Result`) and passes after.
- Guard: `tests/test_network_game.py`, `tests/test_actor_guard.py` stay green.

## QA

```bash
uv run pytest -q tests/test_public_mode.py tests/test_network_game.py tests/test_actor_guard.py tests/test_bundle.py
uv run ruff check src/api/app.py src/api/__main__.py tests/test_public_mode.py
uv run mypy src/api/app.py src/api/__main__.py tests/test_public_mode.py
```

## Out of scope

- Accounts, sessions, login (T-0832).
- Tunnel scripts (T-0842).
- Changing `_is_local` behaviour outside public mode.

## Result

### Changed files

- `src/api/app.py` - `create_app(..., public: bool = False)`; public mode implies network mode;
  HTTP `_seat_identity` and `/ws` pass `local=False` without consulting `_is_local`;
  `app.state.public` exposes the flag.
- `src/api/__main__.py` - `--public` flag implies `--network`, passes `public=True`, and prints
  `[public] Host link: http://localhost:<port>/?token=<token>` (pinned `CUSTODIAN_HOST_TOKEN`
  or the generated seat-registry host token).
- `+tests/test_public_mode.py` - regression tests for public mode, the host token, non-public
  loopback behaviour, local mode, and the CLI flag/host link.
- `docs/tickets/T-0831-public-mode-loopback-is-not-host.md` - status and result.

### QA

- `uv run pytest -q tests/test_public_mode.py` - **10 passed**. On `main` before the change:
  1 passed, 4 failed, 5 errors (`TypeError: create_app() got an unexpected keyword argument
  'public'`; missing `public` on argparse Namespace and `app.state`).
- `uv run pytest -q tests/test_public_mode.py tests/test_network_game.py tests/test_actor_guard.py tests/test_bundle.py`
  - **434 passed**.
- `uv run ruff check src/api/app.py src/api/__main__.py tests/test_public_mode.py` -
  **No issues found**.
- `uv run mypy src/api/app.py src/api/__main__.py tests/test_public_mode.py` -
  **No issues found**.
- Skipped: full backend suite (per ticket instruction) and frontend QA (no frontend changes).

### Anti-vacuity

Temporarily reverted `local = not public and _is_local(...)` in both `_seat_identity` and `/ws`,
and removed the public host-link print, then ran `tests/test_public_mode.py`:
- `test_public_mode_implies_network_mode` at `tests/test_public_mode.py:55:`
  `assert (True, True, True) == (True, False, False)`.
- `test_tokenless_loopback_is_refused_in_public_mode` at `tests/test_public_mode.py:59:`
  `AssertionError: assert 200 == 401`.
- `test_spoofed_forwarded_for_is_refused_in_public_mode` at `tests/test_public_mode.py:64:`
  `AssertionError: assert 200 == 401`.
- `test_websocket_without_token_is_refused_in_public_mode` at `tests/test_public_mode.py:70:`
  `Failed: DID NOT RAISE WebSocketDisconnect`.
- `test_public_cli_generates_a_host_token_and_prints_the_link` at `tests/test_public_mode.py:143:`
  and `test_public_cli_uses_the_pinned_host_token` at `:165:` - host link missing from stdout.
Restored the production change; all 10 tests passed again.

### Open questions / notes

- Step 1 says "Expose the flag on the app context so `/network/me` can report it." Because
  `src/api/context.py` and `src/api/routers/network.py` were out of scope, the flag is exposed
  as `app.state.public`; `/network/me` does not yet include it. A follow-up touching
  `network.py` should add `public` to `NetworkMe` from `request.app.state.public` (T-0837
  depends on that report).

### Attempt 2

Owns/Result (extended scope):

- `src/api/seats.py` - minimal hunk: `SeatRegistry(..., public: bool = False)`; `load`
  keeps `network` on in public mode (`self.public or ...`); `set_network(False)` is a no-op
  in public mode so `POST /lobby/close` can never lock the host out (smaller route-free fix;
  `src/api/routers/network.py` was not touched).
- `src/api/app.py` - passes `public=public` into `SeatRegistry`.
- `src/api/__main__.py` - dropped the redundant `or public` from the `network=` argument
  (`create_app` already applies it).
- `tests/test_public_mode.py` - added public-mode `/lobby/close` regression (host token still
  host, tokenless loopback and spoofed XFF still 401, `/lobby/open` still works); added
  HostOnly coverage (`GET /network/seats`, `POST /lobby/open` tokenless + spoofed XFF -> 401);
  collapsed the two CLI host-link tests into one parametrized test.
- `docs/tickets/T-0831-public-mode-loopback-is-not-host.md` - Attempt 2.

QA:

- `uv run pytest -q tests/test_public_mode.py` - **13 passed** (before the fix the new
  close-lobby test failed at `tests/test_public_mode.py:97` with `assert False is True`:
  `SeatRegistry.network` was turned off by `/lobby/close`).
- `uv run pytest -q tests/test_public_mode.py tests/test_network_game.py tests/test_actor_guard.py tests/test_bundle.py`
  - **437 passed**.
- `uv run ruff check src/api/app.py src/api/__main__.py src/api/seats.py tests/test_public_mode.py`
  - **No issues found**.
- `uv run mypy src/api/app.py src/api/__main__.py src/api/seats.py tests/test_public_mode.py`
  - **No issues found**.

Anti-vacuity (new fix): temporarily removed the `if self.public and not enabled: return`
guard in `SeatRegistry.set_network`; `test_public_mode_close_lobby_keeps_host_access` failed
at `tests/test_public_mode.py:97` (`assert False is True`, `SeatRegistry.network` false).
Restored the guard; all 13 tests passed again.

`/network/me` reporting `public` remains for T-0837 (noted above).
