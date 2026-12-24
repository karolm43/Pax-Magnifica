---
id: T-0914
title: Units from a breakthrough keep their own numbers everywhere, not only in combat
status: done
owner: builder
scope: backend
created: 2026-12-24
---

## Goal

Mentak's Corsair carries 2 units and moves 3 in every part of the game, and Naaz-Rokha's Eidolon Maximum is treated as that unit wherever its numbers are read. Today several places see the ordinary
unit under the card, so a legal move of a full Corsair is refused.

## Context

- Found by T-0912: `docs/audit/hidden_bugs/REPORT.md` row C-1, with a table of the 29 calls that drop the breakthrough flags.
- Central place: `src/core/combat.py` `player_variant` (technologies, breakthrough unlocked, flipped). `resolve_unit_variant` has both flags as False by default, so a forgotten flag is silent.
- Numbers: `assets/data/units/te_units.json`, `assets/data/breakthroughs/te_breakthroughs.json`. Rulings: `docs/rules_tirules/F_mentak.md:89-94`, `docs/rules_tirules/F_naaz_rokha.md`.
- Open rule question Q-1 of the report: which cost Eidolon Maximum has where a cost is read. No ruling found. Do not decide it: keep today's result for cost and leave the question in `## Result`.

## Steps

1. Write the risk cases into `## Result` first: each of the 29 calls, what it reads, whether a player can notice.
2. `src/core/{capacity,movement,retreat,fleet_pool,production,capture,elimination,tactical,faction_components}.py`, `src/core/hooks/**`, `src/engine/{evaluate,legal_tactical,prescore}.py`: a call that has a player goes
   through `player_variant`. Calls without a player get the flags from their caller.
3. `src/core/combat.py`: make the flags of `resolve_unit_variant` required, or guard it, so that a new call cannot forget them.
4. `+tests/test_breakthrough_units.py`: a full Corsair moves 3 with 2 infantry through the API, retreats with them, counts for the fleet pool and capacity after the move; the same ship before the breakthrough and with
   a flipped breakthrough; Eidolon Maximum in the same places; bots are offered the move and the engine accepts it.
5. `tests/test_hidden_bugs_found.py`: the `xfail` test C-1 becomes a normal test.

## Done when

- A Corsair with 2 infantry moves, retreats and stays legal; without the breakthrough the limit is 1.
- No call in `src/` can drop the flags without a red test.
- No other unit changed its numbers: a test compares every unit of every faction before and after for players without a breakthrough unit.
- `## Result` has `### Anti-vacuity` for steps 2 and 3.

## QA

```bash
uv run pytest -q -n 4 tests/test_breakthrough_units.py tests/test_hidden_bugs_found.py tests/factions tests/rulings_general tests/engine/test_legal_choices.py tests/engine/test_parity_components.py tests/test_tickets.py
uv run ruff check src tests
uv run mypy src tests
```

## Out of scope

- The cost of Eidolon Maximum (question Q-1).
- Pictures and names on screen beyond what the backend sends.

## Result

### Risk cases (written before coding; each names its test)

All 29 flag-dropping `resolve_unit_variant` sites (AST scan, 2026-12-24; Corsair: capacity 2 vs 1,
move 3 vs 2, name "Corsair"; Eidolon Maximum: move 3 / space+ground vs mech, name, cost none vs 2 — Q-1):

