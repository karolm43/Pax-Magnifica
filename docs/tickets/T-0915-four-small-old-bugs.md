---
id: T-0915
title: Four small old bugs - predictions without names, votes shown too low, hidden parameters, a lost promissory note
status: done
owner: builder
scope: mixed
created: 2026-12-24
---

## Goal

The list of predictions names the strategy card instead of a number. The seats in the agenda phase show all votes a player can cast. No client receives the private parameters of a card that waits for Sabotage. In PAX nobody
is left out when one player has to give promissory notes to several others.

## Context

- Predictions: `src/api/web_agenda.py` `_outcome_info` still makes its own label; the central one is `src/core/hooks/card_labels.py` `outcome_name` (T-0910).
- Votes: `frontend/src/domains/agenda/agendaView.ts` adds planets and extra votes but not the votes from trade goods (Executive Order), which the backend sends as `tradeGoodsVotes` (`src/core/agenda_phase.py`). Report of T-0912, S-2.
- Parameters: `HeldPlay.params` in `src/core/visibility.py` is not redacted in the projected state. T-0901 decided which choices are public; the window uses `facts`, not `params`.
- Notes: `src/core/agenda_tally.py` `queue_notes` reserves the first giveable note for each receiver before any answer (report row D-1). PAX agendas Seed of an Empire and Committee Formation; `docs/rules_tirules/F_mahact.md:18-20`.

## Steps

1. Write the risk cases into `## Result` first.
2. `src/api/web_agenda.py`: use `outcome_name` for everything that is not a player, planet or law.
3. `frontend/src/domains/agenda/agendaView.ts`: count the trade good votes; the number equals the backend's maximum.
4. `src/core/visibility.py`: `HeldPlay.params` is empty for everyone but the player of the card. Check first who reads it in `src/api/`, `src/engine/` and `frontend/src/`.
5. `src/core/agenda_tally.py`: who still gets a note is decided when it is their turn, with the hand as it is then. A receiver is skipped only when no note can be given. The giver never has to answer without a choice.
6. Tests: `tests/test_visibility.py`, `tests/test_agenda_effects.py`, `tests/test_web_data.py`, a vitest for the agenda seats; the `xfail` test D-1 in `tests/test_hidden_bugs_found.py` becomes a normal test.

## Done when

- A prediction on a strategy card, a law, a planet and a player each shows a name for every viewer.
- With Executive Order the seat shows the votes from trade goods; without it nothing changes.
- The projected state of another player, an observer and a bot holds no parameter of the held card; its player and the resolution still have them, also after a save and load.
- Three receivers, a giver with fewer notes, a Mahact receiver, a note that leaves the hand in between: everybody who can get one gets one, in the order of the card.
- `## Result` has `### Anti-vacuity` for each of the four.

## QA

```bash
uv run pytest -q -n 4 tests/test_visibility.py tests/test_agenda_effects.py tests/test_card_hold.py tests/test_hidden_bugs_found.py tests/test_hidden_information_walk.py tests/test_tickets.py
uv run ruff check src tests
uv run mypy src tests
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/agenda
npx vitest --run src/domains/agenda
```

## Out of scope

- The look of the agenda phase.
- The "units committed" window, which never names the units.

## Result

### Risk cases (written before the changes)

1. Predictions name the outcome:
   - R1 strategy card prediction ("2" on a strategy-card agenda) shows "Diplomacy", not "2".
   - R2 law prediction ("censure") shows "Political Censure".
   - R3 planet prediction ("jord") shows "Jord".
   - R4 player prediction ("p1") shows the faction name ("The Federation of Sol"), never a raw id.
   - R5 "for"/"against" stay "For"/"Against".
   - Test: `tests/test_agenda_effects.py::test_prediction_labels_name_strategy_law_planet_and_player`, plus web-data payload `tests/test_web_data.py::test_web_data_prediction_label_names_strategy_card`.

2. Agenda seats count trade-good votes:
   - R6 Executive Order voter (available 4, tradeGoodsVotes 3) shows 7 seats, matching backend `max_votes`.
   - R7 without Executive Order (no tradeGoodsVotes/commoditiesVotes) seats unchanged.
   - R8 conditional extra seats apply when only trade goods are ordinary votes (available 0, tradeGoodsVotes 2, extraIfVoting 3 → 5).
   - Test: `frontend/src/domains/agenda/agendaView.test.ts`.

3. HeldPlay.params hidden from everyone but the card's player:
   - R9 projection for another player has empty held params.
   - R10 projection for an observer and a bot has empty held params.
   - R11 projection for the owner keeps the params.
   - R12 full-state save/load keeps the params; owner projection keeps them, other projection still redacts; resolution after save/load still uses the params.
   - Tests: `tests/test_visibility.py::test_held_play_params_are_private_to_its_player`, `tests/test_card_hold.py::test_saved_held_play_params_still_resolve_after_load`.

