---
id: T-0378
title: PAX rulings W3-OB-2: C_objectives erect-a-monument ... mechanize-the-military get tests (40 todo points)
status: done
owner: builder
scope: backend
created: 2026-12-12
---

## Goal

Every in-force PAX ruling point of `docs/rules_pax/C_objectives.md`, headings `erect-a-monument` ... `mechanize-the-military`, that is still `todo` is proven by a test that asserts the point (or by a flow scenario), so the PAX corpus has no untested rules left in this range. About 40 points.

## Context

- Source: `docs/audit/full_app_review_2026-12-11/wave3_pax_todo.md` (partition of the 1,057 `todo` points; slice W3-OB-2 in the table at `:155-189`;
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

1. `tests/test_pax_objectives_secret.py` - tests with `@pax_ruling` for every `todo` point of the range (or `covered-by-flow`
   proposals naming an existing flow test).
2. `## Result` - table: point id | test | new/existing | notes; findings; `not-engine` proposals.

## Done when

- Every `todo` point of the range is cited by a body-checked test, proposed as `covered-by-flow` /
  `not-engine`, or listed as a finding with an `xfail(strict=True)` test.
- After the orchestrator's status-file edit, `tests/test_pax_ruling_coverage.py` is green.

## QA

```bash
uv run pytest -q tests/test_pax_objectives_secret.py tests/test_pax_ruling_coverage.py
uv run ruff check tests/test_pax_objectives_secret.py
uv run mypy tests/test_pax_objectives_secret.py
```

## Out of scope

- `tests/pax_rulings_status.json` (the orchestrator edits it); other headings; frontend.

## Result

Recount (before work): exactly 40 `todo` points in `C_objectives/erect-a-monument` …
`mechanize-the-military`; none was already `@pax_ruling`-marked. All 40 are now proven by
new tests in `tests/test_pax_objectives_secret.py` (38 decorators; galvanize/lead carry two
ids each), written through the real core path on the PAX content set (`pax_registry`, and
`bound_pax` where a PAX-variant hook must be the bound one: Magmus, Dimensional Tear,
Affirmation). No production code was changed; no `xfail`, `not-engine`, or `covered-by-flow`
proposals were needed. `tests/pax_rulings_status.json` was NOT touched (per ticket) -- the
orchestrator deletes the 40 `todo` entries below at commit.

| point id | test | new/existing | notes |
|---|---|---|---|
| C_objectives/erect-a-monument/1 | test_erect_a_monument_spends_resources_in_status_tg_may_pay | new | PAX goal 10; ready-planet resources + TG pay; exhausted (action-phase spend) planets no longer count; scored through `score_public` in STATUS |
| C_objectives/establish-hegemony/1 | test_establish_hegemony_single_planet_with_attachments | new | Arcturus 4 inf + nanoforge/ds/pw/toe/ls/terraform = 13 ≥ 12 alone |
| C_objectives/establish-hegemony/2 | test_establish_hegemony_archons_gift_does_not_apply | new | Xxcha breakthrough unlocked: eh stays 0 on Abyz (3res/0inf) while spend progress (`sway_council`) flexes to 3 |
| C_objectives/establish-hegemony/3 | test_establish_hegemony_other_players_home_counts | new | 13 influence in p2's home counts; only own home excluded |
| C_objectives/expand-borders/1 | test_expand_borders_other_home_counts_fracture_and_own_home_do_not | new | exact count 6 (own-home + Fracture excluded, p2-home included), threshold 7 |
| C_objectives/expand-borders/2 | test_expand_borders_offboard_custodia_vigilia_counts | new | offboard Custodia Vigilia raises progress 1 → 2 |
| C_objectives/explore-deep-space/1 | test_explore_deep_space_one_unit_and_stellar_converter | new | 1 fighter in tile 38; counts only once BOTH planets are `destroyed_planets` |
| C_objectives/explore-deep-space/2 | test_explore_deep_space_fracture_system_does_not_count | new | frac1 no-planet system with a cruiser excluded (progress 2) |
| C_objectives/foster-cohesion/1 | test_foster_cohesion_guild_ships_make_no_neighbours | new | Hacan carrier far from p2: neighbours ∅, fc progress 0 |
| C_objectives/foster-cohesion/2 | test_foster_cohesion_alpha_beta_wormhole_neighbours | new | alpha tile 26 (units, then controlled planet lodor) neighbours Creuss (ghost) beta tile 25 presence |
| C_objectives/foster-cohesion/3 | test_foster_cohesion_eliminated_players_are_not_others | new | p3 eliminated → fc threshold 1 |
| C_objectives/foster-cohesion/4 | test_foster_cohesion_required_pair_must_not_be_neighbours | new | all in one system progress 1 < goal 2; split `_met("fc")` board meets goal |
| C_objectives/found-a-golden-age/1 | test_found_a_golden_age_spends_resources_in_status_tg_may_pay | new | PAX goal 20; planet 3res + 17 TG; exhausted planet drops progress to 17; scored for 2 VP |
| C_objectives/fuel-the-war-machine/1 | test_fuel_the_war_machine_pairwise_nonadjacent_systems | new | 101/102/103 docks progress 2 (adjacency), 2nd dock in 101 adds nothing, pairwise-spread triple ≥ 3 |
| C_objectives/galvanize-the-people/1 | test_galvanize_pax_eight_tokens_magmus_per_strategy_token | new | 8 tokens spent at scoring; action-phase-spent tokens are gone from pools (progress 5 after) |
| C_objectives/galvanize-the-people/2 | test_galvanize_pax_eight_tokens_magmus_per_strategy_token | new | threshold 8; 3 strategy tokens → exactly 3 Magmus offers, accepting gives 3 TG; 5 tactical give none |
| C_objectives/gather-a-mighty-fleet/1 | test_gather_a_mighty_fleet_other_home_counts_own_home_excluded | new | dreadnought in p2 home counts toward 5; own-home dreadnought excluded |
| C_objectives/hoard-raw-materials/1 | test_hoard_raw_materials_single_planet_with_attachments | new | Arcturus + attachments = 13 resources ≥ 12 alone |
| C_objectives/hoard-raw-materials/2 | test_hoard_raw_materials_archons_gift_does_not_apply | new | Centauri hrm stays 1 with Archon's Gift while `monument` spend flexes to 3 |
| C_objectives/hoard-raw-materials/3 | test_hoard_raw_materials_other_players_home_counts | new | 13 resources in p2's home count |
| C_objectives/hold-vast-reserves/1 | test_hold_vast_reserves_pax_spend_tg_pays_as_both | new | PAX 9/9/9 (threshold 27) met via planets + TG backfilling both parts; scored |
| C_objectives/intimidate-council/1 | test_intimidate_council_mecatol_ships_and_ground_do_not_count | new | Mecatol cruisers + adjacent infantry/pds = 0; adjacent cruiser = 1 |
| C_objectives/intimidate-council/2 | test_intimidate_council_fracture_system_does_not_count | new | custom grid puts frac1 geometrically adjacent to Mecatol; progress stays 1 (only 101) |
| C_objectives/lead-from-the-front/1 | test_lead_from_the_front_pax_four_tokens_magmus_per_strategy_token | new | tokens spent at scoring only (pool drop after action-phase spend); Magmus per strategy token |
| C_objectives/lead-from-the-front/2 | test_lead_from_the_front_pax_four_tokens_magmus_per_strategy_token | new | PAX threshold 4 vs official 3 (asserted on both registries) |
| C_objectives/learn-the-secrets-of-the-cosmos/1 | test_learn_secrets_around_one_system_or_apart_ground_ignored | new | apart board (`_met`) = 3; custom ring-around-one-centre board = 3; mech-only system drops it by 1 |
| C_objectives/learn-the-secrets-of-the-cosmos/2 | test_learn_secrets_ships_inside_an_anomaly_irrelevant | new | ship inside anomaly 101 = 0 until neighbouring anomaly 102 added → 1 |
| C_objectives/learn-the-secrets-of-the-cosmos/3 | test_learn_secrets_dimensional_tear_is_an_anomaly | new | cabal dock at 101 makes `anomalies_at` non-empty; adjacent ship system progress 1 (0 without cabal) |
| C_objectives/learn-the-secrets-of-the-cosmos/4 | test_learn_secrets_three_different_anomalies_matched | new | 3 ship systems vs ONE anomaly = 1; distinct anomalies = 3 |
| C_objectives/make-history/1 | test_make_history_any_unit_kind_and_shared_system | new | ship (p1) and ground force (p2) both count the same legendary system; a lone pds and a lone infantry each count |
| C_objectives/make-history/2 | test_make_history_legendary_plus_anomaly_counts_once | new | Mirage in supernova tile and Nano-Forge planet in supernova tile each give exactly 1 |
| C_objectives/make-history/3 | test_make_history_dimensional_tear_is_an_anomaly | new | cabal tear system counts 1 for make_history (0 without the cabal faction) |
| C_objectives/make-history/4 | test_make_history_mecatol_and_home_systems_excluded_three_needed | new | Mecatol 0; p1/p2/eliminated home anomaly systems excluded → progress 1, threshold 3 |
| C_objectives/make-history/5 | test_make_history_mecatol_counts_while_affirmation_is_for | new | `absol_affirmation: for` makes Mecatol count (1); against/absent 0; still 0 when Mecatol is p2's home |
| C_objectives/manipulate-galactic-law/1 | test_manipulate_galactic_law_spends_influence_in_status_tg_may_pay | new | PAX goal 20 influence: meer 4 + 16 TG; exhausted meer drops progress to 16; scored |
| C_objectives/master-the-laws-of-physics/1 | test_master_laws_planet_must_match_colour_and_be_controlled | new | 4 cyber + wellon (cyber) = 4; warfare planet (meer) or p2-owned wellon or only 3 techs = 3 |
| C_objectives/master-the-laws-of-physics/2 | test_master_laws_quantumcore_fills_either_colour_once | new | Quantumcore (CYBERNETIC+WARFARE) completes 4 cyber with wellon and 4 warfare with meer; 4 distinct technologies; biotic planet stays 3 |
| C_objectives/master-the-sciences/1 | test_master_the_sciences_readied_planets_vs_two_neighbours | new | 4 readied vs (1+1) combined neighbours = progress 2; exhausting own/neighbour planets moves it exactly (1 and 0) |
| C_objectives/master-the-sciences/2 | test_master_the_sciences_coexistence_counts_ocean_and_relic_do_not | new | coexisting meer counted for p1 (ready list exact, progress 3 vs 2 without); ocean cards + `thetriad` relic excluded |
| C_objectives/mechanize-the-military/1 | test_mechanize_the_military_planet_mechs_other_home_counts | new | planet-mechs in 3 systems incl. p2 home = 3; own-home mech and space-area mech excluded |

### Findings

None. No point failed against the current code, so no local fix and no `xfail(strict=True)`
was needed. (Two test-authoring traps found while probing, both resolved in the tests:
Magmus/Dimensional-Tear/Affirmation hooks need `bound_pax`, and `HexGrid.place_system`
needs explicit `anomalies=` on a custom grid.)

### Anti-vacuity

Tests-only change (no production hunk to revert), so sensitivity was proven by a temporary
mutation of the production predicate, applied with the edit tool and restored exactly
(`git status` clean for `src/core/objective_progress.py` afterwards):

- Mutated `_pax_non_home_value` (`position != v.my_home()` → `==`) in
  `src/core/objective_progress.py`, then ran the new tests
  `test_establish_hegemony_single_planet_with_attachments`,
  `test_establish_hegemony_other_players_home_counts`,
  `test_hoard_raw_materials_single_planet_with_attachments`,
  `test_hoard_raw_materials_other_players_home_counts`:
  **4 failed** (e.g. `assert 0 == 13` at `tests/test_pax_objectives_secret.py:1279`).
- Restored the line; same 4 tests: **4 passed**. Full file re-run green afterwards.

### QA

- `uv run pytest -q tests/test_pax_objectives_secret.py tests/test_pax_ruling_coverage.py`
  → **130 passed** (guard green even before the orchestrator's status-file edit, since the
  points are now marked).
- `uv run ruff check tests/test_pax_objectives_secret.py` → no issues.
- `uv run mypy tests/test_pax_objectives_secret.py` → no issues.
- Skipped: none of the ticket QA. Frontend/official-set suites untouched by scope.

Changed files: `tests/test_pax_objectives_secret.py` (imports + appended T-0378 section),
this ticket. The temporary anti-vacuity mutation in `src/core/objective_progress.py` was
restored byte-identical (verified via `git status`).
