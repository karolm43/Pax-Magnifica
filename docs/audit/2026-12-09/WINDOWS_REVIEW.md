# Decision-window eye review (T-0294), re-run 2026-12-12

Find-and-record only. The director writes the fix tickets from this report.

## Run facts

- Code: `669fee40` (after blocks 72 and T-0417..T-0419; full non-engine suite green, 10698 passed).
- Flows index rebuilt first (`CUSTODIAN_DUMP_WINDOWS`, `pytest -n 4 tests/factions`: 2014 passed);
  `pendingOffers=deal` and `pendingOffers=pools` are both in `fuzz_reports/windows/flows/index.json`.
- Sweep `npm run e2e:windows`: **534 saves, 534 passed, 0 failed loads**, 55.9 min, one worker, CPU alone.
  Gallery: 274 keys, 534 saves.
- Sheets `scripts/window_sheets.py`: 33 sheets, 132 distinct keys, 2138 files under `shots/`.
- Automatic checks in `sheets/index.md`: `no-tiny-font` fails on **0** rows (the 12 px floor holds);
  the accessible-name check fails on 14 rows.
- Old runs kept for comparison (git-ignored): `shots_2026-12-09_0857/`, `sheets_2026-12-09_0857/`,
  `shots_2026-12-09_2159_partial/` (an older partial run, renamed, not deleted).
- Eye review (user decision 2026-12-11): three Muse Ember workers read all 33 sheets (132 tiles); two Opus
  workers checked every Ember finding against the full-size shot and re-read 8 tiles Ember judged clean
  (2 per sheet range).

### Ember hit and miss rate

| measure | value |
|---|---|
| Ember findings | 53 of 132 tiles |
| confirmed by Opus as stated | 38 |
| real but reclassified (other item / description) | 12 |
| false | 3 (15.2 ready_planets, 25.2 secondary without banner, 28.1 legit timed wait) |
| precision (real / reported) | 50 / 53 = 94% |
| clean-tile sample misses | 2 of 8 (08.1 floating held-play banner, 17.2 raw alias "ghostbt") |
| extra problems missed inside flagged tiles | stacked reaction banners (07.4, 08.3); nav bar covered (09.3, 13.1); Trade window covering turn order (28.2) |

Ember is reliable on what it flags and misses about one tile in four that it calls clean.

## Items 1-12 of the morning review

Sheet.tile numbers are this run's (`fuzz_reports/windows/sheets/index.md` maps them to the key and the
full-size screenshot).

