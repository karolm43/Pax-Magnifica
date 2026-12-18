# Decision-window verification sweep (T-0574), run 2, 2026-12-18

Re-photographs every decision window on the code after the designer batch T-0563..T-0573, the UI scale work
(T-0703, T-0706) and the 2560 look pass (T-0705, T-0704). It verifies the 12 open items of run 1 (O1-O12, ticket
T-0574 "Result") and the 2026-12-13 items that were not reached then. Shot paths are relative to
`fuzz_reports/windows/shots/`. The 2560x1440 shot is the primary one (the user's screen).

## Run facts

- Commit: `e3c6a7f7`. UI scale at the shot widths: 2560x1440 = 1.083x, 1366x768 = 0.85x (T-0706).
- PAX corpus `fuzz_reports/windows/pax/` regenerated on pax-1.1: 96 games, 89 OK, 7 stalled (bot stuck in the
  Leadership `distribute` step for 3 seeds incl. 58 and 87, Warfare primary for seed 37, reaction windows for 3
  seeds incl. 44 and 84); 220 saves. Flows corpus regenerated (`tests/factions`: 2194 passed). The official corpus
  is unchanged since 2026-12-09.
- `npm run e2e:windows`: 604 tests passed in 2.8 h. Catalogue (`shots/catalogue.json`): 582 saves, 582 loaded,
  **0 failed loads**, 2328 screenshots (1280, 1366, 1920, 2560), 3115 windows, 151 keys reached. Never reached:
  `activeCombat=ground.AFB`, `activeCombat=ground.RETREAT`.
- Sheets: `uv run python scripts/window_sheets.py`, 39 sheets, 156 keys. **5 of the 156 keys exist only as
  leftover PNGs from the PAX 1.0 corpus (2026-12-15/16)**; the run did not reach them, and their tiles are the
  "pax keys with no 2560 shot":
  `heldPlay|pendingWindow=CAPACITY|reactionPause=unit.sustain_damage.after`,
  `heldPlay|pendingWindow=REACTION|reactionPause=economy.commodities_replenished.when`,
  `heldPlay|pendingWindow=STRATEGY_SECONDARY|reactionPause=strategy.action.when`,
  `pendingOffers=generic+research`,
  `pendingWindow=COMBAT_RETREAT|reactionPause=economy.commodities_replenished.when`.
  Gallery: 327 keys / 772 saves.
- Eye review: 3 Muse Ember workers (sheets 01-13, 14-26, 27-39) produced 37 finding rows and 5 "fixed" claims. One
  Opus verifier opened every row's full-size shot, its counterpart at the other width where it mattered, and the
  shots behind the red automatic checks. Ember rows: 27 confirmed, 3 partial, 3 based on stale shots (dropped),
  4 false or by design. Fixed claims: 1 accepted (O10), 4 rejected (O5, O11, O12 x2).
- Lore text in the shots is the user's in-progress mix and is not judged. 1280 shots were not eye-reviewed.

### Automatic checks (all four widths, this run's sidecars only)

| check | failed / run | keys | verdict |
|---|---|---|---|
| `banner-top-slot` | 0 / 919 | 0 | green |
| `window-present` | 76 / 2328 | 7 | real: O6 (6 offer/reaction keys) + O7 (`transactionTables`) |
| `expected-surface` | 8 / 2168 | 1 | real: O7, no trading table |
| per-window `centred` | 668 / 1312 | 54 | new check; mostly noise: fullscreen overlays (battle, Game setup hero, Technology) sit above centre by design. The real (f) cases are listed below |
| per-window `visible-title` | 160 / 3115 | 14 | noise: strategy primary windows show the card name in the header row, not as a heading |
| per-window `no-clipped-button` | 39 / 3115 | 12 | real: secondary window Follow / Don't follow at every width (O4); Production "Spend more trade goods" cut at 2560 (O3); Space Cannon Defense Fire / Don't fire at 2560 (S2). Noise: hand-dock planet cards and Technology unit-upgrade row (scrollers with a cue) |
| per-window `not-covered` | 15 / 3115 | 5 | not eye-verified: Production window primary action covered at 1366 (4 keys), `agendaPhase=RESOLVED` |
| per-window `enabled-action` | 28 / 3115 | 2 | noise: "the phase ends by itself" (`status=COMPLETE`, `strategy.cards_returned.when`) |
| per-window `no-clipped-text` | 7 / 3115 | 2 | noise: TIEBREAK initiative tags (2-line clamp); status stepper "Return cards" 3 px over at 1920 |
| per-window `in-viewport` | 3 / 3115 | 2 | 1280 only, not reviewed |

## The 12 run-1 items (O1-O12)

Rule for conflicting claims: an item is fixed only if every shot of it shows it fixed.

| # | status | evidence |
|---|---|---|
| O1 | open, 1366 only | 9 shots (finding O1 below); the same keys at 2560 are clean (`official/heldPlay-reactionPause-combat.won.after-b7e97a0a__official-agenda-seed25__2560.png`) |
| O2 | open, 1366 only | 4 official shots; the pax row was a stale PAX 1.0 shot |
| O3 | open, both widths | 1366 scrollers + 2560 Production units grid and "Spend more trade goods" |
| O4 | open, every width | `no-clipped-button` red at 1366, 1920 and 2560 |
| O5 | open, both widths, widened | fixed for the `ready_planets` step (`official/pendingStrategy-ready_planets-fed64e22__official-mixed-seed2__1366.png`); still present for Diplomacy `choose_system` and now also seen with Warfare and Construction |
| O6 | open, every width | 7 keys red on `window-present` |
| O7 | open, every width | `expected-surface` red |
| O8 | open, both widths | fan overflow confirmed; the phase.start -> phase.end shift was not re-checked on a same-width pair |
| O9 | open, 1366 only | at 2560 the ingress prompt clears the heading (`official/thundersEdge-ingress-1307c20d__official-cards-seed5__2560.png`) |
| O10 | **fixed** | one "More below" cue, no banner overlap: `official/pendingStrategy-research-fe792815__official-mixed-seed2__1366.png`, `pax/reactionPause-technology.research.after-dae173bb__pax-mixed-seed9__1366.png`. Rows cut under a cue are the scroller design, not a defect |
| O11 | open, both widths | the "fixed" shot `official/reactionPause-economy.commodities_replenished.when-560e5b8f__official-mixed-seed2__2560.png` shows the same ragged row |
| O12 | open, narrowed | aligned in `flows/reactionPause-agenda.votes_cast.when-59aa5c1b__…absol…an-9c8265ff-gw2-37__2560.png`, `pax/pendingOffers-generic-hyperlane-a4bb5cdf__pax-cards-seed47__2560.png`, `official/agendaPhase-COMPLETE-fe85a1ad__official-agenda-seed4__1366.png`; still off when a rider tag sits under one tally |

Run-1 items: 1 fixed, 11 open.

## 2026-12-13 items still relevant

| # | status | evidence |
|---|---|---|
| S1 | not reached | its key exists only as a stale PAX 1.0 PNG (`pax/heldPlay-pendingWindow-REACTION-reactionPause-economy.commodities_replenished.wh-632bd3bb__pax-cards-seed5__1366.png`) |
| S2 | **open again**, 2560 | Fire / Don't fire cut with a single defender (finding S2 below) |
| I | not reproduced | no Decisions column over Game setup; the PAX `setup-HOME` shots show only the privacy gate (`pax/setup-HOME-1f618bf6__pax-mixed-seed2__2560.png`), the official setup saves show the "older setup flow" notice |
| K | superseded by N5 | the status window now has a scroll cue; what remains is the player's own content below the fold |

## Rows dropped by the verifier

- Stale PAX 1.0 shots (not from this run): pax Capacity cue and garbled top-bar pills (`…97920642…`), garbled
  top-bar pills and strategy card behind the ACTION PHASE panel (`…632bd3bb…`), Follow / Don't follow under the
  hand dock (`…2f883233…`), banner over the battle header chips (`…75d6a17d…`), pax O12 (`…59884ad3…`).
- By design or false: Technology rows cut under a "More below" cue (O10 row); council agenda card text under a
  cue (`pax/heldPlay-reactionPause-agenda.votes_cast.when-3c69ff4f__pax-mixed-seed37__1366.png`, a scroller with
  a cue); "SPACE COMBAT Round I" off-centre (`pax/reactionPause-combat.end-e63d4d53__pax-mixed-seed16__1366.png`,
  it is centred on the column); the large empty status box at `status=COMPLETE` (the fixed height keeps the window
  from resizing between status steps, as (f) requires); Warfare text "press End action" against the button (the
  button reads "End action now").

## Confirmed open findings (17)

Counting rule: one per root cause, with every confirming shot. Severity: high = a primary action is out of reach
or the decision is not shown; med = content or a control is hidden or covered but reachable; low = cosmetic or (f).

| id | sev | width | finding | component (`frontend/src/`) | shots |
|---|---|---|---|---|---|
| O1 | high | 1366 | Battle centre column too short: the primary step content and buttons sit under the "More below" cue; the sticky assign-hits box covers the step tracker; Victory title and battle summary are cut under the cue | `domains/battle/BattleOverlay.module.css` (`.center`, `.cueDock`), `domains/battle/BattleCenter.tsx` | `official/activeCombat-space.RETREAT-09227fa5__official-mixed-seed2__1366.png`, `official/heldPlay-pendingWindow-COMBAT_RETREAT-132249cc__official-combat-seed52__1366.png`, `official/heldPlay-reactionPause-combat.won.after-b7e97a0a__official-agenda-seed25__1366.png`, `official/reactionPause-combat.won.after-25709504__official-mixed-seed2__1366.png`, `pax/pendingWindow-COMBAT_RETREAT-reactionPause-combat.round.start-920e80b1__pax-mixed-seed16__1366.png`, `pax/pendingWindow-COMBAT_ASSIGN_HITS-reactionPause-combat.start-e13b7b7f__pax-mixed-seed30__1366.png`, `pax/pendingWindow-REACTION-reactionPause-combat.start-34505a12__pax-mixed-seed16__1366.png`, `pax/reactionPause-combat.start-a5eb3ffe__pax-mixed-seed16__1366.png`, `pax/reactionPause-combat.end-e63d4d53__pax-mixed-seed16__1366.png` |
| O2 | med | 1366 | Capacity / Fleet pool removal modal shows one unit row; the "More below" cue sits on the next row | `domains/map/components/CapacityModal.tsx`, `domains/map/components/FleetPoolModal.tsx` | `official/heldPlay-pendingWindow-FLEET_POOL-4444c86b__official-late-seed56__1366.png`, `official/pendingWindow-CAPACITY-21e55fef__official-agenda-seed4__1366.png`, `official/pendingWindow-FLEET_POOL-productionGrant-f1531804__official-mixed-seed2__1366.png`, `official/pendingWindow-FLEET_POOL-reactionPause-economy.commodities_replenished.when-b25fe276__official-siege-seed41__1366.png` |
| O3 | med | both | Action-panel scrollers (Production, Movement, Space Cannon) cut mid-row with no cue: Fleet pool box, Producing units, unit list, Fleet pool helper; at 2560 the Production units grid is cut and "Spend more trade goods" is clipped in 11 windows | `domains/production/ProductionOverlay.tsx`; tactical action panel | `official/heldPlay-pendingWindow-SPACE_CANNON-fa4c654d__official-cards-seed19__1366.png`, `official/pendingWindow-REACTION-productionGrant-3f8a63a0__official-late-seed7__1366.png`, `official/tacticalStep-PRODUCTION-65d1a5d7__official-mixed-seed2__1366.png`, `official/pendingWindow-FLEET_POOL-productionGrant-f1531804__official-mixed-seed2__1366.png`, `official/heldPlay-pendingWindow-FLEET_POOL-4444c86b__official-late-seed56__1366.png`, `pax/reactionPause-tactical.ships_moved.after-d20a4ab2__pax-mixed-seed16__1366.png`, `official/productionGrant-8f01e9bc__official-mixed-seed2__2560.png` |
| O4 | high | every | Strategy secondary window with the Player tab open collapses to its header over the top bar; content hidden, Follow / Don't follow cut | `ds/ds.module.css`, `shared/ui/AppModal.tsx` | `flows/pendingWindow-STRATEGY_SECONDARY-board-heavy-tokens-3543bc50__tests-factions-test_flows_board_states.py-test_heavy_token_b-bd45361f-gw3-74__1366.png` (`no-clipped-button` red at 1920 and 2560 too) |
| O5 | med | both | Strategy primary window docks over other panels: Diplomacy `choose_system` over the turn panel header; Warfare over the Space Cannon and Invasion panel titles and over the battle's centre header; Construction over the strategy card table | strategy primary window placement (`shared/ui/AppModal.tsx`) | `official/heldPlay-reactionPause-strategy.action.when-6e4f1118__official-combat-seed3__1366.png`, `official/pendingStrategy-tactical_action-76b05161__official-mixed-seed2__2560.png`, `pax/reactionPause-invasion.start-01949234__pax-mixed-seed2__1366.png`, `pax/pendingWindow-REACTION-reactionPause-combat.end-0ce667bf__pax-mixed-seed23__2560.png`, `official/pendingStrategy-place_structure-beab1254__official-mixed-seed2__1366.png` |
| O6 | high | every | Pending decision for the controlled seat renders no window: top bar says "deciding whether to use an ability" / "making a required choice", nothing on screen | `domains/offers/DecisionColumn.tsx` | `official/pendingOffers-generic-888e1d62__official-mixed-seed2__2560.png`, `official/pendingWindow-REACTION-05e4ad25__official-mixed-seed2__2560.png`, `pax/pendingOffers-research-pendingWindow-REACTION-52ac00cf__pax-mixed-seed2__2560.png` (7 keys red on `window-present`) |
| O7 | med | every | Transaction tables in state, no trading table on screen | trading table surface | `flows/transactionTables-c4e9b1ea__tests-factions-test_flows_action_cards.py-test_black_market_-56d641d9-gw3-10__2560.png` |
| O8 | med | both | Strategy card fan overflows: Technology / Imperial cards run under the Activity & History panel; at 1366 the fan also cuts the turn panel's "What now?" box | `domains/game-shell/components/StrategyCardTable/StrategyCardTable.module.css` | `official/phase-strategy-c0c1bd3a__official-mixed-seed2__1366.png`, `official/heldPlay-reactionPause-phase.end-8031d1ee__official-combat-seed45__1366.png`, `official/reactionPause-phase.end-1f8fa92b__official-combat-seed10__2560.png`, `official/pendingWindow-REACTION-reactionPause-phase.end-2d6d6765__official-combat-seed10__2560.png`, `official/thundersEdge-ingress-1307c20d__official-cards-seed5__2560.png` |
| O9 | low | 1366 | Thunder's Edge ingress prompt covers the STRATEGY PHASE heading of the card table | ingress prompt placement | `official/thundersEdge-ingress-1307c20d__official-cards-seed5__1366.png` |
| O11 | low | both | (f) Trade primary: faction chips and their Negotiate pills differ in height, ragged row | Trade primary (`domains/strategy/`) | `official/pendingStrategy-choose_free_players-f15d5ca4__official-mixed-seed2__2560.png`, `official/pendingWindow-REACTION-reactionPause-economy.commodities_replenished.when-7e71f2fe__official-agenda-seed4__2560.png`, `official/reactionPause-economy.commodities_replenished.when-560e5b8f__official-mixed-seed2__2560.png` |
| O12 | low | both | (f) Council For / Against tallies off baseline when a rider tag sits under one of them (Against label and number about 13 px higher) | Galactic Council tally boxes | `official/agendaPhase-COUNTED-78b9d3a4__official-agenda-seed4__2560.png` |
| S2 | high | 2560 | Invasion Space Cannon Defense: Fire / Don't fire cut by the planet card with a single defender | `domains/invasion/InvasionPlanetCard.tsx` | `flows/activeInvasion-SPACE_CANNON_DEFENSE-4b5ff9f1__tests-factions-test_flows_action_cards.py-test_pax_lucky_sho-608ee9a9-gw3-22__2560.png` |
| N1 | low | both | Council reaction strip runs text together with no separator: "Imperial RiderWaiting for reactions…", "The Xxcha KingdomYou've passed." | inline reaction banner in the Galactic Council (`BottomHandDock/HeldPlayBanner.module.css`) | `official/heldPlay-pendingWindow-REACTION-reactionPause-agenda.revealed.after-574032e9__official-agenda-seed11__2560.png`, `pax/heldPlay-reactionPause-agenda.votes_cast.when-3c69ff4f__pax-mixed-seed37__1366.png` |
| N2 | med | 1366 | Politics `choose_speaker`: the confirm button is below the fold behind the "More below" cue, the window ends at the hand dock | Politics primary window | `official/pendingStrategy-choose_speaker-6e0dbe86__official-mixed-seed2__1366.png` |
| N3 | low | 2560 | Capacity / Fleet pool modal over an open battle sits on the centre column and leaves a sliced "Your move" line visible above it | `domains/map/components/CapacityModal.tsx`, `FleetPoolModal.tsx` | `official/pendingWindow-CAPACITY-reactionPause-combat.won.after-f602d79d__official-combat-seed17__2560.png`, `pax/pendingWindow-FLEET_POOL-reactionPause-combat.end-de0c2d89__pax-mixed-seed30__2560.png` |
| N4 | low | 2560 | Board HUD (round track, Stage I objectives) shows at the bottom of the 2560 screen, cut by the screen edge, under the hand dock and the chat button; absent at 1920. May be the board scrolling into the HUD; the director decides | `domains/game-shell/components/layouts/BoardHud.tsx` | `official/pendingStrategy-choose_free_players-f15d5ca4__official-mixed-seed2__2560.png`, `official/pendingStrategy-tactical_action-76b05161__official-mixed-seed2__2560.png`, `official/productionGrant-8f01e9bc__official-mixed-seed2__2560.png`, `official/reactionPause-phase.end-1f8fa92b__official-combat-seed10__2560.png`, `flows/transactionTables-c4e9b1ea__tests-factions-test_flows_action_cards.py-test_black_market_-56d641d9-gw3-10__2560.png` |
| N5 | med | 1366 | Status window: the controlled seat's own decision is below the fold. REDISTRIBUTE shows two other players' columns and wraps the player's own column out of view; SCORE_OBJECTIVES puts the secret objectives under the sticky "Score nothing" button | `domains/game-shell/components/StatusPhasePanel/StatusPhasePanel.tsx` | `official/status-REDISTRIBUTE-e0c73c61__official-mixed-seed2__1366.png`, `official/status-SCORE_OBJECTIVES-7a446ea0__official-mixed-seed2__1366.png` |

## Not covered

- Selected technology in `TechnologyOverlay`: the sweep has no such shot (no new scenario in this ticket).
- `activeCombat=ground.AFB` and `activeCombat=ground.RETREAT` were never reached.
- The 5 stale-only keys listed under Run facts, including S1.
- Game setup content behind the privacy gate; the official setup saves (2026-12-09) only show the "older setup
  flow" notice.
- 1280 shots (not eye-reviewed); the `not-covered` reds on Production at 1366 and on `agendaPhase=RESOLVED`.
- The O8 phase.start -> phase.end layout shift (no same-width pair compared).
- T-0457 (2+ minimized pills) and T-0458 (trading table inside the Trade primary) are still not reached.

## For the director

- `scripts/window_sheets.py` should skip PNGs whose sidecar predates the run. 5 stale tiles made it onto the
  sheets, and 5 Ember rows were based on them.
- 7 stalled PAX games (Leadership `distribute` x3, Warfare primary, reaction windows x3) are bot defects, not
  window defects; they limit the PAX coverage of those windows.

Open findings: 17
- Severity: high 4 (O1, O4, O6, S2), med 7 (O2, O3, O5, O7, O8, N2, N5), low 6 (O9, O11, O12, N1, N3, N4).
- Width: 12 seen at 2560 (9 at every width, 3 seen only in 2560 shots: S2, N3, N4); 5 are 1366-only (O1, O2, O9, N2, N5).
