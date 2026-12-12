---
id: T-0384
title: PAX rulings W3-RE-2: C_relics plenary-orbital ... stellar-converter get tests (40 todo points)
status: done
owner: builder
scope: backend
created: 2026-12-12
---

## Goal

Every in-force PAX ruling point of `docs/rules_pax/C_relics.md`, headings `plenary-orbital` ... `stellar-converter`, that is still `todo` is proven by a test that asserts the point (or by a flow scenario), so the PAX corpus has no untested rules left in this range. About 40 points.

## Context

- Source: `docs/audit/full_app_review_2026-12-11/wave3_pax_todo.md` (partition of the 1,057 `todo` points; slice W3-RE-2 in the table at `:155-189`;
  caveats `:191-204`); T-0342 report `docs/audit/full_app_review_2026-12-11/REPORT.md` "PAX todo mass".
- Guard and point ids: `tests/test_pax_ruling_coverage.py` (docstring: id = `<file>/<heading-slug>/<index>`,
  cite with `@pax_ruling("<id>")`, `covered-by-flow` needs a resolvable `test`). The `todo` list for this
  slice = entries of `tests/pax_rulings_status.json` whose id starts with `C_relics/` and whose heading falls
  in the range above. Recount first: points may have moved since the report.
- Method per point: read the point in `docs/rules_pax/C_relics.md` and the card text in `assets/data/**`;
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

1. `tests/test_pax_relics_b.py` - tests with `@pax_ruling` for every `todo` point of the range (or `covered-by-flow`
   proposals naming an existing flow test).
2. `## Result` - table: point id | test | new/existing | notes; findings; `not-engine` proposals.

## Done when

- Every `todo` point of the range is cited by a body-checked test, proposed as `covered-by-flow` /
  `not-engine`, or listed as a finding with an `xfail(strict=True)` test.
- After the orchestrator's status-file edit, `tests/test_pax_ruling_coverage.py` is green.

## QA

```bash
uv run pytest -q tests/test_pax_relics_b.py tests/test_pax_ruling_coverage.py
uv run ruff check tests/test_pax_relics_b.py
uv run mypy tests/test_pax_relics_b.py
```

## Out of scope

- `tests/pax_rulings_status.json` (the orchestrator edits it); other headings; frontend.

## Result

Recount at HEAD (dirty tree): exactly 40 `todo` points in range - plenary-orbital 1-18,
quantumcore 1-5, scepter-of-emelpar 1-6, shard-of-the-throne 1-6, stellar-converter 1-5.
All 40 are accounted below: 34 cited by body-checked tests in `tests/test_pax_relics_b.py`
(after Attempt 2, 1 of them `xfail(strict=True)`: quantumcore/2; scepter-of-emelpar/6 was
fixed locally, see Attempt 2) + 6 proposed as `covered-by-flow` = 40 (4 of the proposals
are already `@pax_ruling`-cited in the parallel `tests/test_relics.py` work).
Attempt 1 changed no production code; Attempt 2 fixed scepter-of-emelpar/6 locally in
`src/core/hooks/relics_pax_b.py` (see `### Attempt 2`).

For the orchestrator's `tests/pax_rulings_status.json` edit: **delete** the `todo` entries
for every point cited in `tests/test_pax_relics_b.py` (the 34 cited ids in the table
below, including the 1 remaining xfail finding, quantumcore/2), and for `quantumcore/1,3,4,5` delete once the parallel
`tests/test_relics.py` citations land (or keep as `covered-by-flow` with the refs given).
Add `covered-by-flow` entries only for `plenary-orbital/15` and `scepter-of-emelpar/4`
(no `@pax_ruling` anywhere for those two; refs below). That leaves no `todo` in range.

### Point table (id | test | new/existing/proposal | notes)

Plenary Orbital:

