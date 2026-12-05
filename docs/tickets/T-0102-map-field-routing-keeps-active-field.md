---
id: T-0102
title: Decision windows keep the map on the field the player is filling
status: done
owner: builder
scope: frontend
created: 2026-12-05
---

## Goal

In any decision window with two or more map fields (systems or planets), a map click always lands in
the field the player is currently filling. Today, once every map field has at least one answer, the
map silently jumps back to the FIRST field; clicks on the second field's glowing targets are swallowed
with no feedback. Example reported by the user: Al'raith Ix Ianovar (Vuil'raith Cabal breakthrough) —
2 ingress tokens picked, 1 gravity rift picked, the 2nd gravity rift click did nothing.

## Context

- Pure frontend routing bug, no rule change.
- `frontend/src/domains/offers/DecisionFields.tsx:502-515` — `mapKey` = first map field with an empty
  answer, else `onMap[0]`. The fallback is the bug; also a `multi` field with 1 of 2 answers counts
  as "answered", so it loses the map before it is full.
- `frontend/src/domains/offers/GroupedMapField.tsx:159,178,185` — a field with `mapActive=false`
  registers no pick, no claim handler and no `MapPickStatus`, i.e. it is inert.
- `frontend/src/domains/offers/MapPickStatus.tsx:37-94`, `frontend/src/domains/strategy/mapPick.ts:23-63`,
  `frontend/src/state/appStore.ts:197-198,531-552` (one top pick glows and takes clicks).
- `frontend/src/domains/map/components/MapTile.tsx:133-170` — a click on a non-target while a pick is
  active is dropped on purpose (keep that).

## Steps

1. `DecisionFields.tsx` — replace the `mapKey` rule with an explicit active map field:
   - state `activeMapKey`; initial = first map field that is not full;
   - a field is "full" when a `choice` has a value, or a `multi` has `max` answers;
   - when the active field becomes full, advance to the next map field that is not full (in order);
   - when all fields are full, keep the last active field (never jump back to the first);
   - the player can make any map field active by clicking its header/section (see step 2);
   - if the active field disappears (`when` hides it), fall back to the first not-full field.
2. `GroupedMapField.tsx` — an inactive map field renders a clear clickable affordance
   ("Pick on map" button, `role="button"`, accessible name contains the field label) that calls
   back to `DecisionFields` to become active. The active field keeps today's `MapPickStatus`.
3. `frontend/src/domains/offers/__tests__/` (or the existing DecisionFields test file) — vitest cases:
   - two `multi` system fields (max 2 each): pick 1 in A → A stays active; pick 2nd in A → B active;
     pick 1 in B → B stays active; pick 2nd in B → B registered both (no jump to A);
   - all fields full → the last active field stays active;
   - clicking the inactive field's "Pick on map" moves the map to it.

## Done when

- In a window with two map fields, every glowing-target click is recorded in the field the player is
  filling; the map never jumps back to an earlier field on its own.
- An inactive map field shows how to activate it.
- New vitest cases above pass; existing `frontend/src/domains/offers` tests stay green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/offers
npx vitest --run src/domains/offers
```

## Out of scope

- Backend (`src/`), the Cabal input spec (T-0103 replaces it with a paired field).
- `TransitDiodesPicker.tsx`, `SlotsMapField.tsx`, `UnitMovesField.tsx`, `RouteNumbersField.tsx`.
- Visual redesign of the decision window (designer ticket later).

## Result

Status: review (builder, 2026-12-05).

Changed files:

- `frontend/src/domains/offers/DecisionFields.tsx` — replaced the derived `mapKey` (first empty
  field, else first field) with explicit `activeMapKey` state. A field is full when a `choice`
  has a value or a `multi` has `max` picks; when the active field becomes full the map advances
  to the next not-full field in order and stays on the last field once everything is full.
  An effect falls back to the first not-full field when the active one disappears (`when`).
  `onActivateMap` is threaded to `DecisionField`/`ChoiceField`/`GroupedMapField`.
- `frontend/src/domains/offers/GroupedMapField.tsx` — inactive map fields now render a
  `button` ("Pick on map", accessible name `Pick <field label> on the map`) that activates
  the field; the active field keeps `MapPickStatus`.
- `frontend/src/domains/offers/DecisionFields.mapRouting.test.tsx` — new vitest file: two `multi`
  system fields (max 2) with the A-then-B click sequence, all-full keeps the last field, and
  "Pick on map" moves the selection back to the inactive field.

QA (inside `frontend/`, all run in this session):

- `npx tsc --noEmit -p tsconfig.app.json` — exit 0, no output.
- `npx eslint src/domains/offers` — exit 0, no output.
- `npx vitest --run src/domains/offers` — 13 files / 62 tests passed.

Skipped checks: full frontend suite, `npm run build`, e2e (out of scope for this targeted fix).

Open questions: none.

