---
id: T-0746
title: The client files a bug report itself on a UI crash or a server 5xx
status: done
owner: builder
scope: frontend
created: 2026-12-19
---

## Goal

When a window crashes (React render error) or a request ends with a server error (5xx), the client sends a bug report
on its own - screenshot, console errors, the failing request - and shows a small toast "Bug report saved". A crashed
window shows a short fallback with a "Reload view" button instead of a white screen, the rest of the game stays usable.

## Context

- User decision 2026-12-19 (Polish): accepted "automatyczny raport ... błąd 5xx albo wyjątek we froncie".
- Existing manual path: `frontend/src/domains/bug-report/BugReportButton.tsx` (payload `:49-66`: `url`, `userAgent`,
  `viewport`, `consoleErrors`), `captureScreenshot.ts` (`html-to-image`), `consoleCapture.ts:26-40` (installed at
  `frontend/src/main.tsx:45,50`). Backend `POST /bug-report` `src/api/routers/bug_report.py:79-111` accepts
  `description`, `screenshot`, free-form `client`.
- No React error boundary exists in `frontend/src` today. Fetch: `frontend/src/api/fetchJson.ts:9,23,37`
  (`FetchJsonError.status`), `frontend/src/api/apiError.ts:32-36` (5xx message); `installActorIdentity()`
  (`main.tsx:42,48`) wraps `fetch`.
- Toasts: reuse the existing toast layer (`--z-toast`, `frontend/src/styles/zIndexVariables.css`); do not invent a new
  one. Every visible game effect goes to Activity - this is not a game effect, so no Activity line.
- Backend T-0745 writes server-side reports; this ticket only covers the client side.

## Steps

1. `+frontend/src/domains/bug-report/autoReport.ts` - `sendAutoReport(kind, detail)`: builds the same payload as the
   button with `description = "auto: <kind> - <detail>"` and `client.auto = true`; throttled: one report per signature
   (kind + message + route) per page load, at most 5 per page load; never throws; the bug-report request itself is
   never reported (no loop).
2. `frontend/src/api/fetchJson.ts` (or the `installActorIdentity` wrapper, whichever sees every request) - on a 5xx
   call `sendAutoReport("server-5xx", "<method> <path> <status>")`.
