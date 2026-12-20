---
id: T-0819
title: The vote screen counts Predictive Intelligence only on top of ordinary votes
status: done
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

## Result

Changed files:
- `frontend/src/domains/agenda/agendaView.ts` - `ballotVotes` gates PI on `influence + tgSpent > 0`;
  `availableBallotVotes` gates PI on `voter.available + tgMax > 0`; `possibleVotes` returns 0 for a voter
  with no ordinary seats (`available <= 0`).
- `frontend/src/domains/agenda/VoteStep.tsx` - computes the ordinary ballot base (picked planet influence +
  `tgSpent`), sends/checks PI only when it is > 0, disables the toggle without ordinary votes and clears
  `usePredictive` when the ordinary base drops to 0.
- `frontend/src/domains/agenda/agendaView.test.ts` - PI-alone `ballotVotes` expects 0; added ordinary+PI
  cases, `availableBallotVotes` zero-ordinary cases and PI-alone `possibleVotes` case.
- `frontend/src/domains/agenda/AgendaOverlaySpecial.test.tsx` - necessary neighbour (existing VoteStep test):
  PI opt-in test now selects planets before toggling; added toggle-disabled + cleared-on-clear test.

QA (frontend/, run in this session):
- `npx tsc --noEmit -p tsconfig.app.json` - pass.
- `npx eslint src/domains/agenda` - pass.
- `npx vitest --run src/domains/agenda` - pass (9 files, 87 tests).

Skipped checks: e2e/visual (not in scope, no e2e per ticket).
Open questions: none.

### Anti-vacuity

Temporarily reverted step 1 (`ballotVotes` PI no longer gated on `ordinary > 0`), ran
`npx vitest --run src/domains/agenda/agendaView.test.ts -t "conditional extra votes"`:
FAIL at `agendaView.test.ts:259` - `expect(ballotVotes(v, [], true, 0)).toBe(0)` received 6.
Restored the gate; the same run passes (1 passed).

### Attempt 2

- `agendaView.ts` - added `ordinaryBallotVotes(voter, picked, tgSpent)` and `predictiveBallotVotes(voter, wanted, ordinary)` as the single PI gate, now used by `ballotVotes`, `availableBallotVotes`, `possibleVotes` and `VoteStep`. `possibleVotes` gates PI on `available + (tradeGoodsVotes ?? 0) + (commoditiesVotes ?? 0) > 0`.
- `VoteStep.tsx` - deleted its local ordinary sum and PI gate; uses the shared helpers. When PI is ready but disabled for lack of an ordinary vote, the chip's `aria-label` gains ` - needs an ordinary vote` (visible label unchanged).
- `agendaView.test.ts` - added `possibleVotes` cases for TG-only and commodities-only voters with PI ready (expect 3 seats).
- `AgendaOverlaySpecial.test.tsx` - asserts the disabled PI chip by role/name including "needs an ordinary vote", and that the reason disappears after "All ready" and returns after "Clear".
- QA (frontend/): `npx tsc --noEmit -p tsconfig.app.json` pass; `npx eslint src/domains/agenda` pass; `npx vitest --run src/domains/agenda` 9 files / 87 tests pass.
- Anti-vacuity: in `possibleVotes` temporarily narrowed `ordinarySeats` to `voter.available`; `npx vitest --run src/domains/agenda/agendaView.test.ts -t "possible votes"` failed at `agendaView.test.ts:139` (`expected 3, received 0`, TG-only case). Restored the sum; full agenda suite passes (included in the green run above).
