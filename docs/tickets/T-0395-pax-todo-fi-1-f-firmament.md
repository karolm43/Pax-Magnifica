---
id: T-0395
title: PAX rulings W3-FI-1: F_firmament plot-cards ... o-neural-parasite get tests (40 todo points)
status: done
owner: builder
scope: backend
created: 2026-12-12
---

## Goal

Every in-force PAX ruling point of `docs/rules_pax/F_firmament.md`, headings `plot-cards` ... `o-neural-parasite` (incl. the Enervate points after T-0357), that is still `todo` is proven by a test that asserts the point (or by a flow scenario), so the PAX corpus has no untested rules left in this range. About 40 points.

## Context

- Source: `docs/audit/full_app_review_2026-12-11/wave3_pax_todo.md` (partition of the 1,057 `todo` points; slice W3-FI-1 in the table at `:155-189`;
  caveats `:191-204`); T-0342 report `docs/audit/full_app_review_2026-12-11/REPORT.md` "PAX todo mass".
- Guard and point ids: `tests/test_pax_ruling_coverage.py` (docstring: id = `<file>/<heading-slug>/<index>`,
  cite with `@pax_ruling("<id>")`, `covered-by-flow` needs a resolvable `test`). The `todo` list for this
  slice = entries of `tests/pax_rulings_status.json` whose id starts with `F_firmament/` and whose heading falls
  in the range above. Recount first: points may have moved since the report.
- Method per point: read the point in `docs/rules_pax/F_firmament.md` and the card text in `assets/data/**`;
  look for a test that already asserts EVERY clause (about 17 % are expected to exist under another name -
  body-check before citing, never cite a near miss); otherwise write the smallest test through the real core
  path on the PAX content set (`variants.PAX`). An official-set proof alone is not enough for a PAX point.
- No engine path to prove: propose `not-engine` with a reason in `## Result`.
- A test that fails because the code is wrong: fix the code only if the fix is local to that component's hook
  and the rule text is unambiguous (name the file in `## Result`); otherwise mark the test
  `xfail(strict=True, reason=...)` and list it under `### Findings` for the director. Never weaken an assertion.
- `tests/pax_rulings_status.json` is shared by 33 tickets: do NOT edit it. List every point you proved
  (id -> test) in `## Result`; the orchestrator deletes those `todo` entries at commit time, then runs the guard.
- Depends on: T-0357 (same test file).

## Steps

1. `tests/test_pax_gate_plots.py` - tests with `@pax_ruling` for every `todo` point of the range (or `covered-by-flow`
   proposals naming an existing flow test).
2. `## Result` - table: point id | test | new/existing | notes; findings; `not-engine` proposals.

## Done when

- Every `todo` point of the range is cited by a body-checked test, proposed as `covered-by-flow` /
  `not-engine`, or listed as a finding with an `xfail(strict=True)` test.
- After the orchestrator's status-file edit, `tests/test_pax_ruling_coverage.py` is green.

## QA

```bash
uv run pytest -q tests/test_pax_gate_plots.py tests/test_pax_ruling_coverage.py
uv run ruff check tests/test_pax_gate_plots.py
uv run mypy tests/test_pax_gate_plots.py
```

## Out of scope

- `tests/pax_rulings_status.json` (the orchestrator edits it); other headings; frontend.

## Result

Recount: 37 `todo` points in `plot-cards`..`o-neural-parasite` (assail/1-3, enervate/4 and
seethe/7 were already cited, left untouched). 33 are now cited by a body-checked `@pax_ruling`
test in `tests/test_pax_gate_plots.py` (all on the PAX content set `variants.PAX`); 4 are
proposed as `covered-by-flow` below. No production code was changed (no finding: every point
already held), so no `xfail` was needed and `tests/pax_rulings_status.json` was not touched.

Changed files: `tests/test_pax_gate_plots.py` (24 new test functions / 29 `@pax_ruling`
decorators added by this ticket - 24 new tests plus 5 existing tests annotated; the seam
cites 33 points because two decorators carry multiple ids - the Enervate test also gained
the secondary-queue assertion), this ticket.

