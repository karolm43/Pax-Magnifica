---
id: T-0381
title: PAX rulings W3-PN-2: C_promissory_notes creuss-iff ... ragh-s-call get tests (38 todo points)
status: done
owner: builder
scope: backend
created: 2026-12-12
---

## Goal

Every in-force PAX ruling point of `docs/rules_pax/C_promissory_notes.md`, headings `creuss-iff` ... `ragh-s-call`, that is still `todo` is proven by a test that asserts the point (or by a flow scenario), so the PAX corpus has no untested rules left in this range. About 38 points.

## Context

- Source: `docs/audit/full_app_review_2026-12-11/wave3_pax_todo.md` (partition of the 1,057 `todo` points; slice W3-PN-2 in the table at `:155-189`;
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

1. `tests/factions/test_flows_pax_notes.py` - tests with `@pax_ruling` for every `todo` point of the range (or `covered-by-flow`
   proposals naming an existing flow test).
2. `## Result` - table: point id | test | new/existing | notes; findings; `not-engine` proposals.

## Done when

- Every `todo` point of the range is cited by a body-checked test, proposed as `covered-by-flow` /
  `not-engine`, or listed as a finding with an `xfail(strict=True)` test.
- After the orchestrator's status-file edit, `tests/test_pax_ruling_coverage.py` is green.

## QA

```bash
uv run pytest -q tests/factions/test_flows_pax_notes.py tests/test_pax_ruling_coverage.py
uv run ruff check tests/factions/test_flows_pax_notes.py
uv run mypy tests/factions/test_flows_pax_notes.py
```

## Out of scope

- `tests/pax_rulings_status.json` (the orchestrator edits it); other headings; frontend.

## Result

All 38 `todo` points of the range (`creuss-iff` ... `ragh-s-call`, recounted from
`tests/pax_rulings_status.json`) are proven: 35 by `@pax_ruling` tests in
`tests/factions/test_flows_pax_notes.py`, 3 proposed as `covered-by-flow` below. No production
code was changed, no `xfail`, no `not-engine`, no findings. `tests/pax_rulings_status.json` was
not edited (orchestrator: delete the 35 cited `todo` entries; convert the 3 proposals).

| point id | test | new/existing | notes |
|---|---|---|---|
| creuss-iff/1 | test_pax_iff_cannot_be_played_twice_in_one_window | new | regained note, second play refused |
| creuss-iff/2 | test_pax_iff_wormhole_adjacency_types_delta_and_map_layer | new | alpha/beta/gamma pairwise |
| creuss-iff/3 | same | new | delta excluded, incl. from delta itself |
| creuss-iff/4 | same | new | map grid unchanged; layer only via effect |
| creuss-iff/7 | same | new | wormhole tokens count (`wormholes_at`) |
| creuss-iff/5 | test_pax_iff_move_bonus_from_a_wormhole_system | new | effective move 2->3 from wormhole, 2 elsewhere |
| creuss-iff/6 | test_pax_iff_unstoppable_beats_the_travel_ban | new | law `travel_ban=for` suppressed by the permit |
| fires-of-the-gashlai/5 | test_pax_fires_cannot_be_used_when_the_upgrade_is_owned | new | research refuses owned `ws`; note kept |
| fires-of-the-gashlai/6 | test_pax_fires_any_research_uses_the_note | new | real `technology.research` + source-tagged research event both spend it |
| gift-of-prescience/1 | test_pax_gift_token_survives_losing_the_strategy_card | new | token holder unchanged after card loss/swap |
| gift-of-prescience/2 | test_pax_gift_placement_is_automatic_when_the_naalu_gave_it_away | new | automatic placement for holder, no offer, not Naalu |
| gift-of-prescience/4 | test_pax_gift_token_placement_timing | new | strategy-end and highest-turn placements |
| gift-of-prescience/6 | test_pax_gift_blocks_naalu_telepathic | new | ready with card, blocked while gift in play |
| malevolency/1 | test_pax_malevolency_gives_the_note_to_a_neighbor | existing, strengthened | receiver hand, not `promissory_notes_in_play` |
| malevolency/2 | test_pax_malevolency_give_by_an_obsidian_holder | new | obsidian holder gives to neighbour, planet exhausted |
| malevolency/3 | test_pax_malevolency_status_reveal_returns_a_fleet_token | new | fleet 2->1, kept in hand, public reveal note |
| malevolency/4 | test_pax_malevolency_at_the_end_of_any_players_tactical_action | new (flow) | holder plays at a third player's tactical-action end |
| military-support/1 | test_pax_military_support_cannot_be_played_twice_in_one_window | new | regained note refused in same window |
| military-support/2 | test_pax_military_support_primary_and_secondary_windows | new | declared-strategic primary + STRATEGY_SECONDARY windows |
| military-support/3 | test_pax_military_support_when_sol_performs_a_strategy_card | existing, cited | places 2 infantry on a controlled planet |
| military-support/4 | test_pax_military_support_needs_no_sol_strategy_token | new | `strategic_cc=0`, still plays, +2 infantry |
| military-support/5 | test_pax_military_support_needs_a_controlled_planet | new | no controlled planet -> refused |
| political-favor/1 | test_pax_political_favor_by_a_holder_who_cannot_vote | new (flow) | holder owns no planet (0 votes), still predicts |
| political-favor/2 | test_pax_political_favor_predicts_an_agenda_outcome | existing, cited | holder in agenda `blocked` |
| political-favor/5 | same | existing, cited | note back right after prediction, pre-resolution |
| political-favor/3 | test_pax_favor_prediction_read_at_outcome_and_produces_paid | new | wrong outcome: no grant; right outcome: grant |
| political-favor/4 | same | new | 1 ship, dock system outside active, printed cost 2 paid |
| promise-of-protection/1 | test_pax_promise_of_protection_has_no_effect_in_hand | new | no active effect, Mentak ship untouched |
| promise-of-protection/2 | test_pax_promise_of_protection_against_a_third_player | existing, strengthened | round-start window vs third player |
| promise-of-protection/3 | same | existing, strengthened | Mentak ship removed, holder +1 in active system |
| promise-of-protection/4 | same | existing, strengthened | named home cruiser gone, unnamed cruiser stays |
| promise-of-protection/5 | test_pax_promise_of_protection_not_against_the_mentak | new | refused vs Mentak opponent |
| ragh-s-call/2 | test_pax_ragh_moves_the_dock_onto_the_gained_planet | existing, strengthened | dock form option asserted, chosen dock moves |
| ragh-s-call/4 | same | existing, strengthened | source infantry + ship stay |
| ragh-s-call/3 | test_pax_ragh_destination_checked_like_a_structure | new | board-only options, one-per-planet, DMZ, control |

Covered-by-flow proposals for the orchestrator's status edit (each verified green this session;
body-checked to assert every clause of the point):

