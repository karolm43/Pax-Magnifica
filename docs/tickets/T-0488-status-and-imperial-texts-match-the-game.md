---
id: T-0488
title: Status and Imperial windows show PAX objective text, system names and the real game-over reason
status: open
owner: builder
scope: frontend
created: 2026-12-13
---

## Goal

In a PAX game the Imperial window and the Status phase window show the PAX text of each public objective, not the
official one (PT-15). The fleet-pool meter in the Status window says "Largest fleet: 2 in Mecatol Rex (101)"
instead of "2 in 101" (PT-11). When a game ends because the objectives ran out or the round limit hit, the Status
window and the coach hint give that reason instead of saying the VP goal was reached (PT-19).

## Context

- Findings: `docs/audit/playtest_2026-12-13/REPORT.md` PT-15 (`pax-6p/000874.png`), PT-11 (`pax-3p/000454.png`),
  PT-19 (`pax-6p/000874__end.png`).
- PT-15: `frontend/src/domains/strategy/cards/Imperial.tsx:4,26,169` builds a map from the raw static
  `publicObjectives`; `frontend/src/domains/game-shell/components/StatusPhasePanel/StatusPhasePanel.tsx:64,365,624`
  does the same. Variant-aware helper: `frontend/src/entities/lookup/publicObjectives.ts:7-8` `getPublicObjective(alias)`
  (overlays PAX/errata via `entities/lookup/variantData.ts:84-92`). Existing callers to copy:
  `BottomHandDock/HandCard.tsx:128`, `ActivityPanel/Named.tsx:156`, `setup/GameSetupOverlay.tsx:544`.
- PT-11: `StatusPhasePanel.tsx:253` renders `<FleetPoolStatusMeter pool={alloc.f} ships={ships} />` without
  `systemName`; `frontend/src/domains/map/components/FleetPoolWarning.tsx:142,150,185` falls back to the raw
  position. Helper `frontend/src/entities/lookup/systems.ts:17-20` `systemDisplayName(systemId, position)` needs the
  tile id: map position -> tile id from the board data the panel already has (find the existing position->system
  lookup used by other map windows; do not add a new one).
- PT-19: `frontend/src/domains/tutorial/coachHint.ts:110-113` (always "Someone reached the victory point goal");
  `StatusPhasePanel.tsx:188-193` ("Game over - X wins." without reason); wording source
  `frontend/src/domains/victory/VictoryScreen.tsx:83-96` `reasonText(gameState, vpsToWin, round)` on
  `gameState.endReason` (`entities/data/types.ts:696`). Extract `reasonText` into a shared pure helper
  (e.g. `+frontend/src/domains/victory/endReason.ts`) used by all three; do not copy the strings.
- Tests: `StatusPhasePanel.test.tsx`, `frontend/src/domains/strategy/cards/Imperial.blocked.test.tsx`,
  `frontend/src/domains/tutorial/coachHint.test.ts`.

## Steps

1. `frontend/src/domains/strategy/cards/Imperial.tsx` - objective text via `getPublicObjective`.
2. `frontend/src/domains/game-shell/components/StatusPhasePanel/StatusPhasePanel.tsx` - objective text via
   `getPublicObjective`; pass `systemName` to `FleetPoolStatusMeter`; game-over line appends the end reason.
3. `+frontend/src/domains/victory/endReason.ts` - `reasonText` moved here; `VictoryScreen.tsx` imports it.
4. `frontend/src/domains/tutorial/coachHint.ts` - the winner hint uses the end reason.
5. Tests: `StatusPhasePanel.test.tsx` (PAX variant objective text shown; meter names the system; game over by
   `no_objectives` says so), a PAX case for Imperial (new `+frontend/src/domains/strategy/cards/Imperial.test.tsx`
   or the existing blocked test file), `coachHint.test.ts` (`round_limit` / `no_objectives` wording).

## Done when

- PAX objective text in both windows; system names in the meter; the end reason everywhere a game-over line shows.
- Tests of step 5 green; `### Anti-vacuity`: the PAX Status test fails with step 2 reverted.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/strategy/cards src/domains/game-shell/components/StatusPhasePanel src/domains/victory src/domains/tutorial
npx vitest --run src/domains/strategy/cards src/domains/game-shell/components/StatusPhasePanel src/domains/victory src/domains/tutorial
```

## Out of scope

- Status window height/scroll cue (T-0499); `FleetPoolWarning.tsx` itself beyond what step 2 needs; backend.
