---
id: T-0203
title: PAX promissory note fixes - Spy Net, Promise of Protection, Military Support, Gift of Prescience, Support for the Throne, Trade Convoys
status: done
owner: builder
scope: backend
created: 2026-12-07
---

## Goal

Six PAX notes follow our rulings: Spy Net counts two copies as two cards; Promise of Protection and Military Support
check reinforcements and are not playable without a target; Gift of Prescience moves the single "0" token;
Support for the Throne's extra token ignores the holder's own copies; Trade Convoys accepts a reduction of 0.

## Context

- Rulings: `docs/rules_pax/C_promissory_notes.md` (`## Spy Net`, `## Promise of Protection`, `## Military Support`,
  `## Gift of Prescience`, `## Support for the Throne`, `## Trade Convoys`).
- Gaps: `src/core/hooks/promissory_pax.py:1005`, `:1048`, `:1068` (dedupe by name); `:875`; `:635`; `:439`, `:493`;
  `:1375-1378`; `:1257-1258`.
- Lane C. Malevolency is fixed in T-0200 (lane B owns `factions/firmament.py`).

## Steps

1. Fix each clause in `promissory_pax.py` (playability through `promissory_play` gates, reinforcements via
   `board_reinforcements`), no per-card branch in core.
2. Tests: `tests/test_pax_promissory_notes.py`; API flows in `tests/factions/test_flows_pax_notes.py`; update the gap
   entries in `C_promissory_notes.md`.

## Done when

- Six gaps gone; tests green.

## QA

```bash
uv run pytest -q tests/test_pax_promissory_notes.py tests/factions/test_flows_pax_notes.py tests/test_promissory_play.py tests/test_activity.py tests/test_tickets.py
uv run ruff check src/core/hooks/promissory_pax.py
uv run mypy src/core/hooks/promissory_pax.py
```

## Out of scope

- Malevolency (T-0200), `frontend/**`.

## Result

### Changed files

- `src/core/hooks/promissory_pax.py` — the six clauses:
  - Spy Net counts cards, not names: the condition, the effect guard and the show form keep
    duplicates, each copy gets a unique option id (`<card>#<n>`, the value stays the card id),
    and the show validation checks the hand as a multiset (`Counter`); the pick shows identical
    copies as one choice and discards exactly one copy after the take.
  - Promise of Protection offers only cruiser/destroyer types the holder can place
    (`board_reinforcements.can_place`), names a Mentak with no ship and a holder who cannot place
    the type with two different refusals, and - when the holder's pool is empty - offers the
    type-scoped board sources from `board_reinforcements.source_options` plus "Do not place it"
    (R_component_limitations: the swap is never forced). The ship is placed through
    `board_reinforcements.place_unit`; the Activity note records the system the taken unit left.
  - Military Support: unchanged single `unit_ops.place_units` call (infantry has substitute
    tokens, so the earlier reinforcement check was dead code - the gap was not real).
  - Gift of Prescience puts the "0" token down even when a player already holds it
    (`initiative_zero.place` moves the single token) at all three timings, and does nothing (no
    repeated "is first in the initiative order" note) when the holder already has it.
  - Support for the Throne asks for another PLAYER's token, not for another copy's tokens.
  - Trade Convoys accepts a 0 reduction (no commodities, the effect is still consumed and the
    card returns).
- `tests/test_pax_promissory_notes.py` — 9 new tests
  (`test_spy_net_counts_two_copies_of_one_card`,
  `test_promise_of_protection_explains_why_it_is_not_playable`,
  `test_promise_of_protection_refuses_an_illegal_board_source`,
  `test_promise_of_protection_takes_the_ship_from_the_board`,
  `test_promise_of_protection_can_decline_the_board_swap`,
  `test_promise_of_protection_source_is_scoped_to_the_chosen_type`,
  `test_gift_moves_the_zero_token_from_the_naalu_holder`,
  `test_gift_phase_end_moves_the_telepathic_token`,
  `test_gift_highest_turn_is_placed_once`,
  `test_support_extra_token_ignores_the_same_holders_other_copy`,
  `test_support_extra_token_needs_another_players_token`,
  `test_trade_convoys_accepts_a_zero_reduction`).
- `tests/factions/test_flows_pax_notes.py` — 3 new API flows
  (`test_pax_spy_net_shows_two_copies_of_one_action_card`,
  `test_pax_promise_of_protection_takes_the_holders_ship_from_the_board`,
  `test_pax_trade_convoys_accepts_a_zero_reduction`); the Spy Net flow reads the show offer's
  form (unique ids per copy) and the POP flow reads its board-source field from
  `/promissory/{note}/form`; the Military Support flow asserts the 2 infantry land;
  `_advance_to_round_start` declines the Announce Retreats window for the combatants named in
  `active_combat`, so a combat with a legal retreat target still reaches `COMBAT_ROUND/START`.