- `C_promissory_notes/gift-of-prescience/8` -> `tests.test_pax_promissory_notes::test_gift_moves_the_zero_token_from_the_naalu_holder`
- `C_promissory_notes/malevolency/5` -> `tests.factions.test_flows_firmament::test_pax_malevolency_is_revealed_with_an_empty_fleet_pool`
- `C_promissory_notes/promise-of-protection/6` -> `tests.test_pax_promissory_notes::test_promise_of_protection_explains_why_it_is_not_playable`

### Findings

None. No test failed against current code; no production fix was needed (and none was made -
`src/core/hooks/promissory_pax.py` was touched only transiently for the anti-vacuity spot checks
below and is byte-clean again, verified with `git status`).

### Anti-vacuity

Tests-only ticket (no production change to revert), so two representative hooks were disabled
via the edit tool, the new tests run red, then the edits restored exactly and run green:

- `test_pax_iff_move_bonus_from_a_wormhole_system` with `_iff_move` forced to 0:
  `assert move_from(played, "101") == 3` -> `AssertionError: assert 2 == 3` (FAILED).
  Restored: green.
- `test_pax_military_support_cannot_be_played_twice_in_one_window` with the `MS_PLAYED`
  condition short-circuited to `if False:`: `assert not row["playable"]` -> `AssertionError: assert not True` (FAILED).
  Restored: green (2 passed together).
The remaining new tests assert exact playability reason strings / state predicates of the clause
they cite, so a vacuous pass would require the production predicate itself to produce them.

### QA

- `uv run pytest -q tests/factions/test_flows_pax_notes.py tests/test_pax_ruling_coverage.py tests/factions/test_flow_coverage.py` -> 47 passed.
- `uv run pytest -q tests/test_pax_promissory_notes.py::test_gift_moves_the_zero_token_from_the_naalu_holder tests/test_pax_promissory_notes.py::test_promise_of_protection_explains_why_it_is_not_playable tests/factions/test_flows_firmament.py::test_pax_malevolency_is_revealed_with_an_empty_fleet_pool` -> 3 passed (the covered-by-flow proposals).
- `uv run ruff check tests/factions/test_flows_pax_notes.py` -> no issues.
- `uv run mypy tests/factions/test_flows_pax_notes.py` -> success, no issues.
- Skipped: full suite and frontend QA (out of ticket scope; backend tests-only change).
