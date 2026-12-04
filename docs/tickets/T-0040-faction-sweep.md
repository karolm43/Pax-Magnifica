---
id: T-0040
title: Sweep every faction with bot games and fix the rule bugs they find
status: review
owner: builder
scope: backend
created: 2026-12-02
---

## Goal

Every implemented faction plays several full bot games, with its abilities, leaders, mechs, technologies,
promissory notes and breakthrough in use, without a crash, a stall or a corrupted state.

## Context

- Fuzzer: `docs/bot/FUZZER.md` §5a (`--faction X|all`, `--components`, `--illegal`), failure bundles and
  replay §6. Arena: `docs/bot/ARENA.md`. Implemented factions: `src/core/faction_support.py`.
- Bugs found this way so far: T-0014, T-0016, T-0019, T-0028 (read their `## Result` for the patterns: an
  offer nobody can answer, a mandatory step without a legal move, a token that disappears, an unsynced map).
- Rules: card texts in `assets/`, rulings `docs/rules_tirules/F_<faction>.md`, `docs/rules/R62.md`. Contract
  preview: `uv run python -m tests.rulings <faction>`; gaps: `tests/rulings_status.json`.

## Steps

1. Sweep: `--faction all` with at least 3 games per faction over the scenarios `mixed`, `combat`, `cards`,
   `siege` and `late`, plus `--illegal 0.1` and `--components`. Keep the failure bundles outside the repo.
2. Arena sweep with autonomous bots: fixed line-ups that seat every faction at least twice
   (`--factions ... --bots greedy,random`, `--max-rounds 6`).
3. For each distinct failure: reproduce it, find the root cause, check the rule source, fix it in the right
   layer with a regression test (and the ruling tag where it applies). One entry per bug in `## Result`:
   faction, symptom, cause, rule source, fix, test.
4. List the components that never fired for each faction. For those with no flow or unit test either, add a
   test; otherwise only list them.
5. Repeat the sweep with new seeds until a complete pass has no failure.

## Done when

- One complete sweep (all factions, all five scenarios) with fresh seeds ends with 0 failures.
- Every fixed bug has a test that fails without the fix.

## QA

```bash
uv run python -m tests.engine.fuzz --faction all --games 90 --rounds 5 --jobs 6 --components --web-data-every 25
uv run pytest -q -n auto --dist worksteal
uv run ruff check src tests
uv run mypy src tests
```

## Out of scope

- Frontend, bot strength, new content. A question the rule sources do not answer: write it down with the
  faction and go on with the next bug, do not guess.

## Result

Work in progress (overnight sweep). Bugs found by `--faction all` runs (`--scenario` mixed/combat/cards/
siege/late, `--illegal 0.1`, `--components`), each with cause, rule source, fix and regression test.

### 1. Compensated Disarmament stalls the speaker when Custodia Vigilia is elected

- Faction / symptom: Council Keleres + any agenda that elects a planet. Fuzz `mixed` seed 4: AGENDA
  phase, `agenda_confirm` refused with "Planet custodiavigilia is not on the board", nobody can move.
- Cause: `agenda_phase.candidate_outcomes` correctly includes an off-board planet card
  (`objectives.planet_owners` merges `state.offboard_planets`), while the effect hooks resolved the
  elected planet with `card_helpers.system_of_planet`, which raises for a card in no system.
