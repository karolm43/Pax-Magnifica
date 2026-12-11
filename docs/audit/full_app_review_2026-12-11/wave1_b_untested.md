# Wave B (untested): classification of all gate-row-B offenders (suspects, not findings)

HEAD: `0f95b3077135ce4944824a1a62fe3002704d8467` (tree dirty from a parallel session; this wave changed no code or tests).

## Source and method

- Offender list: live `compliance_sweep.collect()` for both content sets, run read-only in-process (the CLI's only listing mode is `--write`, which also runs the four guard test files in subprocesses and rewrites `docs/audit/2026-12-09/COMPLIANCE_*.md`; both were avoided per instructions). Live counts reproduce the gate exactly: **157 official / 175 PAX `untested`, broken 0** - so no fallback to the stale 2026-12-09 compliance files (158/177) was needed.
- Definitions are the sweep's own (`src/audit/compliance_sweep.py:52-64,842-874`): `untested` = implemented, has a channel, but `key in scenario_covers()` is false and no `@ruling` mark names it through `_ruling_prefixes`. Review buckets (`via-unit`/`inline`/`off-deck`/`no-effect`/`no-text`) are checked *before* `untested` in `_classify`, so a literal sweep `untested` row is in none of them; class (d) below therefore means 'belongs in a review bucket on inspection' and names the nearest bucket.
- Classification heuristics, in order: (1) manual overrides from reading the hits (downgrades listed under Spot-checks); (2) a `@ruling`/`@pax_ruling` mark whose corpus section slug matches the component name (loose: hyphen/omega/plural-insensitive) - the sweep's exact prefix map misses these; (3) for planets, a mark whose section slug contains the planet id; (4) a 'strong' test hit - a `test_*` function whose name contains the id/name, or an assert line containing the id (setup-only mentions do not count); (5) name-token function search for the remainder. Everything below is a **suspect**: (a) in particular relies on heuristics 2-4 and was spot-checked, not proven per row.

## Why so many (a): three attribution gaps in the sweep

1. `tests/rulings.py:155-162` (`CARD_FILES`) has no `C_exploration_cards` or `C_legendary_planets` entry, so `_ruling_prefixes` never maps exploration/legendary ruling tests to `explores:`/`planets:` keys. Result: **0 explores and 0 planets are `ok` in either set**, however well tested (e.g. `tests/rulings_general/test_rulings_exploration.py`, `tests/test_legendary_planets.py`). The flow guard cannot rescue them either: `tests/factions/test_flow_coverage.py:118-123` rejects `@covers` keys outside faction-interactive components + action cards.
2. Slug mismatch: the sweep's own prefixes exist for only 4 official rows (`action_cards:counterstroke`, `action_cards:lieinwait`, `technologies:md_c1`, `technologies:x89`), and the two technology prefixes miss their marks because tests cite `...-omega-omega` sections while the prefix is `...-omega` (`_named_by`, `compliance_sweep.py:352-358`).
3. The sweep counts only `@ruling` marks (`tests/test_ruling_coverage.py:69-80`); `@pax_ruling` marks (`tests/test_pax_ruling_coverage.py:397`) and flow tests without `@covers` (agendas, planets, units the flow guard does not enumerate) are invisible to it. Many (a) rows are exactly those.

## Counts per category

| Category | Official a | b | c | d | total | PAX a | b | c | d | total |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| abilities | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| action_cards | 20 | 0 | 2 | 0 | 22 | 23 | 0 | 2 | 0 | 25 |
| agendas | 6 | 0 | 0 | 0 | 6 | 12 | 0 | 2 | 0 | 14 |
| breakthroughs | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| explores | 59 | 0 | 17 | 4 | 80 | 59 | 0 | 17 | 4 | 80 |
| genericcards | 4 | 0 | 1 | 0 | 5 | 4 | 0 | 1 | 0 | 5 |
| leaders | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| planets | 15 | 2 | 0 | 2 | 19 | 15 | 2 | 0 | 2 | 19 |
| promissory_notes | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| relics | 4 | 0 | 1 | 0 | 5 | 11 | 0 | 1 | 0 | 12 |
| technologies | 7 | 0 | 0 | 5 | 12 | 7 | 0 | 0 | 5 | 12 |
| units | 8 | 0 | 0 | 0 | 8 | 8 | 0 | 0 | 0 | 8 |
| **total** | 123 | 2 | 21 | 11 | 157 | 139 | 2 | 23 | 11 | 175 |

Class key: **(a)** a test already names it, the sweep missed it (evidence = that test); **(b)** needs an API flow scenario in `tests/factions/test_flows_*.py`; **(c)** needs a `@ruling`/`@pax_ruling` test (evidence = the test file it belongs in); **(d)** review bucket on inspection - `via-unit` (inverse: unit-upgrade tech, effect on the unit), `inline` (generic specialty-attachment mechanism), or duplicate-copy of a sibling (`token-of` style). Categories with 0 in both sets (abilities, breakthroughs, leaders, promissory_notes) contribute no offenders - they are fully `ok` upstream of this list.

## Full offender list (332 rows)

| Set | Component key | Category | Class | Evidence |
|---|---|---|---|---|
| official | `action_cards:blackmarketdealing` | action_cards | a | tests/rulings_general/test_rulings_r_abilities_windows.py:95 `test_black_market_dealings_cannot_be_canceled` (funcname) |
| official | `action_cards:blitz` | action_cards | c | tests/test_action_cards.py:1 (no effect test names it) |
| official | `action_cards:counterstroke` | action_cards | a | tests/test_hold_rewind.py:480 `test_kazda_karta_reakcji_poza_sabotage_jest_cofalna` (assert:assert hold_rewind.just_passed(chain, registry, "p2")) |
| official | `action_cards:crashlanding` | action_cards | a | tests/test_hold_rewind.py:316 `test_crashlanding_laduje_sile_naziemna_na_planete` |
| official | `action_cards:cripple` | action_cards | a | tests/factions/test_flows_absol.py:85 `test_owner_cripple_defenses_on_the_plenary_planet_resolves` (funcname) |
| official | `action_cards:f_prototype` | action_cards | a | tests/test_reactions_combat.py:294 `test_fighter_prototype_daje_plus_dwa_tylko_myśliwcom_w_pierwszej_rundzie` (funcname) |
| official | `action_cards:fsb` | action_cards | a | tests/test_reactions_tactical.py:301 `test_fsb_daje_3_tg_i_1_tg_wskazanemu_graczowi` (funcname) |
| official | `action_cards:insub` | action_cards | a | tests/test_action_cards.py:221 `test_insubordination_zabiera_zeton_z_puli_taktycznej_innego_gracza` (funcname) |
| official | `action_cards:lieinwait` | action_cards | a | tests/test_reactions_misc.py:422 `test_lie_in_wait_bierze_po_karcie_od_obu` (funcname) |
| official | `action_cards:overrule` | action_cards | a | tests/test_action_cards_board.py:506 `test_overrule_wykonuje_primary_bez_wyczerpania_karty_i_bez_okna_secondary` (funcname) |
| official | `action_cards:piratecontract1` | action_cards | a | tests/test_action_cards_board.py:337 `test_pirate_contract_stawia_neutralnego_niszczyciela` (funcname) |
| official | `action_cards:piratecontract2` | action_cards | a | tests/test_action_cards_board.py:337 `test_pirate_contract_stawia_neutralnego_niszczyciela` (funcname) |
| official | `action_cards:piratecontract3` | action_cards | a | tests/test_action_cards_board.py:337 `test_pirate_contract_stawia_neutralnego_niszczyciela` (funcname) |
| official | `action_cards:piratecontract4` | action_cards | a | tests/test_action_cards_board.py:337 `test_pirate_contract_stawia_neutralnego_niszczyciela` (funcname) |
| official | `action_cards:piratefleet` | action_cards | a | tests/test_action_cards_board.py:398 `test_pirate_fleet_za_3_zasoby_stawia_flote_neutralnych` (funcname) |
| official | `action_cards:probe` | action_cards | c | tests/test_action_cards.py:1 (no effect test names it) |
| official | `action_cards:rally` | action_cards | a | tests/test_activity.py:1566 `test_galvanize_tokens_and_icon_rally_are_public_facts` (funcname) |
| official | `action_cards:salvage` | action_cards | a | tests/factions/test_flows_absol.py:735 `test_pax_salvage_is_playable_with_nothing_to_capture_through_the_api` (funcname) |
| official | `action_cards:scuttle` | action_cards | a | tests/test_action_cards.py:363 `test_scuttle_zwraca_statki_i_daje_tg_rowne_kosztowi` (funcname) |
| official | `action_cards:seize` | action_cards | a | tests/test_action_cards_economy.py:387 `test_seize_artifact_zabiera_wybrany_fragment` (funcname) |
| official | `action_cards:summit` | action_cards | a | tests/test_reactions_misc.py:330 `test_summit_dwa_zetony_do_wybranych_pul` |
| official | `action_cards:unexpected` | action_cards | a | tests/test_action_cards.py:210 `test_unexpected_action_zdejmuje_wlasny_zeton_do_rezerwy` (funcname) |
| official | `agendas:conscription` | agendas | a | tests/test_pax_agendas_1.py:1456 `test_regulated_conscription_single_leader_asks_nothing` cites C_agendas/regulated-conscription/1 |
| official | `agendas:incentive` | agendas | a | tests/factions/test_flows_absol.py:1240 `test_minister_antiquities_in_the_incentive_program_window` (funcname) |
| official | `agendas:minister_antiquities` | agendas | a | tests/factions/test_flows_absol.py:1037 `test_minister_antiquities_draws_a_relic_instead_of_a_public_objective` |
| official | `agendas:minister_sciences` | agendas | a | tests/factions/test_l1z1x.py:412 `test_inheritance_minister_of_sciences_nadal_placi_2` (funcname) |
| official | `agendas:rep_govt` | agendas | a | tests/factions/test_hacan.py:187 `test_gila_no_extra_votes_under_representative_government` (funcname) |
| official | `agendas:unconventional` | agendas | a | tests/test_pax_agendas_4.py:1666 `test_unconventional_measures_for_draws_and_gains_tokens` cites C_agendas/unconventional-measures/2 |
| official | `explores:aw1` | explores | a | tests/test_exploration.py:500 `test_commodities_are_capped_by_commodity_value` cites C_exploration_cards/abandoned-warehouses/1 |
| official | `explores:aw2` | explores | a | tests/test_exploration.py:500 `test_commodities_are_capped_by_commodity_value` cites C_exploration_cards/abandoned-warehouses/1 |
| official | `explores:aw3` | explores | a | tests/test_exploration.py:500 `test_commodities_are_capped_by_commodity_value` cites C_exploration_cards/abandoned-warehouses/1 |
| official | `explores:aw4` | explores | a | tests/test_exploration.py:500 `test_commodities_are_capped_by_commodity_value` cites C_exploration_cards/abandoned-warehouses/1 |
| official | `explores:biotic` | explores | d | tests/rulings_general/test_rulings_map_2.py:653 `test_a_technology_specialty_satisfies_a_prerequisite_when_exhausted` |
| official | `explores:cm1` | explores | c | tests/rulings_general/test_rulings_exploration.py:1 (no test names it) |
| official | `explores:cm2` | explores | c | tests/rulings_general/test_rulings_exploration.py:1 (no test names it) |
| official | `explores:cm3` | explores | c | tests/rulings_general/test_rulings_exploration.py:1 (no test names it) |
| official | `explores:crf1` | explores | a | tests/rulings_general/test_rulings_exploration.py:89 `test_each_fragment_type_purges_with_an_empty_relic_deck` cites C_exploration_cards/cultural-relic-fragment/1 |
| official | `explores:crf2` | explores | a | tests/rulings_general/test_rulings_exploration.py:89 `test_each_fragment_type_purges_with_an_empty_relic_deck` cites C_exploration_cards/cultural-relic-fragment/1 |
| official | `explores:crf3` | explores | a | tests/rulings_general/test_rulings_exploration.py:89 `test_each_fragment_type_purges_with_an_empty_relic_deck` cites C_exploration_cards/cultural-relic-fragment/1 |
| official | `explores:crf4` | explores | a | tests/rulings_general/test_rulings_exploration.py:89 `test_each_fragment_type_purges_with_an_empty_relic_deck` cites C_exploration_cards/cultural-relic-fragment/1 |
| official | `explores:crf5` | explores | a | tests/rulings_general/test_rulings_exploration.py:89 `test_each_fragment_type_purges_with_an_empty_relic_deck` cites C_exploration_cards/cultural-relic-fragment/1 |
| official | `explores:crf6` | explores | a | tests/rulings_general/test_rulings_exploration.py:89 `test_each_fragment_type_purges_with_an_empty_relic_deck` cites C_exploration_cards/cultural-relic-fragment/1 |
| official | `explores:crf7` | explores | a | tests/rulings_general/test_rulings_exploration.py:89 `test_each_fragment_type_purges_with_an_empty_relic_deck` cites C_exploration_cards/cultural-relic-fragment/1 |
| official | `explores:crf8` | explores | a | tests/rulings_general/test_rulings_exploration.py:89 `test_each_fragment_type_purges_with_an_empty_relic_deck` cites C_exploration_cards/cultural-relic-fragment/1 |
| official | `explores:crf9` | explores | a | tests/rulings_general/test_rulings_exploration.py:89 `test_each_fragment_type_purges_with_an_empty_relic_deck` cites C_exploration_cards/cultural-relic-fragment/1 |
| official | `explores:cybernetic` | explores | d | tests/rulings_general/test_rulings_map_2.py:653 `test_a_technology_specialty_satisfies_a_prerequisite_when_exhausted` |
| official | `explores:dmz` | explores | a | tests/factions/test_rulings_sardakk.py:401 `test_ghom_nie_na_demilitarized_zone` cites C_exploration_cards/demilitarized-zone/2 |
| official | `explores:ds` | explores | c | tests/rulings_general/test_rulings_exploration.py:1 (no effect test names it) |
| official | `explores:dv1` | explores | a | tests/rulings_general/test_rulings_exploration.py:200 `test_derelict_vessel_with_three_scored_secrets_draws_and_shuffles_back` cites C_exploration_cards/derelict-vessel/1 |
| official | `explores:dv2` | explores | a | tests/rulings_general/test_rulings_exploration.py:200 `test_derelict_vessel_with_three_scored_secrets_draws_and_shuffles_back` cites C_exploration_cards/derelict-vessel/1 |
| official | `explores:dw` | explores | a | tests/rulings_general/test_rulings_exploration.py:104 `test_dead_world_with_an_empty_relic_deck_has_no_effect` (funcname) |
| official | `explores:ed1` | explores | a | tests/test_frontier_cards.py:137 `test_enigmatic_device_needs_six_resources` cites C_exploration_cards/enigmatic-device/1 |
| official | `explores:ed2` | explores | a | tests/test_frontier_cards.py:137 `test_enigmatic_device_needs_six_resources` cites C_exploration_cards/enigmatic-device/1 |
| official | `explores:ent` | explores | a | tests/test_frontier_cards.py:72 `test_entropic_field_without_a_command_token_in_reinforcements` (funcname) |
| official | `explores:exp1` | explores | a | tests/rulings_general/test_rulings_ac_eco_planets.py:90 `test_expedition_needs_a_planet_with_a_trait` |
| official | `explores:exp2` | explores | a | tests/rulings_general/test_rulings_ac_eco_planets.py:90 `test_expedition_needs_a_planet_with_a_trait` |
| official | `explores:exp3` | explores | a | tests/rulings_general/test_rulings_ac_eco_planets.py:90 `test_expedition_needs_a_planet_with_a_trait` |
| official | `explores:fb1` | explores | a | tests/rulings_general/test_rulings_exploration.py:67 `test_gain_commodity_is_blocked_at_the_commodity_value` cites C_exploration_cards/functioning-base/1 |
| official | `explores:fb2` | explores | a | tests/rulings_general/test_rulings_exploration.py:67 `test_gain_commodity_is_blocked_at_the_commodity_value` cites C_exploration_cards/functioning-base/1 |
| official | `explores:fb3` | explores | a | tests/rulings_general/test_rulings_exploration.py:67 `test_gain_commodity_is_blocked_at_the_commodity_value` cites C_exploration_cards/functioning-base/1 |
| official | `explores:fb4` | explores | a | tests/rulings_general/test_rulings_exploration.py:67 `test_gain_commodity_is_blocked_at_the_commodity_value` cites C_exploration_cards/functioning-base/1 |
| official | `explores:frln1` | explores | a | tests/rulings_general/test_rulings_exploration.py:156 `test_freelancers_cannot_place_on_a_planet_still_waiting_for_exploration` cites C_exploration_cards/freelancers/1 |
| official | `explores:frln2` | explores | a | tests/rulings_general/test_rulings_exploration.py:156 `test_freelancers_cannot_place_on_a_planet_still_waiting_for_exploration` cites C_exploration_cards/freelancers/1 |
| official | `explores:frln3` | explores | a | tests/rulings_general/test_rulings_exploration.py:156 `test_freelancers_cannot_place_on_a_planet_still_waiting_for_exploration` cites C_exploration_cards/freelancers/1 |
| official | `explores:gamma` | explores | a | tests/rulings_general/test_rulings_map.py:915 `test_gamma_wormholes_on_the_nexus_and_from_exploration` |
| official | `explores:gw` | explores | a | tests/rulings_general/test_rulings_map.py:915 `test_gamma_wormholes_on_the_nexus_and_from_exploration` |
| official | `explores:hrf1` | explores | a | tests/rulings_general/test_rulings_exploration.py:89 `test_each_fragment_type_purges_with_an_empty_relic_deck` cites C_exploration_cards/hazardous-relic-fragment/1 |
| official | `explores:hrf2` | explores | a | tests/rulings_general/test_rulings_exploration.py:89 `test_each_fragment_type_purges_with_an_empty_relic_deck` cites C_exploration_cards/hazardous-relic-fragment/1 |
| official | `explores:hrf3` | explores | a | tests/rulings_general/test_rulings_exploration.py:89 `test_each_fragment_type_purges_with_an_empty_relic_deck` cites C_exploration_cards/hazardous-relic-fragment/1 |
| official | `explores:hrf4` | explores | a | tests/rulings_general/test_rulings_exploration.py:89 `test_each_fragment_type_purges_with_an_empty_relic_deck` cites C_exploration_cards/hazardous-relic-fragment/1 |
| official | `explores:hrf5` | explores | a | tests/rulings_general/test_rulings_exploration.py:89 `test_each_fragment_type_purges_with_an_empty_relic_deck` cites C_exploration_cards/hazardous-relic-fragment/1 |
| official | `explores:hrf6` | explores | a | tests/rulings_general/test_rulings_exploration.py:89 `test_each_fragment_type_purges_with_an_empty_relic_deck` cites C_exploration_cards/hazardous-relic-fragment/1 |
| official | `explores:hrf7` | explores | a | tests/rulings_general/test_rulings_exploration.py:89 `test_each_fragment_type_purges_with_an_empty_relic_deck` cites C_exploration_cards/hazardous-relic-fragment/1 |
| official | `explores:ion` | explores | a | tests/factions/test_ghost.py:613 `test_ion_storm_obraca_sie_po_ruchu_hil_colish` cites C_exploration_cards/ion-storm/2.1 |
| official | `explores:irf1` | explores | a | tests/rulings_general/test_rulings_exploration.py:89 `test_each_fragment_type_purges_with_an_empty_relic_deck` cites C_exploration_cards/industrial-relic-fragment/1 |
| official | `explores:irf2` | explores | a | tests/rulings_general/test_rulings_exploration.py:89 `test_each_fragment_type_purges_with_an_empty_relic_deck` cites C_exploration_cards/industrial-relic-fragment/1 |
| official | `explores:irf3` | explores | a | tests/rulings_general/test_rulings_exploration.py:89 `test_each_fragment_type_purges_with_an_empty_relic_deck` cites C_exploration_cards/industrial-relic-fragment/1 |
| official | `explores:irf4` | explores | a | tests/rulings_general/test_rulings_exploration.py:89 `test_each_fragment_type_purges_with_an_empty_relic_deck` cites C_exploration_cards/industrial-relic-fragment/1 |
| official | `explores:irf5` | explores | a | tests/rulings_general/test_rulings_exploration.py:89 `test_each_fragment_type_purges_with_an_empty_relic_deck` cites C_exploration_cards/industrial-relic-fragment/1 |
| official | `explores:kel1` | explores | c | tests/rulings_general/test_rulings_exploration.py:1 (no test names it) |
| official | `explores:kel2` | explores | c | tests/rulings_general/test_rulings_exploration.py:1 (no test names it) |
| official | `explores:lc1` | explores | a | tests/test_technologies_actions.py:332 `test_karty_frontier_naprawde_cos_daja` (assert:assert resolve("lc1").players["p1"].private.action_ca) |
| official | `explores:lc2` | explores | a | tests/test_technologies_actions.py:332 `test_karty_frontier_naprawde_cos_daja` |
| official | `explores:lf1` | explores | a | tests/rulings_general/test_rulings_exploration.py:67 `test_gain_commodity_is_blocked_at_the_commodity_value` cites C_exploration_cards/local-fabricators/1 |
| official | `explores:lf2` | explores | a | tests/rulings_general/test_rulings_exploration.py:67 `test_gain_commodity_is_blocked_at_the_commodity_value` cites C_exploration_cards/local-fabricators/1 |
| official | `explores:lf3` | explores | a | tests/rulings_general/test_rulings_exploration.py:67 `test_gain_commodity_is_blocked_at_the_commodity_value` cites C_exploration_cards/local-fabricators/1 |
| official | `explores:lf4` | explores | a | tests/rulings_general/test_rulings_exploration.py:67 `test_gain_commodity_is_blocked_at_the_commodity_value` cites C_exploration_cards/local-fabricators/1 |
| official | `explores:ls` | explores | c | tests/rulings_general/test_rulings_exploration.py:1 (no test names it) |
| official | `explores:majent` | explores | c | tests/rulings_general/test_rulings_exploration.py:1 (no test names it) |
| official | `explores:minent` | explores | c | tests/rulings_general/test_rulings_exploration.py:1 (no test names it) |
| official | `explores:mirage` | explores | a | tests/rulings_general/test_rulings_exploration.py:304 `test_mirage_card_holder_gains_control_and_explores_it_as_cultural` cites C_exploration_cards/mirage/1 |
| official | `explores:mo1` | explores | c | tests/rulings_general/test_rulings_exploration.py:1 (no test names it) |
| official | `explores:mo2` | explores | c | tests/rulings_general/test_rulings_exploration.py:1 (no test names it) |
| official | `explores:mo3` | explores | c | tests/rulings_general/test_rulings_exploration.py:1 (no test names it) |
| official | `explores:ms1` | explores | c | tests/rulings_general/test_rulings_exploration.py:1 (no test names it) |
| official | `explores:ms2` | explores | c | tests/rulings_general/test_rulings_exploration.py:1 (no test names it) |
| official | `explores:mw` | explores | c | tests/rulings_general/test_rulings_exploration.py:1 (no effect test names it) |
| official | `explores:propulsion` | explores | d | tests/rulings_general/test_rulings_map_2.py:653 `test_a_technology_specialty_satisfies_a_prerequisite_when_exhausted` |
| official | `explores:pw` | explores | c | tests/rulings_general/test_rulings_exploration.py:1 (no effect test names it) |
| official | `explores:rw` | explores | c | tests/rulings_general/test_rulings_exploration.py:1 (no effect test names it) |
| official | `explores:toe` | explores | a | tests/test_relics.py:1317 `test_emphidia_purges_for_a_point_with_the_tomb` |
| official | `explores:urf1` | explores | a | tests/test_elimination.py:111 `test_fragments_go_to_their_discard_piles_and_relics_are_purged` cites C_exploration_cards/unknown-relic-fragment/2 |
| official | `explores:urf2` | explores | a | tests/test_elimination.py:111 `test_fragments_go_to_their_discard_piles_and_relics_are_purged` cites C_exploration_cards/unknown-relic-fragment/2 |
| official | `explores:urf3` | explores | a | tests/test_elimination.py:111 `test_fragments_go_to_their_discard_piles_and_relics_are_purged` cites C_exploration_cards/unknown-relic-fragment/2 |
| official | `explores:vfs1` | explores | a | tests/test_exploration.py:475 `test_volatile_fuel_source_gives_command_token_to_chosen_pool` |
| official | `explores:vfs2` | explores | a | tests/test_exploration.py:475 `test_volatile_fuel_source_gives_command_token_to_chosen_pool` |
| official | `explores:vfs3` | explores | a | tests/test_exploration.py:475 `test_volatile_fuel_source_gives_command_token_to_chosen_pool` |
| official | `explores:warfare` | explores | d | tests/rulings_general/test_rulings_map_2.py:653 `test_a_technology_specialty_satisfies_a_prerequisite_when_exhausted` |
| official | `genericcards:assail` | genericcards | c | tests/factions/test_firmament.py:1 (no effect test names it) |
| official | `genericcards:enervate` | genericcards | a | tests/factions/test_flows_firmament.py:570 `test_pax_enervate_performs_one_borrowed_strategic_action_per_puppet` (funcname) |
| official | `genericcards:extract` | genericcards | a | tests/factions/test_firmament.py:539 `test_extract_gains_a_technology_on_reveal_and_later` |
| official | `genericcards:seethe` | genericcards | a | tests/test_pax_capture.py:731 `test_pax_seethe_keeps_the_puppets_planet_and_structure_without_an_obsidian_unit` cites F_firmament/seethe/7 |
| official | `genericcards:siphon` | genericcards | a | tests/factions/test_flows_firmament.py:416 `test_pax_siphon_cannot_take_a_relic_unit_card` (funcname) |
| official | `planets:avernus` | planets | a | tests/factions/test_muaat.py:264 `test_nucleus_to_star_forge_bez_zetonu` cites F_muaat/avernus-the-nucleus/1 |
| official | `planets:custodiavigilia` | planets | a | tests/factions/test_keleres.py:599 `test_asn_produkcja_odpala_production_used` cites F_keleres/custodia-vigilia/9.1 |
| official | `planets:emelpar` | planets | a | tests/factions/test_muaat.py:377 `test_magmus_bez_tg_przy_scepter` cites C_relics/scepter-of-emelpar/4 |
| official | `planets:faunus` | planets | a | tests/rulings_general/test_rulings_legendary_planets.py:246 `test_maxis_explores_only_a_planet_nobody_controlled` cites C_legendary_planets/maxis-central-control-faunus/1 |
| official | `planets:garbozia` | planets | a | tests/rulings_general/test_rulings_legendary_planets.py:78 `test_salvage_yard_player_chooses_the_discarded_card` cites C_legendary_planets/dok-n-pics-salvage-yard-garbozia/1 |
| official | `planets:hopesend` | planets | a | tests/rulings_general/test_rulings_legendary_planets.py:214 `test_hopes_end_replacement_mech_is_placed_undamaged` cites C_legendary_planets/imperial-arms-vault-hopes-end/1 |
| official | `planets:illusion` | planets | b | tests/factions/test_flow_coverage.py:96 (flow guard; no @covers reaches it) |
| official | `planets:industrex` | planets | a | tests/test_legendary_planets.py:501 `test_aeurex_mechanica_places_a_ship_matching_an_owned_upgrade` |
| official | `planets:lockedmallice` | planets | d | duplicate of `planets:mallice` (identical name/body); see sibling row |
| official | `planets:mallice` | planets | a | tests/test_legendary_planets.py:156 `test_mallice_converts_all_commodities` |
| official | `planets:mirage` | planets | a | tests/rulings_general/test_rulings_exploration.py:304 `test_mirage_card_holder_gains_control_and_explores_it_as_cultural` cites C_exploration_cards/mirage/1 |
| official | `planets:mrte` | planets | a | tests/rulings_general/test_rulings_legendary_planets.py:173 `test_galactic_council_discards_first_so_the_same_secret_may_return` cites C_legendary_planets/the-galactic-council-mecatol-rex/1 |
| official | `planets:ordinian` | planets | a | tests/test_legendary_planets.py:252 `test_hyperion_draws_a_card_and_a_command_token_when_passing` |
| official | `planets:ordinianc4` | planets | d | duplicate of `planets:ordinian` (identical name/body); see sibling row |
| official | `planets:phantasm` | planets | b | tests/factions/test_flow_coverage.py:96 (flow guard; no @covers reaches it) |
| official | `planets:primor` | planets | a | tests/rulings_general/test_rulings_legendary_planets.py:61 `test_atrament_places_both_infantry_on_one_planet` cites C_legendary_planets/the-atrament-primor/1 |
| official | `planets:styx` | planets | a | tests/test_legendary_planets.py:297 `test_styx_gives_and_takes_a_victory_point` (funcname) |
| official | `planets:tempesta` | planets | a | tests/test_legendary_planets.py:485 `test_ionian_fuel_refinery_adds_one_to_the_boosted_ship_for_the_action` |
| official | `planets:thundersedge` | planets | a | tests/rulings_general/test_rulings_legendary_planets.py:234 `test_jupiter_brain_is_ready_the_moment_it_is_gained` cites C_legendary_planets/jupiter-brain-thunders-edge/1 |
| official | `relics:emphidia` | relics | a | tests/test_relics.py:1317 `test_emphidia_purges_for_a_point_with_the_tomb` |
| official | `relics:enigmaticdevice` | relics | a | tests/test_frontier_cards.py:137 `test_enigmatic_device_needs_six_resources` cites C_exploration_cards/enigmatic-device/1 |
| official | `relics:metalivoidarmaments` | relics | a | tests/engine/test_legal_windows.py:1338 `test_metali_void_armaments_round_one_offer_has_a_bot_answer` (funcname) |
| official | `relics:obsidian` | relics | a | tests/factions/test_firmament.py:296 `test_the_firmament_becomes_the_obsidian` |
| official | `relics:quantumcore` | relics | c | tests/test_relics.py:1 (no effect test names it) |
| official | `technologies:bs` | technologies | a | tests/factions/test_flows_absol.py:818 `test_maw_pays_for_a_technology_exhaust` (assert:assert "bs" not in player["exhausted_technologies"], ) |
| official | `technologies:cr2` | technologies | d | src/audit/compliance_sweep.py:818 (_via_unit_reason, inverse direction) |
| official | `technologies:cv2` | technologies | d | src/audit/compliance_sweep.py:818 (_via_unit_reason, inverse direction) |
| official | `technologies:dd2` | technologies | d | src/audit/compliance_sweep.py:818 (_via_unit_reason, inverse direction) |
| official | `technologies:dn2` | technologies | d | src/audit/compliance_sweep.py:818 (_via_unit_reason, inverse direction) |
| official | `technologies:dxa` | technologies | a | tests/factions/test_deepwrought.py:356 `test_doctor_carrina` (assert:assert technology.plan_research(work, registry, "p2",) |
| official | `technologies:inf2` | technologies | a | tests/rulings_general/test_rulings_units.py:199 `test_infantry_ii_on_card_returns_to_reserve_without_a_home_planet` cites C_units/infantry-ii/1 |
| official | `technologies:md_c1` | technologies | a | tests/factions/test_saar.py:964 `test_magen_piechota_przy_doku_w_przestrzeni` cites C_technology/magen-defense-grid-omega-omega/6.1 |
| official | `technologies:pds2` | technologies | d | src/audit/compliance_sweep.py:818 (_via_unit_reason, inverse direction) |
| official | `technologies:sd2` | technologies | a | tests/rulings_general/test_rulings_units.py:241 `test_space_dock_has_no_capacity_but_holds_three_fighters` cites C_units/space-dock/1 |
| official | `technologies:ws` | technologies | a | tests/factions/test_muaat.py:215 `test_prototype_war_sun_dane` cites C_units/war-sun/1.1 |
| official | `technologies:x89` | technologies | a | tests/factions/test_bastion.py:410 `test_proxima_reports_cancelled_hits_after_a_hit_doubler` cites C_technology/x89-bacterial-weapon-omega-omega/2 |
| official | `units:argent_destroyer2` | units | a | tests/factions/test_argent.py:289 `test_swa2_wyniki_9_10_niszcza_piechote_w_przestrzeni` cites F_argent/strike-wing-alpha/1 |
| official | `units:crimson_destroyer2` | units | a | tests/factions/test_crimson.py:571 `test_exile_one` cites F_rebellion/exile/1 |
| official | `units:l1z1x_dreadnought2` | units | a | tests/factions/test_l1z1x.py:472 `test_super_dreadnought_ii` (funcname) |
| official | `units:mahact_infantry2` | units | a | tests/factions/test_mahact.py:384 `test_legionnaire_jedna_decyzja_na_jednostke` cites F_mahact/crimson-legionnaire/1 |
| official | `units:muaat_warsun2` | units | a | tests/test_pax_unit_upgrades.py:670 `test_pax_war_sun_supernova_ends_with_the_turn` cites C_technology/prototype-war-sun-ii/3 |
| official | `units:naalu_fighter2` | units | a | tests/factions/test_naalu.py:503 `test_hcf2_statystyki_i_ruch_bez_transportu` (assert:assert unit is not None and unit.id == "naalu_fighter) |
| official | `units:nomad_flagship2` | units | a | tests/factions/test_nomad.py:245 `test_memoria_sasiaduje_z_mechami` cites F_nomad/memoria/1 |
| official | `units:sardakk_dreadnought2` | units | a | tests/factions/test_rulings_sardakk.py:187 `test_exotrireme_tylko_cudze_i_sustain_nie_chroni` cites F_norr/exotrireme/1.1 |
| pax-1.0 | `action_cards:blackmarketdealing` | action_cards | a | tests/rulings_general/test_rulings_r_abilities_windows.py:95 `test_black_market_dealings_cannot_be_canceled` (funcname) |
| pax-1.0 | `action_cards:blitz` | action_cards | c | tests/test_action_cards.py:1 (no effect test names it) |
| pax-1.0 | `action_cards:counterstroke` | action_cards | a | tests/test_hold_rewind.py:480 `test_kazda_karta_reakcji_poza_sabotage_jest_cofalna` (assert:assert hold_rewind.just_passed(chain, registry, "p2")) |
| pax-1.0 | `action_cards:crashlanding` | action_cards | a | tests/test_hold_rewind.py:316 `test_crashlanding_laduje_sile_naziemna_na_planete` |
| pax-1.0 | `action_cards:cripple` | action_cards | a | tests/factions/test_flows_absol.py:85 `test_owner_cripple_defenses_on_the_plenary_planet_resolves` (funcname) |
| pax-1.0 | `action_cards:dh2` | action_cards | a | tests/rulings_general/test_rulings_ac_combat_move.py:113 `test_direct_hit_once_per_sustained_ship` cites C_action_cards/direct-hit/1 |
| pax-1.0 | `action_cards:dh3` | action_cards | a | tests/rulings_general/test_rulings_ac_combat_move.py:113 `test_direct_hit_once_per_sustained_ship` cites C_action_cards/direct-hit/1 |
| pax-1.0 | `action_cards:dh4` | action_cards | a | tests/rulings_general/test_rulings_ac_combat_move.py:113 `test_direct_hit_once_per_sustained_ship` cites C_action_cards/direct-hit/1 |
| pax-1.0 | `action_cards:f_prototype` | action_cards | a | tests/test_reactions_combat.py:294 `test_fighter_prototype_daje_plus_dwa_tylko_myśliwcom_w_pierwszej_rundzie` (funcname) |
| pax-1.0 | `action_cards:fsb` | action_cards | a | tests/test_reactions_tactical.py:301 `test_fsb_daje_3_tg_i_1_tg_wskazanemu_graczowi` (funcname) |
| pax-1.0 | `action_cards:insub` | action_cards | a | tests/test_action_cards.py:221 `test_insubordination_zabiera_zeton_z_puli_taktycznej_innego_gracza` (funcname) |
| pax-1.0 | `action_cards:lieinwait` | action_cards | a | tests/test_reactions_misc.py:422 `test_lie_in_wait_bierze_po_karcie_od_obu` (funcname) |
| pax-1.0 | `action_cards:overrule` | action_cards | a | tests/test_action_cards_board.py:506 `test_overrule_wykonuje_primary_bez_wyczerpania_karty_i_bez_okna_secondary` (funcname) |
| pax-1.0 | `action_cards:piratecontract1` | action_cards | a | tests/test_action_cards_board.py:337 `test_pirate_contract_stawia_neutralnego_niszczyciela` (funcname) |
| pax-1.0 | `action_cards:piratecontract2` | action_cards | a | tests/test_action_cards_board.py:337 `test_pirate_contract_stawia_neutralnego_niszczyciela` (funcname) |
| pax-1.0 | `action_cards:piratecontract3` | action_cards | a | tests/test_action_cards_board.py:337 `test_pirate_contract_stawia_neutralnego_niszczyciela` (funcname) |
| pax-1.0 | `action_cards:piratecontract4` | action_cards | a | tests/test_action_cards_board.py:337 `test_pirate_contract_stawia_neutralnego_niszczyciela` (funcname) |
| pax-1.0 | `action_cards:piratefleet` | action_cards | a | tests/test_action_cards_board.py:398 `test_pirate_fleet_za_3_zasoby_stawia_flote_neutralnych` (funcname) |
| pax-1.0 | `action_cards:probe` | action_cards | c | tests/test_action_cards.py:1 (no effect test names it) |
| pax-1.0 | `action_cards:rally` | action_cards | a | tests/test_activity.py:1566 `test_galvanize_tokens_and_icon_rally_are_public_facts` (funcname) |
| pax-1.0 | `action_cards:salvage` | action_cards | a | tests/factions/test_flows_absol.py:735 `test_pax_salvage_is_playable_with_nothing_to_capture_through_the_api` (funcname) |
| pax-1.0 | `action_cards:scuttle` | action_cards | a | tests/test_action_cards.py:363 `test_scuttle_zwraca_statki_i_daje_tg_rowne_kosztowi` (funcname) |
| pax-1.0 | `action_cards:seize` | action_cards | a | tests/test_action_cards_economy.py:387 `test_seize_artifact_zabiera_wybrany_fragment` (funcname) |
| pax-1.0 | `action_cards:summit` | action_cards | a | tests/test_reactions_misc.py:330 `test_summit_dwa_zetony_do_wybranych_pul` |
| pax-1.0 | `action_cards:unexpected` | action_cards | a | tests/test_action_cards.py:210 `test_unexpected_action_zdejmuje_wlasny_zeton_do_rezerwy` (funcname) |
| pax-1.0 | `agendas:absol_affirmation` | agendas | c | tests/rulings_general/test_rulings_agendas.py:1 (no test names it) |
| pax-1.0 | `agendas:absol_hyperlane` | agendas | a | tests/test_pax_agendas_4.py:1587 `test_hyperlane_consent_offer_carries_its_source_and_systems` (assert:assert offer["source"] == "agendas:absol_hyperlane") |
| pax-1.0 | `agendas:absol_limits` | agendas | c | tests/rulings_general/test_rulings_agendas.py:1 (no test names it) |
| pax-1.0 | `agendas:absol_pax` | agendas | a | tests/test_flows_agenda.py:447 `test_pax_ceasefire_colour_ban_covers_transactions_only` cites C_agendas/pax-magnifica-bellum-gloriosum/4 |
| pax-1.0 | `agendas:absol_sites` | agendas | a | tests/test_pax_agendas_4.py:1112 `test_preservation_charges_for_exploring_industrial_and_cultural_planets` cites C_agendas/preservation-of-historical-sites/2 |
| pax-1.0 | `agendas:absol_spending` | agendas | a | tests/test_flows_agenda.py:272 `test_pax_discretionary_spending_menu_and_production_through_api` (funcname) |
| pax-1.0 | `agendas:classified` | agendas | a | tests/factions/test_firmament.py:266 `test_classified_document_leaks_on_a_plot_scored_secret` cites C_agendas/classified-document-leaks/8 |
| pax-1.0 | `agendas:conscription` | agendas | a | tests/test_pax_agendas_1.py:1456 `test_regulated_conscription_single_leader_asks_nothing` cites C_agendas/regulated-conscription/1 |
| pax-1.0 | `agendas:grant_reallocation` | agendas | a | tests/test_agenda_effects.py:230 `test_grant_reallocation_asks_the_elected_player` |
| pax-1.0 | `agendas:incentive` | agendas | a | tests/factions/test_flows_absol.py:1240 `test_minister_antiquities_in_the_incentive_program_window` (funcname) |
| pax-1.0 | `agendas:minister_antiquities` | agendas | a | tests/factions/test_flows_absol.py:1037 `test_minister_antiquities_draws_a_relic_instead_of_a_public_objective` |
| pax-1.0 | `agendas:minister_sciences` | agendas | a | tests/factions/test_l1z1x.py:412 `test_inheritance_minister_of_sciences_nadal_placi_2` (funcname) |
| pax-1.0 | `agendas:rep_govt` | agendas | a | tests/factions/test_hacan.py:187 `test_gila_no_extra_votes_under_representative_government` (funcname) |
| pax-1.0 | `agendas:unconventional` | agendas | a | tests/test_pax_agendas_4.py:1666 `test_unconventional_measures_for_draws_and_gains_tokens` cites C_agendas/unconventional-measures/2 |
| pax-1.0 | `explores:aw1` | explores | a | tests/test_exploration.py:500 `test_commodities_are_capped_by_commodity_value` cites C_exploration_cards/abandoned-warehouses/1 |
| pax-1.0 | `explores:aw2` | explores | a | tests/test_exploration.py:500 `test_commodities_are_capped_by_commodity_value` cites C_exploration_cards/abandoned-warehouses/1 |
| pax-1.0 | `explores:aw3` | explores | a | tests/test_exploration.py:500 `test_commodities_are_capped_by_commodity_value` cites C_exploration_cards/abandoned-warehouses/1 |
| pax-1.0 | `explores:aw4` | explores | a | tests/test_exploration.py:500 `test_commodities_are_capped_by_commodity_value` cites C_exploration_cards/abandoned-warehouses/1 |
| pax-1.0 | `explores:biotic` | explores | d | tests/rulings_general/test_rulings_map_2.py:653 `test_a_technology_specialty_satisfies_a_prerequisite_when_exhausted` |
| pax-1.0 | `explores:cm1` | explores | c | tests/rulings_general/test_rulings_exploration.py:1 (no test names it) |
| pax-1.0 | `explores:cm2` | explores | c | tests/rulings_general/test_rulings_exploration.py:1 (no test names it) |
| pax-1.0 | `explores:cm3` | explores | c | tests/rulings_general/test_rulings_exploration.py:1 (no test names it) |
| pax-1.0 | `explores:crf1` | explores | a | tests/rulings_general/test_rulings_exploration.py:89 `test_each_fragment_type_purges_with_an_empty_relic_deck` cites C_exploration_cards/cultural-relic-fragment/1 |
| pax-1.0 | `explores:crf2` | explores | a | tests/rulings_general/test_rulings_exploration.py:89 `test_each_fragment_type_purges_with_an_empty_relic_deck` cites C_exploration_cards/cultural-relic-fragment/1 |
| pax-1.0 | `explores:crf3` | explores | a | tests/rulings_general/test_rulings_exploration.py:89 `test_each_fragment_type_purges_with_an_empty_relic_deck` cites C_exploration_cards/cultural-relic-fragment/1 |
| pax-1.0 | `explores:crf4` | explores | a | tests/rulings_general/test_rulings_exploration.py:89 `test_each_fragment_type_purges_with_an_empty_relic_deck` cites C_exploration_cards/cultural-relic-fragment/1 |
| pax-1.0 | `explores:crf5` | explores | a | tests/rulings_general/test_rulings_exploration.py:89 `test_each_fragment_type_purges_with_an_empty_relic_deck` cites C_exploration_cards/cultural-relic-fragment/1 |
| pax-1.0 | `explores:crf6` | explores | a | tests/rulings_general/test_rulings_exploration.py:89 `test_each_fragment_type_purges_with_an_empty_relic_deck` cites C_exploration_cards/cultural-relic-fragment/1 |
| pax-1.0 | `explores:crf7` | explores | a | tests/rulings_general/test_rulings_exploration.py:89 `test_each_fragment_type_purges_with_an_empty_relic_deck` cites C_exploration_cards/cultural-relic-fragment/1 |
| pax-1.0 | `explores:crf8` | explores | a | tests/rulings_general/test_rulings_exploration.py:89 `test_each_fragment_type_purges_with_an_empty_relic_deck` cites C_exploration_cards/cultural-relic-fragment/1 |
| pax-1.0 | `explores:crf9` | explores | a | tests/rulings_general/test_rulings_exploration.py:89 `test_each_fragment_type_purges_with_an_empty_relic_deck` cites C_exploration_cards/cultural-relic-fragment/1 |
| pax-1.0 | `explores:cybernetic` | explores | d | tests/rulings_general/test_rulings_map_2.py:653 `test_a_technology_specialty_satisfies_a_prerequisite_when_exhausted` |
| pax-1.0 | `explores:dmz` | explores | a | tests/factions/test_rulings_sardakk.py:401 `test_ghom_nie_na_demilitarized_zone` cites C_exploration_cards/demilitarized-zone/2 |
| pax-1.0 | `explores:ds` | explores | c | tests/rulings_general/test_rulings_exploration.py:1 (no effect test names it) |
| pax-1.0 | `explores:dv1` | explores | a | tests/rulings_general/test_rulings_exploration.py:200 `test_derelict_vessel_with_three_scored_secrets_draws_and_shuffles_back` cites C_exploration_cards/derelict-vessel/1 |
| pax-1.0 | `explores:dv2` | explores | a | tests/rulings_general/test_rulings_exploration.py:200 `test_derelict_vessel_with_three_scored_secrets_draws_and_shuffles_back` cites C_exploration_cards/derelict-vessel/1 |
| pax-1.0 | `explores:dw` | explores | a | tests/rulings_general/test_rulings_exploration.py:104 `test_dead_world_with_an_empty_relic_deck_has_no_effect` (funcname) |
| pax-1.0 | `explores:ed1` | explores | a | tests/test_frontier_cards.py:137 `test_enigmatic_device_needs_six_resources` cites C_exploration_cards/enigmatic-device/1 |
| pax-1.0 | `explores:ed2` | explores | a | tests/test_frontier_cards.py:137 `test_enigmatic_device_needs_six_resources` cites C_exploration_cards/enigmatic-device/1 |
| pax-1.0 | `explores:ent` | explores | a | tests/test_frontier_cards.py:72 `test_entropic_field_without_a_command_token_in_reinforcements` (funcname) |
| pax-1.0 | `explores:exp1` | explores | a | tests/rulings_general/test_rulings_ac_eco_planets.py:90 `test_expedition_needs_a_planet_with_a_trait` |
| pax-1.0 | `explores:exp2` | explores | a | tests/rulings_general/test_rulings_ac_eco_planets.py:90 `test_expedition_needs_a_planet_with_a_trait` |
| pax-1.0 | `explores:exp3` | explores | a | tests/rulings_general/test_rulings_ac_eco_planets.py:90 `test_expedition_needs_a_planet_with_a_trait` |
| pax-1.0 | `explores:fb1` | explores | a | tests/rulings_general/test_rulings_exploration.py:67 `test_gain_commodity_is_blocked_at_the_commodity_value` cites C_exploration_cards/functioning-base/1 |
| pax-1.0 | `explores:fb2` | explores | a | tests/rulings_general/test_rulings_exploration.py:67 `test_gain_commodity_is_blocked_at_the_commodity_value` cites C_exploration_cards/functioning-base/1 |
| pax-1.0 | `explores:fb3` | explores | a | tests/rulings_general/test_rulings_exploration.py:67 `test_gain_commodity_is_blocked_at_the_commodity_value` cites C_exploration_cards/functioning-base/1 |
| pax-1.0 | `explores:fb4` | explores | a | tests/rulings_general/test_rulings_exploration.py:67 `test_gain_commodity_is_blocked_at_the_commodity_value` cites C_exploration_cards/functioning-base/1 |
| pax-1.0 | `explores:frln1` | explores | a | tests/rulings_general/test_rulings_exploration.py:156 `test_freelancers_cannot_place_on_a_planet_still_waiting_for_exploration` cites C_exploration_cards/freelancers/1 |
| pax-1.0 | `explores:frln2` | explores | a | tests/rulings_general/test_rulings_exploration.py:156 `test_freelancers_cannot_place_on_a_planet_still_waiting_for_exploration` cites C_exploration_cards/freelancers/1 |
| pax-1.0 | `explores:frln3` | explores | a | tests/rulings_general/test_rulings_exploration.py:156 `test_freelancers_cannot_place_on_a_planet_still_waiting_for_exploration` cites C_exploration_cards/freelancers/1 |
| pax-1.0 | `explores:gamma` | explores | a | tests/rulings_general/test_rulings_map.py:915 `test_gamma_wormholes_on_the_nexus_and_from_exploration` |
| pax-1.0 | `explores:gw` | explores | a | tests/rulings_general/test_rulings_map.py:915 `test_gamma_wormholes_on_the_nexus_and_from_exploration` |
| pax-1.0 | `explores:hrf1` | explores | a | tests/rulings_general/test_rulings_exploration.py:89 `test_each_fragment_type_purges_with_an_empty_relic_deck` cites C_exploration_cards/hazardous-relic-fragment/1 |
| pax-1.0 | `explores:hrf2` | explores | a | tests/rulings_general/test_rulings_exploration.py:89 `test_each_fragment_type_purges_with_an_empty_relic_deck` cites C_exploration_cards/hazardous-relic-fragment/1 |
| pax-1.0 | `explores:hrf3` | explores | a | tests/rulings_general/test_rulings_exploration.py:89 `test_each_fragment_type_purges_with_an_empty_relic_deck` cites C_exploration_cards/hazardous-relic-fragment/1 |
| pax-1.0 | `explores:hrf4` | explores | a | tests/rulings_general/test_rulings_exploration.py:89 `test_each_fragment_type_purges_with_an_empty_relic_deck` cites C_exploration_cards/hazardous-relic-fragment/1 |
| pax-1.0 | `explores:hrf5` | explores | a | tests/rulings_general/test_rulings_exploration.py:89 `test_each_fragment_type_purges_with_an_empty_relic_deck` cites C_exploration_cards/hazardous-relic-fragment/1 |
| pax-1.0 | `explores:hrf6` | explores | a | tests/rulings_general/test_rulings_exploration.py:89 `test_each_fragment_type_purges_with_an_empty_relic_deck` cites C_exploration_cards/hazardous-relic-fragment/1 |
| pax-1.0 | `explores:hrf7` | explores | a | tests/rulings_general/test_rulings_exploration.py:89 `test_each_fragment_type_purges_with_an_empty_relic_deck` cites C_exploration_cards/hazardous-relic-fragment/1 |
| pax-1.0 | `explores:ion` | explores | a | tests/factions/test_ghost.py:613 `test_ion_storm_obraca_sie_po_ruchu_hil_colish` cites C_exploration_cards/ion-storm/2.1 |
| pax-1.0 | `explores:irf1` | explores | a | tests/rulings_general/test_rulings_exploration.py:89 `test_each_fragment_type_purges_with_an_empty_relic_deck` cites C_exploration_cards/industrial-relic-fragment/1 |
| pax-1.0 | `explores:irf2` | explores | a | tests/rulings_general/test_rulings_exploration.py:89 `test_each_fragment_type_purges_with_an_empty_relic_deck` cites C_exploration_cards/industrial-relic-fragment/1 |
| pax-1.0 | `explores:irf3` | explores | a | tests/rulings_general/test_rulings_exploration.py:89 `test_each_fragment_type_purges_with_an_empty_relic_deck` cites C_exploration_cards/industrial-relic-fragment/1 |
| pax-1.0 | `explores:irf4` | explores | a | tests/rulings_general/test_rulings_exploration.py:89 `test_each_fragment_type_purges_with_an_empty_relic_deck` cites C_exploration_cards/industrial-relic-fragment/1 |
| pax-1.0 | `explores:irf5` | explores | a | tests/rulings_general/test_rulings_exploration.py:89 `test_each_fragment_type_purges_with_an_empty_relic_deck` cites C_exploration_cards/industrial-relic-fragment/1 |
| pax-1.0 | `explores:kel1` | explores | c | tests/rulings_general/test_rulings_exploration.py:1 (no test names it) |
| pax-1.0 | `explores:kel2` | explores | c | tests/rulings_general/test_rulings_exploration.py:1 (no test names it) |
| pax-1.0 | `explores:lc1` | explores | a | tests/test_technologies_actions.py:332 `test_karty_frontier_naprawde_cos_daja` (assert:assert resolve("lc1").players["p1"].private.action_ca) |
| pax-1.0 | `explores:lc2` | explores | a | tests/test_technologies_actions.py:332 `test_karty_frontier_naprawde_cos_daja` |
| pax-1.0 | `explores:lf1` | explores | a | tests/rulings_general/test_rulings_exploration.py:67 `test_gain_commodity_is_blocked_at_the_commodity_value` cites C_exploration_cards/local-fabricators/1 |
| pax-1.0 | `explores:lf2` | explores | a | tests/rulings_general/test_rulings_exploration.py:67 `test_gain_commodity_is_blocked_at_the_commodity_value` cites C_exploration_cards/local-fabricators/1 |
| pax-1.0 | `explores:lf3` | explores | a | tests/rulings_general/test_rulings_exploration.py:67 `test_gain_commodity_is_blocked_at_the_commodity_value` cites C_exploration_cards/local-fabricators/1 |
| pax-1.0 | `explores:lf4` | explores | a | tests/rulings_general/test_rulings_exploration.py:67 `test_gain_commodity_is_blocked_at_the_commodity_value` cites C_exploration_cards/local-fabricators/1 |
| pax-1.0 | `explores:ls` | explores | c | tests/rulings_general/test_rulings_exploration.py:1 (no test names it) |
| pax-1.0 | `explores:majent` | explores | c | tests/rulings_general/test_rulings_exploration.py:1 (no test names it) |
| pax-1.0 | `explores:minent` | explores | c | tests/rulings_general/test_rulings_exploration.py:1 (no test names it) |
| pax-1.0 | `explores:mirage` | explores | a | tests/rulings_general/test_rulings_exploration.py:304 `test_mirage_card_holder_gains_control_and_explores_it_as_cultural` cites C_exploration_cards/mirage/1 |
| pax-1.0 | `explores:mo1` | explores | c | tests/rulings_general/test_rulings_exploration.py:1 (no test names it) |
| pax-1.0 | `explores:mo2` | explores | c | tests/rulings_general/test_rulings_exploration.py:1 (no test names it) |
| pax-1.0 | `explores:mo3` | explores | c | tests/rulings_general/test_rulings_exploration.py:1 (no test names it) |
| pax-1.0 | `explores:ms1` | explores | c | tests/rulings_general/test_rulings_exploration.py:1 (no test names it) |
| pax-1.0 | `explores:ms2` | explores | c | tests/rulings_general/test_rulings_exploration.py:1 (no test names it) |
| pax-1.0 | `explores:mw` | explores | c | tests/rulings_general/test_rulings_exploration.py:1 (no effect test names it) |
| pax-1.0 | `explores:propulsion` | explores | d | tests/rulings_general/test_rulings_map_2.py:653 `test_a_technology_specialty_satisfies_a_prerequisite_when_exhausted` |
| pax-1.0 | `explores:pw` | explores | c | tests/rulings_general/test_rulings_exploration.py:1 (no effect test names it) |
| pax-1.0 | `explores:rw` | explores | c | tests/rulings_general/test_rulings_exploration.py:1 (no effect test names it) |
| pax-1.0 | `explores:toe` | explores | a | tests/test_relics.py:1317 `test_emphidia_purges_for_a_point_with_the_tomb` |
| pax-1.0 | `explores:urf1` | explores | a | tests/test_elimination.py:111 `test_fragments_go_to_their_discard_piles_and_relics_are_purged` cites C_exploration_cards/unknown-relic-fragment/2 |
| pax-1.0 | `explores:urf2` | explores | a | tests/test_elimination.py:111 `test_fragments_go_to_their_discard_piles_and_relics_are_purged` cites C_exploration_cards/unknown-relic-fragment/2 |
| pax-1.0 | `explores:urf3` | explores | a | tests/test_elimination.py:111 `test_fragments_go_to_their_discard_piles_and_relics_are_purged` cites C_exploration_cards/unknown-relic-fragment/2 |
| pax-1.0 | `explores:vfs1` | explores | a | tests/test_exploration.py:475 `test_volatile_fuel_source_gives_command_token_to_chosen_pool` |
| pax-1.0 | `explores:vfs2` | explores | a | tests/test_exploration.py:475 `test_volatile_fuel_source_gives_command_token_to_chosen_pool` |
| pax-1.0 | `explores:vfs3` | explores | a | tests/test_exploration.py:475 `test_volatile_fuel_source_gives_command_token_to_chosen_pool` |
| pax-1.0 | `explores:warfare` | explores | d | tests/rulings_general/test_rulings_map_2.py:653 `test_a_technology_specialty_satisfies_a_prerequisite_when_exhausted` |
| pax-1.0 | `genericcards:assail` | genericcards | c | tests/factions/test_firmament.py:1 (no effect test names it) |
| pax-1.0 | `genericcards:enervate` | genericcards | a | tests/factions/test_flows_firmament.py:570 `test_pax_enervate_performs_one_borrowed_strategic_action_per_puppet` (funcname) |
| pax-1.0 | `genericcards:extract` | genericcards | a | tests/factions/test_firmament.py:539 `test_extract_gains_a_technology_on_reveal_and_later` |
| pax-1.0 | `genericcards:seethe` | genericcards | a | tests/test_pax_capture.py:731 `test_pax_seethe_keeps_the_puppets_planet_and_structure_without_an_obsidian_unit` cites F_firmament/seethe/7 |
| pax-1.0 | `genericcards:siphon` | genericcards | a | tests/factions/test_flows_firmament.py:416 `test_pax_siphon_cannot_take_a_relic_unit_card` (funcname) |
| pax-1.0 | `planets:avernus` | planets | a | tests/factions/test_muaat.py:264 `test_nucleus_to_star_forge_bez_zetonu` cites F_muaat/avernus-the-nucleus/1 |
| pax-1.0 | `planets:custodiavigilia` | planets | a | tests/factions/test_keleres.py:599 `test_asn_produkcja_odpala_production_used` cites F_keleres/custodia-vigilia/9.1 |
| pax-1.0 | `planets:emelpar` | planets | a | tests/factions/test_muaat.py:377 `test_magmus_bez_tg_przy_scepter` cites C_relics/scepter-of-emelpar/4 |
| pax-1.0 | `planets:faunus` | planets | a | tests/rulings_general/test_rulings_legendary_planets.py:246 `test_maxis_explores_only_a_planet_nobody_controlled` cites C_legendary_planets/maxis-central-control-faunus/1 |
| pax-1.0 | `planets:garbozia` | planets | a | tests/rulings_general/test_rulings_legendary_planets.py:78 `test_salvage_yard_player_chooses_the_discarded_card` cites C_legendary_planets/dok-n-pics-salvage-yard-garbozia/1 |
| pax-1.0 | `planets:hopesend` | planets | a | tests/rulings_general/test_rulings_legendary_planets.py:214 `test_hopes_end_replacement_mech_is_placed_undamaged` cites C_legendary_planets/imperial-arms-vault-hopes-end/1 |
| pax-1.0 | `planets:illusion` | planets | b | tests/factions/test_flow_coverage.py:96 (flow guard; no @covers reaches it) |
| pax-1.0 | `planets:industrex` | planets | a | tests/test_legendary_planets.py:501 `test_aeurex_mechanica_places_a_ship_matching_an_owned_upgrade` |
| pax-1.0 | `planets:lockedmallice` | planets | d | duplicate of `planets:mallice` (identical name/body); see sibling row |
| pax-1.0 | `planets:mallice` | planets | a | tests/test_legendary_planets.py:156 `test_mallice_converts_all_commodities` |
| pax-1.0 | `planets:mirage` | planets | a | tests/rulings_general/test_rulings_exploration.py:304 `test_mirage_card_holder_gains_control_and_explores_it_as_cultural` cites C_exploration_cards/mirage/1 |
| pax-1.0 | `planets:mrte` | planets | a | tests/rulings_general/test_rulings_legendary_planets.py:173 `test_galactic_council_discards_first_so_the_same_secret_may_return` cites C_legendary_planets/the-galactic-council-mecatol-rex/1 |
| pax-1.0 | `planets:ordinian` | planets | a | tests/test_legendary_planets.py:252 `test_hyperion_draws_a_card_and_a_command_token_when_passing` |
| pax-1.0 | `planets:ordinianc4` | planets | d | duplicate of `planets:ordinian` (identical name/body); see sibling row |
| pax-1.0 | `planets:phantasm` | planets | b | tests/factions/test_flow_coverage.py:96 (flow guard; no @covers reaches it) |
| pax-1.0 | `planets:primor` | planets | a | tests/rulings_general/test_rulings_legendary_planets.py:61 `test_atrament_places_both_infantry_on_one_planet` cites C_legendary_planets/the-atrament-primor/1 |
| pax-1.0 | `planets:styx` | planets | a | tests/test_legendary_planets.py:297 `test_styx_gives_and_takes_a_victory_point` (funcname) |
| pax-1.0 | `planets:tempesta` | planets | a | tests/test_legendary_planets.py:485 `test_ionian_fuel_refinery_adds_one_to_the_boosted_ship_for_the_action` |
| pax-1.0 | `planets:thundersedge` | planets | a | tests/rulings_general/test_rulings_legendary_planets.py:234 `test_jupiter_brain_is_ready_the_moment_it_is_gained` cites C_legendary_planets/jupiter-brain-thunders-edge/1 |
| pax-1.0 | `relics:absol_luxarchtreatise` | relics | a | tests/factions/test_flows_absol.py:194 `test_luxarch_placement_moves_the_card_out_of_the_play_area` (assert:assert "absol_luxarchtreatise" not in placed["relics") |
| pax-1.0 | `relics:absol_plenaryorbital` | relics | a | tests/factions/test_flows_firmament.py:416 `test_pax_siphon_cannot_take_a_relic_unit_card` (assert:assert "absol_plenaryorbital" in state["players"][flo) |
| pax-1.0 | `relics:absol_syncretone` | relics | a | tests/test_pax_relics_b.py:744 `test_syncretone_votes_as_a_planet` |
| pax-1.0 | `relics:absol_tyrantslament` | relics | a | tests/factions/test_flows_firmament.py:289 `test_pax_seethe_never_captures_the_tyrants_lament` (funcname) |
| pax-1.0 | `relics:emphidia` | relics | a | tests/test_relics.py:1317 `test_emphidia_purges_for_a_point_with_the_tomb` |
| pax-1.0 | `relics:enigmaticdevice` | relics | a | tests/test_frontier_cards.py:137 `test_enigmatic_device_needs_six_resources` cites C_exploration_cards/enigmatic-device/1 |
| pax-1.0 | `relics:metalivoidarmaments` | relics | a | tests/engine/test_legal_windows.py:1338 `test_metali_void_armaments_round_one_offer_has_a_bot_answer` (funcname) |
| pax-1.0 | `relics:obsidian` | relics | a | tests/factions/test_firmament.py:296 `test_the_firmament_becomes_the_obsidian` |
| pax-1.0 | `relics:quantumcore` | relics | c | tests/test_relics.py:1 (no effect test names it) |
| pax-1.0 | `relics:shard` | relics | a | tests/rulings_general/test_rulings_relics.py:671 `test_shard_passes_only_with_legendary_or_home_planets` cites C_relics/shard-of-the-throne/1 |
| pax-1.0 | `relics:sigma_forgotten` | relics | a | tests/test_relics.py:1517 `test_forgotten_is_the_thirtieth_pax_relic` cites C_relics/the-forgotten/1 |
| pax-1.0 | `relics:titanprototype` | relics | a | tests/factions/test_flows_yssaril.py:190 `test_ssruu_kopiuje_jr_xs455_o_przez_api` (assert:assert "titanprototype" not in _me(flow, flow.other)[) |
| pax-1.0 | `technologies:bs` | technologies | a | tests/factions/test_flows_absol.py:818 `test_maw_pays_for_a_technology_exhaust` (assert:assert "bs" not in player["exhausted_technologies"], ) |
| pax-1.0 | `technologies:cr2` | technologies | d | src/audit/compliance_sweep.py:818 (_via_unit_reason, inverse direction) |
| pax-1.0 | `technologies:cv2` | technologies | d | src/audit/compliance_sweep.py:818 (_via_unit_reason, inverse direction) |
| pax-1.0 | `technologies:dd2` | technologies | d | src/audit/compliance_sweep.py:818 (_via_unit_reason, inverse direction) |
| pax-1.0 | `technologies:dn2` | technologies | d | src/audit/compliance_sweep.py:818 (_via_unit_reason, inverse direction) |
| pax-1.0 | `technologies:dxa` | technologies | a | tests/factions/test_deepwrought.py:356 `test_doctor_carrina` (assert:assert technology.plan_research(work, registry, "p2",) |
| pax-1.0 | `technologies:inf2` | technologies | a | tests/rulings_general/test_rulings_units.py:199 `test_infantry_ii_on_card_returns_to_reserve_without_a_home_planet` cites C_units/infantry-ii/1 |
| pax-1.0 | `technologies:md` | technologies | a | tests/factions/test_saar.py:964 `test_magen_piechota_przy_doku_w_przestrzeni` cites C_technology/magen-defense-grid-omega-omega/6.1 |
| pax-1.0 | `technologies:pds2` | technologies | d | src/audit/compliance_sweep.py:818 (_via_unit_reason, inverse direction) |
| pax-1.0 | `technologies:sd2` | technologies | a | tests/rulings_general/test_rulings_units.py:241 `test_space_dock_has_no_capacity_but_holds_three_fighters` cites C_units/space-dock/1 |
| pax-1.0 | `technologies:ws` | technologies | a | tests/factions/test_muaat.py:215 `test_prototype_war_sun_dane` cites C_units/war-sun/1.1 |
| pax-1.0 | `technologies:x89c4` | technologies | a | tests/factions/test_bastion.py:410 `test_proxima_reports_cancelled_hits_after_a_hit_doubler` cites C_technology/x89-bacterial-weapon-omega-omega/2 |
| pax-1.0 | `units:argent_destroyer2` | units | a | tests/factions/test_argent.py:289 `test_swa2_wyniki_9_10_niszcza_piechote_w_przestrzeni` cites F_argent/strike-wing-alpha/1 |
| pax-1.0 | `units:crimson_destroyer2` | units | a | tests/factions/test_crimson.py:571 `test_exile_one` cites F_rebellion/exile/1 |
| pax-1.0 | `units:l1z1x_dreadnought2` | units | a | tests/factions/test_l1z1x.py:472 `test_super_dreadnought_ii` (funcname) |
| pax-1.0 | `units:mahact_infantry2` | units | a | tests/factions/test_mahact.py:384 `test_legionnaire_jedna_decyzja_na_jednostke` cites F_mahact/crimson-legionnaire/1 |
| pax-1.0 | `units:muaat_warsun2` | units | a | tests/test_pax_unit_upgrades.py:670 `test_pax_war_sun_supernova_ends_with_the_turn` cites C_technology/prototype-war-sun-ii/3 |
| pax-1.0 | `units:naalu_fighter2` | units | a | tests/factions/test_naalu.py:503 `test_hcf2_statystyki_i_ruch_bez_transportu` (assert:assert unit is not None and unit.id == "naalu_fighter) |
| pax-1.0 | `units:nomad_flagship2` | units | a | tests/factions/test_nomad.py:245 `test_memoria_sasiaduje_z_mechami` cites F_nomad/memoria/1 |
| pax-1.0 | `units:sardakk_dreadnought2` | units | a | tests/factions/test_rulings_sardakk.py:187 `test_exotrireme_tylko_cudze_i_sustain_nie_chroni` cites F_norr/exotrireme/1.1 |

## Proposed fix slices (one ticket each, owner builder)

1. **Sweep attribution for explores/planets (no new tests).** Add `C_exploration_cards`/`C_legendary_planets` to `CARD_FILES` and fix the omega slug mismatch in `_named_by`; then add `@ruling(...)` to the already-existing tests the (a) rows cite (`tests/test_exploration.py`, `tests/test_legendary_planets.py`, `tests/test_frontier_cards.py`, `tests/rulings_general/test_rulings_exploration.py`, `tests/rulings_general/test_rulings_legendary_planets.py`). Owns: `tests/rulings.py`, `src/audit/compliance_sweep.py`, `tests/test_ruling_coverage.py`, plus the five test files named. Expected effect: most (a) explores/planets flip to `ok`; watch `general_contract` (`tests/rulings.py:225-232`) newly requiring sections - that is the point, and any section it exposes goes to slice 2.
2. **Exploration archetype ruling tests.** One parametrized `@ruling` test per untested archetype (Core Mine, Keleres Ship, Lost Crew copy 2 is already (a)-sibling, Lazax Survivors, Major/Minor Entropic Field, Mercenary Outfit, Merchant Station, Dyson Sphere / Mining World / Rich World / Paradise World attachments) in `tests/rulings_general/test_rulings_exploration.py` (with `tests/test_exploration.py` only if a mechanic needs it). Owns: `tests/rulings_general/test_rulings_exploration.py`, `tests/test_exploration.py`. Covers all 17 (c) explores per set at archetype level, not per catalog copy.
3. **Leftover (c) ruling tests.** `action_cards:blitz`, `action_cards:probe`, `relics:quantumcore`, `genericcards:assail` (both sets), `agendas:absol_affirmation` + `agendas:absol_limits` (PAX only). Owns: `tests/test_action_cards.py`, `tests/test_relics.py`, `tests/factions/test_firmament.py`, `tests/test_pax_agendas_4.py` (or the `tests/test_pax_agendas_*.py` file the director picks per `docs/rules_pax/C_agendas.md` section).
4. **Planet offer flow scenarios.** `planets:illusion`, `planets:phantasm` (both sets; player exhausts the card and places fighters - the only (b) rows). Add an API scenario through the flow harness and extend the flow guard's known set so `@covers("planets:...")` is legal. Owns: `tests/factions/test_flows_planets.py` (new), `tests/factions/test_flow_coverage.py`. Note: slice 1 must land first or land together, since the guard extension is what lets these rows ever leave `untested`.
5. **Unit-upgrade technology bucket decision.** `technologies:cr2/cv2/dd2/dn2/pds2` (both sets, class (d) via-unit inverse): either teach the sweep the inverse via-unit case in `_via_unit_reason` (`src/audit/compliance_sweep.py:818-839`) or add `@ruling` unit-upgrade tests citing `C_units` sections. Owns: `src/audit/compliance_sweep.py`, `tests/rulings_general/test_rulings_units.py`. Small, self-contained; do not bundle with slice 1.

## Spot-checks (suspects, not findings)

Read by hand: `action_cards:blackmarketdealing` (genuine assert), `action_cards:crashlanding`/`summit` (genuine tests exist past the first hit), `planets:mallice`/`industrex` (genuine `tests/test_legendary_planets.py` tests), `explores:lc1` (genuine frontier resolve), `technologies:md_c1`/`x89` (slug mismatch confirmed in the cited tests), `explores:aw1` (cited test is about commodity caps - archetype-level, hence suspect). Found and downgraded false positives from the raw heuristics: `explores:ds` (hit was `@covers("technologies:ds")`), `explores:pw` (a variable named `pw`), `explores:warfare` (Hel Titan strategy card, not the explore), `action_cards:blitz` (Argent commander's Blitz, not the action card), `action_cards:probe` (a variable), `relics:quantumcore` (Siphon setup fixture), `explores:ms1/mo1` (fixture cards in other components' tests), `technologies:cr2/cv2/dd2/dn2` (research-gating tests only, hence (d) not (a)), `genericcards:assail` (visibility only). The remaining (a) rows carry the same risk in miniature - treat the (a) count as an upper bound pending slice 1's per-test `@ruling` pass.

No tests were run in this wave (per instructions); no file outside this report was changed.
