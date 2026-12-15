---
id: T-0580
title: Step trail in the top bar - phases, and during a tactical action its steps and sub-steps
status: done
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

## Result

### Changed files

- `frontend/src/domains/game-shell/components/GameStatePanel.tsx` - exported `PhaseStep`, `PHASE_STEPS` and `phaseToStep(phase)` (no behaviour change).
- `+frontend/src/domains/game-shell/components/TacticalTrail/tacticalTrail.ts` - pure `buildTrail(gameState)` -> phases + tactical steps/sub-steps; reuses `TACTICAL_STEPS` / `stepStatuses`, tips cite R19/R03/R32/R38/R39/R40/R33/R22 in comments.
- `+frontend/src/domains/game-shell/components/TacticalTrail/TacticalTrail.tsx` - `<nav aria-label="Turn steps">`, ordered lists, one `aria-current="step"` on the deepest current leaf, done ticks, `Tooltip` from `@/ds`.
- `+frontend/src/domains/game-shell/components/TacticalTrail/TacticalTrail.module.css` - plain layout on DS tokens, constrained to the fixed header height.
- `frontend/src/layout/SiteHeader.tsx` - renders `<TacticalTrail />` after `TurnStatusChip` only when `currentMapId` is set.
- `+frontend/src/domains/game-shell/components/TacticalTrail/tacticalTrail.test.ts`, `+.../TacticalTrail.test.tsx` - pure and component tests.
- On this Windows checkout `tsconfig.app.json`'s `src` include drops `TacticalTrail.test.tsx` as a case-insensitive duplicate of `tacticalTrail.test.ts`; a type-only `import type {} from "./TacticalTrail.test.tsx"` in the pure test keeps the file in the typed ESLint project (no runtime effect). Production imports use explicit `.tsx` extension like `FactionBoard`.

### QA

```text
cd frontend; npx tsc --noEmit -p tsconfig.app.json
(no output, exit code 0)

npx eslint src/domains/game-shell/components/TacticalTrail src/layout src/domains/game-shell/components/GameStatePanel.tsx
(no output, exit code 0)

npx vitest --run src/domains/game-shell/components/TacticalTrail src/layout GameStatePanel
 ✓ src/domains/game-shell/components/TacticalTrail/tacticalTrail.test.ts (7 tests)
 ✓ src/domains/game-shell/components/GameStatePanel.eventChip.test.tsx (1 test)
 ✓ src/domains/game-shell/components/GameStatePanel.test.tsx (7 tests)
 ✓ src/domains/game-shell/components/TacticalTrail/TacticalTrail.test.tsx (4 tests)
 Test Files  4 passed (4)
      Tests  19 passed (19)
```

Skipped: backend QA (frontend-only change), `npm run build` (not in ticket QA; no Vite config/assets changed), full frontend suite. `src/layout` currently has no own test file; it was included in the vitest run above.

### Anti-vacuity

1. Temporarily changed `tacticalTrail.ts` final return to `steps: null`, ran `npx vitest --run src/domains/game-shell/components/TacticalTrail`:
   - Both files failed: 6 failed / 5 passed total (pure `buildTrail` cases + component cases).
   - Component failures captured: `TacticalTrail.test.tsx:35` (`getByRole("list", { name: "Tactical action steps" })` missing) and `TacticalTrail.test.tsx:76` (`expect(current[0]).toHaveTextContent("Space cannon offense")`, received "Action").
   Restored `return { phases, steps };`.
2. Temporarily changed the sub-step `aria-current={subCurrent ? "step" : undefined}` to `aria-current={undefined}`, ran `npx vitest --run src/domains/game-shell/components/TacticalTrail/TacticalTrail.test.tsx`:
   - `renders the trail as one navigation landmark with a single current item` failed at `TacticalTrail.test.tsx:41`: `expect(current).toHaveLength(1)` expected 1, received 0.
   - `lights Space cannon offense under Movement and stays single-current under StrictMode` failed at `TacticalTrail.test.tsx:75`: `expect(current).toHaveLength(1)` expected 1, received 0.
   Restored the expression; green run above (19 passed).

### Open questions

- None. Visual polish (including final trail styling/wrapping) is left to T-0582.

### Attempt 2

Addressed review:

1. Renamed the pure module/test to `TacticalTrail/trailSteps.ts` and `TacticalTrail/trailSteps.test.ts`; updated imports in `TacticalTrail.tsx` and the test, and removed the `import type {} from "./TacticalTrail.test.tsx"` workaround.
   - `npx tsc --noEmit -p tsconfig.app.json --listFiles | Select-String TacticalTrail` output includes all four files: `trailSteps.ts`, `TacticalTrail.tsx`, `TacticalTrail.test.tsx`, `trailSteps.test.ts`.
2. Replaced the duplicate spectator test in `TacticalTrail.test.tsx` with a spectator-specific case: `INVASION` + `GROUND_COMBAT` with `activePlayer: null`, asserting one `aria-current="step"` on "Ground combat" and the "Invasion steps" list rendered.
3. Added compact selection logic to `trailSteps.ts` (`compactTrail`, `selectTrail`): narrow space keeps only the active phase and the current step group (with its sub-steps), so the current step is never clipped by `overflow: hidden`. `TacticalTrail.tsx` chooses compact mode with a jsdom-safe, StrictMode-safe `matchMedia("(max-width: 1200px)")` hook and marks the nav with `data-compact`. Added `selectTrail compact mode` tests in `trailSteps.test.ts` (wide unchanged, Invasion group + subs, Movement group + both subs, phases-only).
4. `GameStatePanel.tsx` `PhaseTrack` now receives `phase` and resolves its step through the single `phaseToStep(phase)` mapping; render uses `<PhaseTrack phase={phase} />` (no `config.step` read).

QA (final run):

```text
npx tsc --noEmit -p tsconfig.app.json
TypeScript: No errors found  (TSC_EXIT=0)

npx eslint src/domains/game-shell/components/TacticalTrail src/layout src/domains/game-shell/components/GameStatePanel.tsx
ESLint: No issues found  (ESLINT_EXIT=0)

npx vitest --run src/domains/game-shell/components/TacticalTrail src/layout GameStatePanel
 ✓ src/domains/game-shell/components/TacticalTrail/trailSteps.test.ts (11 tests)
 ✓ src/domains/game-shell/components/GameStatePanel.eventChip.test.tsx (1 test)
 ✓ src/domains/game-shell/components/GameStatePanel.test.tsx (7 tests)
 ✓ src/domains/game-shell/components/TacticalTrail/TacticalTrail.test.tsx (4 tests)
 Test Files  4 passed (4)
      Tests  23 passed (23)
```

Skipped: backend QA, `npm run build`, full frontend suite (same as attempt 1; frontend-only scope).

Anti-vacuity (attempt 2, compact selection): temporarily changed `selectTrail` to always return `trail`, ran `npx vitest --run src/domains/game-shell/components/TacticalTrail/trailSteps.test.ts`: 3 failed / 8 passed, failures at `trailSteps.test.ts:150` (`phases` expected `["action"]`, received all four), `:171` (`steps` expected `["MOVEMENT"]`, received all five), `:187` (`phases` expected `["action"]`). Restored `return compact ? compactTrail(trail) : trail;`; green run 11 passed. Rename and `PhaseTrack` mapping are refactors with unchanged behaviour.
