---
id: T-0819
title: The vote screen counts Predictive Intelligence only on top of ordinary votes
status: open
owner: builder
scope: frontend
created: 2026-12-20
---

## Goal

A player with Predictive Intelligence but no ordinary vote (no planet influence, no trade goods) sees no PI votes on
the vote screen and cannot switch the PI toggle on, matching the server rule committed in T-0782.

## Context

- Source: T-0782 `## Result` -> `#### Frontend follow-up` (user decision 2026-12-19, recorded in
  `docs/rules/R57.md` / `R55.md`; backend `cast_vote` already refuses PI alone, commit `a81feb92`).
- Orchestrator wrote this ticket on the user's OK 2026-12-20.
- The frontend computes PI votes itself in `frontend/src/domains/agenda/agendaView.ts` and
  `frontend/src/domains/agenda/VoteStep.tsx`; the server's `extraIfVoting` no longer includes PI.

## Steps

1. `agendaView.ts:178-179` (`ballotVotes`): `ordinary = influence + tgSpent`; PI only when `ordinary > 0`.
2. `agendaView.ts:187-194` (`availableBallotVotes`): `ordinary = voter.available + tgMax`; add PI only when
   `ordinary > 0`.
3. `agendaView.ts:73-75` (`possibleVotes`): PI seats only for a voter with ordinary seats.
4. `VoteStep.tsx:105` (`predictiveVotes`, sent as `use_predictive` at :247) and `:219` (`ToggleChip disabled`):
   require an ordinary ballot vote (selected planet influence + `tgSpent` > 0) before enabling/sending PI; clear
   `usePredictive` when the ordinary base drops to 0.
5. `agendaView.test.ts:244-251`: the PI-alone case now expects 0; add an ordinary+PI case and an
   `availableBallotVotes` case with `available + tgMax == 0`.

## Done when

- PI-alone voter: `ballotVotes` = 0, `availableBallotVotes` has no PI, PI toggle disabled.
- Planet + PI and TG + PI voters: totals as before (ordinary + PI).
- Only the vote logic changes, no layout or styling.

### Anti-vacuity

Revert step 1 -> the PI-alone `ballotVotes` test is red.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/agenda
npx vitest --run src/domains/agenda
```

## Out of scope

- Backend (`src/**`), layout/CSS, `frontend/e2e/visual/**`, `frontend/package.json`.
