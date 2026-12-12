---
id: T-0388
title: PAX rulings W3-TE-2: C_technology assault-cannon ... integrated-economy get tests (37 todo points)
status: done
owner: builder
scope: backend
created: 2026-12-12
---

## Goal

Every in-force PAX ruling point of `docs/rules_pax/C_technology.md`, headings `assault-cannon` ... `integrated-economy` (incl. Integrated Economy - user ruling: controlled planet only; `test_pax_integrated_economy_ground_force_needs_a_planet_you_control_there` gets its `@pax_ruling`), that is still `todo` is proven by a test that asserts the point (or by a flow scenario), so the PAX corpus has no untested rules left in this range. About 37 points.

## Context

- Source: `docs/audit/full_app_review_2026-12-11/wave3_pax_todo.md` (partition of the 1,057 `todo` points; slice W3-TE-2 in the table at `:155-189`;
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
- Depends on: T-0354.

## Steps

1. `tests/test_pax_tech_generic_b.py` - tests with `@pax_ruling` for every `todo` point of the range (or `covered-by-flow`
   proposals naming an existing flow test).
2. `## Result` - table: point id | test | new/existing | notes; findings; `not-engine` proposals.

## Done when

- Every `todo` point of the range is cited by a body-checked test, proposed as `covered-by-flow` /
  `not-engine`, or listed as a finding with an `xfail(strict=True)` test.
- After the orchestrator's status-file edit, `tests/test_pax_ruling_coverage.py` is green.

## QA

```bash
uv run pytest -q tests/test_pax_tech_generic_b.py tests/test_pax_ruling_coverage.py
uv run ruff check tests/test_pax_tech_generic_b.py
uv run mypy tests/test_pax_tech_generic_b.py
```

## Out of scope

- `tests/pax_rulings_status.json` (the orchestrator edits it); other headings; frontend.

## Result

Recount: 37 `todo` points in `C_technology/assault-cannon` ... `integrated-economy`
(`integrated-economy/5` was already `covered-by-flow`). All 37 are now cited by a
body-checked `@pax_ruling` test in `tests/test_pax_tech_generic_b.py` (verified against
`marked_ids()` before the status-file edit: 0 unmarked). The orchestrator deletes these
37 `todo` entries from `tests/pax_rulings_status.json` at commit.

| id | test (in tests/test_pax_tech_generic_b.py) | new/existing |
|---|---|---|
| assault-cannon/1 | test_pax_assault_cannon_destruction_is_mandatory | new |
| assault-cannon/2 | test_pax_assault_cannon_needs_three_ships_when_it_resolves | new |
| assault-cannon/3 | test_pax_assault_cannon_sustain_cannot_save_the_ship | new |
| assault-cannon/4 | test_pax_assault_cannon_ship_added_at_the_start_reaches_three | new |
| assault-cannon/5 | test_pax_assault_cannon_round_clause_is_optional_and_typed | new |
| assault-cannon/6 | test_pax_assault_cannon_rolls_bonus_dice_twice (+ xfail galvanized, see Findings) | new |
| gravity-drive/1 | test_pax_gravity_drive_stacks_with_flank_speed | new |
| gravity-drive/2 | test_pax_gravity_drive_using_the_plus_one_exhausts | new |
| gravity-drive/3 | test_pax_gravity_drive_ready_after_an_anomaly_route | new |
| transit-diodes/1 | test_pax_transit_diodes_first_clause_sources_and_destinations | new |
| transit-diodes/2 | test_pax_transit_diodes_first_clause_sources_and_destinations | new |
| transit-diodes/3 | test_pax_transit_diodes_combat_clause_moves_all_ground_forces | new |
| transit-diodes/4 | test_pax_transit_diodes_combat_clause_moves_all_ground_forces | new |
| transit-diodes/5 | test_pax_transit_diodes_leaving_the_planet_loses_the_combat | new |
| scanlink-drone-network/1 | test_pax_scanlink_needs_the_unit_on_the_planet_at_activation | new |
| scanlink-drone-network/2 | test_pax_scanlink_extra_draw_same_deck_and_planet_structures | new |
| scanlink-drone-network/3 | test_pax_scanlink_keeps_the_card_ready_with_distant_suns | existing (decorated) |
| psychoarchaeology/1 | test_pax_psychoarchaeology_two_specialties_skip_both_prerequisites | new |
| psychoarchaeology/2 | test_pax_psychoarchaeology_specialties_work_on_exhausted_planets | new |
| psychoarchaeology/3 | test_pax_psychoarchaeology_respects_the_prerequisite_limit; test_pax_psychoarchaeology_counts_a_second_matching_specialty; test_pax_psychoarchaeology_second_clause_needs_a_ready_planet | existing (decorated) + new |
| psychoarchaeology/4 | test_pax_psychoarchaeology_use_counts_as_using_the_specialty | new |
| psychoarchaeology/5 | test_pax_psychoarchaeology_offers_an_already_ready_technology | new |
| predictive-intelligence/1 | test_pax_predictive_cannot_cast_extra_votes_while_exhausted | new |
| predictive-intelligence/2 | test_pax_predictive_counts_structures_on_the_whole_board | new |
| predictive-intelligence/3 | test_pax_predictive_votes_are_structures_and_ready_on_a_win; test_pax_predictive_stays_exhausted_on_a_losing_outcome | existing (decorated) |
| dacxive-animators/1 | test_pax_dacxive_any_infantry_destruction_counts_mech_does_not; test_pax_dacxive_ignores_another_players_infantry | new + existing (decorated) |
| dacxive-animators/2 | test_pax_dacxive_resolves_once_per_planet_in_an_action; test_pax_dacxive_win_clause_shares_the_planet_limit; test_pax_dacxive_limit_is_keyed_by_planet_and_action | existing (decorated) + new |
| dacxive-animators/3 | test_pax_dacxive_places_on_a_planet_you_do_not_control | new |
| sling-relay/1 | test_pax_sling_relay_paid_and_cannot_be_used_without_producing | new |
| sling-relay/2 | test_pax_sling_relay_adjacent_legality_and_blockade | new |
| sling-relay/3 | test_pax_sling_relay_adjacent_cost_is_twice_the_printed_cost | new |
| integrated-economy/1 | test_pax_integrated_economy_produced_units_are_paid_for | new |
| integrated-economy/2 | test_pax_integrated_economy_discount_does_not_change_the_printed_cost | new |
| integrated-economy/3 | test_pax_integrated_economy_action_is_regular_production_for_sarween | new |
| integrated-economy/4 | test_pax_integrated_economy_action_token_from_strategy_pool_home_only | new |
| integrated-economy/6 | test_pax_integrated_economy_adjacent_ship_respects_the_blockade | existing (decorated) |
| integrated-economy/7 | test_pax_integrated_economy_ground_force_needs_a_planet_you_control_there; test_pax_integrated_economy_ship_alone_where_a_ground_force_cannot_go | existing (decorated) + new |

### Production fixes (local to the component hooks, src/core/hooks/technologies_pax.py)

- Assault Cannon round clause did not double bonus dice (point 6): the extra-dice hook
  returned only the base die count and `combat.bonus_dice` had no assault hook. Fixed:
  `assault_round_extra_dice` now also matches other effects' extra dice (sum of the other
  MODIFY hooks via `hooks_at`, excluding its own source - the same pattern as
  `_other_extra_draw_permit`), and a new `assault_round_bonus_dice` hook on
  `POINT_COMBAT_BONUS_DICE` doubles the group's bonus dice.
