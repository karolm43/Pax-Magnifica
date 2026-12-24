---
id: T-0906
title: A waiting reaction can be taken back, a reopened window gives time to decide, an exploration card without a choice resolves itself
status: open
owner: builder
scope: mixed
created: 2026-12-24
---

## Goal

Two players play a card in the same window. After the first one resolves, the second player may still take theirs back, and always has at least 6 seconds to decide.
Nobody else learns that a card was waiting or was taken back. An exploration card that leaves nothing to choose resolves without a click.

## Context

- Spec: `docs/plans/notices-and-decisions.md` sections 3 and 3a (user's yes 2026-12-24). This ticket is the engine and API side; the screen is T-0908.
- Rulings: `docs/rules_tirules/R_abilities.md:36-37,62-74`: a player decides when their turn in the window comes. Our summary: `docs/rules/R54.md` 54.11, 54.17.
- Rulings check of 2026-12-24: no ruling forbids taking back a play that was not announced yet, and none describes it: the source is the user's decision Q8.
  Announcing is the binding act (`C_action_cards.md:471-476`), so the limit is the **start** of the owner's own Sabotage hold.
- **A take back is not a decline.** A real Pass stays one: `R_abilities.md:72-73` lets a player who declined return only after another player resolved. Today R54 books a queued play as
  the player's answer. Sentences to change: `docs/rules/R54.md:58` (draw), `:59` (a queued play counts as a click), `:111` (reserved; no second play), `:112` (coming back), `:113`
  (reopened window), `:114` (own close moment), `:116` (queue = answer, nobody comes back).
- Tests that hold today's meaning: `tests/test_queued_plays.py:141` (second play refused: stays true while the first one waits), `:439` (reason after answering), `:1191` (queue looks
  like a pass to others: must stay true, also for a take back).
- Queue: `src/core/queued_plays.py` - `enqueue_or_notice`, `mark_answered`, `_return_entry` (private notice), `resolve_next` (drops the window key, line 419), `drain`.
- Pause: `src/core/reaction_pause.py` - `sync` (726) opens it, `answer_pause` (838) is the one close logic, `window_key` (432).
- Clock: `src/core/reaction_window.py` - `close_moment` (60), `start_clock` (77), `auto_passers` (231), `settles_now` (275), `answer` (301).
- A window reopens on two paths: `resolve_next`, and after a Sabotage hold (`src/core/card_hold.py:498-501`, `released_hold_window_key`).
- `auto_passers` passes for a player without another playable card. For the owner of a waiting play that would skip the question: in solo the window closes at once and the
  play resolves in the same settle.
- **Keep needs no new route**: it is the existing `POST /reaction-pause/pass` (open also to a player the engine has passed for).
- Privacy: a queue commit uses the pass label (`src/core/settle_labels.py:14-27`); `src/core/visibility.py:109,157,169-222` hides the queue. `close_moment` reads the public
  `situation_seq`, so a take back must not change that counter.
- Exploration: `src/core/exploration.py` `_auto` (1206) already draws when there is no choice; `options_for` (1127), `resolve` (1512), `finish` (1679). UI rule: `docs/UI_DECISIONS.md` (g).
- Guards: `tests/test_actor_guard.py`, `tests/test_visibility.py`, the route coverage list that names `/strategy/secondary/unqueue` as manual, `tests/test_ruling_coverage.py`.

## Steps

1. `docs/rules/R54.md` 54.11 and 54.17: both decisions with source and date, before the code.
2. `src/core/queued_plays.py`: `take_back(state, player_id)`. Allowed while the play is in the queue, also during the Sabotage hold of somebody else's play; `ValueError` when there
   is none (the owner's own play already in the hold is no longer in the queue). The card is free at once. If the pause of its window is open, the owner is no longer passed or
   answered there and may play again.
3. `src/core/reaction_window.py`, `reaction_pause.py`: a human owner of a waiting play for this window is not auto-passed when it reopens, except by their own declared pass or
   "Skip all reactions" (that means Keep). Bots keep today's behaviour.
4. Same files, `src/core/game_state.py`: a network window that reopens after a play resolved, on both paths, draws from 6 s up to today's maximum, with today's skew. The floor
   depends only on the public fact that it reopened. A new field has a default; old saves load. First windows and an early close by clicks do not change: when every person has
   clicked and an autonomous bot is asked too, `_shorten_to_floor` still gives 3 s, because no person is deciding any more.
5. `src/api/routers/reaction_pause.py`: `POST /reaction-pause/take-back` with `actor: ActorId`, committed under the pass label. Classify it in the route coverage list with a reason.
6. `src/api/web_game.py`, `frontend/src/entities/data/types.ts`: the pause payload says that it reopened and after which public play; `queuedPlays` stays the owner's only.
7. `src/core/exploration.py`: a drawn card with exactly one enabled option, without parameters and without a "may", resolves itself; an exploration with nothing left to decide
   finishes itself. A skip next to an effect is a choice. The bot uses the same path.
8. Tests in `tests/test_queued_plays.py`, `tests/test_reaction_pacing.py`, `tests/test_visibility.py`, `tests/test_exploration.py`.

## Done when

- Active player plays Morale Boost, the other one has Skilled Retreat waiting: after Morale Boost the window is open, the other player takes the card back, it is in the hand, the
  combat goes on, and they can play another card in that window.
- The same works in the first window, before anything resolved: take back, then another card. After a real Pass a play is still refused there.
- Keep, no answer and a declared pass all let the waiting play resolve.
- Solo: the window waits for the human owner of a waiting play even when nobody holds another card.
- Over many seeds a reopened window lasts 6 to 10 s in combat and 6 to 20 s outside; the draw is the same with and without a waiting play.
- What a third player receives (state, label, history, Activity) is the same whether the owner keeps, takes back or had nothing. Undo and Hold tell nothing either.
- Take back after the card went on the table is 422 without a commit.
- An attachment explored on a planet needs no click; a card with a choice still asks.

## QA

```bash
uv run pytest -q tests/test_queued_plays.py tests/test_reaction_pacing.py tests/test_reaction_pause.py tests/test_reaction_bluff.py tests/test_card_hold.py
uv run pytest -q tests/test_visibility.py tests/test_actor_guard.py tests/test_ruling_coverage.py tests/test_hold_rewind.py tests/test_player_undo.py tests/test_exploration.py
uv run pytest -q tests/engine/test_route_coverage.py tests/engine/test_actions_parity.py tests/engine/test_parity_social.py
uv run ruff check src tests
uv run mypy src tests
cd frontend
npx tsc --noEmit -p tsconfig.app.json
```

## Out of scope

- The screen: buttons and texts (T-0908), look (T-0909).
- Order of resolution, who is asked, length of first windows.
- Bots taking a play back.
