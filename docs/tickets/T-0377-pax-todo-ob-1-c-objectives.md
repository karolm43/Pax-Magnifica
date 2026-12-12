---
id: T-0377
title: PAX rulings W3-OB-1: C_objectives objectives ... engineer-a-marvel get tests (40 todo points)
status: done
owner: builder
scope: backend
created: 2026-12-12
---

## Goal

Every in-force PAX ruling point of `docs/rules_pax/C_objectives.md`, headings `objectives` ... `engineer-a-marvel`, that is still `todo` is proven by a test that asserts the point (or by a flow scenario), so the PAX corpus has no untested rules left in this range. About 40 points.

## Context

- Source: `docs/audit/full_app_review_2026-12-11/wave3_pax_todo.md` (partition of the 1,057 `todo` points; slice W3-OB-1 in the table at `:155-189`;
  caveats `:191-204`); T-0342 report `docs/audit/full_app_review_2026-12-11/REPORT.md` "PAX todo mass".
- Guard and point ids: `tests/test_pax_ruling_coverage.py` (docstring: id = `<file>/<heading-slug>/<index>`,
  cite with `@pax_ruling("<id>")`, `covered-by-flow` needs a resolvable `test`). The `todo` list for this
  slice = entries of `tests/pax_rulings_status.json` whose id starts with `C_objectives/` and whose heading falls
  in the range above. Recount first: points may have moved since the report.
- Method per point: read the point in `docs/rules_pax/C_objectives.md` and the card text in `assets/data/**`;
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

1. `tests/test_pax_objectives_public.py` - tests with `@pax_ruling` for every `todo` point of the range (or `covered-by-flow`
   proposals naming an existing flow test).
2. `## Result` - table: point id | test | new/existing | notes; findings; `not-engine` proposals.

## Done when

- Every `todo` point of the range is cited by a body-checked test, proposed as `covered-by-flow` /
  `not-engine`, or listed as a finding with an `xfail(strict=True)` test.
- After the orchestrator's status-file edit, `tests/test_pax_ruling_coverage.py` is green.

## QA

```bash
uv run pytest -q tests/test_pax_objectives_public.py tests/test_pax_ruling_coverage.py
uv run ruff check tests/test_pax_objectives_public.py
uv run mypy tests/test_pax_objectives_public.py
```

## Out of scope

- `tests/pax_rulings_status.json` (the orchestrator edits it); other headings; frontend.

## Result

Recount: exactly 40 `todo` points in the range `C_objectives/objectives/1` ..
`C_objectives/engineer-a-marvel/1` (unchanged since the report). All 40 are now cited by a new
body-checked `@pax_ruling` test in `tests/test_pax_objectives_public.py` (appended section
"T-0377"). No production code changed, no `xfail`, no `not-engine` / `covered-by-flow` proposals,
no findings. `tests/pax_rulings_status.json` was NOT edited (per ticket); the orchestrator deletes
the 40 `todo` entries below at commit time - the coverage guard is then satisfied by the citations
alone (verified: `marked_ids()` resolves all 40, recount script printed `missing marks []`).

Changed files:

- `tests/test_pax_objectives_public.py` - imports + the T-0377 test section only (no existing test
  touched; secret-objective scenarios reuse `tests/test_pax_objectives_secret.py` helpers by import).
- `docs/tickets/T-0377-pax-todo-ob-1-c-objectives.md` - this Result.

Point id -> test (all new; module `tests/test_pax_objectives_public.py`):

