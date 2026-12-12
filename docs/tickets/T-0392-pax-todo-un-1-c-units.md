---
id: T-0392
title: PAX rulings W3-UN-1: C_units units ... advanced-carrier-ii get tests (35 todo points)
status: done
owner: builder
scope: backend
created: 2026-12-12
---

## Goal

Every in-force PAX ruling point of `docs/rules_pax/C_units.md`, headings `units` ... `advanced-carrier-ii`, that is still `todo` is proven by a test that asserts the point (or by a flow scenario), so the PAX corpus has no untested rules left in this range. About 35 points.

## Context

- Source: `docs/audit/full_app_review_2026-12-11/wave3_pax_todo.md` (partition of the 1,057 `todo` points; slice W3-UN-1 in the table at `:155-189`;
  caveats `:191-204`); T-0342 report `docs/audit/full_app_review_2026-12-11/REPORT.md` "PAX todo mass".
- Guard and point ids: `tests/test_pax_ruling_coverage.py` (docstring: id = `<file>/<heading-slug>/<index>`,
  cite with `@pax_ruling("<id>")`, `covered-by-flow` needs a resolvable `test`). The `todo` list for this
  slice = entries of `tests/pax_rulings_status.json` whose id starts with `C_units/` and whose heading falls
  in the range above. Recount first: points may have moved since the report.
- Method per point: read the point in `docs/rules_pax/C_units.md` and the card text in `assets/data/**`;
  look for a test that already asserts EVERY clause (about 17 % are expected to exist under another name -
  body-check before citing, never cite a near miss); otherwise write the smallest test through the real core
  path on the PAX content set (`variants.PAX`). An official-set proof alone is not enough for a PAX point.
- No engine path to prove: propose `not-engine` with a reason in `## Result`.
- A test that fails because the code is wrong: fix the code only if the fix is local to that component's hook
  and the rule text is unambiguous (name the file in `## Result`); otherwise mark the test
  `xfail(strict=True, reason=...)` and list it under `### Findings` for the director. Never weaken an assertion.
- `tests/pax_rulings_status.json` is shared by 33 tickets: do NOT edit it. List every point you proved
  (id -> test) in `## Result`; the orchestrator deletes those `todo` entries at commit time, then runs the guard.
- Depends on: T-0391 (same file).

## Steps

1. `tests/test_pax_unit_upgrades.py` - tests with `@pax_ruling` for every `todo` point of the range (or `covered-by-flow`
   proposals naming an existing flow test).
2. `## Result` - table: point id | test | new/existing | notes; findings; `not-engine` proposals.

## Done when

- Every `todo` point of the range is cited by a body-checked test, proposed as `covered-by-flow` /
  `not-engine`, or listed as a finding with an `xfail(strict=True)` test.
- After the orchestrator's status-file edit, `tests/test_pax_ruling_coverage.py` is green.

## QA

```bash
uv run pytest -q tests/test_pax_unit_upgrades.py tests/test_pax_ruling_coverage.py
uv run ruff check tests/test_pax_unit_upgrades.py
uv run mypy tests/test_pax_unit_upgrades.py
```

## Out of scope

- `tests/pax_rulings_status.json` (the orchestrator edits it); other headings; frontend.

## Result

Recount before work: 35 `todo` points in `C_units/units` … `C_units/advanced-carrier-ii`
(none moved since the report). All 35 are now cited by a new body-checked `@pax_ruling` test
in `tests/test_pax_unit_upgrades.py` on the PAX registry (`variants.PAX`). No production code
change, no `covered-by-flow` / `not-engine` proposals, no findings / xfails needed - every
point already holds in the engine and is proven through the real core path. The status file
was NOT edited (orchestrator deletes these 35 `todo` entries at commit); id -> test below.

