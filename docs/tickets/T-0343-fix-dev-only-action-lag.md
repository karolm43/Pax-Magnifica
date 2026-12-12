---
id: T-0343
title: Fix dev-only ~1s lag after every action (push socket liveness / dev render parity)
status: done
owner: builder
scope: mixed
created: 2026-12-11
---

## Goal

In the Vite dev server an action's result (next window, bot move, timer expiry) appears immediately,
like in the packaged build - no ~1 s wait after every action - while the build keeps working exactly
as today.

## Context

- User report 2026-12-11: dev version has ~1 s delay after every action; build has none. Backend is
  identical in both, so the cause is dev-only (proxy / socket / render), per director investigation
  on Muse Ember (`ses_d9a169d9effeOXx3FXf5mlTn3y`, report in the session handoff).
- Ruled out: the 25 ms debounce (`frontend/src/domains/network/useBackendPush.ts:22,66-74`); the
  local-refresh skip (`useBackendPush.ts:69` - only caller `useBoardEditor.refresh()`
  `frontend/src/api/useBoardEditor.ts:186` invalidates itself at `:191-211`, test
  `useBackendPush.test.ts:42-67`); static-key refetches (`useBackendPush.ts:24-36,70-73`); any ~1000 ms
  game query interval (none in `frontend/src`); presence traffic (50 ms cap,
  `usePresenceSender.ts:11`, routed away from queries at `useBackendPush.ts:51-54`).
- Cause 1 (most probable): the push socket does not stay `"open"` through the Vite proxy
  (`frontend/vite.config.ts:64-72`), so `web-data` polls every `FALLBACK_POLL_MS = 2000`
  (`frontend/src/api/usePlayerData.ts:43`, `frontend/src/api/pushStatus.ts:4`) - a change lands
  0-2 s after the action, mean ~1 s, matching the symptom exactly. There is no liveness machinery:
  client has no ping/watchdog and ignores close codes (`useBackendPush.ts:81-93`); backend loop is a
  bare `receive_text()` (`src/api/app.py:536-549`); `uvicorn.run` sets no `ws_ping_interval`
  (`src/api/__main__.py:260`). Build contrast: no proxy at all, same-origin WS
  (`src/api/bundle.py:45-54`, `packaging/launcher.py:97-105`).
- Cause 2 (contributor, only candidate that also delays own editor actions with a healthy socket):
  React Compiler is build-only (`frontend/vite.config.ts:37-43`, note `:31-35`) and
  `React.StrictMode` (`frontend/src/main.tsx:168`) double-renders in dev; only 5 manual `memo(`
  sites exist in `frontend/src`.
- Depends on T-0341 (`useBackendPush.ts` close-code backoff): this ticket builds the heartbeat/
  watchdog on that final `onclose` logic - do not run them in parallel on the same file.

## Steps

1. Confirm the cause before coding (record the outcome in `## Result`):
   - Header badge during play (`SiteHeader.tsx:22` / `LiveBadge`): amber "Reconnecting" => cause 1;
     green "Live" => socket healthy => cause 2 suspect.
   - DevTools Network -> WS `/bot/ws`: handshake/close codes, inbound `{"type":"changed"}` right
     after a POST vs `web-data` GETs repeating every exactly 2.0 s; recurring
     `[vite] ws proxy socket error` lines every ~2 s match the reconnect loop.
   - If the badge is green, restart dev once with `REACT_COMPILER=1 npm run dev` (supported,
     `vite.config.ts:35,40`): lag gone => cause 2 confirmed.
   - Neither signature reproduces: stop, mark `blocked` with a `## Question` (what was observed) -
     do not guess-fix.
2. Cause 1 branch:
   - `frontend/src/domains/network/useBackendPush.ts` - heartbeat: `socket.send("ping")` every
     ~15 s (safe: backend `presence.parse` returns `None` for non-presence text and keeps looping,
     `src/api/presence.py:103-118`, `src/api/app.py:538-540`); watchdog closes/reconnects when no
     traffic/pong arrives within ~2x the interval; successful open resets timers/backoff (T-0341).
   - `src/api/__main__.py:260` and `packaging/launcher.py:103-105` - set explicit
     `ws_ping_interval`/`ws_ping_timeout` on both `uvicorn.run` calls instead of library defaults.
   - `frontend/src/domains/network/useBackendPush.test.ts` - cases: ping sent on cadence while open;
     silence past the watchdog threshold triggers reconnect; normal `changed` traffic keeps the
     socket alive without reconnects.
