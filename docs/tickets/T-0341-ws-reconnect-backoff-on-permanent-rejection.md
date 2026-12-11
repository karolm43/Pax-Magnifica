---
id: T-0341
title: Back off WebSocket reconnect on permanent seat rejection (4401)
status: done
owner: builder
scope: frontend
created: 2026-12-11
---

## Goal

When the backend permanently rejects a seat socket (close code 4401 - token rotation, kick, new
lobby/save-load), the browser stops hammering the `/bot/ws` upgrade every 2 seconds forever; a
transient drop still reconnects quickly and resyncs state exactly as today.

## Context

- Investigated 2026-12-11 (Muse Ember explore on the vite ws proxy error): the client reconnects on
  a fixed timer and ignores the close code, so a permanently rejected seat retries every 2 s
  indefinitely, each attempt re-running the proxy upgrade (and feeding T-0340-style log lines).
- Client today: `frontend/src/domains/network/useBackendPush.ts:23` `RECONNECT_MS = 2000`;
  `:88-93` `onclose` unconditionally schedules `setTimeout(connect, RECONNECT_MS)` (guarded only by
  the `closed` flag), close `event.code` never read; `:81-85` resync on open invalidates all active
  queries; no `onerror` handler (browser fires `close` after `error` - sufficient).
- Backend side of 4401: `src/api/connection_manager.py:78-92` closes stale sockets with code 4401,
  triggered from HTTP middleware `src/api/app.py:511-517`; token check at `app.py:525-527`.
- Existing coverage to extend: `frontend/src/domains/network/useBackendPush.test.ts:69-94`
  (reconnect + resync cases exist).
- Fallback stays: HTTP polling every 2 s while the socket is down
  (`frontend/src/api/usePlayerData.ts:43`, `pushStatus.ts:4`) - backoff must not remove that.

## Steps

1. `frontend/src/domains/network/useBackendPush.ts` - read `event.code` in `onclose`: on 4401 use a
   long/stopped retry (e.g. a capped exponential backoff reaching tens of seconds, not a hard stop, so
   a re-issued seat token still recovers without a page reload); on any other close keep today's
   fast 2 s first retry; reset the backoff on successful `onopen`. Keep the `closed`-flag unmount
   semantics and the on-open query invalidation unchanged.
2. `frontend/src/domains/network/useBackendPush.test.ts` - add cases: 4401 schedules a long/capped
   retry (and retries keep backing off, not every 2 s); a normal close retries at 2 s; a successful
   open resets the delay; unmount cancels pending retries (existing cases stay green).

## Done when

- Tests prove: transient close -> 2 s retry; 4401 -> backed-off retry (never a plain 2 s loop);
  reconnect success -> state resync (existing assertion) and backoff reset.
- Pulling a seat away (backend closes 4401) no longer produces a steady 2 s stream of upgrade
  attempts in the dev console; in-game play is unchanged while the socket is healthy.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/network
npx vitest --run src/domains/network
```

## Out of scope

- Vite proxy log filtering (T-0340); backend close codes or seat logic in `src/api/`.
- Adding a client ping/watchdog: liveness today relies on uvicorn defaults
  (`src/api/__main__.py:260` sets no `ws_ping_interval`) - a liveness redesign is its own ticket if
  the user ever sees socket flapping during stable play.

## Result

- Changed files: `frontend/src/domains/network/useBackendPush.ts`,
  `frontend/src/domains/network/useBackendPush.test.ts`, this ticket. Nothing else.
- Backoff schedule chosen: non-4401 closes retry after 2 s (unchanged). On close code 4401 the delay
  is 10 s, then doubles per consecutive 4401 (20 s, 40 s) capped at 60 s, repeating at 60 s - never a
  hard stop, so a re-issued seat token recovers without a page reload (HTTP polling fallback untouched).
  A successful `onopen` resets the next 4401 delay to 10 s; `closed`-flag unmount semantics and the
  on-open invalidate-all-active-queries resync are unchanged.
- Test cases added/extended in `useBackendPush.test.ts` (fake timers, existing style;
  `FakeWebSocket.onclose` now receives a `CloseEvent`):
  transient (1006) close retries at exactly 2 s and not before; 4401 sequence 10 s -> 20 s -> 40 s ->
  60 s -> 60 s with no retry at 2 s; a successful open resets the delay to 10 s and still invalidates
  active queries (existing presence/resync case stays green); unmount cancels a pending backed-off
  retry (no new socket after 180 s).
- QA (exact ticket commands; run via `cmd /c` because PowerShell 5.1 has no `&&`):
  `npx tsc --noEmit -p tsconfig.app.json` - clean; `npx eslint src/domains/network` - clean;
  `npx vitest --run src/domains/network` - 8 files, 37 tests passed (run twice: before and after the
  anti-vacuity restore, identical result). Skipped: none of the ticket QA commands.
- No backend, proxy, or polling changes (out of scope respected).

### Anti-vacuity

- Temporarily disabled the 4401 branch in `useBackendPush.ts` (edited only that file, no git):
  `npx vitest --run src/domains/network/useBackendPush.test.ts` - 2 failed, 5 passed.
  Failing assertions: "backs off exponentially (capped) on 4401..." at
  `expect(FakeWebSocket.instances).toHaveLength(1)` after 2000 ms got length 2 (plain 2 s loop);
  "resets the 4401 backoff on a successful open" at `toHaveLength(2)` after 19_999 ms got length 3.
- Restored the branch and re-ran the full QA chain above - all green (37/37).