- Rule source: `docs/rules_tirules/F_keleres.md` "Custodia Vigilia" 2-3 and 6 ("not on the game board,
  and does not exist in a system"; "units cannot be placed"; "counts as a planet for agendas if it meets
  the specific criteria"); `C_agendas/compensated-disarmament/3` (an empty planet can be elected);
  `RULES.md` 62.25.
- Fix: `card_helpers.system_of_planet_or_none` (the raised version now delegates to it);
  `agendas_directives._disarmament` and `_redistribution` return early for a planet in no system - no
  ground forces to destroy and no unit can be placed there, so the effect is a no-op.
- Test: `tests/rulings_general/test_rulings_agendas.py`
  `test_disarmament_elected_custodia_vigilia_has_no_effect`,
  `test_redistribution_elected_custodia_vigilia_has_no_effect` (both raise without the fix).
- Replay: `--replay-file .../fuzz_mixed_seed4.json` now plays to round 5 (714 steps, 0 failures).

### 2. Fuzzer VP invariant double-counts the Custodians token

- Faction / symptom: any faction. `mixed` seed 8 and `combat` seed 2: `pN.victory_points 1 !=
  recomputed 2` right after the token was removed.
- Cause: `custodians.claim` records the point in BOTH `objectives.scored["custodians"]` (the card) and
  `objectives.point_sources["custodians"]` (the points panel); `fuzz.recomputed_vp` summed both.
  `src/api/web_points.py::_ledger` already skipped the ledger entry for the token.
- Rule source: `docs/rules/R_custodians_token.md` (1 VP), `award_points` is the single writer;
  src/api/web_points.py shows the intended ledger view.
- Fix: `tests/engine/fuzz.py::recomputed_vp` skips `objectives.SOURCE_CUSTODIANS` in the ledger.
- Test: `tests/engine/test_fuzz_probes.py::test_vp_recompute_counts_the_custodians_token_once`.

### 3. Skilled Retreat leaves "start of a combat round" offers unanswerable

- Faction / symptom: Letnev (Gravleash Maneuvers) in any combat. `mixed` seed 12: ACTION phase,
  Letnev's Gravleash offer still pending after the combat ended by Skilled Retreat; its ship list was
  empty, so the mandatory offer could never be answered and the game stalled.
- Cause: `battle.end_combat_as_draw` ended the combat but left the offers fired in the same
  "start of a combat round" moment (the card is played in that window, so the round never begins).
- Rule source: `assets/data/action_cards/action_cards.json` "Skilled Retreat" ("At the start of a
  combat round ... the space combat ends in a draw") + `C_action_cards/skilled-retreat/1-2`; the round
  start abilities of that moment cannot resolve once there is no round (`RULES.md` 56).
- Fix: `battle.end_combat_as_draw` calls `triggers.drop_offers(COMBAT_ROUND, START)` (also closes that
  REACTION window); the `COMBAT/END` moment is untouched.
- Test: `tests/rulings_general/test_rulings_ac_combat_move.py`
  `test_combat_ending_in_the_round_start_window_drops_its_offers` (real Letnev Gravleash offer).

### 4. Fuzzer spends its step budget re-asking a free request (Titans Slumberstate)

- Faction / symptom: Titans breakthrough, `mixed` seed 6 (all seats HUMAN): 5000 steps in round 3,
  hundreds of pending "Slumberstate Computing: sleeper token" offers.
- Cause: a free component use that only asks another player is legal to repeat for ever; the
  generator bounds engine seats with `core.asks` (`RULES.md` 65.9) but the fuzz driver also plays
  HUMAN seats, which the generator deliberately never filters, so random play kept asking.
- Rule source: `F_ul/slumberstate-computing/2-4` (no timing window; "other players may allow"), so
  core is right to allow the repeat; `RULES.md` 65.9 bounds only the bot generator.
- Fix: `engine/legal_social.recorded_ask` (the ask bound as a standalone function) and
  `tests/engine/driver.without_repeated_asks`, applied to every seat the fuzzer drives (a simulated
  human is not a griefing one).
- Test: `tests/test_bot_seat.py::test_driver_bounds_a_simulated_human_seat_ask_too`.

### 5. `turn_end` is accepted after every turn is over and changes nothing (arena loop)

- Faction / symptom: any. Arena seed 1 rotation 0: the random bot repeated `turn_end` 20 times and
  the match stalled. Every player had passed, the turn was already handed to the speaker, and p3
  was over the action-card hand limit (so the phase could not advance).
- Cause: `turn_flow.end_turn` did not know the action-phase-exhausted configuration. With everyone
  passed, `next_unpassed_player` is `None`, so it set the active player to the speaker (unchanged)
  and wrote the same `turn_end_window` - a legal action with no effect.
- Rule source: `RULES.md` 31.4 (no automatic transition; the speaker announces the phase change
  once all players passed) and 31.2 (a turn is ended by its owner); `docs/rules_tirules/R_action_phase`
  "perform a single action".
- Fix: `turn_flow.turn_is_over` (everyone passed + `turn_end_window.next_player is None`) and a
  `ValueError` in `end_turn` for it; `engine/legal._action_phase` no longer offers `TurnEnd` in that
  state (the blocked seat, here the hand-limit discard, has the move).
- Test: `tests/test_turn_flow.py::test_end_turn_after_the_last_turn_was_handed_over_is_refused`,
  `tests/engine/test_legal_windows.py::test_no_turn_end_when_every_turn_is_over`.

### 6. A simulated clock jump left an expired boost request answerable (arena stall)

- Faction / symptom: Hacan agent (Carth of Golden Sands) / any boost request. Arena seed 1
  rotation 1: p2 (hacan) had "decide" as its only wait reason; the bot's `offer_accept` and
  `offer_decline` were both rejected ("Unknown offer"), so no seat could move.
- Cause: `cooperative.request` records `at`; the server lapses unanswered requests in the HTTP
  middleware (`cooperative.expire`) before each action. `engine.simulate.Table.advance_clock` moved
  the simulated clock past the request's window without running that step, so the state kept an
  offer that `apply_and_settle` then lapsed before the chosen answer - the candidate no longer
  existed.
- Rule source: `RULES.md` 54.15 (a requested cooperative effect is answered within the reaction
  window; an unanswered request lapses), `docs/rules_tirules/F_hacan.md` "Carth of Golden Sands".
- Fix: `simulate.Table.advance_clock` lapses boosts (`cooperative.expire`) and settles the lapse
  (`step_settle.settle_step(..., "boost:expire")`) after moving the clock.
- Test: `tests/engine/test_simulate.py::test_a_clock_jump_lapses_an_expired_boost_request`.

### 7. The generator offered explicit-route / +1 move variants core refuses

- Faction / symptom: any. Arena seed 1 rotation 1 (after the stall above was fixed): the random
  bot's `tactical_move` was refused twice with "Range too short: route 4 > moveValue 2 (R2)".
- Cause: `legal_tactical._bonus_moves` added `movement.route_through` (the shortest legal path, no
  range cap) for every fleet, and the `+1` bonus variants, without the `movement.can_move` check
  `_move_variants` applies. A route/fleet whose shortest path is longer than its move value was
  therefore a candidate the generator offered and core rejected.
- Rule source: `RULES.md` 32.1 R2 (move value limits the route length, gravity rifts add +1 per
  rift on the route) and `docs/rules_tirules/R_movement.md`.
- Fix: `_group_can_move` (the `can_move` loop with the variant's own options) and
  `_bonus_moves` validates every bonus (`boost`/`tempesta`/`imperator`) and the explicit route
  with exactly the options core will use; `_can_move_group` delegates to the same helper.
- Test: `tests/engine/test_legal_choices.py::test_route_move_variant_is_only_offered_when_it_is_in_range`
  (a destroyer 5+ hops from the active system: the route variant is not offered; every remaining
  bonus variant is accepted by core).

### 8. Strategize secondary with only a Scepter of Emelpar token: bare "follow" refused

- Faction / symptom: any player with the Scepter of Emelpar and no strategy-pool token playing
  Strategize on Warfare. Fuzz `mixed` seed 128: STRATEGY_SECONDARY for p2 (Mahact), the only
  candidate `execute=True payload={}` refused with "You need 1 command token in your strategy
  pool", and passing is forbidden (Strategize) - a stall.
- Cause: `legal._secondary_payable` returned True for every ``pass_forbidden`` player, assuming
  core had guaranteed a plain payment; the Scepter route (a reinforcement token) was not among
  the payloads (`legal_strategy.secondary_payloads` only knew ``token_alt`` alternatives), so the
  bare payload was offered.
- Rule source: `C_relics` Scepter of Emelpar ("you may exhaust this relic to spend a command
  token from your reinforcements instead", `command_tokens.strategy_token_sources`) and the
  Strategize action card's "you must resolve it, you cannot pass".
- Fix: `secondary_payloads` adds a ``{"scepter": True}`` variant whenever
  ``command_tokens.strategy_token_sources`` lists the Scepter; `_secondary_payable` no longer
  waves through ``pass_forbidden`` blindly, and the alternative filter keeps ``scepter`` payloads
  next to ``token_alt`` ones.
- Test: `tests/engine/test_legal_choices.py::test_strategize_secondary_pays_with_the_scepter_of_emelpar`
  (every candidate accepted; every "follow" carries the Scepter).

### 9. Fealty Uplink (L1Z1X breakthrough) dead end during an exploration

- Faction / symptom: L1Z1X. Fuzz `combat` seeds 201, 211, 215, 219: an invasion takes an
  uncontrolled planet that is being explored; the mandatory "Fealty Uplink" offer (choice "place
  the infantry before/after exploring") is pending, and both answers are refused with "Finish
  exploring this planet first - 'after you gain control' abilities come after the exploration".
- Cause: `triggers._require_explored_before_control_abilities` refuses every
  `planet.control_gained`/after offer while the planet is being explored, except components listed
  through `triggers.allow_before_exploration`. Fealty Uplink's own choice covers exactly that case
  but was not registered.
- Rule source: `docs/rules_tirules/F_lizix.md` "Fealty Uplink" 1 ("they may choose if they place
  the infantry before or after they explore the planet"); `R_exploration` notes 1.
- Fix: `triggers.allow_before_exploration("breakthroughs:l1z1xbt")` in
  `src/core/hooks/factions/l1z1x.py` (the same mechanism Bastion's Liberate uses).
- Test: `tests/factions/test_l1z1x.py::test_fealty_uplink_odpowiedz_podczas_eksploracji` (both
  answers accepted while the exploration is open: "now" places at once, "after_explore" defers).

### 10. Entropic Field (frontier) dead end with an empty reinforcement pool

- Faction / symptom: any. Fuzz `combat` seed 208: p2 (naaz) resolving an instant frontier card
  ("Entropic Field: gain 1 command token and 2 trade goods"), exploration in progress, no legal
  candidate at all.
- Cause: `exploration_frontier._tokens_options` disabled the only option when the player had fewer
  command tokens in reinforcements than the card grants; with none left the card had no enabled
  option and the bot had no move.
- Rule source: `docs/rules_tirules/R_command_tokens.md` ("If a player would gain a command token
  but has none available in their reinforcements, that player cannot gain that command token") -
  the rest of the card still resolves (the trade goods).
- Fix: `_tokens_options` always offers the resolution, labelled with the number actually gained (0
  included); `_gain_tokens` gains `min(amount, reinforcements)` and no-ops at 0. Applies to the
  three Entropic Field cards and the Keleres ship frontier card (same helper).
- Test: `tests/test_frontier_cards.py::test_entropic_field_without_a_command_token_in_reinforcements`.

### 11. Kan Kip Rel: discarding the drawn cards dead-ends the mandatory give

- Faction / symptom: Ral Nel agent. Fuzz `siege` seed 427: p2 drew 2 cards with Kan Kip Rel, then
  discarded both to the action-card hand limit; the mandatory "give 1 of the drawn cards" offer
  remained with an empty card choice and nobody could answer it.
- Cause: `hand_limit.discard_excess` ran before any pending required decision (the engine allows
  the hand-limit discard at any time), and the mandatory give offer only re-checks the drawn cards
  when its form is built. The generator also offered the discard before the offer.
- Rule source: `assets/data/leaders/...` Kan Kip Rel "Exhaust this card to draw 2 action cards; give
  1 of those cards to another player" (the give is part of the ability, not optional); the hand
  limit is a status-phase rule (`R_action_cards`, `docs/rules/R53.md`), so bookkeeping does not
  overtake a required ability.
- Fix: `hand_limit.discard_excess` refuses while the player has a mandatory pending offer;
  `engine.legal._legal_actions` falls through to the offer branch instead of offering discards;
  `triggers.drop_unanswerable_offers` (called from `step_settle`) lapses a mandatory offer whose
  form has no legal answer any more, as a backstop for other effects that can empty it.
- Tests: `tests/test_hand_limit.py::test_a_required_decision_blocks_the_hand_limit_discard`,
  `tests/factions/test_ralnel.py::test_kan_kip_rel_offer_lapses_when_the_drawn_cards_are_gone`.
  Replay of siege seed 427: 748 steps, 0 failed.
- Follow-up (review): the backstop now moves the REACTION window through the answer path
  (`_advance_window`: the responder with no offers left is skipped, several in a row too, the
  window closes when complete; a later player's offer is dropped without touching the current
  responder), evaluates the form with the same player as `offers.offer_view` (a deal uses its
  OWNER), never drops a toll (`ctx[toll]` - Artemiris/Omniopiares: dropping it would waive the
  cost) and leaves the state byte-identical when nothing is dropped. Flows parked on offers:
  combat resumes through `battle.resume_parked` later in `settle_step` (verified); status, agenda,
  exploration, invasion, strategy primary/secondary and `tactical._check_can_leave` have no parked
  flag - they read the state again on the next action and need no call. Tests:
  `tests/test_triggers.py::test_nieodpowiadalna_decyzja_przesuwa_okno_reaction`,
  `test_nieodpowiadalna_decyzja_zamyka_puste_okno`,
  `test_oferta_pozniejszego_gracza_znika_bez_ruszania_biezacego`,
  `test_clo_nie_znika_z_nieodpowiadalna_decyzja`,
  `test_formularz_umowy_liczy_wlasciciela`,
  `test_settle_step_usuwa_nieodpowiadalna_decyzje_i_przesuwa_okno` (real `settle_step`, two
  responders). The reviewer's repro (`agendas:rearmament`, empty planet choice, window queue
  `["p1"]`) now ends with 0 offers and `pending_window is None`.

### 12. A seat's own mandatory offer was hidden behind its combat hit assignment

- Faction / symptom: any (Courageous to the End). Fuzz `siege` seed 928: p5 (Naalu) was the
  current responder of a COMBAT_ASSIGN_HITS window and also had the mandatory Courageous pick;
  the generator offered only `battle_assign`, which core refused with "Courageous to the End: the
  destroyed ships must be chosen first".
- Cause: `engine.legal._legal_actions` dispatched the pending window before the seat's own offers,
  so the offer that the window's rules require first (`battle._require_ships_picked`) was never a
  candidate.
- Rule source: `assets/data/action_cards/action_cards.json` Courageous to the End ("your opponent
  must choose and destroy 1 of their ships") + `C_action_cards/courageous-to-the-end/1`; mandatory
  decisions resolve before the step they gate (`RULES.md` 54.8).
- Fix: `_legal_actions` answers the seat's own offers before a non-REACTION window (a REACTION
  window still only asks its current responder).
- Test: `tests/engine/test_legal_windows.py::test_a_seats_own_mandatory_offer_precedes_its_hit_assignment`.
  Replay of siege seed 928: 628 steps, 0 failed.

### 13. The offer-first ordering must not overtake a fleet-pool / capacity window

- Faction / symptom: any. Fuzz `mixed` seed 1604 (found right after fix 12): p1 (Cabal) had a
  FLEET_POOL window and a pending offer; the generator offered the offer first, core refused every
  answer with "Some ships exceed the fleet pool - remove the excess first", and the window was
  hidden.
- Cause: fix 12's rule "offers before a non-REACTION window" is too broad: `timing.require_no_limit_window`
  (RULES.md 42.1) refuses ANY offer answer while a FLEET_POOL or CAPACITY window is open, so those
  windows must stay first.
- Rule source: `docs/rules/R42.md` 42.1 (an excess limit is removed before anything else).
- Fix: `engine.legal._legal_actions` keeps the offer-first order except for FLEET_POOL / CAPACITY
  windows.
- Test: `tests/engine/test_legal_choices.py::test_a_limit_window_still_wins_over_a_pending_offer`.
  Replay of mixed seed 1604: 485 steps, 0 failed.

### 14. A turn ended by an effect could not be closed (`turn_end` refused)

- Faction / symptom: any. Fuzz `combat` seed 1720: p3 (Nomad) had `turn_ended_early` set (an
  effect ended the turn); every generated action, including `turn_end`, was refused with "You must
  take an action ... before ending your turn".
- Cause: `turn_flow.end_turn`'s "one action or pass" judge did not know
  `action_budget.mark_turn_ended`; the generator did not offer `turn_end` for such a seat either.
- Rule source: `core/action_budget.mark_turn_ended` and its callers - Nullification Field (Xxcha
  hero), Public Execution (C_agendas), a component invasion (`R_warfare/notes/2`): the effect ends
  the turn, the player still finishes it with "End turn".
- Fix: `end_turn` skips the judge when `state.turn_ended_early` and the caller is the active
  player; `engine.legal._action_phase` offers only `TurnEnd` in that state.
- Tests: `tests/test_turn_flow.py::test_turn_ended_by_an_effect_can_be_closed_without_an_action`,
  `tests/engine/test_legal_choices.py::test_an_ended_turn_offers_only_turn_end`.
  Replay of combat seed 1720: 778 steps, 0 failed.

### 15. Fuzzer VP invariant counts a Firmament plot scorer as a point

- Faction / symptom: The Firmament (Plots Within Plots) + Classified Document Leaks. Fuzz `cards`
  seed 1819: `p2.victory_points 1 != recomputed 2` right after the agenda made a scored secret
  public.
- Cause: `objectives.make_secret_public` records a player whose control token (plot) lies on the
  secret as a public scorer WITHOUT a victory point (the comment in `core/objectives.py` cites
  C_agendas classified-document-leaks 8); `fuzz.recomputed_vp` counted every `objectives.scored`
  entry as 1 VP.
- Rule source: `docs/rules/R62.md` 62.30 (Firmament plots: the token scores another player's
  secret but awards no VP) and `C_agendas/classified-document-leaks/8`.
- Fix: `tests/engine/fuzz.py::recomputed_vp` skips a scorer listed in `objectives.plot_scored`
  for that objective.
- Test: `tests/engine/test_fuzz_probes.py::test_vp_recompute_ignores_a_firmament_plot_on_a_public_secret`.
  Replay of cards seed 1819: 970 steps, 0 failed.

### 16. Neutral bombardment hits could not be assigned (speaker had no move)

- Faction / symptom: any attacker bombarding a neutral-controlled planet. Fuzz `siege` seed 1913:
  the invasion was in BOMBARDMENT with one hit waiting on a neutral planet; the wait list named the
  speaker, but no seat had a candidate - the attacker was not the decider and the speaker got [].
- Cause: `legal_tactical.invasion_step` only offered `InvasionBombardAssign` when
  `bombard_defender == pid`; neutral units have no owner (`neutral.decision_maker` = speaker), and
  the action carried no way to name the neutral hit group (Space Cannon already had `target` from
  T-0028).
- Rule source: `docs/rules_tirules/R_neutral_units.md` notes/10.1 ("neutral units cannot make
  decisions; if a decision must be made for a neutral unit, the speaker makes it", including which
  units take hits outside combat).
- Fix: `InvasionBombardAssign.target` (the hit group; ``None`` = the actor's own), the handler
  passes `target or player_id` as the unit owner with `decider=player_id`, `bot_http._planet_losses`
  sends it as `faction`, `invasion_step` offers the assignment to the neutral's decision maker and
  builds the loss plan from the neutral units.
- Test: `tests/engine/test_parity_invasion.py::test_neutral_bombardment_hits_are_assigned_by_the_speaker`
  (catalog vs HTTP parity, both destroy the neutral infantry).
  Replay of siege seed 1913: 841 steps, 0 failed.

### 17. Generator offered a one-card answer to Manipulate Investments

- Faction / symptom: any. Arena seed 42 (random bot): `action_card_play` refused with "Place the
  trade goods on at least 3 different strategy cards".
- Cause: `legal_tactical.param_variants` adds a "number maximum" variant for every number field;
  for a `sum_group` (Investments places 5 trade goods over strategy cards) raising one field to 5
  leaves the others at their minimum, so all 5 land on one card - the effect's own minimum-cards
  rule then refuses it.
- Rule source: `assets/data/action_cards/action_cards.json` "Manipulate Investments": "Place a
  total of 5 trade goods ... you must place these tokens on at least 3 different cards";
  `C_action_cards/manipulate-investments/1`.
- Fix: `param_variants` does not produce the per-field maximum for a number field that belongs to
  a `sum` group; the evenly filled minimal answer already is a legal distribution (and each choice
  variant re-fills the group through `minimal_params`).
- Test: `tests/engine/test_legal_choices.py::test_a_sum_group_is_never_varied_one_field_at_a_time`
  (every variant places on at least 3 cards).

### 18. Forced ground combat with three players' units refused ("God-Mode")

- Faction / symptom: any. Fuzz `late` seed 4421: a Ghost invasion committed to a planet where
  another player controlled and a third player's ground forces merely shared the planet; the only
  move, `battle_start`, was refused with "More than two players are in this combat - resolve it
  with God-Mode", and the ground-combat step could not proceed.
- Cause: `battle.start_combat` treated every non-controller player with ground forces as a forced
  opponent. Only players coexisting BY CHOICE are exempt (R40 40.1 I7b); the others make
  `others` > 1 and the function raised.
- Rule source: `docs/rules_tirules/R_coexistence.md` notes 14-15 ("commits 1+ ground forces ...
  must start a ground combat against the player that controls that planet"; after winning "may
  start an additional ground combat against another coexisting player") and `docs/rules/R40.md`
  40.1 I7b ("a third player invading the planet fights only the controller").
- Fix: in `battle.start_combat`, for ground combat with more than one remaining opponent, the
  forced combat is against the planet's CONTROLLER; the other coexisting players stay out until
  the attacker declares an additional combat (the existing `invasion.declared` path). The
  God-Mode error remains only when there is no controller among them.
- Test: `tests/test_coexistence.py::test_forced_ground_combat_fights_the_controller_not_every_sharer`.
  Replay of late seed 4421: 1060 steps, 0 failed.

### 19. Sling Relay refused its only answer: a ship taken from the board

- Faction / symptom: Nomad. Fuzz QA seed 87: Sling Relay was played (its input listed the dock
  system because the flagship was producible), then the mandatory grant had no generator candidate
  and the game waited forever at "produce: producing units" with no rejections.
- Cause: `production.producible_ships` correctly counts a unit taken from the board when the
  reinforcement pool is empty (R_component_limitations), but `legal_tactical._production_allowed`
  re-implemented the rule with `reinforcements_left` and rejected every such order; the bot's
  `ProduceItem` also had no way to name the board sources.
- Rule source: `docs/rules_tirules/R_reinforcements.md` notes ("If a player wishes to place a unit,
  but there are none of that type left in their reinforcements, they may remove a unit of that type
  from any system that does not contain one of their command tokens and place that instead") and
  `R_component_limitations.md`; `docs/rules/R43.md` 43.1a.
- Fix: `engine.actions_tactical.ProduceItem.sources`; `legal_tactical._with_board_sources` attaches
  `board_reinforcements.board_sources` to an order whose pool is short (and drops the order when
  there are not enough sources); `_production_allowed` validates the attached sources instead of
  using `reinforcements_left` as a second rule; `_produce` and `api/bot_http.py` pass the sources
  through (the HTTP route already accepted them).
- Test: `tests/engine/test_legal_windows.py::test_a_production_order_takes_a_ship_from_the_board_when_the_pool_is_empty`
  (the generated order names `001|space`, applying it clears the grant and moves the flagship).
  Replay of QA seed 87: 641 steps, 0 failed.

### Step 4 - components that never fired

QA run (`--faction all --games 90 --rounds 5`, seed 1): 417 of 740 tracked components fired
(340 hooks). 323 never fired, of which 179 are faction-owned. Per faction:

```text
arborec: leaders:arborechero, promissory_notes:stymie, technologies:bio, technologies:lw2, units:arborec_flagship, units:arborec_mech
argent: leaders:argenthero, promissory_notes:ambuscade, technologies:ah, technologies:swa2, units:argent_destroyer2, units:argent_flagship, units:argent_mech
bastion: leaders:bastionhero, promissory_notes:raisethestandard, technologies:helios2, technologies:proxima, units:bastion_mech
creuss: abilities:creuss_gate, leaders:ghostcommander, leaders:ghosthero, promissory_notes:iff, technologies:ds, technologies:wg
deepwrought: abilities:researchteam, breakthroughs:deepwroughtbt, leaders:deepwroughtagent, leaders:deepwroughthero, promissory_notes:shareknowledge, units:deepwrought_mech
empyrean: abilities:aetherpassage, abilities:dark_whispers, leaders:empyreancommander, leaders:empyreanhero, promissory_notes:blood_pact, promissory_notes:dark_pact, technologies:as, technologies:vw, units:empyrean_flagship
firmament: promissory_notes:blackops, technologies:parasite-firm, units:firmament_mech
hacan: abilities:arbiters, abilities:guild_ships, breakthroughs:hacanbt, leaders:hacancommander, leaders:hacanhero, promissory_notes:convoys, technologies:pm, technologies:qdn, units:hacan_flagship, units:hacan_mech
jol-nar: leaders:jolnarcommander, leaders:jolnarhero, promissory_notes:ra, technologies:ers
keleres: leaders:keleresheroharka, leaders:keleresherokuuasi, leaders:keleresheroodlynn, promissory_notes:ridera, promissory_notes:riderm, promissory_notes:riderx, technologies:asn
l1z1x: abilities:harrow, leaders:l1z1xhero, promissory_notes:ce, technologies:sdn2, units:l1z1x_dreadnought2
letnev: leaders:letnevcommander, leaders:letnevhero, promissory_notes:war_funding, technologies:l4, units:letnev_flagship
mahact: abilities:imperia, leaders:mahactagent, leaders:mahacthero, promissory_notes:scepter, technologies:cl2, units:mahact_infantry2
mentak: breakthroughs:mentakbt, leaders:mentakcommander, leaders:mentakhero, promissory_notes:pop, technologies:mc, technologies:so, units:mentak_cruiser3
muaat: leaders:muaathero, promissory_notes:fires, technologies:pws2, units:muaat_flagship, units:muaat_warsun, units:muaat_warsun2
naalu: leaders:naaluhero, technologies:hcf2, technologies:ng, units:naalu_fighter2
naaz-rokha: breakthroughs:naazbt, leaders:naazcommander, leaders:naazhero, promissory_notes:bmf, technologies:pfa
nekro: breakthroughs:nekrobt, leaders:nekrohero, promissory_notes:antivirus, technologies:vax, technologies:vay, units:nekro_flagship
nomad: abilities:the_company, leaders:nomadhero, promissory_notes:cavalry, technologies:m2, technologies:tcs, units:nomad_flagship2
obsidian: abilities:nocturne, breakthroughs:obsidianbt, leaders:obsidiancommander, promissory_notes:malevolency, technologies:parasite-obs, technologies:planesplitter-obs
ral nel: leaders:ralnelhero, promissory_notes:nanolink, units:ralnel_flagship, units:ralnel_mech
rebellion: leaders:crimsonhero, leaders:redcreussagent, leaders:redcreusscommander, leaders:redcreusshero, technologies:exile2, technologies:subatomic, units:crimson_destroyer2
saar: leaders:saarcommander, leaders:saarhero, promissory_notes:ragh, technologies:ffac2
sardakk: leaders:sardakkcommander, leaders:sardakkhero, promissory_notes:tekklar, technologies:exo2, technologies:vpw, units:sardakk_dreadnought2, units:sardakk_mech
sol: leaders:solhero, promissory_notes:ms, technologies:ac2, technologies:so2
ul: abilities:coalescence, leaders:titanscommander, leaders:titanshero, promissory_notes:terraform, technologies:se2
vuil'raith: abilities:amalgamation, leaders:cabalhero, promissory_notes:crucible, technologies:vtx
winnu: abilities:blood_ties, abilities:reclamation, leaders:winnucommander, leaders:winnuhero, promissory_notes:acq, technologies:htp, technologies:lgf, units:winnu_mech
xxcha: leaders:xxchacommander, leaders:xxchahero-te, promissory_notes:favor, technologies:nf, units:xxcha_flagship, units:xxcha_mech
yin: abilities:indoctrination, leaders:yinhero, promissory_notes:greyfire, technologies:ic, units:yin_flagship, units:yin_mech
yssaril: leaders:yssarilagent, leaders:yssarilcommander, leaders:yssarilhero, promissory_notes:spynet, technologies:mi
```

Every entry above appears in a flow or unit test except two kinds:

- `leaders:redcreussagent/commander/hero` - declared superseded in
  `src/core/hooks/factions/crimson.py` (`rules_hooks.declare_superseded`) and not in the faction's
  playable leader set, so they are never offered; no test is meaningful.
- `units:muaat_warsun2` and `units:sardakk_dreadnought2` - tested through their technology:
  `tests/factions/test_muaat.py::test_prototype_war_sun_dane` (via `pws2`) and
  `tests/factions/test_sardakk.py::test_exotrireme_niszczy_do_2_statkow` (via `exo2`); the literal
  unit ids do not appear in the tests, which is why the mechanical scan flagged them.

No component needed a new test.

### Final-code evidence (after bug 19)

Fresh seeds; all runs on the code at the end of this ticket:

| Run | Command | Result |
| --- | --- | --- |
| mixed | `--scenario mixed --games 30 --seed 6001 --jobs 6 --components --illegal 0.1 --web-data-every 25` | 30 games, 20,071 steps, 0 failed |
| combat | `--scenario combat --games 30 --seed 6101 ...` | 30 games, 21,369 steps, 0 failed |
| cards | `--scenario cards --games 30 --seed 6201 ...` | 30 games, 19,638 steps, 0 failed |
| siege | `--scenario siege --games 30 --seed 6301 ...` | 30 games, 19,291 steps, 0 failed |
| late | `--scenario late --games 30 --seed 6401 ...` | 30 games, 22,750 steps, 0 failed |
| QA | `--faction all --games 90 --rounds 5 --jobs 6 --components --web-data-every 25` | 90 games, 60,401 steps, 0 failed |

Arena (`--bots greedy,random --games 1 --players 6 --max-rounds 6 --jobs 4`), exit 0 for every
line-up, each played over all 6 seat rotations:

- seed 41: arborec, argent, bastion, cabal, crimson, deepwrought
- seed 42: empyrean, firmament, ghost, hacan, jolnar, keleresa
- seed 43: l1z1x, letnev, mahact, mentak, muaat, naalu
- seed 44: naaz, nekro, nomad, ralnel, saar, sardakk
- seed 45: sol, titans, winnu, yin, yssaril, keleresx
- seed 46: xxcha, keleresm, arborec, sol, empyrean, cabal

Backend QA on the same code:

- `uv run pytest -q -n auto --dist worksteal` - 6630 passed, 112 skipped.
- `uv run ruff check src tests` - clean.
- `uv run mypy src tests` - clean (731 files).

## Open questions

None.
