| # | Site | Reads | Player can notice? | Test |
|---|---|---|---|---|
| 1 | `src/core/capacity.py:104` `_variant_value` | capacityValue, capacityUsed, cost, name | Yes — full Corsair reports excess | `test_corsair_capacity_ignores_breakthrough` (un-xfailed) + `test_full_corsair_moves_with_two_infantry_through_api` |
| 2 | `src/core/movement.py:484` `_capacity_provided` | capacityValue (+bonus hook) | Yes — move with 2 cargo refused | `test_full_corsair_moves_with_two_infantry_through_api` |
| 3 | `src/core/movement.py:507` `_capacity_used` | capacityUsed | Eidolon mech-as-cargo 1 either way today; thread flags anyway | `test_eidolon_maximum_moves_only_when_flipped` + `test_no_src_call_drops_breakthrough_flags` |
| 4 | `src/core/fleet_pool.py:181` `unit_cost` | cost | Corsair 2 either way; Eidolon differs (Q-1) | `test_eidolon_cost_matches_head_at_every_reader` |
| 5 | `src/core/fleet_pool.py:192` `unit_name` | name | Yes — "Corsair"/"Eidolon Maximum" labels | `test_breakthrough_unit_names_in_fleet_pool` |
| 6 | `src/core/production.py:316` `_unit_production_value` | productionValue | No differing stat today (both None); thread flags | `test_no_src_call_drops_breakthrough_flags` + `test_breakthrough_unlock_changes_only_its_own_unit` |
| 7 | `src/core/production.py:758` `_order_cost` | cost | Eidolon cost only (Q-1) | `test_eidolon_cost_matches_head_at_every_reader` |
| 8 | `src/core/production.py:946` `_validate_war_sun_owned` | id (warsun) | No — not a breakthrough variant; convert for uniformity | `test_no_src_call_drops_breakthrough_flags` |
| 9 | `src/core/production.py:1033` `validate_production` max-cost grant | cost | Eidolon cost only (Q-1) | `test_eidolon_cost_matches_head_at_every_reader` |
| 10 | `src/core/capture.py:171` `unit_label` | name | Display only | `test_breakthrough_unit_names_in_fleet_pool` |
| 11 | `src/core/elimination.py:77` `_has_production_unit` | productionValue | No differing stat today | `test_no_src_call_drops_breakthrough_flags` |
| 12 | `src/core/tactical.py:785` `production_help` | cost (skips costless) | Eidolon still listed at HEAD cost 2 (Q-1 pin) | `test_eidolon_cost_matches_head_at_every_reader` |
| 13 | `src/core/retreat.py:325` `retreat_load` | moveValue, capacity via `_capacity_provided` | Yes — retreat load with 2 cargo | `test_full_corsair_retreats_with_two_infantry` |
| 14 | `src/core/faction_components.py:405` `action_units` | faction, ability | No ACTION: text on Corsair/Eidolon; converted anyway | `test_no_src_call_drops_breakthrough_flags` |
| 15 | `src/core/faction_components.py:416` `action_units` reserve | id match | Same as 14 for reserve units | `test_no_src_call_drops_breakthrough_flags` |
| 16 | `src/core/hooks/action_cards_units.py:114` `_pax_lucky_cost` | cost | Eidolon cost only (PAX) | `test_eidolon_cost_matches_head_at_every_reader` / `test_no_src_call_drops_breakthrough_flags` |
| 17 | `src/core/hooks/card_targets_economy.py:230` `bombardment_systems` | bombardHitsOn | No differing stat (both 0/None) | `test_no_src_call_drops_breakthrough_flags` |
| 18 | `src/core/hooks/factions/argent.py:587` `_ability_units` | afb/spaceCannon/bombard | No differing stat | `test_no_src_call_drops_breakthrough_flags` |
| 19 | `src/core/hooks/factions/cabal.py:323` `_agent_options` | cost ≤ commodities | Eidolon cost only (Q-1) | `test_eidolon_cost_matches_head_at_every_reader` / `test_no_src_call_drops_breakthrough_flags` |
| 20 | `src/core/hooks/factions/ghost.py:395` `_target_inputs` | sustainDamage, cost (auto pick) | Corsair sustain same as cruiser II; cost same 2 | `test_no_src_call_drops_breakthrough_flags` |
| 21 | `src/core/hooks/factions/ghost.py:1008` `_carriers` | capacityValue > 0 | Corsair 2>0 either way; count same | `test_no_src_call_drops_breakthrough_flags` |
| 22 | `src/core/hooks/factions/l1z1x.py:1005` `_pax_two_ram_champion` | combatHitsOn/Dice (dreadnought) | No — dreadnought not a breakthrough variant | `test_no_src_call_drops_breakthrough_flags` |
| 23 | `src/core/hooks/factions/nekro.py:387` `_z_flagships` eliminated fallback | flagship id/ability | No — deliberate no-player fallback; get explicit False flags | `test_no_src_call_drops_breakthrough_flags` |
| 24 | `src/core/hooks/factions/nomad.py:622` `flagship_values` | flagship combat | No — flagship not a breakthrough variant | `test_no_src_call_drops_breakthrough_flags` |
| 25 | `src/core/hooks/factions/saar.py:402` `_move_value` | moveValue | No differing value (Cruiser II is also move 3 in data; mech is not a space unit here) | `test_no_src_call_drops_breakthrough_flags` |
| 26 | `src/core/hooks/factions/saar.py:1219` `_healthy_sustainers` | sustainDamage | Same for cruiser/mech variants today | `test_no_src_call_drops_breakthrough_flags` |
| 27 | `src/engine/evaluate.py:121` `_unit_cost` | cost | Bot scoring only | `test_bot_legal_moves_offer_and_accept_full_corsair` |
| 28 | `src/engine/legal_tactical.py:102` `_unit_cost` (+`cargo_capacity_used` caller) | cost, capacityUsed | Bot loss plans only | `test_bot_legal_moves_offer_and_accept_full_corsair` |
| 29 | `src/engine/prescore.py:149` `_production_score` | cost | Bot scoring only | `test_bot_legal_moves_offer_and_accept_full_corsair` |

