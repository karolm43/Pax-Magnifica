---
id: T-0881
title: End of an action and of the turn explain themselves - what was skipped, what is asked, "Finish turn"
status: done
owner: builder
scope: mixed
created: 2026-12-23
---

## Goal

A player with an "at the end of your turn" effect never wonders whether "End turn" takes it away. After the last action the
effects show up by themselves, headed "End of your turn". While something can still be used, no button reads "End turn".
The step from the action to these effects is no jump: the ships land first, and the game says that the action is over and why.

## Context

- User decision 91 in `docs/plans/ui-refactor.md`. The flow of T-0863 stays: action -> end-of-turn effects -> next player
  (`docs/rules/R31.md` 31.10, `docs/rules/R50.md`). The only change in `src/` is one Activity fact.
- The user's worry, 2026-12-23: "the player has an effect at the end of the turn and wants to play it, but if I press End turn my
  turn is over".
- What was seen in the running game (copy of the user's save, The Atrament):
  - The effect appears in the "Decisions" column under "Legendary planet"; nothing says that this is the end of the turn.
  - The hint promises "the turn ends by itself once the window closes" (`frontend/src/domains/tutorial/coachHint.ts:155-159`). After "Don't use" the turn did
    not end: the player could still pay for an expedition, so the server waits for the expedition or for one more End turn (31.10).
- **The jump surprised the user a lot** ("there was no movement, so the transition was strange"). In the user's save the action ended twice
  without a move (history 156, and one before it that was undone at 155): that is T-0879. But the jump is there after a real move too. In the director's run
  the automatic next step came 2.4 s after Fly; Cannon, Battle, Invade and Build were skipped in one commit, the tactical panel vanished and
  The Atrament stood in its place. Neither the screen nor Activity said that the action was over.
- `docs/UI_DECISIONS.md` (a) already promises one line in the feed for skipped steps; there is none. `tactical.advance_skipping_empty` (`src/core/tactical.py:445`) skips
  silently, and `src/core/activity.py` derives facts from the state before and after a step.
- States to tell apart, all known to the client
  1. The window is open: `isTurnEndWindow(pendingWindow)` (`TurnControls/expeditionButton.ts`).
  2. The window is closed and only the expedition is left: `turnEndedEarly`, no window, `canExpedition`. The End turn call then
     only declines the expedition.
  3. The last action is done, no window opened, an expedition is possible: the usual "End turn".
- The seal is `GameScreen/Wheel.tsx` (`Seal`), the phone uses `TurnControls.tsx` and `GameStatePanel.tsx`; reasons and hints come from
  `useTurnActions.ts`. The decision card is `OfferCard` in `frontend/src/domains/offers/OffersModal.tsx`.
- Paths without a prefix are under `frontend/src/domains/game-shell/components/`.

## Steps

1. `src/core/activity.py`, `ActivityPanel/describeActivity.tsx` - one line when a tactical action ends: that it ended, whether ships moved, and which steps were
   skipped because there was nothing to resolve ("Tactical action finished. No battle, invasion or production."). One line per
   action, nothing hidden from other players is told, and Undo removes it. Cases in `tests/test_activity.py`.
2. The first end-of-turn decision opens only after the flight of the ships has ended, and its card carries the same sentence in short, so the
   player sees why the panel is gone. No extra click and no fixed long wait; with reduced motion it opens at once.
3. `frontend/src/domains/offers/OffersModal.tsx` - a decision of the `TURN/END` window is headed "End of your turn"; for a player answering in
   somebody else's turn, "End of <name>'s turn". With more effects waiting it says how many.
4. `GameScreen/Wheel.tsx`, `TurnControls/{useTurnActions.ts,TurnControls.tsx}`, `GameStatePanel.tsx`
   - State 1: the seal is not pressable and reads "End of turn", with "Use or decline your effects".
   - State 2: the seal reads "Finish turn" and is the gold next step; its hint names the expedition as still possible, and the
     Expedition cell is active.
   - State 3: "End turn" as today, and its hint says that an expedition is still possible.
5. `frontend/src/domains/tutorial/coachHint.ts` - texts for states 1 and 2. The promise that the turn ends by itself is made only when it is true.
6. Tests: `coachHint.test.ts`, `TurnControls.test.tsx`, `GameStatePanel.test.tsx`, `+frontend/src/domains/game-shell/components/GameScreen/Wheel.test.tsx`, and the heading
   in `+frontend/src/domains/offers/OffersModal.turnEnd.test.tsx`.

## Done when

- After Fly into an empty system: the ships land, then the card opens and says that the action is over; Activity has the line.
- After "End action without moving" the same card and line say that no ships moved.
- After the last action, and after a pass, the first effect is on the screen without a click and headed "End of your turn".
- In states 1 and 2 no button on the screen reads "End turn", on the desktop.
- When the last effect is answered and no expedition can be paid for, the next player goes at once, as today.
- In state 2 one press on "Finish turn" hands over; an expedition is possible until then.

## QA

```bash
uv run pytest -q tests/test_activity.py tests/test_end_of_turn_window.py
uv run ruff check src/core/activity.py tests/test_activity.py
uv run mypy src/core/activity.py tests/test_activity.py
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/offers src/domains/tutorial src/domains/game-shell
npx vitest --run src/domains/offers src/domains/tutorial src/domains/game-shell
npx playwright test e2e/solo-game.e2e.ts e2e/tactical-flow.e2e.ts
```

## Out of scope

- What is in the window, when the server opens it, and every rule in `src/`.
- Icons in text (T-0876) and the look of the decision card.

## Result

- **Activity**: new fact `tactical_finished` (ships moved or not, skipped steps), in the entry that ends the action: "finished the tactical action. Ships moved. No battle, invasion or
  production." Steps are named only when "next step" passed over them; "End action now" and End turn leave them by choice, so those name none.
- **Decision card**: headed "End of your turn" / "End of <name>'s turn", with "N more effects waiting" and the same sentence. It waits for the running flight only; an open card stays open.
- **Buttons**: state 1 "End of turn" (not pressable), state 2 "Finish turn", state 3 "End turn"; the hint in 2 and 3 names the expedition. Phone panel and `GameStatePanel` use the same label.
- **Coach hint**: no promise that the turn ends by itself while an expedition is possible.

### Files

- `src/core/activity.py`, `tests/test_activity.py`, `frontend/src/entities/data/activity.gen.ts` (generated)
- `domains/offers/`: `OffersModal.tsx`, `OffersDock.module.css`, `+OffersModal.turnEnd.test.tsx`
- `domains/tutorial/`: `coachHint.ts`, `useCoachContext.ts` (passes `turnEndedEarly`), both tests
- `game-shell/components/`: `ActivityPanel/describeActivity.tsx`, `+describeActivity.tacticalFinished.test.tsx`, `GameScreen/Wheel.tsx`, `+Wheel.test.tsx`, `GameStatePanel.tsx` + test,
  `TurnControls/{TurnControls.tsx,useTurnActions.ts,expeditionButton.ts}`, `TurnControls.test.tsx`

### QA

| Command | Outcome |
| --- | --- |
| pytest `test_activity`, `test_end_of_turn_window` (plus `test_activity_contract`, `test_frontend_contracts_sync`) | 221 passed |
| ruff, mypy, tsc, eslint | clean |
| vitest offers, tutorial, game-shell | 171 files, 1277 tests passed |
| playwright `solo-game` | menu test failed in this run, the rest passed. Not a standing fault: it passed in the orchestrator's later run (4 of 4) |
| playwright `tactical-flow` | **failed once, then passed on a rerun**. The failed run stood at Space Cannon, "Waiting for" Hacan; cause not found |
| temporary Playwright spec (removed), ports 8120/5293 | 10 passed: fly, no move + reload, state 3 at three sizes; pass on a phone profile |

- Flight: the server had the window about 1.3 s after Fly, the card opened at about 4.9 s, when the ships had landed.
- Reduced motion: card 1.6 s after the step response with a flight, 1.3 s with no move at all, so the rest is refresh time and not the gate.
- With no expedition to pay for, the turn went on at once after "Don't use"; "Finish turn" handed over with one press.
- Shots: `fuzz_reports/T-0881/` (states 1-3 at 1366, 1600 and 1920; phone states 1 and 2).
- Skipped: full pytest and vitest suites, `tests/engine` (not in the ticket's QA).

### Anti-vacuity

Each hunk was reverted in its own file by a script that wrote the original bytes back. All tests were green again afterwards.

| Reverted | Failing test | Failure |
| --- | --- | --- |
| fact not derived | `test_last_step_tells_that_the_tactical_action_ended`, `test_a_chosen_end_of_the_action_names_no_skipped_steps` | `assert None is not None`; `[] == [('not_moved', None)]` |
| undo guard | `test_a_running_or_undone_action_did_not_finish` | the undo entry carries the fact |
| feed headline | tacticalFinished "is one line" | `toHaveTextContent` |
| card heading | turnEnd "is headed", "counts", "names the turn's player" | no "End of your turn" |
| flight gate / open card stays open | turnEnd "opens after the flight, and a later flight does not close it" | card present in flight / card gone |
| stop at an older action | turnEnd "does not repeat an older action" | subtitle not null |
| "Finish turn" label | `GameStatePanel` "enables Finish turn", `TurnControls` "only the expedition left", "forced end" | 'End turn' instead of 'Finish turn' |
| expedition hint | `TurnControls` "only the expedition left" | hint without the expedition |
| seal state 1 | `Wheel` "effects are waiting", "somebody else's effects" | no "End of turn" |
| seal after a forced end | `Wheel` "a forced end of the turn never falls back to Pass" (added because this revert first stayed green) | no "Finish turn" |
| coach state 2 | `coachHint` "only the expedition left" | 'End your turn' |

### Known limits

- Steps skipped by an earlier commit of the same action (Move straight to Invade) are not named: the state keeps no trace of them (`# shortcut` in `activity.py`).
- A research offer opens its own full window (`ResearchOfferOverlay`), which has no "End of your turn" heading.
- No change is needed in the files of T-0875.

### Attempt 2

Scope decision by the user (2026-12-23): desktop only. No phone work, checks or shots in this round; the "Done when" line now says "on the desktop". Hints drawn only on the phone (`TurnControls`,
`GameStatePanel`) stay as they were, so point 4 covers only the seal and the action buttons.

1. **No ships arrived**: the fact reads `movement.ships_arrived`; third value `none_arrived`, "No ships arrived." in the feed and on the card.
2. **Forced ends**: the sentence comes only from the player's own ways out (`tactical:step`, `tactical:end`, `turn:end`, `turn:end-blocked`). It is absent after undo, `phase:skip`, `turn:skip-player`,
   Minister of Peace, Nullification Field and any other effect that ends the action in a commit of its own.
3. **Landing**: `useLiveMoveReplay` exposes `arriving` (the feed is being fetched, a move waits for its map, or a flight runs), read through `useShipsArriving()`. Each wait for data ends after 4 s.
   Always false with reduced motion and fast mode. A second end of turn right after the first waits for its own ships. Also touched for this: `GameContextProvider.tsx`, `useGameContext.ts`.
4. **Hints**: the expedition is named after a pass too, "if you can pay for it". A turn ended by force says "Your turn was ended", not "You already acted".
5. **One rule**: `asksPlayer` in `expeditionButton.ts`, used by the buttons and the coach. An unknown responder is nobody, so it reads "Others are deciding".
6. **Tests**: the `Wheel` test is renamed to what it checks. New: double press; no slice of the expedition left. The client has no "cannot pay" state: it offers the expedition while a slice is free, and
   the server decides whether the turn is held for it, hence "if you can pay for it".
7. **Heading**: "End of turn" while the players are loading; "End of your turn" only to the turn's player.

| Command | Outcome |
| --- | --- |
| pytest (ticket QA) | 224 passed |
| `test_frontend_contracts_sync`, `test_tickets` | passed |
| ruff, mypy, tsc, eslint (also `src/state`) | clean |
| vitest offers, tutorial, game-shell, state | 176 files, 1376 tests passed |
| playwright `tactical-flow` alone, three times, ports 8120/5293 | 3 of 3 passed |
| playwright `solo-game` + `tactical-flow` in one run (the ticket's command) | run before the last fixes: `solo-game` passed, `tactical-flow` **failed** at Space Cannon, see below |
| temporary spec (removed), two browser pages | passed: on both pages the card opened after the landing |

**The Space Cannon stall** depends on the order of the specs, not on this ticket. `solo-game` leaves the server in network mode (`/network/me` after it: `network: true, player_id: p1`). `SpaceCannonStepPanel`
then shows "Don't fire" only to the shooter's own seat, and nobody sits at Hacan. `createScenario` does not close the network game. For the director: call `POST /bot/lobby/close` there. Not changed here.

Flight, time from the start of the watch just before Fly: page that acted, flight 2.2-5.9 s, card 6.2 s; the other page, flight 1.2-5.7 s, card 6.0 s. Reduced motion: card at 3.9 s and 4.2 s, with a
unit layer visible for at most 0.15 s. Shots: `fuzz_reports/T-0881/r1-card-reduced-*.png`. Skipped: full suites, `tests/engine`, everything on the phone.

#### Anti-vacuity

Every hunk was reverted in its own file and put back; the final runs above are after that.

| Reverted | Failing test | Failure |
| --- | --- | --- |
| 1 `none_arrived` value | `test_ships_lost_to_a_rift_did_not_arrive` | `['moved'] == ['none_arrived']` |
| 1 its text | tacticalFinished "ships lost on the way did not move there" | 'Ships moved. No production.' |
| 2 label list | `test_an_action_ended_by_force_is_not_called_finished` (all 6), `test_a_running_or_undone_action_did_not_finish` | the entry carries the fact |
| 3 hold before the flight | useLiveMoveReplay "holds from the request", "gives up a request that hangs" | expected false to be true |
| 3 time limit of the request | useLiveMoveReplay "gives up a request that hangs" | expected true to be false |
| 3 second window | turnEnd "a second end of a turn right after the first" | card present in flight |
| 4 forced end | `TurnControls` "a turn ended by force without an action" | 'You already acted this turn' |
| 4 after a pass | `TurnControls` "after a pass the expedition is named too" | 'Hand over to the next player' |
| 5 unknown responder is me | `TurnControls` "nobody known is asked" (2), `useCoachContext` "nobody known asked" | expected true to be false |
| 6 `busy` guard | `TurnControls` "a second press while the call is running" | called 2 times |
| 7 heading while loading | turnEnd "does not call it anybody's turn" | no "End of turn" |

### Attempt 3

- **Bot labels**: `bot:tactical_next`, `bot:tactical_end` and `bot:turn_end` now give the same "finished the tactical action" entry as the player's own labels. The bot's "next" runs the same
  `tactical.advance_guided` as the button, so it names the skipped steps too; the other two name none.
- **The list is complete**: `tactical_step` is cleared only in `tactical.end_tactical_action` and `skip_flow`. A player or bot reaches the first through `advance_guided`, `end_action` and `turn_flow.end_turn`
  only (routes `/tactical/step/next`, `/tactical/end`, `/turn/end`; the three bot kinds above). The other callers are effects that end the action by force. Capacity, fleet pool, production, battle and
  invasion endings leave the action in its step, and "next" that opens a battle or an invasion (`battle:start:space`, `invasion:begin`) does not end it.
- **Where it shows**: a bot in a live game plays through the HTTP routes (`api/bot_runner`, `api/bot_http`), so its commits already carried `tactical:step`, `tactical:end` or `turn:end` and already had the line.
  The `bot:` labels come from the engine's own `apply_and_settle` (simulation), which writes no feed today. The change covers any feed built from those labels.
- **Difference that stays**: under `bot:turn_end` the entry is the finished action, without "ended the turn"; `bot:turn_end` had no turn entry before either.
- Note for the director, unchanged: `solo-game` leaves the server in network mode, which stalls a `tactical-flow` run after it on the same server.

Files: `src/core/activity.py`, `tests/test_activity.py`.

| Command | Outcome |
| --- | --- |
| pytest `test_activity`, `test_end_of_turn_window`, `test_activity_contract`, `test_frontend_contracts_sync` | 237 passed |
| ruff, mypy | clean |
| vitest, Playwright | not run: no frontend change |

#### Anti-vacuity

`test_a_bot_ends_the_tactical_action_like_a_player` runs the real engine action (`apply_action` + `step_label`), so a renamed kind fails it. Each revert failed two cases (moved, not moved), then green again.

| Reverted | Failing cases | Failure |
| --- | --- | --- |
| `bot:tactical_next` | `TacticalNext` | `assert None is not None` |
| `bot:tactical_end` | `TacticalEnd` | `assert None is not None` |
| `bot:turn_end` | `TurnEnd` | `assert None is not None` |
| skipped steps for the bot's "next" | `TacticalNext` | `('moved', None)` instead of the three steps |

### Orchestrator check

- Opus shot check: OK (`fuzz_reports/T-0881/`: r1-card-reduced-false, state1-card-not-moved-1366, state2-finish-turn-1366, state3-end-turn-1920). Not yet judged by the user in the running game.
- QA after rework 1: pytest 372, vitest 534 files / 4449 tests, Playwright 13 (tactical-flow, move-ships, window-slots, solo-game), ruff, mypy, tsc and eslint clean. After Attempt 3 (backend only): pytest 243, ruff and mypy clean. Skipped: full pytest suite, `tests/engine`.
- Reviews (Muse Ember 1.1): round 1 both CHANGES_REQUESTED; round 2 one APPROVE and one CHANGES_REQUESTED (`bot:` labels, a gap in the engine simulation only, not visible in a live game); Attempt 3 APPROVE.
- The backend needs a restart (`tactical_finished`).