| Point id | Test (all in `tests/test_pax_unit_upgrades.py`) | New/existing | Notes |
|---|---|---|---|
| `C_units/units/1` | `test_pax_mech_is_a_ground_force_not_infantry` | new | `ship_roles.ground_types` + `invasion_common._ground_in_zone` include the mech; `technology.infantry_locations` (infantry-only reader) excludes it. |
| `C_units/units/2` | `test_pax_mech_unit_card_is_not_a_technology` | new | Sol mech resolves as a unit; `mech` absent from `registry.technologies` and from `technology.tech_pool`. |
| `C_units/units/3` | `test_pax_unit_upgrade_is_a_technology_replacing_the_unit` | new | `UNITUPGRADE` type + `is_unit_upgrade`; SD II / AC II variants replace the I units (ids, `required_tech_id`, links, printed stats); AIDA counts both. |
| `C_units/units/4` | `test_pax_faction_specific_unit_counts_as_its_base_type` | new | Six faction-sheet units resolve to their base types; AC II capacity reads as carrier capacity. |
| `C_units/units/5` | `test_pax_structure_is_a_unit_on_planets_except_the_floating_factory` | new | `is_structure` + planet-only placement for PDS/docks; Saar factory floats in space; structure counts / limited reserve. |
| `C_units/units/6` | `test_pax_component_limits_and_replacement_from_the_board` | new | Fighter/infantry unlimited (`None`); mech reserve empties at 4 deployed; `board_sources` skips the command-token system; `place_unit` without a source raises, with one moves the piece immediately. |
| `C_units/units/7` | `test_pax_destroyed_flagship_returns_to_reinforcements` | new | Reserve 0 -> 1 after `DESTROYED` removal; `needs_board_source` clears. |
| `C_units/units/8` | `test_pax_home_treatment_only_through_the_player_aware_check` | new | Planet-aware check true only for the owner on their turn; global `home_positions_by_player` keeps the true home; position-only check stays false. |
| `C_units/units/9` | `test_pax_sarween_counts_treated_dock_objective_uses_true_home` | new | `sarween_home_docks == 1` for the treated dock; `infrastructure` objective progress still counts its planet as outside the true home. |
| `C_units/units/10` | `test_pax_integrated_economy_treated_home_counts_for_both_clauses` | new | `production_in_home_system` + allowance via the treated dock, and the PAX IE effect spends 1 strategy token and gains 1 tactical token back. |
| `C_units/units/11` | `test_pax_home_treatment_scope_dock_planet_vs_floating_factory` | new | SD II: dock + own planet only, other planet not home. FF II: dock + owner's planets in its system, another player's planet not home. |
| `C_units/space-dock-ii/1` | `test_pax_space_dock_ii_fighter_allowance_no_capacity_no_ground` | new | `general == 0`, `fighter_only == 4`; 4 fighters fit, 5 do not; 4 fighters + 1 infantry in space is excess. |
| `C_units/space-dock-ii/2` | `test_pax_space_dock_production_ignores_planet_exhaustion` | new | Production value and limit identical with the planet exhausted (9). |
| `C_units/space-dock-ii/3` | `test_pax_space_dock_is_both_structure_and_unit` | new | Variant `is_structure`, `is_space_dock`, structure count and limited reserve. |
| `C_units/space-dock-ii/4` | `test_pax_one_space_dock_per_planet` | new | `STRUCTURE_LIMIT_PER_PLANET["spacedock"] == 1`; `structure_problem` rejects a second dock on Jord, allows Bereg. |
| `C_units/space-dock-ii/5` | `test_pax_space_dock_destroyed_without_ground_forces` | new | `exposed_structures` / `destroy_exposed_structures` with an enemy unit and no own ground forces; defended and alone cases survive. |
| `C_units/space-dock-ii/6` | `test_pax_two_space_dock_ii_cover_eight_fighters` | new | Two docks: `fighter_only == 8`, excess 0 at 8 fighters, 1 at 9. |
| `C_units/floating-factory-ii/1` | `test_pax_floating_factory_official_rulings_unchanged` | new | Meta-point proven by the unchanged official behaviours on the PAX set: floats/moves as a ship, no fleet-pool count, production 8 from data with ground zones space+controlled planet, no Space Cannon Offense target, blockaded = destroyed. Only data numbers / the PAX home clause differ. |
| `C_units/dimensional-tear-ii/1` | `test_pax_dimensional_tear_system_is_an_anomaly_for_make_history` | new | Synced grid anomaly + `make_history` progress 1 with the tear, 0 after the dock is destroyed. |
| `C_units/dimensional-tear-ii/2` | `test_pax_multiple_tears_have_no_additional_effect` | new | Two docks: still a single `GRAVITY_RIFT`, rift bonus 1. |
| `C_units/dimensional-tear-ii/3` | `test_pax_tear_in_nebula_rift_bonus_after_nebulas_one` | new | Nebula sets move 1, rift adds +1 on top; the 2-hop cruiser route is legal. |
| `C_units/dimensional-tear-ii/4` | `test_pax_tear_token_removed_with_the_dock` | new | `extra_anomalies` empties when the dock plastic is destroyed. |
| `C_units/dimensional-tear-ii/5` | `test_pax_tear_gravity_rift_bonus_and_owner_only_roll_exemption` | new | +1 out of and through the rift; a non-owner's 2 cruisers roll 2 gravity-rift dice via `move_fleet`. |
| `C_units/dimensional-tear-ii/6` | same test as /5 | new | Owner's `rift_roll_nodes == []` and `move_fleet` produces no table roll; the other player's node is listed. |
| `C_units/4x41c-helios-v2/1` | `test_pax_helios_v2_resource_plus_two_no_stacking` | new | Jord 4 -> 6 with Helios V2 only; SD II + Helios V2 still 6 (no stacking); card text says "increased by 2". |
| `C_units/4x41c-helios-v2/2` | `test_pax_helios_v2_production_from_the_modified_value` | new | Production 11 (= modified 6 + 5) vs 9 for plain SD II. |
| `C_units/super-dreadnought-ii/1` | `test_pax_super_dreadnought_ii_is_a_dreadnought` | new | Variant base type / ship / space-unit placement; capacity reads as a dreadnought. |
| `C_units/super-dreadnought-ii/2` | `test_pax_super_dreadnought_counts_only_this_invasions_gained_planets` | new | Offer at `INVASION/END` for captured planets with previous owner other than (or no) attacker; none for recaptures of own planets or resisted outcomes. |
| `C_units/super-dreadnought-ii/3` | `test_pax_super_dreadnought_conditions_all_required` | new | Each missing condition (no gained planet, gained < dreadnoughts, no exhausted tech, no strategy token) suppresses the offer. |
| `C_units/super-dreadnought-ii/4` | `test_pax_super_dreadnought_readies_any_exhausted_technology` | new | Accepts and readies each of `gd`, `st` and `sdn2` itself, spending the strategy token every time. |
| `C_units/super-dreadnought-ii/5` | `test_pax_super_dreadnought_resolves_once_per_invasion` | new | Two dreadnoughts in the system: exactly one offer, none left after accepting. |
| `C_units/advanced-carrier-ii/1` | `test_pax_advanced_carrier_bonus_counts_intermediate_systems_only` | new | Route-bonus hook and `can_move`: start/destination tokens and a repeated intermediate do not count; 2 different intermediates grant +1. |
| `C_units/advanced-carrier-ii/2` | `test_pax_advanced_carrier_bonus_is_one_however_many_systems` | new | Three qualifying intermediates still grant exactly +1 (a 4-hop route stays out of range). |
| `C_units/advanced-carrier-ii/3` | `test_pax_cannot_move_through_foreign_fighters` | new | `_node_passable_intermediate` / `can_move` blocked by another player's fighters; own fighters and Light/Wave Deflector pass. |
| `C_units/advanced-carrier-ii/4` | `test_pax_advanced_carrier_capacity_fighters_and_ground` | new | Still a carrier, Capacity 8: 4 fighters + 4 infantry (or mechs) fit, a 9th cargo piece is excess. |

