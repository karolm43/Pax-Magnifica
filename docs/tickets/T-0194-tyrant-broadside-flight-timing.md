---
id: T-0194
title: Tyrant's Lament broadside - flight path planned for the regrouped bolt time
status: done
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

## Result

Took the second branch of Step 1 ("re-plan the regrouped shots"): the planner re-times bolts by
queue position, not by their own `delayMs`, so handing it pre-regrouped delays cannot guarantee the
regrouped time per bolt. Instead the regrouped rounds are re-aimed after the plan.

Changed files:

- `frontend/src/domains/battle/BattleVolley.tsx`
  - `retime(s, { launch, land })` (new): slides a regrouped round's path by the motion of its own
    hull to its new launch and of its target to its new landing; recomputes `len`/`angle`, moves
    `gun` with the hull. `cx/cy` (arc control point, only read by missiles) slide with the chord.
  - `retimeBroadside(list, plans, flight)` (new): for every round whose `delayMs` the broadside
    changed, samples the shooter and the target with `FlightDirector.locate` at the old and the new
    time (`plan.delayMs` -> `s.delayMs`, landing = delay + `travelOf(s)`) and re-aims it. Rounds
    whose time did not change, rounds without a plan, and a director that cannot `locate` are
    returned exactly as planned. Non-Tyrant shots never enter (only `tyrantBroadside` changes a time).
  - The shot list is now built first (`fired`) and regrouped after: `retimeBroadside(tyrantBroadside(fired), ...)`.
  - Everything downstream (blast, sounds, flinch, muzzle slit, impact) reads the same `list`, so it
    now all comes from one time. T-0193's `flinchTarget` / relic hull flinch untouched. `tyrantBroadside`
    itself untouched.
- `frontend/src/domains/battle/tyrantArrival.test.tsx`
  - `movingFlight` (new): a director that plans from, and samples with `locate`, one moving world
    (target sliding 0.3 px/ms), so "aimed at the old time" and "aimed at the new one" differ.
  - New `describe("Tyrant's Lament broadside flight (T-0194)")`:
    1. broadside of three dice (100/400/700 -> 100/220/340): each beam leaves at its regrouped time,
       each impact fires at launch + `TRAVEL_MS` and sits exactly where the target will be at that
       arrival; the hull flinch (`animate` delay) matches each arrival; the muzzle report is heard at
       the regrouped launch times and the hit sound at the regrouped arrivals (fake timers).
    2. a volley without the Tyrant keeps its planned launches (100/400/700), arrivals and impact
       places exactly.
  - The file now mocks `./battleSound` (`playBattleSound`) with the original module spread, so
    `BattleFleet`'s `preloadBattleSounds` stays real.

QA (all in `frontend/` unless noted):

- `npx tsc --noEmit -p tsconfig.app.json` - clean (exit 0).
- `npx eslint src/domains/battle` - clean (exit 0).
- `npx vitest --run src/domains/battle` - 42 files, 411 tests passed.
- `uv run pytest -q tests/test_tickets.py` (repo root) - 6 passed.

Checked the new test is not vacuous: with `retimeBroadside` removed it fails
("expected 910 to be close to 964", i.e. the impact still sits where the target was at the old
time); restored afterwards.

Skipped: no backend QA (`src/**` untouched); no `npm run build` (no import/asset/Vite change);
no e2e.

Open questions / notes for the reviewer:

- `locate` is documented "for effects that are not a volley" (T-0144 era). It is used here only for
  a *difference* between two times, and only after `launch` has set the tracks, so it reads the plan
  just made. If a second director API for "place at a time" appears later, this is its caller.
- The target sample includes the plan's own hit kick (scheduled at the old landing). For a landing
  moved later by up to 2 x `TYRANT_RIPPLE_MS` the sampled point can be a few px into the jolt; left
  as is because the flinch itself also starts at the new arrival.
- The muzzle/`gun` sample likewise includes the capital-ship recoil pulse from the old time.