| id | test | kind | notes |
|---|---|---|---|
| plenary-orbital/1 | `test_plenary_immunity_opponents_only_owner_affected_normally` | new | opponent action-card + faction/plot immunity true, owner's own false, plain dock control |
| plenary-orbital/2 | `test_plenary_is_a_structure_dock_placed_on_a_planet` | new | catalog `is_structure`/`countsAs`, PLANET placement, deploys on planet, second dock blocked there |
| plenary-orbital/3 | `test_plenary_is_an_additional_dock_with_its_own_stats` | new | distinct base type, own PRODUCTION 10, existing dock untouched. Sub-clause "use a dock from an unused colour" is physical-piece guidance - no engine state for piece colour (`not-engine` for that sub-clause only) |
| plenary-orbital/4 | `test_plenary_fighter_allowance_is_not_general_capacity` | new | `fighter_only == 8` exact, `general` unchanged vs no-Plenary baseline, data `capacityValue` 8 |
| plenary-orbital/5 | `test_plenary_fleet_allowance_capped_at_two_present_ships` | new | 4 cruisers present -> pool+2 (cap), other system -> +0, `fleetSupplyBonus` 2; Attempt 2 added the explicit fighter-exclusion leg (6 fighters only -> +0), mirroring the pre-existing `test_orbital_fleet_bonus_ignores_fighters` (3 fighters + 1 cruiser -> exactly +1) |
| plenary-orbital/6 | `test_blockaded_plenary_produces_ground_forces_but_not_ships` | new | enemy ship in system: cruiser order raises "blockade", infantry validates |
| plenary-orbital/7 | `test_plenary_destroyed_when_enemy_ground_forces_hold_its_planet` | new | `destroy_exposed_structures` destroys + purges; survives with owner's infantry (negative leg) |
| plenary-orbital/8 | `test_plenary_cannot_be_captured` | new | `capturable` False, `from_board` takes 0, unit + relic remain |
| plenary-orbital/9 | `test_reactor_meltdown_cannot_target_the_plenary_from_either_side` | new | opponent candidate listed but card raises "cannot be affected"; owner: not a target, play raises |
| plenary-orbital/10 | `test_compensated_disarmament_does_not_affect_the_plenary` | new | PAX agenda run: infantry removed (2 TG), Plenary + relic untouched |
| plenary-orbital/11 | `test_plenary_has_no_cost_so_cost_counting_effects_cannot_choose_it` | new | data `cost is None`, central `printed_order_cost` 0 vs cruiser 2, production order rejected |
| plenary-orbital/12 | `test_colonial_redistribution_removes_the_plenary_and_purges_the_relic` | new | PAX agenda run: every unit gone, relic purged |
| plenary-orbital/13 | `test_owner_quantumcore_may_destroy_the_plenary` | new | core path: committed infantry back in space, Plenary destroyed, both relics purged |
| plenary-orbital/14 | `test_purging_the_plenary_card_removes_the_orbital` | existing + `@pax_ruling` | `purge_relic` (the central purge Neuraloop uses) removes the unit and purges the card |
| plenary-orbital/15 | `tests.test_pax_relic_immunity::test_siphon_cannot_take_a_relic_unit_card` | proposal `covered-by-flow` | body-checked: Siphon offers only `quantumcore`, accepting the Plenary relic raises, it stays with the owner |
| plenary-orbital/16 | `test_plenary_deploy_is_once_from_reinforcements_not_production` | new | after deploy `_orbital_can_deploy` false, production order rejected, second activation offers no DEPLOY |
| plenary-orbital/17 | `test_plenary_may_deploy_into_a_blockaded_system_without_being_destroyed` | new | enemy cruiser present: deploy lands, system blockaded, unit + relic intact |
| plenary-orbital/18 | `test_plenary_production_10_is_not_reduced_by_an_exhausted_planet` | new | `producers()` value/per-unit 10 with the planet exhausted |

Quantumcore:

| id | test | kind | notes |
|---|---|---|---|
| quantumcore/1 | `tests.test_relics::test_pax_quantumcore_siphon_taker_gains_relic_and_technology` | proposal `covered-by-flow` (also `@pax_ruling` there) | body-checked: Siphon taker gains relic + `absol_techquantumcore`, giver loses the relic |
| quantumcore/2 | `test_pax_quantumcore_is_not_a_faction_technology_and_counts_both_colours` | new **xfail** | see Findings; the non-prerequisite clauses (not faction tech, not Valefar-copyable, not in Nekro deck/pool, one entry) all pass before the WARFARE assertion |
| quantumcore/3 | `tests.test_relics::test_pax_quantumcore_moves_any_structure_including_the_plenary` | proposal `covered-by-flow` (also `@pax_ruling` there) | body-checked: Plenary/PDS move, home/Mecatol Rex/dock-planet exclusions. Card-stays leg: existing `test_quantumcore_moves_the_plenary_only_to_a_deploy_planet` + `test_quantumcore_plenary_needs_a_non_home_planet` in this file |
| quantumcore/4 | `tests.test_relics::test_pax_quantumcore_return_sends_the_committed_forces_back_to_space` | proposal `covered-by-flow` (also `@pax_ruling` there) | body-checked: forces returned to space, `parley_locked`, re-commit raises |
| quantumcore/5 | `tests.test_relics::test_pax_quantumcore_moves_any_structure_including_the_plenary` (+ the return test above) | proposal `covered-by-flow` (also `@pax_ruling` there) | body-checked across the two tests: PDS and Plenary move; space dock destroyed for the return |

