---
id: T-0387
title: PAX rulings W3-TE-1: C_technology technologies ... duranium-armor get tests (36 todo points)
status: done
owner: builder
scope: backend
created: 2026-12-12
---

## Goal

Every in-force PAX ruling point of `docs/rules_pax/C_technology.md`, headings `technologies` ... `duranium-armor`, that is still `todo` is proven by a test that asserts the point (or by a flow scenario), so the PAX corpus has no untested rules left in this range. About 36 points.

## Context

- Source: `docs/audit/full_app_review_2026-12-11/wave3_pax_todo.md` (partition of the 1,057 `todo` points; slice W3-TE-1 in the table at `:155-189`;
  caveats `:191-204`); T-0342 report `docs/audit/full_app_review_2026-12-11/REPORT.md` "PAX todo mass".
- Guard and point ids: `tests/test_pax_ruling_coverage.py` (docstring: id = `<file>/<heading-slug>/<index>`,
  cite with `@pax_ruling("<id>")`, `covered-by-flow` needs a resolvable `test`). The `todo` list for this
  slice = entries of `tests/pax_rulings_status.json` whose id starts with `C_technology/` and whose heading falls
  in the range above. Recount first: points may have moved since the report.
- Method per point: read the point in `docs/rules_pax/C_technology.md` and the card text in `assets/data/**`;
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

1. `tests/test_pax_tech_generic_a.py` - tests with `@pax_ruling` for every `todo` point of the range (or `covered-by-flow`
   proposals naming an existing flow test).
2. `## Result` - table: point id | test | new/existing | notes; findings; `not-engine` proposals.

## Done when

- Every `todo` point of the range is cited by a body-checked test, proposed as `covered-by-flow` /
  `not-engine`, or listed as a finding with an `xfail(strict=True)` test.
- After the orchestrator's status-file edit, `tests/test_pax_ruling_coverage.py` is green.

## QA

```bash
uv run pytest -q tests/test_pax_tech_generic_a.py tests/test_pax_ruling_coverage.py
uv run ruff check tests/test_pax_tech_generic_a.py
uv run mypy tests/test_pax_tech_generic_a.py
```

## Out of scope

- `tests/pax_rulings_status.json` (the orchestrator edits it); other headings; frontend.

## Result

Recount at start: exactly 36 `todo` points in `technologies`…`duranium-armor` (unchanged).
All 36 are now cited by a body-checked `@pax_ruling` test in `tests/test_pax_tech_generic_a.py`;
none needed `covered-by-flow`, `not-engine` or `xfail`. `tests/pax_rulings_status.json` was NOT
edited — the orchestrator deletes these 36 `todo` entries (guard verified green before and after
with them still present, since marked-or-status both satisfy it).

