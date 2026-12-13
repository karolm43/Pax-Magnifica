# Decision-window verification sweep (T-0459), 2026-12-13

Verifies the window fixes of blocks 74-75 (T-0434..T-0444, T-0456..T-0458) against the 22 open findings of
`docs/audit/2026-12-09/WINDOWS_REVIEW.md`. Shot paths are relative to `fuzz_reports/windows/shots/`.

## Run facts

- Commit: `e51b85c6`. Flows index rebuilt before the run (`tests/factions`: 2166 passed, 2 xfailed).
- `npm run e2e:windows`: 537 saves, 537 loaded, **0 failed loads**, 1074 screenshots (1366 + 1920), 1403 windows,
  duration 1.1 h (17:47-18:53). 276 keys; never reached: `activeCombat=ground.AFB`, `activeCombat=ground.RETREAT`.
- Sheets: `uv run python scripts/window_sheets.py`, 34 sheets, 133 keys.
- Eye review: 3 Muse Ember workers read all 34 sheets (49 finding rows); one Opus worker verified every Ember row,
  the 22 old items, every red-check key and the deferred checks. Ember: 26 confirmed, 8 partial/reclassified,
  15 false.

### Automatic checks (both widths)

| check | failed / run | keys | verdict |
|---|---|---|---|
| `banner-top-slot` | 0 / 269 | 0 | green |
| `window-present` | 25 / 1074 | 5 | simple invasion (by design) + sweep artifact |
| `expected-surface` | 114 / 1016 | 33 | simple invasion + sweep artifact (below) |
| per-window checks | 305 / 1403 | 56 | see breakdown |
| - `visible-title` | 197 | | noise (banners are named `role=status`; "X - primary" header shows card name + badge) |
| - `no-clipped-text` | 84 + 23 glyph | | mostly noise (2-line clamp, collapsed rows, by-design caption); real: unit/faction names (G), hyperlane (E), choose_speaker (G) |
| - token pile "More/Less Tactic/Fleet tokens" cut | 26 | | not verified separately (T-0444 passes at 1920; at 1366 the secondary window covers the sectors) |
| - `enabled-action` | 16 | | noise ("the phase ends by itself") |
| - `not-covered` | 7 | | real (E, transactionTables) |
| - `no-clipped-button` | 6 + SCD | | real: status REDISTRIBUTE (K), invasion SCD (S2), Imperial Arbiter (E) |
| - `in-viewport` | 1 | | real (E, Imperial Arbiter) |

