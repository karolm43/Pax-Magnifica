---
id: T-0289
title: No "speaker is advancing the phase" wait or tutorial line after phases advance by themselves
status: done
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

## Result

**Changed files**

- `src/core/actor.py` (`_phase_waits`, the `turn_flow.can_advance_phase` branch, was `:469-482`): the
  branch no longer emits any `speaker` wait. In ACTION, when everyone has passed and
  `turn_flow.turn_is_over` is false, the last passer (`active_player_id`) gets a **blocking**
  `("p1", "turn", "ending the turn")`; auto-advance waits for `turn_is_over`, so it really blocks.
  The other `speaker` waits are untouched: `actor.py:298` (nobody active) and `actor.py:504-512`
  (agenda REVEAL / TIEBREAK / COUNTED / RESOLVED).
- `tests/test_wait_reasons.py`: `test_speaker_when_everyone_passed_or_nobody_is_active` replaced by
  `test_last_passer_ends_the_turn_and_the_speaker_has_no_button` (everyone passed -> one blocking
  `("p1","turn","ending the turn")`, `awaiting == [("p1","turn")]`; turn over -> the branch's old
  "advancing to the next phase (speaker)" is gone; `active_player_id=None` keeps `("p2","speaker")`).
- `frontend/src/domains/tutorial/coachHint.ts`: agenda `canAdvancePhase` hint now targets
  `TUTORIAL_TARGETS.agendaCard` (`agenda-action` is not rendered at COMPLETE - `Ballot.tsx:268-277`);
  status COMPLETE copy no longer says "the speaker presses Next phase"; agenda COMPLETE copy no
  longer says "the speaker ends the phase".
- `frontend/src/domains/tutorial/coachHint.test.ts`: agenda COMPLETE asserts the `agenda-card`
  target, plus a new test that no end-of-phase hint (`canAdvancePhase` / status COMPLETE / agenda
  COMPLETE, speaker and watcher) mentions pressing anything or the speaker ending the phase.

**QA (real output)**

- `uv run pytest -q tests/test_wait_reasons.py tests/test_actor_rules.py tests/test_turn_flow.py tests/test_activity.py`
  -> `245 passed in 6.64s`. `tests/test_actor_rules.py` unchanged and green.
- `uv run ruff check src/core/actor.py tests/test_wait_reasons.py` -> `Ruff: No issues found`.
- `uv run mypy src/core/actor.py tests/test_wait_reasons.py` -> `mypy: No issues found`.
- `frontend`: `npx tsc --noEmit -p tsconfig.app.json` -> `TypeScript: No errors found`.
- `frontend`: `npx eslint src/domains/tutorial` -> `ESLint: No issues found`.
- `frontend`: `npx vitest --run src/domains/tutorial src/domains/battle` -> `58 passed (58)` files,
  `594 passed (594)` tests.
- Skipped: `tests/engine/` (slow multi-round bot simulations, not in this ticket's QA; the changed
  text only reaches `awaiting`/stall diagnostics, which `tests/test_actor_rules.py` covers).

**`ready_to_auto_advance` gates** (`src/core/phase_flow.py:92-129`), each and the wait it already has
before the `can_advance_phase` branch is reached (`describe_wait_reasons`):

1. `state.setup is not None` -> `_setup_waits` (secret choosers, then the speaker) - branch never reached.
2. `state.winner_id is not None` -> `describe_wait_reasons` returns `[]` at the top.
3. `state.active_player_id is None` -> no branch wait (nothing to name); the untouched fallback
   `actor.py:298` names the speaker. Pinned by `test_actor_rules.py:142-145`.
4. `pending_window` -> `_timing_window_waits` (blocking respondent). Also `can_advance_phase` is
   already false (`turn_flow.open_decisions_reason:122-133`), so the branch is not entered.
5. `pending_offers` -> `_offer_waits`; `can_advance_phase` false for the same reason.
6. `hand_limit.over_limit_reason` -> `_discard_waits` (returned in the `discards` list ahead of
   `waits`); `can_advance_phase` false for the same reason.