3. `+frontend/src/shared/ui/WindowErrorBoundary.tsx` - error boundary with a fallback ("This window failed. Reload
   view") that calls `sendAutoReport("ui-crash", ...)`; wrap the app shell route and each fullscreen scene / floating
   window host once (where they mount, not inside every window).
4. Toast "Bug report saved" after a successful auto report.
5. Tests: `+frontend/src/domains/bug-report/autoReport.test.ts` (throttle, no loop, payload), a 5xx in `fetchJson`
   triggers one report (`frontend/src/api/fetchJson.test.ts`), `+frontend/src/shared/ui/WindowErrorBoundary.test.tsx`
   (a throwing child shows the fallback by role and sends one report).

## Done when

- Tests of step 5 pass; `### Anti-vacuity`: remove the 5xx hook and its test fails.
- Manual: a forced render error in one window leaves the map usable and writes one folder in `bug_reports/`.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/bug-report src/api src/shared/ui src/pages
npx vitest --run src/domains/bug-report src/api src/shared/ui
npm run build
```

## Out of scope

- Backend routes and the report format (`src/api/**`); server-side detection (T-0745); the fallback's visual polish
  beyond the DS defaults (designer later if needed).

## Result

- Changed files:
  - `frontend/src/domains/bug-report/autoReport.ts` — `sendAutoReport(kind, detail)` with the manual button's
    payload shape (`url`, `userAgent`, `viewport`, `consoleErrors`, screenshot) plus `client.auto = true`,
    `client.kind`, `description = "auto: <kind> - <detail>"`; synchronous per-signature dedup
    (`kind + detail + route`), at most 5 reports per page load, never throws, raw `fetch` to `/bot/bug-report`
    (never recurses), and the "Bug report saved" toast on the existing `--z-toast` layer with `role="status"`.
    No backend change was needed: `BugReportRequest.client` is already `dict[str, Any]`.
  - `frontend/src/api/fetchJson.ts` — on 5xx calls `sendAutoReport("server-5xx", "<METHOD> <path> <status>")`;
    strips query from the path, ignores 4xx, and skips `/bug-report` / `/bot/bug-report` (no loop).
  - `frontend/src/shared/ui/WindowErrorBoundary.tsx` — class error boundary with a compact `role="alert"` fallback
    ("This window failed." + "Reload view" button that remounts the child subtree); reports `ui-crash` once per
    crash detail, StrictMode-safe.
  - `frontend/src/main.tsx` — wraps the app shell router in `WindowErrorBoundary name="app"`.
  - `frontend/src/pages/GameMapPage.tsx` — wraps each fullscreen scene / floating window host once (Battle, Agenda,
    Invasion, Exploration, Thunder's Edge, Game setup, Production grant, Decisions, Victory, modal hosts, …).
  - `frontend/src/domains/bug-report/autoReport.test.ts` — payload/auto+kind, toast, signature throttle, concurrent
    StrictMode dedup, 5-per-load cap, never-throws, no-loop.
  - `frontend/src/api/fetchJson.test.ts` — 5xx triggers one `server-5xx` report, 4xx never reported, bug-report path
    never reported.
  - `frontend/src/shared/ui/WindowErrorBoundary.test.tsx` — fallback by alert role + one report, Reload view
    recovery with sibling usable, StrictMode double mount sends one report.
- QA commands run:
  - `cd frontend && npx tsc --noEmit -p tsconfig.app.json` — no errors.
  - `npx eslint src/domains/bug-report src/api src/shared/ui src/pages` — no issues.
  - `npx vitest --run src/domains/bug-report src/api src/shared/ui` — 31 files, 251 tests passed.
  - `npm run build` — succeeded (pre-existing chunk-size warnings only).
  - `uv run pytest -q tests/test_tickets.py` — 6 passed.
- Skipped checks: backend bug-report tests (no backend file touched; route already accepts arbitrary `client`
  JSON); the manual live browser forced-render check was not run (no e2e/playwright per harness; the automated
  boundary test covers the same fallback/report path, and a real click test is left to the orchestrator's manual
  pass).
- Open questions: none.

### Anti-vacuity

- 5xx hook (Done when): commented out the 5xx block in `frontend/src/api/fetchJson.ts` and ran
  `npx vitest --run src/api/fetchJson.test.ts` — failed `src/api/fetchJson.test.ts:62`:
  `AssertionError: expected "spy" to be called 1 times, but got 0 times` (1 failed | 6 passed). Restored; targeted
  run and full QA green.
- Error-boundary report: commented out `void sendAutoReport("ui-crash", detail)` in
  `WindowErrorBoundary.tsx` and ran `WindowErrorBoundary.test.tsx` — 2 failed | 1 passed; the report tests failed
  at `src/shared/ui/WindowErrorBoundary.test.tsx:103`
  `await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1))` (and the first test's waitFor). Restored; green.
- Throttle: commented out the signature/count guard in `autoReport.ts` and ran `autoReport.test.ts` — 3 failed |
  3 passed: signature throttle `autoReport.test.ts:79` (`got 2 times`), concurrent dedup `:95` (`got 2 times`),
  max-5 cap `:103` (`expected 5 times, but got 7 times`). Restored; green.
- Toast: commented out `if (response.ok) showSavedToast()` in `autoReport.ts` and ran `autoReport.test.ts` — failed
  `autoReport.test.ts:72` `Unable to find an accessible element with the role "status"`. Restored; 6 passed.
- No production code remains disabled; final QA above was run on the restored tree (and targeted autoReport test
  re-run green after the last restore).

### Attempt 2 (reviewer changes)

- Changed files:
  - `frontend/src/api/actorIdentity.ts` — moved the 5xx hook into the `installActorIdentity` fetch wrapper so every
    request reports (direct `fetch()` callers such as web-data polling and action-card calls included); method/path
    helpers handle `Request`/`URL`, strip query, ignore 4xx, and skip `/bug-report` / `/bot/bug-report` (no loop).
  - `frontend/src/api/fetchJson.ts` — removed the 5xx hook, auto-report import and helpers; exactly one hook now.
  - `frontend/src/api/actorIdentity.test.ts` — direct `fetch()` 5xx reports once, `fetchJson` 5xx through the wrapper
    reports exactly once (no double hook), direct 4xx ignored, bug-report path skipped.
  - `frontend/src/api/fetchJson.test.ts` — restored to its original error-parsing tests.
  - `frontend/src/domains/bug-report/autoReport.ts` — toast timer identity check + clears the previous timer, reset
    clears it; `z-index: var(--z-toast)` only.
  - `frontend/src/domains/bug-report/autoReport.test.ts` — newer toast outlives an older toast's timer.
  - `frontend/src/shared/ui/WindowErrorBoundary.tsx` — `z-index: var(--z-app-modal)` only.
  - `frontend/src/pages/GameMapPage.tsx` — wrapped `DiceStageHost` in `WindowErrorBoundary name="Dice stage"`.
  - `tests/bug_cases/harness.py` — imports shared `AUTO_KINDS` from `scripts.bug_case`; `is_open_auto_case` only
    accepts server kinds `invariant` / `stall` (client auto reports stay under the generic guard).
  - `scripts/bug_case.py` — `AUTO_KINDS` docstring shared contract; `_auto_client` helper; `--write-test` on a
    client auto report raises "client auto reports have no state predicate; promote without --write-test".
  - `tests/test_bug_report_cases.py` — server kinds count as open auto cases; client kinds (`server-5xx`,
    `ui-crash`) stay under the generic guard (broken state caught); `--write-test` rejects both client kinds with
    the clear message.
- QA commands run:
  - `cd frontend && npx tsc --noEmit -p tsconfig.app.json` — no errors.
  - `npx eslint src/domains/bug-report src/api src/shared/ui src/pages/GameMapPage.tsx` — no issues.
  - `npx vitest --run src/domains/bug-report src/api src/shared/ui "src/pages/GameMapPage*"` — 31 files, 254 tests
    passed.
  - `uv run pytest -q tests/test_bug_report_cases.py tests/bug_cases tests/test_tickets.py` — 34 passed.
  - `uv run ruff check scripts/bug_case.py tests/bug_cases/harness.py tests/test_bug_report_cases.py` — no issues.
  - `uv run mypy scripts/bug_case.py tests/bug_cases/harness.py tests/test_bug_report_cases.py` — success.
- Skipped checks: `npm run build` not repeated in attempt 2 (changed TS/TSX compiles cleanly under `tsc`; attempt 1
  build was green and no Vite/assets changed); no e2e per instructions. Touched none of T-0740's or T-0733's files.
- Open questions: none.

### Anti-vacuity (attempt 2)

- 5xx hook moved: commented out the 5xx block in `frontend/src/api/actorIdentity.ts` and ran
  `npx vitest --run src/api/actorIdentity.test.ts` — failed `src/api/actorIdentity.test.ts:95` and `:107`:
  `AssertionError: expected "spy" to be called 1 times, but got 0 times` (2 failed | 8 passed). Restored; 10 passed.
- Client-kind guard gate: reverted `is_open_auto_case` to ignore `kind` in `tests/bug_cases/harness.py` and ran
  `uv run pytest -q tests/test_bug_report_cases.py -k "client_auto_report_stays or write_test_rejects_a_client"` —
  `test_client_auto_report_stays_under_the_generic_guard[server-5xx]` and `[ui-crash]` failed at
  `tests/test_bug_report_cases.py:519` `assert not True`; restored.
- `--write-test` client message: commented out the client branch in `scripts/bug_case.py`; same run failed
  `test_write_test_rejects_a_client_auto_report[server-5xx]` / `[ui-crash]` at `tests/test_bug_report_cases.py:530`
  (regex mismatch, got the generic manual-report message); restored. Final restored run: 34 pytest tests passed.
