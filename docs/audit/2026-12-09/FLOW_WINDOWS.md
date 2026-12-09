# Flow-scenario window snapshots: 1913 scenarios, 2026-12-09

Ticket: T-0258. Records and saves only; nothing in `src/` was changed.

The random fuzz games (T-0252, T-0253) never reach some windows — rare relics, a faction ability
that needs a precise board, a PAX-only decision. Every interactive component already has an API
scenario that puts the game exactly in that moment (`tests/factions/test_flows_*.py`). This run
makes those scenarios leave a loadable game behind at every decision window they pass through, so
the screenshot sweep (T-0256) can open every window the game has, not only the ones luck reached.

## Run

```
CUSTODIAN_DUMP_WINDOWS=fuzz_reports/windows uv run pytest -q -n 4 tests/factions
uv run python -m tests.window_dump fuzz_reports/windows
```

- **1913 passed**, 175 s at `-n 4`, while T-0252's official fuzz re-run was holding 10 CPUs. The
  same suite with the variable unset is 1913 passed in 79.1 s (`-n auto`, same load) and 52.6 s on
  an idle machine.
- 38 tests build several `Flow`s in one test (the seeded retry loops in `test_flows_pax_tech.py`),
  so the run wrote **1744 saves and 416 sidecars**; the merge kept **57 keys / 100 saves** in
  `fuzz_reports/windows/flows/` (at most two per key, 14 keys have one) and deleted the rest.
- What dumping really costs: per step one extra `/state` read, and per **new** key a full
  `GameState` validation, the key computation and a SQLite write — one `EventStore` file of ~49 KB
  per save (1744 of them during the run, pruned to 100 by the merge). No save is rewritten twice
  unless a test re-enters the same key from another `Flow`.
- `tests/test_flow_window_dump.py` exercises the same machinery on throwaway directories, including
  the "variable unset writes nothing" and "``0`` means off" paths.

## Method

- One hook: `Flow._snapshot()`, called after every `post()`/`edit()` step, after `set_deck`, before
  each fixed-length window is released (`/reaction-pause/release`, `/action-card/held/release`) and
  twice in `__init__` — right after `/game/new` (the setup window, **step 1**) and after
  `finish_setup` (**step 2**), so the two setup snapshots do not both claim step 0. It never runs
  when `CUSTODIAN_DUMP_WINDOWS` is unset or `0`.
- Key, save format and index format are **T-0252's**, imported by name from `tests/engine/fuzz.py`:
  `decision_window`, `window_stem` and `write_window_save` (per snapshot), `GameResult` and
  `write_window_index` (the merge). `WINDOW_SURFACES` is imported by the unit test only, as a guard
  that a key names real web-data surfaces. `tests/window_dump.py` adds only the naming, the sidecar
  bookkeeping and the merge — no second key, save or index format.
