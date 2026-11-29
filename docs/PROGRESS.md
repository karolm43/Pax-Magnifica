# Project Progress — Custodian Engine

This file tracks work status between sessions. Updated at the end of every block.
Older, completed blocks (Phase 1 → blocks of 2026-11-25) are in `PROGRESS_ARCHIWUM.md` (read selectively).

> **Current stage:** E8 (REFEREE engine) + hooks: action cards (143/143), relics (23/23 active), general technologies (33/33),
> objectives (80/80), strategy cards (8/8), official agendas (50/50) ✅; **21/30 factions** done (Waves 1–2 ✅, Wave 3: I1 Capture + Cabal + Titans + I2 tokens 🔧 + I3 adjacency + Creuss + Empyrean + Nomad, Wave 4: I4 Coexistence ✅);
> **bot:** B0–B1, B3 ✅, B2 core, next B4 (arena) / B5 (`docs/bot/PLAN.md`).
> Coverage status: `POKRYCIE_HOOKOW.md` (generated, **501 hooks**). Rules: `RULES.md` 29, 43, 53, 65.

## Engine Stage Status

| Stage | Scope | Status |
|---|---|---|
| Phase 1 | Digital board + God-Mode (data, map, setup, editing, Undo) | ✅ completed |
| F0–F18 | Migration to `ti4_web` frontend + player panels + God-Mode UI + Tactical Window / Player Command Banner | ✅ completed |
| E1–E2 | Phases + turn order + strategy phase | ✅ completed |
| E3 | Tactical action (activation, batched movement, flight replay, Space Cannon, combat, invasion, production) | ✅ completed |
| E4 | Component control (exhaust/refresh) + RMB menu | ✅ completed |
| S | Strategy cards 1–8: primary + secondary (`core/strategy_cards/`) | ✅ completed |
| E8 | REFEREE engine: rule validation + timing windows (T1–T9 + reaction pacing, AFK decay, component mutes) | 🔧 in progress (closing ruling gaps & unemitted events) |
| C | Central points C1–C9 (architecture guard) | ✅ completed |
| H1–H3 | Hooks: registry, MODIFY/PERMIT/FORBID points, coverage report (454 hooks) | ✅ completed |
| H1b | Reactions with rewind: hold-play (Sabotage) + hold-rewind (HOLD) | ✅ (RULES.md 53.6, 53.7) |
| H4 | Action cards: ACTION + window reactions + drag-from-hand | ✅ 143/143 |
| — | Relics (23/23 active), general technologies (33/33), objectives (80/80 automatic) | ✅ |
| E6 | Agenda phase (voting, tie-breaking, laws); agenda effects | ✅ full phase + official deck effects (50/50); ⬜ Absol (13+60) |
| H5 | Factions: abilities, leaders, PNs, breakthroughs, faction techs | 🔧 **18/30 factions** (Waves 1–2 ✅, Cabal, Titans; techs 72/102, leaders 54/102, abilities 38/73, PNs 23/40, breakthroughs 18/31, units 46/90); ⬜ 12 factions |
| — | Exploration cards & Galactic Events (0/20) | ✅ Exploration (77/80 + 3 manual); ⏸️ Galactic Events (0/20, deferred) |
| N | Network: N0 `actor_id` ✅, N1 tokens ✅, N2 projection ✅, N3 saves ✅, N5 part 1 ✅, N4 per-game lock ✅ | ✅ |
| QA | pytest-xdist/testmon, ruff, mypy --strict, E2E Playwright (solo + host/guest), ruling coverage guard | ✅ |

**Next steps (order):**
1. **Remaining factions (7):** Nekro, Keleres (Wave 3) → Deepwrought, Last Bastion, Crimson Rebellion, Ral Nel, Firmament/Obsidian (Wave 4).
2. **AI Bot (`docs/bot/PLAN.md`):** B4 (`arena`) → B5 (`legal_actions` for tactical action, combat, action cards) → B6 (`fast` state) → algorithms (evaluation, combat MC, RHEA).
3. **Gaps & audit:** mechanical/ruling gaps (`rulings_status.json`), unemitted timing events (`OKNA_CZASOWE.md`), and ruling debt (`tests/rulings_debt.json`: 93 items).
4. **Deferred (user decision 2026-11-27 — not doing for now):** Galactic Events (0/20), Absol agendas (13+60), general binding deals, hyperlanes, global `cannot` arbitration / interleaved `REACTION` offers.

> Full history of completed blocks with details: `PROGRESS_ARCHIWUM.md`.


## B19 — The Yssaril Tribes (RULES.md 62.22, 2026-11-27)

- All 14 components (`src/core/hooks/factions/yssaril.py`): Stall Tactics, Scheming, Crafty, Transparasteel
  Plating, Mageon Implants, Ssruu, So Ata, Kyver (Guild of Spies), Spy Net, Y'sia Y'ssrila, Blackshade
  Infiltrator, Deepgloom Executable.
- Core points: leader proxy (`rules_hooks.register_leader_proxy` / `leader_proxy`: every other player's
  agent is a source of the Yssaril and reads/writes Ssruu's state in `leaders` + `exhaust`; copies listed in
  `faction_components.owned`, `COMPONENT_EXHAUSTED` carries `proxy`), draw batches
  (`card_draw.draw_action_cards` - one `ACTION_CARDS_DRAWN` per draw: Politics, status phase, Politics
  Rider, Unconventional Measures, Lost Crew), `card_draw.draw_without_event`, `discard_random_action_cards`,
  `hand_limit.unlimited` (PERMIT read before the limit MODIFY), `faction_components.granted_abilities`
  (`data.abilities` of an effect), `oi.info(show=True)` = read-only card chips in a decision.
