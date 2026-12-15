---
id: T-0602
title: Activity feed names the DS legendary abilities (Fractal Gate, Imperial Salvage Yard, ...) from variant data
status: open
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