- One save = one `EventStore` snapshot plus the game's map and seat metadata
  (`AppContext.map_meta`), the format `POST /saves/load` reads (`.db`; `SaveManager` accepts nothing
  else — see T-0252's `## Result` for why not `.json`).
- File name: `<window-stem>__<node-slug>-<digest>-<worker>-<n>.db`. The slug is cut at 60
  characters and two tests can share that prefix, so `<digest>` is taken from the **full** node id,
  `<worker>` is `PYTEST_XDIST_WORKER`, and `<n>` is a per-process sink serial (one test can own
  several `Flow`s). Two sinks — in one test or in two workers — therefore never write the same file.
  Save and sidecar are written to `.tmp` and renamed into place (retried briefly: Windows denies the
  rename while a scanner still holds the fresh file).
- Each sink keeps its index entries and any snapshot errors in
  `flows/_windows/<node>-<digest>-<worker>-<n>.json`. `python -m tests.window_dump [DIR]` folds the
  sidecars and a previous `index.json` into `flows/index.json` (T-0252's writer: two verified saves
  per key, the rest pruned), tolerates and reports a truncated sidecar instead of aborting, writes
  `flows/dump_errors.json` when a snapshot failed or a sidecar was unreadable, and removes the
  sidecars.
- Index entries are the fuzzer's entry fields **plus `game_content`** (`official` / `pax-1.0`); a
  test pins that delta so a new fuzzer field breaks it. `content` stays `flows` — the fuzzer groups
  its index by it, and the merge drops any row naming another folder, so a flow row can never
  rewrite `official/` or `pax/`.
- `scenario` is the **full** pytest node id (the report groups by test; the file name keeps only the
  slug + digest).

## Verification

- All **100** saves were opened through the real `POST /saves/load` on a fresh app and re-keyed with
  the game's own registry: **100 checked, 0 failures**, the recorded seat/round/phase match, and no
  `.db` on disk is missing from the index.
- `flows/dump_errors.json` does not exist: no snapshot failed and no sidecar was truncated.
- Scenarios that failed during the run: **none** — the flow suite is exactly as green with the
  variable set as without it. (The first re-run had 5 red tests from `os.replace` sharing violations
  on this Windows box; the rename retry fixed it and the final run was clean. Those were not rule
  findings.)
- Unit tests (`tests/test_flow_window_dump.py`, 9 cases) cover: a save + index entry per key and
  every key reloaded; two `Flow`s in one test; two node ids sharing the 60-character prefix in
  "different workers"; the fuzzer entry field parity; setup steps counted; the merge leaving another
  content index alone; a truncated sidecar; a failing snapshot recorded instead of raised; unset and
  `0` writing nothing. Anti-vacuity runs are in the ticket's `## Result`.

## Reached

57 keys over **15 of the 16** `WINDOW_SURFACES` values (`thundersEdge` missing):

| Surface | keys where primary | keys where open |
|---|---|---|
| `pendingWindow` | 12 | 12 |
| `pendingStrategy` | 10 | 10 |
| `activeCombat` | 6 | 6 |
| `reactionPause` | 6 | 12 |
| `activeInvasion` | 5 | 5 |
| `agendaPhase` | 5 | 5 |
| `status` | 3 | 3 |
| `heldPlay` | 2 | 2 |
| `pendingOffers` | 2 | 2 |
| `activeExploration`, `productionGrant`, `tacticalStep`, `setup`, `phase`, `transactionTables` | 1 each | `productionGrant` 2 |
| `thundersEdge` | 0 | 0 |

Values reached: all 5 invasion phases; `activeCombat` space AFB/ROLL/RETREAT/DONE and ground
ROLL/DONE; all 6 reaction-pause kinds; 5 of 6 agenda steps; all 3 status steps; 10 primary-ability
steps (`agenda_order`, `choose_free_players`, `choose_speaker`, `choose_system`, `distribute`,
`ready_planets`, `research`, `research_paid`, `score_and_draw`, `spend_influence`); 6 of 7
`WindowType` values; offer classes `generic` and `research`; `setup=SECRETS`; `phase=strategy`;
`transactionTables`; `tacticalStep=PRODUCTION`; `productionGrant`; `activeExploration`.

The saves come from **55 distinct scenarios**, 21 of them PAX; game steps in the index run 1..20.

## Only from the flows

`fuzz_reports/windows/official/index.json` is **absent at the time of writing**: T-0252's re-run
wiped and is rebuilding that folder (3666 `.db` files, the index is written at the end). The
key-by-key diff against the official run therefore cannot be computed here — T-0259 owns the
combined matrix, and the PAX index will come from T-0253.

Against the first official run as it is recorded in `FUZZ_OFFICIAL.md` (92 keys):

- `transactionTables` is the one surface that run explicitly lists as **known but not reached**;
  the flows have it (2 saves, `test_flows_cabal.py`).
- The flows reach the windows the random games rarely assemble: all 5 invasion phases, all 6
  reaction-pause kinds, 10 primary-ability steps, both the `ground` and `space` battle windows, and
  the AGENDA-phase variants of `pendingWindow`/`pendingOffers`/`heldPlay`.
- 21 of the 55 scenarios are PAX (`game_content = pax-1.0`), so PAX-only windows are already
  available to T-0256 before the PAX fuzz index lands.

## Not reached by the flows

- `thundersEdge` (Fracture ingress / Thunder's Edge placement) — no crafted scenario builds that
  board; the fuzz run has both variants.
- `setup=CUSTODIANS` and `setup=OBJECTIVES` — `finish_setup` plays both stages inside one helper
  call, so only `setup=SECRETS` (the state right after `/game/new`) is captured.
- `agendaPhase=COMPLETE`, `pendingWindow=CAPACITY`, and the `deal` / `pools` / `hyperlane` offer
  classes (the latter two are PAX cards nobody's flow exercises yet).

## Before opening a flow save (inputs for T-0256)

- **Re-key with the registry of the save's own `game_content`, never the base official registry.**
  A PAX state evaluated with the official registry crashes where a PAX law needs its own
  components — reproduced on this run's `pendingOffers=research` save (`Wormhole Research`):
  `ValueError: Cannot read the prerequisites per wormhole type of law 'wormhole_research'`, raised
  from `agendas_pax_5._wh_research_inputs` (`src/core/hooks/agendas_pax_5.py:594`). The server does
  this correctly through `AppContext.registry`; a helper must not pass the official registry itself.
- **The fixed-length windows carry the test clock.** The harness pins the server clock at
  `1_000_000.0`, so a save written during a reaction pause or a held play has `opened_at =
  1_000_000` (and a `closes_after` derived from it) instead of a real epoch time: the banner loads,
  but a client counting down against the wall clock shows the window as already expired. Open those
  saves with the window treated as "here", not by its deadline.

## Not covered (as the ticket allows)

- `tests/engine/test_parity_components.py` and `tests/engine/test_parity_social.py` reach rare
  windows by driving `BotTable` directly — not the flow harness, and there is no shared client to
  wrap without editing `tests/engine/driver.py` — so they leave no snapshots here.
- T-0253's PAX fuzz run and its `pax/index.json`.

## Files

`fuzz_reports/windows/flows/index.json` + 100 `.db` saves (git-ignored; no `dump_errors.json`).
Code: `tests/window_dump.py`, `tests/factions/flow_harness.py`, `tests/test_flow_window_dump.py`.

Full key list (`scenario` shortened by dropping the `tests/factions/` prefix):

| Key | Seat | Phase | Files | Game content | First scenario |
|---|---|---|---|---|---|
| `activeCombat=ground.DONE` | p1 | ACTION | 2 | official | `test_flows_bastion.py::test_liberate_readies_the_conquered_planet` |
| `activeCombat=ground.ROLL` | p1 | ACTION | 2 | official | `test_flows_bastion.py::test_liberate_readies_the_conquered_planet` |
| `activeCombat=space.AFB` | p1 | ACTION | 2 | official/PAX | `test_flows_argent.py::test_ambuscade_dodatkowa_kosc_afb_i_zwrot` |
| `activeCombat=space.DONE` | p1 | ACTION | 2 | official | `test_flows_argent.py::test_raid_formation_argent_wybiera_statki` |
| `activeCombat=space.RETREAT` | p1 | ACTION | 2 | official | `test_flows_ralnel.py::test_last_dispatch_when_the_flagship_retreats` |
| `activeCombat=space.ROLL` | p1 | ACTION | 2 | official | `test_flows_argent.py::test_raid_formation_argent_wybiera_statki` |
| `activeExploration` | p1 | ACTION | 2 | official/PAX | `test_flows_empyrean.py::test_multiverse_shift_frontier_tokens` |
| `activeInvasion=BOMBARDMENT` | p1 | ACTION | 2 | PAX | `test_flows_argent.py::test_pax_trrakan_remote_bombardment` |
| `activeInvasion=COMMIT` | p1 | ACTION | 2 | PAX | `test_flows_absol.py::test_direct_hit_destroys_a_landed_ground_force_through_the_api` |
| `activeInvasion=ESTABLISH` | p1 | ACTION | 2 | official | `test_flows_bastion.py::test_liberate_readies_the_conquered_planet` |
| `activeInvasion=GROUND_COMBAT` | p1 | ACTION | 2 | official | `test_flows_bastion.py::test_liberate_readies_the_conquered_planet` |
| `activeInvasion=SPACE_CANNON_DEFENSE` | p2 | ACTION | 2 | PAX | `test_flows_absol.py::test_direct_hit_destroys_a_landed_ground_force_through_the_api` |
| `agendaPhase=COUNTED` | p2 | AGENDA | 2 | PAX | `test_flows_absol.py::test_arms_reduction_against_places_ships_without_research` |
| `agendaPhase=RESOLVED` | p2 | AGENDA | 2 | PAX | `test_flows_absol.py::test_arms_reduction_against_places_ships_without_research` |
| `agendaPhase=REVEAL` | p2 | AGENDA | 2 | PAX | `test_flows_absol.py::test_arms_reduction_against_places_ships_without_research` |
| `agendaPhase=TIEBREAK` | p2 | AGENDA | 2 | official/PAX | `test_flows_absol.py::test_confusing_legal_text_role_through_the_api` |
| `agendaPhase=VOTE` | p2 | AGENDA | 2 | PAX | `test_flows_absol.py::test_arms_reduction_against_places_ships_without_research` |
| `heldPlay` | p2 | AGENDA | 2 | PAX | `test_flows_absol.py::test_confusing_legal_text_role_through_the_api` |
| `heldPlay\|reactionPause=unit.sustain_damage.after` | p2 | ACTION | 1 | official | `test_rulings_mentak.py::test_ambush_sustain_direct_hit_reflective` |
| `pendingOffers=generic` | p2 | AGENDA | 2 | official/PAX | `test_flows_absol.py::test_research_grant_researches_normally` |
| `pendingOffers=research` | p2 | AGENDA | 1 | PAX | `test_flows_absol.py::test_wormhole_research_through_the_api` |
| `pendingStrategy=agenda_order` | p2 | ACTION | 1 | PAX | `test_flows_winnu.py::test_pax_mathis_after_a_real_secondary` |
| `pendingStrategy=choose_free_players` | p2 | ACTION | 1 | official | `test_flows_cabal.py::test_stillness_of_stars_po_trade_rywala` |
| `pendingStrategy=choose_speaker` | p1 | ACTION | 1 | PAX | `test_flows_winnu.py::test_pax_mathis_after_a_real_secondary` |
| `pendingStrategy=choose_system` | p1 | ACTION | 1 | official | `test_flows_xxcha.py::test_peace_accords_po_diplomacy` |
| `pendingStrategy=distribute` | p1 | ACTION | 1 | PAX | `test_flows_firmament.py::test_pax_enervate_performs_one_borrowed_strategic_action_per_puppet` |
| `pendingStrategy=ready_planets` | p1 | ACTION | 1 | official | `test_flows_xxcha.py::test_peace_accords_po_diplomacy` |
| `pendingStrategy=research` | p2 | ACTION | 2 | official | `test_flows_deepwrought.py::test_aello_discount_in_the_research_payment` |
| `pendingStrategy=research_paid` | p2 | ACTION | 2 | official | `test_flows_deepwrought.py::test_aello_discount_in_the_research_payment` |
| `pendingStrategy=score_and_draw` | p1 | ACTION | 1 | PAX | `test_flows_firmament.py::test_pax_enervate_performs_one_borrowed_strategic_action_per_puppet` |
| `pendingStrategy=spend_influence` | p1 | ACTION | 2 | official/PAX | `test_flows_firmament.py::test_pax_enervate_performs_one_borrowed_strategic_action_per_puppet` |
| `pendingWindow=COMBAT_ASSIGN_HITS` | p2 | ACTION | 2 | official/PAX | `test_flows_absol.py::test_pax_salvage_is_playable_with_nothing_to_capture_through_the_api` |
| `pendingWindow=COMBAT_ASSIGN_HITS\|reactionPause=unit.sustain_damage.after` | p1 | ACTION | 2 | official | `test_rulings_yin.py::test_devotion_sustain_potem_direct_hit` |
| `pendingWindow=COMBAT_RETREAT` | p1 | ACTION | 2 | PAX | `test_flows_argent.py::test_pax_trrakan_remote_afb` |
| `pendingWindow=COMBAT_RETREAT\|productionGrant` | p1 | ACTION | 1 | official | `test_flows_crimson.py::test_splicer_opens_the_production_window` |
| `pendingWindow=FLEET_POOL` | p1 | ACTION | 2 | official/PAX | `test_flows_absol.py::test_the_forgotten_produces_units_and_changes_hands_through_the_api` |
| `pendingWindow=REACTION` | p1 | AGENDA | 2 | PAX | `test_flows_absol.py::test_arms_reduction_against_places_ships_without_research` |
| `pendingWindow=REACTION\|reactionPause=agenda.revealed.after` | p1 | AGENDA | 2 | official | `test_flows_keleres.py::test_operation_archon_bez_glosow_przez_api` |
| `pendingWindow=REACTION\|reactionPause=economy.commodities_replenished.when` | p1 | ACTION | 1 | official | `test_flows_cabal.py::test_stillness_of_stars_po_trade_rywala` |
| `pendingWindow=SPACE_CANNON` | p1 | ACTION | 2 | PAX | `test_flows_argent.py::test_pax_trrakan_remote_space_cannon` |
| `pendingWindow=STRATEGY_SECONDARY` | p1 | ACTION | 2 | official | `test_flows_cabal.py::test_stillness_of_stars_po_trade_rywala` |
| `pendingWindow=STRATEGY_SECONDARY\|reactionPause=economy.commodities_replenished.when` | p1 | ACTION | 1 | official | `test_flows_naaz.py::test_perfect_synthesis_przez_api` |
| `pendingWindow=STRATEGY_SECONDARY\|reactionPause=strategy.action.when` | p2 | ACTION | 2 | PAX | `test_flows_absol.py::test_imperial_primary_draws_a_secret_with_affirmation_against` |
| `phase=strategy` | p2 | STRATEGY | 2 | PAX | `test_flows_absol.py::test_arms_reduction_against_places_ships_without_research` |
| `productionGrant` | p1 | ACTION | 2 | PAX | `test_flows_absol.py::test_the_forgotten_gives_the_card_when_production_is_skipped_through_the_api` |
| `reactionPause=agenda.revealed.after` | p1 | AGENDA | 2 | PAX | `test_flows_absol.py::test_arms_reduction_against_places_ships_without_research` |
| `reactionPause=combat.won.after` | p1 | ACTION | 1 | official | `test_flows_nekro.py::test_osobliwosc_w_walce_i_acidos` |
| `reactionPause=economy.commodities_replenished.when` | p1 | ACTION | 2 | official | `test_flows_hacan.py::test_masters_of_trade_follow_trade_bez_zetonu` |
| `reactionPause=phase.end` | p2 | STRATEGY | 1 | official | `test_flows_naalu.py::test_gift_of_prescience_na_koncu_fazy_strategii` |
| `reactionPause=strategy.action.when` | p2 | ACTION | 2 | PAX | `test_flows_absol.py::test_imperial_primary_draws_a_secret_with_affirmation_against` |
| `reactionPause=unit.sustain_damage.after` | p2 | ACTION | 2 | official/PAX | `test_flows_absol.py::test_direct_hit_destroys_a_landed_ground_force_through_the_api` |
| `setup=SECRETS` | p1 | STRATEGY | 2 | PAX | `test_flows_absol.py::test_arms_reduction_against_places_ships_without_research` |
| `status=COMPLETE` | p2 | STATUS | 2 | PAX | `test_flows_absol.py::test_arms_reduction_against_places_ships_without_research` |
| `status=REDISTRIBUTE` | p1 | STATUS | 2 | PAX | `test_flows_absol.py::test_arms_reduction_against_places_ships_without_research` |
| `status=SCORE_OBJECTIVES` | p1 | STATUS | 2 | PAX | `test_flows_absol.py::test_arms_reduction_against_places_ships_without_research` |
| `tacticalStep=PRODUCTION` | p1 | ACTION | 2 | official | `test_flows_argent.py::test_trilossa_przenosi_wyprodukowana_piechote` |
| `transactionTables` | p1 | ACTION | 2 | official | `test_flows_cabal.py::test_transakcja_zwraca_przechwycony_statek` |
