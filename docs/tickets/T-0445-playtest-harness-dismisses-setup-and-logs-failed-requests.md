---
id: T-0445
title: Playtest harness closes the finished setup screen and records which requests fail (422/404)
status: done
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

## Result

Implementation (code + unit tests only; the 6-minute smoke is pending — see below):

- `frontend/e2e/audit/playtest.playtest.ts`:
  - `dismissSetupScreen(seq)` in `runGame`: when the "Begin the Strategy Phase" button is visible,
    click it (3 s bound), wait until hidden (3 s bound, swallowed), log
    `[playtest] <game> dismissed the setup screen at seq=<n>`; all failures swallowed (best effort).
    Called once after the Loading overlay clears (seq from the activity feed, else `?`) and inside
    `shoot` before every non-alt screenshot (alt 1366 shots excluded, as specified).
  - `watchFailedRequests(page)`: `page.on("response")` collects every status >= 400 as
    `{method, url (path + query, no host), status, detail}`; `detail` is the JSON body's `detail`
    field (string kept, non-string JSON-stringified, cut to 300 chars) or `null` when the body does
    not parse / has no detail. Drained per shot like `drainErrors` into the new sidecar field
    `failedRequests` (empty list when none). The harness's own `page.request` calls are not page
    responses, so they are never logged. Header comment documents both extras.
  - One-line type widening of `shoot`'s `viewport` parameter (`typeof VIEWPORT | typeof
    ALT_VIEWPORT`): `tsconfig.node.json` (the config covering `e2e/`) rejected the untouched
    signature on the alt-size call; this makes that QA command pass.
- `scripts/playtest_sheets.py`: parse each sidecar's `failedRequests` into `Shot.failed_requests`
  (pre-T-0445 sidecars without the field -> empty); `index_md` gains a per-game "Failed requests"
  section grouping by method + path (query/host stripped) + status + detail with count and first
  seq seen (`None recorded.` when empty).
- `tests/test_playtest_sheets.py`: `_write_shot` accepts `failed_requests`;
  `test_failed_requests_group_into_one_line_with_count` — two sidecars with the same failed
  request (differing only in query) produce one group / one `index.md` line with count 2,
  first seq 000001, query-stripped path.
- No product code, no `frontend/e2e/fixtures.ts`, no 422 fixes (out of scope as specified).

QA run in this session:

- `uv run pytest -q tests/test_playtest_sheets.py` -> 5 passed.
- `uv run ruff check scripts/playtest_sheets.py tests/test_playtest_sheets.py` -> no issues.
- `uv run mypy scripts/playtest_sheets.py tests/test_playtest_sheets.py` -> no issues.
- In `frontend/`: `npx tsc --noEmit -p tsconfig.node.json` (covers `e2e/`) -> no errors;
  `npx tsc --noEmit -p tsconfig.app.json` -> no errors;
  `npx eslint e2e/audit/playtest.playtest.ts` -> no issues.

### Anti-vacuity

- Python (grouping): temporarily disabled production parsing by adding `return ()` at the top of
  `_failed_requests` in `scripts/playtest_sheets.py` (edit tool only), then ran
  `uv run pytest -q tests/test_playtest_sheets.py::test_failed_requests_group_into_one_line_with_count`
  -> FAILED: `assert len(groups) == 1` / `assert 0 == 1` at `tests/test_playtest_sheets.py:152`.
  Restored the line and re-ran the full file -> 5 passed.
- TypeScript (dismissal + failed-requests listener): no unit test exists for the harness file and
  the smoke run was explicitly deferred by the orchestrator (below), so no anti-vacuity run is
  claimed for it; it is covered by tsc + eslint now and must be proven by the smoke.

Skipped / pending (orchestrator instruction: do not run the 6-minute smoke now, other pytest
batches own the CPU): step 5 smoke and the `## Result` failing-request table from real sidecars.
Exact command for the orchestrator to run:

```powershell
cd frontend
$env:PLAYTEST_GAMES="official-4p"; $env:PLAYTEST_MINUTES="6"; npm run e2e:playtest
cd ..
uv run python scripts/playtest_sheets.py
```

