---
id: T-0442
title: Diplomacy - planets to ready are picked on the map, not from a card list
status: open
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
