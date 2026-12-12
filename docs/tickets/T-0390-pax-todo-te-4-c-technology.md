---
id: T-0390
title: PAX rulings W3-TE-4: C_technology super-dreadnought-ii ... spatial-conduit-cylinders get tests (39 todo points)
status: done
owner: builder
scope: backend
created: 2026-12-12
---

## Goal

Every in-force PAX ruling point of `docs/rules_pax/C_technology.md`, headings `super-dreadnought-ii` ... `spatial-conduit-cylinders`, that is still `todo` is proven by a test that asserts the point (or by a flow scenario), so the PAX corpus has no untested rules left in this range. About 39 points.

## Context

- Source: `docs/audit/full_app_review_2026-12-11/wave3_pax_todo.md` (partition of the 1,057 `todo` points; slice W3-TE-4 in the table at `:155-189`;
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

1. `tests/factions/test_flows_pax_tech.py` - tests with `@pax_ruling` for every `todo` point of the range (or `covered-by-flow`
   proposals naming an existing flow test).
2. `## Result` - table: point id | test | new/existing | notes; findings; `not-engine` proposals.

## Done when

- Every `todo` point of the range is cited by a body-checked test, proposed as `covered-by-flow` /
  `not-engine`, or listed as a finding with an `xfail(strict=True)` test.
- After the orchestrator's status-file edit, `tests/test_pax_ruling_coverage.py` is green.

## QA

```bash
uv run pytest -q tests/factions/test_flows_pax_tech.py tests/test_pax_ruling_coverage.py
uv run ruff check tests/factions/test_flows_pax_tech.py
uv run mypy tests/factions/test_flows_pax_tech.py
```

## Out of scope

- `tests/pax_rulings_status.json` (the orchestrator edits it); other headings; frontend.

## Result

Recount: 39 `todo` points in `super-dreadnought-ii` ... `spatial-conduit-cylinders` (unchanged).
All 39 are now cited by a new body-checked `@pax_ruling` test in
`tests/factions/test_flows_pax_tech.py` (37 green, 2 `xfail(strict=True)` findings below).
No production code was changed (the near-miss tests in `test_pax_unit_upgrades` /
`test_pax_tech_faction` were body-checked and NOT cited: each misses a clause of its point,
e.g. SDN2/3 counts, AC2/2 intermediate-only, PM/1 exhaust, IC/4 infantry placement).
`tests/pax_rulings_status.json` was NOT edited; the orchestrator deletes the 37 proven `todo`
entries listed here at commit time. The two xfail findings (`bioplasmosis/2`,
`spatial-conduit-cylinders/1`) STAY `todo` in the status file until the director rules on them
(their tests cite them, so the guard is green either way; keeping the entries preserves the
findings as open work).

| point id | test (tests/factions/test_flows_pax_tech.py) | notes |
|---|---|---|
| super-dreadnought-ii/1, advanced-carrier-ii/1, prototype-war-sun-ii/1 | test_pax_faction_unit_upgrade_blocks_the_generic_upgrade | pool exclusion + plan_research/gain raise for dn2/cv2/ws |
| super-dreadnought-ii/2 | test_pax_sdn2_direct_hit_immunity_covers_direct_hit_only | immune dreadnought only; combat hit still destroys it |
| super-dreadnought-ii/3 | test_pax_sdn2_ready_window_counts_this_invasion_only | this-invasion count, dreadnought count, INVASION/END window, any exhausted tech |
| super-dreadnought-ii/4 | test_pax_sdn2_readying_hyper_metabolism_costs_two_influence | not offered at 1 influence; pays 2 + SDN2 token |
| advanced-carrier-ii/2 | test_pax_advanced_carrier_bonus_counts_intermediate_token_systems_only | 2 different intermediates required; dest/doubled tokens do not count |
| prototype-war-sun-ii/2 | test_pax_prototype_war_sun_strips_other_players_planetary_shield | via planet_shield with no invasion running |
| prototype-war-sun-ii/4 | test_pax_prototype_war_sun_supernova_blocks_entry_and_passage | anomaly recorded; entry + passage legal before, illegal after (Muaat pass-through isolated on a clone) |
| bioplasmosis/1, /3 | test_pax_bioplasmosis_action_routes_and_control | no A->C skip, A->B + B->C chain, mech+pds move, wormhole adjacency, no space placement, control recomputed |
| bioplasmosis/2 | test_pax_bioplasmosis_cannot_move_letani_behemoth | **xfail(strict)** - see Findings |
| bioplasmosis/4, /5 | test_pax_bioplasmosis_production_discount_needs_a_unit_chain | chained -1; broken chain / unitless production system: no discount |
| production-biomes/1 | test_pax_production_biomes_action_gains_three_and_gives_two | +3 / other +2, exhausted, strategic_cc untouched |
| yin-spinner/1, /2 | test_pax_yin_spinner_places_on_any_controlled_planet_each_production | planet without PRODUCTION offered; offered again on the next production |
| yin-spinner/3 | test_pax_yin_spinner_commodities_pay_research_only | research spendable 3 vs 1 outside research |
| yin-spinner/4 | test_pax_yin_spinner_triggers_on_integrated_economy_production | Flow: IE ACTION production -> Yin Spinner offer -> 2 infantry placed |
| impulse-core/1 | test_pax_impulse_core_destroyed_destroyer_makes_no_afb_roll | seed-differential: intact destroyers record AFB hits, IC-destroyed ones record none |
| impulse-core/2, /3, /4, /5 | test_pax_impulse_core_hits_one_adjacent_system_assigned_by_its_owner | target assigns, fighters refused while able, SUSTAIN kept, one adjacent system, free infantry on one home planet |
| instinct-training/1 | test_pax_instinct_training_cancels_sabotage_for_the_exhaust_only (Flow) + test_pax_instinct_training_official_clauses_core | Sabotage cancel; second copy; announced cost unpaid; target announced/checked, dice only on resolve |
| instinct-training/2 | test_pax_instinct_training_cancels_sabotage_for_the_exhaust_only | cancels with strategic_cc = 0, still 0 after |
| l4-disruptors/1, /2 | test_pax_l4_one_trigger_per_tg_spend_and_never_on_gifts | one trigger per spend (4->1 back), two 1-TG spends none, gift none, commodities-as-TG none |
| inheritance-systems/1, /2, /3 | test_pax_inheritance_systems_research_clauses | separate 2 (reserved planet excluded, Minister still pays), sdn2 unit upgrade, back-to-back second research |
| inheritance-systems/4, /5 | test_pax_inheritance_systems_second_clause_reads_previous_controller | options = previous controller's sar only (dn2 excluded), copy kept by p2; live planet already assimilated to p1 |
| e-res-siphons/1, /2 | test_pax_e_res_siphons_pays_three_on_activation_only | +3 on rival activation (no hostile act), Diplomacy placement +0; card text/prereqs YYY |
| spatial-conduit-cylinders/1 | test_pax_scc_needs_a_unit_in_the_activated_system | **xfail(strict)** - see Findings |
| spatial-conduit-cylinders/2 | test_pax_scc_pds2_in_connected_system_shoots_the_active_system | remote PDS II shooter present after SCC |
| spatial-conduit-cylinders/3 | test_pax_scc_other_players_deep_space_cannon_from_a_unit_system | rival PDS II in the owner's structure system fires remotely once SCC connects it |
| spatial-conduit-cylinders/4 | test_pax_scc_usable_after_any_players_activation_structures_only | rival activation opens it; adjacency = structure systems only (unit-only 103 excluded) |

### Findings (xfail(strict=True), for the director)

- `C_technology/bioplasmosis/2` vs `/3`: for Arborec the mech IS the Letani Behemoth, and the PAX
  ACTION (per /3, ticket T-0114) moves mechs - the behemoth moves today. Point /2 (carried [A]
  from the official status-phase card) cannot hold together with /3; needs a corpus/code decision.
- `C_technology/spatial-conduit-cylinders/1`: the PAX ready condition
  (`_scc_pax_ready` in `src/core/hooks/factions/jolnar.py`) does not require a unit in the activated
  system - the offer fires on an empty activation (`tests/factions/test_flows_pax_tech.py::
  test_pax_scc_needs_a_unit_in_the_activated_system` fails on exactly that assert). The PAX card
  text (/4) also drops the requirement, so /1 may be superseded rather than a code bug.

### Anti-vacuity

No production change was made (tests only), so three representative production mutations were
applied temporarily (by editing the production file, running the new test, then restoring the
exact line by editing back; `git diff` on those files is clean afterwards):

- `src/core/hooks/factions/hacan.py`: `gain` -> `gain + 1` in Production Biomes PAX - 
  `test_pax_production_biomes_action_gains_three_and_gives_two` FAILED (`trade_goods == 4`, asserted 3, line 754). Restored.
- `src/core/hooks/factions/jolnar.py`: E-Res amount `+ 1` -
  `test_pax_e_res_siphons_pays_three_on_activation_only` FAILED (`trade_goods == 7`, asserted 6, line 729). Restored.
- `src/core/hooks/factions/l1z1x.py`: SDN2 `len(gained) < dreadnoughts` -> `<=` -
  `test_pax_sdn2_ready_window_counts_this_invasion_only` FAILED (no offer, line 669). Restored.

All three tests are green again after restoration (full-file run below). The two xfail tests
fail by construction against current behaviour, which is their point.

### QA

- `uv run pytest -q tests/factions/test_flows_pax_tech.py tests/test_pax_ruling_coverage.py tests/factions/test_flow_coverage.py` -> **43 passed, 2 xfailed** (24s).
- `uv run ruff check tests/factions/test_flows_pax_tech.py` -> all checks passed.
- `uv run mypy tests/factions/test_flows_pax_tech.py` -> success, no issues.
- Citation audit (script): 39 todo points in range, 0 missing a `@pax_ruling` citation.
- Skipped: none of the ticket QA. No `covered-by-flow` or `not-engine` proposals were needed.

Changed files: `tests/factions/test_flows_pax_tech.py`, this ticket. The temporary anti-vacuity
mutations in `src/core/hooks/factions/{hacan,jolnar,l1z1x}.py` were fully restored (empty diff).

### Attempt 2

Reviewer CHANGES_REQUESTED fixes, all in `tests/factions/test_flows_pax_tech.py`:

- **l4-disruptors/1 (SHOULD_FIX):** the commodities subcase now spends for real via
  `economy.spend_as_trade_goods(mixed, "p1", 2)` inside the Yin Spinner research scope
  (1 TG + 1 commodity) and asserts `from_commodities == 1`, TG back to 0 and **no L4 note** -
  replacing the raise-only assertion that passed with L4 deleted. Anti-vacuity: mutating the L4
  threshold in `src/core/hooks/factions/letnev.py` (`< spent` -> `< 1`, i.e. a 1-TG/commodity-mixed
  spend credits L4) turns `test_pax_l4_one_trigger_per_tg_spend_and_never_on_gifts` red
  (line 787: TG 2 != 0 on the two 1-TG spends; the mixed spend shares that path). Restored by
  editing the line back (empty diff).
- **inheritance-systems/4 (SHOULD_FIX):** p2 now also owns `so2`, Sol's faction technology,
  alongside `sar` and `dn2`; the exact-options assertion `["sar"]` stays, so a faction-tech leak
  (or upgrade leak) fails the test, and `so2` absent from p1 / present in p2 is asserted after.
- **spatial-conduit-cylinders/1 xfail (NIT):** positive control added before the failing assert -
  a non-empty activation produces the offer, accepting it exhausts SCC with `tactical_moved`
  still False - so the xfail isolates exactly the missing unit-in-active-system check.
- **Deletion plan corrected above:** 37 entries are deleted by the orchestrator;
  `bioplasmosis/2` and `spatial-conduit-cylinders/1` STAY `todo` pending the director's ruling.

QA (attempt 2): `uv run pytest -q tests/factions/test_flows_pax_tech.py
tests/factions/test_flow_coverage.py tests/test_pax_ruling_coverage.py` -> 43 passed, 2 xfailed;
`uv run ruff check tests/factions/test_flows_pax_tech.py` -> clean;
`uv run mypy tests/factions/test_flows_pax_tech.py` -> success.

### Attempt 3

Reviewer SHOULD_FIX on `inheritance-systems/4`: `so2` is a UNITUPGRADE faction tech, so the
upgrade check alone excluded it and the faction check was unpinned. p2 now also owns `pm`
(Production Biomes - verified in the registry: faction `hacan`, types `[BIOTIC]`, no
`base_upgrade`, i.e. a plain faction technology). The exact-options assertion `["sar"]` is kept,
`pm` absent from the options and present in p2 / absent in p1 is asserted explicitly.

Anti-vacuity for this fix: deleting the `tech.faction` check at
`src/core/hooks/factions/l1z1x.py:361` (temporarily, by edit) turns the test red with
`assert ['pm', 'sar'] == ['sar']` (line 1768) - exactly the faction-tech leak the point forbids,
while `so2` stays excluded by the upgrade check. Restored by editing the line back (empty diff).

QA (attempt 3): `uv run pytest -q tests/factions/test_flows_pax_tech.py
tests/factions/test_flow_coverage.py tests/test_pax_ruling_coverage.py` -> 43 passed, 2 xfailed;
`uv run ruff check tests/factions/test_flows_pax_tech.py` -> clean;
`uv run mypy tests/factions/test_flows_pax_tech.py` -> success.