Then verify: no run of more than 5 consecutive shots with identical PNG byte size during phase
ACTION; shots after the "[playtest] official-4p dismissed the setup screen" line show the map;
paste the dismissal line, shot count and the grouped "Failed requests" table into this section
(that table is the input for the 422 fix ticket). Until then the "every distinct failing request"
list is unknown — no requests were fabricated here.

### Attempt 2

Reviewer NITs only; the smoke is still pending and was NOT run (SHOULD_FIX stays with it).

1. Async drain race (`playtest.playtest.ts`): the response handler now pushes the
   `FailedRequest` record synchronously (method, redacted URL, status, `detail: null`) and
   only the body read is async, filling `record.detail` when it lands. `watchFailedRequests`
   returns `{failed, settled}`; `settled()` awaits all pending body reads via
   `Promise.allSettled` raced against a bounded 3 s timeout (timer cleared afterwards).
   `drainFailedRequests` became async and awaits `settled()` before slicing, and `shoot`
   awaits the drain before writing the sidecar — a failure can no longer be attributed to
   the next shot (for the shot/end drains; best-effort within the 3 s bound).
2. Token redaction: new `redactedPathAndQuery()` replaces the value of every query parameter
   whose name contains `token` (case-insensitive, e.g. `token`, `access_token`,
   `X-CSRF-Token`) with `REDACTED` before the URL is stored — parsed-URL path for normal
   URLs, regex fallback for unparseable ones.
3. `_md_cell` (`scripts/playtest_sheets.py`): in addition to escaping `|`, backticks are
   neutralised to `'` and `\r`/`\n` flattened to spaces, so a server detail cannot break
   out of its table row or code span. New test
   `test_failed_request_detail_newlines_backticks_and_pipes_are_neutralised` covers a
   detail with a backticked word, a newline and a pipe.

QA (this attempt):

- `uv run pytest -q tests/test_playtest_sheets.py` -> 6 passed.
- `uv run ruff check scripts/playtest_sheets.py tests/test_playtest_sheets.py` -> no issues.
- `uv run mypy scripts/playtest_sheets.py tests/test_playtest_sheets.py` -> no issues.
- In `frontend/`: `npx tsc --noEmit -p tsconfig.node.json` -> no errors;
  `npx eslint e2e/audit/playtest.playtest.ts` -> no issues.

Anti-vacuity (Attempt 2, python): temporarily reduced `_md_cell` to the old pipe-only
replace (edit tool only) and ran the new test -> FAILED at
`tests/test_playtest_sheets.py:190` (the unsanitised ``bad `code`<newline>second \| pipe``
row was present verbatim); restored and re-ran the full file -> 6 passed. The TS changes
have no unit test by design; tsc/eslint above, behaviour to be proven by the pending smoke.

### Smoke run (orchestrator, 2026-12-12)

`PLAYTEST_GAMES=official-4p PLAYTEST_MINUTES=6 npm run e2e:playtest` -> `1 passed (6.4m)`, 126 shots, time budget
reached at seq=159 (round 2 STRATEGY). Every new sidecar carries `failedRequests` (126/126). Longest run of
identical PNG byte size in phase ACTION: 1 (was 603 identical frames in the T-0345 run) - the viewer leaves the
setup screen and the shots show the table. `uv run python scripts/playtest_sheets.py` grouped table
(`fuzz_reports/playtest/official-4p/sheets/index.md`):

| method | path | status | detail | count | first seq |
| --- | --- | --- | --- | --- | --- |
| POST | `/bot/reaction-pause/release` | 422 | The reaction window is still open. | 81 | 000035 |
| GET | `/static/extra/production_bg.jpg` | 404 | Not Found | 1 | 000122 |

Input for the 422 fix ticket: the client's bluff probe (`useWindowCountdown(probe)` / `bluffProbe`, R54 54.13) posts
`/bot/reaction-pause/release` once per second while a window is still bluffing; the server answers 422 by design.
Either the probe should get a non-error answer (e.g. 200 with `released: false`) or the harness should not count it.
The 404 is a missing graphic (expected, graphics live outside the repo).
Note for T-0345: the harness does not clear `fuzz_reports/playtest/<game>/` - 986 stale sidecars from the earlier run
were still there; the re-run must start from an empty folder.