| Point ids | Test |
|---|---|
| `objectives/1` | `test_replaced_objective_scores_by_pax_text_only` |
| `objectives/2`, `command-an-armada/1` | `test_non_home_means_every_home_your_home_means_only_yours` |
| `objectives/3` | `test_fracture_is_ordinary_except_where_the_card_excludes_it` |
| `objectives/4` | `test_space_dock_ii_treated_home_planet_is_still_outside_home` |
| `objectives/5` | `test_tyrants_lament_is_a_ship_but_never_a_flagship` |
| `adapt-new-strategies/1` | `test_ans_counts_a_valefar_copy_while_it_copies` |
| `adapt-new-strategies/2` | `test_ans_specialty_must_match_a_faction_technology_colour` |
| `adapt-new-strategies/3` | `test_ans_unit_upgrade_technologies_never_match_a_specialty` |
| `amass-wealth/1` | `test_amass_wealth_is_spent_in_the_status_phase_with_trade_goods` |
| `become-a-legend/1` | `test_become_legend_one_unit_of_any_kind_is_enough` |
| `become-a-legend/2` | `test_become_legend_two_players_may_count_the_same_system` |
| `become-a-legend/3` | `test_become_legend_legendary_and_anomaly_count_the_system_once` |
| `become-a-legend/4`, `brave-the-void/1` | `test_a_dimensional_tear_system_is_an_anomaly` |
| `become-a-legend/5` | `test_become_legend_excludes_mecatol_and_every_home` |
| `become-a-legend/6` | `test_become_legend_counts_mecatol_while_affirmation_is_for` |
| `become-the-gatekeeper/1` | `test_btgk_only_ships_count` |
| `become-the-gatekeeper/2` | `test_btgk_quantum_entanglement_does_not_replace_the_second_ship` |
| `become-the-gatekeeper/3` | `test_btgk_alpha_and_beta_must_be_different_systems` |
| `brave-the-void/2` | `test_btv_needs_a_won_space_combat_and_three_ground_forces` |
| `brave-the-void/3` | `test_btv_a_neutral_force_is_not_a_player` |
| `centralize-galactic-trade/1` | `test_centralize_trade_spends_trade_goods_in_the_status_phase` |
| `control-the-borderlands/1` | `test_control_borderlands_one_unit_of_any_kind_and_shared_systems` |
| `control-the-borderlands/2` | `test_control_borderlands_homes_gate_and_nexus_on_the_edge` |
| `control-the-borderlands/3` | `test_control_borderlands_hyperlane_edges_and_designated_ring_three` |
| `control-the-borderlands/4` | `test_control_borderlands_ruling_excludes_fracture_systems` |
| `demonstrate-your-power/1` | `test_dyp_counts_units_that_are_ships_only_for_this_combat` |
| `demonstrate-your-power/2` | `test_dyp_needs_the_win_against_a_player_and_five_non_fighters` |
| `demonstrate-your-power/3` | `test_dyp_one_objective_per_combat_closes_the_other` |
| `develop-weaponry/1` | `test_develop_needs_two_neighbours_beaten_strictly` |
| `develop-weaponry/2` | `test_develop_counts_non_fighters_on_the_whole_board_including_home` |
| `dictate-policy/1` | `test_dictate_policy_is_offered_before_the_riders` |
| `dictate-policy/2` | `test_dictate_policy_needs_a_for_outcome_of_the_third_law` |
| `dictate-policy/3` | `test_dictate_policy_has_no_agenda_start_offer` |
| `diversify-research/1` | `test_diversify_specialty_planet_is_a_fourth_distinct_planet` |
| `diversify-research/2` | `test_diversify_planets_must_be_controlled_and_readied` |
| `diversify-research/3` | `test_diversify_a_planet_keeps_its_traits_from_attachments` |
| `diversify-research/4` | `test_diversify_payment_exhausts_exactly_the_four_chosen_planets` |
| `engineer-a-marvel/1` | `test_engineer_marvel_adjacent_to_mecatol_or_another_home` |

Notes on body-checks that needed care: ANS/1-2 drive the real `technology.assimilate` /
`release_assimilated` path; Dictate/1 spies `agenda_riders.withhold` (the rider stage entry in
`agenda_phase._resolve`) and asserts the `dp` claim already exists there; Gatekeeper/2 asserts
Creuss `extra_adjacent_for_player` linkage yet progress stays 1; Borderlands/2 places the Nexus /
Creuss home on the grid with `OFF_BOARD_HEX` (the app-grid path) and keeps the Creuss Gate distinct
from the true home (tile 51, faction `ghost`).

### Findings

None. No point needed an xfail, a `not-engine` proposal, or a production fix; every clause was
provable through the real PAX evaluator / event / payment paths.

### Anti-vacuity

No production change in this ticket (tests only), so the sabotage was applied temporarily to the
one production predicate the new Become-a-Legend tests pin, by edit tool only, then restored
(`git diff -- src/core/objective_progress.py` empty afterwards):

- Sabotage: `_pax_legendary_or_anomaly.counts` in `src/core/objective_progress.py` returned
  `True` for every system. Run:
  `uv run pytest -q tests/test_pax_objectives_public.py::test_replaced_objective_scores_by_pax_text_only tests/test_pax_objectives_public.py::test_become_legend_excludes_mecatol_and_every_home tests/test_pax_objectives_public.py::test_become_legend_one_unit_of_any_kind_is_enough`
  -> `2 failed, 1 passed`; failing assertions:
  `assert _progress(state, pax_registry, "become_legend") == 3` (`assert 4 == 3`, test line 880) and
  `assert _progress(state, pax_registry, "become_legend") == 1` (`assert 2 == 1`, test line 1121).
- Sabotage reverted by the same edit tool; the same 3 tests then green (`3 passed`), and the full
  file green (below). Counterfactual pairs inside the tests themselves (assimilate/release,
  Terraform on/off, Eidolon active-system on/off, designated-edge on/off) show the same sensitivity
  per clause.

### QA (run in this session)

- `uv run pytest -q tests/test_pax_objectives_public.py tests/test_pax_ruling_coverage.py`
  -> `119 passed` (113 in the objectives file + 6 guard tests).
- `uv run ruff check tests/test_pax_objectives_public.py` -> `All checks passed!`
- `uv run mypy tests/test_pax_objectives_public.py` -> `Success: no issues found`.
- Skipped: full suite (out of ticket QA scope; change is test-only in one file, and the coverage
  guard ran green). The guard will stay green after the orchestrator deletes the 40 `todo` entries
  because all 40 points are now cited by tests above (verified via `marked_ids()`).
