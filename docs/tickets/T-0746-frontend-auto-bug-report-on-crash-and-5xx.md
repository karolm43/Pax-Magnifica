---
id: T-0746
title: The client files a bug report itself on a UI crash or a server 5xx
status: open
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
