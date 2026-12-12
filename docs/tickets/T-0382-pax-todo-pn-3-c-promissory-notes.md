---
id: T-0382
title: PAX rulings W3-PN-3: C_promissory_notes spy-net ... war-funding get tests (29 todo points)
status: done
owner: builder
scope: backend
created: 2026-12-12
---

## Goal

Every in-force PAX ruling point of `docs/rules_pax/C_promissory_notes.md`, headings `spy-net` ... `war-funding`, that is still `todo` is proven by a test that asserts the point (or by a flow scenario), so the PAX corpus has no untested rules left in this range. About 29 points.

## Context

- Source: `docs/audit/full_app_review_2026-12-11/wave3_pax_todo.md` (partition of the 1,057 `todo` points; slice W3-PN-3 in the table at `:155-189`;
  caveats `:191-204`); T-0342 report `docs/audit/full_app_review_2026-12-11/REPORT.md` "PAX todo mass".
- Guard and point ids: `tests/test_pax_ruling_coverage.py` (docstring: id = `<file>/<heading-slug>/<index>`,
  cite with `@pax_ruling("<id>")`, `covered-by-flow` needs a resolvable `test`). The `todo` list for this
  slice = entries of `tests/pax_rulings_status.json` whose id starts with `C_promissory_notes/` and whose heading falls
  in the range above. Recount first: points may have moved since the report.
- Method per point: read the point in `docs/rules_pax/C_promissory_notes.md` and the card text in `assets/data/**`;
  look for a test that already asserts EVERY clause (about 17 % are expected to exist under another name -
  body-check before citing, never cite a near miss); otherwise write the smallest test through the real core
  path on the PAX content set (`variants.PAX`). An official-set proof alone is not enough for a PAX point.
- No engine path to prove: propose `not-engine` with a reason in `## Result`.
- A test that fails because the code is wrong: fix the code only if the fix is local to that component's hook
  and the rule text is unambiguous (name the file in `## Result`); otherwise mark the test
  `xfail(strict=True, reason=...)` and list it under `### Findings` for the director. Never weaken an assertion.
- `tests/pax_rulings_status.json` is shared by 33 tickets: do NOT edit it. List every point you proved
  (id -> test) in `## Result`; the orchestrator deletes those `todo` entries at commit time, then runs the guard.
- Depends on: -.

## Steps

1. `tests/test_pax_gate_notes_relics_agendas.py` - tests with `@pax_ruling` for every `todo` point of the range (or `covered-by-flow`
   proposals naming an existing flow test).
2. `## Result` - table: point id | test | new/existing | notes; findings; `not-engine` proposals.

## Done when

- Every `todo` point of the range is cited by a body-checked test, proposed as `covered-by-flow` /
  `not-engine`, or listed as a finding with an `xfail(strict=True)` test.
- After the orchestrator's status-file edit, `tests/test_pax_ruling_coverage.py` is green.

## QA

```bash
uv run pytest -q tests/test_pax_gate_notes_relics_agendas.py tests/test_pax_ruling_coverage.py
uv run ruff check tests/test_pax_gate_notes_relics_agendas.py
uv run mypy tests/test_pax_gate_notes_relics_agendas.py
```

## Out of scope

- `tests/pax_rulings_status.json` (the orchestrator edits it); other headings; frontend.

## Result

Recount first: 29 `todo` points in `spy-net` ... `war-funding` (7 Spy Net, 4 Ambuscade,
5 Tekklar Legion, 6 Trade Convoys, 7 War Funding), none previously marked. Existing proofs were
body-checked: the PAX tests in `tests/test_pax_promissory_notes.py` (real-play helpers) and the
official ruling/flow tests (`test_yssaril`, `test_flows_argent/letnev/hacan`) cover many clauses,
but several points were only partially asserted there (commodity cap, no-auto decisions, Tekklar
vs AFB/bombardment/space cannon, Ambuscade with no target controller, War Funding once-per-round
and second-round replay) and an official-set proof alone is not enough for a PAX point. So every
point got a new body-checked `@pax_ruling` test in the PAX content set in this ticket's file.
No production code changed (the PAX registrations in `src/core/hooks/promissory_pax.py` already
behave per the points); no `covered-by-flow` or `not-engine` proposals; no findings/xfails.