- Cross fixes: Suffi An answers any player's Pillage against another player (Ssruu copy, ssruu 4); Temporal
  Command Suite readies Ssruu after a copy. Pre-existing guard fix: 6 audited files removed from
  `tests/rulings_debt.json` (`GENERAL_DEBT_LIMIT` 99 -> 93).
- Frontend: Kyver board FX `keyhole` (`YssarilFxMarks.tsx`, mist + fronds + keyhole, blade slash at the
  flash, a card lifted out; area `kyver` = every rival home), sound cues; `DecisionFields` shows `info`
  inputs with `show` as read-only card chips (So Ata / Kyver looks).
- Tests: `tests/factions/test_yssaril.py` (35), `test_flows_yssaril.py` (8), `test_activity.py` (Kyver areas,
  looks never name cards); vitest `yssarilFx`, `YssarilFxMarks`, `describeActivity.yssaril`, `DecisionFields`.
- Gap: Ssruu cannot copy JR-XS455-O (a relic agent - needs a relic proxy). ⚠️ ASSUMPTIONS ("Auto" defaults,
  sequential Kyver, Deepgloom grant to the end of the action phase): RULES.md 62.22.

## Cooperative effects: sellable components (RULES.md 54.15 e, 2026-11-27)

- `cooperative.PullSpec` (`mutual`, `target` / `target_of`, `owner_picks`) on `register_pull` /
  `register_pull_component`. Mutual = owner keeps the offer AND others may request; target = deal
  limited to the requester (offer form + 422 on another answer); owner_picks = the accepted request
  goes to the owner. `ACTION:` components / technologies are requestable on the owner's turn and use
  the owner's component action (`_accept_component`; Wormhole Generator via `_owner_components`).
  `spec_for(key, component=...)` separates a hook and a component on one key (Deepgloom).
- Registered every ticked row of `docs/faction_components_checklist.md` for implemented factions
  (Arborec, Cabal, Empyrean x5, Creuss x2, Hacan, Mentak, Muaat, Naalu, Nomad x3, Titans, Winnu,
  Xxcha, Yssaril). Ssruu inherits the copied agent's registration (proxy).
- Tests: `tests/test_cooperative_specs.py` (mutual, target 422, tech ACTION deal, own-turn only,
  Deepgloom shared key, Ssruu copy, guard over all ticked keys); Empyrean
  and Nomad tests moved to the request flow; `test_cooperative.py` updated (Cabal = mutual pull,
  `PullSpec`).
- Fix: `cooperative.prune` kept boosts on HTTP `offer:` / `reaction-pause` steps but dropped them on
  the bot engine's `bot:offer_*` / `bot:reaction_pause_release` (fuzz mismatch `boosts`) - aligned.
- Pre-existing failures at HEAD (not touched): `test_undo_move::test_active_player_undoes_own_move`,
  `test_player_undo::test_endpoint_undo_mine_cofa_aktywacje_tylko_autorowi`,
  `test_technologies_actions::test_kazda_karta_frontier_da_sie_rozstrzygnac_w_oknie_eksploracji`.
