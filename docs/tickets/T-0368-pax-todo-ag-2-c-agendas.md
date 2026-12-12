---
id: T-0368
title: PAX rulings W3-AG-2: C_agendas classified-document-leaks ... economic-equality get tests (36 todo points)
status: done
owner: builder
scope: backend
created: 2026-12-12
---

## Goal

Every in-force PAX ruling point of `docs/rules_pax/C_agendas.md`, headings `classified-document-leaks` ... `economic-equality`, that is still `todo` is proven by a test that asserts the point (or by a flow scenario), so the PAX corpus has no untested rules left in this range. About 36 points.

## Context

- Source: `docs/audit/full_app_review_2026-12-11/wave3_pax_todo.md` (partition of the 1,057 `todo` points; slice W3-AG-2 in the table at `:155-189`;
  caveats `:191-204`); T-0342 report `docs/audit/full_app_review_2026-12-11/REPORT.md` "PAX todo mass".
- Guard and point ids: `tests/test_pax_ruling_coverage.py` (docstring: id = `<file>/<heading-slug>/<index>`,
  cite with `@pax_ruling("<id>")`, `covered-by-flow` needs a resolvable `test`). The `todo` list for this
  slice = entries of `tests/pax_rulings_status.json` whose id starts with `C_agendas/` and whose heading falls
  in the range above. Recount first: points may have moved since the report.
- Method per point: read the point in `docs/rules_pax/C_agendas.md` and the card text in `assets/data/**`;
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

1. `tests/test_pax_agendas_1.py` - tests with `@pax_ruling` for every `todo` point of the range (or `covered-by-flow`
   proposals naming an existing flow test).
2. `## Result` - table: point id | test | new/existing | notes; findings; `not-engine` proposals.

## Done when

- Every `todo` point of the range is cited by a body-checked test, proposed as `covered-by-flow` /
  `not-engine`, or listed as a finding with an `xfail(strict=True)` test.
- After the orchestrator's status-file edit, `tests/test_pax_ruling_coverage.py` is green.

## QA

```bash
uv run pytest -q tests/test_pax_agendas_1.py tests/test_pax_ruling_coverage.py
uv run ruff check tests/test_pax_agendas_1.py
uv run mypy tests/test_pax_agendas_1.py
```

## Out of scope

- `tests/pax_rulings_status.json` (the orchestrator edits it); other headings; frontend.

## Result

All 36 todo points of the range (`classified-document-leaks/1-7`, `colonial-redistribution/1,2,4`,
`committee-formation/1-6`, `compensated-disarmament/1-7`, `conventions-of-war/1`,
`covert-legislation/1-10`, `economic-equality/1,4`) are now cited by body-checked `@pax_ruling`
tests on the PAX content set in `tests/test_pax_agendas_1.py`. Two points carry findings (below)
with `xfail(strict=True)` tests. No `covered-by-flow` or `not-engine` proposals. No production
code was changed (the two findings live in off-limits files `agendas_pax.py` / the point text).

