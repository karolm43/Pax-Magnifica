---
id: T-0580
title: Step trail in the top bar - phases, and during a tactical action its steps and sub-steps
status: open
owner: builder
scope: frontend
created: 2026-12-14
---

## Goal

Everyone at the table (players and spectators) sees in the top bar where the round is: `Strategy · Action · Status ·
Agenda` with the finished ones ticked and the current one lit. During a tactical action the trail continues:
`1. Activation ✓ → 2. Movement → 3. Space combat → 4. Invasion → 5. Production`. The current step is lit and shows
its sub-steps (Movement: "Move ships", "Space cannon offense"; Invasion: "Bombardment", "Commit ground forces", "Space
cannon defense", "Ground combat", "Establish control"). Hovering a step shows one sentence of the rule. This replaces
the stepper list inside the tactical window (removed by T-0581).

## Context

- User decision 2026-12-14 (reference UI: a trail strip under the top bar; ours lives in the top bar). Recorded by T-0578.
- Top bar: `frontend/src/layout/SiteHeader.tsx:14-25` (`AppHeader` + `GamesBar`, `WhoAmIBadge`, `TurnStatusChip`,
  `LiveBadge`); `--map-viewport-top` = 60 px header + 54 px tabs (`frontend/src/styles/themeSharedTokens.css:29-31`) -
  the trail must not change the header height.
- Phase strip already exists inside the floating plate: `GameStatePanel.tsx:133-138` `PHASE_STEPS`, `PhaseTrack`
  `:324-344`, mounted `:1488` with `config.step` from the phase config map (`:94-131`). Reuse them: export
  `PHASE_STEPS` and the phase -> step lookup; do not copy.
- Tactical data (web-data `GameState`, `frontend/src/entities/data/types.ts`): `activeSystem:558`, `tacticalStep:560`
  (backend `src/core/game_state.py:29-44`: `ACTIVATION, MOVEMENT, SPACE_CANNON, SPACE_COMBAT, INVASION, PRODUCTION`,
  `null` outside an action; `ACTIVATION` is transient), `activeInvasion?.phase:563` (`BOMBARDMENT, COMMIT,
  SPACE_CANNON_DEFENSE, GROUND_COMBAT, ESTABLISH`), `tacticalMoved:597`, `pendingWindow?.windowType`.
- Step statuses: reuse `stepStatus` / `TACTICAL_STEPS` from
  `frontend/src/domains/game-shell/components/TacticalActionWindow/tacticalSteps.ts:7-22` (import, do not copy;
  `SPACE_CANNON` is shown as the Movement sub-step "Space cannon offense", not as its own main step).
- Tooltip sentences come from our rules summaries, not memory: R19 (activation), R03/R32 (movement), R38 (space
  cannon offense), R39 (space combat), R40 (invasion sub-steps), R33/R22 (production). Cite the section in a code comment.
- `useGameState(mapid)` as in `TacticalActionWindow.tsx:40-41`.

## Steps

1. `frontend/src/domains/game-shell/components/GameStatePanel.tsx` - export `PHASE_STEPS` and the phase -> step lookup
   (no behaviour change).
2. `+frontend/src/domains/game-shell/components/TacticalTrail/tacticalTrail.ts` - pure
   `buildTrail(gameState) -> { phases: {key,label,status}[]; steps: {key,label,status,tip,subs?}[] | null }`;
   `steps` is `null` without `activeSystem`; Activation is always `done` while an action runs; sub-steps only on the
   current main step.
3. `+frontend/src/domains/game-shell/components/TacticalTrail/TacticalTrail.tsx` - `<nav aria-label="Turn steps">`
   with an ordered list; current item `aria-current="step"`; done items carry a check; tips via `Tooltip` from `@/ds`.
   Plain layout in `+frontend/src/domains/game-shell/components/TacticalTrail/TacticalTrail.module.css` (T-0582
   polishes the look).
4. `frontend/src/layout/SiteHeader.tsx` - render `<TacticalTrail />` after `TurnStatusChip` only when `currentMapId`
   is set (in a game).
5. Tests: `+frontend/src/domains/game-shell/components/TacticalTrail/tacticalTrail.test.ts` (no action -> `steps`
   null; MOVEMENT not moved -> Activation done, Movement current, "Move ships" current; SPACE_CANNON -> Movement
   current with "Space cannon offense" current; INVASION + `GROUND_COMBAT` -> Invasion current, "Ground combat"
   current, earlier subs done; PRODUCTION -> earlier steps done or skipped);
   `+frontend/src/domains/game-shell/components/TacticalTrail/TacticalTrail.test.tsx` (navigation by role, one
   `aria-current="step"`).

## Done when

- Trail visible in the top bar for every viewer; header height unchanged; tests green and red on HEAD.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components/TacticalTrail src/layout src/domains/game-shell/components/GameStatePanel*
npx vitest --run src/domains/game-shell/components/TacticalTrail GameStatePanel
```

## Out of scope

- Removing the stepper from the tactical window (T-0581), visual polish (T-0582), backend.