| point id | test | new/existing |
|---|---|---|
| F_firmament/plot-cards/1 | tests/test_pax_gate_plots.py::test_plot_counts_as_faction_ability_for_relic_units | new |
| F_firmament/plot-cards/2 | tests/test_pax_gate_plots.py::test_plots_are_hidden_information_in_pax | new |
| F_firmament/plot-cards/3 | tests/test_pax_gate_plots.py::test_plot_tokens_several_never_own_never_twice | new |
| F_firmament/plot-cards/4 | tests/test_pax_gate_plots.py::test_elimination_returns_an_emptied_plot_in_pax | new |
| F_firmament/plot-cards/5 | tests/test_pax_gate_plots.py::test_enervate_resolves_one_borrowed_action_per_puppeted_player | existing, annotated |
| F_firmament/enervate/1 | tests/test_pax_gate_plots.py::test_enervate_free_secondary_needs_a_borrowed_primary_not_strategize | new |
| F_firmament/enervate/2 | tests/test_pax_gate_plots.py::test_enervate_resolves_one_borrowed_action_per_puppeted_player | existing, annotated |
| F_firmament/enervate/3 | tests/test_pax_gate_plots.py::test_enervate_resolves_one_borrowed_action_per_puppeted_player | existing, annotated (+queue assert) |
| F_firmament/siphon/1 | tests/test_pax_gate_plots.py::test_siphon_obsidian_chooses_which_relic_to_take | new |
| F_firmament/siphon/2 | covered-by-flow -> tests.test_pax_relic_immunity::test_siphon_cannot_take_a_relic_unit_card | existing proposal |
| F_firmament/extract/1 | tests/test_pax_gate_plots.py::test_extract_never_offers_a_unit_upgrade | existing, annotated |
| F_firmament/extract/2 | tests/test_pax_gate_plots.py::test_extract_owned_or_purged_technology_is_named_not_gained | new |
| F_firmament/extract/3 | tests/test_pax_gate_plots.py::test_extract_returns_the_technology_to_the_puppets_own_deck | new |
| F_firmament/seethe/1 | tests/test_pax_gate_plots.py::test_seethe_reveal_destroys_or_captures_by_version | existing, annotated |
| F_firmament/seethe/2 | tests/test_pax_gate_plots.py::test_seethe_reveal_captures_coexisting_units_never_its_own | new |
| F_firmament/seethe/3 | tests/test_pax_gate_plots.py::test_seethe_never_captures_a_relic_unit | new |
| F_firmament/seethe/4 | tests/test_pax_gate_plots.py::test_seethe_combat_capture_once_per_combat_as_defender | new |
| F_firmament/seethe/5 | tests/test_pax_gate_plots.py::test_seethe_status_return_is_optional | new |
| F_firmament/seethe/6 | tests/test_pax_gate_plots.py::test_seethe_status_places_ships_and_ground_forces | new |
| F_firmament/o-plots-within-plots/1 | tests/test_pax_gate_plots.py::test_plots_within_plots_scores_a_foreign_secret_in_pax | new |
| F_firmament/o-plots-within-plots/2 | tests/test_pax_gate_plots.py::test_plots_within_plots_scores_a_foreign_secret_in_pax | new |
| F_firmament/o-plots-within-plots/3 | tests/test_pax_gate_plots.py::test_classified_document_leaks_on_a_plot_scored_secret_pax | new |
| F_firmament/o-plots-within-plots/4 | tests/test_pax_gate_plots.py::test_plots_within_plots_needs_a_plot_card_in_hand | new |
| F_firmament/o-plots-within-plots/5 | tests/test_pax_gate_plots.py::test_plots_within_plots_scores_a_foreign_secret_in_pax | new |
| F_firmament/o-puppets-of-the-blade/1 | tests/test_pax_gate_plots.py::test_puppets_moves_home_units_to_the_hollow_planets | new |
| F_firmament/o-puppets-of-the-blade/2 | tests/test_pax_gate_plots.py::test_puppets_always_gains_sharsiss_hollow | new |
| F_firmament/o-puppets-of-the-blade/3 | tests/test_pax_gate_plots.py::test_puppets_flip_grants_no_become_a_martyr | new |
| F_firmament/x-nocturne/1 | tests/test_pax_gate_plots.py::test_nocturne_keeps_the_obsidian_unplayable_in_pax | new |
| F_firmament/x-the-blades-orchestra/1 | tests/test_pax_gate_plots.py::test_blades_orchestra_triggers_the_reveal_hook_of_the_plot_in_play | existing, annotated |
| F_firmament/x-marionettes/1 | tests/test_pax_gate_plots.py::test_marionettes_still_puppets_revealed_plots_in_pax | existing, annotated |
| F_firmament/x-marionettes/2 | tests/test_pax_gate_plots.py::test_only_a_revealed_plot_has_puppeted_players | new |
| F_firmament/o-black-ops/1 | tests/test_pax_gate_plots.py::test_black_ops_may_place_no_plot_but_still_resolves | new |
| F_firmament/o-black-ops/2 | tests/test_pax_gate_plots.py::test_black_ops_receiver_chooses_pools_short_reinforcements | new |
| F_firmament/x-malevolency/1 | covered-by-flow -> tests.factions.test_flows_pax_notes::test_pax_malevolency_status_reveal_returns_a_fleet_token | existing proposal |
| F_firmament/x-malevolency/2 | covered-by-flow -> tests.factions.test_flows_pax_notes::test_pax_malevolency_at_the_end_of_any_players_tactical_action | existing proposal |
| F_firmament/x-malevolency/3 | covered-by-flow -> tests.factions.test_flows_firmament::test_pax_malevolency_is_revealed_with_an_empty_fleet_pool | existing proposal |
| F_firmament/o-neural-parasite/1 | tests/test_pax_gate_plots.py::test_firmament_neural_parasite_unchanged_in_pax | new |

