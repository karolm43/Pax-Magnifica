---
id: T-0323
title: Trade goods land on unchosen strategy cards when the last card is chosen, not at the next round
status: done
owner: builder
scope: backend
created: 2026-12-11
---

## Goal

As soon as the last strategy card of the round is chosen, every unchosen card gets its +1 trade good (Step 2 of the
strategy phase). During the whole action phase the strategy-card row shows the real number of trade goods that the
next picker will take. Nothing is added a second time at the round change.

## Context

- Rules: `docs/rules/R13.md` (fixed by T-0322); ruling `docs/rules_tirules/R_strategy_phase.md:16-17` (Step 2, none
  placed in a 4- or 8-player game because every card is chosen).
- Code: `src/core/phase_flow.py:67-73` `announce_next_round` -> `strategy_phase.close_round_cards`
  (`src/core/strategy_phase.py:624-635`), placement helper `:485-539`; the last pick is
  `strategy_phase.pick_strategy_card` (`:295`, choice written at `:390`). Read `close_round_cards` fully: it also
  returns cards / handles Political Stability (a kept card is not "unchosen" - keep today's behaviour for it) -
  move ONLY the trade-good placement.
- Manipulate Investments places its trade goods at the start of the phase (`src/core/hooks/reactions_misc.py:88-102`,
  `src/core/strategy_phase.py:542-554`); tests `tests/rulings_general/test_rulings_ac_eco_planets.py:344-366` must
  stay green (its trade goods and Step 2's +1 add up on the same card).
- Activity feed: if today's placement has an activity entry, it moves with it (guard `tests/test_activity.py`); if
  none exists, add none.
- Bot: `src/engine/` reads trade goods from state only - no change expected; run the fast engine checks below.

## Steps

1. `src/core/strategy_phase.py` - when the pick that completes the strategy phase lands (every player has all the
   cards they choose this round), place +1 TG on each unchosen card; `close_round_cards` no longer places them.
2. `src/core/phase_flow.py` - `announce_next_round` docstring/order updated; no double placement.
3. `tests/test_strategy_phase.py` - new: 6-player game, after the last pick the 2 unchosen cards hold +1 TG during
   the action phase; at the round change they do not gain a second one; 4-player game (2 picks each): no card gets
   a TG; a card with Manipulate Investments trade goods gets +1 on top.

## Done when

- The new tests pass; Anti-vacuity: with the old round-change placement restored the action-phase assertion fails.
- `tests/rulings_general/test_rulings_ac_eco_planets.py` and the existing strategy tests stay green.

## QA

```bash
uv run pytest -q tests/test_strategy_phase.py tests/test_strategy_leadership.py tests/test_strategy_diplomacy_politics_imperial.py tests/rulings_general/test_rulings_ac_eco_planets.py tests/test_activity.py
uv run pytest -q -n auto --ignore=tests/engine
uv run ruff check src/core/strategy_phase.py src/core/phase_flow.py tests/test_strategy_phase.py
uv run mypy src/core/strategy_phase.py src/core/phase_flow.py tests/test_strategy_phase.py
```

## Out of scope

- The strategy-phase start pause (T-0324), Political Stability rules (T-0315/T-0318), frontend (the row already
  renders the state value).

## Result

Placement move (Step 2 = last pick, R13):

- `src/core/strategy_phase.py`:
  - `pick_strategy_card`: when the pick makes `next_strategy_picker` return `None` (every player has
    all cards they choose this round - kept Stability cards and Checks-and-Balances choices counted
    by that predicate), `_place_unpicked_tg` puts +1 TG from the supply on each unchosen card
    (PAX 84.2b exhausted-pool skip preserved), and the placement is marked on `last_strategy_pick`
    (`step2_tg_round` / `step2_tg_cards`).
  - `close_round_cards` no longer accumulates: it only returns the cards (`reset_strategy_cards`),
    keeping the Political Stability kept-card behaviour and the no-holder no-op.
  - `accumulate_unpicked_tg` keeps its public contract as the fallback for states built without
    `pick_strategy_card` (manual/God-Mode, status step 8 in `status_phase.py` - out of scope, not
    touched), but is a no-op once Step 2 placed this round, so the round change cannot add a
    second portion on the normal flow.
  - `undo_last_pick` (Public Disgrace) removes the Step 2 tokens of the undone completing pick;
    the re-pick places them on the then-unchosen cards.
- `src/core/phase_flow.py`: `announce_next_round` docstring/order updated (cards return, round +1;
  no TG placement); matching comment in `auto_advance`. No behaviour change beyond the removal of
  the duplicate placement (which lived in `close_round_cards`).

Tests (`tests/test_strategy_phase.py`):

- New: `test_step2_tg_land_on_last_pick_six_players` (6p: 7/8 hold +1 right after the last pick;
  `close_round_cards` and legacy `accumulate_unpicked_tg` add nothing), 
  `test_step2_no_tg_when_every_card_chosen_four_players` (4p, 2 picks each: no TG anywhere),
  `test_step2_tg_stack_on_manipulate_investments` (Investments 2 TG on card 7 + Step 2 = 3),
  `test_step2_tg_undone_with_the_last_pick` (Disgrace undo of the completing pick takes the tokens back).
- Updated: `test_accumulate_adds_one_tg_to_unpicked` (Step 2 already placed; second accumulate is
  a no-op) and `test_pax_close_round_cards_skips_an_exhausted_unchosen_card` (84.2b now asserted at
  the picks/Step 2 plus Stability kept cards through the close).

QA (exact commands from the ticket):

- `uv run pytest -q tests/test_strategy_phase.py tests/test_strategy_leadership.py tests/test_strategy_diplomacy_politics_imperial.py tests/rulings_general/test_rulings_ac_eco_planets.py tests/test_activity.py`
  → **244 passed**.
- `uv run pytest -q -n auto --ignore=tests/engine`
  → **9532 passed, 112 skipped, 1 failed**: `tests/test_pax_ruling_coverage.py::test_every_in_force_point_has_a_test_or_status`
  (`C_action_cards/ghost-squad/9` has no test/status) — unrelated to this ticket's files (T-0313's
  in-flight ruling point in the same tree); not touched (out of scope).
- `uv run ruff check src/core/strategy_phase.py src/core/phase_flow.py tests/test_strategy_phase.py` → no issues.
- `uv run mypy src/core/strategy_phase.py src/core/phase_flow.py tests/test_strategy_phase.py` → no issues.

### Anti-vacuity

Disabled the Step 2 placement hunk in `pick_strategy_card` (`if picker_next is None:` → `if False:`,
edited only in my own file), ran `uv run pytest -q tests/test_strategy_phase.py -k "step2"`:

- `test_step2_tg_land_on_last_pick_six_players` FAILED (unchosen cards at 0 after the last pick),
- `test_step2_tg_stack_on_manipulate_investments` FAILED — `assert state.strategy_card_tg[7] == 3` got `2 == 3` (`tests/test_strategy_phase.py:676`),
- `test_step2_tg_undone_with_the_last_pick` FAILED — `assert state.strategy_card_tg.get(7, 0) == 1 ...` got `0 == 1` (`tests/test_strategy_phase.py:693`);
  the 4-player no-TG negative case passed by nature.

Restored the hunk; `uv run pytest -q tests/test_strategy_phase.py -k "step2 or accumulate or pax_close"`
→ **8 passed**, and the full first QA line above → **244 passed**.
