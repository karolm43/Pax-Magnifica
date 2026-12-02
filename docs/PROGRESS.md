# Project Progress — Custodian Engine

This file tracks work status between sessions. Updated at the end of every block.
Older, completed blocks (Phase 1 → B17 Nekro, 2026-11-28) are in `PROGRESS_ARCHIWUM.md` (read selectively).

> **Current stage:** E8 (REFEREE engine) + hooks: action cards (142/142), relics (23/23 active), general technologies (33/33),
> objectives (80/80), strategy cards (8/8), official agendas (50/50) ✅; **30/30 factions** done (Waves 1–2 ✅, Wave 3: I1 Capture + Cabal + Titans + I2 tokens 🔧 + I3 adjacency + Creuss + Empyrean + Nomad + Yssaril + Mahact + Nekro + Keleres, Wave 4: I4 Coexistence + Deepwrought + Last Bastion + Crimson Rebellion ✅);
> **bot:** B0–B1, B3 ✅, B2 core, next B4 (arena) / B5 (`docs/bot/PLAN.md`).
> Coverage status: `POKRYCIE_HOOKOW.md` (generated, **703 hooks**). Rules: `RULES.md` 29, 43, 53, 65.

## Engine Stage Status

| Stage | Scope | Status |
|---|---|---|
| Phase 1 | Digital board + God-Mode (data, map, setup, editing, Undo) | ✅ completed |
| F0–F18 | Migration to `ti4_web` frontend + player panels + God-Mode UI + Tactical Window / Player Command Banner | ✅ completed |
| E1–E2 | Phases + turn order + strategy phase | ✅ completed |
| E3 | Tactical action (activation, batched movement, flight replay, Space Cannon, combat, invasion, production) | ✅ completed |
| E4 | Component control (exhaust/refresh) + RMB menu | ✅ completed |
| S | Strategy cards 1–8: primary + secondary (`core/strategy_cards/`) | ✅ completed |
| E8 | REFEREE engine: rule validation + timing windows (T1–T9 + reaction pacing, AFK decay, component mutes) | 🔧 in progress (0 open ruling gaps, 0 unemitted discrete events) |
| C | Central points C1–C9 (architecture guard) | ✅ completed |
| H1–H3 | Hooks: registry, MODIFY/PERMIT/FORBID points, coverage report (703 hooks) | ✅ completed |
| H1b | Reactions with rewind: hold-play (Sabotage) + hold-rewind (HOLD) | ✅ (RULES.md 53.6, 53.7) |
| H4 | Action cards: ACTION + window reactions + drag-from-hand | ✅ 142/142 |
| — | Relics (23/23 active), general technologies (33/33), objectives (80/80 automatic) | ✅ |
| E6 | Agenda phase (voting, tie-breaking, laws); agenda effects | ✅ full phase + official deck effects (50/50); ⬜ Absol (13+60) |
| H5 | Factions: abilities, leaders, PNs, breakthroughs, faction techs | ✅ **all factions** (Waves 1–4 ✅ incl. Ral Nel and Firmament/Obsidian; techs 98/102, leaders 100/102, abilities 73/73, PNs 39/40, breakthroughs 31/31, units 78/90 - `POKRYCIE_HOOKOW.md`) |
| — | Exploration cards & Galactic Events (0/20) | ✅ Exploration (80/80); ⏸️ Galactic Events (0/20, deferred) |
| N | Network: N0 `actor_id` ✅, N1 tokens ✅, N2 projection ✅, N3 saves ✅, N5 part 1 ✅, N4 per-game lock ✅ | ✅ |
| QA | pytest-xdist/testmon, ruff, mypy --strict, E2E Playwright (solo + host/guest), ruling coverage guard | ✅ |

**Next steps (order):**
1. **AI Bot (`docs/bot/PLAN.md`):** B4 (`arena`) → B5 (`legal_actions` for tactical action, combat, action cards) → B6 (`fast` state) → algorithms (evaluation, combat MC, RHEA).
2. **Gaps & audit:** ruling debt (`tests/rulings_debt.json`); `rulings_status.json` has 0 `gap` entries and `OKNA_CZASOWE.md` 0 unemitted discrete events (2026-11-30).
3. **Deferred (user decision 2026-11-27 — not doing for now):** Galactic Events (0/20), Absol agendas (13+60), general binding deals, hyperlanes, global `cannot` arbitration / interleaved `REACTION` offers.

> Full history of completed blocks with details: `PROGRESS_ARCHIWUM.md`.


## Faction sweep: 33/33 implemented factions, four regressions fixed (2026-12-02)

- Ran `uv run python -m tests.engine.fuzz --faction all --games 33 --rounds 4 --jobs 8
  --web-data-every 10 --components`: one 4-round mixed game per implemented faction, 14,530
  steps. 29 games OK, 4 failed; 267/740 components fired (216 hooks).
- Fixed the four failures:
  - `check_invariants` compared commodities with the raw sheet field; a space station raises the
    effective value through `economy.commodity_value` (seeds 3/33 false positives).
  - `battle_retreat` had no `cargo`/`token_pool` in the action catalog; the HTTP route rejects a
    missing cargo when it is a real choice (seed 11). Added `RetreatCargoItem`,
    `retreat.default_cargo`, the generator sends the engine's default load, and the bot HTTP body
    carries cargo/tokenPool.
  - `--faction all` could seat a Keleres variant with its mentor (seed 16). `_mentor_safe` plus
    forced-seat exclusions now build a legal lineup (The Tribunii, RULES.md 62.25).
  - `investments` offered an all-zeros default ("Place exactly 5 trade goods"); `sum_group` now
    spreads 5 TG over at least 3 strategy cards.
- Regressions: seeds 3/11/16/33 added to `tests/engine/fuzz_seeds.json`; all four replay clean
  (485/686/557/538 steps). `test_fuzz_games` 10/10, fuzzer probes + reaction tests 57 passed.
- Open generator-quality (not failures): `agenda_continue` can be offered while another player is
  over the hand limit, and `tactical_end` while another player has a pending production grant;
  core rejects both and the fuzzer tries another candidate.


## Technology sweep: all 86 official technologies owned and used (2026-12-02)

- New `tests/test_technologies_smoke.py`: one rich action-phase state (four players, home and
  non-home planets of every trait, ships, structures, ground forces, trade goods, command tokens,
  action cards, a held play, scored secrets) and, for every card of the active technology deck:
  - `ACTION` technologies: build the form (`technology_abilities.form`) and execute the effect
    (`run_action_effect`) with the first/last valid answers,
  - free abilities: `use_free_ability`,
  - unit upgrades: `combat.resolve_unit_variant` must return the required variant,
  - every other technology: a registered `technologies:<id>` hook.
- Context fallbacks: Genetic Recombination is retried on an agenda state, Instinct Training uses
  the held-play window, Hegemonic Trade Policy during a PRODUCTION step. I.I.H.Q. Modernization is
  data-checked as granting the same-named Keleres breakthrough (its effect lives there).
- Result (87 tests, 2.7 s): 86/86 technologies, 0 FAIL/CRASH. 34 OK (9 ACTION + 2 free abilities
  + 23 unit upgrades) and 52 `OK_PASSIVE` (hook registered, not triggered at this step). Checks:
  resolved path, JSON round-trip, stateless invariants, VP ledger, plastic supply, command-token
  conservation and input immutability. Report: `.pytest_cache/technologie_smoke.md`.
- Scope: this is the effect/form layer, not the component-action gate (one action per turn) -
  that stays in `test_technologies_actions.py` / `test_component_action.py`. Passive tech correctness
  stays in the targeted technology/rulings tests; the sweep shows which hooks the test state did
  not trigger.


## Agenda sweep: all 50 agendas reveal, vote and resolve (2026-12-01)

- New `tests/test_agendas_smoke.py`: one rich four-player agenda state (home + non-home planets
  of every trait, laws in play, generic techs, scored secrets, action cards, units, demo grid),
  then for every card of the active agenda deck: reveal (COUNTED pause included), every player
  votes for each tested outcome, the speaker breaks a tie, `confirm_outcome` resolves it.
- Outcomes per agenda: all for For/Against laws, player elections, laws, strategy cards, secrets
  and objectives; first/middle/last for long planet lists. Checks: resolved outcome, JSON
  round-trip, `check_invariants`, VP recomputation, plastic supply, command-token conservation,
  input immutability. Report: `.pytest_cache/agendy_smoke.md`.
- Result (51 tests, 3.5 s): 50/50 agendas, 138 outcome cases, 0 FAIL/CRASH. 75 cases fire a
  resolution-time hook; 63 are `OK_PASSIVE` - a passive law (Minister of Commerce) or an optional
  owner effect (Committee Formation, Research Grant Reallocation) that needs its own trigger/offer.
- This is a smoke, not a correctness oracle for a passive law's later effect (those stay in the
  targeted/rulings tests): it proves every agenda can be revealed, voted and resolved without
  crashes, state loss or invariant breaks.


## Fuzzer parity: presence after the action, legal rider defaults (2026-12-01)

- `apply_and_settle` recorded "I'm back" presence BEFORE the action, while the HTTP middleware
  records it AFTER the handler commits. An action that opens a reaction window and asks the actor
  reset `responded` in the catalog only, so the fuzzer smoke failed on seeds 2/11/125
  (`strategy_play` / `agenda_reveal`: fields differ `['players']`). Presence is now applied after
  the step and settled as its own snapshot (`reaction_prefs.PRESENCE_LABEL`), exactly like
  `StateService.replace_state`.
- `probe_illegal` still expected a presence snapshot from a REJECTED request; H10 forbids it.
  A rejected probe now requires the state and `state_seq` to stay untouched.
- Generator: `lead_rider`'s all-zeros token distribution was the first candidate and always
  rejected ("Distribute exactly 3 command tokens"). `offer_inputs.sum_group` marks number inputs
  that must add up to a total; `minimal_params` spreads the total round-robin (1/1/1, not 3/0/0).
  Predictive Intelligence uses the same form.
- Tests: `test_offer_inputs_structure.py::test_sum_group_minimal_answer_is_a_legal_distribution`;
  fuzzer seeds 1/2/11/125 replay clean (0 failures, 0 rejected default candidates).


## Versioned saves: old game files load again (2026-12-01)

- Every snapshot carries `schema_version` now (new column in `snapshots`, added idempotently by
  `EventStore._migrate_snapshots`; legacy rows keep `NULL` = version 0). Reads go through
  `core/save_migrations.load_state`: migrate first, validate after.
- Version 0→1 is `prune_unknown` — it recursively drops fields today's model no longer has
  (guided by field annotations), so removing a field no longer breaks every older file. A
  missing *required* field is still a validation error, and a save from a newer build is
  refused with an explicit message (RULES.md 44.4).
- Verified on the real files: `saves/game-20261129-195716.db` (previously failed with
  `auto_scored: Extra inputs are not permitted`) and the `.broken-…` copy now load (round 1,
  six players).
- Tests: `tests/test_save_migrations.py` — legacy top-level and nested fields, current payload
  left untouched, newer version refused, `EventStore` reads a legacy row and writes new rows
  with the current version.


## WebSocket identities are revalidated when seats change (2026-12-01)

- `ConnectionManager` stores the seat token and origin of every socket and re-resolves it after
  any `SeatRegistry` change (`seats.on_change` → `mark_stale`). A token that no longer resolves
  closes the socket with **4401 before the next payload**: `revalidate_if_stale` runs at the
  start of both broadcasts and in an outermost HTTP middleware (covers changes with no broadcast,
  e.g. a rotation).
- Rotating a link, kicking a member, a new lobby, starting a game and loading a save no longer
  keep feeding a kicked or outdated client that seat's own projection (hand, secret objectives).
  A seat that merely moves keeps the socket and receives the new projection.
- Tests: `tests/test_ws_revalidate.py` (rotate, kick, stale-before-broadcast, seat moved, local
  mode survives, end-to-end rotation over `/ws`).


## Action gate: production and movement respect the step and open windows (2026-12-01)

- **One temporal gate** (`core/timing.py`): `require_no_open_window` + `require_ready_for_action`
  (limit window, open timing window, card held for reactions, unresolved strategy primary,
  reaction pause — RULES.md 29.2, 42.1, 54.10) and `require_tactical_step`. `activate_system`
  already did three of these checks by hand; it now calls the shared gate (adds limit windows
  and the reaction pause).
- **`production.produce` was legal in every tactical step**, including Space Cannon and Space
  Combat and while a reaction window was open. It now refuses anything but the `PRODUCTION`
  step (RULES.md 33.2). Production that carries a `production_grant` (action card, technology,
  agenda, strategy secondary) has its own window and stays exempt.
- **`movement.move_fleet`** is refused outside the `MOVEMENT` step and while the table waits on
  a window/pause (RULES.md 29.2, 38). Card-driven moves (`core/direct_move.py`) do not use it.
- Tests: `tests/test_action_gate.py` (production per step, window, held card, reaction pause;
  movement per step and with an open window; the shared gate). `tests/test_production.py`
  fixture now runs in the real `PRODUCTION` step; Saar's Chaos Mapping test declines the
  "after you activate" window before moving.
- QA: `pytest -n auto --ignore=tests/engine` → 5,273 passed. Four failures remain and are not
  from this block: `test_deploy_cannot_place_in_scar` and `test_hero_board_fx_guard`
  (`redcreusshero`) are red on `a842916c`; `test_wait_reasons` and the Keleres bot-voting test
  follow the uncommitted engine WIP (`fuzz.check_invariants(round_trip=…)`,
  `legal._agenda_phase(s, ctx, pid)`).


## Audit fixes: rulings CLI, English coverage report, httpx2 (2026-11-30)

- `uv run python -m tests.rulings` no longer crashes with a raw `KeyError` on unknown input: `--help`/no args
  prints usage, an unknown faction or `C_`/`R_` file prints the valid names (exit 2).
- Hook coverage report (`src/audit/hook_coverage.py` -> `docs/POKRYCIE_HOOKOW.md`, `docs/pokrycie_hookow/*`)
  now generated in English (headings, columns, area names); file paths unchanged. The `tests/rulings.py`
  docstrings and the `rulings_debt.json` description are in English too. Hook descriptions in `hooki.md`
  still come from (Polish) hook docstrings.
- Dev dependency `httpx` -> `httpx2` (Starlette `TestClient` deprecation warning); `test_game_lock.py`
  imports `httpx2 as httpx`. After pulling: `uv sync --extra dev`.
- Not done (soft guideline, user decision): splitting `battle.py`, `game_state.py`, `production.py`,
  `rules_hooks.py`, `technology.py` (1,300-2,050 lines each).

## Pre-faction cleanup: decision-moment deal terms, timing emissions, Mercer slots, Keleres `ca` (2026-11-30)

