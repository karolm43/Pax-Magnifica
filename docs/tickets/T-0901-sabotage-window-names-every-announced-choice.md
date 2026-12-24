---
id: T-0901
title: The Sabotage window names everything the player of the card had to announce
status: open
owner: builder
scope: mixed
created: 2026-12-24
---

## Goal

Before you decide on Sabotage you read every choice the other player already made: Skilled Retreat says where the ships go, Experimental
Battlestation which space dock fires, Exchange Program both planets, Scuttle which ships, a card with a variable cost how much is paid.

## Context

- Follow-up of T-0886 (user's yes of 2026-12-24). Spec: `docs/plans/reaction-windows.md` section 2.
- Ruling: `docs/rules_tirules/C_action_cards.md:473-479`. Announced before Sabotage: any targeted planets, system, units, players, cards, outcomes and other such
  objects, and the value of a variable cost. NOT announced: the technology a card lets the player research; dice and drawn cards come after the window.
- Our summary has only one half-sentence of it (`docs/rules/R62.md:122`, the end); `docs/rules/R53.md` 53.6 has none.
- Today `card_hold._held_facts` (`src/core/card_hold.py:175`) puts at most one system, one planet and one player into `WindowFacts`
  (`src/core/game_state.py:1560`). `_card_input_keys` (`card_hold.py:235`) knows which parameters the played card really offers, also for a `merge` choice.
- The list of what is missing already exists: `_NOT_SHOWN` in `tests/test_card_hold.py:788`, with a reason per card. "Its choices name no place and no player" is
  not enough under the ruling: such a card can still target a unit, a card, an outcome or carry a variable cost.
- Test gap: the walk `test_kazda_karta_z_wyborami_pokazuje_miejsce_i_gracza` (same file) uses one state without a combat and without an invasion, so cards that
  need one never offer their real choices there.
- **Privacy.** Raw client parameters never become public facts: a value counts only when the played card offers it in its inputs (`rules_hooks.inputs_for`). The
  label the player saw may hold more than is public; check it before reuse. Sabotage, spectator and third player see the same facts.
- `src/core/game_state.py`: a new field needs a default, old saves load. Line numbers are of the uncommitted T-0886 code; check them first.

## Steps

1. `docs/rules/R53.md`: the ruling as an entry with its source, before the code.
2. `src/core/game_state.py`, `src/core/card_hold.py`: the facts carry all announced choices of the held card, as data. One general way from the inputs of a card
   to its facts; no list of card names in `src/`.
3. `src/api/web_game.py`, `frontend/src/entities/data/types.ts`: the new facts in the view.
4. `frontend/src/domains/game-shell/components/BottomHandDock/windowStory.ts` (+ its test): the Sabotage sentence names them, in plain English, without icons.
5. `tests/test_card_hold.py`: the walk also runs on a state with a space combat and one with an invasion; `_NOT_SHOWN` keeps only cards that announce nothing
   under the ruling, each with that reason.

6. Leftovers of the T-0886 reviews (2026-12-24), small:
   - `windowStory.ts:182`: "committed units on <system>" when several planets were landed on; write "in" for a system, "on" for a planet, one test line.
   - `tests/test_reaction_pause.py`: filled `facts` and `window_result` survive a save and a load; an old `HeldPlay` without `facts` loads.
   - `src/core/reaction_pause.py:288` `planet_name` repeats `hooks/card_labels.py:16`: use the existing one.
   - The docstring of `card_hold.cancel_in_place` says component cancels name no canceller; they do.
   - Branches the review found unreachable (`reaction_pause.py:332-333`, `:362`; `card_hold.py:526`, `:531-535`; `queued_plays.py:440`): confirm each, then delete.

## Done when

- Skilled Retreat, Experimental Battlestation, Exchange Program, Scuttle, Refit Troops, Rescue and Ghost Squad (from and to) name their choices; one test each.
- A card with a variable cost names the amount.
- A card that lets its player research a technology does not name it; a test checks the serialised facts.
- A made-up parameter value reaches no payload.
- The walk covers a combat and an invasion, and a new card that hides a choice fails it.

## QA

```bash
uv run pytest -q tests/test_card_hold.py tests/test_reaction_pause.py tests/test_web_data.py tests/test_visibility.py tests/test_tickets.py
uv run ruff check src tests
uv run mypy src tests
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell
npx vitest --run src/domains/game-shell/components/BottomHandDock
```

## Out of scope

- Timing of the windows; the look of the banner (T-0877 step 4).
- What a card may target: legality stays where it is.
