---
id: T-0442
title: Diplomacy - planets to ready are picked on the map, not from a card list
status: done
owner: builder
scope: frontend
created: 2026-12-12
---

## Goal

When a player readies planets with Diplomacy (primary step "ready planets" and the secondary), the exhausted
planets they control light up on the map; clicking a planet selects / deselects it (up to the limit), and the
window shows only the chosen planets as small chips plus the confirm button. No planet card list in the window.

## Context

- User decision 2026-12-12 (question in `docs/audit/2026-12-09/WINDOWS_REVIEW.md:77-81`, shot 15.2): planets are
  picked only on the map (AGENTS.md "Frontend conventions").
- Current UI: `frontend/src/domains/strategy/cards/Diplomacy.tsx` - system already map-picked (`:111-114`
  `useMapPick("system", ...)`), planets via `ReadyPicker` card list (`:18-55`, `PlanetCard` `:42-47`,
  `useToggle` `:57-63`); primary submit `:80` `submit({ planets })`, secondary `:175`; options read at
  `:90-91,186-187` (`prompt.options.exhausted`, `limit`).
- Backend (unchanged): `src/core/strategy_cards/diplomacy.py:97-111` (`exhausted`, `limit` = 2, `owned`);
  validation `src/core/strategy_cards/common.py:38-54`.
- Map pick hook: `frontend/src/domains/strategy/mapPick.ts:29-84` (`useMapTargets`, `useMapPick`);
  `PickOptions.selected` is one string (`:6`) and the map marks it at
  `frontend/src/domains/map/components/MapTile.tsx:382` (`data-selected`), planet targets `:147`.
- Pattern to copy: `frontend/src/domains/strategy/cards/Construction.tsx:108-136` and its test
  `Construction.test.tsx:71-100` (`useAppStore.getState().mapPick`, `act(() => pick()?.onPick(target, kind))`).
- Planet chip component: reuse what other multi-planet fields show (e.g. `frontend/src/domains/offers/GroupedMapField.tsx:158`).
- No frontend Diplomacy test exists.

## Steps

1. `mapPick.ts` - `selected` accepts `string | string[] | null`; registry entry keeps an array.
2. `MapTile.tsx` (and the planet marker that reads `mapPick.selected`) - selected = `includes`, both for systems
   and planets; existing single-select callers unchanged in behaviour.
3. `Diplomacy.tsx` - replace `ReadyPicker` list with `useMapPick("planet", exhausted, toggle, { selected: planets })`;
   clicking beyond `limit` does nothing (button text says "Ready 2 of 2"); chosen planets as chips (click chip =
   deselect); same submit payloads.
4. `+frontend/src/domains/strategy/cards/Diplomacy.test.tsx` - primary and secondary: map pick of two planets ->
   submit `{ planets: [a, b] }`; third click ignored; no planet card list rendered (role-based).
5. Run the existing `mapPick` / `MapTile` tests; add one for array `selected`.

## Done when

- Diplomacy readies planets only via map clicks; tests green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/strategy src/domains/map/components
npx vitest --run src/domains/strategy src/domains/map
```

## Out of scope

- Backend Diplomacy rules. Other windows with planet lists (report any found in `## Result` for the director).

## Result

### Changed files

- `frontend/src/domains/strategy/mapPick.ts` - `PickOptions.selected` is now `string | string[] | null`.
- `frontend/src/domains/strategy/cards/Diplomacy.tsx` - `ReadyPicker` (PlanetCard list) replaced by
  `ReadyPlanets`: `useMapPick("planet", exhausted, toggle, { selected: chosen })`, chosen planets as small
  chips (chip click = deselect), limit enforced in `useToggle` (a click beyond `limit` does nothing), confirm
  text `Ready N of 2` / `Ready N of 2 and follow`; same `{ planets }` payload for primary and secondary.
- `frontend/src/domains/strategy/cards/Diplomacy.test.tsx` - new: primary and secondary map picks, third click
  ignored, chip deselect, no `aria-pressed` planet-card buttons, array `selected` in the registry.
- `frontend/src/domains/map/components/MapTile.tsx` - system hex `data-selected` via `isMapPickSelected`.
- `frontend/src/domains/map/components/layers/PlanetCirclesLayer.tsx` - planet marker `data-selected` via
  `isMapPickSelected` (ticket step 2: "the planet marker that reads mapPick.selected").
- `frontend/src/state/appStore.ts` - `MapPick.selected` widened to `string | string[] | null` plus the shared
  pure helper `isMapPickSelected` (immediate neighbour of both map files; avoids two copies of the predicate).
- `docs/tickets/T-0442-diplomacy-ready-planets-on-the-map.md`.

