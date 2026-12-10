---
id: T-0306
title: Tutorial and guides stop telling the speaker to press Next phase
status: done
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

## Result

### Changed files

- `frontend/src/domains/tutorial/tutorialContent.ts`
  - `round` chapter hint: "The speaker (shown on the turn panel) picks first in the strategy phase. Nobody
    ends a phase by hand: once everyone is done, the next phase starts by itself."
  - `status` chapter points: the speaker / "Next phase" lines are gone ("the Strategy Cards go back to the
    table", "The next round then starts by itself, or the agenda phase once the Custodians token is gone.").
    The two points that had been merged on one source line are now separate array entries.
- `frontend/src/domains/tutorial/guides/agenda.ts` - last step: "The outcome is in effect: a law with For or
  Elect stays in play. The phase ends by itself once nothing is pending." (was "The speaker continues, then
  ends the phase.")
- `frontend/src/domains/tutorial/guides/status.ts` - header comment only: no "speaker ... Next phase"; it now
  says the phase ends by itself and the Strategy Cards go back on their own.
- `+frontend/src/domains/tutorial/phaseCopy.test.ts` (new, 4 tests) - enumerates every chapter string
  (title, intro, points, hint) and every guide string (title, step text, folded `short`) and checks:
  no `Next phase` button label / no "press|click|tap ... next phase" / no quoted or "with Next phase";
  no `(speaker|host) ... (advance|end|finish|complete|continue) ... phase` in one clause; plus a positive
  check that the `round` and `status` chapters and the `status`/`agenda` guides say the phase ends
  "by itself" (tolerant: by itself / on its own / automatically / no button).
- Kept as the ticket says: `src/core/actor.py:298` speaker fallback and backend comments untouched; CSS untouched.

### QA (frontend/)

```text
$ npx tsc --noEmit -p tsconfig.app.json
TypeScript: No errors found

$ npx eslint src/domains/tutorial
ESLint: No issues found

$ npx vitest --run src/domains/tutorial
 Test Files  16 passed (16)
      Tests  178 passed (178)
   Duration  12.75s
```

Skipped: backend QA (frontend copy only), `npm run build` (no imports/assets changed).

### Anti-vacuity

Temporarily restored the old copy in `tutorialContent.ts` (round hint, status points) and `agenda.ts` (last
step) by editing my own hunks, then ran the new file:

```text
$ npx vitest --run src/domains/tutorial/phaseCopy.test.ts
FAIL ... > never sends a player to a Next phase button
  AssertionError: chapter "status" names the button: ... the speaker returns the Strategy Cards with Next phase.
  ❯ src/domains/tutorial/phaseCopy.test.ts:50  (expect(pattern.test(text)).toBe(false))
FAIL ... > never has the speaker or the host advance or end a phase
  AssertionError: chapter "round" hands the phase to the speaker: ... and advances the game to the next phase ...
  ❯ src/domains/tutorial/phaseCopy.test.ts:58
FAIL ... > says the status and agenda phases end by themselves
  AssertionError: expected 'A short bookkeeping phase that the ga…' to match /by itself|.../
  ❯ src/domains/tutorial/phaseCopy.test.ts:66
 Test Files  1 failed (1)
      Tests  3 failed | 1 passed (4)
```

Restored the new copy; the same file then reported `4 passed (4)`, and the whole folder `178 passed (178)`.
The `status.ts` change is a comment only - not observable from data, so the test cannot cover it (checked by
reading the file).

### Open questions

- None. `press` alone is deliberately allowed in chapter/guide copy ("press Confirm", "press Done scoring");
  the guard targets the button name and the speaker-advance clause, like `coachHint.test.ts:172-191`.