- ⚠️ ASSUMPTIONS: RULES.md 54.15 e (which effects are mutual / owner_picks; Watcher for third
  players; the Creuss picks the token's system).

## B20: The Mahact Gene-Sorcerers (RULES.md 62.23, 2026-11-27)

- All 14 components in `core/hooks/factions/mahact.py`. Central points: other players' tokens in the
  fleet pool (`PlayerState.foreign_fleet_tokens`; `command_tokens.fleet_pool_count` is THE fleet pool
  size - fleet report, Fleet Regulations cap; `remove_fleet_token` = own first, a foreign token goes to
  its owner - agendas, Neuroglaive, action cards routed through it), commander provider
  (`rules_hooks.register_commander_provider`, Imperia), PERMIT `tactical.activate_own_token`
  (Il Na Viroset: both tokens return, turn ends, only PN return conditions fire), FORBID
  `agenda.required_outcome` (Genetic Recombination, enforced in `cast_vote` / `abstain`), FORBID
  `promissory.cannot_receive` + `promissory_notes.giveable` / `purge_from_hand` (Hubris),
  `command_tokens.register_secondary_alternative` (Jae Mir Kan pays a secondary with the active
  player's board token), component space combat `battle.start_combat(source=, position=, attacker=,
  no_retreat=)` + `retreat_destinations` honouring `no_retreat` (Benediction), `technology.purge_technology`
  + `purged_technologies` (Vaults of the Heir; war suns leave with their upgrade).
- Cross fixes: `SHIPS_MOVED` carries `mover` (Voidwatch asks the mover, Nova Seed needs mover = owner)
  and can fire without its own window (`open_window=False` - Sai Seravus waits in the combat's start
  triggers); Armed Forces Standardization counts foreign fleet tokens (holder keeps / returns each);
  S'ula Mentarion / Diplomatic Pressure only offer receivable notes; `tactical_pn_owners` cleared for a
  component combat (no Betray a Friend).
- Frontend: Benediction board FX `benediction` (`MahactFxMarks.tsx`: gene-sigil over the origin, chain of
  command dragging the fleet, six binding links + crown at the combat system; areas `benediction_origin`
  / `benediction`), sounds; web data `mahactEdict` (existing command-sheet/map token UI), `canActivateOwnTokens`
  (tile menu "Activate again (Il Na Viroset...)"), `requiredOutcome` (vote panel note, preselected outcome,
  no abstain); secondary window: Jae Mir Kan switch + system picked on the map
  (`SecondaryTokenAlternatives`); unit keys (`units:...`) resolve to full unit names in the feed.
- Tests: `tests/factions/test_mahact.py` (53), `test_flows_mahact.py` (6), hero area feed; 7 cross-faction
  rulings waiting on the Mahact closed (Neuroglaive 1, Yin Ascendant 1.1, Nova Seed 1.1, AFS 1, Fleet
  Regulations 3, Rout 2, Sai Seravus 2.2); vitest `mahactFx`, `MahactFxMarks`, `describeActivity.mahact`.
- Gaps: Benediction "when you move your own ships" abilities other than Nova Seed are not filtered by
  `mover` (F_mahact benediction 2/2.1/2.3 tested only for Voidwatch / Nova Seed); Jae Mir Kan is ticked
  as cooperative in `faction_components_checklist.md` but a secondary payment is not a pull-able offer.
- ⚠️ ASSUMPTIONS (remaining Benediction capacity choice = cheapest-first, Crimson Legionnaires stay on the
  card without a home planet): RULES.md 62.23. The "Auto" defaults and own-first fleet token removal were
  replaced later (block "Auto only for spending and combat" below).

## Fix: 3 pre-existing failing backend tests (RULES.md 44.7)

- Undo vs presence: the identity middleware records "I'm back" (54.12 e) as its own history snapshot
  (`reaction-settings:presence`) for ANY player's POST - even a rejected one - so another player's click
  closed both player Undo (`/undo/mine`: "Another player has acted since") and `/tactical/undo-move` (422).
  Presence snapshots are now transparent to both (`reaction_prefs.PRESENCE_LABEL`), and presence is carried
  into the restored state like the clock (`reaction_prefs.carry_presence`); undo-move pops the presence
  snapshots on top together with the move and re-records current presence.
- `test_kazda_karta_frontier_da_sie_rozstrzygnac_w_oknie_eksploracji`: Mirage chains a cultural exploration
  from an unpinned deck; Freelancers (intentional `production_grant`) then blocked `finish()`. The test now
  pins the cultural deck to a relic fragment.
- Tests: new `test_migawka_obecnosci_innego_gracza_jest_przezroczysta`; targeted undo / exploration /
  reaction suites (585 passed), ruff, mypy. Full suite and frontend QA skipped (backend-only, targeted scope).

## "Auto" only for spending and combat (user decision 2026-11-27)

- Every non-spending, non-combat choice lost its "Auto": faction hooks (Empyrean, Creuss/Ghost, Mahact, Naalu
  Foresight, Nomad, Titans, Yssaril), action cards (War Effort / Ghost Ship board source, Unstable Planet,
  Refit Troops, Rescue cargo, Investments), agendas (Rearmament, Leadership Rider), Hil Colish move order and
  token redistribution (status phase, Leadership, Warfare, Predictive Intelligence, capacity / fleet pool
  removal windows - `autoAlloc.ts` deleted). Payments, trade goods and combat keep "Auto".
- `offer_inputs`: `choice(..., optional=True)` (field may be skipped, e.g. Mercer's 2nd ground force); a
  skipped `number` without "Auto" = its `min` (the stepper start); `cooperative` never adds an "Auto".
- Fleet pool removal is now ONE point, `command_tokens.remove_fleet_tokens(state, pid, n, reason)`: with tokens
  of several owners (Mahact Edict) the Mahact chooses which leave (`EDICT_REMOVE` decision, `own` count +
  `foreign` owners) instead of "own first". Used by Exchange Program, Clandestine Operations, Research Grant
  Reallocation, Fleet Regulations, Sanction, Genetic Recombination, Neuroglaive.
- Docs: resolved `⚠️ ASSUMPTION` markers in RULES.md 5, 13, 30-65 (user decisions / verified against tirules).
- Tests: updated `auto` asserts across faction and ruling tests; new `@ruling("F_mahact/edict/2")` choice test.

## Sustain Damage once per timing window; Emergency Repairs only units with SUSTAIN DAMAGE

- `ActiveCombat.sustain_spent` + `damage.repair_after_sustain` / `sustain_spent` / `forget_sustain_spent`: a unit
  the Dynamo repaired after it sustained cannot SUSTAIN DAMAGE again until the next Roll Dice step
  (`CombatUnit.spent`); destroyed undamaged units take the "spent" ones first; Direct Hit on a repaired ship
  clears its record. Closes gaps F_empyrean dynamo 1 and C_action_cards reflective-shielding 1.1.
- `battle_units.damaged_with_sustain`: Emergency Repairs repairs only damaged units that currently HAVE the
  ability (own, not lost/denied; The Cavalry's champion only during that combat) - closes F_nomad the-cavalry 2.4.
- Tests: `test_empyrean.py` (dynamo 1), `test_nomad.py` (cavalry 2.4), `test_reactions_combat.py` (reflective 1.1).

## Mecatol Rex: Thunder's Edge tile 112 (RULES.md 2)

- `map_string.is_mecatol_system` / `mecatol_system_id` and `legendary_planets.MECATOL_PLANETS` replace every
  `== "18"` / `"mr"` check (Custodians, Diplomacy, Imperial, Xxcha Peace Accords, Titans Terraform, objectives,
  Fracture ingress, web tiles, demo map, random map).
- ⚠️ ASSUMPTION (RULES.md 2, to confirm): with Thunder's Edge active, new maps use tile 112 (legendary
  *The Galactic Council*) and an explicit `18` is swapped for `112`.
- Tests: `test_map_string.py` (3 new), Mecatol asserts in `test_web_data.py`, `test_demo_map.py`,
  `test_random_map_new_game.py` follow the active tile.

QA (all three blocks): full backend suite (10 failures, all stale asserts, fixed and re-run: 270 passed in
those files), ruff, mypy; frontend `tsc`, eslint (changed files), vitest (62 files, 271 passed). Skipped:
`npm run build` (no new modules/imports), e2e (no wizard/flow change).

## Boosts: turn-end agents during your turn, debt-token payments, no Auto (RULES.md 54.15 f)

- `cooperative._turn_end_previews`: another player's cooperative "at the end of a player's turn" effect
  (Garv and Gunn, Field Marshal Mercer) is listed in the active player's Boosts panel once they have taken an
  action on their own turn (id `te:<owner>:<seq>`, rebuilt on read); accepting resolves it at once with the
  turn's `TURN END` context. ⚠️ ASSUMPTION: resolves on acceptance, not held until End turn.
- Deals may be paid with debt tokens (`request(..., debt_tokens=)`, `POST /boosts/request` `debt_tokens`):
  always possible (RULES.md 47.3), count towards a standing price, given on acceptance (`debt.give_debt_tokens`);
  `deal_view.debtTokens`, `DealLine` / outgoing request text show them.
- `BoostsButton`: no "Auto" (payment starts at 0), "Debt tokens" field always shown.
- Tests: `tests/test_cooperative_turn_end.py` (5), `BoostsButton.test.tsx` (updated).

## B17: The Nekro Virus (RULES.md 62.24)

- `core/hooks/factions/nekro.py`: every component (3 abilities, Valefar X/Y, Valefar Z, 3 leaders, Antivirus,
  The Alastor, Mordred). ✅ User decision (2026-11-28): the Nekro starts owning `vax` + `vay` (data lists only
  `dxa`); an idle assimilator does not count as a technology for objectives/effects.
- Valefar X/Y copies: the copied tech id joins `technologies` + `PlayerState.assimilated`
  (`technology.assimilate` / `release_assimilated` - not a "gain"); exhaust/ready mirrored to the assimilator
  (`core/exhaust.py`); `resolve_unit_variant` accepts a copied faction unit upgrade (faction beats generic on a tie);
  losing a war sun copy removes war suns; `technology.owned_cards` (copies are not owned - AIR "Against").
- Valefar Z: `PlayerState.assimilated_flagships` + `rules_hooks.register_unit_source_provider` (other flagships'
  text hooks work for The Alastor); web data `valefarZTargets` / `valefarCopies`.
- Propagation: PERMIT `technology.research_replaced` in `apply_research` (WHEN fires, no tech, no AFTER/trace) +
  mandatory decision: one pool choice per token (bot-safe first answer); research view `propagation` banner in the TechnologyOverlay; plan_research
  allows an owned tech when replaced (Book of Latvinia: 6 tokens).
- Galactic Threat: PERMIT `agenda.cannot_vote` (`_open_card` blocks, unless `vote_unblockable`); prediction offer
  after reveal (once per agenda phase), correct -> mandatory gain from `voters_for`.
- Technological Singularity: once per combat, opponent's destruction in that combat, not vs Antivirus in play;
  shared gain form (TechnologyOverlay + X/Y/Z token). Commander Acidos skips card swaps (`grant_technology(replacement=True)`,
  Genetic Memory). Hero Devour World: planet on the map + tech of its specialty; `hero_planet` activity fact.
- The Alastor: `ActiveCombat.ground_as_ships` read by `ship_roles` / `combat_units` (space area only; ground forces
  on planets = gap). Fixed along the way: Salai Sai Corian and Raid Formation count ground forces fighting as
  ships; Develop Weaponry counts unit upgrades per unit type.
- Frontend: `HERO_BOARD_FX.nekrohero` + `NekroFxMarks` (viral hex lattice, tendrils, planet implosion, tech core,
  sigil; static sweep, flash/quake, 7 sound cues) aimed at the exact devoured planet; describeActivity tests.
- Tests: `test_nekro.py` (41), `test_rulings_nekro.py` (22, incl. 18 cross-file rulings that waited for the Nekro),
  `test_flows_nekro.py` (7), activity / hero-area feed, frontend `nekroFx`, `NekroFxMarks`, `describeActivity.nekro`.
  Gaps recorded in `rulings_status.json` (Alastor on planets, same-window gains, Infantry II card transfers).

## Assumptions resolved by the user (2026-11-28)

- 27 open `⚠️ ASSUMPTION`s answered (`docs/ASSUMPTIONS_DO_DECYZJI.md`); entries in `R01/R39/R40/R41/R45/R50/R51/
  R53/R57/R60/R62` marked "✅ User decision (2026-11-28)", others re-checked against tirules ("✅ VERIFIED").
  Open contradictions with tirules were listed in `docs/ASSUMPTIONS_SPRZECZNOSCI.md` (19; being resolved — see "Contradictions with tirules" below).
- Code changes: Wormhole Reconstruction "For" links alpha↔beta on the map graph for every "adjacent" effect
  (FORBID `board.linked_wormholes` → `board_graph.linked_wormhole_types` → `HexGrid.sync_linked_wormholes`;
  web data `linkedWormholes` → `WormholeLinkLayer` hover helper). Refit Troops also takes infantry in space
  (`space:<position>`); Scuttle rejects fighters. Strategize must be resolved (`must_resolve`,
  `pass_forbidden` in `SecondaryDecisionModal`, bot legal actions) unless the secondary cannot be resolved.
  Neutrals use upgraded stats without upgrade text abilities (test).
- Tests: `test_action_cards*.py`, `test_thunders_edge.py`, `rulings_general/test_rulings_agendas_2.py`,
  `WormholeLinkLayer.test.tsx`, `wormholeLinks.test.ts`.

## Cross-file rulings sweep (2026-11-28)

- `rulings_status.json` statuses replaced with `@ruling` tests: Mahact Benediction (the mover, not the owner,
  for Voidwatch / Acamar / Xuange / Foresight; Stellar Genesis only for the owner's move), Pillage takes TG
  even with a pending Pillage (`economy.spend_trade_goods(taken=True)`), Ssruu copies another player's
  agent relic (JR-XS455-O, `relic_actions.register_relic_proxy`, Relics tab `copied_by`), Integrated Economy
  compares printed costs (`production.printed_order_cost`), Vuil'raith Amalgamation / Dimensional Tear,
  Empyrean Watcher, Muaat Magmus.
- Tests: `test_cabal.py`, `test_empyrean.py`, `test_mahact.py`, `test_muaat.py`, `test_yssaril.py`,
  `test_flows_yssaril.py`, `rulings_general/test_rulings_technology.py`.

## Playtest fixes: Artuno, Boosts, secondary queue, combat pacing, flight speed (2026-11-28)

- Artuno the Betrayer: "place an equal number of trade goods on this card" now takes them from the supply -
  the Nomad keeps the trade goods they gained, and the card pays the same amount again when readied
  (`economy.stash_on_leader`; RULES.md 62.21).
- Boosts button is always visible; greyed out (`aria-disabled`) while nothing is available or open.
- Secondary queue chip no longer flashes: its query keeps the previous answer between game-state polls
  (`placeholderData: keepPreviousData`), so it stays mounted and clickable.
- Combat: bots pace new rounds (`BotConfig.combat_round_gap_s`, RULES.md 65); the battle window queues a
  volley of another round until the previous one has finished and animates every new log entry
  (`useVolley`); dice fly faster (`DIE_MS` 1800, `READ_MS` 500). Players who are not fighting get a
  "Battle in progress — join" pill instead of the full-screen window.
- Map flights: faster (≈1.7 s per system, quicker ignition/settle, wormhole/portal, cargo pack/unpack) and
  steadier (shorter come-about / park swing, longer look-ahead, lower path tension - no S-bends).
- Tests: `test_nomad.py`, `test_flows_nomad.py`, `test_bot_runner.py`, `useVolley.test.ts`,
  `BoostsButton.test.tsx`.

## Intelligent Tutorial & Presentation Tour (UI only, 2026-11-28)

- Target registry: stable `data-tutorial-id` on key HUD regions (`domains/tutorial/targets.ts`):
  map, phase panel, economy/command pools, turn controls, strategy cards, tactical action, hand, map
  toolbar/lenses, board HUD/objectives/players, secondary decision, battle, production.
- Guided UI Tour (`TutorialTour`, `TutorialSpotlight`, `tourSteps.ts`): offered once per game on the first
  visit (Start tour / Not now / Skip all); 8 spotlighted steps with an auto-positioned callout, keyboard
  navigation (←/→/Esc), steps whose region is not mounted are skipped. "Restart tour" in the map toolbar
  help area and in How to play re-enables tips and replays the tour (for live presentations).
- "What now?" coach: every hint names its UI region (`CoachHint.targetId`); "Show me" pulses it.
- First-time milestone tips (`MilestoneTips`, `milestones.ts`): strategy pick, first tactical action,
  secondary, combat, production; "Got it" or the moment passing dismisses them; "Skip all" turns them off.
- Contextual `?` micro-helps (`HelpPopover`, `microHelps.ts`): command pools and trade goods
  (ResourceBar), tactical action panel, secondary decision, battle window.
- State persisted in `localStorage` (`tutorialStore.ts`); `--z-tutorial` z-index token.
- Tests: `tutorialStore.test.ts`, `coachHint.test.ts`, `tourSteps.test.ts`, `TutorialTour.test.tsx`,
  `milestones.test.ts`, `MilestoneTips.test.tsx`, `CoachSection.test.tsx`, `HelpPopover.test.tsx`,
  `HowToPlayModal.test.tsx`.

## Fix: Ssruu copy of T'ro placed infantry twice (RULES.md 62.22)

- With Ssruu copying another player's agent, both the Yssaril and the agent's owner hold its text, so
  the `COMPONENT_EXHAUSTED/AFTER` follow-up hook fired once per holder (two "place 2 infantry" decisions).
- The follow-up conditions now require the exhauster (`ctx["player"] == player_id`): T'ro (Sardakk),
  Acamar (Empyrean), Field Marshal Mercer (Nomad).
- Test: `tests/factions/test_flows_yssaril.py::test_ssruu_copy_of_tro_places_infantry_once`.

## UI: even decision-window option tiles

- One tile grid (`DecisionFields.module.css` `.tiles`, also used by `PaymentTiles`): tiles fill the whole
  row (`auto-fit`, min 180px), equal row height, min-height 56px.
- The ⓘ / "show on map" buttons sit vertically centred at the right edge instead of the top corner.

## Four more assumptions confirmed (2026-11-28)

- Docs only: turn-end boost resolves on acceptance (R54 54.15 f), tile `112` as Mecatol with Thunder's Edge (R02),
  Ion Storm and JR-XS455-O kept as implemented (R63 63.5, R59) marked as user decisions.

## Contradictions with tirules, batch 1: cards, laws, traits (2026-11-28)

- Stale entries removed: Ion Storm in an entropic scar (already discarded, R01) and Skilled Retreat token source (R53).
- Book of Latvinia: the Nekro must take both picks (six command tokens, zero technologies — C_relics book-of-latvinia/3).
- Signal Jamming may target a player who already has a token in the system; central
  `command_tokens.place_on_board_from_reinforcements` leaves the token in reinforcements and returns `False`
  (R_command_tokens rules-reference/6).
- Neutral supply limits: central `board_reinforcements.place_neutral` (Pirate Contract, Pirate Fleet, Mercenary
  Contract) places only what is left (R_neutral_units notes/11; ⚠️ ASSUMPTION: standard plastic limits).
- Articles of War: central `rules_hooks.effective_unit` strips data abilities of mechs (Bombardment, Space Cannon,
  PRODUCTION, AFB, Planetary Shield); cost and combat values stay (C_agendas articles-of-war/1).
- Attachment traits (Terraform) now reach every trait reader: invasion explore flag, L1Z1X/Saar/Naaz/Xxcha hooks,
  Crown of Emphidia, technology actions (F_ul terraform/4).
- Tests: `test_action_cards_board.py`, `test_rulings_agendas.py`, `test_rulings_nekro.py`, `test_titans.py`.

## Contradictions with tirules, batch 2: exploration, combat, relics, elimination (2026-11-29)

- Several planets gained in one Establish Control: gained ONE AT A TIME in the player's order, each explored before the
  next (`ExplorationState.pending_gain`, R_exploration rules-reference; R46).
- Multiverse Shift: the player picks the order of frontier explorations on the map (`frontier_order` decision; R62).
- Classified Document Leaks: R51 entry updated (scoring path landed in batch 1).
- Crash Landing: the landed ground force coexists by choice — no automatic ground combat (`coexistence.choose`; R53).
- The Silver Flame: the home system TILE is purged (`tile_swap.purge_tile`, `GameState.purged_systems`; R59).
- The Alastor: ground forces on planets may participate and stay on their planets
  (`ActiveCombat.ground_on_planets_as_ships`, spread combat groups; R62).
- Elimination is checked after every game step in every phase (`step_settle` → `elimination.settle`; R66).
- Benediction: fixed `target` used before assignment in the capacity check (Mahact hero).

## Contradictions with tirules, batch 3: hyperlanes (2026-11-29)

- `HexGrid.build_edges` follows hyperlane lanes (AsyncTI4 `hyperlanes.properties`, `core/hyperlanes.py`): systems
  joined across one or more hyperlane tiles are adjacent for all purposes (edge kind `hyperlane`); hyperlane tiles have
  no edges of their own, and a side touching one is not the board edge (R02, R_hyperlanes). `R_hyperlanes` left the rulings debt.
- Tests: `tests/rulings_general/test_rulings_hyperlanes.py`.

## Contradictions with tirules, batch 4: reaction timing (2026-11-29)

- Reflective Shielding: playable after any Sustain Damage in combat, also once the opponent already assigned — the
  hits are assigned immediately (C_action_cards reflective-shielding/2; R53).
- Assault Cannon: a player facing it may use ONE start-of-combat ability before it; their other start-of-combat
  offers are parked and offered again after the Assault Cannon stage (`core/combat_start_offers.py`; R56).
- Trade Agreement: "when ... replenishes" happens at the moment — each replenishment gets a protective pause and the
  window ends with it; the replenished player cannot trade during that pause (R61, R54.10).
- REACTION window interleaving: after resolving an ability a player with more optional offers goes to the back of the
  queue (`triggers._advance_window(resolved=True)`; R54.7a, R_abilities notes/8.1).
- `docs/ASSUMPTIONS_SPRZECZNOSCI.md`: no open contradictions left.

## Move Ships: unit picker beside the source system (2026-11-29)

- Clicking a glowing source system opens a compact bar right next to the hex (`domains/movement/MoveUnitPicker.tsx`,
  mounted in `MapRenderLayer`, counter-scaled to constant screen size): one square card per ship type and per
  fighter / ground force stack in that system (planet name under planet units), `selected/available` counter,
  click +1 (wraps), right-click -1, Shift = all, inline × clears. Nothing is selected on open.
- "Add" stages the leg into the flight plan (route + count on the map); ×, Escape or a click away (not a map pan,
  glowing target or window) drops the unstaged leg — the flight plan is untouched.
- The picker and the tactical window's leg editor (`MoveRouteBox`) edit the same draft through `useLegEditor`; the
  Ion Storm wormhole choice moved into `MoveDraft.ionStormToken` (kept when a staged leg is reopened).
- Tests: `MoveUnitPicker.test.tsx`. Frontend only.

## Reaction windows: bluff auto-pass actually closes early (2026-11-29)

- Bug: with Quick windows + bluff range (default for UI games) the server set a private early close
  (`closes_after`), but clients asked for `release` only when the full public countdown hit zero, so every window
  ran its full 20 s. `useWindowCountdown` now takes `probe` and asks once per second while `bluffProbe(state)`
  (both banners: protective pause and Sabotage window); the server still decides (`expired`). Not while frozen.
- Auto-passed players now read "You've passed (the engine passes for you when no card in your hand can react
  here)" instead of a bare "not reacting" — the Pass button is shown only to players who hold a playable card (54.11).
- Tests: `useWindowCountdown.test.ts`, `ReactionPauseBanner.test.tsx`. Frontend only (R54.13 note).

## Decision forms: "A or B" branches, dependent fields; decluttered hand + DecisionCenter (2026-11-29)

- Schema (`core/offer_inputs`, R56.5b): `exclusive_group` (one decision, exactly one branch answered, no
  "Do not ..." options) and `when_in` / `when_not_in` (field hidden, unvalidated and unsent until an earlier answer
  matches). Playability gate (`has_legal_answer`, also action cards), bots (`minimal_params`, `param_variants`) and
  the UI (`activeInputs` / `exclusiveSiblings`, "or" divider in `DecisionFields`) read the same structure.
- Audit: `scripts/audit_offer_inputs.py` -> `docs/AUDIT_OFFER_INPUTS.md` (293 input functions, 288 executed on
  synthetic games). Fixed: Brilliance (exclusive), I48S, Rearmament Agreement, Awaken, N'orr Supremacy (`when`),
  JR-XS455-O (per chosen player placement + payment widget), Al'raith Ix Ianovar (two map picks instead of
  4 from/to fields; ⚠️ ASSUMPTION identical tokens -> pairing irrelevant), Reparations (field per taker),
  Rescue (`unit_at`), Military Support (planet `ref`).
- UI: hand cards = compact chips (2-line name, category edge, playable / locked / reaction state, no pulse),
  quick-play popover without lore (behind "Phase & lore"); DecisionCenter hidden when idle, "Required" on top,
  "Optional" (reactions, available now) collapsible (`DecisionColumn`); DecisionFrame clamps text over 160 chars
  to 2 lines, notes collapsed. `describeOption` no longer turns a plain value ("reinforcements") into a card.
- Tests: `test_offer_inputs_structure.py`, per-form tests next to each component, `useActionCard.test.ts`,
  `DecisionFields.test.tsx`, `DecisionFrame.test.tsx`, `DecisionColumn.test.tsx`, `HandCard.test.tsx`; `/dev/ui`
  section "Decision Center & Hand".

## Binding deals: deal terms on the transaction table (RULES.md 47.7, 2026-11-29)

- `core/deals.py`: `TransactionSide.deal_terms` = what a side commits to do RIGHT NOW (R_deals: only terms that
  can be resolved immediately are binding). Validated by a dry run on a clone when placed; performed atomically,
  before the component exchange, when both sides are Ready (failure aborts everything). Terms-only tables need no
  neighbors / turn / phase (R_deals 1). Kinds via `deals.register_term`: `promissory` (core: play a note already in
  hand with agreed params, e.g. Creuss IFF token placement) and `sleeper` (Titans hook: Slumberstate permission
  on a named planet). `NON_BINDING` kinds (action card, Pillage waiver, passage, future) are rejected with the
  ruling as reason. ⚠️ ASSUMPTION: bots never commit to a term (`bot_accepts`).
- API: `deal_terms` on `TransactionSideRequest` / `dealTerms` on the side view. No UI editor yet (API only).
- Rulings: R_deals audited (removed from `rulings_debt.json`, `GENERAL_DEBT_LIMIT` 91); resolved
  `F_ul/slumberstate-computing/3.1`, `F_creuss/creuss-iff/2`, `F_jol_nar/research-agreement/3`,
  `F_mentak/pillage/6.1`, `R_movement/notes/7`; `C_action_cards/lie-in-wait/1` stays `na` (new reason). Gaps:
  R_deals notes 3.2 / 3.4 (no Space Cannon / vote terms), 3.3 (conflicts with the 47.4 user decision - open).
- Tests: `rulings_general/test_rulings_deals.py`, `test_titans.py` (deal sleeper), `test_flows_ghost.py` (IFF via API).

## Coexistence control hand-off (RULES.md 40.1 I7b, 23, 2026-11-29)

- `control.settle_planet` (called from `unit_ops.take_units` whenever units leave a planet): a controller with no
  ground forces/structures left on a planet where other players have units loses it to the first of them in
  ability-resolution order (`control.successor` = `triggers.resolution_order`), planet gained exhausted. Immediate
  outside an invasion; during an invasion of that system deferred to the end of Establish Control
  (`control.settle_system`, skipping planets pending an exploration gain) and re-checked in `clear_invasion`.
  `settle=False` on `take_units`/`remove_units`/`transfer_units` for multi-type moves (Pride of Kenara settles once).
- `coexistence.choose` on the controller's own planet (notes 2.2 / 7.3): control passes to another player with units
  (deferred to Establish Control during an invasion; alone again = retains control, stops coexisting).
  `peaceful` now includes such a pending controller; `set_planet_control` drops the new owner from the list.
- Behaviour change: Pride of Kenara on a planet with coexisting units - after the Hacan units leave, the receiver
  (no units there) loses the planet to the coexisting player (F_hacan pride-of-kenara 4 "before coexistence would
  end"; test updated). ⚠️ ASSUMPTION: "next coexisting player" = first candidate in resolution order.
- Rulings: R_coexistence notes 2.2, 7, 7.1, 7.3, 7.4 closed; R_control audited (removed from `rulings_debt.json`,
  `GENERAL_DEBT_LIMIT` 90; rules-reference/7 and notes/1 `na` - control tokens are derived from `planet_owners`).
- Tests: `rulings_general/test_rulings_r_control.py`, `test_coexistence.py`, `factions/test_rulings_hacan.py`,
  `factions/test_hacan.py`.

## Objectives: only ships count as ships (RULES.md 41.4, 2026-11-29)

- Bug: `objective_progress.View.ships_in` / `non_fighter_ships_in` summed everything in `space_units`, so
  ground forces carried in the space area and a Saar Floating Factory were counted as ships (Raise a Fleet showed
  e.g. 8/5). Now both go through `ship_roles.space_ships` (also counts Eidolon Maximum on a planet,
  F_naaz_rokha eidolon-maximum 2.2). Affects Raise a Fleet, Command an Armada, Intimidate Council, Control the
  Region, Threaten Enemies, Learn the Secrets of the Cosmos, Become the Gatekeeper, Occupy the Seat of the Empire,
  Cut Supply Lines.
- Cut Supply Lines also counts another player's Floating Factory (space dock in the space area).
- Audit of the remaining evaluators against card texts + C_objectives: no other mismatch found.
- Tests: `test_objective_progress.py` (C_objectives control-the-region 1-2, intimidate-council 2,
  become-the-gatekeeper 2).

## Enigmatic Device relic + C_objectives audit (RULES.md 41.x, 59, 2026-11-29)

- Relic `enigmaticdevice` (AsyncTI4 fake relic, same text as exploration `ed1/ed2`): ACTION from the Relics tab -
  purge, then the shared research window (6 resources, technology in `TechnologyOverlay`; `research_offer`
  decision `enigmatic_device_relic`), blocked below 6 available resources. `relic_actions._ACTION_HEADER` now also
  matches `ACTION:` after a sentence. Hook coverage: relics 24/24.
- C_objectives audited (removed from `rulings_debt.json`, `GENERAL_DEBT_LIMIT` 89); fixes:
  objective home systems via `board_graph.home_positions*` (Creuss Gate is not a home, Creuss tile is) in
  `objective_progress.View`, Darken the Skies and Become a Martyr; Become a Martyr in an eliminated player's home
  and not when the loss eliminates the player; Terraform attached to a planet = note in that planet owner's play
  area (Betray a Friend, Strengthen Bonds); Make an Example via Harrow (`ActiveCombat.round_end_bombardment`,
  new field - restart the backend); Van Hauge / Direct Hit vs Space Cannon credit their owner (`destroyed_by`)
  for Turn Their Fleets to Dust Ω.
- Statuses: 7/8-player "Ring 3" edge (gap), Prove Endurance unpass (requires Ral Nel), Ω-superseded and
  timing-by-construction points (`na`).
- Tests: `test_objective_rulings.py` (new), `test_frontier_cards.py`, marks in `test_objective_events.py`,
  `test_objective_progress.py`, `factions/test_{nekro,naaz,ghost,saar}.py`.

## Nekro engine gaps: The Alastor, Singularity mid-window, Valefar edge cases (RULES.md 62.24, 66.2, 2026-11-29)

- The Alastor: structures that are ground forces (copied Hel Titan II PDS) can fight from their planets;
  chosen ground forces (space area or planet) blockade floating docks and capturers' docks
  (`ship_roles.has_chosen_ground_ships`; F_saar floating-factory 14.1).
- Immediate elimination after a player's own hit assignment in a space combat (`battle.eliminate_in_combat`,
  shared with Strike Wing Alpha II); kill objectives of the same simultaneous Assign Hits step are deferred
  for a player still to assign (`ActiveCombat.assigning_losses` / `deferred_scores`, `assigned` in the
  UNIT_DESTROYED context); Direct Hit kills score at once and a win beats the elimination.
- REACTION windows keep their event context (`TimingWindow.event_ctx`); `triggers.offer_new_source` offers a
  technology / Valefar copy gained inside the open window (Singularity -> Dimensional Splicer).
- Infantry upgrade cards: only the card in effect rolls/returns (`technologies_passive.card_in_effect`), one
  on-card pool per player (Crimson Legionnaire II moved onto `PlayerState.infantry_ii_on_card`), settled on
  copy/loss (`technology.settle_card_infantry`); Singularity Infantry II: no roll for same-step losses, a
  retroactive roll after a Direct Hit trigger.
- Floating Factory II + Vortex: captured units return before the blockaded dock dies
  (`capture.release_to_blockaders`); losing a copied FF II lands docks (`technology.land_stranded_docks`, map
  decision `nekro_docks_land` when ambiguous).
- Stalemate (`core/battle_stalemate.py`, new MODIFY point `combat.round_repairs` for Duranium Armor): the
  attacker must retreat or destroys its units - detection is an `⚠️ ASSUMPTION` (RULES.md 62.24).
- New state fields (`TimingWindow.event_ctx`, `ActiveCombat.assigning_losses` / `deferred_scores`) - restart
  the backend. Tests: `factions/test_rulings_nekro.py` (14 rulings, statuses removed from `rulings_status.json`).

## 2026-11-29 — Window frame audit: controls in custom headers, no dead side strip (frontend)

- Root cause (Leadership and every strategy-card window): an untitled `ds/Modal` with window controls
  (`AppModal minimizable` + `withCloseButton={false}`) floated "−" in the corner and reserved
  `padding + 58px` down the WHOLE right side of the body, while the card view (`PromptShell`) drew its own
  header — a dead strip beside the content and a "−" detached from the header row.
- Fix: `ds/overlays` `WindowControlsHost` + `<WindowControls />`. A custom header (`PromptShell`, embedded
  `DecisionFrame`) hosts the window's "−"/"×" in its row; without a host the window shows a slim controls row
  above the body (never a side strip). Untitled floating windows drag by the body (now also `ComponentUseModal`).
- `PromptDock` uses the same host (no extra bar above the card header) and the shared `MinimizeButton` from
  `AppModal` (was an unstyled native button).
- Same bug in: `StrategyPrimaryStepModal` (all modal-mode primaries: Leadership, Diplomacy, Politics,
  Construction, Trade, Warfare, Imperial), `SecondaryDecisionModal` with a card view (Leadership, Diplomacy,
  Imperial secondaries); `PromptDock` (Diplomacy/Construction/Warfare dock steps, Construction secondary) had
  the extra "−" bar.
- `/dev/ui` gallery: "Strategy primary — Leadership", "Strategy dock — PromptDock", "Embedded + minimizable".
  Playwright audit of every gallery window at 1280×720 and 1920×1080: no dead strip, no horizontal overflow,
  nothing off screen.
- Tests: vitest `ds/overlays.test.tsx` (controls in custom header / fallback row / titled window); e2e 8/8.
