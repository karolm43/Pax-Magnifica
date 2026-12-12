---
id: T-0445
title: Playtest harness closes the finished setup screen and records which requests fail (422/404)
status: open
owner: builder
scope: frontend
created: 2026-12-12
---

## Goal

The agent playtest (T-0345) photographs the real game table for every game, never hundreds of identical
"Public objectives / Begin the Strategy Phase" frames, and every console "Failed to load resource" error in a
sidecar says which request failed (method, URL, status, server `detail`), so the director can ticket the 422s.

## Context

- Symptom (T-0345 partial run 2026-12-12, `docs/handoff/ACTIVE.md`): official-4p has 603 identical frames
  `fuzz_reports/playtest/official-4p/000005..001265.png` (all 1658607 bytes) and pax-3p 268 (`000007..000619`)
  showing the setup screen, while the sidecars show the engine moving on (e.g. `official-4p/000400.json`:
  phase ACTION, round 3). official-6p / pax-6p look normal.
- Root cause (director, read in code): `frontend/src/domains/setup/GameSetupOverlay.tsx:76-79` sets
  `revealedByUs` once the viewer sees `setup.stage === "OBJECTIVES"`; after the backend clears `setup`,
  `finished = !setup && revealedByUs` (`:92`) keeps the overlay up as a "show the revealed cards" screen until
  someone clicks **Begin the Strategy Phase** (`:293-304`, `setDismissed(true)`). A human always clicks it. The
  harness (`frontend/e2e/audit/playtest.playtest.ts:184-196`) only clicks the intro "Skip" and never this button.
  Whether the viewer caught the OBJECTIVES stage is a race with the bots (that is why the 6p games escaped).
  This is harness-only: product behaviour stays as is (the user sees the revealed cards and clicks on).
- 422 errors: the smoke run had 63 of 118 shots with
  `console: Failed to load resource: the server responded with a status of 422 (Unprocessable Content)`, plus one
  404; the browser console text has no URL. Errors are collected by `watchErrors`
  (`frontend/e2e/fixtures.ts:14-24`) - do not change that shared fixture; add a response listener in the
  playtest file only.
- Sheets: `scripts/playtest_sheets.py` (+ `tests/test_playtest_sheets.py`) builds contact sheets from the
  sidecars; it must keep working with the new sidecar field (it may ignore it or list it in `index.md`).

## Steps

1. `frontend/e2e/audit/playtest.playtest.ts` - in `runGame`, before each screenshot (inside `shoot`, not alt
   shots) and once after the Loading overlay clears: if
   `page.getByRole("button", { name: "Begin the Strategy Phase" })` is visible, click it and wait until it is
   gone (bounded, e.g. 3 s, `.catch(() => undefined)` - never fail the run on it). Log one line
   `[playtest] <game> dismissed the setup screen at seq=<n>`.
2. Same file - add `page.on("response", ...)` collecting every response with `status() >= 400` as
   `{ method, url (path + query, no host), status, detail }` where `detail` is the JSON body's `detail` field
   when the body parses (string or JSON-stringified, cut to 300 chars), else `null`. Drain it per shot exactly
   like `drainErrors` into a new sidecar field `failedRequests`. Ignore the harness's own `page.request` calls
   (they are not page responses, so nothing to do - just do not log them).
3. Header comment of the file: mention the setup-screen dismissal and the `failedRequests` field.
4. `scripts/playtest_sheets.py` - in `index.md`, per game, add a "Failed requests" section grouping
   `failedRequests` by `method + path (query stripped) + status + detail` with counts and the first seq seen.
   `tests/test_playtest_sheets.py` - one case with two sidecars carrying the same failed request -> one grouped
   line with count 2.
5. Smoke run (this proves the fix): `PLAYTEST_GAMES=official-4p` and `PLAYTEST_MINUTES=6`, then
   `uv run python scripts/playtest_sheets.py`. Check: no run of more than 5 consecutive shots with identical PNG
   byte size during phase ACTION; the shots after the dismissal line show the map. Paste into `## Result`: shot
   count, the dismissal log line, and the grouped "Failed requests" table (this is the input for the 422 fix
   ticket - do NOT fix the 422s here).

## Done when

- Smoke official-4p: after the setup the shots show the game table, not the setup screen.
- Every shot sidecar has `failedRequests` (empty list when none); `index.md` groups them.
- `## Result` lists every distinct failing request (method, path, status, detail, count).

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint e2e/audit/playtest.playtest.ts
$env:PLAYTEST_GAMES="official-4p"; $env:PLAYTEST_MINUTES="6"; npm run e2e:playtest
cd ..
uv run python scripts/playtest_sheets.py
uv run pytest -q tests/test_playtest_sheets.py
uv run ruff check scripts/playtest_sheets.py tests/test_playtest_sheets.py
uv run mypy scripts/playtest_sheets.py tests/test_playtest_sheets.py
```

Note: `npx tsc -p tsconfig.app.json` does not cover `e2e/`; if the repo has an e2e tsconfig
(`frontend/e2e/tsconfig*.json` or `tsconfig.node.json`), run `npx tsc --noEmit -p <that file>` too.

## Out of scope

- `frontend/src/domains/setup/GameSetupOverlay.tsx` and any product code - the overlay behaviour is correct.
- `frontend/e2e/fixtures.ts` (shared by every e2e test).
- Fixing the 422/404 requests - the director tickets them from `## Result`.
- The full T-0345 run (separate ticket, still after Block 73/74).