Changed files: `tests/test_pax_gate_notes_relics_agendas.py` (new section + imports), this ticket.

| point id | test | new/existing | notes |
|---|---|---|---|
| C_promissory_notes/spy-net/1 | test_pax_spy_net_already_held_played_once_then_not_again_this_turn | new | play, note returns, re-received, second play refused same turn |
| C_promissory_notes/spy-net/2 | test_pax_spy_net_received_at_turn_start_plays_at_once | new | receives at turn start, playable and plays, show offer opens |
| C_promissory_notes/spy-net/3 | test_pax_spy_net_show_two_take_one_discard_the_other | new | Yssaril shows 2, holder takes 1 |
| C_promissory_notes/spy-net/4 | test_pax_spy_net_needs_two_action_cards | new | 1 card: playability refuses and the effect raises |
| C_promissory_notes/spy-net/5 | test_pax_spy_net_both_decisions_have_no_auto | new | show decider = Yssaril, pick decider = holder, neither input has `auto` |
| C_promissory_notes/spy-net/6 | test_pax_spy_net_show_two_take_one_discard_the_other | new | other card is in `decks.action_card_discard`, not the Yssaril hand |
| C_promissory_notes/spy-net/7 | test_pax_spy_net_two_copies_count_as_two_cards | new | two sabotage copies are two show options; both can be shown |
| C_promissory_notes/strike-wing-ambuscade/1 | test_pax_ambuscade_gives_one_additional_die_to_a_unit_ability_roll | new | die source = 1 die, assignable to one chosen unit group |
| C_promissory_notes/strike-wing-ambuscade/2 | test_pax_ambuscade_only_against_units_not_controlled_by_argent | new | Argent-controlled planet targets block; third player allows |
| C_promissory_notes/strike-wing-ambuscade/3 | test_pax_ambuscade_opponent_from_combat_or_invasion_and_none_allows | new | invasion flips + no-controller allows + `_ambuscade_opponent` reads combat |
| C_promissory_notes/strike-wing-ambuscade/4 | test_pax_ambuscade_unit_ability_includes_afb_and_space_cannon | new | +1 at AFB, space-cannon and bombardment extra-dice points |
| C_promissory_notes/tekklar-legion/1 | test_pax_tekklar_does_not_touch_afb_bombardment_or_space_cannon | new | combat modifier moves; `roll_vs` afb/bombardment/space_cannon stay 0, no tekklar extra-dice source |
| C_promissory_notes/tekklar-legion/2 | test_pax_tekklar_triggers_only_at_ground_combat_start_vs_non_norr | new | space combat and vs-N'orr both refused |
| C_promissory_notes/tekklar-legion/3 | test_pax_tekklar_bonus_numbers_come_from_the_card_text | new | +1, +2 when active, holder only |
| C_promissory_notes/tekklar-legion/4 | test_pax_tekklar_bonus_numbers_come_from_the_card_text | new | `card_amounts` reads bonus=1, active_bonus=1 from the card text |
| C_promissory_notes/tekklar-legion/5 | test_pax_tekklar_returns_at_once_and_bonus_lasts_the_combat | new | note returned at once, COMBAT-scoped bonus effect in place |
| C_promissory_notes/trade-convoys/1 | test_pax_convoys_reduces_up_to_three_never_below_zero | new | -2/+2, >3 refused by input and clamped in effect, limit-2 lands on 0 |
| C_promissory_notes/trade-convoys/2 | test_pax_convoys_commodity_cap_applies | new | 3/4 commodities + reduce 2 stops at the cap of 4 |
| C_promissory_notes/trade-convoys/3 | test_pax_convoys_reduction_applies_before_order_and_is_consumed | new | limit reduced before any order; two split orders keep it consumed |
| C_promissory_notes/trade-convoys/4 | test_pax_convoys_ends_with_tactical_or_granted_production | new | TACTICAL_ACTION expiry(); granted production ends at skip_grant finish |
| C_promissory_notes/trade-convoys/5 | test_pax_convoys_nothing_produced_end_of_action_clears_it | new | no produce call, end of action restores the full limit |
| C_promissory_notes/trade-convoys/6 | test_pax_convoys_zero_reduction_is_legal_and_returns | new | reduce 0 playable, 0 commodities, card returns |
| C_promissory_notes/war-funding/1 | test_pax_war_funding_rerolls_only_combat_rolls_not_afb | new | AFB-phase and afb_assign states refused; inputs offer only combat dice |
| C_promissory_notes/war-funding/2 | test_pax_war_funding_once_per_round_but_again_in_a_later_round | new | second play same round refused even after re-receiving |
| C_promissory_notes/war-funding/3 | test_pax_war_funding_once_per_round_but_again_in_a_later_round | new | after COMBAT_ROUND expiry (round 2) it plays again |
| C_promissory_notes/war-funding/4 | test_pax_war_funding_rerolls_any_number_of_own_dice_vs_non_letnev | new | inputs min 0 / max all own dice; both dice rerolled (table roll recorded) |
| C_promissory_notes/war-funding/5 | test_pax_war_funding_cannot_reroll_opponent_dice | new | inputs have no opponent field; opponent dice unchanged after play |
| C_promissory_notes/war-funding/6 | test_pax_war_funding_after_the_roll_before_hits_assigned | new | ROLL step and losses-assigned states refused, ASSIGN window playable |
| C_promissory_notes/war-funding/7 | test_pax_war_funding_vs_letnev_does_not_trigger | new | defender = Letnev owner refused; vs a third player playable |