Single-select callers keep passing a string, so their behaviour is unchanged (`isMapPickSelected` falls back
to `===`). `PickTargetsLayer` (keyboard layer) still compares `selected` with `===`; for an array pick it only
loses the initial focus target and falls back to the first target - left untouched, outside the ticket.

### QA (frontend/)

- `npx tsc --noEmit -p tsconfig.app.json` - No errors found.
- `npx eslint src/domains/strategy/mapPick.ts src/domains/strategy/cards/Diplomacy.tsx
  src/domains/strategy/cards/Diplomacy.test.tsx src/domains/map/components/MapTile.tsx
  src/domains/map/components/layers/PlanetCirclesLayer.tsx src/state/appStore.ts` - No issues found.
- `npx vitest --run src/domains/strategy src/domains/map` - 43 files, 252 tests passed.

No pre-existing `mapPick` / `MapTile` test files exist; the array-`selected` case is covered in
`Diplomacy.test.tsx` (registry `selected` is `[]` then `["jord", "darien"]`).

### Anti-vacuity

1. Removed the `cur.length < limit` guard in `useToggle` (third click appended):
   `Diplomacy.test.tsx:105` - `expected [ 'jord', 'darien', 'mr' ] to deeply equal [ 'jord', 'darien' ]`
   and `:136` - `expected [ 'darien', 'mr', 'jord' ] to deeply equal [ 'darien', 'mr' ]`; 1 passed, 2 failed.
2. Set `selected: null` in `ReadyPlanets`' `useMapPick`:
   `:97` - `expected null to deeply equal []`, `:122` - `expected null to deeply equal [ 'darien' ]`,
   `:136` - `expected null to deeply equal [ 'darien', 'mr' ]`; 0 passed, 3 failed.
Both changes were then restored by editing the file back; the final run above is green.

### Open questions / notes for the director

- None blocking. No other strategy-card decision window still renders a planet card list for this purpose;
  `ReadyPicker` was the only one in `Diplomacy.tsx`.

### Attempt 2 (reviewer CHANGES_REQUESTED)

Addressed all items; status stays `review`.

- **SHOULD_FIX - tutorial board-choice:** `mapPick.ts` now normalises an empty array to `null` before it
  reaches the registry (`selected: Array.isArray(selected) && selected.length === 0 ? null : (selected ?? null)`),
  so `useGuideWorld.ts:294` (`pick.selected != null`) stays false until a real click. The tutorial files were
  not touched. `Diplomacy.test.tsx` asserts `pick()?.selected` is `null` on mount and again after deselecting
  everything.
- **NITs:**
  - `Diplomacy.tsx` - `limit = num(prompt.options.limit)` (no `|| 2`; `src/core/strategy_cards/diplomacy.py:108`
    always sends `READY_LIMIT`), and all prose/subtitles/confirm text interpolate the backend `limit`.
  - `StrategyPrompt.module.css` - removed the dead `.planets` / `.planetSlot` rules.
  - `appStore.test.ts` - direct `isMapPickSelected` test (single id, array branch, empty array, null, undefined).
  - `PickTargetsLayer.tsx` - `selectedKey` uses `isMapPickSelected`, so keyboard focus starts on the first
    selected target for both a string and an array.
  - `Diplomacy.tsx` chips - `role="group" aria-label="Chosen planets"` wrapper and `aria-pressed` on each chip;
    `Diplomacy.test.tsx` updated (no `pressed=false` buttons - the old PlanetCard list; chips are the only
    `pressed=true` buttons).
  - New Polish comments translated to English (`mapPick.ts`, `appStore.ts`, `Diplomacy.tsx`).
  - `Diplomacy.test.tsx` - added the empty-`exhausted` branch (no map pick, note, no chips) and the `busy`
    branch (no map pick registered, confirm disabled).
- Files: previous set plus `frontend/src/domains/strategy/StrategyPrompt.module.css`,
  `frontend/src/domains/map/components/layers/PickTargetsLayer.tsx`, `frontend/src/state/appStore.test.ts`.

### QA (Attempt 2, frontend/)

- `npx tsc --noEmit -p tsconfig.app.json` - No errors found.
- `npx eslint <changed TS files>` - No issues found (the CSS file is not covered by the ESLint config).
- `npx vitest --run src/domains/strategy/cards/Diplomacy.test.tsx src/domains/map src/state src/domains/tutorial`
  - 55 files, 433 tests passed.

### Anti-vacuity (Attempt 2, fix 1)

Reverted the normalisation in `mapPick.ts` to `selected ?? null` and ran `Diplomacy.test.tsx`:
`Diplomacy.test.tsx:101` - `expected [] to be null` and `:132` - `expected [] to be null`; 3 passed, 2 failed.
Restored the normalisation and the suite is green again (see QA above).


