---
id: T-0374
title: PAX rulings W3-LE-1: C_leaders leaders ... dirzuga-rophal get tests (40 todo points)
status: done
owner: builder
scope: backend
created: 2026-12-12
---

## Goal

Every in-force PAX ruling point of `docs/rules_pax/C_leaders.md`, headings `leaders` ... `dirzuga-rophal`, that is still `todo` is proven by a test that asserts the point (or by a flow scenario), so the PAX corpus has no untested rules left in this range. About 40 points.

## Context

- Source: `docs/audit/full_app_review_2026-12-11/wave3_pax_todo.md` (partition of the 1,057 `todo` points; slice W3-LE-1 in the table at `:155-189`;
  caveats `:191-204`); T-0342 report `docs/audit/full_app_review_2026-12-11/REPORT.md` "PAX todo mass".
- Guard and point ids: `tests/test_pax_ruling_coverage.py` (docstring: id = `<file>/<heading-slug>/<index>`,
  cite with `@pax_ruling("<id>")`, `covered-by-flow` needs a resolvable `test`). The `todo` list for this
  slice = entries of `tests/pax_rulings_status.json` whose id starts with `C_leaders/` and whose heading falls
  in the range above. Recount first: points may have moved since the report.
- Method per point: read the point in `docs/rules_pax/C_leaders.md` and the card text in `assets/data/**`;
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

1. `tests/test_pax_leaders_a.py` - tests with `@pax_ruling` for every `todo` point of the range (or `covered-by-flow`
   proposals naming an existing flow test).
2. `## Result` - table: point id | test | new/existing | notes; findings; `not-engine` proposals.

## Done when

- Every `todo` point of the range is cited by a body-checked test, proposed as `covered-by-flow` /
  `not-engine`, or listed as a finding with an `xfail(strict=True)` test.
- After the orchestrator's status-file edit, `tests/test_pax_ruling_coverage.py` is green.

## QA

```bash
uv run pytest -q tests/test_pax_leaders_a.py tests/test_pax_ruling_coverage.py
uv run ruff check tests/test_pax_leaders_a.py
uv run mypy tests/test_pax_leaders_a.py
```

## Out of scope

- `tests/pax_rulings_status.json` (the orchestrator edits it); other headings; frontend.

## Result

