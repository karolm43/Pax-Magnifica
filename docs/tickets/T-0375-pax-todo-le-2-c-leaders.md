---
id: T-0375
title: PAX rulings W3-LE-2: C_leaders elder-qanoj ... rickar-rickani get tests (38 todo points)
status: done
owner: builder
scope: backend
created: 2026-12-12
---

## Goal

Every in-force PAX ruling point of `docs/rules_pax/C_leaders.md`, headings `elder-qanoj` ... `rickar-rickani`, that is still `todo` is proven by a test that asserts the point (or by a flow scenario), so the PAX corpus has no untested rules left in this range. About 38 points.

## Context

- Source: `docs/audit/full_app_review_2026-12-11/wave3_pax_todo.md` (partition of the 1,057 `todo` points; slice W3-LE-2 in the table at `:155-189`;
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
- Depends on: T-0356 (same test file).

## Steps

1. `tests/test_pax_leaders_b.py` - tests with `@pax_ruling` for every `todo` point of the range (or `covered-by-flow`
   proposals naming an existing flow test).
2. `## Result` - table: point id | test | new/existing | notes; findings; `not-engine` proposals.

## Done when

- Every `todo` point of the range is cited by a body-checked test, proposed as `covered-by-flow` /
  `not-engine`, or listed as a finding with an `xfail(strict=True)` test.
- After the orchestrator's status-file edit, `tests/test_pax_ruling_coverage.py` is green.

## QA

```bash
uv run pytest -q tests/test_pax_leaders_b.py tests/test_pax_ruling_coverage.py
uv run ruff check tests/test_pax_leaders_b.py
uv run mypy tests/test_pax_leaders_b.py
```

## Out of scope

- `tests/pax_rulings_status.json` (the orchestrator edits it); other headings; frontend.

## Result

Recount confirmed 38 `todo` points in `elder-qanoj` ... `rickar-rickani` (39 range points total;
`rickar-rickani/2` was already unlisted and is also cited by the new test below). Every point is
proven by a new body-checked `@pax_ruling` test on the PAX content set in
`tests/test_pax_leaders_b.py`. No `covered-by-flow` / `not-engine` proposals needed; no `xfail`
needed. `tests/pax_rulings_status.json` was NOT edited (per ticket) - the orchestrator deletes
the 38 `todo` entries below at commit time.

| Point id | Test (all in `tests/test_pax_leaders_b.py`, new) |
|---|---|
| `C_leaders/elder-qanoj/1` | `test_elder_qanoj_pax_zero_influence_vote_and_unblockable` |
| `C_leaders/elder-qanoj/2` | `test_elder_qanoj_pax_coexistence_after_planet_readied` |
| `C_leaders/elder-qanoj/3` | `test_elder_qanoj_pax_destination_needs_another_players_ground_force` |
| `C_leaders/elder-qanoj/4` | `test_elder_qanoj_pax_only_ground_forces_move_into_coexistence` |
| `C_leaders/emissary-taivra/1`, `/2` | `test_taivra_pax_needs_a_non_delta_wormhole_delta_does_not_stop_it` |
| `C_leaders/emissary-taivra/3` | `test_taivra_pax_reaches_the_inactive_nexus_and_moving_there_flips_it` |
| `C_leaders/emissary-taivra/4` | `test_taivra_pax_answers_per_board_type_missing_stays_printed` |
| `C_leaders/emissary-taivra/5` | `test_taivra_pax_excluding_cuts_only_wormhole_only_adjacency` |
| `C_leaders/emissary-taivra/6` | `test_taivra_pax_including_links_every_player_this_action` |
| `C_leaders/sai-seravus/1` | `test_sai_pax_fighters_one_per_ship_until_capacity_no_ground_removed` |
| `C_leaders/sai-seravus/2` | `test_sai_pax_space_dock_holds_the_placed_fighters` |
| `C_leaders/sai-seravus/3` | `test_sai_pax_any_ship_move_and_no_capacity_after_retreat` |
| `C_leaders/sai-seravus/4` | `test_sai_pax_only_a_wormhole_hop_triggers` |
| `C_leaders/sai-seravus/5` | `test_sai_pax_creuss_wormhole_tokens_count_for_the_unlock` |
| `C_leaders/sai-seravus/6` | `test_sai_pax_non_fighter_without_capacity_triggers_but_room_is_needed` |
| `C_leaders/sai-seravus/7` | `test_sai_pax_flagship_gate_allowance_lasts_one_tactical_action` |
| `C_leaders/suffi-an/1` | `test_suffi_pax_draw_is_not_the_status_phase_draw` |
| `C_leaders/suffi-an/2`, `/4` | `test_suffi_pax_copy_is_you_for_the_copier` |
| `C_leaders/suffi-an/3` | `test_suffi_pax_mentak_offers_player_and_planet_together` |
| `C_leaders/s-ula-mentarion/1`, `/4` | `test_sula_pax_opponent_chooses_both_pieces_not_a_transaction` |
| `C_leaders/s-ula-mentarion/2` | `test_sula_pax_fourth_cruiser_from_salvage_is_too_late` + `test_sula_pax_fourth_cruiser_placed_in_combat_counts_even_if_it_dies` |
| `C_leaders/s-ula-mentarion/3` | `test_sula_pax_takes_each_piece_only_when_the_opponent_has_one` |
| `C_leaders/ipswitch-loose-cannon/1` | `test_ipswitch_pax_ships_destroyed_before_use_cannot_be_placed` |
| `C_leaders/ipswitch-loose-cannon/2` | `test_ipswitch_pax_no_capacity_check_but_fleet_pool_still_applies` |
| `C_leaders/ipswitch-loose-cannon/3` | `test_ipswitch_pax_no_cost_and_board_source_when_reinforcements_empty` |
| `C_leaders/ipswitch-loose-cannon/4` | `test_ipswitch_pax_direct_hit_replacement_arrives_at_once` |
| `C_leaders/ipswitch-loose-cannon/5` | `test_ipswitch_pax_places_ships_even_when_all_mentak_ships_destroyed` |
| `C_leaders/ipswitch-loose-cannon/6` | `test_ipswitch_pax_opponent_cannot_move_ships_by_ability_but_may_retreat` |
| `C_leaders/magmus/1` | `test_magmus_pax_trade_good_terms_gained_after_and_per_token_scepter_none` |
| `C_leaders/magmus/2` | `test_magmus_pax_must_be_unlocked_before_the_token_is_spent` |
| `C_leaders/magmus/3` | `test_magmus_pax_capacity_bonus_counts_warsuns_flagships_and_supernovae` |
| `C_leaders/magmus/4` | `test_magmus_pax_supernova_counts_once_and_prototype_war_sun_supernova_counts` |
| `C_leaders/magmus/5` | `test_magmus_pax_unlock_needs_two_war_suns_on_the_board` |
| `C_leaders/rickar-rickani/1` | `test_rickar_pax_bonus_in_the_unlocking_combat_and_once_for_many_conditions` |
| `C_leaders/rickar-rickani/3` (also cites `/2`) | `test_rickar_pax_flagship_clause_stacks_but_not_against_himself` |

Changed files: `tests/test_pax_leaders_b.py` (new tests + `unit_ops` added to the top import
block; additions only), `src/core/hooks/factions/ghost.py` (local fix, see Findings),
this ticket.

### Findings

- **Bug fixed (local, `src/core/hooks/factions/ghost.py`, `_pax_taivra_cut_pairs`):**
  excluding a wormhole type never cut adjacency. The function read the hub's wormhole
  types via `board_graph.wormholes_at`, which already applies the exclude shaping, so the
  excluded type looked absent from the hub and no cut pair was produced
  (`C_leaders/emissary-taivra/5` was unprovable before the fix). Fix: read the PRINTED
  types from the grid (`grid.wormhole_positions`). Rule text is unambiguous (C_leaders/5);
  `ghost.py` is not one of T-0353's files. Existing ghost tests stay green (61 passed).
- Note on `elder-qanoj/1`: on the PAX set, Political Secret is Absol's
  vote-with-giver's-planets note (no blocking effect at all), so the test exercises the
  official blocking mechanism (`agenda_phase.block_voter`) plus the unblockable hook;
  rider play and the Nekro+Alliance (`green_an`) clauses are driven through the real paths.
  Note on `emissary-taivra/5`: the cut is honoured by `neighbors_for_player` (movement
  adjacency); `action_adjacency.neighbors` does not consult cut pairs - pre-existing design,
  unchanged.

### Anti-vacuity

- Production fix (ghost.py `_pax_taivra_cut_pairs`): hunk temporarily reverted by edit
  (back to `hub_types = board_graph.wormholes_at(state, registry, hub)`), then
  `test_taivra_pax_excluding_cuts_only_wormhole_only_adjacency` FAILED with
  `AssertionError: assert '501' not in {'101', '103', '501'}` (test file line 1650).
  Hunk restored; the same test passes (full-file run below).
- All other new tests cover pre-existing behaviour (no production hunk to revert): they were
  written clause-by-clause from the corpus points and run on the PAX registry; several were
  first observed failing during development for setup reasons (wrong note colour, home-planet
  explorability, target==copier) and only kept once they asserted the intended clause.

### QA

- `uv run pytest -q tests/test_pax_leaders_b.py tests/test_pax_ruling_coverage.py`
  -> **84 passed** (final run; an earlier run in the same session was briefly red in the
  guard only because a parallel builder's `tests/test_pax_agendas_3.py` had a syntax error -
  since fixed by them; guard green again in the final run).
- `uv run pytest -q tests/factions/test_ghost.py tests/factions/test_flows_ghost.py`
  (ghost.py fix regression check) -> **61 passed**.
- `uv run ruff check tests/test_pax_leaders_b.py src/core/hooks/factions/ghost.py`
  -> **No issues found**.
- `uv run mypy tests/test_pax_leaders_b.py src/core/hooks/factions/ghost.py`
  -> **No issues found**.
- Skipped: full suite / frontend (out of scope; ticket QA only). `tests/pax_rulings_status.json`
  untouched as instructed - orchestrator deletes the 38 `todo` ids above at commit, after
  which the guard stays green because every id is cited.

Open questions: none.

### Attempt 2

Reviewer changes addressed (status stays `review`; no commit):

1. **SHOULD_FIX cut logic (`src/core/hooks/factions/ghost.py`, `_pax_taivra_cut_pairs`
   rewritten).** A pair is now cut only when EVERY wormhole type linking hub and other
   system is excluded: types are read unshaped from the grid (printed + token + unit
   wormholes as synced, not action-shaped), and a surviving link through any
   non-excluded shared type (or a reconstruction group on non-excluded types) keeps the
   pair adjacent. Test extended with the reviewer's exact scenario in
   `test_taivra_pax_excluding_cuts_only_wormhole_only_adjacency`: hub 102 = ALPHA printed
   + BETA Creuss token, 501 = ALPHA printed + BETA Creuss token; excluding only ALPHA
   keeps 501 adjacent (and BETA remains in the hub's wormhole list).
   Anti-vacuity: temporarily disabling the shared-non-excluded-type branch
   (`if False and ...`) made that test FAIL with
   `AssertionError: assert '501' in {'101', '103', '502'}` (test line 1669); restored, green.
2. **SHOULD_FIX Sai unlock test.** `test_sai_pax_creuss_wormhole_tokens_count_for_the_unlock`
   now places Creuss tokens the real way (`faction_tokens["space"]` = `creussalpha` /
   `creussbeta`, mapped by `faction_tokens.wormhole_types`) instead of abusing
   `wormhole_tokens`. Anti-vacuity is asserted in-test: a garbage kind
   (`not_a_wormhole_token`) in the same space zone creates no wormhole and does not count
   toward the unlock (the old setup passed with any string).
3. **NITs.** Removed the duplicated assert in the Taivra /1+/2 test; `_pax_taivra_cut_pairs`
   comment reworded ("Unshaped types from the grid...") and the now-unused `state`/`registry`
   params removed (single caller in `pax_taivra_cut` updated).

Attempt-2 QA:

- `uv run pytest -q tests/test_pax_leaders_b.py tests/test_pax_ruling_coverage.py tests/factions/test_ghost.py tests/factions/test_flows_ghost.py`
  -> **145 passed**.
- `uv run ruff check tests/test_pax_leaders_b.py src/core/hooks/factions/ghost.py`
  -> **No issues found**.
- `uv run mypy tests/test_pax_leaders_b.py src/core/hooks/factions/ghost.py`
  -> **No issues found**.
- Skipped: full suite / frontend (out of scope). Status file still untouched.