Changed files: `tests/test_pax_agendas_1.py` (all new tests + one `@pax_ruling` added to the
pre-existing `test_classified_document_leak_draws` for point classified/7's owner clause),
this ticket. `tests/pax_rulings_status.json` NOT edited (per ticket).

Point id -> test (all in `tests/test_pax_agendas_1.py`, new unless noted):

| Point | Test | Notes |
|---|---|---|
| classified-document-leaks/1 | test_classified_single_secret_only_outcome_speaker_decides_riders_play | single outcome, other vote rejected, rider pays, speaker tiebreak |
| classified-document-leaks/2 | test_classified_elected_becomes_public_and_owner_cannot_score_again | public, out of scored_secrets, secret_count 0 |
| classified-document-leaks/3 | (same test as /2) | owner's score_public raises "already scored" |
| classified-document-leaks/4 | test_classified_discarded_law_objective_stays_unscorable | remove_law -> stays revealed, not returned, unscorable |
| classified-document-leaks/5 | test_classified_elected_and_own_secret_share_the_combat_limit | PAX btv (3 ground in space) + dyp (5 ships) both offered, claim blocks the other |
| classified-document-leaks/6 | test_classified_firmament_token_scores_no_point_and_blocks_a_second | plot scorer recorded, 0 VP, draws 2 |
| classified-document-leaks/7 | test_classified_top_voter_who_cannot_score_draws_two + existing test_classified_document_leak_draws (decorator added) | non-owner cannot-score case + owner case |
| colonial-redistribution/1 | test_colonial_neutral_infantry_planet_cannot_be_elected | neutral-only planet not an outcome |
| colonial-redistribution/2 | test_colonial_dmz_planet_gets_no_infantry_and_keeps_controller | DMZ: no infantry, control stays, units still move home |
| colonial-redistribution/4 | test_colonial_fewest_vp_excludes_controller_and_infantry_is_optional | tied-fewest controller excluded; place offer optional. Edge = Finding F-1 (xfail) |
| committee-formation/1 | test_committee_pax_riders_resolve_before_the_election_matching_rider_pays | rider waits, matching pays 5 TG |
| committee-formation/2 | test_committee_pax_legal_text_after_the_discard_changes_the_election | confusing AND confounding after the discard |
| committee-formation/3 | test_committee_pax_deadly_plot_after_the_discard_voids_the_agenda | deadly after discard -> resolved None |
| committee-formation/4 | test_committee_pax_nekro_owner_may_resolve_without_voting | nekro blocked voter, offer + resolution work |
| committee-formation/5 | test_committee_pax_owner_discards_before_vote_and_counts_as_top_voter | discarded pre-vote, votes {}, deemed_top_voter owner |
| committee-formation/6 | test_committee_pax_elected_gives_notes_most_votes_first | one note -> 2-vote voter, not 1-vote |
| compensated-disarmament/1 | test_disarmament_pays_together_structures_stay_coexisting_units_pay_controller | single gain spy == [("p1",5)] |
| compensated-disarmament/2 | test_disarmament_planet_without_ground_forces_can_be_elected | empty planet outcome + resolves, 0 TG |
| compensated-disarmament/3 | (same test as /1) | pds/spacedock remain |
| compensated-disarmament/4 | test_disarmament_hel_titans_are_removed_but_pay_no_trade_goods | titans pds removed |
| compensated-disarmament/5 | (same test as /1) | coexisting p3 infantry pays controller |
| compensated-disarmament/6 | (same test as /4) | 2 Hel-Titans pay 0 (TG == infantry only) |
| compensated-disarmament/7 | test_disarmament_other_top_voter_is_read_before_the_units_leave | giver p3 (as elected); control later settles to p3 via its spacedock |
| conventions-of-war/1 | test_conventions_blocks_bombardment_only_not_tactical_bombardment_or_converter | BOMBARDMENT forbidden; TB exhausts + Converter lists the cultural planet |
| covert-legislation/1 | test_covert_hidden_card_that_would_be_replaced_discards_both | hidden miscount (no laws) -> both discarded, mutiny drawn |
| covert-legislation/2 | test_covert_reveal_effects_wait_for_the_announced_outcomes | hidden outcomes on table, committee reveal offer after |
| covert-legislation/3 | test_covert_veto_discards_both_cards | veto -> both discarded, mutiny |
| covert-legislation/4 | test_covert_legal_text_and_deadly_plot_must_precede_the_reveal | all three playable at COUNTED (history empty), none after confirm |
| covert-legislation/5 | test_covert_speaker_may_still_vote | speaker casts deciding vote, hidden law For |
| covert-legislation/6 | test_covert_hidden_emergency_session_is_played_and_next_card_hidden | placed, covert_card conscription, 3 agendas |
| covert-legislation/7 | test_covert_second_emergency_session_repeats_the_clause | both placed, 4 agendas |
| covert-legislation/8 | test_covert_hidden_emergency_by_executive_order_grants_nothing | executive: emergency discarded, redrawn hidden, 1 agenda |
| covert-legislation/9 | test_covert_veto_keeps_the_emergency_session_already_in_play | veto keeps placed Emergency effect |
| covert-legislation/10 | test_covert_bottom_draw_hides_from_the_bottom_too | executive bottom=True: covert+hidden+replacement from bottom, top untouched |
| economic-equality/1 | test_economic_equality_for_lets_mentak_pillage_each_neighbour (xfail strict) | Finding F-2 |
| economic-equality/4 | test_economic_equality_against_loses_one_per_three_rounding_down | gain 5 -> others lose 1 (floor, not ceiling) |

### Findings

- F-1 `C_agendas/colonial-redistribution/4` (xfail): `test_colonial_sole_fewest_controller_leaves_the_other_fewest`.
  When the controller alone has the fewest VP, `_redist_candidates` (`src/core/hooks/agendas_pax.py`,
  off-limits here) returns nobody, so no player is offered; the point says the player is "chosen
  from the players other than the controller" (fewest among the others). Director: fix the pool
  (exclude controller first) or amend the point's wording.
- F-2 `C_agendas/economic-equality/1` (xfail): `test_economic_equality_for_lets_mentak_pillage_each_neighbour`.
  The carried-over [A] point expects a Mentak Pillage window against each neighbour on For, but the
  PAX For returns all TG and grants none, so no neighbour gains TG and no Pillage offer fires
  (official-set proof: `tests/rulings_general/test_rulings_agendas.py::test_economic_equality_lets_mentak_pillage_each_neighbor`).
  Director: drop/amend the point or change the card/code (`agendas_pax.py`, off-limits here).
  `marked_ids()` counts the xfail test's citation either way; orchestrator may keep the todo
  entry until the director rules.

### Anti-vacuity

Test-only ticket: no production change exists to revert (and the touched hooks are off-limits to
this ticket), so the check was run by temporarily flipping the key expected value in two new
tests in the edited file, capturing the failures, restoring, and re-running green:

- `test_disarmament_pays_together_...`: `assert gains == [("p1", 4)]` (flipped from 5) ->
  FAILED (`tests/test_pax_agendas_1.py` assert gains line); restored to `[("p1", 5)]`.
- `test_covert_bottom_draw_hides_from_the_bottom_too`: `assert covert_card == "mutiny"`
  (flipped from "conscription") -> FAILED with `assert 'conscription' == 'mutiny'`;
  restored to `"conscription"`.
- Green rerun after restore: both pass (full-file run below). The two `xfail(strict=True)`
  findings likewise fail against current code by design. During development several first-draft
  tests also failed on real behaviour differences (PAX btv/dyp thresholds, TG-substitute spend,
  confounding holder, DMZ/optional-offer semantics) before being corrected - not weakened.

### QA

- `uv run pytest -q tests/test_pax_agendas_1.py tests/test_pax_ruling_coverage.py` ->
  **82 passed, 2 xfailed** (the 2 findings). The coverage guard is green with the current
  (un-edited) status file because every cited point is marked; after the orchestrator deletes
  the 36 todo entries it stays green (xfail tests still carry their `@pax_ruling` citations).
- `uv run ruff check tests/test_pax_agendas_1.py` -> no issues.
- `uv run mypy tests/test_pax_agendas_1.py` -> success, no issues.
- Skipped: none of the ticket QA. Full-suite run not required by the ticket.
- Other builders' dirty tree untouched; only the two files above modified by this ticket.
