---
id: T-0306
title: Tutorial and guides stop telling the speaker to press Next phase
status: open
owner: builder
scope: frontend
created: 2026-12-09
---

## Goal

The How-to-play chapters and the phase guides say what the game does since T-0276: once nobody has anything
pending, the next phase starts by itself. No text tells the speaker to press "Next phase" or to end a phase.

## Context

- T-0276 (automatic phase advance, `src/core/phase_flow.py:76-90`) and T-0289 (coach hints) already changed the
  behaviour and the coach copy; T-0289 left these lines out of scope
  (`docs/tickets/T-0289-stale-speaker-advance-leftovers.md:155-157`).
- Stale player-facing lines:
  - `frontend/src/domains/tutorial/tutorialContent.ts:152` - "The speaker ... advances the game to the next phase
    when everyone is done."
  - `frontend/src/domains/tutorial/tutorialContent.ts:229` - "...the speaker returns the Strategy Cards with Next
    phase."
  - `frontend/src/domains/tutorial/tutorialContent.ts:230` - "The speaker's Next phase starts a new round..."
  - `frontend/src/domains/tutorial/guides/agenda.ts:80` - "The speaker continues, then ends the phase."
  - `frontend/src/domains/tutorial/guides/status.ts:6` - header comment "the speaker returns the cards with
    \"Next phase\"".
- Correct wording to match: `frontend/src/domains/tutorial/coachHint.ts:171` ("Everyone is done - the next phase
  starts by itself."), `frontend/src/domains/tutorial/tourSteps.ts:454`.
- Existing guard covers coach hints only: `frontend/src/domains/tutorial/coachHint.test.ts:172-191`.
- Keep: `src/core/actor.py:298` speaker fallback (deliberate, T-0289) and backend comments.

## Steps

1. `frontend/src/domains/tutorial/tutorialContent.ts`, `frontend/src/domains/tutorial/guides/agenda.ts`,
   `frontend/src/domains/tutorial/guides/status.ts` - rewrite the lines above: phases advance by themselves when
   everyone is done; the speaker still breaks ties and votes first where the rules say so.
2. `+frontend/src/domains/tutorial/phaseCopy.test.ts` - every chapter text and every guide string contains no
   "Next phase" button instruction and no "speaker ... advances / ends the phase" (regex as in
   `coachHint.test.ts:172-191`).

## Done when

- No tutorial chapter or guide tells a player to press Next phase; the new test fails if such a line comes back.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/tutorial
npx vitest --run src/domains/tutorial
```

## Out of scope

- Backend copy and comments; `frontend/src/domains/tutorial/**/*.module.css` (T-0298 owns tutorial styles).
