---
id: T-0823
title: Activity feed renderer uses the generated vocabularies and never drops an unknown fact silently
status: open
owner: builder
scope: frontend
created: 2026-12-20
---

## Goal

The turn log can no longer lose an effect without anyone noticing: a fact type or action the renderer does not
handle is a type error at build time, and if one still arrives at runtime (for example from an old save) the player
sees a neutral line naming it instead of nothing, while dev builds and tests log an error.

## Context

- Spec: `docs/plans/architecture-deepening.md` § "Phase 01" (decisions: exhaustive `never` checks; unknown at runtime
  = `console.error` in dev/tests, neutral fallback line in production).
- Depends on T-0822 (`frontend/src/entities/data/activity.gen.ts` exporting `ActivityKind`, `ActivityAction`,
  `ActivityFactType`, `ACTIVITY_FACT_TYPES`, `ACTIVITY_ACTIONS`).
- `frontend/src/api/boardQueries.ts`: `ActivityFact` at `:675` (`type: string` at `:682`), hand-written
  `ActivityKind` union at `:732`, `Activity` at `:743` (`action: string` at `:745`).
- `frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.tsx`:
  - `headlineFor` switch `:913-1379`, default `:1377-1378` returns `prettifyId(...)` text.
  - `describeFact` switch `:1382-2893` (109 cases, 1:1 with the backend today), default `:2890-2891` returns
    `null`. Intentional `null` returns inside real cases stay as they are: `cannon_shot` (`:2845-2847`),
    `reactions_passed` (`:1399-1411`), `move_route` direct lane (`:2868`).
  - Fact rendering `:2912-2923`: only non-null results become chips; `ActivityLine.tsx:15-23` renders
    `view.facts` as `<span className={classes.fact} data-tone=...>`.
  - Kind style table `:91-101`, `ACTION_GLYPH` `:104-129` (partial on purpose; leave).
- Dev detection convention: `import.meta.env.DEV` directly (e.g. `frontend/src/utils/performanceMarks.ts:6`); it is
  true under vitest.
- Tests: 34 files `ActivityPanel/describeActivity*.test.tsx` plus `ActivityPanel/CardRevealBanner.test.tsx` build
  synthetic `Activity` objects; some may now need literal types (fix the fixture typing, never widen the
  production types back to `string`). Tests query by ARIA roles where they render.
- Backend guard for the action list stays `tests/test_activity_contract.py` (unchanged here).

## Steps

1. `frontend/src/api/boardQueries.ts` - `ActivityFact.type: ActivityFactType`, `Activity.action: ActivityAction`;
   replace the hand-written `ActivityKind` union with a re-export from `activity.gen.ts` (importers keep importing
   from `boardQueries.ts`).
2. `describeActivity.tsx` - make `describeFact` and `headlineFor` exhaustive: the `default` branch narrows to
   `never` (compile error on a missing case). At runtime the default branch calls one shared helper that
   `console.error`s in `import.meta.env.DEV` and returns a neutral fallback (fact: a chip with the prettified type,
   neutral tone; headline: the existing prettified text).
3. Fix every `tsc` error in the ActivityPanel tests caused by step 1 (type the fixtures; no `as any`, no
   `@ts-expect-error` except in the one test that deliberately feeds an unknown value).
4. `+frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.vocabulary.test.tsx` - (a) every
   member of `ACTIVITY_FACT_TYPES` reaches a real case (calling `describeActivity` with a minimal fact of each type
   does not hit the fallback helper - spy on `console.error`); (b) every member of `ACTIVITY_ACTIONS` likewise for
   headlines; (c) an unknown fact type renders the fallback chip and logs one error.

## Done when

- `tsc` fails if a case is removed from `describeFact` or `headlineFor` (verified once locally, recorded in
  `## Result` / Anti-vacuity).
- An unknown fact type renders a visible neutral chip instead of nothing; dev/test logs `console.error`.
- No production type in `boardQueries.ts` for Activity is `string` where a vocabulary exists.
- All existing ActivityPanel tests pass unchanged in their assertions.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/api src/domains/game-shell/components/ActivityPanel
npx vitest --run src/domains/game-shell/components/ActivityPanel
```

## Out of scope

- Backend (`src/core/activity.py`, T-0821) and the generator (T-0822).
- Visual design of the fallback chip beyond reusing the existing fact chip with neutral tone (no CSS changes).
- `ACTION_GLYPH` completeness, `detail` string parsing.