**Sweep artifact.** Flows saves keep `quick_reaction_windows: true` and a pause with `opened_at: 1000000.0`
(the tests' fake clock); the client releases the expired pause every second
(`BottomHandDock/reactionWindowParts.tsx:24-26`) before the screenshot. ~25 flows `reactionPause`/`heldPlay` keys
show no banner for that reason (Ember E21, E32, E34, E35, E39-E45). Official/PAX saves are unaffected. Fix in the
sweep (load with quick windows off or re-stamp `opened_at`), not in the UI.

## The 22 old items

| # | status | evidence |
|---|---|---|
| 1 | still present (H, I) | gone over fullscreen/ds windows (`pax/heldPlay-pendingWindow-CAPACITY-…97920642…`); present over the strategy card table and Game setup |
| 2 | still present (C) | gone with a one-row banner (`official/heldPlay-pendingWindow-STRATEGY_SECONDARY-d921ab35__official-late-seed21__1366.png`); present with a two-row banner (`pax/heldPlay-pendingWindow-STRATEGY_SECONDARY-reactionPause-strategy.action.when-2f883233__pax-agenda-seed67__1366.png`) |
| 3 | still present (D, E) | `official/pendingWindow-REACTION-reactionPause-phase.end-2d6d6765__official-combat-seed10__1366.png` |
| 4 | gone | `official/heldPlay-reactionPause-combat.won.after-b7e97a0a__official-agenda-seed25__1366.png` |
| 5 | gone | same shot; captions one line with ellipsis |
| 6 | gone, superseded by B | `official/activeCombat-space.RETREAT-09227fa5__official-mixed-seed2__1366.png` |
| 9 | gone | `official/pendingWindow-COMBAT_ASSIGN_HITS-productionGrant-cd434e48__official-siege-seed20__1366.png` |
| 10 | gone | `flows/activeInvasion-ESTABLISH-5e68c249__…bastion…gw3-20__1366.png` |
| 11 | still present (G) | `official/activeCombat-ground.ROLL-053ee3ca__official-random-seed8__1366.png`, `official/pendingStrategy-agenda_order-0065e5b0__official-mixed-seed2__1366.png` |
| 12 | gone | dialogs are named; `visible-title` red is noise |
| N1 | not reached | Munitions offer hidden by the T-0441 filter on `flows/pendingWindow-COMBAT_ASSIGN_HITS-reactionPause-combat.roll.after-93c68015…` |
| N2 | gone | `official/pendingWindow-FLEET_POOL-2db9717d__official-mixed-seed2__1366.png` |
| N3 | gone, superseded by B | `flows/pendingWindow-REACTION-reactionPause-unit.ability_used.when-2bd56e43__…l1z1x…gw0-5__1366.png` |
| N4 | gone | `flows/pendingWindow-SPACE_CANNON-reactionPause-unit.ability_used.when-e34f79e1__…argent…gw3-34__1366.png` |
| N5 | gone | `flows/reactionPause-agenda.votes_cast.when-59aa5c1b__…absol…gw2-40__1366.png` |
| N6 | gone, new issue K | `official/status-SCORE_OBJECTIVES-7a446ea0__official-mixed-seed2__1366.png` |
| N7 | still present (E) | `flows/pendingOffers-generic-research-pendingWindow-REACTION-efcf8ef3__…jolnar…gw1-11__1366.png`, `flows/transactionTables-c4e9b1ea__…action_cards…gw3-10__1366.png` |
| N8 | half: N8b gone, N8a still present (S1) | `pax/heldPlay-pendingWindow-REACTION-reactionPause-economy.commodities_replenished.wh-632bd3bb__pax-cards-seed5__1366.png` |
| N9 | gone | `official/pendingWindow-CAPACITY-21e55fef__official-agenda-seed4__1366.png` |
| N10 | gone | `official/heldPlay-pendingWindow-SPACE_CANNON-fa4c654d__official-cards-seed19__1366.png` |
| N11 | still present (C) | Politics primary at y 86 over the nav bar: `official/pendingStrategy-agenda_order-0065e5b0__official-mixed-seed2__1366.png` |
| N12 | gone | `official/reactionPause-economy.commodities_replenished.when-560e5b8f__official-mixed-seed2__1366.png` |

Old items: 14 gone, 7 still present, 1 not reached.

## Deferred visual checks

| ticket | verdict | evidence |
|---|---|---|
| T-0435 | fail (partial) | collapse over overlays passes; fails over Game setup (I), strategy card table (H), Politics over nav bar (C), N7 (E) |
| T-0436 | partial | Close battle footer, captions, assign box pass; scroll cue covers content (B); Munitions + reroll not reached |
| T-0437 | partial | N4, N5, N6 pass; N3 Use button under the cue (B) |
| T-0438 | fail | hand cards break mid-word, unit tag and Politics seat ellipsized (G) |
| T-0440 | pass | `official/pendingWindow-COMBAT_ASSIGN_HITS-productionGrant-cd434e48__official-siege-seed20__1366.png` |
| T-0444 | pass at 1920 | `flows/pendingWindow-STRATEGY_SECONDARY-board-heavy-tokens-3543bc50__…gw3-74__1920.png`; at 1366 the secondary window covers two sectors |
| T-0456 | pass | `official/pendingWindow-FLEET_POOL-2db9717d__official-mixed-seed2__1366.png` |
| T-0457 | not reached | no save has 2+ minimized pills; the sweep never minimizes - manual check |
| T-0458 | not reached | no shot shows the trading table inside the Trade primary; no 1280 px width in the sweep |

## Confirmed open findings (13)

Counting rule: one per root-cause group with a confirmed shot, plus each standalone defect.

| id | finding | component (`frontend/src/`) | keys / shot | fix hint |
|---|---|---|---|---|
| A | Held-play / reaction banner taller than the battle header covers the "Round" title and step tracker | `domains/battle/BattleOverlay.module.css:1432` (`.center`); `BottomHandDock/HeldPlayBanner.module.css:26` | `official/heldPlay-pendingWindow-COMBAT_ASSIGN_HITS-reactionPause-unit.sustain_damage.afte-42b9e06b__official-combat-seed17__1366.png` (+5 keys) | clear `.center` by `--banner-slot-h` |
| B | "More below" cue covers headings, rows and primary buttons (Roll, Announce retreat, Use) | `domains/battle/BattleOverlay.module.css:4565` (`.cueDock`); `domains/battle/BattleCenter.tsx:233`, `:702` | `flows/pendingWindow-COMBAT_RETREAT-reactionPause-combat.start-28cf224b__…pax_notes…gw0-30__1366.png` (+13 keys) | reserve the cue's height or make it a corner chip |
| C | Floating window taller than the free space overflows upward over the nav bar / under a two-row banner | `ds/ds.module.css:118`; `shared/ui/AppModal.tsx:243` | Politics primary (agenda_order), STRATEGY_SECONDARY two-row banner | bind max-height, scroll inside, top-align |
| D | Strategy card table clears the top bar but not the reaction banner | `domains/game-shell/components/StrategyCardTable/StrategyCardTable.module.css:21` | `official/reactionPause-phase.end-1f8fa92b__official-combat-seed10__1366.png` (+2) | inset by `--banner-slot-h` |
| E | Decisions column at its 240 px floor: cards cut under sticky footer, no cue, turn panel overlaps it | `domains/offers/AbilityPrompts.module.css:20` | Sucaban, hyperlane, transactionTables, Imperial Arbiter, `official/heldPlay-pendingWindow-REACTION-f47b8606__official-combat-seed3__1366.png` | do not run under the turn panel; add a scroll cue |
| F | Invasion hint text low contrast over planet art | `domains/invasion/InvasionOverlay.tsx:380` | `official/activeInvasion-BOMBARDMENT-e867ed05__official-combat-seed3__1366.png` | scrim or text shadow |
| G | Names cut: hand/mini cards break mid-word, battle unit tags and Politics seat ellipsized | `BottomHandDock/BottomHandDock.module.css:383`; `domains/battle/BattleOverlay.module.css:886`; `domains/strategy/StrategyPrompt.module.css:392` | agenda_order, ground.ROLL, choose_speaker | hyphenate / step font down / let tags wrap |
| H | Strategy card table has no window marker, Decisions column stays open over the card fan | `StrategyCardTable/StrategyCardTable.tsx:126`; `domains/offers/DecisionColumn.tsx:37` | `flows/pendingWindow-REACTION-reactionPause-phase.start-97c282ba__…arborec…gw3-18__1366.png` | mark the table as a decision zone |
| I | Game setup fullscreen window lacks `data-fullscreen-overlay`, Decisions column covers objectives/chips | `domains/setup/GameSetupOverlay.tsx:228` | `official/pendingWindow-REACTION-setup-OBJECTIVES-c5184710__official-agenda-seed4__1366.png` | add the attribute |
| J | Production unit card: "max +N" badge over long names, notes cut by the Units panel | `domains/production/ProductionOverlay.tsx:327` | `official/pendingWindow-STRATEGY_SECONDARY-productionGrant-66e7bb59__official-mixed-seed2__1366.png` (+2) | reserve badge width; scroll the grid |
| K | Status window fixed height, content cut without a scroll cue (Confirm sliced, secrets hidden) | `StatusPhasePanel/StatusPhasePanel.module.css:18`, `:139` | `official/status-REDISTRIBUTE-e0c73c61__official-mixed-seed2__1366.png`, `official/status-SCORE_OBJECTIVES-7a446ea0__official-mixed-seed2__1366.png` | add `useMoreBelow` cue |
| S1 | Wrong component shown for an offer: frame reads "Riftmeld" while the offer is The Stillness of Stars (`src/core/hooks/factions/cabal.py:364`) | not located | `pax/heldPlay-pendingWindow-REACTION-reactionPause-economy.commodities_replenished.wh-632bd3bb__pax-cards-seed5__1366.png` | find where the frame picks its component |
| S2 | Invasion Space Cannon Defense: 19 defenders push Auto / Fire / Don't fire out of reach | `domains/invasion/InvasionPlanetCard.tsx:719` | `pax/activeInvasion-SPACE_CANNON_DEFENSE-4b5ff9f1__pax-combat-seed17__1366.png` | cap the defender list, keep buttons sticky |

## For the director

- Fix the sweep's flows-save handling (quick windows / `opened_at`) so ~25 red keys become meaningful.
- Not verified: some offer confirm labels may not match the card (Viscount Unlenn "Gain trade goods",
  Subatomic Splicer "Place an inactive breach", 4X41D "Ionian Fuel Refinery") - may be the selected option's label.
- N1, T-0457 and T-0458 need a manual check or a sweep state that reaches them.
