---
id: T-0379
title: PAX rulings W3-OB-3: C_objectives negotiate-trade-routes ... unveil-flagship get tests (25 todo points)
status: done
owner: builder
scope: backend
created: 2026-12-12
---

## Goal

Every in-force PAX ruling point of `docs/rules_pax/C_objectives.md`, headings `negotiate-trade-routes` ... `unveil-flagship`, that is still `todo` is proven by a test that asserts the point (or by a flow scenario), so the PAX corpus has no untested rules left in this range. About 25 points.

## Context

- Source: `docs/audit/full_app_review_2026-12-11/wave3_pax_todo.md` (partition of the 1,057 `todo` points; slice W3-OB-3 in the table at `:155-189`;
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

1. `tests/test_pax_gate_objectives.py` - tests with `@pax_ruling` for every `todo` point of the range (or `covered-by-flow`
   proposals naming an existing flow test).
2. `## Result` - table: point id | test | new/existing | notes; findings; `not-engine` proposals.

## Done when

- Every `todo` point of the range is cited by a body-checked test, proposed as `covered-by-flow` /
  `not-engine`, or listed as a finding with an `xfail(strict=True)` test.
- After the orchestrator's status-file edit, `tests/test_pax_ruling_coverage.py` is green.

## QA

```bash
uv run pytest -q tests/test_pax_gate_objectives.py tests/test_pax_ruling_coverage.py
uv run ruff check tests/test_pax_gate_objectives.py
uv run mypy tests/test_pax_gate_objectives.py
```

## Out of scope

- `tests/pax_rulings_status.json` (the orchestrator edits it); other headings; frontend.

## Result

Scope recount: exactly 25 `todo` points in `C_objectives/negotiate-trade-routes` …
`unveil-flagship`, all now cited by a new body-checked `@pax_ruling` test on the PAX content set
(`variants.PAX`, fixture `pax`) in `tests/test_pax_gate_objectives.py`. No production code was
changed (the PAX evaluators / event offers already implement every clause; three first-run
failures were wrong expectations in my own boards, corrected in the test file). No point needed
`covered-by-flow`, `not-engine` or `xfail` - no findings.

| Point id | Test | New/existing | Notes |
|---|---|---|---|
| `C_objectives/negotiate-trade-routes/1` | `test_negotiate_trade_routes_pax_seven_tg_spent_in_status_phase` | new | 6 TG short; 7 TG paid through `status_phase.score_objective` (status step), threshold 7 |
| `C_objectives/patrol-vast-territories/1` | `test_patrol_vast_territories_one_unit_and_destroyed_planet_system` | new | fighter/infantry/spacedock each qualify; system 38 counts only after abyz+fria destroyed (Stellar Converter) |
| `C_objectives/patrol-vast-territories/2` | `test_patrol_vast_territories_fracture_system_does_not_count` | new | 2 plain + 1 frac1 → progress 2 |
| `C_objectives/populate-the-outer-rim/1` | `test_populate_the_outer_rim_edge_homes_and_creuss_gate` | new | p2 home counts, Creuss Gate (17) not a home, Nexus (82b) + Creuss home (51) both `is_edge`; Creuss home counts for a non-Creuss scorer; 1 fighter/infantry enough |
| `C_objectives/populate-the-outer-rim/2` | `test_populate_the_outer_rim_hyperlane_side_and_designated_ring_three` | new | centre ringed by hyperlane tiles (83a) is not edge; with `board_edge_ring=3` Ring 1 drops out, Ring 3 (301) + home (401) remain edge |
| `C_objectives/populate-the-outer-rim/3` | `test_populate_the_outer_rim_neutral_and_other_units_block_the_system` | new | neutral ship and p2 ship each block their system → progress 2 of 4 |
| `C_objectives/populate-the-outer-rim/4` | `test_populate_the_outer_rim_fracture_system_does_not_count` | new | 2 edge + 1 frac1 → progress 2, threshold 3 not met |
| `C_objectives/raise-a-fleet/1` | `test_raise_a_fleet_third_system_is_different_and_may_be_another_home` | new | 5+ in p2's home as distinct third → 3; 5+ doubling as one of the two → 2; 5+ in own home → 2 |
| `C_objectives/raise-a-fleet/2` | `test_raise_a_fleet_two_systems_must_be_outside_every_home` | new | 2+ in p1 home + p2 home → progress 1; 2+ in an eliminated player's home likewise excluded (progress 2, not ready) |
| `C_objectives/reclaim-ancient-monuments/1` | `test_reclaim_ancient_monuments_attachment_count_does_not_matter` | new | 3 attachments on one planet = 1 progress; 4 planets with ≥1 each meet PAX threshold 4, planet with none does not count |
| `C_objectives/revolutionize-warfare/1` | `test_revolutionize_warfare_needs_two_neighbours_beaten_strictly` | new | 2 neighbours with 1 each → met (threshold 2); tied neighbour (2 vs 2) not beaten → 1; single neighbour ties → 0 |
| `C_objectives/seize-an-icon/1` | `test_seize_an_icon_legendary_planets_outside_own_home` | new | legendary in own home excluded, in p2's home counts → 2 |
| `C_objectives/seize-an-icon/2` | `test_seize_an_icon_offboard_custodia_vigilia_counts` | new | `offboard_planets` Custodia Vigilia + 1 board legendary → 2 |
| `C_objectives/seize-an-icon/3` | `test_seize_an_icon_nano_forge_makes_a_planet_legendary` | new | wellon plain = 0, with `nanoforge` attachment = 1, + faunus → 2 |
| `C_objectives/spark-a-rebellion/1` | `test_spark_a_rebellion_the_leader_cannot_score_it` | new | winner outright most VP (5 vs 3) → no offer at combat end (PAX bound) |
| `C_objectives/spark-a-rebellion/2` | `test_spark_a_rebellion_opponent_must_hold_strictly_more_vp` | new | tie 5-5 → no offer; loser 6 vs winner 5 → offer; loser behind → no offer |
| `C_objectives/spark-a-rebellion/3` | `test_spark_a_rebellion_a_neutral_force_is_not_a_player` | new | defender = `NEUTRAL_PLAYER_ID` → no offer even with a 9-VP bystander |
| `C_objectives/strengthen-bonds/1` | `test_strengthen_bonds_play_area_only_and_terraform_attachment` | new | `blue_ta` in hand never counts (progress 1); Terraform attached to p1's planet (owner = titans p2) counts → 2 |
| `C_objectives/strengthen-bonds/2` | `test_strengthen_bonds_notes_must_come_from_different_players` | new | `blue_an`+`blue_sftt` = 1 owner → 1; adding `green_an` → 2 |
| `C_objectives/subdue-the-galaxy/1` | `test_subdue_the_galaxy_eleven_planets_other_homes_count` | new | 10 open + p2-home planet = 11 (threshold 11); own-home and frac1 planets excluded |
| `C_objectives/subdue-the-galaxy/2` | `test_subdue_the_galaxy_offboard_custodia_vigilia_counts` | new | 10 board + off-board Custodia → 11, ready |
| `C_objectives/sway-the-council/1` | `test_sway_the_council_influence_spent_in_status_tg_may_pay` | new | threshold 10; 10 TG pay as influence through the status scoring step, TG → 0 |
| `C_objectives/threaten-enemies/1` | `test_threaten_enemies_adjacent_system_ships_only_eliminated_homes_count` | new | 5 cruisers inside p2's home = 0; beside it only 2 cruisers count (5 fighters, space infantry, dock ignored); beside eliminated p9's home = 3 |
| `C_objectives/threaten-enemies/2` | `test_threaten_enemies_three_or_more_non_fighter_ships_in_one_system` | new | 2+2 in two systems beside the home → 2, not ready; 3 in one → 3, ready |
| `C_objectives/unveil-flagship/1` | `test_unveil_flagship_win_space_combat_with_flagship_and_three_fighters` | new | flagship+3 fighters space win vs player → offer; 2 fighters / no flagship / ground combat / neutral defender / lost combat → none |

For the orchestrator's `tests/pax_rulings_status.json` edit: delete the 25 `todo` entries above
(all are cited by the named test in `tests/test_pax_gate_objectives.py`).

### Findings

None. No `xfail`, no `not-engine` / `covered-by-flow` proposals, no production fix required.

### Anti-vacuity

This ticket adds tests only (no production change), so the check was done by temporarily
mutating the production predicates with the edit tool (Fracture exclusion removed from
`_pax_no_planet_systems`/`_pax_outer_rim`, off-board planet → `False` in
`_pax_non_home_planets`, raise-fleet completion `return 3` → `return 2`, spark-a-rebellion
strictly-more clause removed, unveil-flagship fighters `>= 3` → `>= 1`), running the new tests,
then restoring every hunk with the edit tool (`git status` clean on both core files afterwards).

- Mutated run: `uv run pytest -q tests/test_pax_gate_objectives.py -k "patrol or outer_rim or raise_a_fleet or subdue or spark or unveil"` → **6 failed, 8 passed**, e.g. `test_unveil_flagship…`: `assert ['uf'] == []` (2 fighters wrongly offered), plus patrol/outer-rim Fracture, raise-fleet, subdue off-board and spark tie failures.
- Restored run: same file fully green (see QA below).

### QA

- `uv run pytest -q tests/test_pax_gate_objectives.py tests/test_pax_ruling_coverage.py` → **47 passed** (42 in the gate file incl. the 25 new tests, 5 guard tests).
- `uv run ruff check tests/test_pax_gate_objectives.py` → no issues.
- `uv run mypy tests/test_pax_gate_objectives.py` → success, no issues.

Skipped: full suite (not requested; ticket QA is the targeted pair above). `graphify update`
not run - the graph refresh is the orchestrator's at commit; only the two in-scope files changed.