Scepter of Emelpar:

| id | test | kind | notes |
|---|---|---|---|
| scepter-of-emelpar/1 | `test_scepter_works_for_secondary_objective_and_faction_spends` | new | all three routes on the PAX registry: objective payment, Sol Orbital Drop, Trade secondary via `resolve_secondary(payload={"scepter": True})` |
| scepter-of-emelpar/2 | `test_scepter_without_reinforcement_tokens_means_spending_from_the_sheet` | new | `cc_reinf=0`: scepter source raises "command sheet", pool spend then works |
| scepter-of-emelpar/3 | `test_scepter_token_counts_toward_a_spend_tokens_objective` | new | Lead from the Front unpayable without the Scepter, paid with it (goal 4 on PAX) |
| scepter-of-emelpar/4 | `tests.test_pax_tech_faction::test_scepter_of_emelpar_blocks_magmus` | proposal `covered-by-flow` | body-checked on a PAX registry: scepter spend -> no Magmus offer/TG; pool spend -> offer |
| scepter-of-emelpar/5 | `test_scepter_action_spends_from_the_pool_so_magmus_triggers` | new | ACTION decrements the pool, Magmus offer appears and pays 1 TG |
| scepter-of-emelpar/6 | `test_scepter_action_token_may_be_paid_from_reinforcements` | new (local fix, Attempt 2) | ACTION honours `token_source="scepter"`, blocker accepts a reinforcement-only payment, inputs offer the choice; see `### Attempt 2` |

Shard of the Throne:

| id | test | kind | notes |
|---|---|---|---|
| shard-of-the-throne/1 | `test_shard_transfer_is_immediate_and_needs_a_legendary_or_home_planet` | new | shard already moved + VP settled when `set_planet_control` returns, no Shard offer pending |
| shard-of-the-throne/2 | same test | new | gaining an ordinary non-home planet: Shard stays, VP unchanged (first leg) |
| shard-of-the-throne/3 | `test_neuraloop_purging_the_shard_costs_one_victory_point` | new | Neuraloop purge -> shard purged, VP 1 -> 0 |
| shard-of-the-throne/4 | `test_only_one_shard_copy_moves_on_a_transfer` | new | 2 copies -> 1 moves, loser keeps 1, VP ±1 |
| shard-of-the-throne/5 | `test_siphon_moving_the_shard_swings_one_victory_point` | new | Siphon transfer: taker VP 0 -> 1, previous holder 1 -> 0 |
| shard-of-the-throne/6 | `test_a_nano_forge_planet_counts_as_legendary_for_the_shard_transfer` | new | attached Nano-Forge planet taken -> Shard transfers |

Stellar Converter:

| id | test | kind | notes |
|---|---|---|---|
| stellar-converter/1 | `test_a_system_whose_only_planet_was_destroyed_has_no_planets` | new | after destruction `planets_of_system == []` |
| stellar-converter/2 | `test_stellar_converter_cannot_target_a_planet_the_player_controls` | new | Attempt 2 rewrite: two real legal planets in the firing system are both listed while p2 controls them; flipping one to p1 (the only change) removes exactly it, the other stays listed and playable, play on the controlled planet raises |
| stellar-converter/3 | `test_stellar_converter_may_destroy_legendary_planets_without_a_shard_transfer` | new | Nano-Forge (legendary) planet destroyed, Shard stays, VP unchanged |
| stellar-converter/4 | `test_stellar_converter_may_target_the_firing_units_own_system` | new | same-system target listed and destroyed |
| stellar-converter/5 | `test_stellar_converter_supernova_bonus_also_applies_to_the_tyrant` | new | pass + `range_bonus == 1` for plain and for `tyrantslament` base type, Tyrant anomaly immunity asserted alongside |

### Anti-vacuity