- **Binding deal terms at the decision moment (RULES.md 47.7, R_deals notes 3.2 / 3.4):** new kinds in
  `core/hooks/deal_terms.py` — `space_cannon` (`fire: false` = pass, `fire: true` + `target` = fire; only while the
  giver is the current Space Cannon Offense responder) and `vote` (abstain / all votes for an outcome; only while the
  giver is `current_voter`, bound to the agenda id + outcome kind). Dry run on a clone at placement and at Ready, then
  performed before the exchange through the same central functions as the player's buttons. Editor offers only what
  passes now (planet outcomes = map pick). `rulings_status.json`: 0 `gap` entries.
  ⚠️ ASSUMPTIONS (R47.md 47.7): a deal shot uses no Plasma Scoring / GLS / extra-dice picks; a deal vote spends ALL
  ready planets with influence (Auto = spending), no Predictive Intelligence.
- UI: `dealTermText` reads the new terms in plain English (player names, outcomes named like the agenda window —
  `outcomeLabel` moved to `domains/agenda/outcomeLabel.ts` and shared); `sameTerm` compares every term field (two
  Space Cannon offers no longer toggle together).
- **Timing emissions (RULES.md 54.6):** `triggers.fire(..., WHEN)` at the central points for `planet.exhausted`,
  `economy.resources_spent`, `unit.coexist`, `combat.hits_produced`, `agenda.elected`, `game.faction_in_play`,
  `status.step` (LRR step names 1–8) and `strategy.cards_returned`; `EVENT_INFO.emitted_by` updated.
  `any_time` / `state.condition` = non-event windows (`timing_catalog.NON_EVENT_WINDOWS`); `unit.galvanized` deferred
  to B23 (`DEFERRED_EMISSION`). `OKNA_CZASOWE.md` regenerated: 0 unemitted discrete events. The "ready planets step"
  classifier filter now matches the emitted `ready_cards` step name.
- **Offer inputs:** count condition `oi.when_count_gte(key, n)` (`{"key", "min_count"}`) in `condition_met` and
  frontend `activeInputs`; Field Marshal Mercer `planet_N` appears (and is validated) only after N forces are picked.
  `AUDIT_OFFER_INPUTS.md` regenerated (Mercer no longer flagged).
- **Keleres cruiser code:** `FactionDef.starting_fleet` normalizes `ca` → `cr` at load
  (`models.normalize_starting_fleet`); `FLEET_CODE_TO_BASE_TYPE` no longer accepts `ca` (R02.md).
- Tests: `tests/test_timing_emissions.py`, `tests/test_keleres_fleet_codes.py`, `test_rulings_deals.py` (+4),
  `test_offer_inputs_structure.py` (+2), `test_nomad.py` (+1); vitest `useActionCard`, `DecisionFields`,
  `dealTerms` (+3).

## User decisions on open assumptions: private objective claims (2026-11-30)

- **Action/agenda secret objectives are no longer auto-scored (RULES.md 41.5, ✅ User decision 2026-11-30):**
  `objective_events.offer_secret_if_held` (was `score_secret_if_held`) records a private `ClaimableObjective` in
  `PlayerPrivateState.claimable_objectives`; the holder scores it with `POST /objectives/claim`
  (`objective_events.claim`) or lets it lapse — no public prompt, no auto-score, nothing in Activity until scored.
  Combat claims are bound to that combat (`combat_key`; dropped at the next `battle.start_combat`) and must be scored
  while its window is open; other claims last for the phase (also off-turn). One objective per combat checked at
  claim time. Not counted in `hidden_card_counts`. Removed `GameState.auto_scored` and the `secret_scored`/`auto`
  Activity detail + "scored automatically" toast. Hand endpoint: `claimableObjectives`.
- UI: `ClaimableObjectivesBanner` beside the hand dock (above the combat window), reusing the status panel's
  `ObjectiveRow`; `useBoardEditor.claimObjective`.
- Confirmed as implemented (⚠️ ASSUMPTION → ✅ User decision 2026-11-30): Alastor / Nekro stalemate detection and
  spread-group hit order (R62.md 62.24), coexistence hand-off = first candidate in resolution order (R40.md),
  Al'raith Ix Ianovar two map picks (R62.md). Deferred to the bot stage: bots and `deal_terms` (R47.md 47.7,
  `docs/bot/PLAN.md` B10); bots claiming objectives (`objective_events.claimable`, PLAN B5).
- New state field (`claimable_objectives`) and route (`/objectives/claim`) — restart the backend.
- Tests: `test_objective_events.py` (+8, rewritten for claims), `test_status_api.py` (claim API), converted event
  assertions in `test_objective_rulings.py`, Nekro/Yin/Mentak rulings, agendas/riders/meta rulings,
  `test_elimination.py`, `test_web_data.py`; vitest `ClaimableObjectivesBanner` (+3), `ActivityToasts.auto`.

## B21: Council Keleres (2026-11-30)

- **All three variants** (`keleresa` / `keleresm` / `keleresx`) in `core/hooks/factions/keleres.py`; rules in
  RULES.md 62.25. Setup: a variant never shares the table with its mentor faction (explicit clash = 422, random seats
  avoid it), and the starting-technology decision of RULES.md 16a is implemented.
- **New central points:** `rules_hooks.laws_blank`; Executive Order agendas in the action phase
  (`agenda_phase.agenda_speaker` / `voting_open`, also for bots); off-board planet cards
  (`GameState.offboard_planets`, `card_helpers.controlled` vs `controlled_cards`); tolls (`triggers.unpaid_toll`);
  `neighbors.extra`, `invasion.commit_blocked`, `payment.trade_goods_spent`, `agenda.voided`,
  `ProductionGrant.single_unit` / `restore_used`, `card_draw.reveal_and_draw_matching`.
- **UI:** Council window for Executive Order (trade goods as votes), Custodia Vigilia as a clickable `PlanetCard` in
  elect-planet votes, action cards in the reveal banner, Activity facts `executive_agenda` / `laws_blanked` /
  `commodities_as_tg`, board FX `overwing` / `covenant` / `archon` with sounds (no visual check in a browser yet).
