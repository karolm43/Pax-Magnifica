---
id: T-0602
title: Activity feed names the DS legendary abilities (Fractal Gate, Imperial Salvage Yard, ...) from variant data
status: done
owner: builder
scope: frontend
created: 2026-12-15
---

## Goal

In a PAX game, the Activity feed line for a Discordant Stars legendary planet ability says which ability was used, for
example "used **Fractal Gate** (Domna): moved 1 destroyer from ... to ...", and hovering the ability shows its card
text. Today the line says "used Domna: ..." and the hover has no ability text, because the frontend planet lookup
never reads the planets that `/variant-data` sends.

## Context

- Follow-up from T-0551 (Result, "naming note") and PROGRESS block 81 (`docs/PROGRESS.md:632`): "DS ability names
  missing in the Activity feed planet entity data".
- The data is already served. `GET /api/public/variant-data/pax-1.0` returns `entries.planets` with 27 entries,
  including `domna` "Fractal Gate", `silence` "Imperial Salvage Yard", `echo` "Bi-Phasic Generators", `prism`
  "Mystic Library", `tarrock` "Council Black Site" (checked by the director 2026-12-15). Source: `assets/planets/<id>.json`
  `legendaryAbilityName` / `legendaryAbilityText`, `source: "uncharted_space"`.
- The frontend never applies that category: `frontend/src/entities/lookup/variantData.ts:30` lists `"planets"` as a
  `VariantCategory`, but no caller passes `"planets"` to `withVariant` / `withVariantList` (grep is empty).
- Lookups that miss the DS planets (static mirror only, `frontend/src/entities/data/planets.ts` has no DS entries;
  the T-0405 mirror is limited to `assets/enabled_sources.json`, which does not list `uncharted_space` - correct, do
  not change it):
  - `frontend/src/entities/lookup/planets.ts:50` `getPlanetData` -> `planetsMap.get(id)` only.
  - `frontend/src/domains/game-shell/components/GameEventPanel/eventFormatting.ts:133` `resolvePlanetName` ->
    `planets.find(...)` only, falls back to `prettifyId`.
- The feed line: `frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.tsx:401-450`
  `legendaryAbilityText` renders `used {planet}: ...` with `<Named kind="planet" ... name={resolvePlanetName(...)}>`
  for echo / domna / prism / silence (and the tarrock fact at `:671-679`). It is used by the headline (`:669-670`) and
  the fact line (`:1315-1327`).
- A hint kind for exactly this already exists and is unused: `ActivityPanel/Named.tsx:247-255` `case "legendary"`
  (name = `legendaryAbilityName`, meta = `Planet ability · <planet>`, line = ability text) - it reads `getPlanetData`,
  so it starts working once the lookup is variant-aware.
- Existing tests: `ActivityPanel/describeActivity.legendaries.test.tsx` (3 tests, T-0551/T-0552). Tests that seed
  variant data call `setVariantData(...)` (pattern: `describeActivity.relics.test.tsx:52`, comment "(T-0405)").
- `withVariant` (`variantData.ts:84-92`) spreads into a NEW object on every call. `getPlanetData` is called in render
  paths (map layers, planet cards), so the variant-aware version must return the same object for the same id until
  `setVariantData` is called again (memo per payload), or React memo / equality checks downstream break.

## Steps

1. `frontend/src/entities/lookup/planets.ts` - `getPlanetData(id)` returns the planet with the game's variant overlay:
   `withVariant("planets", id, planetsMap.get(id))`, memoised per variant payload (a module-level cache cleared when
   the payload changes - add a small exported version counter or clear hook in `variantData.ts` set by
   `setVariantData`; keep it minimal). A DS planet that exists only in variant data resolves too.
2. `frontend/src/domains/game-shell/components/GameEventPanel/eventFormatting.ts:133` - `resolvePlanetName` uses
   `getPlanetData(id)?.name` first, then the existing alias search, then `prettifyId`.
3. `describeActivity.tsx` `legendaryAbilityText` - every DS branch (silence, echo, domna, prism, tarrock if it uses
   this helper) names the ability: `used <Named kind="legendary" id={planetId} name={abilityName}> (<planet name>): ...`,
   where `abilityName = getPlanetData(id)?.legendaryAbilityName`. Fallback when no ability name resolves (official
   game, stale data): today's `used <planet>: ...` line, unchanged.
4. Tests:
   - `describeActivity.legendaries.test.tsx`: with `setVariantData` seeding the five DS planets (copy the fields from
     `assets/planets/<id>.json`), each line names the ability and the planet; without variant data the old line stays.
   - `+frontend/src/entities/lookup/planets.test.ts`: `getPlanetData("domna")` is undefined without variant data,
     returns the ability name with it, and two calls return the same object (`toBe`) until `setVariantData` runs again.
   - Clear the variant data in `afterEach` (other tests share the module state).

## Done when

- A PAX feed line reads e.g. "used Fractal Gate (Domna): moved 1 destroyer from ... to ..." and the hover on
  "Fractal Gate" shows "Planet ability · Domna" plus the card text.
