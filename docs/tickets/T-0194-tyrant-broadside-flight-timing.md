---
id: T-0194
title: Tyrant's Lament broadside - flight path planned for the regrouped bolt time
status: open
owner: builder
scope: frontend
created: 2026-12-07
---

## Goal

When the Tyrant's Lament fires its broadside, every bolt flies on the path planned for the moment it is actually
fired, so the bolt, its hit flinch and its sound line up.

## Context

- Follow-up from T-0179 (`docs/tickets/T-0179-tyrants-lament-entrance-and-shot.md:143-146`): "The broadside
  regroups the Tyrant's bolt times by at most a few hundred ms, which shifts its flinch and sounds with them. In
  the flight path, `plan.to` was computed for the original time."
- `frontend/src/domains/battle/BattleVolley.tsx`: `flight.launch(volley, ...)` at `:858` plans `plan.to` before
  `tyrantBroadside` (`:579-614`, applied at `:871`) rewrites `delayMs` (`group[0].delayMs + k * TYRANT_RIPPLE_MS`,
  `:608`); sounds and flinches use the regrouped `s.delayMs` (`:1142-1144`, `:1198`), the flight uses the old one
  (`plan.to` at `:902-921`, `:942`).
- Shared dice timeline: `useBattleFx.ts:260-262`, `diceRoll.ts:63-78`.
- Logic only. No visual change beyond the bolt now landing in sync; the designer ticket T-0193 handles the look.

## Steps

1. Regroup the Tyrant's shots before the flight is planned (or re-plan the regrouped shots), so `plan.to` and the
   bolt's `delayMs` come from the same time. Non-Tyrant shots unchanged.
2. Test in `frontend/src/domains/battle/tyrantArrival.test.tsx`: for a broadside, each bolt's planned arrival equals
   its regrouped launch time plus its travel; flinch and sound times match the bolt; a non-Tyrant volley keeps its
   times exactly.

## Done when

- The new test is green and the existing Tyrant tests stay green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/battle
npx vitest --run src/domains/battle
```

## Out of scope

- `src/**`, the aura and flinch look (T-0193), other ships' volleys.