### covered-by-flow proposals for the orchestrator's status-file edit

Delete the 33 cited `todo` entries above; change these 4 to `covered-by-flow` with the named
`test` (each body-checked and run green in this session):

- `F_firmament/siphon/2` -> `tests.test_pax_relic_immunity::test_siphon_cannot_take_a_relic_unit_card`
  (both relic unit cards refused, the ordinary relic taken, both cards stay with the owner).
  Note: that ref is a core unit test, not a flow scenario - the guard accepts any resolvable
  test for `covered-by-flow`, so this is labelling only.
- `F_firmament/x-malevolency/1` -> `tests.factions.test_flows_pax_notes::test_pax_malevolency_status_reveal_returns_a_fleet_token`
  (status-end reveal removes 1 fleet token automatically and the card stays in hand).
- `F_firmament/x-malevolency/2` -> `tests.factions.test_flows_pax_notes::test_pax_malevolency_at_the_end_of_any_players_tactical_action`
  (a third player is active; the holder still plays it at the tactical-action end).
- `F_firmament/x-malevolency/3` -> `tests.factions.test_flows_firmament::test_pax_malevolency_is_revealed_with_an_empty_fleet_pool`
  (empty fleet pool: public reveal note, nothing removed).

### Findings

None. No point failed on a correct reading of the rule text; no local code fix was needed.

### Anti-vacuity

Test-only ticket (no production change to revert), proven by temporarily disabling two
production hooks with the edit tool, running the new tests, then restoring them exactly
(`git diff` on both production files is empty afterwards):

- `test_seethe_reveal_captures_coexisting_units_never_its_own` with the Seethe reveal loop's
  owner filter inverted in `firmament_pax.seethe_reveal_pax`: FAILED
  (`assert state.players["p1"].captured_tokens.get("infantry") == 5`); restored: passed.
- `test_enervate_free_secondary_needs_a_borrowed_primary_not_strategize` with
  `firmament.enervate_free` forced to `return False`: FAILED at
  `assert strategic_action.secondary_without_token(state, "p1", 4)`; restored: passed.

### QA

- `uv run pytest -q tests/test_pax_gate_plots.py tests/test_pax_ruling_coverage.py` - 55 passed.
- `uv run pytest -q` on the 4 covered-by-flow proposal tests - 4 passed.
- `uv run ruff check tests/test_pax_gate_plots.py` - no issues.
- `uv run mypy tests/test_pax_gate_plots.py` - success, no issues.
- Skipped: none of the ticket QA. The coverage guard is green now because the 37 `todo`
  entries still satisfy it; it stays green after the orchestrator deletes/replaces them.
- Open questions: none.

### Attempt 2

Reviewer CHANGES_REQUESTED addressed; status stays `review`, no commit.

- SHOULD_FIX: `test_puppets_always_gains_sharsiss_hollow` gained the positive assertion
  `assert done.players["p1"].faction == fm.OBSIDIAN, purged` before the hero-state assert
  (`HERO_O == LOCKED` also holds pre-flip, so a no-op flip previously passed).
  Anti-vacuity for this fix: with `puppets_of_the_blade` temporarily disabled (early
  `return` before `faction_flip.become`, edited and restored with the edit tool; `git diff`
  on `src/core/hooks/factions/firmament.py` is empty afterwards) the test FAILED at
  `tests/test_pax_gate_plots.py:1120: assert 'firmament' == 'obsidian'`; restored: passed.
- NIT: the "22 new tests" count above corrected to the real 24 new test functions /
  29 `@pax_ruling` decorators added by this ticket (30 in the file including the
  pre-existing Enervate/4 citation).
- NIT: noted on the siphon/2 proposal above (and here): its `covered-by-flow` ref is a
  core unit test (`tests.test_pax_relic_immunity`), not a flow scenario - the guard
  accepts any resolvable test, labelling only.

Attempt-2 QA: `uv run pytest -q tests/test_pax_gate_plots.py
tests/test_pax_ruling_coverage.py` - 55 passed; `uv run ruff check
tests/test_pax_gate_plots.py` - no issues; `uv run mypy
tests/test_pax_gate_plots.py` - success, no issues.