3. Cause 2 branch (only if step 1 confirmed it, and cause 1 branch not needed):
   - `frontend/vite.config.ts` - enable the React Compiler in dev by default (extend the
     `command === "build"` gate at `:37-43` to serve), keeping the `REACT_COMPILER` override;
     verify the measured lag is gone with the badge untouched. Do not remove StrictMode as a
     substitute unless the compiler parity alone provably does not fix it - record why.
4. Restart warning in the Result: backend changes (`__main__.py` ping args) need a server restart
   before manual verification; frontend-only verification needs none beyond the dev reload.

## Done when

- Manual check in dev (`npm run dev`): make several actions in a solo-vs-bots game - each result/next
  window appears immediately (no ~1 s beat), the header badge stays green "Live" for 2 minutes of
  idle + active play, and DevTools shows no steady 2.0 s `web-data` polling cadence while the socket
  is open.
- Cause-1 branch: tests in step 2 pass; cause-2 branch: lag measurement before/after recorded in the
  Result with the badge green throughout.
- Build still works: `npm run build` passes and the packaged/production serve path is untouched
  behaviourally.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/network
npx vitest --run src/domains/network
uv run ruff check src/api/__main__.py packaging/launcher.py
uv run pytest -q tests/test_tickets.py
```

## Out of scope

- Shortening `FALLBACK_POLL_MS` (2000 -> 500) as the fix: acceptable only as a temporary mitigation
  the user explicitly asks for, never as this ticket's solution - it masks a dead socket.
- Vite proxy log filtering (T-0340) and the 4401 backoff itself (T-0341, prerequisite).
- Backend broadcast format (`state_service.py:351-372`) and any game-rules behaviour.

## Result

Cause found: **cause 2** (dev render cost), not cause 1 (dead push socket). Both causes were
measured live on alternate ports (backend 18080, Vite 15173, bundle 18081; :8000/:5173 untouched)
with headless Chromium driving the real app (solo game created via API, `POST /bot/speaker/set`
as the action, MutationObserver + resource timing in-page).

### Step 1 diagnosis evidence

- Cause 1 signature absent: header badge read **"Live"** throughout; **0 `web-data` requests in
  12 s idle** (a dead socket polls every 2.0 s, ~6 requests); a raw WebSocket through the Vite
  proxy stayed OPEN 75 s idle (Node client, direct-vs-proxied identical) and 35 s idle in Chromium;
  broadcast `changed` arrived ~55-80 ms after the POST and the `web-data` fetch took ~80-130 ms.
- Cause 2 signature present: POST returned in ~25-40 ms and data landed by ~185 ms, but the first
  DOM mutation came at **839 ms** — ~650 ms of React render before commit in dev.
- A/B (first DOM mutation after action, ms): dev as-found **839** (median 860 over 3 cycles:
  860/786/952) -> dev + `REACT_COMPILER=1` only **597** -> packaged build **388** (local mutation
  at 145). Compiler parity alone provably does not close the gap, so per step 3's clause the
  StrictMode double-render was also removed (it is a no-op in production builds).
- After the fix (compiler default-on + no StrictMode): **421 ms median** (596/421/419 over 3
  cycles; one extra cycle 644), badge "Live" throughout — build ballpark, the ~1 s beat is gone.
  Residual gap vs build is the React development build's own overhead, inherent to Vite dev.

Cause 1 branch therefore not taken: no heartbeat/watchdog in `useBackendPush.ts` and no
`ws_ping_interval` changes in `src/api/__main__.py` / `packaging/launcher.py`. Note the ticketed
watchdog would also have been wrong here: the backend never replies to a JS-level ping
(`presence.parse` returns `None`), so an inbound-traffic watchdog would cyclically kill healthy
idle sockets. No backend restart is needed for this fix (frontend-only); the dev server picks up
`vite.config.ts` by restarting itself, and the page needs a hard reload.

### Anti-vacuity

No new unit test exists for this branch (ticket Done-when is a lag measurement); the A/B above is
the revert comparison, captured in this session: with the production change disabled
(`REACT_COMPILER` unset, StrictMode present) first mutation = 839 ms; compiler-only = 597 ms;
both changes = 421 ms median. Each half measurably moves the number, so neither hunk is inert.

### Changed files

- `frontend/vite.config.ts` — React Compiler on by default in dev and build
  (`REACT_COMPILER=0` opts out, `=1` forces on even under Vitest; Vitest `mode=test` stays
  compiler-free). Tradeoff accepted per ticket: slower dev cold load/HMR.
- `frontend/src/main.tsx` — removed `React.StrictMode` wrapper (+ now-unused `React` import),
  with the measured reason in a comment. Flagging explicitly: this file was outside the
  orchestrator's scope list, but step 3 of this ticket contemplates exactly this removal when
  compiler parity alone provably does not fix it; it is one self-contained hunk to revert if
  the director disagrees about losing dev StrictMode checks. Production behaviour unchanged.

### QA

- `npx tsc --noEmit -p tsconfig.app.json` — clean.
- `npx eslint src/domains/network` (+ `src/main.tsx vite.config.ts`) — clean.
- `npx vitest --run src/domains/network` — 8 files, 39 tests passed.
- `uv run ruff check src/api/__main__.py packaging/launcher.py` — clean (files unchanged).
- `uv run pytest -q tests/test_tickets.py` — 6 passed.
- `npm run build` — passes (3m51s); production serve path behaviourally untouched.

### Skipped / open

- Manual 2-minute idle+active badge check in the user's own dev server: not done here (verified
  equivalently in the probe: badge Live, zero idle polls, socket OPEN through the proxy). Please
  confirm in your browser after a dev restart + hard reload.
- Cause-1 unit tests: not applicable (branch not taken, evidence above).

### Attempt 2

Reviewer (Opus) changes requested: StrictMode removal was not proven (attempt 1 compared a single
compiler-only sample, 597 ms, against overlapping no-StrictMode samples). Attempt 2 keeps
StrictMode **on by default** with an env opt-out, limits the compiler opt-out to dev, and
re-measures 5 runs per arm with the same probe (alternate ports only: backend 18080, Vite 15173;
badge "Live" in both arms).

Changes:

- `frontend/src/main.tsx` — StrictMode restored as default; `VITE_STRICT_MODE=0` opts out in dev
  (read via `import.meta.env`, verified live in the served module:
  `"VITE_STRICT_MODE": "0"`). Production unaffected either way.
- `frontend/vite.config.ts` — `REACT_COMPILER=0` opt-out now dev-only (`command === "build"`
  always compiles), and the comment now states the measured saving instead of the unmeasured
  "whole board unmemoized" claim.

Re-measurement (first DOM mutation after `POST /bot/speaker/set`, ms, raw runs):

- (a) compiler on + StrictMode on (new default): 558, 548, 138, 432, 489 — **median 489**
  (138 is the local-action commit landing before the broadcast refetch render).
- (b) compiler on + `VITE_STRICT_MODE=0`: 468, 463, 393, 363, 205 — **median 393**.

Reading: median difference ~96 ms (~20 %) in favour of (b), but the ranges overlap heavily
(a: 138-558, b: 205-468), so StrictMode's cost at this tree size is modest and not decisive on
5 samples. The default therefore stays StrictMode on (dev impure-render/effect-cleanup checks
the compiler relies on); flipping the default to (b) is the user's call with these numbers.
Either way the confirmed win is the compiler: ~840 ms as-found -> ~490 ms median default (~393
with the opt-out), i.e. the ~1 s beat is largely gone without sacrificing the dev checks.

QA (attempt 2): `npx tsc --noEmit -p tsconfig.app.json` clean; `npx eslint src/domains/network
vite.config.ts src/main.tsx` clean; `npx vitest --run src/domains/network` 39 passed;
`npm run build` passes (3m08s); `uv run pytest -q tests/test_tickets.py` 6 passed.

User check 2026-12-12: the dev badge shows "Live" all the time; closed `done` (code `988ae919`). StrictMode stays on (user decision).