Changed files: `tests/test_pax_leaders_a.py` (one `PlayerState` import added to the existing
import block, three `@pax_ruling` citations added to pre-existing tests, and a new T-0374 section
with 25 new tests through the real core path on `variants.PAX`), this ticket. No production code
changed (`pax_rulings_status.json` untouched - the table below is for the orchestrator's edit).
`sh-val-harbinger/7` skipped (T-0356), as instructed.

QA (all run in this session):

- `uv run pytest -q tests/test_pax_leaders_a.py tests/test_pax_ruling_coverage.py` -
  **74 passed, 1 xfailed** (42.40s). The guard is green with the status entries still in place;
  after the orchestrator deletes the 40 `todo` entries below it stays green (verified with
  `marked_ids()`: all 40 ids are cited from this file).
- `uv run ruff check tests/test_pax_leaders_a.py` - no issues.
- `uv run mypy tests/test_pax_leaders_a.py` - no issues.

### Anti-vacuity

Three production hooks were temporarily mutated (edit tool only, restored exactly; `git diff`
on `yin.py`/`letnev.py`/`sol.py` is clean afterwards), each targeted test failed, then passed:

- `test_pax_dannel_excludes_legendary_planets`: removing the legendary filter from
  `_pax_dissemination_targets` (`yin.py`) -> `assert 'primor' not in targets` FAILED
  (`'primor'` present); restored -> passed.
- `test_pax_farran_places_two_per_non_fighter_and_pays_per_sustain`: pool `2 * ships` -> `ships`
  (`letnev.py`) -> `assert pool[0].data["tg"] == 4` FAILED (`assert 2 == 4`); restored -> passed.
- `test_evelyn_pax_exhausts_once_and_the_die_lasts_the_combat`: PAX die `Duration.COMBAT` ->
  `Duration.COMBAT_ROUND` (`sol.py`) -> after round-1 END the bonus read 0
  (`assert rules_hooks.modify(...) == 1` FAILED); restored -> passed. (This mutation also exposed
  that the first version of the test never fired round END; the test now fires it, so it is a
  real check of the whole-combat duration.)

### Point table (id -> test; all in tests/test_pax_leaders_a.py, all new unless marked existing)

| Point | Test | Notes |
|---|---|---|
| leaders/1 | test_pax_unlocks_follow_the_printed_pax_condition | Commander: official 4-dreads-anywhere unlocks officially, not in PAX; hero: printed 3-scored condition via refresh |
| leaders/2 | test_pax_alliance_gives_holder_and_owner_the_pax_commander | Locked grants nothing; unlocked: holder + owner both own the PAX commander source; text = BSP entry |
| leaders/3 | test_pax_leader_types_keep_their_ordinary_rules | Agent default readied + ready_all_leaders; commander usage_cost None/pay no-op; hero pay_usage purges |
| i48s/1 | test_i48s_trigger_is_one_destructive_bombardment_roll_in_the_system | Second event of the roll not re-offered; negatives: wrong system, space, count 0, COMMIT phase |
| i48s/2 | test_i48s_takes_both_infantry_from_one_area | Split 1+1 across areas refused; planet pair and space pair both work, other area untouched |
| i48s/3 | test_i48s_bombarding_player_makes_both_decisions | Second offer's player/target is the bomber; declining keeps infantry and token |
| i48s/4 | test_i48s_pax_removes_two_infantry_and_gains_a_token (existing) + test_i48s_pax_offers_without_a_reinforcement_token (existing) | Reinf token -> strategy; none -> chosen pool (tactical) -> strategy |
| 2ram/1 | test_two_ram_pax_does_not_strip_planetary_shield | ignores-shield permit, defender PDS present+active, no strip permit |
| 2ram/2 | test_two_ram_pax_bombardment_cannot_be_prevented | Scar: groups [] locked vs [dreadnought] unlocked; Conventions law: targets [] vs [primor] |
| 2ram/3 | test_two_ram_pax_bonus_needs_planets_at_least_dreadnoughts | 2 planets/2 dreads offers + champion entry; 3 dreads and ground combat: no offer |
| 2ram/5 | (same test) | Planets counted regardless of owner (mixed ownership still counts) |
| 2ram/4 | test_two_ram_pax_extra_die_also_gets_the_plus_one | combat_units champion_dice 2, hits_on-1; battle._dice_bonus == [1, 1] |
| 2ram/6 | test_two_ram_pax_unlock_needs_dreadnoughts_in_four_systems | [4] and [2,1,1] false; [1,1,1,1] true |
| evelyn-delouis/1 | test_evelyn_pax_never_adds_a_bombardment_die | Bonus point applies to ground combat mech; bombardment-kind modify 0; mech+dread bombardment dice unchanged |
| evelyn-delouis/2 | test_evelyn_pax_exhausts_once_and_the_die_lasts_the_combat | Exhausted once; die survives round END; no round-2 offer |
| claire-gibson/4 | test_claire_gibson_pax_defender_extra_transaction | validate_transaction raises off-turn before grant, passes after (even with pair already transacted); attacker gets no offer |
| dannel-of-the-tenth/1 | test_pax_dannel_all_three_on_one_planet_or_split | 3 on one planet; 1+2 split |
| dannel-of-the-tenth/2 | test_pax_dannel_opens_at_commit_and_skips_other_tactical_steps | COMMIT -> GROUND_COMBAT (defended) / ESTABLISH (empty); never BOMBARDMENT - see Findings note on the SCD carve-out |
| dannel-of-the-tenth/3 | test_pax_dannel_commits_every_infantry_before_any_combat | Queue system's infantry already placed pre-combat; orbital infantry untouched and further commits refused |
| dannel-of-the-tenth/4 | test_pax_dannel_indoctrination_and_mech_deploy_in_these_combats | Indoctrination offer in the Dannel combat; mech (DEPLOY) replaces infantry for 3 |
| dannel-of-the-tenth/5 | test_pax_dannel_does_not_activate_the_systems | active_system/tactical_step None, no tokens spent or placed |
| dannel-of-the-tenth/6 | test_pax_dannel_parley_removes_infantry_without_capacity | Parley option offered; no capacity -> removed from board; carrier -> 2 in space |
| dannel-of-the-tenth/7 | test_pax_dannel_mallice_while_nexus_inactive | **xfail(strict=True)** - see Findings |
| dannel-of-the-tenth/8 | test_pax_dannel_excludes_legendary_planets | Primor absent from targets/inputs; committing it raises |
| dannel-of-the-tenth/10 | test_pax_dannel_blocks_other_players_action_cards_not_own | POINT_ACTION_CARDS_FORBIDDEN fires for p2 from the COMMIT window, empty for p1 |
| viscount-unlenn/1 | test_pax_unlenn_extra_die_is_a_mandatory_combat_die | combat_units bonus_dice 1 with printed AFB dice unchanged, champion_afb None |
| viscount-unlenn/2 | (same test) | Bonus is in the grouping with no further decision available (mandatory) |
| viscount-unlenn/3 | test_pax_unlenn_ship_may_belong_to_either_combatant | Inputs list own and opponent ships; own-ship choice applies the die |
| viscount-unlenn/4 | test_pax_unlenn_trade_goods_need_a_hit_and_count_that_type | Hit -> +2 (ships of type in system); no hit -> 0 |
| viscount-unlenn/5 | test_pax_unlenn_trade_goods_go_to_the_ship_owner | Die effect on ship owner, track effect + exhausted card on agent owner, TG to ship owner |
| rear-admiral-farran/1 | test_pax_farran_unlock_waits_for_fleet_excess_removal | Predicate false while over fleet pool, true at pool; no sustain -> no TG (sustain-counts clauses are asserted in the /2 test: flagship and PDS each pay 1, one at a time) |
| rear-admiral-farran/2 | test_pax_farran_places_two_per_non_fighter_and_pays_per_sustain | Pool 4 for carrier+dread (fighters excluded); per-sustain TG moves 1 to the player |
| rear-admiral-farran/3 | test_pax_farran_pool_is_not_the_players_and_leftover_is_discarded | TG 0 until gained; COMBAT END expires the pool, leftover never reaches the player |
| rear-admiral-farran/4 | test_pax_farran_pool_can_run_out_before_the_combat | Pool 2 pays twice; third sustain offers nothing |
| darktalon-treilla/2 | test_pax_darktalon_tokens_chosen_at_round_end_with_refund_live | Unlimited during the round; choice offered with refund effect live; fleet pools credited, card purged |
| darktalon-treilla/3 | test_pax_darktalon_gains_only_the_tokens_available | cc_reinf 1 -> exactly 1 token credited |
| darktalon-treilla/4 | test_darktalon_pays_for_ships_actually_removed (existing) + test_pax_darktalon_pays_only_for_fleet_removals_in_the_window | Removal inside FLEET_POOL window pays per ship; outside pays 0 |
| dirzuga-rophal/1 | test_pax_dirzuga_ship_needs_no_enemy_ships_but_infantry_from_dock_is_fine + test_pax_dirzuga_unit_may_be_taken_from_the_board | Ship blocked by enemy ships, infantry from dock-only production OK; board unit (damaged, sources=) taken undamaged when reinf empty; paid/no-Sarween half in the /3 test |
| dirzuga-rophal/2 | test_pax_dirzuga_trigger_counts_a_scarred_producer | Scarred dock (tile 116) still triggers; produce works for total 1 |
| dirzuga-rophal/3 | test_pax_dirzuga_total_cost_is_one_and_still_paid | order_cost == 1 with Sarween on the sheet; budget drops exactly 1 (TG-forced payment) |

### Findings

- **`dannel-of-the-tenth/7` vs `/8` conflict (xfail, director ruling needed).**
  The PAX card says "non-legendary planets"; `lockedmallice`/`mallice` carry a legendary ability
  in the data (`planet_stats.is_legendary` is True), so `_pax_dissemination_targets` excludes
  Mallice and the commit raises `ValueError`. That satisfies /8 but contradicts /7 ("infantry may
  be committed to Mallice while the wormhole nexus is inactive, and doing so flips the nexus",
  [A] carried from `F_yin`). The two points cannot both hold under the printed PAX text unless
  Mallice is meant as a carve-out. I did not change `yin.py`: the rule text is contradictory, so
  the ticket's local-fix condition ("rule text is unambiguous") is not met. `test_pax_dannel_mallice_while_nexus_inactive`
  is `xfail(strict=True)` asserting the /7 behaviour (commit to `lockedmallice`, tile flips
  `82a -> 82b`). The orchestrator should NOT delete the `dannel-of-the-tenth/7` todo entry until
  the director rules; the other 39 entries can go.
- **`/2` steps wording vs the PAX Space Cannon carve-out.** Point /2 [A] lists only Commit /
  Ground Combat / Establish Control, but on the PAX card a defending PDS adds the Space Cannon
  Defense step between Commit and Ground Combat (already covered as
  `C_leaders/dannel-of-the-tenth/9` by `test_pax_dannel_keeps_space_cannon_defense` in
  `tests/factions/test_flows_yin.py`). The /2 test asserts the component-invasion walk with no
  PDS shooters (COMMIT -> GROUND_COMBAT -> ESTABLISH, never BOMBARDMENT) and notes the carve-out;
  if the director reads /2 absolutely for PAX, it needs rewording, not a code change.
- **Darktalon /2 ordering nuance (noted, not a finding against code).** Firing `ROUND/END` expires
  the Duration.ROUND unlimited effect before the token-choice offer is accepted, so at choice
  time `POINT_FLEET_POOL_UNLIMITED` no longer permits; the credited fleet tokens and the live
  `:pax_refund` effect are what the returning fleet limit then sees in the FLEET_POOL window
  (asserted in the /2 and /4 tests). If "before the fleet limit returns" was meant as
  unlimited-still-active at the moment of choosing, that ordering is worth a director look.

No `not-engine` or `covered-by-flow` proposals: every point had a core path and is cited above.
Skipped checks: none of the ticket's QA commands; broader suites (full backend) not run per the
ticket's targeted QA list.