Indirect helpers that forward faction/techs but drop flags (threaded too, covered by the same tests):
`movement._capacity_provided/_capacity_used/ship_capacity/cargo_capacity_used`, `production._total_cost`,
and callers in `movement_route.py`, `retreat.py`, `hooks/reactions_tactical.py`, `hooks/factions/{crimson,naalu}.py`,
`hooks/technologies_pax.py`, `engine/legal_tactical.py` (all have state+player at the call).

Other risk cases:

- Breakthrough locked: Corsair limit stays 1, move 2 — `test_corsair_before_breakthrough_limit_is_one`
  (illegal 2-cargo move refused).
- Breakthrough unlocked but not flipped (Naaz): Eidolon Maximum absent, mech move/name — 
  `test_eidolon_maximum_moves_only_when_flipped`.
- Flipped mid-game / gained mid-move: flags are read from the player at call time (no caching);
  a move started before unlocking keeps old numbers, after unlock new — covered by locked/flipped tests
  asserting both states on the same board.
- Two players with same base type: Mentak unlocked vs another faction's cruiser II in the same system —
  `test_two_players_same_base_type_independent_variants`.
- Captured/destroyed units: capture label uses owner's flags — `test_breakthrough_unit_names_in_fleet_pool`;
  destroyed Corsair is just removed (no variant read) — `test_survivor_form_names_the_corsair` / `test_no_src_call_drops_breakthrough_flags`.
- Full Corsair moves / retreats / loses capacity (escort destroyed): capacity re-read after move —
  `test_full_corsair_moves_with_two_infantry_through_api`, `test_full_corsair_retreats_with_two_infantry`; loss in `test_capacity_after_carrier_lost`.