- Psychoarchaeology PAX ability filtered out already-readied technologies (point 5).
  Fixed in `_pa_targets`: ready technologies are offered (readying then does nothing),
  except Psychoarchaeology itself, which is exhausted as the cost and must never be its
  own target (that would un-exhaust it for free).

### Findings

- `assault-cannon/6` galvanized die: `test_pax_assault_cannon_galvanized_die_not_doubled_yet` (renamed by T-0408; now asserts the doubling)
  is `xfail(strict=True)`. A galvanized unit's extra die is added in
  `battle_units.CombatUnit.total_dice` outside the hook points, so the round doubling
  cannot reach it from the component hook (and a per-unit extra would miscount mixed
  groups). Fix belongs in `battle_units` (count the assault effect when building the
  group), which is beyond this ticket's local-hook rule.

### Anti-vacuity

- `test_pax_assault_cannon_rolls_bonus_dice_twice`: with the bonus hook temporarily
  disabled (edit, restored after), failed with `assert 1 == 2` on `unit.bonus_dice`
  (test_pax_tech_generic_b.py:2512); green again after restore (2 passed with the
  Psychoarchaeology test below).
- `test_pax_psychoarchaeology_offers_an_already_ready_technology`: with the
  exhausted-only filter temporarily restored (edit, restored after), failed with
  `assert 'wellon|sdn' in []` (:2892); green again after restore.
- The remaining new tests pin pre-existing behaviour (no production change to revert);
  the galvanized test stays red by design (`xfail(strict=True)`).

### QA

- `uv run pytest -q tests/test_pax_tech_generic_b.py tests/test_pax_ruling_coverage.py`
  -> 111 passed, 1 xfailed.