7. `reaction_pause` -> `_window_hold_waits` ("may react: ...", every eligible player).
8. `held_play` -> `_window_hold_waits` ("may respond to an action card").
9. `active_combat` -> `_combat_waits` (hits / rolls / retreat / closing the combat).
10. `invasion` -> `_invasion_waits` (always ends in a blocking wait for the attacker).
11. `exploration` -> `("p3","explore")` ("resolving exploration").
12. `tactical_step` -> the generic tail's `turn` wait ("tactical action: movement"). With an open
    tactical action the active player has not passed, so `can_advance_phase` is normally false; in
    God-Mode the new gate-13 wait covers the ACTION case.
13. ACTION `not turn_flow.turn_is_over` -> **new** blocking `turn` wait "ending the turn" (this ticket).
14. non-ACTION `turn_end_window is not None` -> no dedicated wait, and no owner to invent one for:
    `turn_end_window` is written only by `end_turn` (`turn_flow.py:393`), `begin_bonus_action`
    (`:440`) and the ACTION phase start (`:712`), and is cleared on every phase entry through
    `next_phase` -> `action_budget.reset_turn` -> `clear_reaction_traces` (`turn_flow.py:659-668`,
    `action_budget.py:92-98`), so in STATUS / AGENDA it is `None`. God-Mode can set it; then, like
    gate 3, the `actor.py:298` fallback names the speaker. Deliberately no invented wait here.
15. `not can_advance_phase` -> the branch is not entered at all (the STATUS / AGENDA / generic parts
    of `_phase_waits` answer instead).
16. STATUS `step is not COMPLETE` -> `turn_flow.can_advance_phase:162-165` already requires COMPLETE.
17. AGENDA `step is not COMPLETE` -> `turn_flow.can_advance_phase:166-168` already requires COMPLETE.

**Flagged / deviation (one line of Step 2 not met literally)**

- Step 2 says "turn already ended -> no `speaker` wait", but with `actor.py:298` untouched (explicitly
  excluded, "nobody active") that state yields `("p2","speaker","advancing the game (speaker)")`: the
  branch adds nothing any more, and the general fallback text is the only reason left. The old
  "advancing to the next phase (speaker)" is gone everywhere. The test asserts that fallback summary
  by name, so the difference is visible. Making it truly empty needs a guard on `actor.py:298`
  (e.g. "only when `phase_flow.ready_to_auto_advance` is false"), which also changes the STRATEGY /
  STATUS / AGENDA phase-wrap copy - a follow-up ticket, not this one.
- Stale "press Next phase" prose outside this ticket's scope: `tutorialContent.ts:229-230`
  ("the speaker returns the Strategy Cards with Next phase", "The speaker's Next phase starts a new
  round"), `guides/status.ts:6`, `guides/agenda.ts:80` ("then ends the phase"), `docs/PROGRESS.md:182`.
- Frontend consumers of `reasonCode` checked, still correct: `waitReasons.ts:24` (filters `react`
  only), `battleStatus.ts:26` (`STEP_REASONS` still contains `speaker` and `turn`),
  `gameNeed.ts:48,118` (`speaker` is not a turn code - the STRATEGY phase-wrap case still yields a
  `speaker` wait from `actor.py:298`, so `gameNeed.test.ts:136-154` stays representative).

### Anti-vacuity

- Backend: restored the old branch in `src/core/actor.py` (non-blocking "may still end the turn" +
  blocking "advancing to the next phase (speaker)") ->
  `tests/test_wait_reasons.py::test_last_passer_ends_the_turn_and_the_speaker_has_no_button`
  failed at `tests/test_wait_reasons.py:137` `[last] = actor.describe_wait_reasons(state)`:
  `ValueError: too many values to unpack (expected 1, got 2)`. Restored -> `1 passed`.
- Frontend: restored `TUTORIAL_TARGETS.agendaAction` and both old texts in `coachHint.ts` ->
  `coachHint.test.ts` failed twice:
  `AssertionError: expected 'agenda-action' to be 'agenda-card'` (`coachHint.test.ts:165`) and
  `AssertionError: expected 'Status phase: done Cards are readied ... The speaker presses Next phase
  ...' not to match /press/i` (`coachHint.test.ts:183`). Restored -> `13 passed`.
