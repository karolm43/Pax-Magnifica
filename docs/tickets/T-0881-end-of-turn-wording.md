---
id: T-0881
title: End of an action and of the turn explain themselves - what was skipped, what is asked, "Finish turn"
status: open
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
- In states 1 and 2 no button on the screen reads "End turn", on the desktop and on the phone.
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