| # | item | status | evidence (sheet.tile key) | renders it |
|---|---|---|---|---|
| 1 | Decisions panel covers other windows | **still present** | 05.4 `heldPlay\|pendingWindow=CAPACITY\|reactionPause=unit.sustain_damage.after`; 11.1 `pendingOffers=generic+research`; 21.3 `pendingWindow=REACTION\|productionGrant` (FUNDS column); 23.1, 23.2 `…reactionPause=phase.end/phase.start`; 24.2 `…setup=OBJECTIVES`; 24.3 `…setup=SECRETS` (faction chips); 27.3 `reactionPause=combat.hits_assigned.before`; 30.3 `…tactical.units_committed.after`; 30.4 `…technology.research.after` | `frontend/src/domains/offers/DecisionColumn.tsx:74` |
| 2 | Strategy secondary covers the "X played Y" / reaction banner | **still present** | 08.2 `heldPlay\|pendingWindow=STRATEGY_SECONDARY`; 08.3, 26.1 `…STRATEGY_SECONDARY\|reactionPause=strategy.action.when`; 25.4 `…economy.commodities_replenished.when` | `frontend/src/domains/game-shell/components/SecondaryDecisionModal.tsx:314`; `BottomHandDock/ReactionPauseBanner.tsx:97` |
| 3 | Imperial Arbiter below the viewport; banner on the "Strategy phase" header | **half gone**: Arbiter now fits (ends y≈540, but its third option is cut inside the window); the reaction banner still sits on the header or across the strategy-card fan | 23.1 `pendingWindow=REACTION\|reactionPause=phase.end`; 09.3 `heldPlay\|reactionPause=phase.end`; 28.4 `reactionPause=phase.end` | `BottomHandDock/ReactionBannerShell.tsx:21`, `ReactionPauseBanner.tsx:97` |
| 4 | Battle summary text under "Close battle" | **still present** (same key) | 22.3 `pendingWindow=REACTION\|reactionPause=combat.won.after`; 22.1 `…combat.end` (unit icon over the button); 07.3 `heldPlay\|…combat.won.after` (text scrolls under the sticky, see-through disabled button) | `frontend/src/domains/battle/BattleCenter.tsx:617-653`; sticky CSS `BattleOverlay.module.css:4483-4489` |
| 5 | Background battle captions overlap | **still present** | 09.1 `heldPlay\|reactionPause=combat.won.after`; 07.3 | `frontend/src/domains/battle/BattleFleet.tsx:1007-1009` |
| 6 | Combat-roll table cut at the bottom | **still present**, moved to the centre column; it scrolls (`overflow-y:auto`) but nothing shows there is more | 02.1 `activeCombat=space.RETREAT`; 02.2 `space.ROLL` (AFB row); 06.1, 18.1, 19.1 `…COMBAT_ASSIGN_HITS…`; 10.3 `pendingOffers=generic`; 31.2 `reactionPause=unit.sustain_damage.after` | `BattleCenter.tsx:159-188`; `.center` `BattleOverlay.module.css:1401-1412` |
| 7 | Stillness of Stars offers "Use" with no unit | **gone** (replaced by new finding N8 on the same key) | 07.4 | - |
| 8 | `pendingOffers=research` invisible during combat | **gone**: the Reveal Prototype offer shows in the battle centre | 12.2 `pendingOffers=research` | - |
| 9 | Combat says "X: producing units", no production window | **still present** | 18.2 `pendingWindow=COMBAT_ASSIGN_HITS\|productionGrant`; 19.3 `pendingWindow=COMBAT_RETREAT\|productionGrant` | `frontend/src/domains/battle/BattleStatusLine.tsx:28` (text from `src/core/actor.py:278`); `frontend/src/domains/production/ProductionOverlay.tsx:892` |
| 10 | Invasion ESTABLISH: two gold primary buttons | **still present** | 03.2 `activeInvasion=ESTABLISH`; 29.2 `reactionPause=planet.control_gained.after` | `frontend/src/domains/invasion/InvasionStepPanel.tsx:193`; `TacticalActionWindow/tacticalSteps.ts:167` |
| 11 | Truncated names | **still present** everywhere | hand cards on every map shot (13.3, 23.2, 28.2, 28.4, 29.3, 32.3, 32.4, 08.1); battle header/roll boxes 01.1, 01.2, 02.2; tech tiles 12.3, 16.1, 16.2, 30.4; Politics 13.1 (cards), 14.1 (speaker seats) | `BottomHandDock/HandCard.tsx:362`; `battle/BattleOverlay.tsx:532`, `BattleCenter.tsx:114`; `technology/TechnologyOverlay.tsx:169`; `strategy/cards/Politics.tsx:37`, `:141` |
| 12 | Text under 12 px; strategy-primary dialog has no accessible name | **font: gone** (0 `no-tiny-font` failures); **accessible name: still present** | 28.2 `reactionPause=economy.commodities_replenished.when`; 29.3 `reactionPause=strategy.action.when` | `frontend/src/domains/game-shell/components/StrategyPrimaryStepModal.tsx:100` (AppModal without title) |

Already gone in code, verified: the "click Next phase" copy does not appear in any shot.

## New findings