### Anti-vacuity

Test-only change (no production hunk to revert), so three representative hooks were disabled
temporarily with the edit tool, the named tests run, and the hunks restored exactly
(`git diff` on those three files is empty afterwards):

- `advanced_carrier_two_move` early `return 0` in `src/core/hooks/factions/sol.py` ->
  `test_pax_advanced_carrier_bonus_counts_intermediate_systems_only` FAILED at
  `assert _u_ac2_bonus(two, route) == 1` (got 0); restored, green again.
- `_sdn2_ready` early `return False` in `src/core/hooks/factions/l1z1x.py` ->
  `test_pax_super_dreadnought_counts_only_this_invasions_gained_planets` FAILED at
  `assert _u_sdn2_offers(_u_sdn2_state(gained))` (got `[]`); restored, green again.
- `_tears` returning `set()` in `src/core/hooks/factions/cabal.py` ->
  `test_pax_dimensional_tear_system_is_an_anomaly_for_make_history` FAILED at
  `assert "GRAVITY_RIFT" in grid.anomalies_at("000")` (got `set()`); restored, green again.

### Findings

None. No code was wrong on the PAX set for any of the 35 points; no `xfail(strict=True)` tests,
no `not-engine` or `covered-by-flow` proposals.

### QA

- `uv run pytest -q tests/test_pax_unit_upgrades.py tests/test_pax_ruling_coverage.py` ->
  **78 passed, 1 xfailed** (the pre-existing T-0391 Lazax xfail). Note: the coverage guard is
  already green with the new citations in place; after the orchestrator deletes the 35 `todo`
  entries from `tests/pax_rulings_status.json` it must be re-run (citations alone satisfy it).