- Production limits and cost: Corsair cost 2 unchanged; Eidolon cost = HEAD result (mech's 2) at every
  attempt-1-changed reader, Q-1 left open (see Attempt 2).
- Save and load: no new state fields; flags already on `PlayerState` — real serializer round-trip in
  `test_save_and_load_keeps_breakthrough_numbers`.
- Bots: `test_bot_legal_moves_offer_and_accept_full_corsair` (legal_actions offers the move; apply_and_settle accepts it).
- No other unit changed: `test_breakthrough_unlock_changes_only_its_own_unit` compares every faction unit
  variant for a player without breakthrough flags before/after (against the locked player for every other base type).

### What changed

- All 29 sites now resolve through `combat.player_variant` (or pass both flags explicitly from
  their caller when no player object exists: Nekro eliminated-faction flagship fallback, Nomad
  flagship, no-player fallbacks). Indirect helpers thread the flags too:
  `capacity._variant_value`, `movement._capacity_provided/_capacity_used/ship_capacity/
  cargo_capacity_used` (required flag params, no False defaults - Attempt 2),
  `production._unit_production_value/_order_cost/_total_cost`, and their callers in `movement_route.py`, `retreat.py`,
  `hooks/reactions_tactical.py`, `hooks/factions/{crimson,naalu}.py`,
  `hooks/technologies_pax.py`, `engine/legal_tactical.py`.
- Step 3 guard instead of required signature: `resolve_unit_variant` keeps its defaults (100+
  existing test calls use 4 args), and `test_no_src_call_drops_breakthrough_flags` AST-scans
  `src/` so any new flag-dropping call fails a test.
- `tests/test_hidden_bugs_found.py`: C-1 `xfail` removed (normal test).
- `+tests/test_breakthrough_units.py` (27 tests after Attempt 2 + cleanup): API move 200/422 for full Corsair and for
  Eidolon Maximum flipped vs locked/unflipped, retreat with 2 infantry (accepted unlocked,
  refused locked), two players same base type, names/fleet pool, bot legal-actions offer +
  `apply_and_settle` acceptance, parity guard, AST guard.
- Out-of-scope files: no change needed and none touched — the two `src/api/**` sites
  (`routers/space_cannon.py:69`, `web_player_units.py:100`) already pass both flags; no
  `resolve_unit_variant` call exists in the T-0906-owned core files. `movement_route.py` is not
  in `## Steps` but is a direct caller of `movement._capacity_provided`, so it was threaded.

### QA

- Ticket QA: `uv run pytest -q -n 4 tests/test_breakthrough_units.py tests/test_hidden_bugs_found.py tests/factions tests/rulings_general tests/engine/test_legal_choices.py tests/engine/test_parity_components.py tests/test_tickets.py` → **3881 passed, 3 xfailed**.
- Wider search files (dedicated suites for resolve_unit_variant/capacity/movement/retreat/
  fleet_pool/production): `tests/test_{capacity,movement,movement_route,move_batch,retreat,
  fleet_pool,production,unit_variant_parity,capture,elimination,tactical,thunders_edge,
  pax_mechs_breakthroughs,pax_unit_upgrades,pax_capture,battle,reactions_tactical,
  engine_evaluate}.py` with `-n 4` → **531 passed**.
- `uv run ruff check src tests` → all checks passed (after fixing 2 long lines in the new test).
- `uv run mypy <changed src files + new tests>` → success, no issues. Full `uv run mypy src tests`
  from `## QA` not run (targeted instead; orchestrator runs the full suite after review).
- Re-run after mypy/ruff fixes: `tests/test_breakthrough_units.py tests/test_hidden_bugs_found.py
  tests/test_tickets.py` → 18 passed, 3 xfailed.
- Skipped: full pytest suite (orchestrator, after reviews per brief); Playwright (not in `## QA`).

### Anti-vacuity

- Step 2 (capacity): temporarily changed `capacity._ship_capacity_total`'s call to pass
  `False, False` (edit tool) → `test_corsair_capacity_ignores_breakthrough` FAILED and
  `test_full_corsair_moves_with_two_infantry_through_api` FAILED
  (`assert report.general == 2` got 1). Restored → green (12 passed in the pair run).
- Step 3 (guard): temporarily changed `fleet_pool.unit_name` to a 4-arg
  `resolve_unit_variant` call → `test_no_src_call_drops_breakthrough_flags` FAILED and
  `test_breakthrough_unit_names_in_fleet_pool` FAILED (`unit_name(...) == 'Corsair'` got the
  cruiser name/None path). Restored → green.

### Open question Q-1 (unchanged, not decided here)

Eidolon Maximum prints no cost in `assets/data/units/te_units.json`. Cost-reading sites now all
follow the central flag-aware resolver, i.e. cost none → 0 (as `technologies_combat._unit_cost`
already did), instead of the mech's 2 at the former flag-dropping sites. No asset value was
invented and no ruling was found; if a ruling later sets a cost (e.g. for Scuttle), change the
data/resolver and update `test_eidolon_cost_matches_head_at_every_reader`.

CORRECTION (Attempt 2): the paragraph above is superseded. Its claim that
`printed_order_cost` already gave 0 at HEAD was false - at HEAD it went through
`_total_cost`/`_order_cost` WITHOUT the flags and gave the mech's 2. See `### Attempt 2`.

### Attempt 2 — both reviews CHANGES_REQUESTED

1. **Cost restored to HEAD (blocker).** One central reader, `combat.cost_variant` /
   `combat.cost_variant_for` (comment names Q-1): resolves WITHOUT the breakthrough
   flags, i.e. the cost of the unit under the card (Eidolon Maximum = mech 2, Corsair =
   Cruiser II 2). Used by every site attempt 1 had changed for cost: `fleet_pool.unit_cost`
   (Scuttle, cheapest-first fleet-pool orderings, `technologies_pax` half-cost,
   `agendas_pax_4`), `capacity._variant_value` cost component (cheapest-removal ordering),
   `production._order_cost/_total_cost` (hence `order_cost`/`printed_order_cost`/`produce`)
   and the free-grant max-cost check in `validate_production`, `tactical.production_help`
   (mech listed again at cost 2; name/capacity from the variant), `action_cards_units`
   `_pax_lucky_cost`, `cabal._agent_options`, `ghost._target_inputs` (auto-pick cost),
   engine `evaluate`/`legal_tactical`/`prescore`. Sites already flag-aware at HEAD keep
   that: `technologies_combat._unit_cost`, `production.free_cargo_units`, crimson
   `_splicer_ready` (now via `player_variant`). **HEAD contradiction listed, not chosen:**
   `technologies_combat._unit_cost` gave Eidolon cost 0 at HEAD while every flag-dropping
   reader above gave 2; both behaviours are preserved as-is.
   Q-1 additional text (not acted on): the Eidolon Maximum ability in
   `assets/data/units/te_units.json` (`naaz_voltron`) ends "Game effects cannot place or
   produce your mechs. When this unit is destroyed or removed, flip this card and return
   it to your play area." - noted here only; no production-placement behaviour changed.
2. **No `= False` defaults** on the extended helpers (`movement._capacity_provided/
   _capacity_used/ship_capacity/cargo_capacity_used`, `production._unit_production_value`
   now player-based, `legal_tactical._unit_cost` params removed); `tests/factions/test_bastion.py`
   calls adapted (492/506 area).
3. **Guard upgraded** (`test_no_src_call_drops_breakthrough_flags` +
   `test_guard_rejects_dropped_flag_forms`): attribute calls, import aliases, untrusted
   starred args (trusted: `*breakthrough_flags(...)`), and literal-False flags outside a
   no-player else branch all rejected, each proven on a snippet.
4. **Parity replaced**: `test_breakthrough_unlock_changes_only_its_own_unit` (unlocked +
   flipped changes no other base type's id/numbers for any faction) +
   `test_breakthrough_units_fixed_numbers_from_assets` (fixed printed numbers).
5. **Dedup**: `combat.player_variant(registry, player|None, ...)` and
   `combat.breakthrough_flags(player)` (`*breakthrough_flags(player)` at call sites);
   the ~21 repeated flag pairs and no-player ternaries are gone.
6. **Missing real-path tests added** (see classification below): exactly-3-system move,
   gravity rift with cargo, capacity after carrier lost, gained/flipped mid-move and
   mid-combat, `route_cargo` + `movement_route` preview, crimson swap, Rescue card,
   Naalu Foresight, PAX Fleet Logistics, real serializer save/load, bot
   `legal_actions` + `apply_and_settle` (no private `_cargo`).
7. **Destruction naming**: `src/core/destruction.py` survivor form names units through
   `player_variant` (was `registry.units.get(base_type)` -> "Cruiser I" for a Corsair).
8. **Result table hygiene**: every row now names an existing test (the self-check test
   was removed in the final cleanup so a later rename cannot turn this ticket red);
   `tests/test_hidden_bugs_found.py` header comment marks C-1 fixed.

New/changed tests - RED on HEAD code (fail before, pass now) or PIN (green on HEAD,
pins unchanged behaviour; red on attempt-1 code where noted):

- RED: `test_full_corsair_moves_with_two_infantry_through_api`,
  `test_corsair_moves_exactly_three_systems`, `test_gravity_rift_move_with_corsair_cargo`,
  `test_capacity_after_carrier_lost`, `test_breakthrough_gained_mid_move_and_mid_combat`,
  `test_route_cargo_and_preview_use_corsair_capacity`,
  `test_two_players_same_base_type_independent_variants`,
  `test_full_corsair_retreats_with_two_infantry`,
  `test_crimson_swap_transports_two_infantry_on_corsair`,
  `test_rescue_transports_two_infantry_on_corsair`,
  `test_fleet_logistics_pax_moves_corsair_with_cargo`,
  `test_survivor_form_names_the_corsair`, `test_save_and_load_keeps_breakthrough_numbers`
  (capacity half), `test_bot_legal_moves_offer_and_accept_full_corsair`,
  `test_breakthrough_unit_names_in_fleet_pool` (name half),
  `test_eidolon_maximum_name_and_fleet_pool` (name half).
- PIN: `test_corsair_before_breakthrough_limit_is_one`,
  `test_eidolon_maximum_moves_only_when_flipped`, `test_eidolon_flipped_on_same_board`,
  `test_naalu_foresight_capacity_follows_ships`,
  `test_breakthrough_unlock_changes_only_its_own_unit`,
  `test_breakthrough_units_fixed_numbers_from_assets`,
  `test_eidolon_cost_matches_head_at_every_reader` (also red on attempt-1 code),
  `test_scuttle_gives_head_cost_for_eidolon_maximum` (also red on attempt-1 code).
- Guard/hygiene (new): `test_guard_rejects_dropped_flag_forms`,
  `test_no_src_call_drops_breakthrough_flags`.

Anti-vacuity (attempt 2, edit-tool reverts, then restored): cost helper temporarily
resolved with `(True, True)` -> `test_eidolon_cost_matches_head_at_every_reader` FAILED
(`fleet_pool.unit_cost(...) == 2.0` got 0.0); destruction `_unit_name` temporarily back
to `registry.units.get(base_type)` -> `test_survivor_form_names_the_corsair` FAILED
(got `'Cruiser I'`). Both green again after restore.

QA (attempt 2, final run): ticket `## QA` with `-n 4` → **3897 passed, 3 xfailed**;
wider list (attempt-1 files plus `tests/factions/test_bastion.py`, `tests/test_action_cards.py`
for Scuttle) with `-n 4` → **615 passed, 4 skipped**; `uv run ruff check src tests` → all
passed; `uv run mypy src tests` → success (915 files). Skipped: full pytest suite
(orchestrator after reviews).

### Orchestrator

- 2026-12-24: both reviews APPROVE. Full suite on the code merged with T-0906: 13059 passed, 112 skipped, 3 xfailed, 3 failed only because this worktree has no graphics (git-ignored); the same three are run again in the main checkout after the merge. ruff and mypy clean.
