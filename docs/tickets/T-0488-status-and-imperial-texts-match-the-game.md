---
id: T-0488
title: Status and Imperial windows show PAX objective text, system names and the real game-over reason
status: done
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

## Result

Changed files:

- `frontend/src/domains/victory/endReason.ts` (new): shared `endReasonText(endReason, opts)` plus
  `reasonText(gameState, vpsToWin, round)` moved verbatim from VictoryScreen. Generic fallbacks
  ("The round limit was reached…", "Someone reached the victory point goal.") only when the
  round/VP numbers are absent.
- `frontend/src/domains/victory/VictoryScreen.tsx`: local `reasonText` deleted, imports the shared one.
- `frontend/src/domains/strategy/cards/Imperial.tsx`: objective name/text/points now via
  `getPublicObjective(option.key)` (PAX/errata-aware) instead of the raw static map (PT-15).
- `frontend/src/domains/game-shell/components/StatusPhasePanel/StatusPhasePanel.tsx`: objective
  text via `getPublicObjective` in `ScoreStep` and the step tooltip (PT-15); `systemName` from the
  existing `useActivityContext` lookup (the same one `ExcessNotice` in this file uses) passed to
  `FleetPoolStatusMeter`, so the meter names the system instead of the raw position (PT-11);
  the game-over line appends `reasonText(gameState, …)` (PT-19).
- `frontend/src/domains/tutorial/coachHint.ts`: `CoachContext` gains optional `endReason`,
  `vpsToWin`, `round`, `maxRounds`; the winner hint now uses `endReasonText(...)` instead of
  always claiming the VP goal (PT-19). Optional fields keep every existing `CoachContext`
  literal (fixture, guide tests) compiling unchanged.
- Tests: `StatusPhasePanel.test.tsx` (PAX text in ScoreStep; full-panel fleet meter names
  Mecatol Rex for position 101/tile 18; game over by `no_objectives` names the reason),
  new `Imperial.test.tsx` (official text without a variant; PAX text/name with one),
  `coachHint.test.ts` (`no_objectives`, `round_limit` with and without numbers,
  `victory_points`, and the legacy no-reason fallback).

QA (inside `frontend/`, real output this session):

- `npx tsc --noEmit -p tsconfig.app.json` → exit 0, no errors (re-run after anti-vacuity restore: clean).
- `npx eslint src/domains/strategy/cards src/domains/game-shell/components/StatusPhasePanel src/domains/victory src/domains/tutorial` → exit 0 (re-run on the changed files after restore: clean).
- `npx vitest --run src/domains/strategy/cards src/domains/game-shell/components/StatusPhasePanel src/domains/victory src/domains/tutorial` → 29 files, 222 tests passed.
- Skipped: backend QA (frontend-only ticket, per instructions); `npm run build` (no imports/assets/Vite config changed beyond a new module inside an existing folder).

### Anti-vacuity

Production changes were temporarily disabled by editing only my own files, the new tests run, then restored:

- Status (step 2 reverted: ScoreStep text dropped, `systemName` prop removed, reason sentence removed):
  `StatusPhasePanel.test.tsx` → 3 failed / 4 passed, including
  `AssertionError: expected 'Game over — letnev wins.' to contain 'No public objectives remain'`
  and the PAX-text and fleet-meter tests failing. Restored → all 7 pass.
- Imperial + coach: `getPublicObjective` replaced with `undefined` and the coach winner line
  reverted to the old generic sentence → `Imperial.test.tsx` 2 failed, `coachHint.test.ts` 1 failed
  (`expected 'Someone reached the victory point goa…' to contain 'No public objectives remain'`).
  Restored → targeted re-run `Imperial.test.tsx + StatusPhasePanel.test.tsx + coachHint.test.ts`: 23 passed.

Open questions / follow-up (not blockers for this ticket's scope):

- `useCoachContext.ts` (out of scope here) does not yet populate the new optional `CoachContext`
  end-reason fields, so the live coach hint falls back to the previous VP-goal wording until a
  follow-up wires `gameState.endReason`/`maxRounds` and the web-data counters through. The hint
  function itself and its tests cover all three reasons.
- The fleet meter now shows the bare system name ("Mecatol Rex", via `resolveSystemName`),
  matching `ExcessNotice` in the same panel, rather than the `systemDisplayName`
  "Mecatol Rex (101)" form suggested in the ticket context. Either satisfies "names the system";
  flagging in case the position suffix is wanted uniformly.

### Attempt 2

Reviewer CHANGES_REQUESTED addressed:

1. SHOULD_FIX — wiring: `frontend/src/domains/tutorial/useCoachContext.ts` now populates
   `endReason` (`gameState.endReason ?? null`), `maxRounds` (`gameState.maxRounds ?? null`),
   `vpsToWin` (`gameData?.vpsToWin`) and `round` (`gameData?.gameRound`), so PT-19 reaches the
   app. New test `frontend/src/domains/tutorial/useCoachContext.test.tsx` renders the real
   `CoachSection` (real `useCoachContext`, only its data hooks mocked) and asserts by visible
   text (`getByText`): `no_objectives` → "No public objectives remain…";
   `round_limit` → "Round 10 has ended…" (maxRounds 10 vs round counter 9, so the limit field
   is proven); `victory_points` → "Reached 10 victory points in round 9."
2. NIT — `endReason.ts`: explicit `case "victory_points"`; the default (unknown/null reason)
   now returns the neutral "The game has ended." and never claims a VP win. `coachHint.test.ts`
   updated: an unknown reason with VP counters present must say "The game has ended" and must
   contain neither "victory point goal" nor "Reached 10 victory points".
3. NIT — StepTip PAX test: `StepTip` is now exported from `StatusPhasePanel.tsx` and
   `StatusPhasePanel.test.tsx` renders it with a `revealed` log entry for `corner` under PAX
   variant data, asserting the PAX text shows and the official text does not.

QA (inside `frontend/`, real output this session, after restoring the anti-vacuity edits):

- `npx tsc --noEmit -p tsconfig.app.json` → exit 0, no errors.
- `npx eslint src/domains/strategy/cards src/domains/game-shell/components/StatusPhasePanel src/domains/victory src/domains/tutorial` → exit 0, no issues.
- `npx vitest --run src/domains/strategy/cards src/domains/game-shell/components/StatusPhasePanel src/domains/victory src/domains/tutorial` → 30 files, 226 tests passed (attempt 1 was 222; +3 `useCoachContext`, +1 StepTip).
- Skipped: backend QA (frontend-only ticket).

#### Anti-vacuity (attempt 2)

All three production changes were disabled together by editing only my own files, the tests run,
then restored: wiring lines removed from `useCoachContext.ts`, StepTip text lookup dropped,
`endReason.ts` reverted to the old default-only VP wording. Run over
`useCoachContext.test.tsx + coachHint.test.ts + StatusPhasePanel.test.tsx` → 5 failed / 20 passed:

- all 3 `useCoachContext` cases failed (hint fell back to the generic line);
- `coachHint`: `AssertionError: expected 'Reached 10 victory points in round 7.…' to contain 'The game has ended'`;
- `StepTip revealed card - PAX public objective text` failed.

Restored → full folder QA green again (226 passed, above).
