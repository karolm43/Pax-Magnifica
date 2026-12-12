---
id: T-0403
title: Every frontend hook shows the server's player-facing error text, never a raw body, code or internal label
status: done
owner: builder
scope: frontend
created: 2026-12-12
---

## Goal

When an action fails, the player reads the server's explanation: no HTTP codes, raw JSON or internal labels,
and a refused card play is shown, not silently swallowed.

## Context

- Source: `docs/audit/full_app_review_2026-12-11/wave5_ui.md` section 2 (`:47-73`). `frontend/src/api/fetchJson.ts:12-15` discards the body and throws an
  internal label; `frontend/src/api/apiError.ts:28` returns raw bodies, `:38` exposes the numeric code;
  `frontend/src/api/useTechnology.ts:36-53,70-79` can show raw JSON; `frontend/src/api/useActionCard.ts:367` and
  `:581` discard the body and nothing renders the error (contrast `postDiscardExcess` `:401-408` shown at
  `BottomHandDock.tsx:206-207`).
- Central parser: `parseErrorDetail` (in `frontend/src/api/`); reuse it, do not add a second one.
- Designer unavailable (ACTIVE.md): builder with strict style - existing components only (`frontend/src/ds/`),
  >= 12 px, tests by ARIA role.

## Steps

1. `frontend/src/api/fetchJson.ts`, `apiError.ts`, `useTechnology.ts`, `useActionCard.ts` - route every error
   through `parseErrorDetail`; `useActionCard` surfaces the error where the hand shows errors today.
2. `frontend/src/api/useActionCard.test.ts` (+ tests next to the other hooks if they exist) - a 422 with a
   `detail` shows that text; a non-JSON body shows a generic sentence, never the body.

## Done when

