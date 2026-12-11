---
id: T-0340
title: Silence expected ECONNABORTED teardown noise in the Vite ws proxy
status: done
owner: builder
scope: frontend
created: 2026-12-11
---

## Goal

During a normal game the dev console stops printing `[vite] ws proxy error: Error: write ECONNABORTED`
stack traces when a browser socket closes (tab close/refresh, HMR reload, backend restart) - the
proxy keeps logging real proxy failures, and nothing else about proxying changes.

## Context

- User report 2026-12-11: `[vite] ws proxy error: Error: write ECONNABORTED` plus
  `[vite] ws proxy socket error:` while playing; worried it means lost state. Director investigation
  (Muse Ember explore, 2026-12-11): verdict benign dev-only noise - see evidence below; this ticket
  is cosmetic log hygiene only, not a game-behaviour fix.
- Proxy config today: `frontend/vite.config.ts:19` backend target default `http://127.0.0.1:8000`;
  `:64-72` the `/bot` entry (`ws: true`, rewrite `/bot` -> ``); `:74-78` `/static`. No `configure`
  hook, no timeouts, no custom logger anywhere in the file - both lines come from Vite 7.3.7's
  built-in http-proxy handlers (`frontend/package.json:57`).
- Why it is benign: the WS is a push-only "something changed" signal, never the state
  (`frontend/src/domains/network/useBackendPush.ts:4-6`); the client auto-reconnects after 2 s
  (`useBackendPush.ts:23,88-93`), invalidates all active queries on open (`:81-85`), and HTTP polling
  covers a dead socket (`frontend/src/api/usePlayerData.ts:43`, `pushStatus.ts:4`); authoritative
  state is backend memory + SQLite `saves/game.db` (`src/api/__main__.py:16-18`). Expected aborts:
  unmount/tab close (`useBackendPush.ts:97-104`), StrictMode double-mount, seat revalidation close
  4401 (`src/api/connection_manager.py:78-92`), and the startup port-kill
  (`src/api/__main__.py:90-109`).
- Implementation trap to verify empirically: Vite installs its own proxy `error` listener before a
  user `configure` hook runs, so a `configure(proxy).on("error", ...)` filter alone may not stop the
  built-in `logger.error` line. If adding a listener does not remove the spam in the manual check
  below, filter at the logger level instead (a `customLogger`/logger wrapper in the same file that
  drops messages containing `ECONNABORTED`, `ECONNRESET` or `EPIPE` and forwards everything else).
  Ship whichever mechanism demonstrably silences the teardown lines; do not ship both blindly.

## Steps

1. `frontend/vite.config.ts` - in the `/bot` proxy entry (`:64-72`) add the empirically-verified
   filter for expected teardown codes (`ECONNABORTED`, `ECONNRESET`, `EPIPE`); no change to target,
   rewrite, `ws` or `xfwd`; behaviour otherwise identical.
2. No backend or client change (reconnect/resync/poll are already correct - T-0341 owns the separate
   reconnect-backoff gap in the client).

## Done when

- Manual check: start backend + `npm run dev`, open the game, close the tab, reopen it, then restart
  the backend - no `ws proxy error` / `ws proxy socket error` stack traces for those teardowns.
- A deliberately broken proxy target (backend stopped before first load) still surfaces a visible
  proxy error in the Vite console (filter must not swallow everything).
- `npm run build` passes (the config loads and bundles).

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npm run build
```

## Out of scope

- Backend WS handling, `connection_manager.py`, `src/api/__main__.py` port-kill behaviour.
- Client reconnect logic (`useBackendPush.ts`) - T-0341.
- The packaged build (`src/api/bundle.py` serves `/bot` without Vite; unaffected).

## Result

- Changed files: `frontend/vite.config.ts` only (+ this ticket). Proxy entries (`/bot`, `/static`)
  untouched — target, rewrite, `ws`, `xfwd` unchanged; no backend/client file touched
  (`useBackendPush.ts` shows as modified in the tree from the parallel T-0341 lane, not this ticket).
- Mechanism chosen: **logger-level filter** (`customLogger`), not a proxy `error` listener.
  Why: verified in the installed Vite 7.3.7 source (`node_modules/vite/dist/node/chunks/config.js`,
  `server/middlewares/proxy.ts`): `opts.configure(proxy, opts)` runs first, then Vite attaches its
  own `proxy.on("error", ...)` and `proxyReqWs` socket-`error` listeners that call
  `config.logger.error(...)`. An extra user listener cannot suppress those (EventEmitter invokes
  every listener), so a `configure` hook alone would not stop the built-in log lines. The wrapper
  delegates to `createLogger()` and drops only `error` calls whose message matches
  `ws proxy (socket )?error` AND whose error code/message/stack contains a teardown code.
- Codes filtered: `ECONNABORTED`, `ECONNRESET`, `EPIPE` (matched against `err.code`, `err.message`,
  `err.stack` and the log message). Everything else — including `ECONNREFUSED` — is forwarded
  unchanged. `hasWarned` is delegated via getter/setter so the spread wrapper stays faithful.
- Manual check (honest scope): NOT the literal browser tab-close/reopen + real-backend restart
  from `## Done when`. Instead a live dev-server probe was run in this environment: `vite.createServer`
  loading the real `frontend/vite.config.ts`, a synthetic WS backend, and clients that terminate
  abruptly mid-stream (backend keeps sending, then destroys its socket). Baseline (no fix): 10 proxy
  lines over 6 rounds — both `ws proxy error:` and `ws proxy socket error:` with `ECONNRESET`
  (write/read), the same family as the reported `write ECONNABORTED` (the literal ECONNABORTED
  variant was not reproduced; it is in the filter list and matched by code/message/stack).
  With the fix: 0 proxy lines. Backend-down mode (no backend listening): 2 `ws proxy error:
  connect ECONNREFUSED` lines still surfaced. Probe script lived in the temp dir and was deleted;
  it is not part of the repo.
- QA (exact ticket commands, run in `frontend/`; PowerShell here has no `&&`, so run as two steps):
  - `npx tsc --noEmit -p tsconfig.app.json` — exit 0 ("TypeScript: No errors found").
  - `npm run build` — exit 0 (`✓ built in 2m 13s`; pre-existing chunk-size warning only).
  - Extra (config file is not covered by `tsconfig.app.json`): `npx eslint vite.config.ts` — exit 0;
    `npx tsc --noEmit -p tsconfig.node.json` — exit 0.
- Skipped: literal browser manual check (tab close/reopen, real backend restart) — replaced by the
  live dev-server probe above; no backend/frontend test suites run (cosmetic dev-config change).
- Open questions: none.

### Anti-vacuity

- Probe (temporary script, since deleted): `teardown2` mode asserts 0 teardown proxy lines;
  `down` mode asserts ECONNREFUSED still logs.
- Failing run (filter temporarily disabled by editing `frontend/vite.config.ts`, then restored):
  `VERDICT mode=teardown2 teardown=10 refused=0` — i.e. the `teardown=0` expectation fails without
  the change (10 lines: `ws proxy error:` / `ws proxy socket error:` ECONNRESET stacks).
- Green runs (filter restored): `VERDICT mode=teardown2 teardown=0 refused=0` and
  `VERDICT mode=down teardown=0 refused=2` (real failure still surfaces).
