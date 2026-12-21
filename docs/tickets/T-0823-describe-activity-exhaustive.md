---
id: T-0823
title: Activity feed renderer uses the generated vocabularies and never drops an unknown fact silently
status: done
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

## Result

### Changed files

- `frontend/src/api/boardQueries.ts` — `ActivityFact.type: ActivityFactType`, `Activity.action: ActivityAction`;
  `ActivityKind` re-exported from `activity.gen.ts` (also re-exports `ActivityAction` / `ActivityFactType`).
- `frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.tsx` — both switches exhaustive
  (`never` defaults); shared `warnUnknownActivity` logs with `console.error` in `import.meta.env.DEV`; fact
  fallback chip uses `prettifyId` + `"info"` tone, headline fallback keeps the prettified action text.
- `+frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.vocabulary.test.tsx` — all 109
  `ACTIVITY_FACT_TYPES` and 67 `ACTIVITY_ACTIONS` reach real cases; unknown fact logs once and renders a
  neutral fallback chip.
- ActivityPanel fixtures typed to the vocabulary (no `as any`): `RecentActivity.test.tsx`,
  `activityDigest.test.ts`, `activityFilter.test.ts`, and `describeActivity.{bastion,breakthrough,crimson,deepwrought,firmament,mahact,mentak,nekro,nomad,paxAgenda,ralnel,techFacts,titans,yssaril}.test.tsx`.
- Orchestrator-approved scope extension (Option A) for tsc fallout after step 1:
  - `frontend/src/shared/audio/voiceCues.ts` — `case "transaction.proposed"` remapped to
    `case "transaction.opened"`. Decision: `settle_labels.transaction_table_commit` emits
    `transaction-table:opened:<player>:<partner>` and `src/core/activity.py` parses `target_id = partner`, the
    counterparty of the player who sat down; that is exactly the "someone opens a trade with me" cue.
  - `frontend/src/shared/audio/audio.test.ts` — updated to `transaction.opened`; `ActivityAction` param.
  - `frontend/src/domains/game-shell/components/KeyMoments/{bastionFx,crimsonFx,firmamentFx,heroBattleFx,naazNaaluHeroFx,ralnelFx}.test.ts`
    — real action `component.use`, `ActivityKind` fixture types, casts removed.
  - `frontend/src/domains/game-shell/components/KeyMoments/KeyMomentStage.{blocking,weld}.test.tsx` — real action
    `component.use`.
  - `frontend/src/domains/game-shell/components/KeyMoments/roundEndPurge.test.ts` — `round:next` → real
    `round.start` (the action `core/activity.py` emits for the `round:next` label).
  - `frontend/src/domains/map/components/layers/{ActionLabelLayer,pws2Supernova}.test.tsx` — `ActivityAction`
    param, required fact `type`, real action `update`.
  - `frontend/src/state/liveMoveReplay.test.ts` — `ActivityAction` param.
- `docs/tickets/T-0823-describe-activity-exhaustive.md`, `docs/tickets/QUEUE.md` (Owns extended).

### QA

- `cd frontend && npx tsc --noEmit -p tsconfig.app.json` → exit 0, no output.
- `cd frontend && npx eslint <all changed frontend files>` → clean (also the ticket's
  `npx eslint src/api src/domains/game-shell/components/ActivityPanel` clean).
- `cd frontend && npx vitest --run src/domains/game-shell/components/ActivityPanel src/domains/game-shell/components/KeyMoments src/domains/map/components/layers src/shared/audio src/state`
  → 96 test files, 740 tests passed.
- `uv run pytest -q tests/test_activity_contract.py tests/test_tickets.py` → 8 passed.
- Skipped: `npm run build` / e2e (no imports/assets/Vite changes), full backend suite (out of scope).

### Anti-vacuity

- Removed `case "cannon_shot":` from `describeFact` → `tsc` failed with
  `describeActivity.tsx(2901,13): error TS2322: Type '"cannon_shot"' is not assignable to type 'never'.`;
  restored.
- Removed `case "game.start":` from `headlineFor` → `tsc` failed with
  `describeActivity.tsx(1386,13): error TS2322: Type '"game.start"' is not assignable to type 'never'.`;
  restored.
- Reverted `describeFact` default to old `return null;` →
  `describeActivity.vocabulary.test.tsx:71` failed (`expected "error" to be called 1 times, but got 0 times`);
  restored → 3 tests passed.

### Open questions

- None.

### Attempt 2 — combined review findings

- `frontend/src/shared/audio/audio.test.ts` — negative assertions next to the transmission cue test:
  opener-is-me (`actor p2 -> target p1`, me `p2`) and third party (`actor p1 -> target p3`, me `p2`)
  yield no `transmission` cue.
- `frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.tsx`:
  - `warnUnknownActivity` dedupes by `scope + value` through module-level `loggedUnknownActivity` Set in
    `import.meta.env.DEV` (StrictMode/re-renders log once).
  - Fact fallback uses `prettifyId(String(fact.type))`, mirroring the headline path.
- `frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.vocabulary.test.tsx`:
  - Added unknown-action test (`@ts-expect-error`): one `console.error`, prettified headline `"Old Save Action"`.
  - Unknown fact asserts on `view.facts[0]` (`tone`/`text`) directly; removed redundant `ActivityLine` render.
  - Both unknown tests call `describeActivity` twice to pin the log dedupe and the "called once" assertion.

QA (Attempt 2):
- `npx tsc --noEmit -p tsconfig.app.json` → exit 0, no output.
- `npx eslint src/domains/game-shell/components/ActivityPanel/describeActivity.tsx src/domains/game-shell/components/ActivityPanel/describeActivity.vocabulary.test.tsx src/shared/audio/audio.test.ts src/shared/audio/voiceCues.ts` → clean.
- `npx vitest --run src/domains/game-shell/components/ActivityPanel src/shared/audio` → 44 files, 242 tests passed.

Anti-vacuity (Attempt 2):
- Removed the `loggedUnknownActivity.has(key)` guard → vocabulary test failed at `:67` and `:80`
  (`expected "error" to be called 1 times, but got 2 times`); restored.
- Made the `transaction.opened` cue unconditional (`if (true)`) → audio test failed at `:142`
  (`expected true to be false` on opener-is-me); restored.
- Removed `prettifyId` from the unknown-action headline fallback → vocabulary test failed at `:81`
  (`expected 'old save action' to be 'Old Save Action'`); restored.