- `uv run ruff check tests/test_pax_tech_generic_b.py src/core/hooks/technologies_pax.py` -> clean.
- `uv run mypy tests/test_pax_tech_generic_b.py src/core/hooks/technologies_pax.py` -> clean.
- Neighbours (hook changes): `uv run pytest -q tests/test_technologies_combat.py
  tests/test_technologies_actions.py tests/test_technologies_passive.py
  tests/rulings_general/test_rulings_technology.py tests/test_production.py tests/test_battle.py`
  -> 172 passed; plus `tests/test_pax_tech_generic_a.py` green in a combined run
  (181 passed, 1 xfailed with the file above and the coverage guard).
- Skipped: full suite (parallel builders' uncommitted work in tree; targeted scope per ticket).

Changed files: `tests/test_pax_tech_generic_b.py`, `src/core/hooks/technologies_pax.py`,
this ticket. `tests/pax_rulings_status.json` untouched (orchestrator edits it).

### Attempt 2

Reviewer CHANGES_REQUESTED addressed item by item:

- BLOCKER (own hunk): `tests/test_pax_literal_guard.py` ledger `_pa_targets`:
  `"pa": ("registration", 2)` -> `("registration", 3)` (the `_pa_targets` self-exclusion
  load from attempt 1's Psychoarchaeology fix). Guard reproduced red before the edit -
  `FAILED test_every_occurrence_is_classified_with_its_count`: `_pa_targets 'pa' expected
  x2, found x3` - and is green after.
- SHOULD_FIX doc contradiction: `docs/rules_pax/C_technology.md:173` (one line) no longer
  requires "an exhausted technology of the matching colour"; it now says the ability
  "readies any technology you own of the matching colour, exhausted or already readied",
  matching the point at `:177` and the card text (`assets/data/technologies/black_spectrum.json`
  bsp_pa: "ready 1 technology you own of a matching color" - no exhaustion required).
- NIT `test_pax_assault_cannon_sustain_cannot_save_the_ship`: the `if offers_now:` guard is
  gone; the test now asserts the mandatory offer exists (`next(...)` + `offer.mandatory`)
  and answers it. Because a single-type victim is auto-resolved inside `start_combat`
  (probe: with only `dreadnought: 2` the only pending offer was `Assault Cannon: roll
  twice` for p1, the ship already destroyed), the victim now also has a cruiser so the
  mandatory offer stays pending; the chosen dreadnought is destroyed, the cruiser is
  untouched, and no damage is recorded.
- NIT `test_pax_assault_cannon_needs_three_ships_when_it_resolves`: reachable in the
  harness, so rewritten to distinguish check-at-start from check-at-resolution - p1 starts
  with 3 cruisers (+ 3 fighters, which must not count), the mandatory offer appears; one
  cruiser is then lost before answering (down to two non-fighters) and `accept_offer`
  lapses with nothing destroyed and no Assault Cannon offer pending. A start-only check
  would destroy the chosen ship here.

#### Anti-vacuity (attempt 2)

- Needs-three: temporarily disabled the condition re-check in
  `src/core/triggers.py::_mandatory_lapse_reason` (edit only; no git commands), then
  `uv run pytest -q tests/test_pax_tech_generic_b.py -k assault_cannon_needs_three`
  FAILED: `AssertionError: assert {'cruiser': 1} == {'cruiser': 1, 'destroyer': 1}` at
  `tests/test_pax_tech_generic_b.py:2405` (the destroyer was destroyed - the start-only
  behaviour the ruling forbids). Restored the hunk by edit (`git diff` on the file is
  empty) and reran both assault tests: 2 passed.
- Sustain: the new offer assertion is load-bearing - in the old single-type-victim setup
  no exact-label `Assault Cannon` offer is pending after `start_combat` (auto-resolved;
  see probe above), so `next(...)` would fail there.
- Ledger: red before / green after, quoted above.

#### QA (attempt 2)

- `uv run pytest -q tests/test_pax_tech_generic_b.py tests/test_pax_ruling_coverage.py
  tests/test_pax_literal_guard.py` -> 123 passed, 1 xfailed.
- `uv run ruff check tests/test_pax_tech_generic_b.py tests/test_pax_literal_guard.py`
  -> clean.
- `uv run mypy tests/test_pax_tech_generic_b.py tests/test_pax_literal_guard.py` -> clean.
- Skipped: full suite (parallel builders' uncommitted work in tree; targeted scope).

Changed files (attempt 2): `tests/test_pax_tech_generic_b.py`,
`tests/test_pax_literal_guard.py`, `docs/rules_pax/C_technology.md` (one line), this
ticket. No `src/` diff (the temporary anti-vacuity edit was restored).
`tests/pax_rulings_status.json` untouched. Observation left untouched per scope:
`src/core/hooks/technologies_pax.py:1092` still says "matching exhausted technology" in
a docstring.