- `docs/rules_pax/C_promissory_notes.md` — the six fixed gaps removed from
  "## Implementation gaps" (Malevolency is lane B's; after both lanes the section reads "None.").

### QA

```bash
uv run pytest -q tests/test_pax_promissory_notes.py tests/factions/test_flows_pax_notes.py tests/test_promissory_play.py tests/test_activity.py tests/test_tickets.py
# 171 passed in 13.80s
uv run ruff check src/core/hooks/promissory_pax.py tests/test_pax_promissory_notes.py tests/factions/test_flows_pax_notes.py
# Ruff: No issues found
uv run mypy src/core/hooks/promissory_pax.py tests/test_pax_promissory_notes.py tests/factions/test_flows_pax_notes.py
# mypy: No issues found
```

Extra targeted runs (round 1): `tests/factions/test_naalu.py tests/test_active_effects_view.py
tests/test_pax_kit.py tests/test_promissory_play.py` - 81 passed. Broader PAX set
(`test_elimination`, `test_pax_alliance`, `test_pax_content_set`, `test_pax_coverage`,
`test_pax_errata_inherit`, `test_pax_windows_guard`, `test_variants`, `test_flows_yssaril`,
`test_yssaril`) - 168 passed, 1 failed:
`test_pax_literal_guard.py::test_every_occurrence_is_classified_with_its_count` on
`src/core/hooks/factions/muaat.py` and `src/core/hooks/technologies_pax.py` - files of other
lanes, untouched by this ticket.

### Skipped checks

- Full suite and `tests/engine/` not run: the ticket's QA contract is targeted, and parallel lanes
  edit the same working tree.
- Frontend QA: no `frontend/**` change.

### Open questions

- None. The Military Support gap was not real (infantry is unlimited: `production._DUAL` makes
  `reinforcements_left` return `None`); the bullet stays removed and the placement is unchanged.

### Anti-vacuity

Round 2 (review fixes): the production file was replaced with its round-1 version and the
new/changed tests run; each failed on its own assertion, then the fixes were restored and the
same tests re-run green.

| test | failure with the round-1 production code |
| --- | --- |
| `test_pax_spy_net_shows_two_copies_of_one_action_card` (flow) | `tests/factions/test_flows_pax_notes.py:211: assert ['sabotage', 'sabotage'] == ['sabotage#1', 'sabotage#2']` |
| `test_promise_of_protection_explains_why_it_is_not_playable` | `tests/test_pax_promissory_notes.py:928: assert 'cannot place a cruiser or destroyer' in 'The Mentak player has no cruiser or destroyer you could replace.'` |
| `test_promise_of_protection_refuses_an_illegal_board_source` | `tests/test_pax_promissory_notes.py:942: Regex pattern did not match 'Do not place it'; actual: 'Choose one of your own cruisers from the board.'` |
| `test_promise_of_protection_takes_the_ship_from_the_board` | `ValueError: Choose one of your own cruisers from the board.` (`promissory_pax.py:920`; the round-1 key was `source`, not `source_cruiser`) |
| `test_promise_of_protection_can_decline_the_board_swap` | `ValueError: Choose one of your own cruisers from the board.` (no decline option) |
| `test_promise_of_protection_source_is_scoped_to_the_chosen_type` | `tests/test_pax_promissory_notes.py:1001: assert 'source_cruiser' in {... 'source': ...}` |
| `test_gift_highest_turn_is_placed_once` | `tests/test_pax_promissory_notes.py:1031: assert 2 == 1` (the note repeated) |

Restored run: 62 passed in the two touched test files, 171 passed in the full ticket QA set.

Round 1 (initial implementation): the production file was set back to HEAD and the then-new
tests failed clause by clause - Spy Net two-copy playability (`assert False`), POP without a
legal ship (`assert not True`) and without the board move (`assert 8 == (8 - 1)`), Gift token
move (`assert 'p2' == 'p1'` twice), SftT same-holder extra token (`assert ['p2'] == ['p2', 'p2']`),
Trade Convoys 0 (`ValueError: Choose at least 1 point of PRODUCTION to reduce.` in the unit test
and as a 422 in the flow), Spy Net show window (`No offer 'show 2' for p1: []`), POP flow
(`assert 8 == (8 - 1)`); restored 59/168 green.
`test_support_extra_token_needs_another_players_token` guards behaviour that must NOT change
(another player's token still blocks the extra token) and stays green without the change.
The Military Support API flow asserts the real 2-infantry placement (also true before the
change); its former reinforcement unit test was removed with the reverted dead-code check.

### Attempt 2 — review fixes

1. POP no longer forces the board swap: the empty-pool field offers `board_reinforcements`
   board sources plus "Do not place it"; declining still removes the Mentak ship, places
   nothing and returns the card (R_component_limitations). Tests: decline branch + illegal source.
2. Military Support reverted to one `place_units` call; the reinforcement unit test was deleted
   (infantry is unlimited, the check was dead code). The gap bullet stays removed with a note
   above that it was not a real gap.
3. Spy Net option ids are unique per copy (`<card>#<n>`, value still the card id); the API flow
   reads the ids the show offer's form produces and posts their values.
4. POP board sources now come from `board_reinforcements.source_options` (`position|zone`), and
   the Activity note records the system the taken unit left (`position`) with `units`/`lost`.
5. Gift gained the end-of-turn (`gift_highest_turn`) test, and the three timings skip placement
   when the holder already has the token, so the feed note is not repeated.
6. POP refusals are distinct: "The Mentak player has no cruiser or destroyer on the board." vs
   "You cannot place a cruiser or destroyer: none is left in your reinforcements and none can be
   taken from the board."
7. The board-source field is per type (`source_<type>`) and scoped with `when_in("ship", ...)` to
   the ship values of that type.
8. `_advance_to_round_start` derives the two combatants from `active_combat`.


