---
id: T-0367
title: PAX rulings W3-AG-1: C_agendas agendas ... clandestine-operations get tests (34 todo points)
status: done
owner: builder
scope: backend
created: 2026-12-12
---

## Goal

Every in-force PAX ruling point of `docs/rules_pax/C_agendas.md`, headings `agendas` ... `clandestine-operations`, that is still `todo` is proven by a test that asserts the point (or by a flow scenario), so the PAX corpus has no untested rules left in this range. About 34 points.

## Context

- Source: `docs/audit/full_app_review_2026-12-11/wave3_pax_todo.md` (partition of the 1,057 `todo` points; slice W3-AG-1 in the table at `:155-189`;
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

1. `tests/test_pax_agendas_0.py` - tests with `@pax_ruling` for every `todo` point of the range (or `covered-by-flow`
   proposals naming an existing flow test).
2. `## Result` - table: point id | test | new/existing | notes; findings; `not-engine` proposals.

## Done when

- Every `todo` point of the range is cited by a body-checked test, proposed as `covered-by-flow` /
  `not-engine`, or listed as a finding with an `xfail(strict=True)` test.
- After the orchestrator's status-file edit, `tests/test_pax_ruling_coverage.py` is green.

## QA

```bash
uv run pytest -q tests/test_pax_agendas_0.py tests/test_pax_ruling_coverage.py
uv run ruff check tests/test_pax_agendas_0.py
uv run mypy tests/test_pax_agendas_0.py
```

## Out of scope

- `tests/pax_rulings_status.json` (the orchestrator edits it); other headings; frontend.

## Result

Recount at start: exactly the 34 `todo` points of `C_agendas/agendas` ... `C_agendas/clandestine-operations`
(`anti-intellectual-revolution/4` was already `covered-by-flow`). All 34 are now cited by a body-checked
`@pax_ruling` test on the PAX content set in `tests/test_pax_agendas_0.py` (no `covered-by-flow` or
`not-engine` proposals, no xfails). `tests/pax_rulings_status.json` was NOT edited (per instructions);
delete the 34 `todo` entries below at commit (points also cited by a second test are listed once).

T-0354 note: its in-flight edits to `docs/rules_pax/C_agendas.md` touch minister-of-policy /
research-grant-reallocation / search-warrant (checked via `git diff` at start) - all outside this
ticket's range, so no point here is pending a user ruling.

| point id | test (`tests/test_pax_agendas_0.py::`) | new/existing | notes |
|---|---|---|---|
| C_agendas/agendas/1 | test_revolution_for_abstainer_returns_the_highest_prerequisite_technology_they_choose | new | abstainer: in `abstained`, in no `votes`, not in `voters_for`, totals exclude them, yet their tech is returned |
| C_agendas/agendas/2 | test_agendas_player_who_cannot_vote_is_not_counted_as_abstaining | new | no-planet player and blocked player: skipped / `max_votes` 0, absent from `counted_voters` |
| C_agendas/agendas/3 | test_agendas_vote_effect_counts_only_when_used | new | Absol Political Secret: used -> voter counted; abstained instead -> effect spent, counted as unable |
| C_agendas/agendas/4 | test_agendas_tie_for_an_effect_is_chosen_by_the_speaker | new | tie question offered to speaker p2; speaker's pick is what `other_top_voter_for` reads |
| C_agendas/agendas/5 | test_outcome_nobody_voted_for_is_the_speaker | existing (decorator added) | all-Against: speaker is deemed top "For" voter |
| C_agendas/agendas/6 | test_all_abstain_speaker_is_the_top_voter | existing (decorator added) | `deemed_top_voter == {"against": speaker}`, speaker gains as top voter |
| C_agendas/agendas/7 | test_agendas_exhausting_a_strategy_card_returns_its_trade_goods_first | new | Clandestine Against exhausts Politics: TG counter back to 0 and card exhausted |
| C_agendas/agendas/8 | test_agendas_victory_points_resolve_in_speaker_order | new | Mutiny For: first VP payment in speaker order reaches the threshold and wins (not vote order) |
| C_agendas/anti-intellectual-revolution/1 | test_revolution_for_doubles_printed_prerequisites | new | 1 WARFARE prereq requires 2 owned WARFARE techs; printed prerequisites unchanged |
| C_agendas/anti-intellectual-revolution/2 | test_revolution_for_abstainer_returns_the_highest_prerequisite_technology_they_choose | new | returns a highest-prerequisite tech, chooses `dxa` among tied `gd`/`dxa`; Against voter untouched |
| C_agendas/anti-intellectual-revolution/3 | test_revolution_against_destroys_units_worth_six_or_all_below_it | new | 6-worth player loses >= 6, below-6 abstainer loses all, For voter's dreadnought untouched |
| C_agendas/archived-secret/1 | test_archived_secret_three_scored_draw_returns_the_excess_to_the_deck | new (+ hook fix, see Findings) | 3 scored: both drawn cards shuffled back into the deck, scored intact |
| C_agendas/archived-secret/2 | test_archived_secret_drive_the_debate_drawn_this_way_cannot_be_scored | new | Drive the Debate ends in hand unscored, VP unchanged |
| C_agendas/archived-secret/3 | test_archived_secret (existing, decorator added) + test_archived_secret_no_other_voter_means_no_note (new) | existing + new | other top voter (excluding elected) gets the note; nobody-else-voted case gives no note |
| C_agendas/armed-forces-standardization/1 | test_standardization_mahact_chooses_foreign_fleet_tokens_to_return | new | Mahact elected: returns p2's token (back to p2 reinforcements), keeps p3's, gains own replacement |
| C_agendas/armed-forces-standardization/2 | test_standardization_note_clause_runs_after_the_tokens_are_set | new | pools set to 3/3/2 and the other top voter's note is handed over in the same resolution |
| C_agendas/arms-reduction/1 | test_arms_reduction_for_only_dreadnoughts_and_cruisers_excess_is_removed | new | destroyers untouched; fighters survive the card, capacity control removes the excess with cause REMOVED |
| C_agendas/arms-reduction/2 | test_arms_reduction_for_pays_trade_goods_for_ships_actually_destroyed | new | 2 TG/dreadnought, 1 TG/cruiser, ceil-half cruisers; per-player cruiser-choice form checked (min=max=kill) |
| C_agendas/arms-reduction/3 | test_arms_reduction_top_for_voter_gains_a_strategy_token_if_reinforcements_allow | new | strategy pool +1 and reinf -1; empty reinf pool gains nothing |
| C_agendas/arms-reduction/4 | test_arms_reduction_against_research_offers_only_legal_unit_upgrades | new | offered set contains the legal cv2 and excludes every upgrade `plan_with_skips` rejects |
| C_agendas/arms-reduction/5 | test_arms_reduction_placement_needs_an_exclusive_system_with_a_ship_and_reinforcements | new | positive control + no-ship / mixed-system / exhausted-reinforcements variants all give no place offer |
| C_agendas/arms-reduction/6 | test_arms_reduction_places_ships_when_the_research_is_skipped + test_arms_reduction_places_ships_when_no_unit_upgrade_can_be_researched | new (x2) | research skipped -> 2 cruisers placed; no upgrade researchable -> dreadnought placed, no research offer |
| C_agendas/articles-of-war/1 | test_articles_of_war_mechs_lose_printed_abilities_but_keep_stats_and_sustain | new | space cannon / bombardment / production / planetary shield stripped via `effective_unit`; sustain, cost, combat hits/dice unchanged; restored without the law |
| C_agendas/articles-of-war/2 | test_articles_of_war_token_spend_ignores_the_law_for_every_player | new | holder spends 1 token in a tactical action: `unit_abilities_lost` false for holder AND non-holder |
| C_agendas/articles-of-war/3 | test_articles_of_war_against_top_voter_places_one_offer_per_mech | new | offer count == mech reinforcements; each accepted offer places 1 mech; For voter's mech became infantry |
| C_agendas/checks-and-balances/1 | test_checks_for_gives_the_chosen_card_in_picker_order | new | normal picker order enforced (out-of-turn rejected); chosen card must go to a non-full player; keeps only when `card_recipients` is empty |
| C_agendas/checks-and-balances/2 | test_checks_for_gives_the_chosen_card_in_picker_order | new | p2 received card 1 from p1, is next picker anyway, and gives its own chosen card to p3 |
| C_agendas/checks-and-balances/3 | test_checks_public_disgrace_after_the_recipient_is_announced | new | Public Disgrace undoes the announced-recipient pick; same initiative rejected, a different card then dealt to the recipient |
| C_agendas/checks-and-balances/4 | test_checks_against_clears_objective_tokens_and_returns_scored_secrets_keeping_vp | new | public tokens cleared (custodians record stays), scored secrets back in deck, VP unchanged, both re-scorable |
| C_agendas/checks-and-balances/5 | test_checks_token_holder_keeps_the_chosen_card_only_without_a_strategy_card | new | spendable only with no strategy card; spending then picking keeps the card and consumes the token |
| C_agendas/clandestine-operations/1 | test_clandestine_speaker_split_and_left_neighbour_token_removals | new | removal form offers only pools the left player actually has, across all three pools |
| C_agendas/clandestine-operations/2 | test_clandestine_speaker_split_and_left_neighbour_token_removals | new | `ctx["left"]` is the next clockwise seat for each remover in turn; remover chooses the pool |
| C_agendas/clandestine-operations/3 | test_clandestine_speaker_split_and_left_neighbour_token_removals | new | token form lists distributions summing to 2; chosen 2-tactical split is what lands |
| C_agendas/clandestine-operations/4 | test_clandestine_speaker_split_and_left_neighbour_token_removals | new | speaker is already the top voter with every pool still untouched before any removal answer |

### Findings

- **Bug fixed (local, `src/core/hooks/agendas_pax.py`): PAX Archived Secret never returned excess
  secret objectives.** The official return-excess hook (`agendas_directives`, variant None) is
  variant-gated off in a PAX game because `absol_secret` replaces `secret`, and no PAX
  re-registration existed (Search Warrant has one in `agendas_pax_3.py`). Re-registered the same
  official step for the Absol `secret` (`effect_source(_SECRET, "return")`, variant=PAX), mirroring
  the Warrant registration; also introduced the `_SECRET` module constant (declare_top_voter now
  uses it too). Before the fix the new test failed with the drawn cards stuck in hand (see
  Anti-vacuity).
- **Orchestrator action at commit:** `tests/test_pax_literal_guard.py` line 735 must change
  `"secret": ("registration", 1)` to `("registration", 6)` for the `agendas_pax.py` `<module>`
  scope (the new registration's `secret` reads). The guard also currently fails on an unrelated
  concurrent T-0355 change (`agendas_pax_2.py:policy_deal 'minister_policy' expected x2, found x1`) -
  not this ticket's file, not touched.
- No `not-engine` proposals, no `covered-by-flow` proposals, no `xfail` findings. Body-checked
  against existing tests in `test_pax_agendas_3.py` / `_1.py` / `test_agenda_tally.py` where noted
  in review (several points were already proven there in other setups, but the ticket scope is
  `test_pax_agendas_0.py`, so PAX proofs were written/duplicated here rather than citing foreign files).

### Anti-vacuity

Only one production behaviour changed: the Archived Secret return registration in
`src/core/hooks/agendas_pax.py`. Procedure: commented out exactly that registration block
(edit tool only), ran the new test, restored it verbatim, ran green again.

- Disabled (failing): `test_archived_secret_three_scored_draw_returns_the_excess_to_the_deck` -
  `assert state.players["p1"].private.secret_objectives == []` ->
  `AssertionError: assert ['form_a_bond...e_an_example'] == []` (also the pre-fix behaviour).
- Restored (green): same test passes (`1 passed`), and the full file passes.

All other new tests pin pre-existing behaviour (no production change to revert), so there is no
production hunk to disable for them; they were written against the live hooks and fail if the
asserted clause is broken (verified during development for the capacity-cause, cruiser-choice and
Mahact-token scenarios, where first drafts asserting wrong expectations failed before correction).

### QA

- `uv run pytest -q tests/test_pax_agendas_0.py tests/test_pax_ruling_coverage.py` -> **70 passed**.
- `uv run ruff check tests/test_pax_agendas_0.py` -> **All checks passed** (also clean on `src/core/hooks/agendas_pax.py`).
- `uv run mypy tests/test_pax_agendas_0.py` -> **Success: no issues** (also clean on `src/core/hooks/agendas_pax.py`).
- Neighbour check: `uv run pytest -q tests/test_pax_agendas_3.py -k "warrant or secret"` -> 5 passed.
- Skipped/known-red: `uv run pytest -q tests/test_pax_literal_guard.py` -> 1 failed,
  `test_every_occurrence_is_classified_with_its_count`: this ticket's `secret` x1->x6 count
  (orchestrator action above) plus the unrelated concurrent T-0355 `minister_policy` count.
  Frontend QA skipped (backend-only ticket).

Changed files: `tests/test_pax_agendas_0.py`, `src/core/hooks/agendas_pax.py`, this ticket.
No commit made.

### Attempt 2

Reviewer CHANGES_REQUESTED fixes (status stays `review`):

- **Literal guard ledger (`tests/test_pax_literal_guard.py`, two entries only):**
  `agendas_pax.py` `<module>` `"secret": ("registration", 1)` -> `6` (this ticket's `_SECRET`
  reads, attempt 1), and `agendas_pax_2.py:policy_deal` `"minister_policy": ("registration", 2)`
  -> `1`. The minister_policy count change itself is T-0355's, already committed (feefe309,
  orchestrator verified); this attempt only bumps the expected count to match it.
- **Third literal-guard red left untouched:** `relics_pax_b.py:reconstruction_matrix
  'nanoforge' expected x2, found x1` is another builder's in-progress change - not edited
  here, and it is now the ONLY literal-guard failure (see QA).
- **NIT agendas/4:** the tie answer is now `p2` (the non-first leader of the `["p3", "p2"]`
  tie) instead of `p3`; the assertion reads `other_top_voter_for(...) == "p2"`, so the
  speaker's actual pick — not the default first leader — is proven to be what is read.
- **NIT agendas/7:** softened to final-state only (chosen over observing the order): the
  TG-return and the exhaust are one atomic central call
  (`exhaust.exhaust_strategy_card_by_initiative`, no decision point between the halves), so
  no intermediate state is observable from outside. Docstring now says final-state only, and
  the test additionally asserts the holder's own trade goods stay 0 (TG returned to the
  supply, not to the holder).
