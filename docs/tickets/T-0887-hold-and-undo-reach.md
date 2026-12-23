---
id: T-0887
title: Hold returns to a window that just closed and opens fast; Undo reaches back through bots and the end of the turn
status: open
owner: builder
scope: mixed
created: 2026-12-23
---

## Goal

A player who missed a window by a second can take it back with Hold. The Hold list opens at once, also with a very large hand. Alone against
bots, Undo works after the end of the turn and after bot moves, not only for the last click.

## Context

- Spec: `docs/plans/reaction-windows.md` section 4. User decisions 2026-12-23. After T-0885 (it changes what a closed window leaves in the history).
- Measured on copies of the user's saves: Hold candidates with 113 cards took 601 ms (median) and 3773 ms (worst). In one game Hold offered 0 steps 122 times. Undo was
  possible in 90 of 143 and 35 of 57 states; most refusals came from the end of the turn or a pass.
- **Hold** - `src/core/hold_rewind.py`:
  - `is_irreversible_step:54` stops at a change of the pause queue and inside an open pause (`:91-101`), so a window that has just closed can never be reached.
    A window that closed **without a play** may now be reached. A window in which something was played stays a stop.
  - The other stops stay: dice, draws, phase change, 8 steps, an earlier hold rewind or play.
  - `candidates:200` calls `action_cards.playability` for the whole hand once per snapshot (`_cards_at:140`). First ask which windows a snapshot has, then check only cards that can
    answer one of them. `hindsight_scope` (`reaction_cards.py:140`) must keep judging a card by what happened after the snapshot.
  - `just_passed:174` and `src/api/routers/action_cards.py:54` are the existing short way for the last step; reuse, do not add a third way.
- **Undo** - `src/core/player_undo.py` (`step_block_reason:104`, `undo_target:123`, `undo:169`; blocked prefixes `:40-49`):
  - Solo (`bot_seat.human_seat_count(state) < 2`): one Undo returns to the state before the player's own last step and takes back the bot moves and the end of the turn
    that came after it. The first dice roll, draw or phase change on the way stops it.
  - Network: own steps only, as today, but a window that opened and closed without a play no longer blocks.
  - `is_irreversible_step` is shared by both: do not loosen the anti-cheat part (a revealed card, a roll, hidden information) for either.
  - A refusal must not say anything about another player's hand; the neutral wording stays.
- Hold and Undo in the UI: `BottomHandDock/{HoldControls,UndoControls}.tsx`, `useHoldCandidates` in `frontend/src/api/useActionCard.ts:435`.
- The bot runner must not play on from a state that has just been undone: check `bot_runner.py` and the stale-seq refusal (`X-Expected-Seq`).

## Steps

1. `docs/rules/R44.md` 44.7, `docs/rules/R53.md` (Hold, around `:335-337`): the new reach, source "user decision 2026-12-23".
2. `src/core/hold_rewind.py`, `src/core/action_cards.py` if a cheaper question is needed there: closed windows, then the cost.
3. `src/core/player_undo.py`, `src/api/routers/player_undo.py`: solo reach and the network case. The answer names what will be taken back ("your Production and 3 bot moves").
4. `UndoControls.tsx`, `HoldControls.tsx`: the tip says what goes back; the list shows a closed window as "Window: <label>".
5. Tests in the files of `## QA`, and a speed test with a hand of 100+ cards built in the test, comparing the number of playability checks, not milliseconds.

## Done when

- A window that closed on its timer without a play is on the Hold list and the card can be played there; one with a play is not.
- The Hold list for a hand of 113 cards and 8 snapshots gives the same cards as before for the old cases, with a small fixed number of whole-hand evaluations. Time measured on
  a **copy** of a save stands in `## Result` (goal: under 150 ms).
- Solo: activate, move, end the turn, two bots move; Undo returns to before the end of the turn. With a roll in between it refuses and says why.
- Network: another player's step still blocks Undo; an empty closed window does not.
- After an Undo the bots play again from the restored state and no move of theirs from the old line is accepted.

## QA

```bash
uv run pytest -q tests/test_hold_rewind.py tests/test_player_undo.py tests/test_undo_move.py tests/test_card_hold.py tests/engine/test_bot_runner.py tests/engine/test_parity_components.py
uv run pytest -q -n auto --ignore=tests/engine
uv run ruff check src tests
uv run mypy src tests
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx vitest --run src/domains/game-shell/components/BottomHandDock src/api
```

## Out of scope

- The host's history panel (`/history/goto`, `/undo`, `/redo`), God-Mode.
- Undo of dice, draws or a phase change. The user's running save is never opened, only a copy.