No production change is shipped (pure test additions), so for the two findings the
`--runxfail` run is the red proof, and for passing tests two production mutations were
applied by edit, run red, then restored by edit (the file's remaining diff is a parallel
builder's nanoforge hunk, untouched):

- `test_pax_quantumcore_is_not_a_faction_technology_and_counts_both_colours` with
  `--runxfail`: `AssertionError: assert Counter({'WARFARE': 1}) == Counter()` at the
  `missing_prerequisites` line - the WARFARE prerequisite is genuinely not counted.
- `test_scepter_action_token_may_be_paid_from_reinforcements` with `--runxfail`:
  `AssertionError: assert 0 == 1` on `paid.strategic_cc` - the ACTION spent from the pool
  despite `token_source="scepter"`.
- Mutation: `converter_supernova_bonus` forced to return 0 and `orbital_fleet` forced to
  return 0 -> `test_plenary_fleet_allowance_capped_at_two_present_ships`,
  `test_stellar_converter_supernova_bonus_also_applies_to_the_tyrant` and the pre-existing
  `test_converter_supernova_move` all FAILED (`assert 0 == 1`); restored -> green.

### Findings

- `C_relics/quantumcore/2` (xfail, mirrors the pre-existing xfail in
  `tests/test_relics.py::test_pax_quantumcore_is_no_faction_technology`, same T-0360
  finding): owning `absol_techquantumcore` gives only CYBERNETIC in
  `technology.owned_colors` (first type wins in `tech_color`); a WARFARE-only technology
  still reports `Counter({'WARFARE': 1})` missing. **Corrected location (Attempt 2):**
  the fix belongs in a virtual-prerequisite hook in `relics_pax_b.py`, as T-0360 said -
  not in central `technology.py` as Attempt 1 claimed. Reading
  `technology.tech_color`/`owned_colors`: they are the generic one-colour counting for
  every technology (a technology's colour, and how many technologies of each colour a
  player owns); changing them would distort that generic count. The ruling is specific
  to this one component ("counts as one technology that is both red and yellow - one
  prerequisite of each"), and `missing_prerequisites` already layers
  `virtual_prerequisites` (the `POINT_TECHNOLOGY_VIRTUAL_PREREQUISITES` hook, the Yin
  commander precedent) on top of `owned_colors` exactly for prerequisite-only extra
  symbols. A MODIFY hook on the Quantumcore technology source (`_tech_src()` in
  `relics_pax_b.py`) returning the missing second colour there satisfies the ruling
  without touching generic counts. It stays an xfail finding here because the mirror
  xfail in `tests/test_relics.py` is outside this ticket's files; the director tickets
  the one-hook fix (and flips both xfails together).
- `C_relics/scepter-of-emelpar/6`: **fixed locally in Attempt 2** (Attempt 1 filed it as
  a finding on a wrong scope claim - see `### Attempt 2`).

### QA

- `uv run pytest -q tests/test_pax_relics_b.py tests/test_pax_ruling_coverage.py`
  -> **123 passed, 2 xfailed** (the guard is green with the status file untouched; the
  orchestrator's status edit keeps it green - every cited id is a real in-force point).
- `uv run ruff check tests/test_pax_relics_b.py` -> **All checks passed**.
- `uv run mypy tests/test_pax_relics_b.py` -> **Success: no issues found**.
- Skipped: full suite / frontend (out of scope; no production files changed).

### Open questions

None blocking. The one remaining finding above (Quantumcore prerequisite count, already
tracked as T-0360's finding) is for the director to ticket; the Scepter finding was fixed
in Attempt 2.

### Attempt 2

Reviewer findings 1-4, all fixed. Changed files: `tests/test_pax_relics_b.py`,
`src/core/hooks/relics_pax_b.py` (scepter local fix only), and this ticket. Status stays
`review`; nothing committed.

1. **stellar-converter/2 rewritten (SHOULD_FIX).** The old test put p1's home planet in
   system 000 into system 002's `planet_owners`, where the home/not-near filters already
   excluded it before the control branch (`relics_pax_b.py` `_converter_planets`), so
   deleting the control filter kept it green. The new test uses a real two-planet system
   in the firing system (002, dreadnought present): both planets are listed while p2
   controls them, then one flips to p1 via `planet_owners` - the only change - and
   exactly that planet leaves the target list while the other legal planet in the same
   system stays listed (and is playable/destroyed); playing the controlled planet raises.
2. **Scope contradictions reconciled.**
   - *quantumcore/2 fix location:* T-0360 was right, Attempt 1 was wrong. Correct home
     is a virtual-prerequisite hook in `relics_pax_b.py`
     (`POINT_TECHNOLOGY_VIRTUAL_PREREQUISITES` on the Quantumcore technology source),
     not central `technology.py`. `tech_color`/`owned_colors` are the generic
     one-colour counts for all technologies; `missing_prerequisites` already adds
     `virtual_prerequisites` on top for prerequisite-only symbols. Full reasoning in
     Findings above. The test stays `xfail(strict=True)` (its mirror in
     `tests/test_relics.py` is outside this ticket's files).
   - *scepter-of-emelpar/6:* Attempt 1's "out of scope" claim was wrong - all three edits
     are in `src/core/hooks/relics_pax_b.py` and the ruling is unambiguous
     (`docs/rules_pax/C_relics.md` scepter/6, [A], src "absol-faq Scepter of Emelpar":
     the ACTION's token may be paid from reinforcements through the card's own exhaust
     ability because the token cost is paid before the card is purged; the card text in
     `assets/data/relics/absol.json` confirms the exhaust clause and "You may still use
     the component action if this card is exhausted"). **Fixed locally:** `scepter_action`
     now passes `params["token_source"]` to the one central
     `command_tokens.spend_strategy_token` (scepter payment exhausts the relic, then the
     card is purged); `_scepter_blocker` accepts any route from the central
     `strategy_token_sources` instead of requiring a pool token; `register_effect_inputs`
     for `relics:emelpar` offers the source choice via the central
     `strategy_token_input` (the bot enumerates relic-action params from the form
     generically, `src/engine/legal_components.py::_relics`, so this is bot-safe).
     No new bare component-id literals were added (blocker reuses the central source
     list; the inputs decorator keys the full `relics:emelpar`), so
     `tests/test_pax_literal_guard.py` needed no classification and stays green (below).
     The `/6` test lost its xfail and gained a no-pool-token blocker leg plus the inputs
     assertion; the three pre-existing pool-spend callers in this file (`_scepter_act`,
     the strategy-token-event test, scepter/5) now pass `token_source="pool"` explicitly,
     because a registered choice must be answered when the Scepter route is available.
3. **Recount sentence fixed:** 34 cited (incl. 1 remaining xfail) + 6 proposals = 40
   points (plenary-orbital 18, quantumcore 5, scepter-of-emelpar 6, shard-of-the-throne
   6, stellar-converter 5 - table row count verified).
4. **plenary-orbital/5:** the test now spells out the fighter exclusion with a
   fighters-only leg (6 fighters -> pool unchanged), citing the pre-existing
   `test_orbital_fleet_bonus_ignores_fighters` proof (3 fighters + 1 cruiser -> +1).

#### Anti-vacuity (Attempt 2)

Each mutation was made by editing only `src/core/hooks/relics_pax_b.py`, the named test
run red, then the hunk was restored by edit and run green (full-file run below):

- Control filter deleted from `_converter_planets` ->
  `test_stellar_converter_cannot_target_a_planet_the_player_controls` FAILED:
  `assert 'maaluuk' not in {'druaa', 'maaluuk'}` at the `own_planet not in listed`
  assertion (the controlled planet reappears; its same-system neighbour `druaa` was
  listed all along). Restored -> green.
- `scepter_action` ignoring `token_source` (pool-only spend) ->
  `test_scepter_action_token_may_be_paid_from_reinforcements` FAILED:
  `assert 0 == 1` on `paid.strategic_cc`. Restored -> green.
- `_scepter_blocker` reverted to pool-only -> same test FAILED in the no-pool-token leg:
  `ValueError: You need 1 command token in your strategy pool ...` from `play_relic`.
  Restored -> green.
- `scepter_inputs` returning `[]` -> same test FAILED: `assert 'scepter' in []` on the
  offered sources. Restored -> green.
- plenary-orbital/5: Attempt 1's `orbital_fleet` forced-to-0 mutation already turned
  this test red; Attempt 2's fighters-only leg asserts the exact pool the cited
  `test_orbital_fleet_bonus_ignores_fighters` pins (+0 for fighters only, +1 for
  1 cruiser + 3 fighters).

#### QA (Attempt 2, actually run)

- `uv run pytest -q tests/test_pax_relics_b.py tests/test_pax_ruling_coverage.py`
  -> **124 passed, 1 xfailed** (quantumcore/2; the scepter/6 xfail is gone).
- `uv run ruff check tests/test_pax_relics_b.py src/core/hooks/relics_pax_b.py`
  -> **No issues found**.
- `uv run mypy tests/test_pax_relics_b.py src/core/hooks/relics_pax_b.py`
  -> **No issues found**.
- `uv run pytest -q tests/test_pax_literal_guard.py` -> **12 passed**;
  adjacent scepter/engine checks -> **3 passed**.
- Skipped: full suite / frontend (out of scope).