| point id | test | new/existing | notes |
|---|---|---|---|
| C_technology/technologies/1 | test_pax_unit_upgrade_has_no_colour_and_meets_no_prerequisite | new | PAX generic pool: every UNITUPGRADE colourless; cr2 owned meets no prerequisite |
| C_technology/technologies/2 | test_pax_exhausted_technology_still_satisfies_prerequisites | new | exhausted tier-0 still counts, tier-1 research succeeds |
| C_technology/technologies/3 | test_pax_gaining_ignores_prerequisites_but_researching_does_not | new | dd2: research raises, gain_technology succeeds |
| C_technology/technologies/4 | test_pax_faction_unit_upgrade_blocks_the_generic_upgrade | new | Sol so2 in pool, inf2 neither researchable nor gainable |
| C_technology/technologies/5 | test_pax_breakthrough_is_not_a_technology | new | unlocked Sol breakthrough: no owned colours, tier-1 still missing, objective colour count 0 |
| C_technology/technologies/6 | test_pax_replaced_card_without_registration_is_inert | new | official-only hook on replaced dxa (custom point): runs official, hooks_at empty in PAX (R67 §67.8) |
| C_technology/antimass-deflectors/1 | test_pax_antimass_minus_one_in_offense_and_defense | new | -1 in SC Offense roll and in SC Defense roll (0 without amd) |
| C_technology/antimass-deflectors/2 | test_pax_antimass_lost_ships_leave_but_cannot_enter_or_pass | new | stay + move out OK without amd; enter and through (line grid) blocked, OK with amd |
| C_technology/antimass-deflectors/3 | test_pax_antimass_retreat_penalty_is_space_only_for_that_round | new | effect owner=opponent, scope combat_round, -2 space / 0 ground |
| C_technology/antimass-deflectors/4 | test_pax_antimass_retreat_penalty_misses_anti_fighter_barrage | new | penalty live for combat rolls while AFB entry modifier 0 and hits unmodified |
| C_technology/graviton-laser-system/1 | test_pax_graviton_plus_one_every_die_including_borrowed | new | PDS group + Ral Nel borrowed-cannon destroyer both modifier +1 |
| C_technology/graviton-laser-system/2 | test_pax_graviton_hits_may_still_be_sustained | new | SC hit on dreadnought cancelled by SUSTAIN DAMAGE (damaged, not destroyed) |
| C_technology/graviton-laser-system/3 | test_pax_graviton_has_no_effect_in_space_cannon_defense | new | defense_fire roll modifier 0, card not exhausted |
| C_technology/graviton-laser-system/4 | test_pax_graviton_exhaust_gates_the_roll_and_forces_non_fighter_hits | new | spent card cannot fire (no roll logged); card exhausted before assignment; fighter assignment rejected, non-fighter accepted. Note: the exhaust decision/validation precedes the roll; the marking itself lands on the rolled clone before log/assign (not hook-observable) |
| C_technology/graviton-laser-system/5 | test_pax_graviton_planetary_shield_cancels_a_hit_on_another_unit | existing | cited; PDS sustains a hit assigned to the carrier |
| C_technology/plasma-scoring/1 | test_pax_plasma_one_extra_die_per_roll_however_many_units | new | 3-PDS SC roll 3+1 dice; bombardment on 2 planets gets the die once |
| C_technology/plasma-scoring/2 | test_pax_plasma_extra_die_on_each_defended_planet | new | PAX rerun of the official two-planet defense pattern |
| C_technology/plasma-scoring/3 | test_pax_plasma_one_die_across_coexisting_bombardment_rolls | new | vs p2 2 dice, vs p3 2 dice (one Plasma die total) |
| C_technology/plasma-scoring/4 | test_pax_plasma_die_for_a_battlestation_space_dock | new | deferred Experimental Battlestation dock rolls the extra die |
| C_technology/plasma-scoring/5 | test_pax_plasma_die_never_for_combat_rolls | new | AFB/SC/Bombardment sources =1 each; real combat roll has no extra die |
| C_technology/plasma-scoring/6 | test_pax_plasma_player_chooses_which_unit_rolls_the_die | new | chosen remote PDS gets the die, home PDS none; bogus choice raises |
| C_technology/neural-motivator/1 | test_pax_neural_draw_bonus_only_in_the_status_step + test_pax_neural_does_not_change_functioning_base_draw | new | status draw 2 vs 1; Politics secondary, Minister of Policy, Prophet's Tears, plain draw and Functioning Base all draw exactly 1 with nm owned |
| C_technology/neural-motivator/2 | test_pax_neural_hand_limit_is_seven_plus_two | new | PAX 7→9 with nm; official stays 7 |
| C_technology/magen-defense-grid/1 | test_pax_magen_war_sun_cannot_be_hit_by_direct_hit | existing | cited (victim-side md added); warsun immune, cruiser not |
| C_technology/magen-defense-grid/3 | test_pax_magen_plus_one_only_in_the_shooters_own_system | new | same-system +1; adjacent deep-space PDS +0 after the hook fix below |
| C_technology/magen-defense-grid/4 | test_pax_magen_owner_may_pick_a_damaged_ground_force | new | mech:damaged offered and pickable; chosen damaged unit cannot sustain-cancel, destroy_damaged works |
| C_technology/sarween-tools/1 | test_pax_sarween_first_clause_needs_production | new | dock PRODUCTION -1; free grant (no PRODUCTION use) full price |
| C_technology/sarween-tools/2 | test_pax_sarween_exhaust_clause_needs_a_home_dock_using_production (existing, cited) + test_pax_sarween_exhaust_discount_counts_each_home_dock (new) | existing+new | away dock cannot exhaust; two home docks discount -2 |
| C_technology/sarween-tools/3 | test_pax_sarween_counts_a_space_dock_ii_treated_home_only_on_turn | new | SD II treated home counts + can exhaust on p1's turn; stops counting when p2 active |
| C_technology/sarween-tools/4 | test_pax_sarween_exhaust_is_available_with_a_standalone_grant (existing, cited) + test_pax_sarween_exhaust_unavailable_with_a_free_card_grant (new) | existing+new | standalone grant can exhaust; free Sling-Relay-style grant cannot |
| C_technology/sarween-tools/5 | test_pax_sarween_produce_exhausts_the_card (existing, cited) + test_pax_sarween_exhaust_applies_once_per_production_use (new) | existing+new | both clauses cover the cost in one production; second toggle refused once exhausted |
| C_technology/duranium-armor/1 | test_pax_duranium_repairs_only_participating_units | new | offer lists only the combat dreadnought, not the other-system cruiser or planet infantry |
| C_technology/duranium-armor/2 | test_pax_duranium_repairs_pre_combat_damage_in_round_one | new | damage dealt before combat starts is repairable in round 1 (engine tracks damage, not its SC/Bombardment source) |
| C_technology/duranium-armor/3 | test_pax_duranium_offers_a_free_repair_without_sustain | existing | cited; sustained={} repair accepted |
| C_technology/duranium-armor/4 | test_pax_duranium_pays_a_resource_after_sustain (existing, cited) + test_pax_duranium_repair_is_optional_and_free_without_sustain (new) | existing+new | decline leaves damage and TG untouched; free repair spends nothing; paid repair spends 1 TG |
| C_technology/duranium-armor/5 | test_pax_duranium_resolves_at_round_end_once_per_round | new | no offer at round START, offer at END, and again at the next round's END |

