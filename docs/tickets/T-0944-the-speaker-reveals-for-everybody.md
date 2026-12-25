---
id: T-0944
title: The speaker reveals the new public objective and the whole table sees it turn at the same moment
status: open
owner: builder
scope: mixed
created: 2026-12-25
---

## Goal

After the scoring the status phase waits with the new objective face down. The speaker presses "Reveal", the card turns over on every screen at once and everybody sees who revealed it. Then each player reads for as long as they like and closes it for themselves.

## Context

- The user (2026-12-25): "z tym reveal to myślałem, że dla wszystkich widać, jak ktoś kliknie", and yes to the proposal of the orchestrator: face down for all, the speaker clicks, the card turns for all in the same moment, "Continue" only for oneself; a bot as speaker reveals after a short moment, an absent speaker is covered by the bot that takes the seat.
- Rules: `docs/rules_tirules/R_status_phase.md` step 2: "The speaker reveals an unrevealed public objective card by flipping that card faceup". `docs/rules/R41.md`.
- Today `src/core/status_phase.py` `_after_scoring` runs steps 2 to 5 in the commit of the last "Done scoring" (`reveal_next_public`, the deal of action cards, the return of tokens, two new tokens each). `StatusStep` in `src/core/game_state.py` knows SCORE_OBJECTIVES, REDISTRIBUTE and COMPLETE.
- T-0930 has drawn the reveal: the panel stops at step 2 with `ObjectiveReveal` until "Continue", on each screen by itself. That look stays (accepted by the user); this ticket moves the moment of turning to the speaker.
- Who reads the steps: `src/core/actor.py:490`, `src/core/turn_flow.py:218`, `src/core/phase_flow.py:139`, `src/engine/legal.py:673`, `src/api/web_objectives.py:222`, `src/core/hooks/reactions_stop.py:268`, `src/core/hooks/factions/l1z1x.py:1101`, `:1120`, `status_phase.skip...` (`:674`).

## Steps

1. `docs/rules/R41.md`: the step waits for the speaker (source and user decision with date), before the code.
2. `src/core/status_phase.py`, `src/core/game_state.py`: a new status step between the scoring and the tokens. The last "Done scoring" stops there; the speaker is the one who has to act. `reveal(state, player_id)` flips the objective and runs steps 2 to 5 as today, in the same order and with the same events.
   - No objective left, the last round and a winner end the game as today, without waiting for a click.
   - The abilities "at the start of" and "during" the status phase keep their moment.
   - An old save in SCORE_OBJECTIVES or REDISTRIBUTE goes on.
3. `src/api/routers/status.py`: `POST /status/reveal` with `actor: ActorId`, only the speaker (422 for others); classified in the lists of the guards. God-Mode and "Skip phase" get past the step.
4. Bots: a bot as speaker reveals by itself; so does a seat covered by a bot. Between the last "Done scoring" and the reveal of a bot the table sees the face-down card for about 2 s: use the pacing the bots already have, no clock in `core/`. Simulations and arena runs lose no time.
5. Activity and notice: "<speaker> revealed <objective>" as an entry of its own; `src/core/activity.py`, `describeActivity.tsx`, `tests/test_activity.py`.
6. `frontend/src/domains/game-shell/components/StatusPhasePanel/**`: while the step waits, everybody sees the card face down. The speaker has the button "Reveal", the others read "Waiting for <speaker> to reveal". The turning starts when the new state arrives, on every client. After it the panel of T-0930 with "Continue" for oneself. Tutorial texts and "What now?" follow.
   Which objective comes next is hidden: the payload says only the stage. The order of the deck reaches no client.
7. Tests: speaker human, bot, covered in the middle; not the speaker; last scorer is the speaker; no objective left; last round; PAX Minister of Policy and the L1Z1X hooks; undo before and after the reveal; save and load while it waits; a strict projection of the waiting state; an API scenario; vitest for speaker, other player, spectator, reduced motion.

## Done when

- In a game with two browsers the card turns on both when the speaker clicks, and not before.
- No game stops: bot speaker, covered speaker, the speaker who left.
- Nobody can read the next objective before the reveal, in no payload.
- The user accepts it in the running game. `## Result` has `### Anti-vacuity`.

## QA

```bash
uv run pytest -q -n 4 tests/test_status_phase.py tests/test_activity.py tests/test_visibility.py tests/test_actor_guard.py tests/test_bot_seat.py tests/test_seat_takeover.py tests/factions
uv run ruff check src tests
uv run mypy src tests
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components/StatusPhasePanel
npx vitest --run src/domains/game-shell/components/StatusPhasePanel src/domains/tutorial src/domains/game-shell/components/ActivityPanel
npm run e2e -- network-game.e2e.ts
```

## Out of scope

- The look of the status phase (T-0941), the reveal of the first two objectives at the start of the game, the reveal of agendas.
