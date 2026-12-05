---
id: T-0049
title: Agenda window - logic as pure functions, small components, tests for every step
status: done
owner: builder
scope: frontend
created: 2026-12-04
---

## Goal

Nothing changes on the screen. The agenda window is split into small parts and covered by tests, so that the redesign (T-0045) touches only
layout, style and motion.

## Context

- Read `docs/tickets/T-0045-agenda-window-redesign.md` first, above all "Handoff of the first session": the controls to keep with their lines, the
  test setup and the guards.
- `frontend/src/domains/agenda/AgendaOverlay.tsx` (about 1480 lines), `AgendaOverlay.module.css`; tests today: `AgendaMapPick.test.ts`, `AgendaPassButtons.test.tsx`.
- Rules of the phase: `docs/rules/R51.md`. The client computes no result, it shows what the backend sends.

## Steps

1. `agendaView.ts`, pure and without React: state of a seat (voted, abstained, blocked, voting now, waiting), real and possible votes, voting order, seats of the half circle, outcome
   colours and kinds, votes of the current ballot, why the cast button is disabled, and one sentence per step: what happens now and whom the table waits for.
2. Split the window: `Senate.tsx`, `AgendaCard.tsx`, `Outcomes.tsx`, `AgendaHistory.tsx`, `Ballot.tsx` with one component per step, `CouncilWindow.tsx`; `AgendaOverlay.tsx` keeps its
   export. Same markup, class names, roles, labels and texts as before. No change in the CSS.
3. Comments in moved code become short and English; what only repeats the code goes.
4. Tests: `agendaView.test.ts` for every function; `AgendaOverlay.test.tsx` renders each step (REVEAL, VOTE, TIEBREAK, COUNTED, RESOLVED, COMPLETE) as the acting player and as a
   waiting one, and each special case of the handoff list with its control and the API call it makes. Query by role.

## Done when

- The new tests of step 4 pass on the old component first (write them before the split) and unchanged after the split.
- No file in `domains/agenda` is longer than about 400 lines, except the CSS.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/agenda
npx vitest --run src/domains/agenda
```

## Out of scope

- Any visible change, new texts on the screen (the sentence of step 1 is only exported and tested), the tutorial, backend.

## Result

Status: review. Nothing on screen changes; the window is now pure logic + one component per part.

### Files (`frontend/src/domains/agenda/`, lines)

| Lines | File | What |
| --- | --- | --- |
| 220 | `agendaView.ts` (new) | pure view logic, no React |
| 65 | `AgendaOverlay.tsx` | gate only: open / map bar / return pill / `CouncilWindow`; keeps its export |
| 273 | `CouncilWindow.tsx` (new) | portal, top bar, trade, grid, `Podium` (card + outcomes + history) |
| 248 | `Senate.tsx` (new) | `FactionSeat` + the chamber, roster and legend |
| 76 | `AgendaCard.tsx` (new) | the agenda card, `CovertBox`, `EmptyAgenda`, lore |
| 267 | `Outcomes.tsx` (new) | outcome rows, `OutcomeInfo`, `RiderChip`, manual input |
| 82 | `AgendaHistory.tsx` (new) | riders on the agenda and the resolved history |
| 398 | `Ballot.tsx` (new) | speaker head, waiting note; REVEAL / TIEBREAK / COUNTED / RESOLVED / COMPLETE |
| 231 | `VoteStep.tsx` (new) | VOTE: planets, Predictive Intelligence, Executive Order, Xander, GR, RG |
| 33 | `usePlayers.ts` (new) | `Look` / `lookOf` (moved out of the window) |
| 273 | `agendaView.test.ts` (new) | every pure function |
| 172 | `AgendaOverlay.test.tsx` (new) | six steps as actor and waiting + the chamber |
| 283 | `AgendaOverlaySpecial.test.tsx` (new) | every special case |
| 172 | `agendaOverlayHarness.tsx` (new) | mocked hooks, fixtures, reset, render helper |

`AgendaOverlay.module.css` is untouched (941). All other files are ≤ 398 lines. The test file was split in two so the ~400-line cap holds; the test bodies are unchanged.

### `agendaView.ts`

`votingOrder`, `seatState` (voted / abstained / blocked / now / waiting), `realVotes`, `possibleVotes` (Predictive Intelligence, capped by the free seats), `hemicycleSeats`, `outcomeColor`, `outcomeKind`, `tradeGoodVoteMax` (Executive Order + Xander), `ballotVotes`, `availableBallotVotes`, `castBlockReason` (busy / no-outcome / no-votes / bound-outcome), `stepActor`, `stepSentence`. Constants `MAX_SEATS_PER_PLAYER`, `OUTCOME_PALETTE`, `HEMI`. `stepSentence` is exported and tested but not rendered (per scope).

### Test coverage

- Steps, each as the acting player and as a waiting one: REVEAL (`agendaReveal`), VOTE (`agendaVote` / `agendaAbstain`), TIEBREAK (`agendaDecide`), COUNTED (`agendaConfirm`), RESOLVED (`agendaContinue`, next-agenda and last-agenda labels), COMPLETE (`nextPhase`, disabled without `canAdvancePhase`).
- Special cases with their control and call: Covert Legislation (hidden card), Miscount Disclosed (continue label `Vote on …`), Elect Planet (list inert, map pick store), manual agenda (text field → vote), manual tiebreak (`Resolve as chosen` → `agendaDecide`), public riders + chooser order (`agendaRiderOrder`) + waiting chooser, unresolvable (`agendaDiscard`), Genetic Recombination (bound vote, abstain disabled), Representative Government (1 vote, planets hidden), Executive Order (trade-good stepper, `Back to the action phase`), Xander (commodities toggle), Predictive Intelligence (+3 opt-in), trade from the council (opens the table), No whens / No afters (`postReactionPrefs`), Show board / return pill, chamber seats + roster + legend.
- Queries by role (`dialog`, `button`, `list`, `status`, `img`, `group`) and `within`.

### Proof the tests passed on the old component first

Before any production file was created, `AgendaOverlay.test.tsx` (single file, 22 tests) against the untouched 1484-line `AgendaOverlay.tsx`:

```
Test Files  1 passed (1)
     Tests  22 passed (22)
```

The same test bodies still pass after the split (now 44 tests including `agendaView.test.ts`): no assertion, role, label or text changed.

### QA (run in this session, `frontend/`)

- `npx tsc --noEmit -p tsconfig.app.json` — no errors in `domains/agenda` (or any file I touched). The command still exits 1 on `src/domains/tutorial/*` (`gameNeed.ts`, `milestones.ts`, `TutorialTour.tsx`), another worker's area; reported, not touched.
- `npx eslint src/domains/agenda` — clean (no output).
- `npx vitest --run src/domains/agenda` — `Test Files 5 passed (5)`, `Tests 44 passed (44)`.
- Bonus guard for this edit: `uv run pytest -q tests/test_tickets.py` — 3 passed.

### Skipped

- `npm run build`, `npm run e2e`, pictures and browser checks — not part of this ticket; no server on :8000/:5173 was started, `saves/` untouched.
- Full-project `tsc` cannot be green while the tutorial worker's files are broken.

### Open questions

- None. `stepSentence` phrasing is a proposal for T-0045 step 3 ("You reveal agenda N." / "Waiting for Sol to vote."); it is only exported and tested here.