4. PAX notes (Seed of an Empire / Committee Formation):
   - R13 (D-1) first receiver gets the second note; Mahact second receiver still gets the remaining noteable one (existing xfail becomes normal test `test_second_receiver_not_dropped_by_first_receivers_reserved_note`).
   - R14 three receivers, giver has fewer notes: notes follow card order, Mahact receiver skipped only when no note can be given to them, no offer without a choice left.
   - R15 Mahact first receiver with only an Alliance note in the hand is skipped, the next receiver gets it.
   - R16 a note leaving the hand between answers is covered by R13/R14 (the earlier answer takes a note out of the hand before the next receiver's turn); an extra test for manual removal was dropped because it passed the old precomputed schedule too.
   - Tests: `tests/test_hidden_bugs_found.py` (all PAX-note cases beside D-1).

### Changed files
- `src/api/web_agenda.py` — `_outcome_info` labels non-planet/non-law outcomes through `card_labels.outcome_name` (strategy card, player faction, objectives, techs...).
- `src/core/visibility.py` — `redact_reaction_windows` clears `HeldPlay.params` for every viewer except the card's player (also observer / all-redacted projection).
- `src/core/agenda_tally.py`, `src/core/hooks/agendas_common.py` — `queue_notes` keeps receivers in card order without reserving notes up front; the next receiver with a giveable note is chosen from the current hand at each turn (`next_receiver`); a stale mandatory  offer gets an unanswerable form so it lapses instead of asking without a choice. `agendas_common.py` is the immediate hook neighbour of `GIVE_NOTE_ABILITY`; no payment code touched.
- `frontend/src/domains/agenda/agendaView.ts` — `voterSeats` adds `tradeGoodsVotes` and `commoditiesVotes` and uses ordinary seats for conditional extra seats.
- `frontend/src/domains/agenda/agendaView.test.ts` — seat tests for Executive Order trade goods, no Executive Order, commodities + conditional extra.
- `tests/test_agenda_effects.py` — prediction labels for strategy card, law, planet, player.
- `tests/test_web_data.py` — web-data `agendaPhase.predictions` names the strategy card.
- `tests/test_visibility.py` — held-play params private to its player; observer/bot/other empty; owner and save/load keep them.
- `tests/test_card_hold.py` — saved held-play params still resolve after load.
- `tests/test_hidden_bugs_found.py` — D-1 xfail removed; three receiver / fewer notes / Mahact / dynamic hand/order tests.

Readers of `HeldPlay.params` checked before redacting: `src/api` (`web_game._held_play` never emits `params`), `src/engine` (only card/player/eligible/pass fields), `frontend/src` (`HeldPlayData` has no params); the resolution uses the unprojected server state in `core/action_cards.execute_played`.

QA:
- `uv run pytest -q -n 4 tests/test_visibility.py tests/test_agenda_effects.py tests/test_card_hold.py tests/test_hidden_bugs_found.py tests/test_hidden_information_walk.py tests/test_tickets.py` → 146 passed.
- Extra old tests of changed mechanics: `tests/test_agenda_tally.py`, `tests/test_activity.py::test_pax_note_giving_is_in_the_feed`, `tests/test_pax_agendas_2.py::test_arbiter_gives_notes_in_vote_order`, `tests/test_card_labels.py` → 33 passed; `tests/test_web_data.py::test_web_data_prediction_label_names_strategy_card` → 1 passed.
- `uv run ruff check src tests` → No issues found.
- `uv run mypy src tests` → No issues found.
- `cd frontend; npx tsc --noEmit -p tsconfig.app.json` → No errors.
- `npx eslint src/domains/agenda` → No issues.
- `npx vitest --run src/domains/agenda` → 88 passed.

Skipped checks: Playwright (none in ticket QA; not run). Full pytest not run (test budget).

### Anti-vacuity

1. Predictions (reverted `_outcome_info` to old raw-title branch):
   - `tests/test_agenda_effects.py::test_prediction_labels_name_strategy_law_planet_and_player` failed at line 571 (`AssertionError` dictionary mismatch: old label `"2"` vs `"Diplomacy"`).
   - `tests/test_web_data.py::test_web_data_prediction_label_names_strategy_card` failed at line 503 (`AssertionError` dictionary mismatch).
   - Restored change: both pass.

2. Agenda seats (reverted `voterSeats` to old `available + extra`):
   - `frontend/src/domains/agenda/agendaView.test.ts` "counts Executive Order trade good votes in the seats a player holds" failed: `expected 4 to be 7` at agendaView.test.ts:122.
   - Restored change: full `src/domains/agenda` vitest 88 passed.

3. HeldPlay params (reverted visibility redaction hunk):
   - `tests/test_visibility.py::test_held_play_params_are_private_to_its_player` failed at line 53: `AssertionError` `HeldPlay.params == {'planet': 'jord'}` for another viewer instead of `{}`.
   - Restored change: test passes.

4. PAX notes (reverted `queue_notes` + `agendas_common._note_queue_inputs`/`_give_note` to the old schedule):
   - `test_second_receiver_not_dropped_by_first_receivers_reserved_note` failed at line 146: `assert ['p3'] == ['p3', 'p2']`.
   - `test_three_receivers_fewer_notes_and_mahact_receiver_skip_in_card_order` failed at line 172: `assert [] == ['red_cf']`.
   - `test_mahact_receiver_skipped_when_only_alliance_note_left` failed at line 190: `IndexError: list index out of range` (no offer created after precomputed single-option path).
   - Restored change: all pass.

A save made in the middle of the old queue goes on, but receivers the old code had dropped stay dropped.

### Attempt 2 - reviews

Rework:
- `tests/test_hidden_bugs_found.py` — `test_leftover_note_offer_is_dropped_and_queue_ends` (human and bot givers): two offers are created for the two notes; after `red_cf` goes to p3, `no_note_inputs()` keeps the left-over offer unanswerable (checked through `offers.offer_view` on a clone with no giveable notes), the accepted state has no pending offer and no `GIVE_NOTES_KEY` effect.
- `tests/test_hidden_bugs_found.py` — `test_pax_affirmation_and_defense_note_forms_never_ask_without_a_choice`: both one-off PAX note forms (`agendas_pax_4.py` lines 639/1941) return `agenda_tally.no_note_inputs()` when nothing can be given.
- `src/core/hooks/agendas_pax_4.py` — Affirmation of Divine Right and Homeland Defense Act note-choice inputs use `no_note_inputs()` on every unanswerable branch (only this file touched in hooks besides `agendas_common.py`).
- `src/core/visibility.py` — `HeldPlay.counter.params` cleared for every viewer except the counter card's player; assertion added in `tests/test_visibility.py`.
- `src/api/web_agenda.py` — English comment; explicit `for`/`against` branches dropped (outcome_name returns the same text, including under the `law` kind).
- `src/core/hooks/agendas_common.py` — local `next_receiver` renamed `next_pid`.
- `tests/test_agenda_effects.py` — prediction labels also cover objective, technology, `for`, `against` and `law` + `for`.
- `tests/test_visibility.py` — bot is a real `ControlType.BOT` seat observed through `observation.observe`, plus a real other player seat.
- `tests/hidden_walk_kit.py` — removed the two PAX note-choice hooks from `EXPECTED_EMPTY_EVENT_HOOKS` (their forms now always return the unanswerable shape).

QA (rework, once at the end):
- `uv run pytest -q -n 4 tests/test_visibility.py tests/test_agenda_effects.py tests/test_card_hold.py tests/test_hidden_bugs_found.py tests/test_hidden_information_walk.py tests/test_tickets.py` → 149 passed.
- `uv run ruff check src tests` → No issues found.
- `uv run mypy src tests` → No issues found.
- `cd frontend; npx tsc --noEmit -p tsconfig.app.json` → No errors.
- `npx eslint src/domains/agenda` → No issues.
- `npx vitest --run src/domains/agenda` → 88 passed.
- Extra old tests touched by rework: `tests/test_web_data.py::test_web_data_prediction_label_names_strategy_card`, `tests/test_pax_agendas_4.py::test_affirmation_notes_at_the_end_of_the_strategy_phase`, `tests/test_pax_agendas_2.py::test_arbiter_gives_notes_in_vote_order` → 3 passed.
- Skipped: Playwright (none in ticket QA); full pytest (test budget).

#### Anti-vacuity (rework)
1. `no_note_inputs()` replaced by `[]`:
   - `test_leftover_note_offer_is_dropped_and_queue_ends[HUMAN]` and `[BOT]` failed at `tests/test_hidden_bugs_found.py:218` (`assert not offer_inputs.has_legal_answer(view["inputs"])`; `has_legal_answer([])` is True).
   - Restored: both pass.
2. `agendas_pax_4.py` note inputs reverted to `[]`/direct `note_choice`:
   - `test_pax_affirmation_and_defense_note_forms_never_ask_without_a_choice` failed at `tests/test_hidden_bugs_found.py:241` (`assert inputs`; empty list).
   - Restored: passes.
3. Counter params redaction reverted:
   - `test_held_play_params_are_private_to_its_player` failed at `tests/test_visibility.py:62` (`owner.held_play.counter.params == {}` got `{'trade_goods': 1}`).
   - Restored: passes.

### Closing (orchestrator, 2026-12-25)

- Built by DeepSeek V4.1 Flash; reviews on Muse Ember: round 1 both CHANGES_REQUESTED (no test for the left-over note offer), round 2 both APPROVE.
- QA: pytest 242 passed, ruff, mypy, tsc, eslint clean, vitest agenda 88 passed. Full pytest runs before the merge into main. Not run: Playwright.