- Official games: no visible change; all existing ActivityPanel and lookup tests green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/entities/lookup src/domains/game-shell/components/ActivityPanel src/domains/game-shell/components/GameEventPanel
npx vitest --run src/entities/lookup src/domains/game-shell/components/ActivityPanel src/domains/game-shell/components/GameEventPanel src/shared/ui/PlanetCard src/domains/map
```

## Out of scope

- Adding `uncharted_space` to `assets/enabled_sources.json` or to the static mirrors.
- Planet cards / map layers that read the static `planets` array directly (only `getPlanetData` callers change).
- Backend changes (the facts and `/variant-data` are already correct).

## Result

Changed files (all inside the ticket scope):
- `frontend/src/entities/lookup/variantData.ts` - `variantGeneration()` counter bumped by `setVariantData`.
- `frontend/src/entities/lookup/planets.ts` - `getPlanetData` applies `withVariant("planets", id, ...)` and memoises the result per id until `variantGeneration()` changes.
- `frontend/src/entities/lookup/planets.test.ts` (new) - DS planet absent without variant data, resolves with it, referential stability until `setVariantData` runs again, clears back.
- `frontend/src/domains/game-shell/components/GameEventPanel/eventFormatting.ts` - `resolvePlanetName` checks `getPlanetData(id)?.name` before the alias search and `prettifyId`.
- `frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.tsx` - `legendaryAbilityText` renders `used <Named kind="legendary" ...> (<planet name>): ...` when `legendaryAbilityName` resolves, unchanged `used <planet>: ...` fallback otherwise.
- `frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.legendaries.test.tsx` - seeds the five DS planets from `assets/planets/<id>.json`, covers each ability line, the `legendary` hint (meta + card text), the old line without variant data; `afterEach` clears variant data.

QA (frontend/):
- `npx tsc --noEmit -p tsconfig.app.json` - pass (exit 0).
- `npx eslint src/entities/lookup src/domains/game-shell/components/ActivityPanel src/domains/game-shell/components/GameEventPanel` - pass (exit 0).
- `npx vitest --run src/entities/lookup src/domains/game-shell/components/ActivityPanel src/domains/game-shell/components/GameEventPanel` - 46 files / 211 tests passed.
- `npx vitest --run src/shared/ui/PlanetCard src/domains/map` - 40 files / 272 tests passed.

Skipped: none (frontend-only; backend QA not applicable).

### Anti-vacuity

Temporarily reverted the three production hunks (planets lookup back to `planetsMap.get`, `resolvePlanetName` back to `planets.find`, `abilityName = undefined` in `legendaryAbilityText`) and ran the two new test files:
- `planets.test.ts`: 2 failed - `AssertionError: expected undefined to be 'Domna'` (resolves a DS planet...) and `AssertionError: expected undefined not to be undefined` (same object per id...).
- `describeActivity.legendaries.test.tsx`: 6 failed - the five ability-name line tests (`Expected element to have text content: ...`) and the hint test (`AssertionError: expected null not to be null`).
Restored the hunks: both files green again, 18 tests passed (2 files).

Open questions: none.

### Attempt 2

Reviewer follow-up (all items, same scope):
- `variantData.ts`: `setVariantData` early-returns when `payload ?? EMPTY === current`, so React Query's cached payload applied per render (useContentSetVariantData.ts:43) no longer bumps `variantGeneration()` or clears the planet memo.
- `planets.test.ts`: new test asserts the generation and `getPlanetData("domna")` object identity survive re-applying the same payload reference (plus existing new-object test still checks the bump on a fresh payload).
- `describeActivity.tsx`: `legendaryAbilityText` now derives `abilityName` from `hintFor("legendary", planetId)?.name` (same source as the hover in `Named.tsx`), no direct `getPlanetData` import.
- `describeActivity.legendaries.test.tsx`: the hint test now renders the feed line, finds the `Named` `<i tabindex="0">` target carrying "Fractal Gate", focuses it and asserts the rendered tooltip contains "Planet ability · Domna" and the card text. New test `resolvePlanetName` on variant planet `ds_shattered_gate` ("The Shattered Gate" vs prettifyId "DS Shattered Gate").

QA (frontend/):
- `npx tsc --noEmit -p tsconfig.app.json` — pass.
- `npx eslint src/entities/lookup src/domains/game-shell/components/ActivityPanel src/domains/game-shell/components/GameEventPanel` — pass.
- `npx vitest --run src/entities/lookup src/domains/game-shell/components/ActivityPanel src/domains/game-shell/components/GameEventPanel` — 46 files / 213 tests passed.
- `npx vitest --run src/shared/ui/PlanetCard src/domains/map` — 40 files / 272 tests passed.

### Anti-vacuity (attempt 2)

Temporarily reverted the `resolvePlanetName` `getPlanetData` branch and the `setVariantData` same-reference early return:
- `describeActivity.legendaries.test.tsx` — `resolvePlanetName resolves a variant planet whose name differs from prettifyId`: `AssertionError: expected 'DS Shattered Gate' to be 'The Shattered Gate'`.
- `planets.test.ts` — `keeps the generation and memo when the same payload reference is applied again`: `AssertionError: expected 8 to be 7`.
Restored both: 2 files / 20 tests passed.
