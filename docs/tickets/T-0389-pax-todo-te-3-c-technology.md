---
id: T-0389
title: PAX rulings W3-TE-3: C_technology fleet-logistics ... 4x41c-helios-v2 get tests (37 todo points)
status: done
owner: builder
scope: backend
created: 2026-12-12
---

## Goal

Every in-force PAX ruling point of `docs/rules_pax/C_technology.md`, headings `fleet-logistics` ... `4x41c-helios-v2`, that is still `todo` is proven by a test that asserts the point (or by a flow scenario), so the PAX corpus has no untested rules left in this range. About 37 points.

## Context

- Source: `docs/audit/full_app_review_2026-12-11/wave3_pax_todo.md` (partition of the 1,057 `todo` points; slice W3-TE-3 in the table at `:155-189`;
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

1. `tests/test_pax_tech_faction.py` - tests with `@pax_ruling` for every `todo` point of the range (or `covered-by-flow`
   proposals naming an existing flow test).
2. `## Result` - table: point id | test | new/existing | notes; findings; `not-engine` proposals.

## Done when

- Every `todo` point of the range is cited by a body-checked test, proposed as `covered-by-flow` /
  `not-engine`, or listed as a finding with an `xfail(strict=True)` test.
- After the orchestrator's status-file edit, `tests/test_pax_ruling_coverage.py` is green.

## QA

```bash
uv run pytest -q tests/test_pax_tech_faction.py tests/test_pax_ruling_coverage.py
uv run ruff check tests/test_pax_tech_faction.py
uv run mypy tests/test_pax_tech_faction.py
```

## Out of scope

- `tests/pax_rulings_status.json` (the orchestrator edits it); other headings; frontend.

## Result

Scope kept: only `tests/test_pax_tech_faction.py` (+ this ticket). No production code changed.
`tests/pax_rulings_status.json` NOT edited. Recount at start: 37 `todo` points in
`fleet-logistics`..`4x41c-helios-v2` (x89/3 and x89/4 already cited). 36 proved below;
`fleet-logistics/8` is a finding (xfail). All new tests run on the PAX content set through
real core paths (bound PAX registry), never hook return values alone.

| point id | test (in tests/test_pax_tech_faction.py) | new/existing | notes |
|---|---|---|---|
| C_technology/fleet-logistics/1 | test_pax_fleet_logistics_same_turn_gained_and_no_pass_after_action | new | grant mid-turn -> actions_left 1 |
| C_technology/fleet-logistics/2 | test_pax_fleet_logistics_forced_end_grants_no_second_action | new | forced end_turn -> next player |
| C_technology/fleet-logistics/3 | test_pax_fleet_logistics_same_turn_gained_and_no_pass_after_action | new | pass_turn raises after an action |
| C_technology/fleet-logistics/4 | test_pax_fleet_logistics_cancelled_second_action_needs_no_alternate | new | PAX Instinct cancel of 2nd-action card -> end_turn OK, not passed |
| C_technology/fleet-logistics/5 | test_pax_fleet_logistics_second_action_waits_for_strategic_secondary | new | pending_strategy blocks free action |
| C_technology/fleet-logistics/6 | test_pax_fleet_logistics_no_turn_events_between_actions | new | TURN START/END spy: none between, END at real end |
| C_technology/fleet-logistics/7 | test_pax_fleet_logistics_action_rules + ..._anomaly_destination_is_not_special | new | no fighter option; dest needs own ships; costs 1/1/2 (destroyer/cruiser/dreadnought); nebula dest moves; exhaust+pay |
| C_technology/fleet-logistics/8 | test_pax_fleet_logistics_moved_ship_transports_cargo | new, xfail(strict) | FINDING below - not proved |
| C_technology/x-89-bacterial-weapon/1 | test_pax_x89_first_clause_third_party | new | infantry+mech wiped, pds stays |
| C_technology/x-89-bacterial-weapon/2 | test_pax_x89_first_clause_third_party + test_pax_x89_first_clause_conditions | new | p3 destroys during p1 tactical action; inactive/no-tactical/wrong-system -> no offer |
| C_technology/hyper-metabolism/1 | test_pax_hyper_metabolism_end_of_turn_token | new | pool=fleet +1, exhausted; cc_reinf=0 -> no offer |
| C_technology/hyper-metabolism/2 | test_pax_hyper_metabolism_ready_cost_owner_pays | new | cost 2 ACTION / 0 STATUS; TG pays via payment.pay_ready_cost |
| C_technology/hyper-metabolism/3 | test_pax_hyper_metabolism_ready_cost_owner_pays | new | owner's TG 2->0, other player unchanged (pay_ready_cost keyed by owner) |
| C_technology/space-dock-ii/1 | test_pax_space_dock_has_no_capacity_and_exempts_per_dock | new | general=0; fighter_only 4, two docks 8 (PAX 4 each; official "six" is /5-superseded) |
| C_technology/space-dock-ii/2 | test_pax_space_dock_production_ignores_exhausted_planet | new | 9 ready and exhausted |
| C_technology/space-dock-ii/3 | test_pax_space_dock_two_treated_home | new | jord home, bereg not, position-only not; off-turn nothing |
| C_technology/space-dock-ii/4 | test_pax_sarween_counts_treated_dock_only_on_turn | new | PAX on-turn 1, off-turn 0; official 0 |
| C_technology/space-dock-ii/5 | test_pax_space_dock_two_production_and_fighters | new | resources 4 -> value 9; fighter_only 4 |
| C_technology/space-dock-ii/6 | test_pax_space_dock_two_outside_home_objective | new | treated={jord} but expand_borders progress 2 (true home) |
| C_technology/floating-factory-ii/1 | test_pax_floating_factory_not_in_fleet_pool | new | counts_toward_pool False; 3 in one system, no excess |
| C_technology/floating-factory-ii/2 | test_pax_floating_factory_produces_ground_to_space_or_planet | new | infantry to space area and to controlled planet via production.produce |
| C_technology/floating-factory-ii/3 | test_pax_floating_factory_moves_in_and_produces_same_action | new | move_fleet into active system, then produce fighter same action |
| C_technology/floating-factory-ii/4 | test_pax_floating_factory_gravity_drive_affects_it | new | can_move boost=True (GD) 3 hops; without False |
| C_technology/floating-factory-ii/5 | test_pax_floating_factory_rift_roll_and_bonus | new | rift_roll_nodes=[src], rift_bonus=1, 3-hop can_move |
| C_technology/floating-factory-ii/6 | test_pax_floating_factory_home_scope | new | own planets {jord,bereg} home; p2 planet/other system not; off-turn none |
| C_technology/floating-factory-ii/7 | test_pax_floating_factory_blockaded_is_destroyed | new | is_blockaded -> destroy_blockaded removes it |
| C_technology/dimensional-tear-ii/1 | test_pax_dimensional_tear_is_an_anomaly | new | GRAVITY_RIFT anomaly + make_history progress 1 |
| C_technology/dimensional-tear-ii/2 | test_pax_multiple_tears_no_additional_effect | new | bonus stays 1, fighter_only stays 13 with 2 docks |
| C_technology/dimensional-tear-ii/3 | test_pax_same_rift_repeated_bonus_once_rolls_each | new | route revisits rift: bonus 1, rolls [src, src] |
| C_technology/dimensional-tear-ii/4 | test_pax_tear_in_natural_rift_owner_no_roll | new | owner rolls_at False, other True (tile 67) |
| C_technology/dimensional-tear-ii/5 | test_pax_tear_in_nebula_bonus_after_nebula | new | nebula+rift anomalies; bonus 1; 2-hop can_move |
| C_technology/dimensional-tear-ii/6 | test_pax_tear_destroyed_token_removed | new | remove dock -> extra_anomalies loses GRAVITY_RIFT |
| C_technology/dimensional-tear-ii/7 | test_pax_dimensional_tear_two_clauses | new | owner no roll; 13 exempt, no excess; planet+dock home on turn only |
| C_technology/dimensional-tear-ii/8 | test_pax_valefar_copies_dimensional_tear_two | new | Nekro assimilate dt2: rift for Cabal player, not for Nekro; own tear still exempt |
| C_technology/4x41c-helios-v2/1 | test_pax_helios_v2_resources_and_production | new | 4->6 with V2, 5 with V1 alone (no stack) |
| C_technology/4x41c-helios-v2/2 | test_pax_helios_v2_resources_and_production | new | production value 11 = (4+2)+5 |
| C_technology/4x41c-helios-v2/3 | test_pax_helios_v2_fighters_and_home | new | fighter_only 4; dock+planet home on turn only |

Statuses for the orchestrator to delete from tests/pax_rulings_status.json: all 37 ids above
EXCEPT C_technology/fleet-logistics/8 (finding; keep todo until the transport gap is fixed,
or delete relying on the strict-xfail citation - director's call).

### Findings

- C_technology/fleet-logistics/8: the PAX Fleet Logistics ACTION (`fleet_logistics_pax` in
  `src/core/hooks/technologies_pax.py`) moves only the named ship via
  `direct_move.apply_moves(..., fighters_free=True)` with a single-ship moves dict; its form
  (`fleet_logistics_pax_inputs`) offers no cargo choice, so a carrier cannot transport
  fighters/ground forces with the ACTION. Test
  `test_pax_fleet_logistics_moved_ship_transports_cargo` asserts 2 fighters carried and is
  `xfail(strict=True, reason="FL ACTION form/effect moves only the named ship; no cargo ...")`.
  No code fix made (out of this ticket's test-only scope as instructed); director to ticket it.
- C_technology/space-dock-ii/1 wording: "two docks exempt up to six fighters" is the official
  number (3/dock); in PAX /5 sets 4/dock, so two PAX docks exempt 8. Test asserts the
  mechanism/per-dock scaling under PAX and not the literal six.

### Anti-vacuity

No production code was changed (test-only ticket), so instead of reverting a production hunk
I broke assertions in my own test file, ran, restored (edit tool only; no git):
- test_pax_space_dock_two_production_and_fighters: expected value 9->8 ->
  `AssertionError: assert 9 == 8` at tests/test_pax_tech_faction.py:1613. Restored to 9, green.
- test_pax_fleet_logistics_action_rules: cruiser cost 1->2 ->
  `AssertionError: assert 1 == 2` at tests/test_pax_tech_faction.py:1419. Restored to 1, green.
- FL/8 cargo test is strict-xfail: it fails for real (fighters stay behind), proving the gap.

### QA

- `uv run pytest -q tests/test_pax_tech_faction.py tests/test_pax_ruling_coverage.py`
  -> 68 passed, 1 xfailed (20s). Note: the coverage guard passes already because statuses
  still carry the ids; after the orchestrator deletes them, citations keep it green.
- `uv run ruff check tests/test_pax_tech_faction.py` -> no issues.
- `uv run mypy tests/test_pax_tech_faction.py` -> success, no issues.
- Skipped: full suite / frontend / engine tests (ticket scope is this one test file).
- Open questions: none.

