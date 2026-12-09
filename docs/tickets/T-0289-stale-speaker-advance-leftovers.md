---
id: T-0289
title: No "speaker is advancing the phase" wait or tutorial line after phases advance by themselves
status: open
owner: builder
scope: mixed
created: 2026-12-09
---

## Goal

Since T-0276 a phase ends by itself once nothing is pending; nobody presses Next phase. The "who are we waiting
for" line and the tutorial must say the same: when everyone has passed, the table waits for the last passer to
end their turn (or for nothing at all), never for "the speaker advancing to the next phase". The tutorial's
"What now?" hint stops telling players that the speaker presses a button, and its "Show me" never points at a
screen region that no longer exists.

## Context

- T-0276 `## Result` "Left as-is / flagged" and reviewer round 2 NITs (`docs/tickets/T-0276-automatic-phase-advance.md:232-241`).
- Backend: `src/core/actor.py:469-482` (`_phase_waits`): when `turn_flow.can_advance_phase` is true it adds a
  BLOCKING `speaker` wait "advancing to the next phase (speaker)". Auto-advance gates:
  `src/core/phase_flow.py:92-129` (`ready_to_auto_advance`) - in ACTION the last turn must be over
  (`turn_flow.turn_is_over`, `src/core/turn_flow.py:179-192`); `can_advance_phase` is `turn_flow.py:143-176`.
  Auto step: `src/core/step_settle.py:146` (`_auto_advance`).
- Do NOT touch the other `speaker` waits: `actor.py:298` (nobody active) and `actor.py:504-512` (agenda
  REVEAL/TIEBREAK/COUNTED/RESOLVED - still manual speaker steps).
- Tests that pin today's wait: `tests/test_wait_reasons.py:129-142`, `tests/test_actor_rules.py:142-145`
  (that one is the `active_player_id=None` case, `actor.py:298` - must stay as is).
- Frontend consumers of `reasonCode`: `frontend/src/domains/battle/battleStatus.ts:26`,
  `frontend/src/domains/tutorial/gameNeed.test.ts:141` - check they still read correctly.
- Tutorial: `frontend/src/domains/tutorial/coachHint.ts`
  - `:154-167` agenda `canAdvancePhase` hint targets `TUTORIAL_TARGETS.agendaAction`; that anchor
    (`frontend/src/domains/agenda/Ballot.tsx:31`) is not rendered once the agenda is COMPLETE -> target the
    agenda card (`TUTORIAL_TARGETS.agendaCard`) instead.
  - `:287-299` status COMPLETE: "The speaker presses Next phase" -> the phase ends by itself.
  - `:428-437` agenda COMPLETE: "The speaker ends the phase" -> the next round starts by itself.
  - Tests: `frontend/src/domains/tutorial/coachHint.test.ts:124,164`.

## Steps

1. `src/core/actor.py` - in the `can_advance_phase` branch:
   - ACTION, everyone passed, `turn_flow.turn_is_over` false: the last passer gets a BLOCKING `turn` wait
     "ending the turn" (the phase advances after it); no `speaker` wait.
   - Otherwise no `speaker` wait. List in `## Result` every `ready_to_auto_advance` gate that can still hold the
     advance at this point and show each one already produces its own wait earlier in `describe_wait_reasons`;
     a gate with no wait gets one for the player who holds it.
2. `tests/test_wait_reasons.py` - rewrite `test_speaker_when_everyone_passed_or_nobody_is_active`: everyone
   passed -> `[("p1", "turn")]` blocking; turn already ended -> no `speaker` wait; `active_player_id=None` keeps
   `("p2", "speaker")`.
3. `frontend/src/domains/tutorial/coachHint.ts` - the three copy/target fixes above.
4. `frontend/src/domains/tutorial/coachHint.test.ts` - assert the new target and that no hint at
   `canAdvancePhase` / COMPLETE mentions pressing a button or the speaker ending the phase.

## Done when

- With everyone passed, the wait list names the last passer ("ending the turn"), not the speaker.
- No coach hint tells anyone to press Next phase or End agenda phase; "Show me" at the end of the agenda pulses
  the agenda card.
- `tests/test_actor_rules.py` stays green unchanged.

## QA

```bash
uv run pytest -q tests/test_wait_reasons.py tests/test_actor_rules.py tests/test_turn_flow.py
uv run ruff check src/core/actor.py tests/test_wait_reasons.py
uv run mypy src/core/actor.py tests/test_wait_reasons.py
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/tutorial
npx vitest --run src/domains/tutorial src/domains/battle
```

## Out of scope

- Agenda steps the speaker still drives (REVEAL, TIEBREAK, COUNTED, RESOLVED). `phase_flow.py` gates.
- `round:next` / `phase_started` activity NITs from the T-0276 review.