- Every F_keleres ruling has a test. Not covered: Codex-only games (without Thunder's Edge) use the `iihq`
  technology, which has no hooks.
- New state fields and an `/agenda/vote` field - restart the backend.
- Tests: `test_keleres.py`, `test_flows_keleres.py`, `test_setup_factions.py` (+1), `test_activity.py` (+2); vitest
  `describeActivity.keleres`, `keleresFx`, `KeleresFxMarks`.

## 2026-11-30 — B22: The Deepwrought Scholarate (RULES.md 62.26)

- Every component in `core/hooks/factions/deepwrought.py`; both starting technologies are researched
  at setup (the Keleres Tribunii choice waits for them).
- **New central points:** `core/oceans.py` (ocean cards: spent / voted like planet cards, never
  planets; synced after every step), `InvasionState.coexist_planets` + `invasion.HOLDS_INVASION`,
  `technology.RESEARCH_GRANT` / `cost_discounts` / `replace_technology` / `purge_from_deck`,
  `movement.route_bonus`, `promissory_play.stays_after_elimination`.
- **General rule added (R_coexistence notes 3, 10-11):** an already coexisting attacker who commits
  more forces now chooses: keep coexisting or start a ground combat (was: forced combat).
- **UI:** "Coexisting" invasion outcome, Doctor Carrina skip and Aello discount toggles in
  `TechnologyOverlay`, ocean cards in production payment, facts `ocean_card` / `coexisting` /
  `eanautic_dive`, board FX `wavefunction` / `tide` / `dive` with sounds (checked in a headless
  browser on a harness page, not in a full game).
- Tests: `test_deepwrought.py`, `test_flows_deepwrought.py`, `test_activity.py` (+1); vitest
  `deepwroughtFx`, `describeActivity.deepwrought`, `techModel` (+1). Every F_deepwrought ruling has a
  test; R_exhausted / R_readied / F_nekro entries waiting for this faction are closed.
- New state fields (`ocean_cards`, `ocean_planets`, `coexist_planets`) - restart the backend.

## User decisions on open assumptions, implemented (2026-11-30)

Source: `docs/ASSUMPTIONS_OTWARTE.md` (A–G); bot AI (R36, R65) and lobby/network (R44) deferred.
Visibility principle (R34): every fired trigger/effect shows an Activity entry, banner or notice.

- **Data, setup and decks (R30, R37, R46, R47, R52):** the `codex1` War Machine copy in `theodisi.json`
  is no longer loaded (37.3). Setup shuffles every deck including agenda and relic; deck and discard
  piles appear in the card pool and reshuffles in Activity (`deck_reshuffled`; `tests/test_deck_setup.py`).
  Diplomacy with empty reinforcements asks for the command-sheet pool, with Auto (`hooks/diplomacy_tokens.py`).
  A queued Follow only announces intent; the secondary window opens normally on that player's turn.
  The Custodians removal checks that a landing is possible; an abandoned landing returns the token,
  the VP and the payment (`POST /tactical/invasion/custodians/cancel`, fact `custodians_returned`).
  Voting deals are never binding (the `vote` deal term is gone).
- **Combat, retreat, coexistence (R38, R39, R40):** retreating players choose cargo and, with empty
  reinforcements, the pool (`RetreatCard`; engine defaults only for bots). Bombardment on a planet
  with several defenders requires a target per unit (player chips on the planet card). Coexistence
  ground combats are explicit (`invasion.declare_combat`, `POST /tactical/invasion/declare`): controller,
  coexisting player and follow-up combats after a win; committing alone no longer starts one, except
  under Slumberstate Computing. Space Cannon Auto, Dimensional Tear 6/12 fighters and Annihilator
  Bombardment were already implemented — marked ✅.
- **Official cards and STOP (R43, R51, R53):** all 140 official action cards and 50 `agendas_pok`
  agendas are engine-resolved (guard `tests/test_official_cards_engine.py`; `manual` only for fan
  variants). Agenda `COUNTED` pause always on. Courageous to the End: the ship owner chooses (Auto =
  cheapest; generic `auto` for multi-picks). Sabotage playable after passing. Public Disgrace also in a
  normal window right after a pick (`strategy_card_returned`). Crash Landing on Space Cannon and card
  kills (`crash_site`). Refit Troops always places a mech per chosen infantry.
- **Factions (R62):** Tungstantus announces its +1 TG; Omniopiares tolls only on a regular Commit Ground
  Forces; Ta Zern strips a Valefar Assimilator copy (token stays); Doctor Carrina's "non-home planet" =
  on-board planet outside every home system. Dimensional Splicer, The Cavalry and The Tribunii verified.
- **Engine tests:** `tests/engine/driver.py` reshuffles agenda/relic decks from the test seed after
  `/game/new` (`agenda_top` puts chosen cards on top); `bots_6p_agenda` uses Redistribution for `agenda_discard`.
- New routes and state fields (`custodians_payment`, `last_strategy_pick`, `crash_site`, optional
  coexistence combats) — restart the backend. Bots do not yet use the new cancel/declare routes.

## Construction & Warfare: upstream TE rulings, audit and fixes (2026-11-30)

- **Rules source:** `rules_tirules/R_construction.md` / `R_warfare.md` (+ their `tirules.json` entries)
  replaced 1:1 with the official Thunder's Edge text from upstream `tirules` (`015e4a9`), using the
  `scripts/scrape_tirules.py` parser on just these two topics; local TE adaptations and
  `local_adaptation` are gone (`SOURCE.md`, RULES.md 30.4/30.11/30.12).
- **Fixes:** Construction primary placements are optional ("may": `planet: null`, UI "Skip");
  Warfare secondary produces with EVERY unit with PRODUCTION in the home system (not only docks);
  a turn ended during the Warfare tactical action (Nullification Field, Minister of Peace, forced
  Coalescence combat) no longer crashes — the rest of Warfare resolves and the turn is marked ended
  (`GameState.turn_ended_early`, `action_budget.mark_turn_ended`: no further action, only End turn).
- **Tests:** all 20 rulings in `tests/rulings_general/test_rulings_strategy_te.py`; `R_construction`
  and `R_warfare` removed from `rulings_debt.json` (`GENERAL_DEBT_LIMIT` 89 → 87).
- New state field `turn_ended_early` — restart the backend.

## B23 Last Bastion (2026-11-30, RULES.md 62.27)

- **Galvanize (central, `core/galvanize.py`):** `SystemState.galvanized_units` (shape of `damaged_units`), supply
  7 owned through the Galvanize ability (hook `galvanize.tokens`); tokens move with their units and return when the
  unit leaves the board (`unit_ops`); +1 die for combat, AFB, SPACE CANNON and BOMBARDMENT groups; event
  `unit.galvanized` emitted (last deferred event gone). `UNIT_DESTROYED` ctx carries `galvanized`.
- **Faction module `hooks/factions/bastion.py`:** Liberate (now / after exploring choice; captured planets are
  exhausted BEFORE "after you gain control" abilities - `control.set_planet_control(exhausted=)`), Phoenix Standard,
  Proxima Targeting VI (`bombardment.cancel_hits`, `combat_bombardment.fixed_roll`, round-start hit assignment
  `battle.add_round_start_hits`), Helios V1/V2 (`planet.resource_bonus` in `planet_stats`), The Egeiro, A3 Valiance,
  Dame Briar (cooperative pull), Nip and Tuck (`action_cards.sabotage_immune`, `technology.assimilator_protected`),
  Lyra Keen (table roll; waits for the opponent's assignment - ruling 5), Raise the Standard (new end-of-combat
  reaction window), The Icon (map pick; limits wait while it is pending - `limits.defer_while_offered`).
- **UI:** map galvanize badges from web-data `unitStates`, token supply `galvanizeTokensReinf`; Activity facts
  `galvanized` / `icon_rally`; board FX `apollo` (hero), `galvanize`, `icon` (`BastionFxMarks.tsx`).
- **Tests:** `tests/factions/test_bastion.py` (every F_bastion ruling + card sentence), `test_flows_bastion.py`
  (8 interactive components), `test_activity.py`, `test_timing_emissions.py`, frontend `bastionFx.test.ts`,
  `BastionFxMarks.test.tsx`, `describeActivity.bastion.test.tsx`.
- ⚠️ Assumption left (RULES.md 62.27): Apollo needs a printed combat value. Gap: Jol-Nar commander rerolls are not
  offered for the Proxima roll. New state fields - restart the backend.

## Galvanized units: four states, the owner chooses (2026-11-30, RULES.md 62.27)

- **User decisions:** identical units are distinguished by damaged / galvanized; Proxima = a new second roll against
  your own forces; Dame Briar may galvanize structures.
- **`core/unit_states.py`:** `States` (plain / damaged / galvanized / both), new field
  `SystemState.galvanized_damaged`; `unit_ops.remove_units` / `transfer_units` take the choice and own every change
  (`damage.move_damage`, `galvanize.move_tokens` removed). Optional `galvanized` in the move, move-batch, retreat,
  landing, hit assignment (combat, Space Cannon, bombardment, defense, step-by-step Sustain), fleet pool and
  capacity requests. `battle.LossParts` / `GalvanizedLosses`; Direct Hit hits the ship that sustained.
- **UI:** `entities/units/galvanized.ts` (split / merge rows, legal range), `DraftGalvanized`, `GalvanizedIcon`;
  battle ships keep their token (`shipIdentity`). Requests of games without galvanized units behave as before.
- **Fixes:** Phoenix Standard / Raise the Standard no longer offer a PDS or space dock after a ground combat
  (`battle.side_units`); the Wormhole Nexus flip keeps galvanize tokens; `GameState.adopt()` replaces
  `__dict__.update` (Pylance error).
- **Tests:** `tests/test_unit_states.py` (incl. brute force of every hit assignment), `test_bastion.py`,
  `test_flows_bastion.py` (API), frontend `galvanized.test.ts`, `battleAssign.galvanized.test.ts`,
  `DraftGalvanized.test.tsx`. New state field - restart the backend.

## Xander Alexin Victori III: inline opt-in (2026-11-30, RULES.md 62.25)

- **No pre-activation:** the opt-in travels with the payment's answer; Xander is exhausted inside
  `economy.spend_as_trade_goods` when commodities are spent. New: `core/spend_scope.py` (scope + read-only
  `potential()`), `core/spend_forms.py` (toggle added to forms automatically, `baseMax`). `Hook.fn` stays unwrapped
  (hooks are selected by identity) - `triggers` opens the scope. `window_use(deferred_cost=True)`.
- **Other players:** boost button -> the owner agrees -> approval only; their own payment exhausts Xander.
- **Fixed on the way:** Gila / Doctor Sucaban refunds turned spent commodities into trade goods.
- **UI:** one `CommoditiesSwitch` in every payment window; forms use the declared choice.
- **Tests:** `test_keleres.py`, `test_flows_keleres.py` (API), `PaymentPicker.commodities.test.tsx`. New API fields -
  restart the backend.

## B24 Crimson Rebellion (2026-11-30, RULES.md 62.28)

- **Breaches (central, `core/breaches.py`):** `SystemState.breaches_active` / `breaches_inactive` (several per
  system), supply 7; an empty supply takes an inactive one. Active breaches are edges of the map graph for everyone
  (`HexGrid.sync_breaches`, kind `breach`) and outlive the Rebellion.
- **New points:** `breaches.tokens`, `movement.wormholes_unusable` + `units.destroyed_in` (Sundered: units are
  destroyed inside `unit_ops`, before any control change; sweep in `step_settle`), `units.abilities_lost`
  (Quietus, one reader `core/unit_abilities.py`), `invasion.deploy_commit` + `invasion.apply_deploy_commit`
  (Revenant, `window_use(reserve=True)`), `ProductionGrant.type_limits` (Subatomic Splicer),
  `PlayerState.hero_ships` (Homesick Phantom). The Rebellion starts with its breakthrough and the Fracture roll.
- **Fixes on the way:** `tests/rulings.py` had no file for `crimson`, so its contract silently skipped all 34
  rulings. R_abilities notes 12 / 12.1 (status entries removed, now tests): granted or used unit abilities are shut
  down too (Void Armaments, Lightrail Ordnance, Geoform Titans, Custodian's Favour, planet PRODUCTION, Proxima).
  Touching systems that share a wormhole were blocked by wormhole laws (`HexGrid.linked_without_wormhole`).
- **UI:** breach / sever tokens on the map, `breachTokensReinf`, ships on the hero card (`heroShips`); Activity
  facts `breach_placed` / `breach_flipped` / `breach_removed` / `sundered` / `crimson_swap`; board FX `fragment`
  (hero), `breach` (4 stages), `mirrorswap`, `sundered`, `sever` (`CrimsonFxMarks.tsx`); flight leg `breach`.
- **Tests:** `test_crimson.py` (every F_rebellion ruling + card sentence), `test_flows_crimson.py`,
  `test_activity.py`, frontend `crimsonFx`, `CrimsonFxMarks`, `describeActivity.crimson`, flight tests.
- ⚠️ Assumptions to confirm (RULES.md 62.28): several breaches = the player picks which to flip; Ahk Ravin needs two
  different systems; neutral units count for the Ahk Siever unlock; a replaced / purged tile returns its breaches.
  New state and API fields - restart the backend.

## Hand dock: "Objectives" tab with public objectives (2026-11-30)

- The hand dock tab "Secrets" is now "Objectives": secret objectives in hand, then a vertical divider, then the
  revealed public objectives (stage I / stage II card backs and tones; click = the same `ObjectiveDetailsCard`
  as on the objectives board, with progress). The tab count includes both. Frontend only (`HandCard` `TileKind`).

## Review fixes: Splicer, Ahk Ravin galvanized choice, Quietus AFB, Xander approvals (2026-11-30)

- **Subatomic Splicer:** not offered while another production is open (offer could only fail on acceptance).
- **Ahk Ravin:** a swapped ship from a group with and without galvanize tokens gets one option per variant;
  for each such cargo group a "Galvanized <unit> among those transported" number field (RULES.md 62.27).
  Choices are validated before anything moves.
- **Quietus:** a side with only a granted AFB (`combat.afb_extra`) that lost its abilities no longer opens an
  empty AFB step.
- **Xander Alexin Victori III:** spending it also drops the owner's unused approvals for other players.
- Hacan hero label fixed ("Harrugh Gefhara ends"); R62.md 62.27: Jol-Nar commander rerolls are NOT offered for
  the Proxima Targeting VI roll (user decision).

## Boosts audit: Letani Ospha, owner panel gaps, Visionaria Select (2026-11-30)

- **Letani Ospha** was not broken: it is an `ACTION:`, so other players see it in Boosts only during the
  Arborec's turn (RULES.md 31.8, 54.15 e); verified end to end (request -> deal limited to the requester's
  ships -> the ship's owner picks the replacement) in `tests/test_cooperative_specs.py`.
- **Owner's settings panel** (`cooperative.owned`) now also lists pull technologies and faction units that are
  not playable right now: Aetherstream, Dynamo, Watcher and Icarus Drive were missing, so their terms
  (ask / standing / self) could not be set.
- **Visionaria Select** (Deepwrought breakthrough, ticked in the checklist) registered as a mutual cooperative
  `ACTION:` component. Jae Mir Kan stays a core rule (no requestable effect); Firmament / Obsidian / Ral Nel
  agents wait for their factions. RULES.md 54.15 e updated.

## Boosts: a requested agent is the owner's, also for the Yssaril (2026-11-30)

- **Bug:** a Yssaril requesting another player's pull agent (e.g. Captain Mendosa) on its own activation also
  had Ssruu's copy of that agent as its own offer, with the same name. Under `ask` the copy kept the REACTION
  window on the Yssaril (the owner could not answer the deal), so the Yssaril accepted the copy and Ssruu was
  exhausted instead of the owner's agent. The deal itself always resolved as the owner (verified).
- **Fix (RULES.md 54.15 g):** requesting a boost sets aside the requester's own pending offers of the same
  component (`cooperative._set_aside_own_copies` -> `triggers.set_aside_offer`), so the owner decides at once
  and only the deal remains. A copied agent's offer is named after the leader used ("Ssruu (as Captain
  Mendosa)", `offers._proxy_name`; also on a deal sold by the Yssaril).
- Tests (`tests/test_cooperative.py`): `ask` / `standing` hook agent (Mendosa), window-use component agent
  (Carth, both modes), Ssruu used directly still exhausts Ssruu, offer naming.

## B25 Ral Nel Consortium (2026-11-30, RULES.md 62.29)

- **hooks/factions/ralnel.py**: every component. Survival Instinct (another player's activation:
  up to 2 ships from adjacent systems without the Ral Nel's token, `core/direct_move`), Miniaturization
  (end-of-tactical-action landing on a planet on the map), Nanomachines (3 modes, PDS from the board
  when reinforcements are empty), Linkship I/II, Last Dispatch, Alarum (per mech, arrivals cannot
  use it that round), Kan Kip Rel (cooperative pull: the receiver may be named up front or chosen
  after the draw), Watchful Ojz (+ "last to pass" unlock), Director Nel, Nano-Link Permit, Data Skimmer.
- **New central points**: PERMIT `movement.structures_transported` (structures ride any ship at 0
  capacity in `move_fleet` / `route_cargo`; a rift that kills every ship drops them too), PERMIT
  `units.zone_abilities_lost` (`unit_abilities.zone_lost`: SPACE CANNON, PRODUCTION, dock capacity),
  FORBID `space_cannon.borrowed` (`space_cannon.borrowed_shooters` in Space Cannon Offense and the range
  lens; `SpaceCannonShooter.borrowed`), PERMIT `action_cards.skimmed` (`card_draw._to_discard` - the ONE
  landing place of discarded action cards; `give_action_card`, `take_skimmed`),
  `PlayerState.skimmed_action_cards` (web-data `skimmedActionCards`, chips beside the breakthrough),
  `damage.repair_player`, `floating_structures.space_structures` (blockaded structures in space die).
- **Combat**: after a retreat announcement with pending decisions the combat waits in `TRIGGERS`
  (resume ROLL); a side left without ships before the roll ends the combat.
- **Fix**: Director Nel on the Ral Nel's own pass keeps that pass as the turn's action (End turn works).
- **Activity / FX**: facts `survival_instinct`, `structures_landed`, `last_dispatch`, `skimmed` (also
  "played"/"discarded" for skimmed cards; hold-rewind sees them); board FX `signal` (hero, area
  `ralnel_signal`), `survival`, `miniaturize`, `dispatch` (`RalNelFxMarks.tsx`, captions, sounds).
- **Rulings contract**: `ralnel` -> `F_ral_nel.md` added to `tests/rulings.py` (33 rulings were skipped);
  `C_objectives/prove-endurance/2` now tested.
- Tests: `test_ralnel.py` (35), `test_flows_ralnel.py` (12), `test_activity.py`, frontend `ralnelFx`,
  `RalNelFxMarks`, `describeActivity.ralnel`. Open ⚠️ ASSUMPTIONS listed in R62.md 62.29.
- Pre-existing, not touched: `test_rulings_entropic_scar::test_deploy_cannot_place_in_scar` (message
  changed in B24) and `test_central_points` (keleres.py:590 from a parallel session).

## B26–B27 Firmament / Obsidian (2026-11-30, RULES.md 62.30)

- `hooks/factions/firmament.py` serves both ids (`faction_support.MODULE_VARIANTS`): every component of both sides,
  `tests/factions/test_firmament.py` (38, every F_firmament ruling + card sentence) and `test_flows_firmament.py` (6, API).
- New central points: `core/plots.py` (plot hand / seats / tokens / reveal / elimination), `core/faction_flip.py`
  (purge + gain + flip, data-driven), `nexus.flip_tile` (double-sided tiles, reused by the Wormhole Nexus),
  `technology.flip_technology` / `is_unresearchable`, `objectives.foreign_secret_owner` + status kind `plot` + claims,
  `objective_progress.View(secret=True)` + FORBID `objectives.secret_planets`, MODIFY `combat.roll_vs_player`
  (`rules_hooks.roll_vs` in combat / AFB / SPACE CANNON / BOMBARDMENT), event `COMMODITIES_GAINED`,
  `STRATEGIC_ACTION/START`, `fracture.move_ingress`, `breakthrough.add_trade_goods` / `take_trade_goods`,
  `promissory_notes.gain_into_hand` / `purge_everywhere`, Leadership `as_primary`, the `transporting` flag of
  `movement.pass_foreign_ships`, reaction window `after_tactical_action` (Malevolency).
- ⚠️ ASSUMPTIONS (R62.md 62.30): Franken "Mutated" plots excluded; Plots Within Plots only with a plot in hand;
  plots resolve once per puppeted player; Seethe destroys every player's units; Myru Vos offered at activation and
  a move group with cargo counts as transporting; Vos Hollow destroys a damaged copy first.
- UI: plot chips show the owner their facedown plots; status panel "Other players' secret objectives"; option ref
  `plot`; Activity facts `plot_placed` / `plot_token` / `plot_secret` / `plot_revealed` / `faction_flipped`;
  board FX `coil` (Sharsiss), `orchestra` (the home flips under the flash, marionette strings to puppets),
  `seethe`, `eternity` (Sharsiss Hollow) with sound cues.
- Also fixed: a central-point violation in `keleres.py` (direct `active_effects` write from dc4bca00).

## Firmament -> Obsidian: portrait scene (2026-12-01, RULES.md 62.30 / 64.4)

- The Blade's Orchestra now opens with a full-screen scene like the hero moments: the Firmament's own
  faction portrait (the violet galaxy behind the founders) holds the stage, then at the flash the image
  cracks into black glass and the Obsidian portrait ignites underneath (the same figures before the burning
  vortex). The copy flips with it - "The Firmament" -> "The Obsidian", the Puppets of the Blade ACTION ->
  the orchestra's reveal, the faction quote swaps - and marionette strings drop onto the founders.
- Then the existing `orchestra` board effect takes over unchanged (home tile flips under the flash, strings
  to the puppeted homes). Seethe stays board-only. `firmamentFx` now carries `from` / `to` from the
  `faction_flipped` fact (defaults `firmament` -> `obsidian`).
- Tests: `firmamentFx.test.ts` (moment carries the portrait pair); also fixed the synthetic `ActivityKind`
  in `describeActivity.firmament.test.tsx` (`"component"` -> `"misc"`, it was not a real backend kind and
  broke `tsc`). Frontend only - no backend restart.

## Bot fuzzer v2: real coverage, illegal probes, agenda votes (2026-12-01, RULES.md 65.8, PLAN B5)

- Generator: `legal_actions(..., reactions=True)` appends reaction card plays (Sabotage in the hold-play
  window); `_votes` emits `AgendaVote` for every outcome (all ready planets / the strongest one /
  Predictive Intelligence), `AgendaAbstain` stays the safe default; `offer_param_variants` covers every
  option of the first choice; `param_variants` spreads `merge=True` object choices into the parameters
  like the UI (`useActionCard.ts`) - Reactor Meltdown & co. were always rejected; the Construction
  secondary now gets planet+structure payloads - a Strategize window (`must_resolve`) stalled without them.
- `apply_and_settle` mirrors the HTTP middleware (expired reaction pause, lapsed boosts, held-play gate),
  so the action catalog and HTTP commit the same state.
- Fuzzer: scenarios `random|mixed|combat|agenda|cards|late` (mixed BOT/HUMAN seats), `--until-vp`,
  `--jobs`, `--web-data-every`, `--illegal` (mutations must give 403/422 with no state change),
  `--require-kinds` / `--coverage-gate`, `--record`/`--corpus` (`fuzz_seeds.json`), map in the failure
  dump. `Invariants`: command token conservation, action card conservation, fleet pool excess, units.
- Coverage (8 games x 4 rounds, 3 jobs, 3530 steps): `battle_roll` 66, `battle_assign` 40, `agenda_vote`
  44, `action_card_play` 64, `held_release` 54, `invasion_commit` 14, `exploration_resolve` 11,
  `space_cannon_fire` 3, `invasion_bombard` 2. Before: 0 battle/agenda/card actions in a 2-round sample.
- Open: `FUZZ_NOT_YET_COVERED` (16) - 4 covered by `test_actions_parity`, 12 rare kinds that need a
  targeted board scenario (bombardment / invasion defence / PDS / Custodians, manual openers, exploration
  draw/choose, `held_pass`, `space_cannon_pass`). Guard: `test_fuzzer_documented_gaps_are_known_here`.
- Tests: `test_fuzz_probes.py` (10), `test_fuzz_games.py` (6), `test_actions_parity.py` (9),
  `test_legal_windows.py` (10); the stalled seeds replay clean.
- Docs: `docs/bot/FUZZER.md` (usage, checks, scenarios, flags, gates, failure dumps, bugs found,
  checklist for a new action kind), linked from `docs/README.md` and `docs/bot/PLAN.md`.

## Fuzzer: siege scenario, faction sweep, component counters (2026-12-01, PLAN B5)

- `--scenario siege`: after setup every player gets a bombardment fleet (dreadnought, carrier,
  fighters) and a defended home planet (infantry, PDS); fleet tokens come from reinforcements, so
  the state stays legal. Custodians stay on Mecatol. In 2 games x 6 rounds the fuzzer reached
  `invasion_bombard`, `invasion_bombard_assign`, `space_cannon_fire/assign`, `capacity_resolve`
  and `battle_start` - paths random play never touched.
- `--faction X` forces a seat; `--faction all` rotates every implemented, playable faction (33 ids;
  `obsidian` excluded - it is a mid-game flip). `--components` wraps `rules_hooks.effect_for` and
  every `Hook.fn` (test process only) and reports `components fired: N/M` plus the never-fired
  list: 42/739 in the siege sample, 23/739 in a 2-round mixed game. This measures which faction
  abilities/techs/leaders/PNs random play actually executes; correctness stays with the faction
  and flow tests.
- New finding, fixed (user decision 2026-12-01): `seed=2/siege` stalled in a Puppets on a String
  bonus action with no legal action. A puppeteered player who has played their strategy card may now
  pass as the bonus action: `turn_flow.pass_turn` closes the window without a second `PLAYER_PASSED`
  event and marks the pass as the bonus action, so `end_turn` finishes the bonus
  (`tests/test_turn_flow.py`, R31.md 31.2). The siege replay now runs.
- Tests: `test_siege_state_adds_a_bombardment_fleet`, `test_faction_is_forced_into_one_seat`
  (`test_fuzz_probes.py`, 12 tests).
- Docs: `docs/bot/FUZZER.md` - siege scenario, `--faction`/`--components`, measured coverage and
  the open rules corner.

## Fuzzer closure: targeted parity for every rare action kind (2026-12-01, PLAN B5)

- Two new targeted parity files (crafted states through `table.inject`, catalog vs HTTP):
  `tests/engine/test_parity_invasion.py` (`invasion_begin`, `invasion_defense_fire/assign/pass`,
  `invasion_custodians`) and `tests/engine/test_parity_rare.py` (`exploration_draw/choose`,
  `held_pass`, `space_cannon_pass`, `capacity_resolve`, `agenda_discard`, `battle_start`) -
  12 tests, all green.
- `test_actions_parity.py`: the 12 kinds moved from `NOT_YET_COVERED` to `TARGETED_KINDS`; the
  coverage guard stays satisfied. `FUZZ_NOT_YET_COVERED` keeps them as sample-rarity documentation
  (a random run can still miss them), with `invasion_bombard(_assign)` reached only by `siege`.
- Puppets on a String pass (user decision) is in `fff65789`; the fuzzer sample (7 games / 3352
  steps) and the `seed=2/siege` replay are clean.
- Tests: `test_parity_invasion` (5), `test_parity_rare` (7), `test_turn_flow` (42), guards green.

## Audit fixes (2026-12-01)

- H2: `production.ready_planets` now delegates to `payment.ready_planet_values` (off-board planets, ocean cards, Triad relic); `pay_value` handles relic pseudo-planets.
- H3: removed the `capture:` prefix from `LIMITS_EXEMPT_LABELS` so planet capture gets full settlement.
- Repaired four stale tests (Keleres bot agenda, entropic scar message, fuzz invariants lambda). Open: `redcreusshero` has no board FX recipe in `heroBoardFx.ts` (`test_hero_board_fx_guard` still fails).

## QA ratchets: root conftest + frontend source-list guard (2026-12-01)

- Root `conftest.py` now provides a session-scoped `registry` fixture (one immutable
  `StaticDataRegistry` bound to `rules_hooks` per worker). Migrated six simple modules
  (`test_api`, `test_actor_rules`, `test_faction_setup`, `test_components_api`,
  `test_ruling_coverage`, `test_rulings_audit`) off their copy-pasted module-scoped
  fixtures; the remaining ~200 modules still shadow the session fixture and can migrate
  one at a time.
- `tests/test_no_hardcoded_data_guard.py` now also scans `frontend/src/entities/data` for a
  duplicated canonical source list (a `["base", "pok", …]` / `new Set([…])` literal outside
  `officialSources.ts`) and pins `OFFICIAL_SOURCES` to `assets/enabled_sources.json`, so a
  new Codex is picked up in one place.

## QA ratchets: actor floor + sweep, ruling assertions & per-ruling debt (2026-12-01)

- `tests/test_actor_guard.py`: the mutating-route floor is now the real 157 (was a stale 95),
  and a black-box sweep posts to every `get_actor` route as a non-seated `intruder` and fails
  on any 2xx success or 500 — an outsider can never mutate state or crash the server.
- `tests/test_ruling_coverage.py`: `@ruling` tests must contain a direct assertion (two
  delegating wrappers grandfathered in `tests/rulings_assert_baseline.json`); `na` statuses
  must carry a non-empty reason and any `test` ref must resolve; the general debt is now
  tracked per ruling (`rulings_debt.json` gains `pending_rulings: 947`), so auditing part of a
  file finally moves the needle instead of whole-file counting.

## Audit section 4 - rules engine hardening (2026-12-01)

- `economy.give_to_player` validates TG and commodities before mutating (a failed transfer used to
  burn the TG). `GameState.adopt` deep-copies mutable containers, so two live states never alias.
- `timing.set_pending_window` / `clear_windows` are the single writer of `pending_window`
  (closing a limit window restores the suspended one; a non-limit window cannot be written over a
  suspended one); the 11 direct writers use it and `tests/test_state_invariants.py` guards it.
- New `core/invariants.py` (`state_violations`): planet mirrors (`planet_owners` /
  `offboard_planets` vs `controlled_planets`), window invariant, non-negative TG/commodities.
- `/tactical/combat` help (`combat.space/ground_combat_participants`) now reads
  `battle_units.combat_units` (same dice as the real fight; optional `grid` for the nebula);
  `combat_odds.pick_attacker` is public. `web_player_units._units_owned_for_faction` uses
  `combat.resolve_unit_variant` (Nekro-assimilated upgrades no longer diverge).
- `DIE_SIDES` single definition (`battle_stalemate`), `tactical_cc` reads go through
  `command_tokens`; `limits._DEFERRING` documented as a registration table (kept as is).
- `tests/test_settle_label_classification.py`: every literal `replace_state(label=...)` in
  `src/api` must be in an EXEMPT or SETTLED table (H3 follow-up).
- Skipped: `rules_hooks._BOUND_REGISTRY` (other agent edits `rules_hooks.py`), router passing the
  grid to the combat help (router outside this block's area).

## Audit B2 - the bot can score objectives (2026-12-01)

- New engine actions `status_score` (public / secret / plot, engine-chosen payment) and
  `objective_claim` (action/agenda-phase objectives, legal off-turn). `legal.py` offers scoring
  candidates before `status_finish_scoring` and claims first (not while a hold-play window is
  open - the HTTP gate rejects them there). `api/bot_http.py` maps both to `/status/score` and
  `/objectives/claim`.
- `tests/engine/test_scoring_actions.py`: catalog vs HTTP parity for both kinds.
- `tests/engine/test_route_coverage.py`: every actor-bearing POST route (OpenAPI `X-Actor-Id`)
  is mapped in `bot_http.HTTP` or listed in `EXEMPT` with a reason (meta / manual variant /
  GAP); the list is checked for staleness both ways.
- Fuzz sample (4 `late` games) now shows `status_score` and `objective_claim`; 3 of 4 games
  stalled on unrelated generator gaps (Construction `place_structure_2`, secondary without a
  command token) - tracked for the H9 block, seeds were not reproducible yet.

## Frontend audit fixes (2026-12-01)

- H4: `useBackendPush` now runs for local play too (`/network/me` loaded and not a network game, or an authenticated seat); status lives in `api/pushStatus.ts`. While the socket is not open, `["playerData"]` polls every 2 s. `LiveBadge` (header) shows Live / Reconnecting. The dead STOMP `useGameSocket` and the delta patcher are deleted; `GameDataState` lost `readyState/reconnect/isReconnecting`. `@stomp/stompjs` is still in `package.json` (dependency removal is a later block).
- H8: `useBoardEditor.refresh()` awaits `["playerData"]` and `["strategyCards"]` (the gates); every other query is still invalidated in the background. TurnControls and GameStatePanel already await their mutations, so busy now clears after the new state is in the cache.
- H5: `ds/escapeLayer.ts` (`useEscapeLayer(priority, handler, enabled)`, `ESCAPE_PRIORITY`). One capture-phase listener; the highest layer consumes Esc, handlers returning `false` pass it down. Migrated: DecisionFrame (lowest, and it yields to any open modal dialog), ContextMenu, MoveRouteBox, MultiSelectHud, FloatingMapToolbar, KeyMomentStage, RelicRevealWatcher. Still on their own listeners (not in the H5 list): BoardSearch, ChatPanel, TutorialTour, GameIntro, VictoryScreen, MapUnitTransitionLayer.
- H7: `ds/FullscreenWindow` (base-ui `Dialog` modal: focus trap, aria-hidden behind, focus restored on unmount; outside click / Esc never close it). ProductionOverlay, BattleOverlay, InvasionOverlay, ExplorationOverlay and GameSetupOverlay use it. Side effect to watch: while one of them is open, Tab no longer reaches the DecisionCenter or hand dock behind it (mouse still works).
- H6: `PickTargetsLayer` (in `MapRenderLayer`) exposes the active `mapPick` as hidden real buttons `Pick <name> (system <pos>)`: one tab stop, arrow keys walk to the nearest target (`domains/map/pickTargets.ts`), Enter picks, a polite live region reads `Target n of m`; the focused tile glows (`data-kb-focus`). DecisionFrame shows "Focus map targets" while a pick is active.
- Mediums: `ds/ToggleChip` (aria-pressed chip) replaces the switches in MovementStepPanel, SecondaryDecisionModal, SpaceCannonStepPanel, ObjectiveSpendForm, ProductionOverlay, AgendaOverlay and `CommoditiesSwitch`; AgendaOverlay's TG `NumberInput` is the shared `Stepper`; TradingTable's planet checkbox is a chip. 11px font floor (47 stylesheets, guard `styles/minFontSize.test.ts`). One `SC_TONE` in `shared/ui/scTone.ts`. `canViewSecretHand` is true in local play (`useSecretHandAccess.isLocalPlay`; the hand query then uses a plain fetch). `officialSources.contract.test.ts` compares `OFFICIAL_SOURCES` with `assets/enabled_sources.json`.
- Not done here: strategy pickers merge (Checks & Balances in `GameStatePanel`), bundle splitting, dependency removal, `redcreusshero` board FX. Needs a live check: a solo-vs-bot game now updates without mouse input (H4), and the Tab order around the fullscreen windows (H7).
- QA: `tsc -p tsconfig.app.json`, `eslint` on changed folders, full `vitest --run` (167 files / 811 tests before the last two small test files), `npm run build`.

## HTTP layer + H10 broadcast/memoization (2026-12-01)

- H10 (cheaper web-data): `rules_hooks.owned_sources`/`hooks_at` are memoized for the duration of
  one read-only build via `rules_hooks.memoize_hooks()` (a ContextVar scope). `build_web_data`
  opens the scope. A GLOBAL cache keyed by `id(state)` was rejected: the engine mutates
  `GameState` in place (`state.decks.agenda_laws = …`, `player.technologies = …`), so it goes
  stale — reproduced with `tests/test_agenda_effects.py` and `test_movement.py` before the fix.
  Measured on a 6-player round-1 save: `space_cannon.coverage` 76→3.7 ms (≈21×),
  `build_web_data` 90→12.5 ms (≈7×).
- H10 (cheaper push): `StateService.broadcast` only queues a signal `{"type":"changed","seq":N}`;
  the send happens in `flush_broadcast`, called by the `_game_lock` middleware AFTER the game
  lock is released. The per-viewer full-state envelope is gone — the frontend already treats the
  push as a "something changed" signal and refetches (`useBackendPush.ts`), so no frontend change
  is required. The initial `/ws` envelope is unchanged.
- Observer leak: in strict mode `build_web_data` no longer falls back to `active_player_id` for
  the Covert Legislation peek — an unseated observer (`viewing_player=None`) sees nothing even
  when the active player is the speaker.
- `GET /network/seats` is read-only now (`SeatRegistry.existing_seat_tokens`); a new
  `POST /network/seats` creates missing tokens. Frontend `NetworkPanel` must call that POST when
  the invites modal opens (reported, frontend not edited).
- Held-play no longer blocks non-game POSTs: `/chat`, `/bug-report`, `/lobby/*`, `/network/*`,
  `/saves*` are exempt from the Sabotage-window gate.
- Move-batch: intermediate legs commit via `replace_state(..., settle=False)`, so limits/…
  settle on the final leg only (matches the route docstring); the H3 label guard still sees the
  `tactical:move:` labels.
- `/history/activity` caches parsed entries per `current_seq` (no re-parse of every row).
- Tests: `tests/test_http_audit.py` (one per fix) + updated push-payload assertions in
  `tests/test_api.py` / `tests/test_network_game.py`; token-creation tests use the new POST.
- Skipped (out of this area / other agents): immutable `HexGrid` per `current_seq` (needs
  `core/hex_grid.py`), atomic multi-commit in `EventStore`, `/game/new` + `/setup/player` grid
  reorder (tied to the grid work), the ~20 `_commit` helper copies.

## Audit H9 + bot/fuzzer mediums - seeded, stricter fuzzer (2026-12-01)

- `NewGameRequest.seed` (optional): `/game/new` draws map, factions, objectives and the secret
  deal from `random.Random(seed)`; `BotTable` passes its seed, so a seed reproduces setup AND play
  (`test_a_seed_reproduces_the_whole_game`, `test_seed_alone_reproduces_the_start`).
- Fuzzer: `GameResult` keeps `params` (arguments as passed) and `resolved` (rounds, VP target,
  Custodians, seat control); `run_game(rounds=0)` raises (it used to be stored as 0, so corpus
  replays ended instantly as OK); corpus entries keep the resolved round count + replay arguments.
  Rejection stats (`first_rejected`, examples, total) are reported, `--max-first-rejected N` gates
  them and the pytest smoke asserts none. `--replay-file BUNDLE.json`; bundles now hold
  `pre_state`, `attempt`, `start_state`, `params`, `resolved`.
- New invariants: lost action cards (Salvage Yard purges excepted), plastic supply limits, VP
  recomputed from recorded sources, `project_strict` leaks (differential baseline, so ids shared
  with other namespaces do not false-positive). Clean over 14 games / 6859 steps with `--illegal`.
- Generator fixes found by the stats: default `tactical_end` while a space combat is mandatory;
  directed hits (Anti-Fighter Barrage) spent on another unit's Sustain Damage. ONE hit planner now
  (`legal_tactical.loss_plans`, shared by combat, Space Cannon, bombardment, planet defense).
- Agenda candidates: no abstain when a vote is forced, no 8-outcome cap, Executive Order trade
  goods (`AgendaVote.trade_goods`). Offer/card variants vary EVERY choice input (spread over the
  option list) plus number maxima.
- Held-play gate rule moved to `core/card_hold.resolve_expired_or_block` (engine keeps only the
  kind allowlist). `test_layer_guard`: forbids `board_edit`, `datetime`, `uuid`, `os`, unseeded
  `random.Random()` and module-level `random.*`.
- Open (core, not fixed): `action_cards.playability` marks `coup` playable while the referee says
  "no open window for this card right now" (seed 21/mixed, round 3); the HTTP middleware
  (`api/app.py::_block_during_held_play`) can adopt `resolve_expired_or_block` (app.py is another
  area).

## UI block: readable refusals, quiet board, Events digest, seat-on-top rotation (2026-12-01)

- **Rejected actions documented end to end.** New `ARCHITEKTURA_KODU.md` §4b: `core` `ValueError`
  /`ActorError` → router `HTTPException(422)` or the global handlers in `api/app.py` →
  `error_text.humanize` (ids → "Faction (color)") → contract "a player-triggerable 4xx body is
  `{"detail": "<one English sentence>"}`" → frontend `postRaw` → `parseErrorDetail` →
  `appStore.notice` → `PhaseNoticePanel`. The section also lists the debt that must not be copied
  (nine hand-rolled body parsers, `fetchJson` dropping `detail`, the production/removal double box).
- **Top pop-ups for player actions removed.** `ActivityToasts` (stack, `MAX_VISIBLE`, dice gate)
  and its two tests/helpers are deleted; `NotificationArea` now holds only `PhaseNoticePanel` and
  `CardRevealBanner`, so the board is never covered by "X played Y" lines.
- **Events panel answers "what did the opponents do".** `ActivityPanel` opens with a
  "since your last action" digest (count + distinct actors, row accent) computed by the pure
  `activityDigest.ts`; undone entries (past `current_seq`) and God-Mode rows are excluded.
  `useActivityUnread` now bounds by `current_seq` (no badge for rewound branches) and persists the
  read mark in `sessionStorage` (`ti4.activitySeenSeq`) so switching tabs no longer clears the
  badge; a rewound log snaps the mark instead of freezing it. `useActivityFeed` polls every 10 s
  while the push socket is not open, so bots/timers still reach the panel and the badge.
- **Events entry points.** The desktop rail no longer drops the log/hand lenses on the map tab for
  touch devices (they had no floating toolbar at all, so events were unreachable); the floating
  map toolbar gives the events panel and the hand their own `useId` (`aria-controls` no longer had
  both buttons pointing at one node).
- **Board rotation to your own seat (Display settings).** New `rotateBoardToSeat` +
  `seatRotationSide` (`top`/`bottom`) settings. `domains/map/boardRotation.ts` holds the pure
  geometry (angle to a side, rotation about the painted centre, rotated AABB, CSS transform);
  `useBoardRotation` resolves the viewer's seat (`useViewerSeat`: network seat → Discord seat →
  first human seat) and its stat area, so the whole painted board turns rigidly as one piece — cut
  tiles stay on the lattice, positions and API keys are untouched. Tooltips rotate their anchor;
  player-area text and the unit picker counter-rotate to stay upright; `boardGeometry` reserves the
  rotated bounds as margins so nothing is clipped above/left of the scroll origin.
- Tests: `frontend/src/domains/map/boardRotation.test.ts` (12 cases: wrapping, angle to side, seat
  anchor, pivot, transform == `zoom · (centre + R·(p − centre))`, rotated bounds) and
  `ActivityPanel/activityDigest.test.ts` (8 cases: own mark, undone branch, God-Mode, actors).
- QA: `npx tsc --noEmit -p tsconfig.app.json`, `npx eslint <changed>`, full `npx vitest --run`
  (166 files / 816 tests before the two new files) and `npm run build`. Backend untouched, so no
  pytest/ruff/mypy run.

## Settings reachable from the lobby and on phones (2026-12-01)

- Guests joining a network lobby never see the main menu, so Display settings (including the new
  board rotation) had no entry point before the game started. New `shared/ui/SettingsIconButton`
  is now in the guest pill of `MainMenu` (next to sound) and in the top bar of every setup step
  (`StageActions.onSettings`, passed by `StartScreen`), for hosts and guests alike.
- Phones hid the lens toolbar's Settings in game (`showSettingsButton={false}`) and the drawer had
  no entry: `NavigationDrawer` now lists **Settings** and opens the same store-driven modal.
- QA: tsc, eslint, full vitest, `npm run build`.

## Open items sweep: hero FX, invites, combat help, coup, ruling debt (2026-12-01)

- `redcreusshero` (Codex IV twin of `crimsonhero`, same text) shares one `FRAGMENT_REALITY` board FX recipe; `test_hero_board_fx_guard` is green.
- `NetworkPanel` invites modal now `POST`s `/network/seats` (GET is read-only since H10), so missing invite tokens get created.
- `/tactical/combat/{position}` passes `ctx.current_grid` (nebula modifier in the help panel).
- `coup` playability: `project_strict` wiped `pending_strategy.draft` for non-owners including the public `_when_fired` marker, so bots saw a closed Coup window as open. The marker is now kept (`visibility.WHEN_FIRED_MARKER`); fuzz seed 21/mixed has no rejected default candidates.
- Removed unused deps: echarts(-for-react), remotion + @remotion/*, @widgetbot/react-embed, @stomp/stompjs. Bundle splitting is still open (main chunk ~5.4 MB).
- **Ruling debt cleared**: all 87 general debt entries audited (`rulings_debt.json` is empty, `GENERAL_DEBT_LIMIT = 0`, `pending_rulings = 0`). New files `tests/rulings_general/test_rulings_{combat,cannon,tech,objectives,politics,map,economy,leaders}*.py`.
- Engine gaps found by the audit are recorded as `gap` in `tests/rulings_status.json`; notable: neutral hit assignment ignores Sustain Damage (`R_neutral_units/notes/9`), retreat never rolls a gravity-rift exit, space-station rules (control, commodities, election, attachments, elimination), two-specialty planets cover one prerequisite only, no random speaker, Thunder's Edge placement fallback, unimplemented PDS/space-dock destruction without ground forces, galactic events.

## Ruling gaps: random speaker, public agenda placement, public note trade (2026-12-01)

- `R_speaker/rules-reference/5`: `/game/new` draws the starting speaker from the seats with
  `strategy_phase.draw_speaker(..., setup_rng)`; the same `seed` now reproduces the speaker.
  Tests that picked strategy cards as "the speaker is p1" follow the engine's next picker instead.
- `R_politics/notes/2.1`: `card_draw.rearrange_agenda_top` records a public `AgendaPlacement`
  (`seq`, owner, one `top`/`bottom` entry per viewed card) without card ids. Web-data exposes
  `gameState.agendaPlacement`; the Activity feed adds one `agenda_placement` fact per pile and the
  game-state plate shows "N on top / N on the bottom (faces hidden)".
- `R_promissory_notes/notes/3.1`: `chronicle.record_deal` gets `note=True` when a note changed
  hands; Activity adds `promissory_traded` (identity left out per notes/3). A note that must be
  played at once (notes/3.2) is public in play, so the same fact carries its id and the feed shows
  the regular promissory-note chip (the duplicate `promissory_in_play` line is folded into it).
- Tests: `tests/rulings_general/test_rulings_fix_speaker_peek_pn.py` (3 rulings), two feed tests in
  `tests/test_activity.py`, updated setup/API/web-data/save expectations. Gap lines removed from
  `tests/rulings_status.json`.


## Frontend: one strategy-card picker (2026-12-01)

- `shared/ui/StrategyCardPicker` is now the only strategy picker: `useStrategyPicker` owns the
  picker / pick count / Speaker / Checks & Balances logic, and one card button renders in both
  layouts. The map overlay (`StrategyCardTable`) keeps only window chrome (drag, collapse,
  placement) and renders `layout="fan"`; the player tab (`GameStatePanel` full variant) renders
  `layout="panel"`.
- Checks & Balances recipient (RULES.md 51.6) is offered in both layouts, with an explicit
  "Keep it (yourself)" option. Speaker chips are named (visible faction name plus `aria-label` and
  `aria-pressed`), and the pick-order speaker marker now reads crown + "Speaker".
- `SC_TONE` has one definition (`shared/ui/scTone.ts`); the picker imports it like the event chips.
- Tests: new `shared/ui/StrategyCardPicker/StrategyCardPicker.test.tsx` (recipient per layout,
  labelled Speaker chips, no-picker guard); `StrategyCardTable.test.tsx` updated for the speaker tag.

## R_agenda_phase notes/9: a player orders their own successful riders (2026-12-01)

- A player who predicted 2+ riders correctly now chooses the resolution order, one rider at a time
  (`R_agenda_phase` notes/8-9). New `core/agenda_riders.py` queues the successful predictions
  after the agenda effect (speaker order), settles the ones whose order needs no choice, and leaves
  `AgendaPhaseState.pending_riders` waiting for the chooser. The prediction effects are withheld
  from the `AGENDA_OUTCOME_RESOLVED/AFTER` expiry pass and removed one by one as they resolve.
- `agenda_phase.choose_rider` (`POST /agenda/rider`, `actor` checked) settles exactly one
  rider; a timing window opened by the previous rider blocks the choice
  (`timing.require_no_open_window`), so other players resolve abilities between riders. The
  speaker's `/agenda/continue` is refused while a player still orders their riders.
  Bot: `AgendaRider` action (first candidate = played order), `agenda_rider` HTTP parity map.
- Web: `agendaPhase.riderChoice` = `{player, cards}` (public - predictions were played aloud);
  the ballot shows large clickable rider chips and disables "continue" while the choice is open.
  Wait reason: the chooser is "choosing the order of their successful riders".
- Activity: `rider_settled` fact (card, predicted outcome, delta 1 = correct / 0 = missed) and the
  `agenda.rider` action line.
- Tests: `tests/rulings_general/test_rulings_fix_riders.py` (order choice, hit+miss, single
  rider), API scenario in `tests/test_flows_agenda.py`, `tests/test_activity.py`. The
  `R_agenda_phase/notes/9` gap line is gone from `tests/rulings_status.json`; the Sanction
  rider ruling test drives the new order window.
- QA: pytest (agenda/reactions/keleres/activity/ruling coverage/flow), ruff, mypy, frontend tsc +
  eslint + vitest for the agenda folder.

## R_neutral_units notes/9 + 10.1: neutral losses and the speaker's decisions (2026-12-01)

- `battle.neutral_loss_choice` (combat, engine-resolved) now applies SUSTAIN DAMAGE BEFORE any hit is
  assigned: one hit on a neutral destroyer + dreadnought damages the dreadnought instead of destroying
  the destroyer (rule example). Only the hits left destroy the unit lowest on the reference card
  (unit cost); among several sustainable groups the most expensive uses it first (ASSUMPTION, the rule
  fixes the use, not the order). The old plan (cheapest first, then sustain) is gone.
- Outside combat the SPEAKER decides for the neutral units (notes/10, 10.1): new
  `neutral.decision_maker` and the `decider` argument of `space_cannon.assign_hits` /
  `invasion.assign_bombard_hits` enforce it. `space_cannon.offense_targets` lists the neutral ships of
  the active system for the active player, so Space Cannon Offense can hit them, and neutral
  bombardment hits are no longer auto-assigned (`invasion_bombard._auto_assign_neutral_bombard`
  removed) - they wait for the speaker exactly like a player's. `actor.describe_wait_reasons` names
  the speaker; the routers accept `faction` = `neutral` (or the speaker's own faction) with the
  speaker's actor header, and `_ship_names` shows the neutral (upgraded) variant.
- Activity: `_unit_facts` also reports the `neutral` group, so neutral losses (combat, Space Cannon,
  Bombardment) reach the feed.
- Docs: R50.3 rewritten, R38.1 S3 (neutral targets) and R40 I3 (speaker assigns) extended; the two gap
  lines are gone from `tests/rulings_status.json`.
- Tests: new `tests/rulings_general/test_rulings_fix_neutral.py` (sustain example, speaker-only Space
  Cannon + Bombardment assignment in core and through the API), updated
  `tests/rulings_general/test_rulings_cannon.py`, `tests/test_invasion.py`, `tests/test_activity.py`.
- QA: pytest (space cannon / battle / invasion / invasion API / activity / actor / rulings_general),
  ruff, mypy, ruling-coverage guard (only the unrelated `C_events/wild-wild-galaxy` entries fail).

## Frontend for the new backend features: retreat Fighter II, neutral decisions, station conversion, two-specialty planets, galactic event (2026-12-01)

- Retreat (RULES.md 39.5, `R_gravity_rift` notes/8.1): `RetreatLoad.fighterChoices` is read into
  `boardQueries.ts`. `RetreatCard` shows the "Fighter II - transported" stepper (0..fighterChoices)
  inside the cargo group and appends `{baseType: "fighter", fromZone: "space", count: n}` to the
  retreat `cargo` payload (0 = every fighter moves itself; sending `cargo: []` also satisfies the
  engine's `require_choices`). Payload builder + tests: `domains/battle/retreatLoad.ts`.
- Neutral hit assignment (R_neutral_units notes/10.1): new `domains/invasion/hitDecider.ts`
  (`hitDecider`, `NEUTRAL_KEY/LABEL/COLOR`) and `useHitDecider` / `useSpeakerKey` in `invasionUi.tsx`.
  `SpaceCannonStepPanel` and `InvasionPlanetCard` (bombardment + Space Cannon Defense) show the
  AssignHits panel only to the owner's seat - the SPEAKER for neutral units - and the waiting banner
  names the Speaker instead. The POST keeps `faction: "neutral"`. `usePlayerLookup`/`usePlayerLook`
  label the group "Neutral units" in grey.
- Space station (R_space_stations notes/6): the rack `PlanetCard` got its right-click menu back -
  "Exhaust / Ready" (host) and "Exhaust station: convert commodities to trade goods"
  (`POST /stations/convert-commodities {faction, station}` through `useBoardEditor.stationConvertCommodities`).
  `stationConvert.ts` decides visibility/disabled state (exhausted station, no commodities).
- Research (R_planets 4.1, R_technology 12.1): `ResearchOptions.specialtyOptions` reads
  `specialty_options`; `autoSkips`/`remainingAfter` use the new `coveredBy`/`specialtyChoices`
  (one symbol per specialty, engine `_covered_by` order), so Olergodt (WARFARE + CYBERNETIC) covers
  both PDS II symbols with one exhaustion. The skip chips show one pip per specialty.
- Galactic event (`R_status_phase` notes/1.2): `gameState.galacticEvent` + a labelled chip in
  `GameStatePanel` (name from the alias via `prettifyId`). ⚠️ `web_game._build_game_state` does not
  send the field yet, so the chip stays hidden until the backend exposes it.
- Docs: the R47.6 "no button yet" UI TODO is resolved.
- QA: `npx tsc --noEmit -p tsconfig.app.json`, eslint on every changed file, `vitest --run`
  for battle / technology / invasion / PlanetCard / game-shell / offers.

## HTTP leftovers from the 2026-12-01 audit: per-seq map, settle_due, commit_many, one commit helper (2026-12-01)

- **Map per `current_seq`** (`api/context.py`, `core/hex_grid.py`): `current_grid` no longer re-syncs one
  shared `HexGrid` on every read. The state-driven layers (token wormholes, breaches, The Fracture,
  Nexus/tile swaps, extra anomalies, designated edge) are applied to a `HexGrid.copy()` cached per
  `current_seq`, so a concurrent reader cannot see a grid whose edges are being rebuilt and an old
  snapshot (hold-rewind, Undo) is not evaluated against today's wormholes. `/setup/player` works on a
  copy and publishes it after a successful commit.
- **`StateService.settle_due(now, registry)`** (`api/app.py`): hold-play expiry, reaction-pause expiry and
  lapsed boost requests are settled once, inside the game lock, by the server clock. Routes that handle a
  window themselves (release/pass/Sabotage, `/reaction-pause/release`) get it still open. A rejected
  request (403/422/404) no longer writes a snapshot, and an inconsistent God-Mode window is skipped
  instead of becoming HTTP 500. "I'm back" presence is recorded only after a successful request.
- **`commit_many` / `EventStore.commit_many`** (`api/state_service.py`, `core/event_store.py`): several
  snapshots (and optional save metadata: map, seats) are written in ONE SQLite transaction. Used by
  `/tactical/move-batch` (one flight plan) and `/setup/player` (state + map); `/game/new` writes the new
  save file first and only then makes it current, so a failure leaves the running game untouched. Rules
  settlement runs before the first write.
- **One commit tail** (`api/commits.py`): `commit_state` / `commit_steps` / `commit_map` replace the ~20
  local `_commit` copies and the inline `replace_state + broadcast` blocks in the routers
  (`broadcast_map=False` where the board cannot change).
- Tests: new cases in `tests/test_http_audit.py` (per-seq grid + copy-on-sync, rejected-request
  snapshot/presence, settle_due, commit_many rollback, setup/new-game rollback, no local `_commit`);
  `tests/test_settle_label_classification.py` now walks `commit_state`/`commit_map`/step lists and
  classifies every router label; updated `tests/test_move_batch.py` (presence lands after the action) and
  `tests/test_reaction_pacing.py` (presence only on a successful request).
- QA: `pytest -q -n auto --dist worksteal --ignore=tests/engine`, ruff, mypy.

## Board rotation, block 1: lattice re-lay behind `boardTurns` (2026-12-01)

Tiles used to turn with the whole painted board (one CSS `rotate`), so planet names, printed
values, units and position numbers ended up sideways. Block 1 prepares the switch to turning
tile *positions* instead — visible behaviour is unchanged, `boardTurns` is always 0 for now.

- **`boardTurns`** (`entities/game/types.ts`, `entities/game/buildGameContext.ts`): number of 60°
  clockwise lattice turns (0…5) that put the viewer's seat on top. `buildGameContext(...,
  boardTurns = 0)` turns every tile position about the home system and stores the value so
  per-direction overlays can shift with it.
- **Turn math** (`entities/geometry/latticeRotation.ts`): `rotatePoint`/`normalizeDegrees` moved out
  of `domains/map/boardRotation.ts` (still re-exported) plus `snapTurns` (angle → 0…5) and
  `rotateHexSide` (board direction → screen edge). `boardRotation.seatTurns` wraps them per seat.
- **Tile positions** (`entities/geometry/tilePositioning.ts`): `latticePivot` = centre of `000`;
  `turns` on `calculateTilePositions` / `calculateSingleTilePosition` /
  `calculateStatTilePositions`, and `turnTileTopLeft` for the top-left corner convention.
- **Edge overlays** (`entities/game/controlBorders.ts`, `tileAdjacency.determineOpenSides`,
  `layers/BorderAnomalyLayer.tsx`): a board direction is painted on `(direction + turns) % 6`, so
  control borders, border anomalies and stat-area borders keep facing the same neighbour.
- **Callers** (`useMapContentSize`, `PlayerStatsArea`, `effectsZoneAnchor`, `MapTilesRenderer`)
  read `boardTurns` from `GameData` and pass it down.
- Tests: `latticeRotation.test.ts` (snap/shift), `tilePositioning.test.ts` (turns 1…5 are a rigid
  rotation of the 6p board with Fracture + Mallice, `000` stays put, seat areas turn with the
  board), `boardRotation.test.ts` (all six seats land on top/bottom within a degree, distinct
  turns).
- QA: `npx tsc --noEmit -p tsconfig.app.json`, eslint on changed files,
  `vitest --run src/domains/map src/entities src/domains/effects src/domains/movement
  src/domains/game-shell/components/KeyMoments src/state` (306 tests). Backend untouched.
- Block 2 followed in the same session (see the next section).

## Board rotation, block 2: the board turns tile positions, not the painting (2026-12-01)

- **Turn computed from the raw seats** (`domains/map/useBoardTurns.ts`): `GameContextProvider`
  resolves the viewer's seat, its stat area and the home-system pivot from the response, then
  passes `boardTurns` into `buildGameContext` (live map and historical previews; the preview cache
  is keyed on it too). `hooks/useViewerSeat.ts` grew `selectViewerSeat`/`useViewerSeatFor(players)`
  so the turn can be read before a `GameData` exists.
- **No CSS rotation left** (`InteractiveMapRenderer`, `MapRenderLayer`, `PannableMapView`): the
  board is painted with `getMapScaleStyle` only. `BoardRotationContext`,
  `useBoardCounterRotation`, `rotatedBounds`/`boardTransform`/`rotationTranslate`/`boardCenter`
  and the per-overlay counter-rotation (player areas, unit picker, tooltip anchors) are gone —
  everything is upright by construction.
- **Hyperlane art** (`MapTile`, `MapTile.module.css`): lanes are printed per edge, so the image
  turns with the lattice through `--tile-turn` (inside the existing seamless transform).
  Wormholes, planets, tokens and frontier marks are tile-local and need no turn.
- Settings copy (`SettingsModal`, `appStore`) now says the tiles stay upright.
- End-to-end: `e2e/board-rotation.e2e.ts` (own backend :8100 / frontend :5273) starts a
  six-player game with `seatRotationSide: "bottom"`, checks that the northern neighbour (101) lands
  straight south of the home system, that no transform on the tile or any ancestor adds rotation,
  then turns the setting off through Settings → Display and checks it flips back and stays upright.
- Tests: full `npx vitest --run` (174 files / 875 tests), `npx tsc --noEmit -p tsconfig.app.json`,
  eslint on changed folders, `npm run build`, `npm run e2e` (the `tools` shortcut spec flaked once
  on the dialog close; it and the new spec pass together).
- Manual check still owed: a 6p save, each seat, top and bottom (movement, PDS volley, replay,
  hyperlanes, control borders, trays, a hero effect with neighbours, Mallice next to The Fracture).

## Animation foundation: one motion scale, motion policy, faction animation setting (2026-12-01)

- **One scale** (`ds/tokens.css` section 9): added `--ds-dur-enter` / `--ds-dur-exit` /
  `--ds-dur-emphasis` and `--ds-ease-out`; the `prefers-reduced-motion` block now zeroes all six
  durations. `styles/tiChrome.css` no longer owns timings: `--ti-dur-in` / `--ti-ease-in` are
  aliases of `--ds-dur-enter` / `--ds-ease-out`, and its own reduced-motion block is gone (the DS
  one covers it).
- **One question** (`shared/motion/motionPolicy.ts`): `prefersReducedMotion()` for effects and
  handlers, `useReducedMotion()` (`useSyncExternalStore` on the media query) and
  `useMotionPolicy()` = `{ reduced, fast, factionFx }` for components. All eleven inline
  `matchMedia("(prefers-reduced-motion: reduce)")` checks now go through it - `GameContextProvider`,
  `DiceTray`, `TutorialSpotlight`, `VictoryScreen`, `GameIntro`, `FactionBackdrop`, `GlyphText`,
  `DamageMarker`, `useMapFlightAnimation`, `HeroBoardFxLayer`, `searchHits`. Behaviour unchanged.
- **Setting** (`shared/motion/factionFx.ts`, `state/appStore.ts`, Settings -> Display -> Animations):
  `factionFx: "full" | "short" | "off"`, default `full`, this browser only, sanitised on load; fast
  mode forces `off`. Consumed by the faction signature moments in the next block (RULES.md 64.5).
- **Guard** (`styles/reducedMotion.test.ts`): every stylesheet with `@keyframes` handles
  `prefers-reduced-motion` or is on the allow list with a reason, and a stale allow entry fails the
  suite. The only two entries are `HeroFxMarks` and `CrimsonFx`, both rendered inside
  `HeroBoardFxLayer`, whose `.layer *` rule neutralises their animations.
  `SystemForces.module.css` got its own block: the loading bar keeps its dimmed look, only the
  pulse is dropped.
- QA: `npx tsc --noEmit -p tsconfig.app.json`, eslint on every changed file, `vitest --run`
  over `src/shared/motion src/styles src/domains/settings src/domains/battle src/domains/setup
  src/domains/map/components/layers src/domains/victory src/domains/tutorial src/domains/search
  src/entities/replay src/state src/shared/ui/Unit` (250 + 7 tests). Backend untouched, so backend
  QA was skipped.

## Key moments: fact-handler table and faction signature registry (2026-12-01, RULES.md 64.5)

- **Fact-handler table** (`KeyMoments/keyMoments.ts`): `momentsForEntry` stops growing a chain of
  `if`s. A `MOMENT_HANDLERS` list (fracture, player, converter, wormhole, tether, deepwrought,
  bastion, crimson, ralnel, obsidian, signature) and a two-entry `GOD_MODE_HANDLERS` list decide what
  an entry produces; `momentsForEntry` only concatenates and sorts. Behaviour unchanged: the hero /
  breakthrough / Custodians facts keep their interleaved order inside one entry, and all 74 existing
  KeyMoments tests pass untouched.
- **Public position on ability notes** (`core/ability_notes.py`, `core/activity.py`,
  `core/game_state.py`): `note(..., position=...)` (and `note_point`) puts the SYSTEM into the
  `ability_used` fact, so a signature can find its tile. Public data only - hidden information still
  never leaves the engine (64.1). The field is optional, so old saves load.
- **Signature moments** (`signatureFx.ts`, `keyMoments.ts`, `KeyMomentStage.tsx`): the new `signature`
  moment starts from an `ability_used` note whose component has a recipe in `SIGNATURE_FX` (empty for
  now - F1 adds the first). Hero notes are skipped (the hero scene owns them), several notes of one
  component collapse into one moment carrying all its systems, God-Mode never triggers one.
- **Tiers**: `A` = board effect with a dim/sweep; `B` = micro mark. `microRecipe()` strips dim, sweep
  and shadows and caps the run at 1.2 s; a B moment renders no Skip button and registers no Escape
  layer, so it never blocks. The "Faction animations" setting is consumed here: `off` drops signatures
  before they queue, `short` (and the OS reduced-motion setting) plays tier A as tier B.
- Docs: `docs/rules/R64.md` 64.5 (mechanism, tiers, setting, queue, guard) and `docs/ANIMATIONS.md`
  (the per-faction plan in block order F1a-F5 plus the app-wide animation audit).
- Guards/tests: `tests/test_signature_fx_guard.py` (the 64.5 table and `SIGNATURE_FX`, both
  directions), `tests/test_activity.py::test_ability_note_carries_public_system`, `signatureFx.test.ts`
  (tier, duration, micro rules, no hero ids), `signatureMoments.test.ts` (stubbed registry: positions,
  collapse, hero skip, God-Mode, ordering).
- QA: `ruff` + `mypy` on the touched modules and tests, `pytest -n auto tests/test_activity.py
  tests/test_signature_fx_guard.py tests/test_hero_board_fx_guard.py tests/test_actor_guard.py`
  (384 tests), `npx tsc --noEmit -p tsconfig.app.json`, eslint on `KeyMoments/`, full
  `vitest --run` (178 files / 888 tests). The new fact field needs a server restart.

## F1a faction signatures: Muaat, Sol, L1Z1X (2026-12-01, RULES.md 64.5)

- **Public position in the notes** (`triggers._run_visible`): a visible hook now names the system of
  its `position` (activation / action / ability) or, when it only knows a planet (Assimilate), that
  planet's system. One helper covers every component with `covers`; hidden information is untouched.
- **Explicit notes for ACTION abilities** (`muaat.resolve_star_forge`, `sol.orbital_drop`): these are
  effects, not trigger hooks, so they had no note at all. They now write `abilities:star_forge` /
  `abilities:orbital_drop` with the chosen system before firing `FACTION_ABILITY_USED`.
- **Three recipes** (`signatureFx.ts`, tier A): Star Forge - the war sun's core swells white-hot, a
  molten ring spins out and ember trails carry the forged ships away (`starforge`); Orbital Drop - two
  heavy capsules land in rings of dust and two infantry chevrons stand up (`orbitaldrop`); Assimilate
  - red circuit paths crawl over the planet, glitch bands tear the image and a scan ring flips it to
  the Mindnet colour (`assimilate`). New drawings in `HeroFxMarks.tsx` + CSS; no new image or sound
  assets.
- Docs: three rows in `docs/rules/R64.md` 64.5, status line in `docs/ANIMATIONS.md`.
- Tests: `signatureFx.test.ts` covers the three recipes (tier, duration, micro rules), the guard
  `tests/test_signature_fx_guard.py` keeps the table and the registry in step, `signatureMarks.test.tsx`
  renders each mark, and each flow test asserts the note names the system (`test_flows_muaat`,
  `test_flows_sol`, `test_flows_l1z1x`).
- QA: `ruff` + `mypy` on the touched modules, full `pytest -n auto --ignore=tests/engine`
  (6043 passed, 112 skipped), `tsc`, eslint, full `vitest --run` (179 files / 900 tests). The new fact
  field needs a server restart.

## F1b faction signatures: Titans, Mahact, Yin (2026-12-01, RULES.md 64.5)

- **Positions in the notes**: Indoctrination passes `combat.position`; Edict threads the combat
  system from its ctx through `_gain_foreign` on both paths (token from reinforcements, and the
  `EDICT_GIVE` follow-up where the opponent hands over a command-sheet token). Awaken is an accepted
  offer, so it writes its own note now. `triggers.accept_offer` deliberately stays unchanged:
  accepted offers do not go through `_run_visible`, and routing them there would alter a core
  trigger path inside a presentation block (and could duplicate notes of hooks that write their
  own).
- **Three recipes** (tier A): Awaken - the dormant rune cracks and an armoured tower rises out of
  the planet in pink magma light (`sleeper`); Edict - a crimson gene helix turns and drags a rival's
  command chip away (`edict`); Indoctrination - a white halo opens over rival infantry and the
  chevron bleeds to Yin white (`indoctrinate`). New drawings in `HeroFxMarks.tsx` + CSS.
- Docs: three rows in `docs/rules/R64.md` 64.5, status line in `docs/ANIMATIONS.md`.
- Tests: the flow tests assert the note names the system (`test_flows_titans`,
  `test_flows_mahact`, `test_flows_yin`); `signatureMarks.test.tsx` now renders all six marks.
- QA: `ruff` + `mypy` on the touched modules, full `pytest -n auto --ignore=tests/engine`
  (6043 passed, 112 skipped), `tsc`, eslint, full `vitest --run` (179 files / 912 tests). The new
  fact field needs a server restart.

## F2a faction signatures: Mentak, Letnev, Sardakk, Jol-Nar (2026-12-01, RULES.md 64.5)

- **In-battle surface** (`battle/BattleSignatureFx.tsx` + `.module.css`, `battle/battleSignatureStore.ts`,
  `BattleOverlay`): the battle window is a full-screen opaque layer (`--z-battle-overlay: 2900`), so a mark
  drawn in map space would be invisible during a combat. User decision (2026-12-01): draw INSIDE the
  window. The new layer is an absolute sibling in `.field` at `z-index: 4` (above the fleet panels and the
  centre panel, below the dice/round stamps at 6) and anchors a mark to `self` (the signature owner's
  panel), `foe` (the opponent's) or `center`. The attacker is the left panel and the defender the right
  one; an owner that is neither side falls back to the middle. Tier B never dims; a tier-A dim covers the
  battle field.
- **Routing** (`KeyMoments/signatureFx.ts`, `KeyMomentStage.tsx`): a recipe is either a map recipe
  (`HeroFxRecipe`) or a battle recipe (`BattleFxRecipe` with `battle: { anchor }` and a mark from
  `BATTLE_MARKS`); `isBattleRecipe()` decides whether the stage calls `useHeroFx` or
  `useBattleSignatureFx`. Both are stopped by the stage. Tiers, the "Faction animations" setting and the
  same-component collapse work unchanged.
- **Positions in the notes**: Ambush passes `combat.position`; Munitions writes its own note in
  `munitions_reroll` (accepted offers leave none); Exotrireme II notes `technologies:exo2` with
  `ctx["position"]`; Hylarim is a MODIFY hook, so `battle.natural_extra_hits` notes generically through
  `ability_notes.note_point` (no component id hardcoded in the engine) only when the extra hits are > 0.
- **Four recipes**: Ambush (A) - cruisers uncloak out of an asteroid shadow at the field edge and fire
  first; Munitions Reserves (B) - casings eject, the chosen dice are reloaded and re-thrown; Exotrireme II
  (A, on the opponent's fleet) - claws rake the enemy line and the ships crumple; J.N.S. Hylarim (B) - a
  natural 9/10 flares blue and splits into three lances. New SVG drawings in `BattleSignatureFx.tsx` + CSS;
  no new image or sound assets.
- Docs: four rows in `docs/rules/R64.md` 64.5 plus the battle-window bullet there, `docs/ANIMATIONS.md`
  (F2 split into F2a/F2b, the decision recorded, the recipe updated for both surfaces).
- Tests: the flow tests assert the note names the system (`test_flows_mentak`, `test_flows_letnev`,
  `test_flows_sardakk`), `test_jolnar.py::test_hylarim_notatka_z_systemem`; `battleSignatureStore.test.ts`
  (anchors, store), `BattleSignatureFx.test.tsx` (every mark paints, panel per anchor, no run), and
  `signatureFx.test.ts` now also checks the surface of every recipe.
- QA: `ruff` + `mypy` on the touched modules, full `pytest -n auto --ignore=tests/engine`
  (6044 passed, 112 skipped), `tsc`, eslint, full `vitest --run` (182 files / 946 tests). The new notes
  need a server restart.

## F2b faction signatures: Nekro, Cabal, Nomad, Argent (2026-12-01, RULES.md 64.5)

- **Positions in the notes**: Technological Singularity threads `position` through `apply_gain` (the
  shared note writer of its Valefar branches too) and `technological_singularity` passes
  `ctx["position"]`; `capture.note_capture` takes an optional `position` - Devour passes the system of
  the destroyed unit and the Cabal Vortex / hero call sites pass theirs as well (the agent captures from
  reinforcements, so it has none); The Thundarian passes `combat.position`; Raid Formation passes the
  combat system in both notes (the forced branch in `battle._apply_afb` and the player-choice branch in
  `argent.raid_formation_choice`).
- **Four recipes, all in the battle window** (the F2a layer, no new plumbing): Technological Singularity
  (B, opponent's side) - the wreck dissolves into a red data stream and a technology chip glitches in;
  Devour (B, opponent's side) - a red maw opens instead of the explosion and drags the destroyed ship
  in; The Thundarian (A, centre) - time ripples inward, the dice fly back up and the round counter
  unwinds; Raid Formation (B, opponent's side) - the AFB salvo strafes in a V-formation and the
  spill-over hits crack sustain armour. New drawings in `BattleSignatureFx.tsx` + CSS; no assets.
- Docs: four rows in `docs/rules/R64.md` 64.5, F2 marked complete in `docs/ANIMATIONS.md` (plan,
  status, handoff).
- Tests: `test_flows_nomad` asserts the note names the system, `test_nekro`, `test_cabal` and
  `test_argent` assert the note position; `BattleSignatureFx.test.tsx` now renders all eight battle
  marks and `signatureFx.test.ts` checks their surface and tier rules.
- QA: `ruff` + `mypy` on the touched modules, full `pytest -n auto --ignore=tests/engine`
  (6044 passed, 112 skipped), `tsc`, eslint, full `vitest --run` (182 files / 966 tests). The new notes
  need a server restart.

## F3a faction signatures: Naalu Foresight, Arborec Mitosis, Winnu Reclamation (2026-12-01, RULES.md 64.5)

- **Positions in the notes**: Foresight now names the DESTINATION system (where the ships reappear and
  the strategy token lands; the flight itself is already animated); Mitosis is an accepted offer, so it
  writes its own note in both branches (infantry and Letani Behemoth), naming the chosen system;
  Reclamation is an accepted offer too and notes the system found through `winnu._mecatol` (Mecatol's
  own position may be the pseudo-tile "mr", so the system is looked up, not derived from the planet id).
- **Three map recipes** (the existing `HeroFxRecipe` path, no new surface): Foresight (A) - violet
  after-images blink out and the strategy token clicks down; Mitosis (B) - a spore puff, a vine curls up
  and an infantry sprouts; Reclamation (A) - the golden imperial sigil stamps the planet and a PDS and a
  space dock rise under a crown halo. Drawings in `HeroFxMarks.tsx` + `HeroFxMarks.module.css`; the map
  layer is already on the reduced-motion allow list.
- Docs: three rows in `docs/rules/R64.md` 64.5; `docs/ANIMATIONS.md` splits F3 into F3a (these three,
  map notes) and F3b (Creuss/Yssaril flight, Saar ACTION).
- Tests: the flow tests assert the note names the system (`test_flows_naalu`, `test_flows_arborec`,
  `test_flows_winnu`), `signatureMarks.test.tsx` renders the three new marks, `signatureFx.test.ts`
  checks tier/duration/surface, the guard keeps the table and the registry in step.
- QA: `ruff` + `mypy` on the touched modules, full `pytest -n auto --ignore=tests/engine`
  (6044 passed, 112 skipped), `tsc`, eslint, full `vitest --run` (182 files / 981 tests). The new notes
  need a server restart.

## F3b faction signatures: Saar Deorbit Barrage, Creuss Dimensional Splicer (2026-12-01, RULES.md 64.5)

- **Positions in the notes**: Deorbit Barrage names the system of the bombarded planet (looked up with
  `system_of_planet` - the target is up to 2 systems from the asteroid field, not the active system);
  Dimensional Splicer names the combat system (`combat.position`).
- **Two recipes on the existing surfaces**: Saar (A) on the map - chunks break off the asteroid field,
  arc across and rain onto the planet (quake, dust ring, crater); Creuss (B) in the battle window - a
  wormhole tear opens over the field and spits the hit into the enemy fleet. Drawings in `HeroFxMarks`
  (map) and `BattleSignatureFx` (battle); no new assets.
- **Scope note recorded in `docs/ANIMATIONS.md`**: the planned Creuss primary (ships fading into a
  wormhole and re-emerging) is already the generic flight for every faction - `jump` legs plus
  `wormholeIn`/`wormholeOut` swirls in `entities/replay/flightPath` - so it needed no new work and the
  Creuss signature is their Dimensional Splicer. Yssaril's flagship translucency is not a note-driven
  effect: the flight path is built per move, so it needs a per-leg "foreign ships" flag and per-unit
  opacity keyframes. It moves to **F3c**.
- Docs: two rows in `docs/rules/R64.md` 64.5; `docs/ANIMATIONS.md` F3 split into F3a/F3b/F3c, the
  Creuss row rewritten.
- Tests: `test_flows_saar` asserts the note names the planet's system, `test_ghost` asserts the Splicer
  note names the combat system; `signatureMarks.test.tsx` renders `deorbit`, and
  `BattleSignatureFx.test.tsx` renders `splicer` (it iterates `BATTLE_MARKS`); the guard keeps the table
  and the registry in step.
- QA: `ruff` + `mypy` on the touched modules, full `pytest -n auto --ignore=tests/engine`
  (6044 passed, 112 skipped), `tsc`, eslint, full `vitest --run` (182 files / 991 tests). The new notes
  need a server restart.

## Faction picker polish (2026-12-01)

- `Step_Faction`: removed the temporary green "Ready" (implemented) badge from the faction list;
  list rows no longer truncate names (wrap to a second line), the list is a bit wider
  (`--gallery-w: clamp(230px, 15vw, 290px)`).
- New `domains/setup/SetupToolbar.tsx`: Settings + Sound as one frosted plate (map-toolbar skin)
  at the far right of the top bar, separated from the Start button — used by all three setup steps.
- QA: `tsc` (app), eslint on changed files, `vitest --run src/domains/setup`. No visual check (dev server down).

## Faction signatures: one visual language (S1) and the remaining 12 factions (2026-12-01, RULES.md 64.5)

- **Why**: the 19 signatures from F1-F3 were drawn one by one - fixed millisecond timings (the
  "Short" setting and tier B cut them off mid-move), colours hard-coded next to `--tone`, glows from
  6 to 44 px, stroke widths from 1 to 9, a different easing per mark, and the battle marks in their
  own coordinate space with their own CSS.
- **One glyph module for both surfaces** (`frontend/src/shared/ui/SignatureMarks/`): every
  signature - map and battle window - is a glyph around (0, 0) built from one grammar:
  - a **12-beat clock** `--beat = --fx-ms / 12`; elements set `--at` / `--len` in beats, so tier B
    is the same choreography played faster, never a truncated one;
  - a shared **frame** (charge halo -> impact ring -> settle) under every glyph;
  - one **palette** from `--tone` (`--hot` white-hot core, `--deep` bodies), stroke tokens
    (1.75 / 3 / 5 px), two glows, four easings, and shared silhouettes (ship, infantry, PDS, dock,
    card, die);
  - **motion primitives** (`pop`, `ring`, `implode`, `stamp`, `flash`, `spin`, `draw`, `drawOut`,
    `rise`, `arrive`, `fall`, `depart`, `swallow`, `wither`, `glitch`, `fadeIn`, `fadeOut`).
  All 19 existing signatures were redrawn on it; their old drawings and CSS left `HeroFxMarks` and
  `BattleSignatureFx` (the battle layer keeps only placement, dim and life; battle glyphs face +x
  and are mirrored for the other side).
- **One rhythm**: every tier-A signature runs 2.8 s with the same light dim; `microRecipe` now also
  compresses the sounds with the picture and drops the quake ("Short" = the same moment, faster).
- **12 more factions** (all 33 now have a signature): Hacan Production Biomes (A, `technologies:pm`),
  Xxcha Peace Accords (A), Keleres Artemiris toll (B), Firmament plot placed (B,
  `abilities:plotsplots` - the plot never shows, only the pinned rival's home), Obsidian Neural
  Parasite (B), Empyrean Watcher (B), Last Bastion Liberate (B), Deepwrought Visionaria Select (B),
  Crimson Subatomic Splicer (B), Ral Nel Nanomachines PDS (B), Naaz-Rokha Eidolon (B, battle
  window) and Yssaril Mageon Implants (B, the plan's secondary - a face-down card; the flagship's
  flight translucency stays open as F3c).
- **Positions in the notes**: Hacan / Xxcha / Crimson write their own note (ACTION or accepted
  offer); Keleres, Obsidian, Empyrean, Bastion, Deepwrought, Ral Nel, Yssaril and the Firmament plot
  note now name their system; Naaz already had it through `triggers._run_visible`.
- Docs: twelve rows and a "one visual language" bullet in `docs/rules/R64.md` 64.5;
  `docs/ANIMATIONS.md` status, handoff recipe (step 4 now = the shared glyph module) and next blocks.
- Tests: `SignatureMarks.test.tsx` (every glyph paints, every moving part is on the clock and has no
  own transform, mirroring, every recipe names a glyph); flow/unit tests assert the new note
  positions (`test_flows_xxcha`, `_keleres`, `_firmament`, `_empyrean`, `_bastion`, `_deepwrought`,
  `_crimson`, `test_hacan`, `test_yssaril`, `test_ralnel`, `test_firmament`).
- QA: `ruff` (src, tests) + `mypy` on the touched modules, full `pytest -n auto --ignore=tests/engine`
  (6045 passed, 112 skipped), `tsc`, eslint, full `vitest --run` (184 files / 1086 tests),
  `npm run build`. No visual check in a live game yet. The new notes need a server restart.

## Research in one window, Technology follow gate, battle hover card beside the fleet (2026-12-01, RULES.md 49.2)

- **Technology primary in one window**: the free and the paid (6 resources) research are picked
  in the same `TechnologyOverlay` (no close / "Loading..." / reopen between them) and go in one
  request: the free step accepts `second` (`{tech: null}` = decline; "Don't research" declines
  both), `CardSpec.next_step` skips `research_paid` then. The old two-request flow still works
  (bots). Brilliant uses the same `TwoResearchOverlay`. `TechnologyOverlay` got a `stage` prop
  (resets the selection without remounting); `afterFirstResearch` drops what the first research
  exhausted (specialty / paying planets, AIDA, relics, grants) and lists it as researched.
- **Multi technology picks** (`TechPickField`, The Tribunii: 2): the tree window stays open until
  all are picked; picks show as owned, the subtitle counts them, "Done" closes early.
- **Technology follow gate**: secondary options carry `follow_blocked` when the cost after
  discounts cannot be paid (ready resources + spendable TG + Aello holders, Specialist Compounds
  pays anything) - "Follow" is disabled with the reason, as for Leadership (R49.md 49.2).
- **Battle hover card**: `BattleUnitHover` + pure `hoverPlacement.placeHoverCard` put the unit
  card beside the hovered fleet's panel (outer side, inner side, below, above) and scale it down
  (min 0.5) when nothing fits, so it never covers the ships being clicked.
- Tests: `test_technology.py` (one-window primary, decline both, follow gate),
  `hoverPlacement.test.ts`, `techModel.test.ts` (spent planets).
- QA: ruff + mypy on touched modules, `pytest -n auto --ignore=tests/engine` (6048 passed; 1
  failure in the untracked `tests/factions/test_scratch_benediction.py`, not part of this block),
  `tsc`, eslint on changed files, vitest (battle, technology, strategy, offers). Skipped:
  `tests/engine`, `npm run build`, live visual check. Backend change needs a server restart.

## Benediction locks every ship-moving ability (2026-12-01, RULES.md 62.23)

- Bug: the Mahact hero blocks retreats (`ActiveCombat.no_retreat`) but Naalu **Foresight** and
  **Skilled Retreat** still moved ships out of that space combat ("neither player can retreat or
  resolve abilities that would move their ships").
- New single gate `retreat.ship_movement_locked(state, position, player)` = `no_retreat` combat in
  that system + the player is one of its two sides. `retreat_destinations` and
  `ships_move_destinations` both go through it, so Skilled Retreat loses its destinations.
- Foresight needed more: its offer is created while `SHIPS_MOVED/AFTER` fires, i.e. before
  `battle.start_combat` exists, so a destination check alone would not stop the offer. The
  Benediction move now fires with `ships_locked=True`
  (`movement.fire_ships_moved` / `direct_move.apply_moves` → `ctx["ships_locked"]`) and Naalu's
  condition declines. `ships_locked` is a property of the move, not of the faction - any future
  "after ships move" ability that would move them can read it.
- Tests: `test_mahact.py` `test_benediction_blokuje_foresight` (no offer, no destination, the
  combat is not parked in TRIGGERS) and `test_benediction_blokuje_skilled_retreat` (no destination
  for either side, the card is not playable). Both tagged `leaders:mahacthero#3`.
- QA: ruff + mypy on the touched modules, `pytest tests/factions` + `tests/rulings_general` +
  `test_ruling_coverage.py` (2957 passed), flow tests for Mahact/Naalu, `test_reactions_combat`.
  Skipped: `tests/engine`, frontend (no frontend change). Backend change needs a server restart.

## Hand dock cards: lore up front, drag hint instead of Reveal (2026-12-01)

- **Action card quick view** (hand dock popover): the "Phase & lore" expander is gone - the
  phase (`meta`) and the flavour are always shown, so the card looks complete on the first
  click. `ActionCardDetailsCard.module.css` deleted (nothing else used it).
- **Playability footer**: the "Reveal to all players" button is removed from the card popover as
  requested; a quiet hint above the button now says how the card actually goes on the table
  ("Drag this card onto the play zone - or use the button below", discard pile when over the
  hand limit). The `/action-card/reveal` endpoint and the activity fact stay in the engine; only
  the hand-dock button is gone.
- **Erwan's Covenant (Harka Leeds)**: only the 3 DRAWN cards are recorded in `card_reveal`
  (`outcome` = new `card_reveal.DRAWN`) and listed in the Activity feed + reveal banner; the
  cards shuffled back into the deck are no longer listed there. Other engine reveals
  (Archaeological Expedition) still show what was discarded. The banner names a `leaders:<id>`
  source after the leader ("Harka Leeds"), not the raw id.
- Tests: `test_keleres.py::test_erwans_covenant_trzy_karty_z_akcja` (3 cards, outcome `drawn`),
  `HandCard.test.tsx` (phase + lore up front, drag hint, no Reveal button),
  `CardRevealBanner.test.tsx` (hero source name, `drawn` outcome).
- QA: ruff + mypy on touched modules, `pytest tests/factions/test_keleres.py
  tests/test_action_cards_economy.py` (113 passed), `tsc`, eslint on changed files, vitest
  (BottomHandDock, ActivityPanel). Skipped: `npm run build`, live visual check. Backend change
  needs a server restart.

## F3c Yssaril flagship translucency in flight; hero animation before / after its window (2026-12-01, RULES.md 64.4, 64.5)

- **F3c, flight translucency**: a ship passing THROUGH a system (not its destination) whose
  space holds another player's ships slips through translucent (opacity 0.28, washed out,
  slightly bright), solid again before and after. `liveMovement.routeLegs` flags the leg
  (`FlightLeg.cloak`, also on a wormhole/portal exit and the lane to a gate inside such a
  system); `flightPath` carries it per chain point / jump end and fades it like the deflector
  field (plateau around the waypoint). Pure presentation: the pace and duration do not change.
  Only a pass-through permit (Y'sia Y'ssrila, Light/Wave Deflector, ...) makes such a move
  legal, so it is read from the board - no faction check, no engine note.
- **Animation before the window**: `diceGate` got a `scene` flag set by `KeyMomentStage` while
  a blocking moment plays (hero scene + board effect, Fracture, breakthrough, Custodians,
  tier-A signature). Every window that already waited for dice (`useAfterDice`: decision
  center, capacity, fleet pool, victory) now also waits for the scene, and production and
  exploration joined the gate. A window already on screen stays; tier-B / "Short" hold nothing.
- **Animation after the decision**: new recipe field `HeroFxRecipe.after`; only
  `arborechero: after "production"` - the Arborec hero's scene and bloom wait (for everyone)
  until its production grant closes, and the bloom lands in the systems the production went
  through. While it waits it holds no windows (`stageBusy` / `scene` stay off).
- Docs: R64 §64.4 (two bullets), §64.5 ("Flight, not a note"), `docs/ANIMATIONS.md` status,
  Yssaril row and handoff.
- Tests: `flightPath.test.ts` (translucent through rival ships, same duration; translucent at a
  wormhole gate), `liveMovement.test.ts` (flag on the passed system, not the destination, not
  for rival ground forces), `diceGate.test.tsx` (a new window waits for the scene, an open one
  stays), `heroBoardFx.test.ts` (only Letani Miasmiala plays after its production).
- QA: `tsc`, eslint on changed files, full `vitest --run` (185 files / 1098 tests),
  `npm run build`, backend guards `test_signature_fx_guard` + `test_hero_board_fx_guard`.
  Frontend only - no server restart needed. Skipped: full backend pytest (no backend change),
  live visual check in a game (translucency look, Arborec timing).

## Data audit green: homebrew deck excluded, Token explore cards resolve to tokens (2026-12-02, RULES.md 37.2)

- **`explores_cpti` was canonical by accident.** The mixed PoK + cpti deck lived in
  `other_decks.json` with `source=pok`, so the loader kept it and its 18 cpti `cardIDs`
  (`fiveac1..3`, `fivetg1..3`, `freetech1..3`, `gain*agent`, `kel3`) leaked into the
  report. The deck now declares `source=cpti`, the source its content depends on, and is
  skipped like the other homebrew decks. The active exploration decks are unchanged
  (`core.variants.explore_deck_ids` filters cards by trait, not by deck entries).
- **`attachmentId` on `resolution=Token` cards is a token, not an attachment.** Gamma
  Wormhole, Ion Storm and Mirage point at `gamma`/`ionalpha`/`mirage` map tokens, which
  have never existed as attachments. `core/references.py` now picks the target category
  from the card's resolution (`Token` -> TOKEN, otherwise ATTACHMENT), so all four resolve
  while real `Attach` cards keep pointing at attachments.
- Result: `uv run python -m src.audit` exits 0. The 11 `unclassified` timing specs
  ("At any time" leaders, three phase-less abilities) and the frontend embedded-data
  drift stay as documented warnings (closed `TriggerKind`, decision D3).
- Tests: `test_references_real_data.py` now asserts zero unresolved references;
  `test_references_props.py` covers Token-vs-Attach resolution; baseline regenerated
  (`decks`: pok 11 -> 10, total 25 -> 24); R37 counts and 37.2 updated.
- QA: `pytest` on the references/audit/docs modules, `ruff` + `mypy` on touched Python.
  The data change needs a server restart.


## Parity test + driver hardening after the seeded setup (2026-12-02)

- `tests/engine/test_parity_rare.py::test_capacity_resolve_matches_http` failed: after the
  seeded `/game/new` the fixture draws a different map, and `_system_with_planet` now returns
  a home system (Jord) whose Space Dock adds 3 fighter-only room (RULES.md 39.6 C4). Sol's
  Advanced Carrier I gives 6, so 7 fighters + 2 infantry = 9 fits exactly and `excess` was 0.
  The scenario now asks `capacity.capacity_report` for the room (one carrier first) and puts
  two fighters over it plus two infantry, so it stays over the limit for every carrier variant
  and dock layout, with several legal removals.
- `tests/engine/driver.py`: `default` (the generator's first candidate, `first_rejected` stat)
  is now recorded per seat instead of leaking between players when a policy drops or rebuilds
  candidates; a `controls` list of the wrong length raises a named `ValueError` instead of
  `zip(strict=True)`; `_leaf_diffs` prints `<missing>` for a key present on one side only
  (it used to say `None`); stray blank line removed.
- `tests/factions/test_deepwrought.py`: `n["detail"] or ""` - `ability_notes` values are
  `str | None`, the only `mypy src tests --strict` error left in the tree.
- QA: `pytest` on the parity/actions/fuzz-probe/route/deepwrought files (76 passed),
  `ruff check src tests`, `mypy src tests` (692 files, clean).

## Agent harness: Opus 5.5 orchestrator, DeepSeek V4.1 Flash workers (2026-12-02)

- Removed the `architect` primary. `.opencode/agents/orchestrator.md`
  (`claude-agent/opus#high`, Opus 5.5 through the Claude Code license) now frames a
  block, writes tickets, delegates implementation to `builder` and uses
  `reviewer`/`explore`/`rulings`/`scribe`/`briefer`; all workers stay on
  `opencode-go/deepseek-v4.1-flash`. The orchestrator verifies the diff, owns design
  and animation decisions, may edit `frontend/src/**` and `docs/**`, and cannot edit
  `src/**` or `tests/**` (permission probe confirmed the denial).
- `designer` (`claude-agent/opus#high`) takes frontend design/animation tickets in
  `frontend/src/**` only, with vitest coverage. No backend access.
- Defaults in `.opencode/opencode.json`: model `claude-agent/opus`, `default_agent:
  orchestrator`; title/summary/compaction/general stay on DeepSeek.
- Tickets: `docs/tickets/README.md` + `_TEMPLATE.md` — one block per
  `T-<nnnn>-<slug>.md`, with status/owner/scope, required sections and runnable QA.
  `tests/test_tickets.py` guards the format, the template and finished tickets.
- Docs: `AGENTS.md` harness section + ticket entry, `docs/README.md` index row.
- QA: `pytest tests/test_tickets.py` (3 passed), `ruff` and `mypy` on the new test.
  Smoke test: Opus orchestrator launched the DeepSeek `explore` subagent and returned
  its answer; a probe write to `src/core/` was denied.

## Main menu for everyone, lobby browser and lobby room (2026-12-02, RULES.md 44.5b, T-0001..T-0003)

- **Everybody starts in the main menu**, also a friend who opened the host's link (no join form, no
  host-only entries). A refresh offers "Return to lobby" / "Return to game".
- **Play screen** (`domains/network/LobbyBrowser.tsx`): remembered player name, "Create lobby"
  (listed or invite only), "Solo vs bots", live lobby list, "Join by address". Joining another
  computer's lobby opens that server with `?join=1&name&home`; leaving returns to the own copy.
- **Discovery** (`api/lobby_discovery.py`): UDP broadcast on port 47800 over LAN / ZeroTier, no
  central server. `GET /lobbies` is public, only the host's computer scans. `POST /lobby/leave`
  frees the seat and the name.
- **Lobby room** (`Step_Players`): lobby name, host, taken seats, invite strip, open seats with
  "Add bot", "Remove" for guests.
- **Lost clicks fixed** (`setupSync.ts`): an answer to an earlier request no longer undoes what was
  clicked meanwhile.
- QA: backend without `tests/engine` 6233 passed, 1 failed (`test_variants::
  test_effects_route_to_variant_version`, passes alone: usage counters installed by another test in
  the same worker); `ruff` and `mypy` on `src tests` clean; `tsc`, `eslint`, vitest of the touched
  folders, `npm run build`. Both network E2E scenarios pass. Skipped: `tests/engine`, two separate
  computers, rebuilding the `.exe` package.
- Open: T-0004 (random draw gives Keleres the hero of a faction in the game, start refused), T-0005
  (E2E waits for a bot speaker), and the E2E shortcuts scenario that sometimes keeps the help window
  open after Escape (cause unknown, in-game code untouched here).
- Needs a server restart; friends need a newly built package.

## Random factions respect The Tribunii in the setup wizard (2026-12-02, RULES.md 62.25, T-0004)

- `resolveRandomFactions` could draw a Council Keleres variant together with the faction of its hero
  (`mentak` + `keleresm`); the server then refused to start the game. The draw now follows the
  server's rule: the hero's faction is never drawn next to a seated variant, and a drawn variant
  switches to a sibling only when its own hero is in the game.
- `factionVariants.variantMentor` reads the hero's faction from the variant's name, like
  `variant_mentor` in `core/setup_service.py`.
- QA: `tsc`, `eslint`, `vitest src/domains/setup` (37 passed). Frontend only.
- Open: a manual pick of such a pair is still reported only by the server at "Start game".

## Esc closes the open window first; reliable browser E2E (2026-12-02, T-0005)

- **Esc under an open window.** With Settings or Keyboard shortcuts open, Esc went to whatever was
  registered below: it skipped a board animation or declined a pending "may" ability, and the window
  stayed open. `ds/escapeLayer.ts` now lets a window with a backdrop (`Modal`, `Drawer`) go first; only
  a transient popup may sit on top. Full-screen and floating game windows keep Esc = Skip.
- **The table loads in the lobby.** `StartScreen` preloads the `/game` chunk while players pick
  factions; before, loading started only after the intro.
- **E2E:** the human is always the speaker in solo scenarios, the scenarios wait for the setup window
  to close and for the table's code before starting the game.
- QA: solo setup 10/10, shortcuts 10/10, three full E2E runs in a row 10/10, full vitest, `tsc`,
  `eslint`, `npm run build`. Frontend only, no server restart.