### Code fix (local, component hook only)

`src/core/hooks/technologies_pax.py` — `magen_space_cannon` returned +1 unconditionally, so a
deep-space PDS firing from an adjacent system wrongly got the Magen bonus (point magen/3). It now
returns +1 only when the shooter's position (passed by `roll_cannon`) is the active system.
Single hunk, no other production changes; no forbidden files touched.

### Anti-vacuity

- `test_pax_magen_plus_one_only_in_the_shooters_own_system` (the only production-fix test):
  with the hook temporarily reverted to `return 1` (edit tool only), the test failed at
  `assert remote_roll["modifier"] == 0` → `assert 1 == 0` (tests/test_pax_tech_generic_a.py:2050).
  Fix restored → green in the full run below (75 passed).
- All other additions are test-only against pre-existing behaviour (nothing to revert); on their
  first run 7 of them failed on test-side bugs (wrong helper/parameter), which were fixed — the
  assertions demonstrably bite on the real rolls/costs/logs they read.

### QA (actually run this session)

- `uv run pytest -q tests/test_pax_tech_generic_a.py tests/test_pax_ruling_coverage.py` → **75 passed**
- `uv run ruff check tests/test_pax_tech_generic_a.py src/core/hooks/technologies_pax.py` → clean
- `uv run mypy tests/test_pax_tech_generic_a.py` → Success, no issues
- Neighbouring regression check for the hook fix: `uv run pytest -q tests/rulings_general/test_rulings_technology.py tests/test_space_cannon.py` → **76 passed**
- Skipped: full suite (out of ticket QA scope); frontend (out of scope).

Changed files: `tests/test_pax_tech_generic_a.py`, `src/core/hooks/technologies_pax.py` (hook fix
above), this ticket. No `not-engine` proposals, no findings/xfails.