- `uv run ruff check tests/test_pax_unit_upgrades.py` -> no issues.
- `uv run mypy tests/test_pax_unit_upgrades.py` -> no issues.

Changed files: `tests/test_pax_unit_upgrades.py` (new T-0392 section + imports), this ticket.
Skipped: none of the ticket QA commands. `tests/pax_rulings_status.json` untouched per instructions.

### Attempt 2

Reviewer CHANGES_REQUESTED fixes (`tests/test_pax_unit_upgrades.py` + this ticket only; status
stays `review`; no T-0391 test touched):

1. SHOULD_FIX `C_units/units/1` (`test_pax_mech_is_a_ground_force_not_infantry`): reordered so
   the mech-only board `{"p1": {"mech": 1}}` (with an enemy infantry next to it) is checked
   first, expecting `technology.infantry_locations(state, "p1") == []` - the mixed board
   afterwards still proves the reader finds real infantry. Anti-vacuity: `infantry_locations`
   in `src/core/technology.py` was temporarily edited (via the edit tool) to also count a
   mech: the test FAILED at `assert technology.infantry_locations(state, "p1") == []` (got
   `[('000', 'jord')]`); the hunk was restored exactly (`git diff` on that file empty) and
   the test passed again.
2. NIT `_u_dock_state`: docstring corrected (the true home system HOME/100 is present, away
   from the dock system 000 - it was never "absent") and the duplicated
   `players["p1"].technologies` assignment removed (`_techs` already sets it).
3. NIT Helios no-stacking (`C_units/4x41c-helios-v2/1`): instead of only annotating, the
   approximation the reviewer noted is now pinned directly - a no-techs row (Bastion V1 dock
   alone, Jord resources 5 = printed 4 + V1's 1) sits beside `helios2` (6) and
   `sd2 + helios2` (6), so V2 replacing V1's +1 with its own +2 (rather than stacking to 7)
   is asserted, not approximated.

QA (attempt 2): `uv run pytest -q tests/test_pax_unit_upgrades.py
tests/test_pax_ruling_coverage.py` -> **79 passed, 1 xfailed** (count includes the T-0391
attempt-2 tests in the same file); `uv run ruff check tests/test_pax_unit_upgrades.py` ->
clean; `uv run mypy tests/test_pax_unit_upgrades.py` -> clean. No skipped checks.