Orchestrator: delete these 29 `todo` entries from `tests/pax_rulings_status.json` at commit
(they are now covered by the `@pax_ruling` marks above) and re-run the guard.

### Anti-vacuity

No production change was needed, so the new tests were proved against temporary production
mutations in `src/core/hooks/promissory_pax.py` (edited, run, then restored with the edit tool;
`git diff` on that file is clean afterwards):

- `_tekklar_modifier` forced to return 0 + Spy Net pick discard removed ->
  `test_pax_tekklar_*` and `test_pax_spy_net_show_two_*` / `..._two_copies_*` failed
  (e.g. `AssertionError: assert 0 == 2` on the combat-roll modifier, discard pile empty).
- Ambuscade Argent-opponent check disabled, War Funding Letnev-opponent check disabled,
  Trade Convoys commodity gain forced to 0 ->
  `test_pax_ambuscade_only_against_units_not_controlled_by_argent`,
  `test_pax_war_funding_vs_letnev_does_not_trigger` (`assert not True`),
  `test_pax_convoys_reduces_up_to_three_never_below_zero` and
  `test_pax_convoys_commodity_cap_applies` (`assert 3 == 4`) failed.
- After restoring all mutations: `uv run pytest -q tests/test_pax_gate_notes_relics_agendas.py
  tests/test_pax_ruling_coverage.py` -> `56 passed`.

### QA

- `uv run pytest -q tests/test_pax_gate_notes_relics_agendas.py tests/test_pax_ruling_coverage.py`
  -> 56 passed (51 file tests incl. 26 new PN-3 tests/groupings, 5 guard tests).
- `uv run ruff check tests/test_pax_gate_notes_relics_agendas.py` -> no issues.
- `uv run mypy tests/test_pax_gate_notes_relics_agendas.py` -> no issues.
- Skipped: none of the ticket QA. `tests/pax_rulings_status.json` untouched per instructions
  (the guard is green now via the existing `todo` entries + new marks; it stays green after the
  orchestrator deletes the 29 entries because every id is marked).

### Findings

None. No `xfail(strict=True)` tests, no `not-engine` or `covered-by-flow` proposals.
