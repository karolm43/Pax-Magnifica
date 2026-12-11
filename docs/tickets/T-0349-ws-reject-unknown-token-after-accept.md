---
id: T-0349
title: WebSocket rejects an unknown seat token with a real 4401 close so the client backoff works
status: done
owner: builder
scope: backend
created: 2026-12-11
---

## Goal

A browser holding a stale or rotated seat token stops hammering the server every 2 seconds. Today the server
refuses the socket before accepting it, so the browser never receives code 4401 - it sees 1006 and keeps the
fast reconnect loop that T-0341 was written to stop.

## Context

- Found by the Opus review 2026-12-11 of `83be8b8d` (T-0341). Ticket T-0341 done-when: "no longer produces a
  steady 2 s stream" - not met in a real browser; its unit tests mock the close code.
- Server: `src/api/app.py:519-527` - `ws_state` calls `websocket.close(code=4401)` when
  `seats.resolve(...)` returns `None`, BEFORE `accept()`. Under ASGI a close before accept is sent as an HTTP 403
  handshake failure; browsers report close code 1006. 4401 reaches the client only from the after-accept path
  `src/api/connection_manager.py:91` (revalidation of a rotated/kicked seat).
- Client: `frontend/src/domains/network/useBackendPush.ts:100-105` - 4401 -> long backoff, anything else -> 2 s
  retry. Leave the client alone (T-0343 owns `useBackendPush.ts`); the server fix makes the real code arrive.
- Tests: `tests/test_ws_revalidate.py` (TestClient websocket precedent, e.g. `:154`
  `test_rotating_a_seat_token_closes_the_open_socket_in_the_app`).
- Actor guard unaffected (no new route).

## Steps

1. `src/api/app.py` `ws_state` - for an unknown token: `await websocket.accept()` then
   `await websocket.close(code=4401)`; send nothing else (no state envelope, no presence) before the close.
2. `tests/test_ws_revalidate.py` - new test: connecting with an unknown token through `TestClient.websocket_connect`
   receives a close with code 4401 (assert via `WebSocketDisconnect.code`), and no state message precedes it.

## Done when

- The new test proves the client-visible close code is 4401; existing ws tests green.

## QA

```bash
uv run pytest -q tests/test_ws_revalidate.py tests/test_actor_guard.py
uv run ruff check src/api/app.py tests/test_ws_revalidate.py
uv run mypy src/api/app.py tests/test_ws_revalidate.py
```

## Out of scope

- Frontend backoff logic (T-0341 done, T-0343 open on the same file); dev lag (T-0343).

## Result

- `src/api/app.py` (`ws_state` only): an unknown seat token now gets `await websocket.accept()`
  then `await websocket.close(code=4401)`, with nothing sent before the close. A close before
  accept is an HTTP handshake failure, so a browser saw 1006 instead of the 4401 backoff code.
- `tests/test_ws_revalidate.py`: two new tests using a remote `X-Forwarded-For` header
  (non-local, so `seats.resolve` returns `None` rather than the host identity):
  `test_unknown_seat_token_is_rejected_with_4401_after_accept` (TestClient: `WebSocketDisconnect.code == 4401`,
  and the first `receive_json()` disconnects — no state envelope precedes it) and
  `test_unknown_token_accept_precedes_the_4401_close_at_asgi_level` (raw ASGI: sent messages are
  exactly `websocket.accept` then `websocket.close` with code 4401).

### Anti-vacuity

The TestClient test alone passes even against the old code (`TestClient` preserves 4401 for a
pre-accept close, unlike uvicorn/a browser), so the ASGI-ordering test carries the proof. It was
written and run BEFORE the production fix:

- Failing run (old code): `uv run pytest -q tests/test_ws_revalidate.py -k "unknown"` ->
  `1 failed, 1 passed, 6 deselected`. Failing assertion (test_ws_revalidate.py:222):
  `assert ['websocket.close'] == ['websocket.accept', 'websocket.close']` (`AssertionError`).
- Green run (after the fix): same command -> `2 passed, 6 deselected`.

### QA

- `uv run pytest -q tests/test_ws_revalidate.py tests/test_actor_guard.py` -> 342 passed.
- `uv run ruff check src/api/app.py tests/test_ws_revalidate.py` -> no issues.
- `uv run mypy src/api/app.py tests/test_ws_revalidate.py` -> success, no issues.
- Extra neighbour check: `tests/test_network_game.py::test_websocket_requires_token_and_sends_own_projection` -> passed.
- Skipped: full suite (out of ticket scope; only `ws_state`'s reject path changed).

No commit (orchestrator owns it). Other builders' uncommitted files in the tree were not touched.