- **NIT archived-secret/1:** removed the dead `private.promissory_notes = ["grn_an"]` setup
  line (never asserted in that test).
- **NIT clandestine-operations/1:** strengthened (not softened): p2's strategic pool is
  zeroed before the removals, and each removal form's offered pools are asserted to be
  exactly the pools the left player actually has (`pool_count > 0`) — so the empty strategic
  pool is proven excluded; final expected pools updated to p2 `(1, 0, 0)`.

Attempt-2 anti-vacuity (in-process mutations, no repo file edited; tests only changed):
`agenda_tally.other_top_voter_for` forced to return the first leader `p3` ->
`test_agendas_tie_for_an_effect_is_chosen_by_the_speaker` FAILED; restored -> PASSED.
`command_tokens.pool_count` forced to always return 1 ->
`test_clandestine_speaker_split_and_left_neighbour_token_removals` FAILED; restored -> PASSED.

Attempt-2 QA:

- `uv run pytest -q tests/test_pax_agendas_0.py tests/test_pax_ruling_coverage.py tests/test_pax_literal_guard.py`
  -> 81 passed, 1 failed. The only failure is the expected remaining nanoforge red:
  `test_every_occurrence_is_classified_with_its_count` reports solely
  `src/core/hooks/relics_pax_b.py:reconstruction_matrix 'nanoforge' expected x2, found x1`
  (left untouched per instructions). Baseline before this attempt had exactly the three reds
  (secret x1->x6, minister_policy x2->x1, nanoforge); the first two are fixed above.
  (One transient combined run also showed ruling-coverage failures from parallel in-flight
  edits in the shared tree; the re-run above is green there.)
- `uv run ruff check tests/test_pax_agendas_0.py tests/test_pax_literal_guard.py` -> no issues.
- `uv run mypy tests/test_pax_agendas_0.py tests/test_pax_literal_guard.py` -> no issues.

Attempt-2 changed files: `tests/test_pax_agendas_0.py`, `tests/test_pax_literal_guard.py`
(two ledger lines), this ticket. No commit made.