- No raw body / status code / internal label reachable in the UI from these hooks; tests green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/api
npx vitest --run src/api
```

## Out of scope

- Backend message wording (T-0087).

## Result

Changed files (only the ticket scope):

- `frontend/src/api/apiError.ts` — `parseErrorDetail` never returns the raw body anymore:
  a body without a usable string/list `detail` (non-JSON, JSON without `detail`, empty)
  falls back to a generic status sentence; the default sentence no longer embeds the
  numeric code (`The request was rejected - try again.`).
- `frontend/src/api/fetchJson.ts` — non-2xx now throws `FetchJsonError` with the parsed
  server detail instead of `Failed to fetch <label>: <status> <statusText>`; the label
  parameter is kept (call-site compatible) but never shown. The HTTP status remains
  available programmatically as `error.status` for machine checks, never in the text.
  `throwResponseError` also throws `FetchJsonError` (caller fallback kept for empty bodies).
- `frontend/src/api/useTechnology.ts` — `useTechnologyAbilityUse` routes through
  `parseErrorDetail`; a validation-list detail reaches the notice as one sentence, not raw JSON.
- `frontend/src/api/useActionCard.ts` — every error site routes through one local
  `responseErrorMessage` helper over `parseErrorDetail`: `useActionCardForm` (shown by the
  card modal), `playableQuery`, hold candidates, player undo, and the reaction-settings
  posts that previously embedded `(${status})`. `postDiscardExcess` / `postRevealActionCards`
  return the parsed text, which the hand dock already shows in its `discardError` state,
  so a refused discard/reveal is shown, not swallowed.
- Tests: new `frontend/src/api/apiError.test.ts`, `frontend/src/api/fetchJson.test.ts`,
  `frontend/src/api/useTechnology.test.ts`; extended `frontend/src/api/useActionCard.test.ts`.

### Anti-vacuity

- Tests written first against the old code: `npx vitest --run src/api/apiError.test.ts
  src/api/fetchJson.test.ts src/api/useTechnology.test.ts src/api/useActionCard.test.ts`
  → 12 failed / 15 passed. Example failing assertions: `expected {"detail":[{"loc":...]
  to throw error including 'tech_id: Field required'` (raw JSON was shown);
  `expected '<html>boom secret internals</html>' to be 'The server hit an unexpected
  error - try again.'`; `postAutoPass` got `Failed to change auto-pass (422).`
- Spot revert after the fix (restored `if (raw.trim()) return raw;` in `apiError.ts` by
  edit only): 3 failed / 6 passed in `apiError.test.ts` + `fetchJson.test.ts`, e.g.
  `fetchJson errors > a non-JSON body shows a generic sentence` received
  `'<html>boom secret internals</html>'`. Restored; green again (see QA).

### QA (inside `frontend/`)

- `npx tsc --noEmit -p tsconfig.app.json` — exit 0.
- `npx eslint src/api` — exit 0 (after fixing `require-await` in the new tests).
- `npx vitest --run src/api` — 7 files, 39 tests passed.
- Extra regression check: `npx vitest --run src/domains/rules/RulesBrowserPage.test.tsx
  src/domains/library/ComponentsLibrary.test.tsx` — 20 passed.
- Backend QA skipped: frontend-only change, no backend file touched.

### Open questions / follow-ups (out of this ticket's file scope)

- `RulesBrowserPage.tsx:58-59` detects a missing topic via
  `error.message.includes("404")` on the old `fetchJson` message. That file is outside
  the allowed scope, so it was not edited: a missing topic now surfaces as a generic
  read error instead of the "missing topic" alert until that check reads
  `FetchJsonError.status === 404` (the property added here preserves the information).
  One-line follow-up ticket suggested.
- `BottomHandDock.tsx` renders only `data` from `useActionCardPlayability`/`useHandLimit`,
  not the query `error`, so a playability fetch failure is still silent in the dock
  (cards simply not draggable). The thrown error now carries the server text; rendering
  it is outside the allowed file scope. The discard path (`postDiscardExcess` →
  `discardError`) does surface the server text as before, now parsed.

### Attempt 2

Reviewer follow-ups (scope widened to the three files below):

- SHOULD_FIX `frontend/src/domains/rules/RulesBrowserPage.tsx` — `isNotFoundError` now
  checks `error instanceof FetchJsonError && error.status === 404` instead of searching
  the message for "404" (which never matches the new player-facing text); stale comment
  updated. New test in `RulesBrowserPage.test.tsx` (queried by role `alert`): a 404 topic
  fetch through the real `fetchJson` shows the "Topic not found" alert, not "Content load
  error", with the index link still visible.
- NIT `frontend/src/domains/library/labApi.ts` — the `loadLab` fallback no longer embeds
  `${response.status} ${response.statusText}` (or the component key); it is
  `parseErrorDetail("", response.status)`, and non-empty bodies already route through the
  parser inside `throwResponseError`. New `labApi.test.ts` case: an empty 500 body rejects
  with the parser's generic sentence, containing neither "500" nor "Internal Server Error".
- NIT `frontend/src/domains/library/ComponentsLibrary.test.tsx:351` — stale mocked
  `Failed to fetch lab index: 404 Not Found` replaced with a real `FetchJsonError`
  (player text, status 404) as `fetchJson` throws today.

Anti-vacuity (attempt 2): both new tests failed before the fixes (Rules rendered the
generic "Content load error" alert; labApi empty-body fallback carried the raw status).
Spot-revert after the fix (restored `message.includes("404")` by edit only) →
`a 404 topic fetch shows the missing-topic alert` failed; restored → green.

QA (inside `frontend/`):

- `npx vitest --run src/api src/domains/rules src/domains/library` — 14 files, 85 tests passed.
- `npx eslint src/api src/domains/rules src/domains/library` — exit 0.
- `npx tsc --noEmit -p tsconfig.app.json` — exit 2 with exactly 5 errors, all in
  `src/entities/data/planets.ts` (`"LIGHTNING"` not assignable to `PlanetType`), from the
  parallel T-0405 work; no errors in any T-0403 file.

Remaining open follow-up from attempt 1 unchanged: `BottomHandDock` does not render the
playability query error (outside the widened scope); the discard path surfaces server text.