| id | finding | evidence (sheet.tile key) | renders it |
|---|---|---|---|
| N1 | Munitions Reserves offer plus reroll block push the assign-hits box below the fold: text cut mid-line, Auto / Clear / Confirm losses not visible | 18.3 `pendingWindow=COMBAT_ASSIGN_HITS\|reactionPause=combat.roll.after` | `BattleCenter.tsx:550`, `:572` |
| N2 | Fleet-pool modal stacked over the Construction primary window (header and PRIMARY badge stick out) | 20.2 `pendingWindow=FLEET_POOL` | `frontend/src/domains/map/components/FleetPoolModal.tsx:47`; `StrategyPrimaryStepModal.tsx:100` |
| N3 | Harrow "Extra die" pick list: a third, empty dashed tile cut by the scroll edge | 23.4 `pendingWindow=REACTION\|reactionPause=unit.ability_used.when` | `frontend/src/domains/offers/DecisionTiles.tsx:343` |
| N4 | Space Cannon panel: the row under "Your Space Cannon" is cut to a sliver | 25.1 `pendingWindow=SPACE_CANNON\|reactionPause=unit.ability_used.when` | `frontend/src/domains/game-shell/components/SpaceCannonStepPanel.tsx:474` |
| N5 | Agenda card text ends mid-sentence ("Against: All players except the player who cast") with no scroll cue | 27.1 `reactionPause=agenda.votes_cast.when` | `frontend/src/domains/agenda/AgendaCard.tsx:64` |
| N6 | "Score nothing" button clipped by the status window's bottom edge | 32.4 `status=SCORE_OBJECTIVES` | `frontend/src/domains/game-shell/components/StatusPhasePanel/StatusPhasePanel.tsx:687` |
| N7 | The Decisions column's max-height clips its own card: hint row sliced, Tactic/Fleet pool buttons half hidden | 07.1 `heldPlay\|pendingWindow=REACTION`; 11.3 `pendingOffers=hyperlane` | `frontend/src/domains/offers/OffersModal.tsx:165-195`; `offers/AbilityPrompts.module.css:15-22` |
| N8 | Riftmeld ("Use") offered inside a commodities-replenished window although it triggers on research; two reaction banners stacked with text and a second timer showing through | 07.4 `heldPlay\|pendingWindow=REACTION\|reactionPause=economy.commodities_replenished.when` (pax); stacked banners also 08.3 | `offers/AbilityPrompts.tsx:53`; `src/core/hooks/factions/cabal.py:245`; `BottomHandDock/ReactionBannerShell.tsx:21` |
| N9 | Production list shows the raw alias "ghostbt" with an empty icon instead of "Particle Synthesis" | 17.2 `pendingWindow=CAPACITY` | `ProductionOverlay.tsx:538` (`{p.name}`); data `assets/data/breakthroughs/te_breakthroughs.json:148-149` |
| N10 | Held-play banner ("You play: Maneuvering Jets") floats mid-map, not in the fixed top place (layout rule 2026-12-09) | 08.1 `heldPlay\|pendingWindow=SPACE_CANNON` | `BottomHandDock/HeldPlayBanner.tsx:74`; `ReactionBannerShell.tsx:21` |
| N11 | Strategy Phase panel / Politics window cover the top nav bar (Players, faction icons, Search board) | 09.3 `heldPlay\|reactionPause=phase.end`; 13.1 `pendingStrategy=agenda_order` | `shared/ui/StrategyCardPicker/StrategyCardPicker.tsx:229`; `strategy/cards/Politics.tsx:37` |
| N12 | Wide Trade primary window covers the turn-order names and the "Activate system" button | 28.2 `reactionPause=economy.commodities_replenished.when` | `StrategyPrimaryStepModal.tsx:100` |

Minor, not counted: in control-all mode the battle status reads "Your move - The Argent Flight" during a timed
after-combat window with no offer shown (28.1, `frontend/src/domains/battle/battleStatus.ts:125`).

## Question for the director

- 15.2 `pendingStrategy=ready_planets` (Diplomacy): readable upright planet cards, not a defect, but a planet
  card list in a decision window may break the "planets are picked only on the map" rule
  (`frontend/src/domains/strategy/cards/Diplomacy.tsx:42`).

## Count

Open findings: items 1, 2, 3, 4, 5, 6, 9, 10, 11, 12 (accessible name) = 10, plus N1-N12 = **22**.
