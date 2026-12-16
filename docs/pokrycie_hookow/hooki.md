# Hook coverage: registered hooks

Generated - do not edit. Summary: [`../POKRYCIE_HOOKOW.md`](../POKRYCIE_HOOKOW.md).

## 1. Registered hooks

Total: **1172**. Description = first line of the hook function's docstring.

| Hook point | Kind | Source | Component | What it does |
|---|---|---|---|---|
| `action_cards.canceller` | PERMIT | unit:empyrean_mech | units:empyrean_mech | Public: a Watcher in / next to the card player's units - the hold window opens. |
| `action_cards.canceller` | PERMIT | technology:it | technologies:it | Jawne: gotowa technologia i żeton w strategy pool - okno anulowania się otwiera. |
| `action_cards.canceller` | PERMIT | technology:it | technologies:it | PAX: a ready Instinct Training alone opens the cancel window (no strategy token). |
| `action_cards.forbidden` | FORBID | agenda:censure | agendas:censure | — |
| `action_cards.forbidden` | FORBID | agenda:censure | agendas:censure | — |
| `action_cards.forbidden` | FORBID | effect:leaders:sardakkhero:pax_no_cards | leaders:sardakkhero | — |
| `action_cards.forbidden` | FORBID | effect:leaders:yinhero:pax_no_cards | leaders:yinhero | — |
| `action_cards.forbidden` | FORBID | rule:pax:promissory_notes | promissory_notes:antivirus | — |
| `action_cards.forbidden` | FORBID | rule:technologies:tp:passed_players | technologies:tp | Transparasteel Plating: During your turn of the action phase, players that have passed |
| `action_cards.resolves` | FORBID | rule:action_card_text | action_cards:blackmarketdealing | Black Market Dealings: "This card cannot be canceled." (R_abilities rules-reference/6). |
| `action_cards.sabotage_immune` | PERMIT | leader:bastioncommander | leaders:bastioncommander | Nip and Tuck: Your action cards cannot be canceled by "Sabotage" action cards (other cancels |
| `action_cards.skimmed` | PERMIT | breakthrough:ralnelbt | breakthroughs:ralnelbt | Data Skimmer: During the action phase, if you have not passed, when other players would |
| `adjacency.cut_for_player` | FORBID | rule:breakthroughs:empyreanbt:cut | breakthroughs:empyreanbt | ...other players do not treat those systems as adjacent to each other unless you allow it |
| `adjacency.cut_for_player` | FORBID | effect:leaders:ghostagent:pax_link | leaders:ghostagent | Every player treats the hub as not containing an excluded type: its wormhole edges to |
| `adjacency.cut_for_player` | FORBID | agenda:wormhole_recon | agendas:wormhole_recon | Swapped wormholes that a law shuts down give this player no movement neighbour. |
| `adjacency.extra_for_player` | FORBID | faction:ghost | abilities:quantum_entanglement | Quantum Entanglement: You treat all systems that contain either an alpha or beta wormhole as |
| `agenda.cannot_vote` | PERMIT | faction:nekro | abilities:galactic_threat | Galactic Threat: You cannot vote on agendas (``agenda_phase._open_card``). |
| `agenda.planets_ready_limit` | FORBID | effect:agendas:checks:against | agendas:checks | — |
| `agenda.required_outcome` | FORBID | effect:technologies:gr:vote | — | — |
| `agenda.single_vote` | PERMIT | agenda:rep_govt | agendas:rep_govt | — |
| `agenda.voided` | PERSISTENT | effect:leaders:keleresheroodlynn:prediction | leaders:keleresheroodlynn | Deadly Plot discards the agenda: the Keleres still gains (odlynn 3). |
| `agenda.voided` | PERSISTENT | promissory:ridera | promissory_notes:ridera | — |
| `agenda.voided` | PERSISTENT | promissory:riderm | promissory_notes:riderm | — |
| `agenda.voided` | PERSISTENT | promissory:riderx | promissory_notes:riderx | — |
| `agenda.vote_first` | PERMIT | faction:argent | abilities:zeal | Zeal: You always vote first during the agenda phase (także jako mówca - F_argent). |
| `agenda.vote_modifier` | MODIFY | effect:agendas:miscount:pax | agendas:miscount | Absol: the top voter of the elected law casts 1 additional vote per player. |
| `agenda.vote_modifier` | MODIFY | faction:argent | abilities:zeal | Zeal: When you cast at least 1 vote: cast 1 additional vote for each player in the game |
| `agenda.vote_modifier` | MODIFY | effect:leaders:hacancommander:votes | — | F_hacan: przy 0 zwykłych głosów (wstrzymanie się) dodatkowych głosów nie ma. |
| `agenda.vote_modifier` | MODIFY | effect:leaders:keleresheroodlynn:prediction | leaders:keleresheroodlynn | The additional votes are cast together with the Keleres' normal votes (odlynn 1). |
| `agenda.vote_modifier` | MODIFY | relic:shard | relics:shard | Shard of the Throne (PAX): When you cast votes during the agenda phase, you cast 2 |
| `agenda.vote_unblockable` | PERMIT | relic:absol_syncretone | relics:absol_syncretone | The Syncretone (PAX): "... even if you are prevented from voting." |
| `agenda.vote_unblockable` | PERMIT | leader:xxchacommander | leaders:xxchacommander | Elder Qanoj: Game effects cannot prevent you from voting on an agenda (F_xxcha: Political |
| `agenda.vote_unblockable` | PERMIT | leader:xxchacommander | leaders:xxchacommander | PAX Elder Qanoj: game effects cannot prevent you from voting on an agenda. |
| `agenda.votes_by_planet_count` | PERMIT | agenda:rep_govt | agendas:rep_govt | While the law is For every player votes by the number of planets they exhaust. |
| `agenda.votes_per_planet` | MODIFY | leader:xxchacommander | leaders:xxchacommander | Elder Qanoj: Each planet you exhaust to cast votes provides 1 additional vote (także planeta |
| `agenda.votes_per_planet` | MODIFY | leader:xxchacommander | leaders:xxchacommander | PAX Elder Qanoj: each planet exhausted to cast votes provides 1 additional vote. |
| `board.linked_wormholes` | FORBID | agenda:wormhole_recon | agendas:wormhole_recon | — |
| `board.unit_wormholes` | FORBID | unit:ghost_flagship | units:ghost_flagship | Hil Colish: This ship's system contains a delta wormhole. (Not a token - an entropic scar |
| `bombardment.cancel_hits` | MODIFY | technology:proxima | technologies:proxima | Proxima Targeting VI: Cancel 1 hit produced by BOMBARDMENT rolls made against your ground |
| `bombardment.empty_planets` | PERMIT | technology:x89c4 | technologies:x89c4 | X-89 ΩΩ: wolno bombardować planetę bez sił naziemnych (C_technology). |
| `bombardment.extra_dice` | MODIFY | leader:argentcommander | leaders:argentcommander | — |
| `bombardment.extra_dice` | MODIFY | leader:argentcommander | leaders:argentcommander | — |
| `bombardment.extra_dice` | MODIFY | effect:promissory_notes:ambuscade:die | — | — |
| `bombardment.extra_dice` | MODIFY | technology:ps | technologies:ps | Plasma Scoring: 1 z jednostek używających BOMBARDMENT rzuca 1 dodatkową kością. |
| `bombardment.extra_dice` | MODIFY | technology:ps | technologies:ps | — |
| `bombardment.forbidden_traits` | FORBID | agenda:conventions | agendas:conventions | — |
| `bombardment.forbidden_traits` | FORBID | agenda:conventions | agendas:conventions | While the law is For, BOMBARDMENT cannot target cultural planets. |
| `bombardment.granted_hits_on` | FORBID | effect:action_cards:blitz | — | — |
| `bombardment.ground_units` | FORBID | unit:l1z1x_mech | units:l1z1x_mech | Annihilator: While not participating in ground combat, this unit can use its BOMBARDMENT |
| `bombardment.ignores_planetary_shield` | PERMIT | leader:l1z1xcommander | leaders:l1z1xcommander | 2RAM: At any time: Units that have PLANETARY SHIELD do not prevent you from using |
| `bombardment.ignores_planetary_shield` | PERMIT | leader:l1z1xcommander | leaders:l1z1xcommander | PAX 2RAM: PLANETARY SHIELD does not prevent this player's BOMBARDMENT. |
| `bombardment.prevention_immune` | PERMIT | leader:l1z1xcommander | leaders:l1z1xcommander | PAX 2RAM: game effects (laws, an Entropic Scar, Quietus) cannot prevent BOMBARDMENT. |
| `bombardment.roll_modifier` | MODIFY | effect:action_cards:bunker | — | — |
| `breaches.tokens` | MODIFY | faction:crimson | abilities:incursion | The breach tokens come from the Rebellion's reinforcements (``core/breaches``); systems |
| `breakthrough.fracture_no_roll` | PERMIT | breakthrough:cabalbt | breakthroughs:cabalbt | Al'raith Ix Ianovar: This breakthrough causes The Fracture to enter play without a roll, |
| `capacity.bonus` | MODIFY | leader:muaatcommander | leaders:muaatcommander | PAX Magmus: your war suns gain +1 capacity for each of your war suns and flagships on the |
| `capacity.cargo_exempt` | PERMIT | unit:sardakk_mech | units:sardakk_mech | Clause 1: a mech in the system's space area after a space combat there, while the owner |
| `capture.destroyed` | PERMIT | effect:action_cards:salvage | action_cards:salvage | Salvage PAX: an opponent ship destroyed during this Assign Hits step is captured. |
| `capture.destroyed` | PERMIT | faction:cabal | abilities:devour | Devour: Capture your opponent's non-structure units that are destroyed during combat. |
| `capture.destroyed` | PERMIT | unit:cabal_flagship | units:cabal_flagship | The Terror Between: Capture all other non-structure units that are destroyed in this |
| `capture.destroyed` | PERMIT | unit:cabal_mech | units:cabal_mech | Reanimator: When your infantry on this planet are destroyed, place them on your faction |
| `capture.destroyed` | PERMIT | faction:obsidian | genericcards:seethe | Seethe PAX: once per combat, the defending Obsidian captures a destroyed puppet unit. |
| `coexistence.ocean_cards` | PERMIT | faction:deepwrought | abilities:oceanbound | Oceanbound: When your units begin coexisting on a planet: gain an ocean card and ready it. |
| `combat.ability_hit_immune` | FORBID | unit:naaz_voltron | — | It cannot be assigned hits from unit abilities (trafienia na inne jednostki - 2). |
| `combat.afb_all_ships` | PERMIT | effect:action_cards:waylay | — | — |
| `combat.afb_extra_dice` | MODIFY | leader:argentcommander | leaders:argentcommander | — |
| `combat.afb_extra_dice` | MODIFY | leader:argentcommander | leaders:argentcommander | — |
| `combat.afb_extra_dice` | MODIFY | effect:promissory_notes:ambuscade:die | — | — |
| `combat.afb_extra_dice` | MODIFY | technology:ps | technologies:ps | — |
| `combat.afb_granted` | FORBID | relic:metalivoidarmaments | relics:metalivoidarmaments | — |
| `combat.afb_infantry_kill` | FORBID | technology:swa2 | technologies:swa2 | Strike Wing Alpha II: When this unit uses ANTI-FIGHTER BARRAGE, each result of 9 or 10 also |
| `combat.afb_raid` | PERMIT | faction:argent | abilities:raid_formation | Raid Formation: When 1 or more of your units uses ANTI-FIGHTER BARRAGE: for each hit |
| `combat.bonus_dice` | MODIFY | effect:leaders:letnevagent:die | — | — |
| `combat.bonus_dice` | MODIFY | effect:leaders:letnevagent:pax_die | leaders:letnevagent | — |
| `combat.bonus_dice` | MODIFY | effect:leaders:solagent:die | — | — |
| `combat.bonus_dice` | MODIFY | effect:leaders:solagent:pax_die | leaders:solagent | — |
| `combat.bonus_dice` | MODIFY | effect:pax_asc_round | — | Bonus dice roll twice too: matching the other bonus-dice grants for the group. |
| `combat.champion` | FORBID | effect:leaders:l1z1xcommander:pax_dice | leaders:l1z1xcommander | PAX 2RAM: one of the dreadnoughts rolls 1 additional die and applies +1 to its results. |
| `combat.champion` | FORBID | effect:promissory_notes:cavalry:ship | promissory_notes:cavalry | — |
| `combat.direct_hit_immune` | PERMIT | technology:md | technologies:md | Magen PAX: opponent action cards cannot damage or destroy the owner's war suns. |
| `combat.extra_dice` | MODIFY | unit:naaz_flagship | units:naaz_flagship | Visz El Vir: Your mechs in this system roll 1 additional die during combat (każdy mech, |
| `combat.extra_dice` | MODIFY | effect:pax_asc_round | — | Rolls twice: one extra die per die the unit normally rolls, bonus dice included |
| `combat.extra_dice` | MODIFY | unit:winnu_flagship | units:winnu_flagship | Salai Sai Corian: When this unit makes a combat roll, it rolls a number of dice (hit on a 7) |
| `combat.extra_hits` | MODIFY | technology:vpw | technologies:vpw | Valkyrie Particle Weave: After making combat rolls during a round of ground combat, if your |
| `combat.extra_hits` | MODIFY | technology:vpw | technologies:vpw | Valkyrie Particle Weave: After making combat rolls during a round of ground combat, if your |
| `combat.granted_sustain` | PERMIT | relic:metalivoidshielding | relics:metalivoidshielding | Metali Void Shielding: Each time hits are produced against 1 or more of your non-fighter |
| `combat.hit_multiplier` | MODIFY | technology:x89c4 | technologies:x89c4 | X-89 ΩΩ: podwaja trafienia z bombardowania i z rzutów w walce NAZIEMNEJ. |
| `combat.hit_shields` | FORBID | unit:nomad_mech | units:nomad_mech | Quantum Manipulator: While this unit is in a space area during combat, you may use its |
| `combat.hits_to_non_fighters` | FORBID | unit:l1z1x_flagship | units:l1z1x_flagship | [0.0.1]: During a space combat, hits produced by this ship and by your dreadnoughts in this |
| `combat.hits_to_non_fighters` | FORBID | agenda:prophecy | agendas:prophecy | Hits produced by the owner's fighters must be assigned to non-fighter ships, if able. |
| `combat.natural_extra_hits` | MODIFY | unit:jolnar_flagship | units:jolnar_flagship | J.N.S. Hylarim: When making a combat roll for this ship, each result of 9 or 10, before |
| `combat.planetary_shield_sustain` | PERMIT | technology:gls | technologies:gls | Graviton PAX: your units with PLANETARY SHIELD gain SUSTAIN DAMAGE, and with it they cancel |
| `combat.reroll_plus_one` | PERMIT | relic:thalnos | relics:thalnos | The Crown of Thalnos: During each combat round, this card's owner may reroll any number of |
| `combat.roll_modifier` | MODIFY | effect:action_cards:f_prototype | — | — |
| `combat.roll_modifier` | MODIFY | effect:action_cards:mb1 | — | — |
| `combat.roll_modifier` | MODIFY | effect:action_cards:mb2 | — | — |
| `combat.roll_modifier` | MODIFY | effect:action_cards:mb3 | — | — |
| `combat.roll_modifier` | MODIFY | effect:action_cards:mb4 | — | — |
| `combat.roll_modifier` | MODIFY | unit:bastion_flagship | units:bastion_flagship | The Egeiro: Apply +1 to the result of each of this unit's combat rolls for each non-home |
| `combat.roll_modifier` | MODIFY | faction:jolnar | abilities:fragile | Fragile: Apply -1 to the result of each of your unit's combat rolls (obowiązkowo). |
| `combat.roll_modifier` | MODIFY | unit:jolnar_mech | units:jolnar_mech | Shield Paling: Your infantry on this planet are not affected by your Fragile faction |
| `combat.roll_modifier` | MODIFY | unit:mahact_flagship | units:mahact_flagship | Arvicon Rex: During combat against an opponent whose command token is not in your fleet |
| `combat.roll_modifier` | MODIFY | unit:nekro_mech | units:nekro_mech | Mordred: During combat against an opponent who has an "X" or "Y" token on 1 or more of |
| `combat.roll_modifier` | MODIFY | leader:obsidiancommander | leaders:obsidiancommander | Aroz Hollow: Apply +1 to the result of each of your units' combat rolls in The Fracture. |
| `combat.roll_modifier` | MODIFY | rule:pax:promissory_notes | promissory_notes:tekklar | — |
| `combat.roll_modifier` | MODIFY | effect:pax_amd_retreat | — | -2 to the opponent's combat rolls in the round in which the Antimass player retreated. |
| `combat.roll_modifier` | MODIFY | effect:promissory_notes:tekklar | — | — |
| `combat.roll_modifier` | MODIFY | effect:promissory_notes:tekklar:penalty | — | — |
| `combat.roll_modifier` | MODIFY | agenda:prophecy | agendas:prophecy | — |
| `combat.roll_modifier` | MODIFY | agenda:prophecy | agendas:prophecy | The owner applies +1 to their fighters' combat rolls. |
| `combat.roll_modifier` | MODIFY | effect:relics:absol_luxarchtreatise:combat | — | Luxarch Treatise (PAX): +2 to your ships' combat rolls in the active system. |
| `combat.roll_modifier` | MODIFY | faction:sardakk | abilities:unrelenting | Unrelenting: Apply +1 to the result of each of your unit's combat rolls. |
| `combat.roll_modifier` | MODIFY | unit:sardakk_flagship | units:sardakk_flagship | C'morran N'orr: Apply +1 to the result of each of your other ship's combat rolls in this |
| `combat.roll_modifier` | MODIFY | effect:technologies:sc | — | +1 tylko do rzutów walki - AFB, bombardowanie i Space Cannon mają własne punkty (1). |
| `combat.roll_modifier` | MODIFY | breakthrough:winnubt | breakthroughs:winnubt | Imperator: Apply +1 to the results of each of your unit's combat rolls for each "Support for |
| `combat.roll_modifier` | MODIFY | leader:winnucommander | leaders:winnucommander | Rickar Rickani: Apply +2 to the result of each of your unit's combat rolls in the Mecatol Rex |
| `combat.roll_modifier` | MODIFY | leader:winnucommander | leaders:winnucommander | PAX Rickar Rickani: +2 in the special systems AND +2 for the flagship against the player |
| `combat.roll_vs_player` | MODIFY | faction:obsidian | genericcards:assail | Assail: Apply +1 to the results of each of your combat and unit ability rolls against the |
| `combat.roll_vs_player` | MODIFY | faction:obsidian | genericcards:assail | Assail: Apply +1 to the results of each of your combat and unit ability rolls against the |
| `combat.round_repairs` | MODIFY | technology:da | — | Duranium Armor repairs 1 unit per round of combat - for the stalemate check |
| `combat.single_unit_bonus` | MODIFY | effect:breakthroughs:letnevbt:ship | — | — |
| `combat.single_unit_bonus` | MODIFY | unit:sardakk_mech | units:sardakk_mech | PAX Valkyrie Exoskeleton: if you are the active player, apply +1 to the combat rolls of 1 |
| `combat.space_ground_variant` | FORBID | unit:naaz_mech | units:naaz_mech_space | Z-Grav Eidolon: If this unit is in the space area of the active system, it is also a ship |
| `combat.space_ground_variant` | FORBID | unit:naaz_voltron | breakthroughs:naazbt | Eidolon Maximum: This unit is both a ship and ground force (w przestrzeni - statek). |
| `combat.sustain_cancels` | MODIFY | technology:nes | technologies:nes | Non-Euclidean Shielding: When 1 of your units uses SUSTAIN DAMAGE, cancel 2 hits instead |
| `combat.sustain_denied` | PERMIT | unit:mentak_flagship | units:mentak_flagship | Fourth Moon: Other player's ships in this system cannot use SUSTAIN DAMAGE. |
| `combat.sustain_denied` | PERMIT | unit:mentak_mech | units:mentak_mech | Moll Terminus: Other player's ground forces on this planet cannot use SUSTAIN DAMAGE. |
| `combat.sustain_denied` | PERMIT | unit:mentak_mech | units:mentak_mech | Moll Terminus PAX: other players' ground forces anywhere in this system (every planet, not |
| `command_tokens.strategy_from_reinforcements` | FORBID | relic:emelpar | relics:emelpar | — |
| `command_tokens.strategy_from_reinforcements` | FORBID | relic:emelpar | relics:emelpar | — |
| `control.structures_replaced` | PERMIT | faction:l1z1x | abilities:assimilate | Assimilate: struktury na zdobytej planecie wymienia hook niżej (nie giną od razu). |
| `custodians.free` | PERMIT | faction:winnu | abilities:blood_ties | Blood Ties: You do not have to spend influence to remove the custodians token from Mecatol |
| `dice.adjust_result` | FORBID | relic:heartofixth | relics:heartofixth | — |
| `dice.adjust_result` | FORBID | relic:heartofixth | relics:heartofixth | — |
| `economy.commodity_value` | MODIFY | relic:dynamiscore | relics:dynamiscore | Dynamis Core: While this card is in your play area, your commodity value is +2. |
| `economy.commodity_value` | MODIFY | relic:dynamiscore | relics:dynamiscore | Dynamis Core (PAX): commodity value +2 (the passive text is unchanged). |
| `economy.commodity_value` | MODIFY | rule:space_stations | — | +1 commodity value for each space station the player controls (notes/7, R_commodities 3). |
| `economy.commodity_value_set` | FORBID | agenda:economic_equality | agendas:economic_equality | While the Absol law is in play "For": every player's commodity value is SET to 3. |
| `elimination.has_production` | PERMIT | technology:mr | technologies:mr | F_muaat Magmus Reactor Ω 1: jednostka w supernowej = PRODUCTION, gracz nie odpada. |
| `elimination.has_production` | PERMIT | technology:mr | technologies:mr | F_muaat Magmus Reactor Ω 1: jednostka w supernowej = PRODUCTION, gracz nie odpada. |
| `event:agenda.law_discarded:after` | TRIGGER | agenda:absol_hyperlane | agendas:absol_hyperlane | The law leaves play: the standing permissions go with it. |
| `event:agenda.law_discarded:when` | TRIGGER | agenda:absol_affirmation | agendas:absol_affirmation | The law leaves play: the Mecatol Rex controller gains the Custodians token and 1 VP. |
| `event:agenda.law_discarded:when` | TRIGGER | agenda:censure | agendas:censure | — |
| `event:agenda.law_discarded:when` | TRIGGER | agenda:censure | agendas:censure | — |
| `event:agenda.law_discarded:when` | TRIGGER | agenda:classified | agendas:classified | — |
| `event:agenda.law_discarded:when` | TRIGGER | agenda:classified | agendas:classified | The objective stays in play but can no longer be scored (C_agendas classified 5). |
| `event:agenda.law_discarded:when` | TRIGGER | agenda:defense_act | agendas:defense_act | — |
| `event:agenda.outcome_resolved:after` | TRIGGER | effect:agendas:artifact:losses | agendas:artifact | — |
| `event:agenda.outcome_resolved:after` | TRIGGER | effect:agendas:artifact:losses | agendas:artifact | — |
| `event:agenda.outcome_resolved:after` | TRIGGER | effect:agendas:artifact:research | agendas:artifact | — |
| `event:agenda.outcome_resolved:after` | TRIGGER | effect:agendas:artifact:research | agendas:artifact | — |
| `event:agenda.outcome_resolved:after` | TRIGGER | effect:agendas:miscount:pax | agendas:miscount | The elected law resolved: its top voter's extra votes are used up. |
| `event:agenda.outcome_resolved:after` | TRIGGER | effect:agendas:redistribution:choose | agendas:redistribution | — |
| `event:agenda.outcome_resolved:after` | TRIGGER | effect:agendas:secret:return | agendas:secret | — |
| `event:agenda.outcome_resolved:after` | TRIGGER | effect:agendas:secret:return | agendas:secret | — |
| `event:agenda.outcome_resolved:after` | TRIGGER | effect:agendas:tarrock:return | planets:tarrock | — |
| `event:agenda.outcome_resolved:after` | TRIGGER | effect:agendas:warrant:return | agendas:warrant | — |
| `event:agenda.outcome_resolved:after` | TRIGGER | effect:agendas:warrant:return | agendas:warrant | The owner returns excess secret objectives; each token holder may take them instead. |
| `event:agenda.outcome_resolved:after` | TRIGGER | effect:leaders:keleresheroodlynn:prediction | leaders:keleresheroodlynn | — |
| `event:agenda.outcome_resolved:after` | TRIGGER | faction:nekro | abilities:galactic_threat | If your prediction is correct, gain 1 technology that is owned by a player who voted how |
| `event:agenda.outcome_resolved:after` | TRIGGER | faction:nomad | abilities:future_sight | Future Sight: During the Agenda phase, after an outcome that you voted for or predicted is |
| `event:agenda.outcome_resolved:after` | TRIGGER | agenda:wormhole_research | agendas:wormhole_research | — |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:abolishment | agendas:abolishment | — |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:abolishment | agendas:abolishment | Reveal from the bottom until a law; the top "Against" voter picks its outcome. |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:absol_affirmation | agendas:absol_affirmation | Nothing at resolution: the note hand-over happens at the end of every strategy phase. |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:absol_affirmation | agendas:absol_affirmation | The card stays with the laws and holds the Custodians token; its holder loses 1 VP. |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:absol_hyperlane | agendas:absol_hyperlane | The top "For" voter may research 1 propulsion technology (prerequisites apply). |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:absol_hyperlane | agendas:absol_hyperlane | Every player may allow other players' ships through their ships in those systems. |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:absol_hyperlane | agendas:absol_hyperlane | Exhaust Trade; everyone returns the card's trade goods (or all they have). |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:absol_hyperlane | agendas:absol_hyperlane | The top "Against" voter may place 1 cruiser or destroyer in each such system. |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:absol_limits | agendas:absol_limits | — |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:absol_limits | agendas:absol_limits | The top "Against" draws; Politics is exhausted; voters give notes to "For" voters. |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:absol_pax | agendas:absol_pax | Exhaust Warfare; top For gains the card's strategy tokens; Ceasefires are given. |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:absol_pax | agendas:absol_pax | Exhaust Diplomacy; top Against gains the card's fleet tokens; every player may PRODUCE. |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:absol_sites | agendas:absol_sites | The top "For" voter gains the card's trade goods per legendary / attachment planet. |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:absol_sites | agendas:absol_sites | The top "Against" voter may explore each planet they control in 1 system. |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:absol_spending | agendas:absol_spending | Every player gains 1 trade good per planet they control; the top "For" voter replenishes. |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:absol_spending | agendas:absol_spending | Everyone except the top "Against" voter loses half their trade goods, rounded up. |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:arbiter | agendas:arbiter | Give one note (from most votes to least) to every other player who voted for them. |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:arms_reduction | agendas:arms_reduction | — |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:arms_reduction | agendas:arms_reduction | — |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:arms_reduction | agendas:arms_reduction | Each player destroys all dreadnoughts and half their cruisers; 2 / 1 TG each. |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:arms_reduction | agendas:arms_reduction | The top "For" voter adds 1 command token to their strategy pool from reinforcements. |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:arms_reduction | agendas:arms_reduction | The top "Against" voter researches an optional unit upgrade, then places ships. |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:articles_war | agendas:articles_war | — |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:articles_war | agendas:articles_war | The top "For" voter places the card's control tokens on it. |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:articles_war | agendas:articles_war | Every "For" voter / abstainer swaps each mech for an infantry; the top "Against" places. |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:artifact | agendas:artifact | — |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:artifact | agendas:artifact | The Absol "For" effect is the official one with its threshold read from the card text. |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:artifact | agendas:artifact | Attach the card to Mecatol Rex; its controller gains 1 VP (and loses it with control). |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:censure | agendas:censure | — |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:censure | agendas:censure | The elected player gains the card and 1 VP; a censured speaker hands the token on. |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:checks | agendas:checks | — |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:checks | agendas:checks | The top "For" voter places a control token; the official give-chosen clause stays. |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:checks | agendas:checks | Remove the control tokens from the public objectives; scored secret objectives go back. |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:cladenstine | agendas:cladenstine | — |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:cladenstine | agendas:cladenstine | — |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:cladenstine | agendas:cladenstine | Top "For": 2 tokens and the speaker token; then each player's left neighbour pays 1. |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:cladenstine | agendas:cladenstine | Each player removes 1 token from their fleet pool; the Politics card is exhausted. |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:classified | agendas:classified | — |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:classified | agendas:classified | Make the objective public, then its top voter scores it or draws 2 action cards. |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:committee | agendas:committee | The elected player gives each voter 1 note, most votes first ("if able"). |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:conscription | agendas:conscription | The top "For" voter gains 1 TG per industrial planet; 1 fighter / infantry per cost. |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:conscription | agendas:conscription | Top "Against" gives a note to the other industrial leader; the voters exhaust later. |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:constitution | agendas:constitution | — |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:constitution | agendas:constitution | Discard every law, the top "For" takes the speaker, then vote on a fresh law. |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:constitution | agendas:constitution | Every "Against" / abstaining player gives a note to a player who voted "For". |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:conventions | agendas:conventions | — |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:conventions | agendas:conventions | The top "For" voter gains 1 TG per cultural planet they control. |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:conventions | agendas:conventions | Voters "Against" / abstaining discard their action cards; the top one gives a note. |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:crisis | agendas:crisis | — |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:crisis | agendas:crisis | The official free-secondary window, plus the top voter's alternative primary. |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:defense_act | agendas:defense_act | — |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:defense_act | agendas:defense_act | The top "For" voter may place 1 PDS on a planet they control. |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:defense_act | agendas:defense_act | Each "Against" voter / abstainer gives 1 note from their hand to a "For" voter. |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:defense_act | agendas:defense_act | — |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:disarmament | agendas:disarmament | — |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:disarmament | agendas:disarmament | Remove each ground force; the controller gains 1 TG per infantry, 2 per mech. |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:economic_equality | agendas:economic_equality | — |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:economic_equality | agendas:economic_equality | Each player returns all trade goods, keeps at most the pinned 3 commodities, top "For" |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:economic_equality | agendas:economic_equality | The top "Against" voter doubles their TG; every other player loses 1 per 3 gained. |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:execution | agendas:execution | — |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:execution | agendas:execution | The elected player exhausts every planet and reveals their hand; voters take cards. |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:grant_reallocation | agendas:grant_reallocation | — |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:grant_reallocation | agendas:grant_reallocation | The elected player researches 1 non-faction technology normally, at no resource cost. |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:incentive | agendas:incentive | — |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:incentive | agendas:incentive | Reveal a stage I/II objective; the top voter scores, takes a relic, or draws. |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:minister_antiquities | agendas:minister_antiquities | — |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:miscount | agendas:miscount | — |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:miscount | agendas:miscount | Revote the elected law; its top voter gains 1 vote per player for that revote. |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:mutiny | agendas:mutiny | — |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:mutiny | agendas:mutiny | For: speaker + VP to the "For" voters. Against: VP loss and notes to the speaker. |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:nexus | agendas:nexus | — |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:nexus | agendas:nexus | Place the gamma wormhole, then the top "Against" destroys 1 ship in nexus + adjacent. |
| `event:agenda.outcome_resolved:during` | TRIGGER | rule:pax:promissory_notes | promissory_notes:favor | The prediction is correct: the holder may produce 1 ship in a system with their dock. |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:plowshares | agendas:plowshares | — |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:plowshares | agendas:plowshares | Each player removes half of their infantry per planet (rounding DOWN) and gains 1 TG each. |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:plowshares | agendas:plowshares | The top "Against" voter places 1 infantry on each planet they control. |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:prophecy | agendas:prophecy | The elected player gains the card (the law's value is its owner). |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:rearmament | agendas:rearmament | — |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:rearmament | agendas:rearmament | — |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:rearmament | agendas:rearmament | — |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:rearmament | agendas:rearmament | — |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:rearmament | agendas:rearmament | The top "For" voter places an additional mech on any planet they control. |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:rearmament | agendas:rearmament | The top "Against" voter adds 1 strategy token per 2 planets without ground forces. |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:redistribution | agendas:redistribution | — |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:redistribution | agendas:redistribution | Remove every unit; the controller moves them home, then picks the fewest-VP player. |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:regulations | agendas:regulations | — |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:regulations | agendas:regulations | The top "For" voter places a token, then every pool is trimmed to its new cap. |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:regulations | agendas:regulations | — |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:rep_govt | agendas:rep_govt | — |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:rep_govt | agendas:rep_govt | — |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:rep_govt | agendas:rep_govt | Voters "Against" / abstaining exhaust cultural planets and cannot pick Politics next. |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:revolution | agendas:revolution | — |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:revolution | agendas:revolution | Each "For" voter / abstainer returns 1 of the technologies with the most prerequisites. |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:revolution | agendas:revolution | Against: exhaust the Technology strategy card (once, not per player). |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:revolution | agendas:revolution | Each "Against" voter / abstainer destroys units worth 6+ resources. |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:sanctions | agendas:sanctions | — |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:sanctions | agendas:sanctions | — |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:sanctions | agendas:sanctions | — |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:schematics | agendas:schematics | — |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:schematics | agendas:schematics | Resolve the elected unit upgrade, then its top voter may gain one of that type. |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:secret | agendas:secret | — |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:secret | agendas:secret | The elected player draws 2 secret objectives, then gives 1 note to the other top voter. |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:seed_empire | agendas:seed_empire | — |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:seed_empire | agendas:seed_empire | For: most VP (speaker breaks ties) gains the speaker token and 1 VP, then gives notes. |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:shared_research | agendas:shared_research | — |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:shared_research | agendas:shared_research | The top "For" voter may explore ANY frontier token in an anomaly system holding ships. |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:shared_research | agendas:shared_research | The top "For" voter takes 1 token from each "Against"/abstaining player and places them. |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:standardization | agendas:standardization | — |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:standardization | agendas:standardization | The elected player sets 3/3/2 tokens; the other top voter gives them a note. |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:travel_ban | agendas:travel_ban | — |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:travel_ban | agendas:travel_ban | — |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:travel_ban | agendas:travel_ban | Each "Against" voter gains 1 TG per wormhole in a system holding their units, then |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:unconventional | agendas:unconventional | — |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:unconventional | agendas:unconventional | Each "For" voter draws the card's action cards. |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:unconventional | agendas:unconventional | Each "Against" voter gains the card's command tokens from reinforcements, choosing pools. |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:unconventional | agendas:unconventional | Each "Against" voter / abstainer discards their action cards. |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:unconventional | agendas:unconventional | The top "For" voter exhausts one strategy card (PAX 8.23 returns its trade goods first). |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:warrant | agendas:warrant | — |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:warrant | agendas:warrant | The elected player draws the card's secret objectives; the other top voter places a token. |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:wormhole_recon | agendas:wormhole_recon | — |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:wormhole_recon | agendas:wormhole_recon | The top "For" voter places the card's control token on this law. |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:wormhole_recon | agendas:wormhole_recon | The top "For" voter takes 1 token from each "Against" voter / abstainer and places them. |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:wormhole_research | agendas:wormhole_research | — |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:wormhole_research | agendas:wormhole_research | — |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:wormhole_research | agendas:wormhole_research | Players with ships in wormhole systems research in voting order; the top voter may gain. |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:wormhole_research | agendas:wormhole_research | Each "For" voter destroys non-fighter ships, one per alpha or beta wormhole. |
| `event:agenda.outcome_resolved:during` | TRIGGER | agenda:wormhole_research | agendas:wormhole_research | Each "Against" voter / abstainer returns the card's command token from their sheet. |
| `event:agenda.revealed:after` | TRIGGER | agenda:committee | agendas:committee | — |
| `event:agenda.revealed:after` | TRIGGER | agenda:committee | agendas:committee | Discard the law to elect a player without a vote; the owner counts as the top voter. |
| `event:agenda.revealed:after` | TRIGGER | leader:keleresheroodlynn | leaders:keleresheroodlynn | Odlynn Myrr - Operation Archon: After an agenda is revealed: You may cast up to 6 |
| `event:agenda.revealed:after` | TRIGGER | faction:nekro | abilities:galactic_threat | Galactic Threat: Once per agenda phase, after an agenda is revealed: You may predict aloud |
| `event:agenda.revealed:after` | TRIGGER | planet:tarrock | planets:tarrock | Council Black Site: After an agenda is revealed, you may exhaust this card to predict |
| `event:agenda.revealed:when` | TRIGGER | promissory:ridera | promissory_notes:ridera | A new agenda is revealed (Veto) while the note still lies in play: it returns. |
| `event:agenda.revealed:when` | TRIGGER | promissory:riderm | promissory_notes:riderm | A new agenda is revealed (Veto) while the note still lies in play: it returns. |
| `event:agenda.revealed:when` | TRIGGER | promissory:riderx | promissory_notes:riderx | A new agenda is revealed (Veto) while the note still lies in play: it returns. |
| `event:agenda.votes_cast:after` | TRIGGER | promissory:blood_pact | promissory_notes:blood_pact | Blood Pact: When you and the Empyrean player cast votes for the same outcome, cast 4 |
| `event:agenda.votes_cast:before` | TRIGGER | faction:mahact | — | — |
| `event:cards.action_drawn:after` | TRIGGER | faction:yssaril | abilities:scheming | Scheming: When you draw 1 or more action cards: Draw 1 additional action card. Then, choose |
| `event:cards.action_drawn:after` | TRIGGER | breakthrough:yssarilbt | breakthroughs:yssarilbt | Deepgloom Executable: You can allow other players to use your ... SCHEMING faction |
| `event:cards.action_played:after` | TRIGGER | effect:action_cards:courageous_pick | — | — |
| `event:cards.action_played:after` | TRIGGER | effect:action_cards:dp_give | — | — |
| `event:cards.action_played:after` | TRIGGER | effect:action_cards:tactical_pick | action_cards:tactical | The card's player names the planets; each owner exhausts exactly those (no re-choice). |
| `event:cards.action_played:when` | TRIGGER | effect:leaders:mentakhero:pax_sleeper | leaders:mentakhero | Mentak's Direct Hit: the destroyed ship is replaced at once, before other ships use |
| `event:cards.action_played:when` | TRIGGER | effect:leaders:mentakhero:sleeper | leaders:mentakhero | Mentak zagrywa Direct Hit: statek zniszczony tą kartą zastępuje się OD RAZU, zanim inne |
| `event:combat.retreat:after` | TRIGGER | technology:amd | technologies:amd | Antimass PAX: announcing a retreat gives the opponent -2 to each combat roll this round. |
| `event:combat.retreat:after` | TRIGGER | leader:ralnelcommander | leaders:ralnelcommander | Watchful Ojz: When you declare a retreat Immediately retreat up to 2 of your ships from the |
| `event:combat.roll:after` | TRIGGER | unit:hacan_flagship | units:hacan_flagship | Wrath of Kenara: After you roll a die during a space combat in this system, you may spend 1 |
| `event:combat.round:end` | TRIGGER | technology:da | technologies:da | Duranium Armor: w każdej rundzie walki po przypisaniu strat naprawia 1 uszkodzoną jednostkę. |
| `event:combat.round:end` | TRIGGER | technology:da | technologies:da | Duranium Armor PAX: may repair one unit; pay 1 resource if it used SUSTAIN DAMAGE. |
| `event:combat.round:end` | TRIGGER | technology:exo2 | technologies:exo2 | Exotrireme II: After a round of space combat, you may destroy this unit to destroy up to 2 |
| `event:combat.round:end` | TRIGGER | unit:firmament_flagship | — | — |
| `event:combat.round:end` | TRIGGER | faction:l1z1x | abilities:harrow | Harrow: At the end of each round of ground combat: Your ships in the active system may use |
| `event:combat.round:end` | TRIGGER | effect:leaders:mentakhero:pax_sleeper | leaders:mentakhero | Ships destroyed in the round are replaced after both sides assigned losses (F_mentak). |
| `event:combat.round:end` | TRIGGER | effect:leaders:mentakhero:sleeper | leaders:mentakhero | Po przypisaniu strat obu stron (F_mentak: „before the Mentak player places"). |
| `event:combat.round:end` | TRIGGER | leader:letnevagent | leaders:letnevagent | After that combat round: if any of that player's ships of the chosen type produced at |
| `event:combat.round:end` | TRIGGER | unit:ralnel_mech | units:ralnel_mech | Alarum: At the end of a round of combat on this planet, you may move up to 2 of your ground |
| `event:combat.round:end` | TRIGGER | technology:sar | technologies:sar | Self-Assembly Routines: return 1 captured unit, produce a unit of the same type. |
| `event:combat.round:end` | TRIGGER | faction:yin | abilities:devotion | Devotion: After each space combat round: You may destroy 1 of your cruisers or destroyers in |
| `event:combat.round:start` | TRIGGER | technology:asc | technologies:asc | Assault Cannon PAX: exhaust to make one unit type roll twice this combat round. |
| `event:combat.round:start` | TRIGGER | leader:keleresherokuuasi | leaders:keleresherokuuasi | Kuuasi Aun Jalatai - Overwing Zeta: At the start of a round of space combat in a system |
| `event:combat.round:start` | TRIGGER | effect:leaders:mentakhero:pax_sleeper | leaders:mentakhero | Losses from Ambush (before round 1) - ships before the round's dice. |
| `event:combat.round:start` | TRIGGER | effect:leaders:mentakhero:sleeper | leaders:mentakhero | Straty z Ambush (przed 1. rundą) - statki przed rzutami rundy. |
| `event:combat.round:start` | TRIGGER | faction:letnev | abilities:munitions | Munitions Reserves: At the start of each round of space combat: You may spend 2 trade goods |
| `event:combat.round:start` | TRIGGER | unit:letnev_flagship | — | Arc Secundus: At the start of each space combat round, repair this ship. |
| `event:combat.round:start` | TRIGGER | unit:letnev_mech | units:letnev_mech | Dunlain Reaper — DEPLOY: At the start of a round of ground combat, you may spend 2 |
| `event:combat.round:start` | TRIGGER | leader:letnevagent | leaders:letnevagent | Viscount Unlenn: At the start of a space combat round: You may exhaust this card to choose 1 |
| `event:combat.round:start` | TRIGGER | leader:letnevagent | leaders:letnevagent | Viscount Unlenn PAX: At the start of a space combat round: You may exhaust this card to |
| `event:combat.round:start` | TRIGGER | breakthrough:letnevbt | breakthroughs:letnevbt | Gravleash Maneuvers: Before you roll dice during space combat, apply +X to the results of 1 |
| `event:combat.round:start` | TRIGGER | relic:metalivoidarmaments | relics:metalivoidarmaments | Metali Void Armaments (PAX): At the start of a round of space combat, you may purge this card |
| `event:combat.round:start` | TRIGGER | unit:naaz_voltron | — | Repair it at the start of every combat round. |
| `event:combat.round:start` | TRIGGER | technology:proxima | technologies:proxima | Proxima Targeting VI: At the start of a round of ground combat you may resolve BOMBARDMENT |
| `event:combat.round:start` | TRIGGER | technology:sc | technologies:sc | Supercharge: At the start of a combat round, you may exhaust this card to apply +1 to the |
| `event:combat.round:start` | TRIGGER | leader:solagent | leaders:solagent | Evelyn DeLouis: At the start of a ground combat round: You may exhaust this card to choose 1 |
| `event:combat.round:start` | TRIGGER | leader:solagent | leaders:solagent | Evelyn DeLouis PAX: At the start of a ground combat round: You may exhaust this card to |
| `event:combat.round:start` | TRIGGER | technology:td | technologies:td | Transit Diodes PAX: before the round's dice, move all your ground forces in the combat |
| `event:combat.step:start` | TRIGGER | effect:breakthroughs:letnevbt:ship | — | F_letnev gravleash-maneuvers 8: after The Thundarian the Letnev player may assign the bonus |
| `event:combat.won:after` | TRIGGER | technology:dxa | technologies:dxa | Dacxive Animators: po wygranej walce naziemnej możesz postawić 1 piechotę na tej planecie. |
| `event:combat.won:after` | TRIGGER | technology:dxa | technologies:dxa | Dacxive PAX: after winning a ground combat place 1 infantry on that planet (once per |
| `event:combat.won:after` | TRIGGER | faction:mahact | abilities:edict | Edict: When you win a combat: Place 1 command token from your opponent's reinforcements in |
| `event:combat.won:after` | TRIGGER | leader:mentakcommander | leaders:mentakcommander | S'ula Mentarion: After you win a space combat: You may force your opponent to give you 1 |
| `event:combat.won:after` | TRIGGER | leader:mentakcommander | leaders:mentakcommander | PAX S'ula Mentarion: after you win a space combat, force the opponent to give you 1 |
| `event:combat.won:after` | TRIGGER | breakthrough:obsidianbt | breakthroughs:obsidianbt | The Reaping: Place 1 trade good from the supply onto this card each time you win a combat |
| `event:combat.won:after` | TRIGGER | breakthrough:obsidianbt | breakthroughs:obsidianbt | — |
| `event:combat.won:after` | TRIGGER | breakthrough:sardakkbt | breakthroughs:sardakkbt | N'orr Supremacy: After you win a combat, either gain 1 command token or research a unit |
| `event:combat.won:after` | TRIGGER | technology:so | technologies:so | Salvage Operations: ... if you won the combat, you may also produce 1 ship in that system of |
| `event:combat:end` | TRIGGER | faction:bastion | abilities:phoenixstandard | Phoenix Standard: At the end of combat: You may galvanize 1 of your units that |
| `event:combat:end` | TRIGGER | unit:crimson_destroyer | units:crimson_destroyer | Exile I: At the end of any player's combat in this unit's system or an adjacent system, you |
| `event:combat:end` | TRIGGER | unit:crimson_destroyer2 | technologies:exile2 | Exile II: At the end of any player's combat in this unit's system or up to 2 systems away, |
| `event:combat:end` | TRIGGER | leader:crimsoncommander | leaders:crimsoncommander | Ahk Siever: At the end of a combat between any players: Gain 1 commodity or convert 1 of |
| `event:combat:end` | TRIGGER | unit:naalu_flagship | — | After combat, return those units to the space area (tylko z planety tej walki; reszta - |
| `event:combat:end` | TRIGGER | unit:naaz_mech | units:naaz_mech_space | Z-Grav Eidolon: At the end of a space battle in the active system, flip this card (mechy |
| `event:combat:end` | TRIGGER | effect:promissory_notes:cavalry:ship | — | Return this card to the Nomad player at the end of the combat (also after a retreat). |
| `event:combat:end` | TRIGGER | faction:ralnel | — | Miniaturization ruling 2: structures in a space area stay "until they are blockaded" - |
| `event:combat:end` | TRIGGER | unit:saar_spacedock | units:saar_spacedock | If this unit is blockaded, it is destroyed. |
| `event:combat:end` | TRIGGER | unit:saar_spacedock2 | technologies:ffac2 | If this unit is blockaded, it is destroyed. |
| `event:combat:end` | TRIGGER | unit:saar_spacedock2 | technologies:ffac2 | If this unit is blockaded, it is destroyed. |
| `event:combat:end` | TRIGGER | unit:sardakk_mech | units:sardakk_mech | Marks the system of a space combat: from now to the end of the invasion step the owner's |
| `event:combat:end` | TRIGGER | technology:so | technologies:so | Salvage Operations: After you win or lose a space combat, gain 1 trade good (remis = nic, |
| `event:combat:start` | TRIGGER | technology:asc | technologies:asc | Assault Cannon: na początku walki kosmicznej przeciwnik niszczy 1 swój statek niemyśliwski. |
| `event:combat:start` | TRIGGER | technology:asc | technologies:asc | Assault Cannon: na początku walki kosmicznej przeciwnik niszczy 1 swój statek niemyśliwski. |
| `event:combat:start` | TRIGGER | leader:crimsonhero | leaders:crimsonhero | Homesick Phantom - Fragment Reality: At the start of a space combat, you may purge this |
| `event:combat:start` | TRIGGER | technology:ds | technologies:ds | Dimensional Splicer: At the start of space combat in a system that contains a wormhole and 1 |
| `event:combat:start` | TRIGGER | technology:ds | technologies:ds | Dimensional Splicer PAX: at the start of a space combat in a system with a wormhole and 1+ |
| `event:combat:start` | TRIGGER | technology:ic | technologies:ic | Impulse Core: At the start of a space combat, you may destroy 1 of your cruisers or |
| `event:combat:start` | TRIGGER | leader:l1z1xcommander | leaders:l1z1xcommander | PAX 2RAM: At the start of a space combat, if the number of planets in the active system is |
| `event:combat:start` | TRIGGER | leader:letnevcommander | leaders:letnevcommander | PAX Rear Admiral Farran: At the start of a space combat: Place on this card a number of |
| `event:combat:start` | TRIGGER | technology:md | technologies:md | Magen Defense Grid ΩΩ: na początku walki naziemnej na planecie z Twoją strukturą |
| `event:combat:start` | TRIGGER | technology:md | technologies:md | Magen PAX: at the start of ground combat each PLANETARY SHIELD unit produces 1 hit. |
| `event:combat:start` | TRIGGER | faction:mentak | abilities:ambush | Ambush: At the start of a space combat: You may roll 1 die for each of up to 2 of your |
| `event:combat:start` | TRIGGER | leader:mentakhero | leaders:mentakhero | Ipswitch, Loose Cannon — Sleeper Cell: At the start of a space combat that you are |
| `event:combat:start` | TRIGGER | leader:mentakhero | leaders:mentakhero | PAX Ipswitch: at the start of a space combat, purge this card; your opponent cannot |
| `event:combat:start` | TRIGGER | relic:metalivoidarmaments | — | Metali Void Armaments: During the "Anti-Fighter Barrage" step of space combat, you may |
| `event:combat:start` | TRIGGER | relic:metalivoidarmaments | relics:metalivoidarmaments | Metali Void Armaments (PAX): At the start of a round of space combat, you may purge this card |
| `event:combat:start` | TRIGGER | unit:naaz_mech | units:naaz_mech | Eidolon: If this unit is in the space area of the active system at the start of a space |
| `event:combat:start` | TRIGGER | unit:nekro_flagship | units:nekro_flagship | The Alastor: At the start of a space combat, choose any number of your ground forces in |
| `event:combat:start` | TRIGGER | leader:solcommander | leaders:solcommander | Claire Gibson: At the start of a ground combat on a planet you control: You may place 1 |
| `event:combat:start` | TRIGGER | leader:solcommander | leaders:solcommander | PAX Claire Gibson: When you are the defender you may resolve 1 additional transaction with |
| `event:combat:start` | TRIGGER | relic:thalnos | relics:thalnos | The Crown of Thalnos (PAX): At the start of combat, you may exhaust this card to place a |
| `event:combat:start` | TRIGGER | faction:yin | abilities:indoctrination | Indoctrination: At the start of a ground combat: You may spend 2 influence to replace 1 of |
| `event:component.action:after` | TRIGGER | faction:keleres | unlocks:kelerescommander | Unlock: Spend 1 trade good after you play an action card that has a component action |
| `event:component.action:after` | TRIGGER | leader:kelerescommander | leaders:kelerescommander | Suffi An: After you perform a component action: You may perform an additional action |
| `event:component.action:after` | TRIGGER | agenda:minister_war | agendas:minister_war | — |
| `event:component.decision:after` | TRIGGER | rule:diplomacy_token | — | — |
| `event:component.decision:after` | TRIGGER | rule:entropic_scar | — | Statki w drugiej bliźnie: druga technologia za drugi żeton (R_entropic_scars 5.3). |
| `event:component.decision:after` | TRIGGER | rule:exploration_order | — | The player chooses which waiting frontier token is explored next (one card at a time). |
| `event:component.decision:after` | TRIGGER | effect:research:divert_funding | action_cards:divert_funding | — |
| `event:component.decision:after` | TRIGGER | effect:research:enigmatic_device | explores:ed1 | — |
| `event:component.decision:after` | TRIGGER | effect:research:enigmatic_device_relic | relics:enigmaticdevice | — |
| `event:component.decision:after` | TRIGGER | effect:research:f_researched | action_cards:f_researched | — |
| `event:component.decision:after` | TRIGGER | effect:research:reveal_prototype | action_cards:reveal_prototype | — |
| `event:component.decision:after` | TRIGGER | effect:research:tech_rider | action_cards:tech_rider | — |
| `event:component.exhausted:after` | TRIGGER | leader:empyreanagent | — | — |
| `event:component.exhausted:after` | TRIGGER | relic:mawofworlds | relics:mawofworlds | Maw of Worlds (PAX): When you would exhaust a technology or legendary planet card, you may |
| `event:component.exhausted:after` | TRIGGER | leader:nomadagentmercer | — | The player Mercer helped moves up to 2 ground forces onto planets they control in the |
| `event:component.exhausted:after` | TRIGGER | leader:sardakkagent | — | — |
| `event:component.exhausted:after` | TRIGGER | leader:sardakkagent | leaders:sardakkagent | The active player chooses: 2 infantry on a planet they control, or the alternative. |
| `event:component.exhausted:after` | TRIGGER | technology:tcs | technologies:tcs | Temporal Command Suite: After any player's agent becomes exhausted, you may exhaust this |
| `event:component.gained:when` | TRIGGER | relic:bookoflatvinia | — | Book of Latvinia: When you gain this card, research up to 2 technologies that have no |
| `event:component.gained:when` | TRIGGER | breakthrough:cabalbt | breakthroughs:cabalbt | After this card enters play, move up to 2 ingress tokens into systems that contain gravity |
| `event:component.gained:when` | TRIGGER | rule:firmament:any_player | promissory_notes:blackops | Black Ops: When you receive this card, if you are not the Firmament: The Firmament may |
| `event:component.gained:when` | TRIGGER | breakthrough:firmamentbt | breakthroughs:firmamentbt | The Sowing: When you gain this card and at the start of the status phase, you may place |
| `event:component.gained:when` | TRIGGER | faction:keleres | breakthroughs:keleresbt | When you gain this card, gain the Custodia Vigilia planet card and its legendary planet |
| `event:component.gained:when` | TRIGGER | breakthrough:muaatbt | breakthroughs:muaatbt | Stellar Genesis: When you gain this card, place the Avernus planet token into a non-home |
| `event:component.gained:when` | TRIGGER | unit:naalu_mech_te | units:naalu_mech_te | Iconoclast TE: DEPLOY: When another player gains a relic, place 1 mech on any planet you |
| `event:component.gained:when` | TRIGGER | leader:naalucommander | — | Talia agend powstaje leniwie - przy odblokowaniu M'aban zasiewamy ją, żeby podgląd |
| `event:component.gained:when` | TRIGGER | relic:obsidian | relics:obsidian | The Obsidian: When you gain this card, draw 1 secret objective. |
| `event:component.gained:when` | TRIGGER | relic:obsidian | — | The Obsidian (PAX): when gained, draw 1 secret objective. |
| `event:component.gained:when` | TRIGGER | rule:pax:promissory_notes | promissory_notes:gift | Received during the action phase: the gift applies at once (the only way to get it |
| `event:component.gained:when` | TRIGGER | relic:quantumcore | relics:quantumcore | The Quantumcore: When you gain this card, gain your breakthrough. |
| `event:component.gained:when` | TRIGGER | relic:quantumcore | relics:quantumcore | The Quantumcore (PAX): Gain the following technology immediately: [Cybernetic][Warfare] ... |
| `event:component.gained:when` | TRIGGER | relic:shard | relics:shard | Shard of the Throne: When you gain this card, gain 1 victory point. |
| `event:component.gained:when` | TRIGGER | relic:shard | relics:shard | Shard of the Throne (PAX): When you gain this card, gain 1 victory point (per copy). |
| `event:component.gained:when` | TRIGGER | breakthrough:yinbt | breakthroughs:yinbt | Yin Ascendant: When you gain this card ..., gain the alliance ability of a random, unused |
| `event:component.readied:after` | TRIGGER | leader:nomadagentartuno | leaders:nomadagentartuno | When this card readies, gain the trade goods on this card (not from the supply - 3). |
| `event:component.readied:when` | TRIGGER | effect:agendas:checks:against | agendas:checks | — |
| `event:component.readied:when` | TRIGGER | leader:xxchacommander | leaders:xxchacommander | PAX Elder Qanoj: After a planet is readied during the action phase: You may move 1 of your |
| `event:economy.commodities_gained:after` | TRIGGER | faction:obsidian | genericcards:siphon | Siphon: When the puppeted player gains commodities, you gain an equal number of trade |
| `event:economy.commodities_gained:after` | TRIGGER | faction:obsidian | genericcards:siphon | Siphon: When the puppeted player gains commodities, you gain an equal number of trade |
| `event:economy.commodities_given:after` | TRIGGER | promissory:dark_pact | promissory_notes:dark_pact | Dark Pact: When you give a number of commodities to the Empyrean player equal to your maximum |
| `event:economy.commodities_replenished:after` | TRIGGER | leader:cabalagent | leaders:cabalagent | The Stillness of Stars: After another player replenishes commodities: You may exhaust this |
| `event:economy.commodities_replenished:after` | TRIGGER | agenda:minister_commerce | agendas:minister_commerce | — |
| `event:economy.commodities_replenished:after` | TRIGGER | agenda:minister_commerce | agendas:minister_commerce | — |
| `event:economy.trade_goods_gained:after` | TRIGGER | faction:mentak | abilities:pillage | Pillage: After 1 of your neighbors gains trade goods ... |
| `event:economy.trade_goods_gained:after` | TRIGGER | leader:nomadagentartuno | leaders:nomadagentartuno | Artuno the Betrayer: When you gain trade goods from the supply: You may exhaust this card to |
| `event:faction.ability_used:after` | TRIGGER | agenda:absol_sites | agendas:absol_sites | The player decides each time whether to explore and pay (user decision 2026-12-08). |
| `event:faction.ability_used:after` | TRIGGER | rule:agenda_top_voter | — | — |
| `event:faction.ability_used:after` | TRIGGER | effect:agendas:give_notes | — | — |
| `event:faction.ability_used:after` | TRIGGER | rule:agendas:pax | — | Place every removed unit on the home-system planet picked for it. |
| `event:faction.ability_used:after` | TRIGGER | rule:agendas:pax | — | — |
| `event:faction.ability_used:after` | TRIGGER | rule:agendas:pax | — | — |
| `event:faction.ability_used:after` | TRIGGER | rule:agendas:pax | — | — |
| `event:faction.ability_used:after` | TRIGGER | rule:agendas:pax | — | — |
| `event:faction.ability_used:after` | TRIGGER | rule:agendas:pax | — | — |
| `event:faction.ability_used:after` | TRIGGER | rule:agendas:pax | — | — |
| `event:faction.ability_used:after` | TRIGGER | rule:agendas:pax:batch1 | — | The speaker picks one of the tied players: that player receives the note. |
| `event:faction.ability_used:after` | TRIGGER | rule:agendas:pax:batch1 | — | Research a unit upgrade, then the placement follows; "none" skips only the research. |
| `event:faction.ability_used:after` | TRIGGER | rule:agendas:pax:batch1 | — | — |
| `event:faction.ability_used:after` | TRIGGER | rule:agendas:pax:batch1 | — | — |
| `event:faction.ability_used:after` | TRIGGER | rule:agendas:pax:batch1 | — | — |
| `event:faction.ability_used:after` | TRIGGER | rule:agendas:pax:batch1 | — | The top "Against" voter picks the revealed law's outcome; the law enters play with it. |
| `event:faction.ability_used:after` | TRIGGER | rule:agendas:pax:batch1 | — | — |
| `event:faction.ability_used:after` | TRIGGER | rule:agendas:pax:batch1 | — | — |
| `event:faction.ability_used:after` | TRIGGER | rule:agendas:pax:batch2 | — | Deal players + 1 cards: 2 to the owner, one to each other player (one form, one answer). |
| `event:faction.ability_used:after` | TRIGGER | rule:agendas:pax:batch2 | — | The secondary window closed: the top voter (who did not follow) may buy the primary. |
| `event:faction.ability_used:after` | TRIGGER | rule:agendas:pax:batch2 | — | Spend 1 strategy token and resolve the elected strategy card's primary ability. |
| `event:faction.ability_used:after` | TRIGGER | rule:agendas:pax:batch3 | — | The top "Against" voter places 1 mech in reinforcements on a planet they control. |
| `event:faction.ability_used:after` | TRIGGER | rule:agendas:pax:batch3 | — | Destroys 1 non-fighter ship of the player in one system of the nexus + adjacent systems. |
| `event:faction.ability_used:after` | TRIGGER | rule:agendas:pax:batch3 | — | — |
| `event:faction.ability_used:after` | TRIGGER | rule:agendas:pax:batch3 | — | — |
| `event:faction.ability_used:after` | TRIGGER | rule:agendas:pax:batch3 | — | Explores the chosen frontier tokens one after another (the central exploration queue). |
| `event:faction.ability_used:after` | TRIGGER | rule:agendas:pax:batch3 | — | Places the token taken from ``giver`` in an anomaly system the top "For" voter chose. |
| `event:faction.ability_used:after` | TRIGGER | rule:agendas:pax:batch3 | — | — |
| `event:faction.ability_used:after` | TRIGGER | rule:agendas:pax:batch4 | — | The giver picks the note handed to the Mecatol Rex controller. |
| `event:faction.ability_used:after` | TRIGGER | rule:agendas:pax:batch4 | — | — |
| `event:faction.ability_used:after` | TRIGGER | rule:agendas:pax:batch4 | — | — |
| `event:faction.ability_used:after` | TRIGGER | rule:agendas:pax:batch4 | agendas:absol_hyperlane | A player grants the standing permission to pass through their ships in empty systems. |
| `event:faction.ability_used:after` | TRIGGER | rule:agendas:pax:batch4 | — | The giver picks the receiver of their own Ceasefire; the queue advances. |
| `event:faction.ability_used:after` | TRIGGER | rule:agendas:pax:batch4 | — | — |
| `event:faction.ability_used:after` | TRIGGER | rule:agendas:pax:batch4 | — | — |
| `event:faction.ability_used:after` | TRIGGER | rule:agendas:pax:batch4 | — | The giver picks the note handed to the chosen "For" voter. |
| `event:faction.ability_used:after` | TRIGGER | rule:agendas:pax:batch5 | — | The top "For" voter places one taken command token in a system with a wormhole. |
| `event:faction.ability_used:after` | TRIGGER | rule:agendas:pax:batch5 | — | The next token of the chain (the alternating duplicate keeps the chain advanceable). |
| `event:faction.ability_used:after` | TRIGGER | rule:agendas:pax:batch5 | — | The top "For" voter gains 1 non-faction technology researched this way (no prerequisites). |
| `event:faction.ability_used:after` | TRIGGER | rule:agendas:pax:batch5 | — | One player researches a technology within the card's prerequisite cap, or declines. |
| `event:faction.ability_used:after` | TRIGGER | rule:agendas:pax:batch5 | — | The next player of the research chain (the alternating duplicate). |
| `event:faction.ability_used:after` | TRIGGER | effect:agendas:redistribution:place | agendas:redistribution | — |
| `event:faction.ability_used:after` | TRIGGER | faction:arborec | — | — |
| `event:faction.ability_used:after` | TRIGGER | leader:arborecagent | leaders:arborecagent | Zamieniany statek nie jest niszczony, nowy nie jest produkowany (F_arborec). |
| `event:faction.ability_used:after` | TRIGGER | faction:argent | abilities:raid_formation | Argent wybiera statki do uszkodzenia (wybrany uszkodzony statek - bez skutku, F_argent). |
| `event:faction.ability_used:after` | TRIGGER | leader:argentagent | — | Gracz produkujący przenosi wyprodukowane siły naziemne na swoje planety (0 = zostają). |
| `event:faction.ability_used:after` | TRIGGER | technology:asn | technologies:asn | The deferred ASN offer after PAX Discretionary Spending (``agendas_pax_4`` fires it |
| `event:faction.ability_used:after` | TRIGGER | leader:crimsonagent | — | — |
| `event:faction.ability_used:after` | TRIGGER | leader:crimsonagent | — | — |
| `event:faction.ability_used:after` | TRIGGER | leader:crimsonagent | — | — |
| `event:faction.ability_used:after` | TRIGGER | faction:deepwrought | — | — |
| `event:faction.ability_used:after` | TRIGGER | faction:deepwrought | abilities:researchteam | — |
| `event:faction.ability_used:after` | TRIGGER | rule:deepwrought:any_player | — | — |
| `event:faction.ability_used:after` | TRIGGER | rule:deepwrought:any_player | — | — |
| `event:faction.ability_used:after` | TRIGGER | rule:deepwrought:any_player | leaders:deepwroughtagent | — |
| `event:faction.ability_used:after` | TRIGGER | rule:deepwrought:any_player | — | — |
| `event:faction.ability_used:after` | TRIGGER | rule:deepwrought:any_player | leaders:deepwroughtcommander | — |
| `event:faction.ability_used:after` | TRIGGER | rule:deepwrought:any_player | leaders:deepwroughthero | — |
| `event:faction.ability_used:after` | TRIGGER | rule:deepwrought:any_player | breakthroughs:deepwroughtbt | — |
| `event:faction.ability_used:after` | TRIGGER | rule:deepwrought:any_player | — | — |
| `event:faction.ability_used:after` | TRIGGER | faction:firmament | — | — |
| `event:faction.ability_used:after` | TRIGGER | rule:firmament:any_player | promissory_notes:blackops | — |
| `event:faction.ability_used:after` | TRIGGER | unit:firmament_mech | units:firmament_mech | — |
| `event:faction.ability_used:after` | TRIGGER | unit:firmament_mech | units:firmament_mech | — |
| `event:faction.ability_used:after` | TRIGGER | technology:ic | technologies:ic | The victim of Impulse Core PAX assigns the produced hits to their ships in that system. |
| `event:faction.ability_used:after` | TRIGGER | leader:jolnaragent | leaders:jolnaragent | — |
| `event:faction.ability_used:after` | TRIGGER | rule:kan_kip_rel_give | leaders:ralnelagent | — |
| `event:faction.ability_used:after` | TRIGGER | faction:keleres | — | — |
| `event:faction.ability_used:after` | TRIGGER | unit:keleres_flagship | units:keleres_flagship | — |
| `event:faction.ability_used:after` | TRIGGER | unit:keleres_mech | units:keleres_mech | — |
| `event:faction.ability_used:after` | TRIGGER | leader:l1z1xagent | — | Aktywny gracz wymienia 1 piechotę na mecha (mech zdjęty z planszy - nieuszkodzony, F_lizix |
| `event:faction.ability_used:after` | TRIGGER | leader:l1z1xagent | leaders:l1z1xagent | The bombarding player removes 2 infantry from one area or keeps them. |
| `event:faction.ability_used:after` | TRIGGER | effect:leaders:naazagent:explore | — | Gracz, któremu Garv and Gunn pozwolili, eksploruje 1 swoją planetę z cechą. |
| `event:faction.ability_used:after` | TRIGGER | effect:leaders:sardakkhero:pax | leaders:sardakkhero | The defender assigns the produced hits now (owner's choice, per hit rules). |
| `event:faction.ability_used:after` | TRIGGER | effect:leaders:yinagent:dual | — | Właściciel zniszczonej jednostki-statku-i-siły-naziemnej stawia 2 myśliwce albo 2 piechotę. |
| `event:faction.ability_used:after` | TRIGGER | faction:mahact | — | — |
| `event:faction.ability_used:after` | TRIGGER | faction:mahact | — | Fleet Regulations at the cap: the token was added, now 1 token returns (edict 3). |
| `event:faction.ability_used:after` | TRIGGER | faction:mahact | — | A rule removes N tokens from the Mahact fleet pool holding other players' tokens: the |
| `event:faction.ability_used:after` | TRIGGER | faction:mahact | — | C_agendas armed-forces-standardization 1: the Mahact chooses which fleet tokens leave; |
| `event:faction.ability_used:after` | TRIGGER | faction:mahact | — | — |
| `event:faction.ability_used:after` | TRIGGER | faction:mahact | — | — |
| `event:faction.ability_used:after` | TRIGGER | faction:mahact | — | — |
| `event:faction.ability_used:after` | TRIGGER | faction:mahact | — | — |
| `event:faction.ability_used:after` | TRIGGER | leader:mahactcommander | — | Activity: the own-token activation (both tokens return, the turn ends). |
| `event:faction.ability_used:after` | TRIGGER | leader:mentakagent | leaders:mentakagent | Suffi An: After the Pillage faction ability is used against another player: You may exhaust |
| `event:faction.ability_used:after` | TRIGGER | leader:mentakagent | leaders:mentakagent | PAX Suffi An: after Pillage, exhaust this card; you and that player each draw 1 action |
| `event:faction.ability_used:after` | TRIGGER | leader:mentakcommander | — | Przeciwnik oddaje wybraną notkę z ręki (decyzja obowiązkowa przeciwnika). |
| `event:faction.ability_used:after` | TRIGGER | leader:mentakcommander | leaders:mentakcommander | The opponent chooses the note and the action card they give ("if able" per piece). |
| `event:faction.ability_used:after` | TRIGGER | unit:muaat_mech | units:muaat_mech | Ember Colossus: When you use your Star Forge faction ability in this system or an adjacent |
| `event:faction.ability_used:after` | TRIGGER | unit:muaat_mech | units:muaat_mech | Ember Colossus: When you use your Star Forge faction ability in this system or an adjacent |
| `event:faction.ability_used:after` | TRIGGER | unit:muaat_mech | units:muaat_mech | Ember Colossus: When you use your Star Forge faction ability in this system or an adjacent |
| `event:faction.ability_used:after` | TRIGGER | leader:muaatagent | — | Wybrany gracz otwiera produkcję: grant ``free`` (bez PRODUCTION jednostek - F_muaat umbat |
| `event:faction.ability_used:after` | TRIGGER | faction:naalu | — | — |
| `event:faction.ability_used:after` | TRIGGER | faction:nekro | — | The tokens come from reinforcements (fewer there = fewer tokens - R_command_tokens). |
| `event:faction.ability_used:after` | TRIGGER | faction:nekro | — | — |
| `event:faction.ability_used:after` | TRIGGER | faction:nekro | — | Losing a copied Floating Factory II: "each space dock the Nekro player controls must be |
| `event:faction.ability_used:after` | TRIGGER | leader:nekroagent | — | — |
| `event:faction.ability_used:after` | TRIGGER | faction:obsidian | genericcards:seethe | Seethe: When this card is revealed, destroy all units on a non-home planet controlled by |
| `event:faction.ability_used:after` | TRIGGER | faction:obsidian | genericcards:seethe | — |
| `event:faction.ability_used:after` | TRIGGER | faction:obsidian | genericcards:extract | Extract: When this card is revealed, gain 1 non-faction technology owned by the puppeted |
| `event:faction.ability_used:after` | TRIGGER | faction:obsidian | genericcards:assail | Assail: the puppeted player destroys half (rounded up) of one non-fighter ship type. |
| `event:faction.ability_used:after` | TRIGGER | faction:obsidian | genericcards:assail | The puppeted player's answer: the ships that are destroyed. |
| `event:faction.ability_used:after` | TRIGGER | faction:obsidian | genericcards:enervate | Enervate: perform the puppeted player's readied strategy card; exhaust it; secondaries. |
| `event:faction.ability_used:after` | TRIGGER | faction:obsidian | genericcards:enervate | Enervate: the Obsidian chooses the next puppeted player (F_firmament Enervate 4). |
| `event:faction.ability_used:after` | TRIGGER | faction:obsidian | genericcards:enervate | That borrowed strategic action is over: the next puppeted player performs theirs. |
| `event:faction.ability_used:after` | TRIGGER | faction:obsidian | genericcards:siphon | Siphon: take 1 of the puppeted player's relics. |
| `event:faction.ability_used:after` | TRIGGER | faction:obsidian | genericcards:extract | Extract: the puppet returns 1 technology to its deck, then the Obsidian gains it, if able. |
| `event:faction.ability_used:after` | TRIGGER | faction:obsidian | genericcards:seethe | Seethe PAX: capture every capturable unit on the puppeted player's non-home planet. |
| `event:faction.ability_used:after` | TRIGGER | rule:pax:promissory_notes | promissory_notes:favor | Open a free one-ship production in the chosen system (paid normally). |
| `event:faction.ability_used:after` | TRIGGER | rule:pax:promissory_notes | promissory_notes:spynet | The Yssaril player chooses the two cards that are shown. |
| `event:faction.ability_used:after` | TRIGGER | rule:pax:promissory_notes | promissory_notes:spynet | Take one of the two shown cards; the other is discarded. |
| `event:faction.ability_used:after` | TRIGGER | relic:prophetstears | relics:prophetstears | The Prophet's Tears (PAX): "or use a faction ability instead of researching" (Nekro |
| `event:faction.ability_used:after` | TRIGGER | rule:relics:lost:secret_trim | relics:obsidian | The Obsidian (PAX ruling): over the limit, discard 1 unscored secret objective. |
| `event:faction.ability_used:after` | TRIGGER | rule:relics:lost:secret_trim | relics:obsidian | The Obsidian (PAX ruling): over the limit, discard 1 unscored secret objective. |
| `event:faction.ability_used:after` | TRIGGER | breakthrough:saarbt | — | Saar przypisuje trafienia; jednostki z Sustain Damage - decyzja ich właściciela (3). |
| `event:faction.ability_used:after` | TRIGGER | breakthrough:saarbt | — | Właściciel trafionej jednostki decyduje o Sustain Damage (F_saar deorbit 3). |
| `event:faction.ability_used:after` | TRIGGER | unit:sol_mech | units:sol_mech | ZS Thunderbolt M2 — DEPLOY: After you use your Orbital Drop faction ability, you may spend |
| `event:faction.ability_used:after` | TRIGGER | breakthrough:titansbt | breakthroughs:titansbt | The planet's controller allows the Ul player's request (``player_id`` = the Ul player: |
| `event:faction.ability_used:after` | TRIGGER | faction:yin | unlocks:yincommander | Unlock: Use one of your faction abilities (Indoctrination albo Devotion - F_yin Ω). |
| `event:faction.ability_used:after` | TRIGGER | faction:yssaril | — | The mandatory discard - nothing else resolves until it is made (scheming 4). |
| `event:faction.ability_used:after` | TRIGGER | faction:yssaril | — | The Yssaril takes the chosen card (they may not show the hand to anyone - mi 2). |
| `event:faction.ability_used:after` | TRIGGER | faction:yssaril | — | — |
| `event:faction.ability_used:after` | TRIGGER | faction:yssaril | — | — |
| `event:faction.ability_used:after` | TRIGGER | faction:yssaril | — | — |
| `event:faction.ability_used:after` | TRIGGER | unit:yssaril_mech | units:yssaril_mech | Blackshade Infiltrator: DEPLOY: After you use your Stall Tactics faction ability, you may |
| `event:faction.ability_used:after` | TRIGGER | breakthrough:yssarilbt | — | The allowed player uses Scheming; when they do, they may make a transaction with the |
| `event:faction.ability_used:after` | TRIGGER | leader:yssarilcommander | — | Looking changes nothing; the decision only shows the cards to the Yssaril. |
| `event:fracture.ingress_placed:after` | TRIGGER | breakthrough:cabalbt | breakthroughs:cabalbt | Oferta zaraz po rozłożeniu ingressów (ruling 2.2) - wykonuje :func:`move_ingress`. |
| `event:game.faction_in_play:after` | TRIGGER | faction:obsidian | abilities:bladesorchestra | The Blade's Orchestra: When this faction comes into play: Flip your home system, |
| `event:game.faction_in_play:after` | TRIGGER | faction:obsidian | genericcards:assail | The Blade's Orchestra revealed Assail: each puppeted player resolves its reveal clause. |
| `event:game.faction_in_play:after` | TRIGGER | faction:obsidian | genericcards:enervate | The reveal resolves once per puppeted player (F_firmament Plot cards 4, Marionettes). |
| `event:game.faction_in_play:after` | TRIGGER | faction:obsidian | genericcards:siphon | — |
| `event:game.faction_in_play:after` | TRIGGER | faction:obsidian | genericcards:extract | The Blade's Orchestra fires Extract only while the OFFICIAL predicate is met. |
| `event:game.faction_in_play:after` | TRIGGER | unit:obsidian_mech | units:obsidian_mech | Viper Hollow: If this unit was coexisting when this card flipped to this side, gain control |
| `event:game.faction_in_play:after` | TRIGGER | unit:obsidian_mech | units:obsidian_mech | Viper Hollow PAX: If this unit was coexisting when this card flipped to this side, gain |
| `event:game.faction_in_play:when` | TRIGGER | faction:firmament | — | Setup: the Firmament takes its plot cards (hidden - plots-within-plots/4). |
| `event:game.setup:during` | TRIGGER | faction:crimson | — | The Rebellion gains its breakthrough as a starting component, which triggers a |
| `event:game.setup:during` | TRIGGER | faction:deepwrought | — | Starting technologies (data: 2, no fixed list): researched one after the other at setup. |
| `event:game.setup:during` | TRIGGER | faction:keleres | abilities:the_tribuni | The Tribunii (RULES.md 16a): after every other player gained their starting technologies, |
| `event:game.setup:during` | TRIGGER | faction:mahact | abilities:hubris | Hubris: During setup, purge your "Alliance" promissory note. |
| `event:game.setup:during` | TRIGGER | faction:nekro | — | User decision 2026-11-28 (RULES.md 62.24): the Nekro begins the game owning both Valefar |
| `event:game.setup:when` | TRIGGER | faction:crimson | abilities:sorrow | The Sorrow: When you create the game board, place The Sorrow (tile 94) where your home |
| `event:invasion:end` | TRIGGER | unit:mentak_mech | units:mentak_mech | Moll Terminus PAX: after an invasion in which you destroy 1 or more structures on this |
| `event:invasion:end` | TRIGGER | technology:sdn2 | technologies:sdn2 | Super Dreadnought II PAX: After an invasion in this system, if the number of planets you |
| `event:objective.revealed:after` | TRIGGER | relic:neuraloop | relics:neuraloop | Neuraloop: When a public objective is revealed, you may purge one of your relics to discard |
| `event:objective.scored:after` | TRIGGER | faction:firmament | abilities:plotsplots | Plots Within Plots: When you score another player's secret objective: Do not gain a |
| `event:objective.scored:after` | TRIGGER | breakthrough:yinbt | breakthroughs:yinbt | Yin Ascendant: ... or score a public objective, gain the alliance ability of a random, |
| `event:phase:end` | TRIGGER | agenda:absol_affirmation | agendas:absol_affirmation | Every other player gives the Mecatol Rex controller 1 promissory note, if able. |
| `event:phase:end` | TRIGGER | effect:agendas:checks:against | agendas:checks | — |
| `event:phase:end` | TRIGGER | effect:agendas:rep_govt:pax | agendas:rep_govt | — |
| `event:phase:end` | TRIGGER | technology:bio | technologies:bio | Bioplasmosis: At the end of the status phase, you may remove any number of infantry from |
| `event:phase:end` | TRIGGER | rule:breach_removal | abilities:incursion | Incursion: At the end of the status phase, any player with ships in a system that contains |
| `event:phase:end` | TRIGGER | relic:emphidia | relics:emphidia | The Crown of Emphidia: At the end of the status phase, if you control the "Tomb of |
| `event:phase:end` | TRIGGER | rule:firmament:any_player | promissory_notes:malevolency | Malevolency: At the end of the status phase, if you are not the Obsidian player, remove 1 |
| `event:phase:end` | TRIGGER | unit:firmament_mech | units:firmament_mech | Viper EX-23 PAX - DEPLOY: At the end of the status phase, you may place this unit into |
| `event:phase:end` | TRIGGER | breakthrough:firmamentbt | breakthroughs:firmamentbt | The Sowing PAX, sentence 1: 1 trade good from the supply per shared scored secret. |
| `event:phase:end` | TRIGGER | breakthrough:firmamentbt | breakthroughs:firmamentbt | The Sowing PAX, sentence 2: you may place up to three of your trade goods on this card. |
| `event:phase:end` | TRIGGER | promissory:gift | promissory_notes:gift | Return this card to the Naalu player at the end of the status phase. |
| `event:phase:end` | TRIGGER | agenda:minister_policy | agendas:minister_policy | — |
| `event:phase:end` | TRIGGER | faction:naalu | abilities:telepathic | Telepathic: At the end of the strategy phase: Place the Naalu "0" token on your strategy |
| `event:phase:end` | TRIGGER | leader:naaluhero | leaders:naaluhero | The Oracle — C-Radium Geometry: At the end of the status phase: You may force each other |
| `event:phase:end` | TRIGGER | rule:pax:promissory_notes | promissory_notes:gift | At the end of the strategy phase: the holder places the Naalu "0" token. |
| `event:phase:end` | TRIGGER | rule:pax:promissory_notes | promissory_notes:gift | Return this card to the Naalu player at the end of the status phase. |
| `event:phase:end` | TRIGGER | rule:pax:promissory_notes | promissory_notes:malevolency | Reveal the card, remove 1 fleet-pool token, keep it in your own hand. |
| `event:phase:end` | TRIGGER | technology:qdn | technologies:qdn | Quantum Datahub Node: At the end of the strategy phase, you may spend 1 token from your |
| `event:phase:end` | TRIGGER | promissory:sever | promissory_notes:sever | Remove the sever token and return this card to the Rebellion player at the end of the |
| `event:phase:end` | TRIGGER | promissory:shareknowledge | promissory_notes:shareknowledge | — |
| `event:phase:end` | TRIGGER | unit:sol_flagship | units:sol_flagship | Genesis: At the end of the status phase, place 1 infantry from your reinforcements in this |
| `event:phase:start` | TRIGGER | agenda:abolishment | agendas:abolishment | — |
| `event:phase:start` | TRIGGER | effect:agendas:arms_reduction:against | agendas:arms_reduction | — |
| `event:phase:start` | TRIGGER | effect:agendas:conscription:pax | agendas:conscription | Start of the next strategy phase: the "Against" / abstaining players exhaust industrial. |
| `event:phase:start` | TRIGGER | effect:agendas:constitution:for | agendas:constitution | — |
| `event:phase:start` | TRIGGER | effect:agendas:rep_govt:against | agendas:rep_govt | — |
| `event:phase:start` | TRIGGER | effect:agendas:rep_govt:pax | agendas:rep_govt | — |
| `event:phase:start` | TRIGGER | effect:agendas:revolution:against | agendas:revolution | — |
| `event:phase:start` | TRIGGER | faction:arborec | abilities:mitosis | Mitosis: At the start of the status phase: Place 1 infantry from your reinforcements on any |
| `event:phase:start` | TRIGGER | technology:cm | — | Chaos Mapping: At the start of your turn during the action phase, you may produce 1 unit |
| `event:phase:start` | TRIGGER | relic:emphidia | relics:emphidia | The Crown of Emphidia (PAX): at the START of the status phase, purge for 1 VP. |
| `event:phase:start` | TRIGGER | rule:entropic_scar | — | Statki w bliźnie: żeton z puli strategii -> technologia frakcyjna (R_entropic_scars 5). |
| `event:phase:start` | TRIGGER | breakthrough:firmamentbt | — | The Sowing: When you gain this card and at the start of the status phase, you may place |
| `event:phase:start` | TRIGGER | technology:hydrothermal | technologies:hydrothermal | Hydrothermal Mining: At the start of the status phase, gain 1 trade good for each ocean |
| `event:phase:start` | TRIGGER | technology:inf2 | technologies:inf2 | Każda piechota z karty Infantry II trafia na wybraną planetę w systemie domowym. |
| `event:phase:start` | TRIGGER | technology:inf2 | technologies:inf2 | Bez kontrolowanej planety w systemie domowym piechota z karty wraca do rezerwy |
| `event:phase:start` | TRIGGER | technology:inf2 | technologies:inf2 | Places every infantry piece on THIS card at the destination the player chose. |
| `event:phase:start` | TRIGGER | faction:keleres | abilities:council_patronage | Council Patronage: At the start of the strategy phase: Replenish your commodities, then |
| `event:phase:start` | TRIGGER | technology:lw2 | technologies:lw2 | Każda piechota z karty Infantry II trafia na wybraną planetę w systemie domowym. |
| `event:phase:start` | TRIGGER | technology:lw2 | technologies:lw2 | Bez kontrolowanej planety w systemie domowym piechota z karty wraca do rezerwy |
| `event:phase:start` | TRIGGER | technology:lw2 | technologies:lw2 | Places every infantry piece on THIS card at the destination the player chose. |
| `event:phase:start` | TRIGGER | relic:mawofworlds | relics:mawofworlds | Maw of Worlds: At the start of the agenda phase, you may purge this card and exhaust all of |
| `event:phase:start` | TRIGGER | relic:mawofworlds | relics:mawofworlds | Maw of Worlds (PAX): At the start of the agenda phase, you may purge this card and exhaust |
| `event:phase:start` | TRIGGER | faction:obsidian | genericcards:seethe | Seethe: At the start of the status phase, destroy 1 of the puppeted player's infantry in |
| `event:phase:start` | TRIGGER | faction:obsidian | genericcards:seethe | Seethe PAX: return captured units; each returns a unit of the same type from your pieces. |
| `event:phase:start` | TRIGGER | breakthrough:obsidianbt | breakthroughs:obsidianbt | The Reaping: At the start of the status phase, gain all trade goods on this card, then gain |
| `event:phase:start` | TRIGGER | breakthrough:obsidianbt | — | The Reaping: At the start of the status phase, gain all trade goods on this card, then gain |
| `event:phase:start` | TRIGGER | technology:parasite-firm | technologies:parasite-firm | Neural Parasite (Firmament): At the start of the status phase, you may place 1 infantry |
| `event:phase:start` | TRIGGER | technology:radical | technologies:radical | Radical Advancement: At the start of the status phase, you may replace one of your non-unit |
| `event:phase:start` | TRIGGER | technology:so2 | technologies:so2 | Każda piechota z karty Infantry II trafia na wybraną planetę w systemie domowym. |
| `event:phase:start` | TRIGGER | technology:so2 | technologies:so2 | Bez kontrolowanej planety w systemie domowym piechota z karty wraca do rezerwy |
| `event:phase:start` | TRIGGER | technology:so2 | technologies:so2 | Places every infantry piece on THIS card at the destination the player chose. |
| `event:phase:start` | TRIGGER | technology:td | technologies:td | Transit Diodes: na początku Twojej tury w fazie akcji wyczerp kartę i przenieś do 4 sił |
| `event:phase:start` | TRIGGER | technology:td | technologies:td | Transit Diodes: na początku Twojej tury w fazie akcji wyczerp kartę i przenieś do 4 sił |
| `event:planet.control_gained:after` | TRIGGER | effect:agendas:artifact:pax_attach | agendas:artifact | — |
| `event:planet.control_gained:after` | TRIGGER | faction:bastion | abilities:liberate | Liberate: When you gain control of a planet: Ready that planet if it contains a number of |
| `event:planet.control_gained:after` | TRIGGER | technology:cl2 | technologies:cl2 | — |
| `event:planet.control_gained:after` | TRIGGER | technology:ie | technologies:ie | Integrated Economy: po zdobyciu planety możesz wyprodukować dowolną liczbę jednostek |
| `event:planet.control_gained:after` | TRIGGER | technology:inf2 | technologies:inf2 | — |
| `event:planet.control_gained:after` | TRIGGER | faction:l1z1x | abilities:assimilate | Assimilate: When you gain control of a planet: Replace each PDS and space dock that is on |
| `event:planet.control_gained:after` | TRIGGER | breakthrough:l1z1xbt | breakthroughs:l1z1xbt | Fealty Uplink: When you gain control of a planet, place infantry from your reinforcements |
| `event:planet.control_gained:after` | TRIGGER | technology:lw2 | technologies:lw2 | — |
| `event:planet.control_gained:after` | TRIGGER | agenda:minister_exploration | agendas:minister_exploration | — |
| `event:planet.control_gained:after` | TRIGGER | leader:naazcommander | leaders:naazcommander | Dart and Tai: After you gain control of a planet that was controlled by another player: You |
| `event:planet.control_gained:after` | TRIGGER | faction:saar | abilities:scavenge | Scavenge: After you gain control of a planet: Gain 1 trade good. |
| `event:planet.control_gained:after` | TRIGGER | unit:saar_mech | units:saar_mech | Scavenger Zeta — DEPLOY: After you gain control of a planet, you may spend 1 trade good to |
| `event:planet.control_gained:after` | TRIGGER | unit:saar_mech | — | Planeta niczyja: DEPLOY dopiero po eksploracji (F_saar zeta 2). |
| `event:planet.control_gained:after` | TRIGGER | relic:shard | relics:shard | Shard of the Throne: When a player gains control of a legendary planet you control or a |
| `event:planet.control_gained:after` | TRIGGER | relic:shard | relics:shard | Shard of the Throne (PAX): that player gains ONE Shard of the Throne from your play area; |
| `event:planet.control_gained:after` | TRIGGER | technology:so2 | technologies:so2 | — |
| `event:planet.control_gained:after` | TRIGGER | planet:styx | planets:styx | A Song Like Marrow: When you gain this card, gain 1 victory point. |
| `event:planet.control_gained:after` | TRIGGER | planet:thundersedge | planets:thundersedge | Jupiter Brain: Gain your breakthrough when you gain this card if you do not already have |
| `event:planet.control_gained:when` | TRIGGER | technology:is | technologies:is | Inheritance Systems PAX: after an invasion in which you gained control of a planet that |
| `event:planet.control_lost:when` | TRIGGER | effect:agendas:artifact:pax_attach | agendas:artifact | — |
| `event:planet.control_lost:when` | TRIGGER | planet:styx | planets:styx | A Song Like Marrow: When you lose this card, lose 1 victory point. |
| `event:planet.exhausted:when` | TRIGGER | rule:nanoforge_reconstruction | relics:nanoforge | Nano-Forge (PAX), RECONSTRUCTION MATRIX: After you exhaust the planet Nano-Forge is |
| `event:planet.explored:after` | TRIGGER | effect:abilities:scavenge:after_explore | — | TG ze Scavenge po eksploracji zdobytej planety (F_saar scavenge 2). |
| `event:planet.explored:after` | TRIGGER | faction:bastion | abilities:liberate | Liberate resolved after exploring the planet - with the new values (liberate/1.1). |
| `event:planet.explored:after` | TRIGGER | effect:breakthroughs:l1z1xbt:after_explore | — | Piechota Fealty Uplink postawiona po eksploracji planety (wybór gracza, F_lizix 1). |
| `event:planet.explored:after` | TRIGGER | technology:pfa | technologies:pfa | Pre-Fab Arcologies: After you explore a planet, ready that planet (po produkcji |
| `event:planet.explored:after` | TRIGGER | faction:titans | abilities:terragenesis | Terragenesis: After you explore a planet that does not have a sleeper token: You may place |
| `event:planet.explored:after` | TRIGGER | effect:units:saar_mech:after_explore | — | — |
| `event:player.last_passed:after` | TRIGGER | faction:ralnel | unlocks:ralnelcommander | — |
| `event:player.last_passed:after` | TRIGGER | leader:ralnelhero | leaders:ralnelhero | Director Nel - Signal Intrusion: After the last player passes You may choose to no longer |
| `event:player.passed:after` | TRIGGER | breakthrough:ralnelbt | breakthroughs:ralnelbt | Data Skimmer: When you pass, take 1 action card from this card and discard the rest. |
| `event:player.passed:when` | TRIGGER | planet:faunus | planets:faunus | Maxis Central Control: You may exhaust this card when you pass to gain control of a non-home, non-legendary planet that contains no units and has no attachments. |
| `event:player.passed:when` | TRIGGER | planet:garbozia | planets:garbozia | Dok 'N Pic's Salvage Yard: You may exhaust this card when you pass to place 1 action card from the discard pile faceup on this card. |
| `event:player.passed:when` | TRIGGER | planet:industrex | planets:industrex | Aeurex Mechanica: You may exhaust this card when you pass to place 1 ship that matches a unit upgrade technology you own from your reinforcements into a system that contains your ships. |
| `event:player.passed:when` | TRIGGER | planet:ordinian | planets:ordinian | Hyperion: You may exhaust this card when you pass to draw 1 action card and gain 1 command token. |
| `event:player.passed:when` | TRIGGER | planet:ordinianc4 | planets:ordinianc4 | Hyperion: You may exhaust this card when you pass to draw 1 action card and gain 1 command token. |
| `event:production.units_produced:after` | TRIGGER | leader:argentagent | leaders:argentagent | Trilossa Aun Mirik: When a player produces ground forces in a system: You may exhaust this |
| `event:production.units_produced:after` | TRIGGER | breakthrough:bastionbt | breakthroughs:bastionbt | The Icon: When you produce ships, you may exhaust this card to place those ships in a system |
| `event:production.units_produced:after` | TRIGGER | leader:crimsonhero | leaders:crimsonhero | Homesick Phantom: When you produce ships You may place any of those ships onto this card |
| `event:production.units_produced:after` | TRIGGER | breakthrough:hacanbt | breakthroughs:hacanbt | Auto-Factories: When you produce 3 or more non-fighter ships, place 1 command token from your |
| `event:production.units_produced:after` | TRIGGER | faction:muaat | unlocks:muaatcommander | Unlock: Produce a war sun. |
| `event:production.units_produced:after` | TRIGGER | leader:saarcommander | leaders:saarcommander | Rowl Sarrig: When you produce fighters or infantry: You may place each of those units at |
| `event:production.units_produced:after` | TRIGGER | technology:yso | technologies:yso | Yin Spinner Ω: After you produce units, place up to 2 infantry from your reinforcements on |
| `event:production.units_produced:after` | TRIGGER | technology:yso | technologies:yso | Yin Spinner Ω: After you produce units, place up to 2 infantry from your reinforcements on |
| `event:production.used:after` | TRIGGER | effect:action_cards:war_machine | — | Applies to a single use of PRODUCTION. |
| `event:production.used:after` | TRIGGER | technology:asn | technologies:asn | Agency Supply Network: When you resolve a unit's PRODUCTION ability, you may resolve |
| `event:production.used:after` | TRIGGER | effect:leaders:hacanhero:free | — | Applies to a single use of PRODUCTION. |
| `event:production.used:after` | TRIGGER | effect:leaders:winnuagent:cut | — | Applies to a single use of PRODUCTION. |
| `event:production.used:after` | TRIGGER | agenda:prophecy | agendas:prophecy | — |
| `event:production.used:after` | TRIGGER | agenda:prophecy | agendas:prophecy | The owner returns the card to the common play area unless they produced 2+ fighters. |
| `event:production.used:after` | TRIGGER | agenda:prophecy | agendas:prophecy | A player who produced 4+ fighters takes the card from the common play area. |
| `event:production.used:after` | TRIGGER | technology:sar | technologies:sar | Self-Assembly Routines: po PRODUCTION wyczerp kartę, by postawić 1 mecha z rezerwy |
| `event:round:end` | TRIGGER | leader:letnevhero | leaders:letnevhero | Darktalon Treilla: At the end of that game round, purge this card (it stayed near the game |
| `event:round:end` | TRIGGER | leader:letnevhero | leaders:letnevhero | PAX Darktalon Treilla: At the end of that game round, gain 2 command tokens and purge this |
| `event:round:end` | TRIGGER | leader:letnevhero | leaders:letnevhero | Pool choice for the 2 command tokens gained at the end of the round. |
| `event:round:end` | TRIGGER | leader:nomadhero | leaders:nomadhero | Ahk-Syl Siven — Probability Matrix: Time Warp: At the end of that game round, purge this |
| `event:speaker.changed:after` | TRIGGER | agenda:absol_limits | agendas:absol_limits | — |
| `event:status.step:when` | TRIGGER | rule:pax:promissory_notes | promissory_notes:<color>_sftt | After the Score Objectives step: place control tokens and gain 1 VP per token. |
| `event:strategy.action:after` | TRIGGER | effect:agendas:crisis:pax_pact | agendas:crisis | Remember that the top voter resolved the free secondary (no primary for them then). |
| `event:strategy.action:after` | TRIGGER | agenda:minister_exploration | agendas:minister_exploration | The owner gains 1 additional command token when following Leadership. |
| `event:strategy.action:after` | TRIGGER | agenda:minister_war | agendas:minister_war | — |
| `event:strategy.action:after` | TRIGGER | leader:winnuhero | leaders:winnuhero | PAX Mathis Mathinus: after you perform the secondary ability of a strategy card, purge |
| `event:strategy.action:after` | TRIGGER | faction:xxcha | abilities:peace_accords | Peace Accords: After you resolve the primary or secondary ability of the "Diplomacy" |
| `event:strategy.action:start` | TRIGGER | technology:planesplitter-obs | technologies:planesplitter-obs | Planesplitter (Obsidian): At the start of your strategic actions, you may move an ingress |
| `event:strategy.card_chosen:after` | TRIGGER | agenda:arbiter | agendas:arbiter | — |
| `event:strategy.card_chosen:after` | TRIGGER | agenda:arbiter | agendas:arbiter | Spend 1 token + up to 8 influence to take a strategy card by its initiative. |
| `event:strategy.imperial_victory_point:after` | TRIGGER | planet:custodiavigilia | planets:custodiavigilia | Custodian's Favour: Gain 2 command tokens when another player scores a victory point with |
| `event:strategy.token_spent:after` | TRIGGER | leader:muaatcommander | leaders:muaatcommander | Magmus: After you spend a token from your strategy pool: You may gain 1 trade good. |
| `event:strategy.token_spent:after` | TRIGGER | leader:muaatcommander | leaders:muaatcommander | Magmus: After you spend a token from your strategy pool: You may gain 1 trade good. |
| `event:tactical.action:end` | TRIGGER | breakthrough:argentbt | breakthroughs:argentbt | Wing Transfer: … at the end of this action, you may move ships among the active system and |
| `event:tactical.action:end` | TRIGGER | technology:det | technologies:det | Dark Energy Tap: po akcji taktycznej w systemie z żetonem frontier i Twoim statkiem |
| `event:tactical.action:end` | TRIGGER | relic:emphidia | relics:emphidia | The Crown of Emphidia: After you perform a tactical action, you may exhaust this card to |
| `event:tactical.action:end` | TRIGGER | relic:emphidia | relics:emphidia | The Crown of Emphidia (PAX): explore a controlled planet in the active system, no exhaust. |
| `event:tactical.action:end` | TRIGGER | agenda:minister_exploration | agendas:minister_exploration | After a tactical action the owner may explore 1 frontier token / their planet. |
| `event:tactical.action:end` | TRIGGER | agenda:minister_war | agendas:minister_war | — |
| `event:tactical.action:end` | TRIGGER | faction:ralnel | abilities:miniaturization | Miniaturization: At the end of your tactical actions: You may place your structures that |
| `event:tactical.action:end` | TRIGGER | effect:relics:absol_luxarchtreatise:combat | relics:absol_luxarchtreatise | Luxarch Treatise (PAX): At the end of that action, purge this card. |
| `event:tactical.action:end` | TRIGGER | leader:sardakkagent | leaders:sardakkagent | T'ro: At the end of a player's tactical action: You may exhaust this card: if you do, that |
| `event:tactical.action:end` | TRIGGER | leader:sardakkagent | leaders:sardakkagent | PAX T'ro: at the end of a player's tactical action, exhaust this card; that player may |
| `event:tactical.action:end` | TRIGGER | faction:winnu | abilities:reclamation | Reclamation: After you resolve a tactical action during which you gained control of Mecatol |
| `event:tactical.action:end` | TRIGGER | unit:winnu_mech | units:winnu_mech | Reclaimer: After you resolve a tactical action where you gained control of this planet, you |
| `event:tactical.action:end` | TRIGGER | unit:winnu_mech | units:winnu_mech | Reclaimer: After you resolve a tactical action where you gained control of this planet, you |
| `event:tactical.ships_moved:after` | TRIGGER | leader:empyreanagent | leaders:empyreanagent | Acamar: After a player moves ships into a system that does not contain any planets: You may |
| `event:tactical.ships_moved:after` | TRIGGER | leader:empyreancommander | leaders:empyreancommander | Xuange: After another player moves ships into a system that contains 1 of your command |
| `event:tactical.ships_moved:after` | TRIGGER | technology:gd | technologies:gd | Gravity Drive PAX: using the +1 exhausts the card. |
| `event:tactical.ships_moved:after` | TRIGGER | technology:gd | technologies:gd | Gravity Drive PAX: after an anomaly move, pay 1 resource to ready the exhausted card. |
| `event:tactical.ships_moved:after` | TRIGGER | leader:ghostcommander | leaders:ghostcommander | Sai Seravus: After your ships move: For each ship that has a capacity value and moved through |
| `event:tactical.ships_moved:after` | TRIGGER | leader:ghostcommander | leaders:ghostcommander | PAX Sai Seravus: after your ships move, for each non-fighter ship that moved through 1+ |
| `event:tactical.ships_moved:after` | TRIGGER | effect:leaders:firmamentagent:moving | — | Remember WHICH ships moved: the immunity covers only those (F_firmament myru-vos 2). |
| `event:tactical.ships_moved:after` | TRIGGER | effect:leaders:saaragent | — | Wybrany statek ruszył - premia dotyczy tylko jego (1 statek). |
| `event:tactical.ships_moved:after` | TRIGGER | breakthrough:muaatbt | breakthroughs:muaatbt | After you move one of your war suns out of or through Avernus's system and into a non-home |
| `event:tactical.ships_moved:after` | TRIGGER | leader:muaathero | leaders:muaathero | Adjudicator Ba'al — Nova Seed: After you move a war sun into a non-home system other than |
| `event:tactical.ships_moved:after` | TRIGGER | faction:naalu | abilities:foresight | Foresight: After another player moves ships into a system that contains 1 or more of your |
| `event:tactical.ships_moved:after` | TRIGGER | faction:ralnel | — | Miniaturization ruling 2: structures in a space area stay "until they are blockaded" - |
| `event:tactical.ships_moved:after` | TRIGGER | unit:ralnel_flagship | units:ralnel_flagship | Last Dispatch: When this unit retreats, you may destroy 1 ship in the active system that |
| `event:tactical.ships_moved:after` | TRIGGER | unit:saar_spacedock | units:saar_spacedock | If this unit is blockaded, it is destroyed. |
| `event:tactical.ships_moved:after` | TRIGGER | unit:saar_spacedock2 | technologies:ffac2 | If this unit is blockaded, it is destroyed. |
| `event:tactical.ships_moved:after` | TRIGGER | unit:saar_spacedock2 | technologies:ffac2 | If this unit is blockaded, it is destroyed. |
| `event:tactical.ships_moved:after` | TRIGGER | leader:solcommander | leaders:solcommander | PAX Claire Gibson: During the Move Ships step, your ships may transport infantry from |
| `event:tactical.ships_moved:after` | TRIGGER | technology:vw | technologies:vw | Voidwatch: After a player moves ships into a system that contains 1 or more of your units, |
| `event:tactical.ships_moved:after` | TRIGGER | agenda:wormhole_recon | agendas:wormhole_recon | The control-token holder gains the card's commodity when another player's ships use a |
| `event:tactical.system_activated:after` | TRIGGER | promissory:<color>_an | promissory_notes:<color>_an | — |
| `event:tactical.system_activated:after` | TRIGGER | promissory:<color>_sftt | promissory_notes:<color>_sftt | — |
| `event:tactical.system_activated:after` | TRIGGER | relic:absol_luxarchtreatise | relics:absol_luxarchtreatise | Luxarch Treatise (PAX): When you activate a system, you may place this card next to the game |
| `event:tactical.system_activated:after` | TRIGGER | relic:absol_plenaryorbital | relics:absol_plenaryorbital | Plenary Orbital (PAX): DEPLOY: After you activate a system, you may place this space dock on |
| `event:tactical.system_activated:after` | TRIGGER | relic:absol_syncretone | relics:absol_syncretone | The Syncretone (PAX): After you activate a system, you may purge this card. If you do, your |
| `event:tactical.system_activated:after` | TRIGGER | technology:absol_techquantumcore | technologies:absol_techquantumcore | Quantumcore (PAX): During the movement step of your tactical actions, you may move 1 of |
| `event:tactical.system_activated:after` | TRIGGER | technology:ah | technologies:ah | Aerie Hololattice PAX: "... unless you allow it" - the owner lets a named player pass the |
| `event:tactical.system_activated:after` | TRIGGER | technology:ah | technologies:ah | Aerie Hololattice PAX: after you activate a system, exhaust this card; during this |
| `event:tactical.system_activated:after` | TRIGGER | promissory:antivirus | promissory_notes:antivirus | — |
| `event:tactical.system_activated:after` | TRIGGER | unit:arborec_flagship | units:arborec_flagship | Duha Menaimon: After you activate this system, you may produce up to 5 units in this |
| `event:tactical.system_activated:after` | TRIGGER | leader:arboreccommander | leaders:arboreccommander | Dirzuga Rophal: After another player activates a system that contains 1 or more of your |
| `event:tactical.system_activated:after` | TRIGGER | leader:arboreccommander | leaders:arboreccommander | PAX Dirzuga Rophal: After another player activates a system that contains 1 or more of your |
| `event:tactical.system_activated:after` | TRIGGER | breakthrough:argentbt | breakthroughs:argentbt | Wing Transfer: When you activate a system that contains only your units, you may place |
| `event:tactical.system_activated:after` | TRIGGER | technology:as | technologies:as | Aetherstream: After you or one of your neighbors activates a system that is adjacent to an |
| `event:tactical.system_activated:after` | TRIGGER | promissory:blood_pact | promissory_notes:blood_pact | If you activate a system that contains 1 or more of the Empyrean player's units, return this |
| `event:tactical.system_activated:after` | TRIGGER | promissory:convoys | promissory_notes:convoys | If you activate a system that contains 1 or more of the Hacan player's units, return this |
| `event:tactical.system_activated:after` | TRIGGER | faction:crimson | abilities:incursion | Incursion: When you activate a system that contains a breach, you may flip that breach. |
| `event:tactical.system_activated:after` | TRIGGER | promissory:dark_pact | promissory_notes:dark_pact | If you activate a system that contains 1 or more of the Empyrean player's units, return this |
| `event:tactical.system_activated:after` | TRIGGER | unit:deepwrought_mech | units:deepwrought_mech | Eanautic: When another player activates this system, if this unit is coexisting, you may |
| `event:tactical.system_activated:after` | TRIGGER | relic:dominusorb | relics:dominusorb | Dominus Orb: Before you move units during a tactical action, you may purge this card to |
| `event:tactical.system_activated:after` | TRIGGER | relic:dominusorb | relics:dominusorb | Dominus Orb (PAX): after you activate a system, 1 of your ships gets +1 move this action. |
| `event:tactical.system_activated:after` | TRIGGER | relic:dominusorb | relics:dominusorb | Dominus Orb: Before you move units during a tactical action, you may purge this card to |
| `event:tactical.system_activated:after` | TRIGGER | faction:empyrean | abilities:aetherpassage | Aetherpassage: After a player activates a system: You may allow that player to move their |
| `event:tactical.system_activated:after` | TRIGGER | breakthrough:empyreanbt | breakthroughs:empyreanbt | Void Tether: When you activate a system that contains or is adjacent to a unit or planet you |
| `event:tactical.system_activated:after` | TRIGGER | breakthrough:empyreanbt | breakthroughs:empyreanbt | ...other players do not treat those systems as adjacent to each other unless you allow it. |
| `event:tactical.system_activated:after` | TRIGGER | technology:ers | technologies:ers | E-Res Siphons: After another player activates a system that contains 1 or more of your |
| `event:tactical.system_activated:after` | TRIGGER | technology:ers | technologies:ers | E-Res Siphons: After another player activates a system that contains 1 or more of your |
| `event:tactical.system_activated:after` | TRIGGER | leader:firmamentagent | leaders:firmamentagent | Myru Vos: When a player moves ships You may exhaust this card; if you do, SPACE CANNON |
| `event:tactical.system_activated:after` | TRIGGER | unit:ghost_mech | units:ghost_mech | Icarus Drive: After any player activates a system, you may remove this unit from the game |
| `event:tactical.system_activated:after` | TRIGGER | leader:ghostagent | leaders:ghostagent | Emissary Taivra: After a player activates a system that contains a non-delta wormhole: You |
| `event:tactical.system_activated:after` | TRIGGER | leader:ghostagent | leaders:ghostagent | PAX Emissary Taivra: after a player activates a system with a non-delta wormhole, exhaust |
| `event:tactical.system_activated:after` | TRIGGER | leader:ghostcommander | leaders:ghostcommander | PAX Sai Seravus: "... unless you allow it" - the owner lets a named player move through |
| `event:tactical.system_activated:after` | TRIGGER | unit:keleres_flagship | units:keleres_flagship | Artemiris: Other players must spend 2 influence to activate the system that contains this |
| `event:tactical.system_activated:after` | TRIGGER | leader:l1z1xagent | leaders:l1z1xagent | I48S: After a player activates a system: You may exhaust this card to allow that player to |
| `event:tactical.system_activated:after` | TRIGGER | technology:lgf | technologies:lgf | Lazax Gate Folding PAX: exhaust to link Mecatol Rex with your structure systems for this |
| `event:tactical.system_activated:after` | TRIGGER | unit:mahact_mech | units:mahact_mech | Starlancer: After a player whose command token is in your fleet pool activates this |
| `event:tactical.system_activated:after` | TRIGGER | agenda:minister_peace | agendas:minister_peace | — |
| `event:tactical.system_activated:after` | TRIGGER | agenda:minister_peace | agendas:minister_peace | Spend a strategy token and give the active player a note to end their turn. |
| `event:tactical.system_activated:after` | TRIGGER | technology:nf | technologies:nf | Nullification Field: After another player activates a system that contains 1 or more of your |
| `event:tactical.system_activated:after` | TRIGGER | technology:ng | technologies:ng | Neuroglaive: After another player activates a system that contains 1 or more of your ships, |
| `event:tactical.system_activated:after` | TRIGGER | rule:pax:promissory_notes | promissory_notes:<color>_sftt | Activating a system with the colour player's units loses the VPs and returns the card. |
| `event:tactical.system_activated:after` | TRIGGER | promissory:pop | promissory_notes:pop | If you activate a system that contains 1 or more of the Mentak player's units, return this |
| `event:tactical.system_activated:after` | TRIGGER | faction:ralnel | abilities:survivalinstinct | Survival Instinct: After another player activates a system that contains your ships: You |
| `event:tactical.system_activated:after` | TRIGGER | leader:saaragent | leaders:saaragent | Captain Mendosa: When a player activates a system: You may exhaust this card to increase |
| `event:tactical.system_activated:after` | TRIGGER | technology:scc | technologies:scc | Spatial Conduit Cylinder: You may exhaust this card after you activate a system that |
| `event:tactical.system_activated:after` | TRIGGER | technology:scc | technologies:scc | Spatial Conduit Cylinders PAX: exhaust after any player activates a system; during this |
| `event:tactical.system_activated:after` | TRIGGER | technology:sdn | technologies:sdn | Scanlink Drone Network: przy aktywacji systemu możesz zbadać 1 planetę z Twoimi |
| `event:tactical.system_activated:after` | TRIGGER | technology:sdn | technologies:sdn | Scanlink Drone Network: przy aktywacji systemu możesz zbadać 1 planetę z Twoimi |
| `event:tactical.system_activated:after` | TRIGGER | planet:tempesta | planets:tempesta | Ionian Fuel Refinery: You may exhaust this card after you activate a system to apply +1 to the move value of 1 of your ships during this tactical action. |
| `event:tactical.system_activated:after` | TRIGGER | faction:titans | abilities:awaken | Awaken: After you activate a system that contains 1 or more of your sleeper tokens: You may |
| `event:tactical.system_activated:after` | TRIGGER | unit:titans_flagship | units:titans_flagship | Ouranos: DEPLOY: After you activate a system that contains 1 or more of your PDS, you may |
| `event:tactical.system_activated:after` | TRIGGER | leader:yssarilcommander | leaders:yssarilcommander | So Ata: After another player activates a system that contains your units: You may look at |
| `event:tactical.system_activated:when` | TRIGGER | technology:md | technologies:md | Magen Defense Grid ΩΩ: aktywacja systemu z Twoimi strukturami → 1 piechota przy każdej. |
| `event:tactical.system_activated:when` | TRIGGER | faction:titans | — | Migawka chwili aktywacji: żetony sleeper i PDS gracza w systemie. Awaken i Ouranos |
| `event:tactical.units_committed:after` | TRIGGER | technology:absol_techquantumcore | technologies:absol_techquantumcore | Quantumcore (PAX): When an opponent commits ground forces to a planet that contains 1 or |
| `event:tactical.units_committed:after` | TRIGGER | faction:deepwrought | — | Research Team: When ground forces are committed: If your units on that planet are not |
| `event:tactical.units_committed:after` | TRIGGER | rule:deepwrought:any_player | — | R_coexistence notes 3, 10-11: units added to coexisting units coexist at once; the |
| `event:tactical.units_committed:after` | TRIGGER | unit:firmament_mech | — | Viper EX-23: When ground forces are committed to this planet, you may choose for your |
| `event:tactical.units_committed:after` | TRIGGER | unit:firmament_mech | units:firmament_mech | Viper EX-23: When ground forces are committed to this planet, you may choose for your |
| `event:tactical.units_committed:after` | TRIGGER | unit:keleres_mech | units:keleres_mech | Omniopiares: Other players must spend 1 influence to commit ground forces to the planet |
| `event:tactical.units_committed:after` | TRIGGER | effect:leaders:sardakkhero | — | — |
| `event:technology.gained:after` | TRIGGER | leader:nekrocommander | leaders:nekrocommander | Nekro Acidos: After you gain a technology: You may draw 1 action card. |
| `event:technology.gained:after` | TRIGGER | faction:obsidian | genericcards:extract | Extract: When the puppeted player gains a non-faction technology, you may spend 4 |
| `event:technology.gained:after` | TRIGGER | faction:obsidian | genericcards:extract | Extract: When the puppeted player gains a non-faction technology, you may spend 4 |
| `event:technology.gained:after` | TRIGGER | technology:planesplitter-firm | technologies:planesplitter-firm | Planesplitter (Firmament): When you gain this card, put The Fracture into play. Flip this |
| `event:technology.research:after` | TRIGGER | rule:deepwrought:any_player | — | — |
| `event:technology.research:after` | TRIGGER | rule:pax:promissory_notes | promissory_notes:fires | The note is spent by a real research of the war sun unit upgrade (not by gaining it). |
| `event:technology.research:after` | TRIGGER | agenda:revolution | agendas:revolution | — |
| `event:technology.research:when` | TRIGGER | relic:prophetstears | relics:prophetstears | The Prophet's Tears: When you research a technology, you may exhaust this card to ignore 1 |
| `event:technology.research:when` | TRIGGER | relic:prophetstears | relics:prophetstears | PAX passive: ignoring a prerequisite is visible and leaves the relic's state untouched. |
| `event:technology.research:when` | TRIGGER | relic:prophetstears | relics:prophetstears | The Prophet's Tears (PAX): when you research, draw 1 action card (passive, no exhaust). |
| `event:tokens.placed:after` | TRIGGER | leader:naaluagent-te | leaders:naaluagent-te | Z'eu: After any player's command token is placed in a system: You may exhaust this card to |
| `event:transaction:after` | TRIGGER | effect:action_cards:blackmarketdealing | — | Karta dotyczy jednej transakcji: po jej rozstrzygnięciu efekt znika. |
| `event:transaction:after` | TRIGGER | faction:mentak | abilities:pillage | Pillage: After 1 of your neighbors ... resolves a transaction (strona aktywna). |
| `event:transaction:after` | TRIGGER | faction:mentak | abilities:pillage | Pillage przeciw partnerowi transakcji (F_mentak: także przeciw obu stronom i przeciw |
| `event:turn:end` | TRIGGER | relic:absol_tyrantslament | relics:absol_tyrantslament | Tyrant's Lament (PAX): DEPLOY: At the end of your turn, you may place this unit in any system |
| `event:turn:end` | TRIGGER | technology:bs | technologies:bs | Bio-Stims: na końcu tury możesz wyczerpać kartę, by odświeżyć planetę ze specjalnością |
| `event:turn:end` | TRIGGER | relic:codex | relics:codex | The Codex (PAX): at the end of your turn, exhaust to swap up to 3 action cards. |
| `event:turn:end` | TRIGGER | planet:domna | planets:domna | Fractal Gate: You may exhaust this card at the end of your turn to remove 1 of your ships from the game board and place that unit in an adjacent system that does not contain another player’s ships. |
| `event:turn:end` | TRIGGER | planet:echo | planets:echo | Bi-Phasic Generators: You may exhaust this card at the end of your turn to place 1 frontier token in a system that does not contain a planet. |
| `event:turn:end` | TRIGGER | planet:emelpar | planets:emelpar | The Acropolis: You may exhaust this card at the end of your turn to ready another component that isn't a strategy card. |
| `event:turn:end` | TRIGGER | relic:heartofixth | relics:heartofixth | Heart of Ixth (PAX): At the end of your turn, ready this card. |
| `event:turn:end` | TRIGGER | technology:hm | technologies:hm | Hyper Metabolism PAX: at the end of your turn exhaust to gain 1 command token. |
| `event:turn:end` | TRIGGER | planet:hopesend | planets:hopesend | Imperial Arms Vault: You may exhaust this card at the end of your turn to place 1 mech from your reinforcements on any planet you control or draw 1 action card. |
| `event:turn:end` | TRIGGER | planet:illusion | planets:illusion | Flight Academy: You may exhaust this card at the end of your turn to place up to 2 fighters from your reinforcements in any system that contains 1 or more of your ships. |
| `event:turn:end` | TRIGGER | planet:lockedmallice | planets:lockedmallice | Exterrix Headquarters: You may exhaust this card at the end of your turn to gain 2 trade goods or convert all of your commodities to trade goods. |
| `event:turn:end` | TRIGGER | planet:mallice | planets:mallice | Exterrix Headquarters: You may exhaust this card at the end of your turn to gain 2 trade goods or convert all of your commodities to trade goods. |
| `event:turn:end` | TRIGGER | planet:mirage | planets:mirage | Flight Academy: You may exhaust this card at the end of your turn to place up to 2 fighters from your reinforcements in any system that contains 1 or more of your ships. |
| `event:turn:end` | TRIGGER | planet:mrte | planets:mrte | The Galactic Council: You may exhaust this card at the end of your turn and discard 1 secret objective to draw 1 secret objective. |
| `event:turn:end` | TRIGGER | leader:naazagent | leaders:naazagent | Garv and Gunn: At the end of a player's turn: You may exhaust this card to allow that player |
| `event:turn:end` | TRIGGER | leader:nomadagentmercer | leaders:nomadagentmercer | Field Marshal Mercer: At the end of a player's turn: You may exhaust this card to allow that |
| `event:turn:end` | TRIGGER | rule:pax:promissory_notes | promissory_notes:gift | After the turn of the highest-initiative player (action phase): the same placement. |
| `event:turn:end` | TRIGGER | planet:phantasm | planets:phantasm | Flight Academy: You may exhaust this card at the end of your turn to place up to 2 fighters from your reinforcements in any system that contains 1 or more of your ships. |
| `event:turn:end` | TRIGGER | technology:pi | technologies:pi | Predictive Intelligence: na końcu tury wyczerp kartę, by przerozdzielić żetony dowodzenia. |
| `event:turn:end` | TRIGGER | technology:pi | technologies:pi | Predictive Intelligence: na końcu tury wyczerp kartę, by przerozdzielić żetony dowodzenia. |
| `event:turn:end` | TRIGGER | planet:primor | planets:primor | The Atrament: You may exhaust this card at the end of your turn to place up to 2 infantry from your reinforcements on any planet you control. |
| `event:turn:end` | TRIGGER | planet:prism | planets:prism | Mystic Library: You may exhaust this card at the end of your turn and purge a non-faction, non-unit upgrade technology you own to gain 1 technology with the same number of prerequisites. |
| `event:turn:end` | TRIGGER | planet:silence | planets:silence | Imperial Salvage Yard: You may exhaust this card at the end of your turn to place 1 cruiser from your reinforcements in any system that contains 1 or more of your ships. |
| `event:turn:end` | TRIGGER | planet:thundersedge | planets:thundersedge | Jupiter Brain: You may exhaust this card at the end of your turn to perform another action. |
| `event:turn:start` | TRIGGER | technology:cl2 | technologies:cl2 | Crimson Legionnaire II: At the start of your next turn, place each unit that is on this |
| `event:turn:start` | TRIGGER | technology:cl2 | technologies:cl2 | Places every infantry piece on THIS card at the destination the player chose. |
| `event:turn:start` | TRIGGER | technology:cm | technologies:cm | Chaos Mapping: At the start of your turn during the action phase, you may produce 1 unit |
| `event:turn:start` | TRIGGER | technology:inf2 | technologies:inf2 | Każda piechota z karty Infantry II trafia na wybraną planetę w systemie domowym. |
| `event:turn:start` | TRIGGER | technology:inf2 | technologies:inf2 | Bez kontrolowanej planety w systemie domowym piechota z karty wraca do rezerwy |
| `event:turn:start` | TRIGGER | technology:inf2 | technologies:inf2 | Places every infantry piece on THIS card at the destination the player chose. |
| `event:turn:start` | TRIGGER | faction:keleres | abilities:laws_order | Law's Order: At the start of any player's turn: You may spend 1 trade good or 1 commodity |
| `event:turn:start` | TRIGGER | technology:lw2 | technologies:lw2 | Każda piechota z karty Infantry II trafia na wybraną planetę w systemie domowym. |
| `event:turn:start` | TRIGGER | technology:lw2 | technologies:lw2 | Bez kontrolowanej planety w systemie domowym piechota z karty wraca do rezerwy |
| `event:turn:start` | TRIGGER | technology:lw2 | technologies:lw2 | Places every infantry piece on THIS card at the destination the player chose. |
| `event:turn:start` | TRIGGER | agenda:minister_war | agendas:minister_war | ACTION: exhaust the law and spend a strategy token to lift one of your board tokens. |
| `event:turn:start` | TRIGGER | breakthrough:nomadbt | breakthroughs:nomadbt | Thunder's Paradox: At the start of any player's turn, you may exhaust 1 of your agents to |
| `event:turn:start` | TRIGGER | faction:obsidian | genericcards:assail | Assail: At the start of your turn, you may treat your flagship as if it had the text |
| `event:turn:start` | TRIGGER | technology:parasite-obs | technologies:parasite-obs | Neural Parasite (Obsidian): At the start of your turn, destroy 1 of another player's |
| `event:turn:start` | TRIGGER | technology:so2 | technologies:so2 | Każda piechota z karty Infantry II trafia na wybraną planetę w systemie domowym. |
| `event:turn:start` | TRIGGER | technology:so2 | technologies:so2 | Bez kontrolowanej planety w systemie domowym piechota z karty wraca do rezerwy |
| `event:turn:start` | TRIGGER | technology:so2 | technologies:so2 | Places every infantry piece on THIS card at the destination the player chose. |
| `event:turn:start` | TRIGGER | technology:td | — | Transit Diodes: na początku Twojej tury w fazie akcji wyczerp kartę i przenieś do 4 sił |
| `event:turn:start` | TRIGGER | technology:td | — | Transit Diodes: na początku Twojej tury w fazie akcji wyczerp kartę i przenieś do 4 sił |
| `event:unit.ability_used:after` | TRIGGER | leader:jolnarcommander | — | Agnlan Oln (AFB): walka czeka po rzucie AFB na tę ofertę (``battle.resolve_afb``). |
| `event:unit.ability_used:after` | TRIGGER | effect:promissory_notes:ambuscade:die | — | Po rzucie zdolności jednostki premia z notki przepada (jedna kość, jeden rzut). |
| `event:unit.ability_used:after` | TRIGGER | technology:x89c4 | technologies:x89c4 | X-89 ΩΩ: każda planeta, przeciw której użyto BOMBARDMENT, zostaje wyczerpana. |
| `event:unit.destroyed:after` | TRIGGER | relic:absol_plenaryorbital | relics:absol_plenaryorbital | — |
| `event:unit.destroyed:after` | TRIGGER | relic:absol_tyrantslament | relics:absol_tyrantslament | — |
| `event:unit.destroyed:after` | TRIGGER | effect:action_cards:salvage | action_cards:salvage | Salvage PAX: 1 trade good for each non-fighter ship captured this step. |
| `event:unit.destroyed:after` | TRIGGER | unit:bastion_mech | units:bastion_mech | A3 Valiance: When this unit is destroyed, if it was galvanized, galvanize up to 3 of your |
| `event:unit.destroyed:after` | TRIGGER | leader:bastionagent | leaders:bastionagent | Dame Briar: When a player's unit is destroyed: You may exhaust this card to galvanize |
| `event:unit.destroyed:after` | TRIGGER | leader:bastionhero | leaders:bastionhero | Lyra Keen - Entity 4X41A "Apollo" - Intelligence Unshackled: When one of your galvanized |
| `event:unit.destroyed:after` | TRIGGER | technology:dxa | technologies:dxa | Dacxive PAX: when your infantry on a planet is destroyed, place 1 infantry on it. |
| `event:unit.destroyed:after` | TRIGGER | technology:inf2 | technologies:inf2 | Infantry II / Spec Ops II: po zniszczeniu piechoty rzuć kością; przy progu+ jednostka |
| `event:unit.destroyed:after` | TRIGGER | technology:inf2 | technologies:inf2 | Infantry II / Spec Ops II: po zniszczeniu piechoty rzuć kością; przy progu+ jednostka |
| `event:unit.destroyed:after` | TRIGGER | leader:l1z1xagent | leaders:l1z1xagent | I48S PAX: After a player's BOMBARDMENT roll destroys 1 or more ground forces: You may |
| `event:unit.destroyed:after` | TRIGGER | effect:leaders:mentakhero:pax_sleeper | leaders:mentakhero | F_mentak 7.1: after the Mentak's Direct Hit the ship of that type is placed at once |
| `event:unit.destroyed:after` | TRIGGER | effect:leaders:mentakhero:sleeper | leaders:mentakhero | F_mentak 7.1: po Direct Hit Mentaka statek tego typu staje od razu (może jeszcze w tej |
| `event:unit.destroyed:after` | TRIGGER | technology:lw2 | technologies:lw2 | Infantry II / Spec Ops II: po zniszczeniu piechoty rzuć kością; przy progu+ jednostka |
| `event:unit.destroyed:after` | TRIGGER | technology:lw2 | technologies:lw2 | Infantry II / Spec Ops II: po zniszczeniu piechoty rzuć kością; przy progu+ jednostka |
| `event:unit.destroyed:after` | TRIGGER | unit:mahact_infantry | units:mahact_infantry | Crimson Legionnaire I: After this unit is destroyed, gain 1 commodity or convert 1 of your |
| `event:unit.destroyed:after` | TRIGGER | unit:mahact_infantry2 | units:mahact_infantry2 | Crimson Legionnaire II: After this unit is destroyed, gain 1 commodity or convert 1 of |
| `event:unit.destroyed:after` | TRIGGER | unit:mahact_infantry2 | units:mahact_infantry2 | Crimson Legionnaire II: capture it (the card's own pool), then the commodity decision. |
| `event:unit.destroyed:after` | TRIGGER | unit:muaat_warsun2 | technologies:pws2 | Prototype War Sun II PAX: the assigned hit had no SUSTAIN DAMAGE to cancel it, so the war |
| `event:unit.destroyed:after` | TRIGGER | unit:naaz_voltron | — | When this unit is destroyed or removed, flip this card and return it to your play area. |
| `event:unit.destroyed:after` | TRIGGER | faction:nekro | abilities:technological_singularity | Technological Singularity: Once per combat, after 1 of your opponent's units is destroyed: |
| `event:unit.destroyed:after` | TRIGGER | faction:obsidian | genericcards:seethe | The once-per-combat marker is set only after a capture really happened (review fix). |
| `event:unit.destroyed:after` | TRIGGER | leader:obsidianagent | leaders:obsidianagent | Vos Hollow: When a player's ship is destroyed during any combat You may exhaust this card; |
| `event:unit.destroyed:after` | TRIGGER | faction:ralnel | — | Miniaturization ruling 2: structures in a space area stay "until they are blockaded" - |
| `event:unit.destroyed:after` | TRIGGER | unit:saar_spacedock | units:saar_spacedock | If this unit is blockaded, it is destroyed. |
| `event:unit.destroyed:after` | TRIGGER | unit:saar_spacedock2 | technologies:ffac2 | If this unit is blockaded, it is destroyed. |
| `event:unit.destroyed:after` | TRIGGER | unit:saar_spacedock2 | technologies:ffac2 | If this unit is blockaded, it is destroyed. |
| `event:unit.destroyed:after` | TRIGGER | technology:sar | — | Self-Assembly Routines: po zniszczeniu Twojego mecha zdobywasz 1 TG (za każdego mecha; |
| `event:unit.destroyed:after` | TRIGGER | technology:sar | technologies:sar | Self-Assembly Routines: may exhaust the card to capture the destroyed unit. |
| `event:unit.destroyed:after` | TRIGGER | unit:sardakk_mech | units:sardakk_mech | PAX Valkyrie Exoskeleton: when this unit is destroyed during ground combat it produces 1 |
| `event:unit.destroyed:after` | TRIGGER | technology:so2 | technologies:so2 | Infantry II / Spec Ops II: po zniszczeniu piechoty rzuć kością; przy progu+ jednostka |
| `event:unit.destroyed:after` | TRIGGER | technology:so2 | technologies:so2 | Infantry II / Spec Ops II: po zniszczeniu piechoty rzuć kością; przy progu+ jednostka |
| `event:unit.destroyed:after` | TRIGGER | technology:subatomic | technologies:subatomic | Subatomic Splicer: When one of your ships is destroyed, you may produce a ship of the same |
| `event:unit.destroyed:after` | TRIGGER | technology:x89c4 | technologies:x89c4 | X-89 PAX: after destroying an opponent's ground force on a planet during a tactical |
| `event:unit.destroyed:after` | TRIGGER | unit:yin_flagship | units:yin_flagship | Van Hauge: When this ship is destroyed, destroy all ships in this system. |
| `event:unit.destroyed:after` | TRIGGER | leader:yinagent | leaders:yinagent | Brother Milor Ω: After a player's unit is destroyed during combat: You may exhaust this card |
| `event:unit.placed:after` | TRIGGER | agenda:defense_act | agendas:defense_act | For: whenever a PDS is placed on a planet, its placer may place one more there. |
| `event:unit.placed:after` | TRIGGER | agenda:minister_industry | agendas:minister_industry | — |
| `event:unit.placed:after` | TRIGGER | technology:mr | technologies:mr | Magmus Reactor PAX: after you place 1 or more units in a system that contains or is |
| `event:unit.removed:after` | TRIGGER | relic:absol_plenaryorbital | relics:absol_plenaryorbital | — |
| `event:unit.removed:after` | TRIGGER | relic:absol_tyrantslament | relics:absol_tyrantslament | — |
| `event:unit.removed:after` | TRIGGER | effect:leaders:cabalhero:anchor | leaders:cabalhero | Dimensional Anchor: usunięte siły naziemne / myśliwce (nadwyżka ładunku) są przechwycone. |
| `event:unit.removed:after` | TRIGGER | effect:leaders:letnevhero:pax_refund | leaders:letnevhero | For each ship removed by the excess-fleet decision, gain 1 trade good (the cards says so |
| `event:unit.removed:after` | TRIGGER | unit:naaz_voltron | — | When this unit is destroyed or removed, flip this card and return it to your play area. |
| `event:unit.sustain_damage:after` | TRIGGER | unit:empyrean_flagship | units:empyrean_flagship | Dynamo: After any player's unit in this system or an adjacent system uses SUSTAIN DAMAGE, |
| `event:unit.sustain_damage:after` | TRIGGER | leader:letnevcommander | leaders:letnevcommander | Rear Admiral Farran: After 1 of your units uses SUSTAIN DAMAGE: You may gain 1 trade good |
| `event:unit.sustain_damage:after` | TRIGGER | leader:letnevcommander | leaders:letnevcommander | PAX Rear Admiral Farran: During this combat, each time 1 of your units uses SUSTAIN |
| `event:unit.sustain_damage:after` | TRIGGER | unit:muaat_warsun2 | technologies:pws2 | Prototype War Sun II PAX: assign a hit to this unit to treat 1 system (not Mecatol Rex) that |
| `event:unit.sustain_damage:after` | TRIGGER | unit:sardakk_mech | units:sardakk_mech | Valkyrie Exoskeleton: After this unit uses its SUSTAIN DAMAGE ability during ground combat, |
| `event:unit.sustain_damage:after` | TRIGGER | unit:sardakk_mech | units:sardakk_mech | PAX Valkyrie Exoskeleton: after this unit uses SUSTAIN DAMAGE during ground combat it |
| `event:unit.would_be_destroyed:when` | REPLACE | relic:metalivoidshielding | relics:metalivoidshielding | Metali Void Shielding (PAX): when 1 of your non-fighter ships would be destroyed due to any |
| `event:unit.would_be_destroyed:when` | REPLACE | technology:x89c4 | technologies:x89c4 | X-89 PAX: exhaust to stop half (rounded up) of the ground forces that would be destroyed. |
| `exploration.extra_draw` | PERMIT | faction:naaz | abilities:distant_suns | Distant Suns: When you explore a planet that contains 1 of your mechs: You may draw 1 |
| `exploration.extra_draw` | PERMIT | technology:sdn | technologies:sdn | Scanlink PAX: exploring a planet with 2+ of your structures may draw 1 additional card. |
| `exploration.extra_draw` | PERSISTENT | technology:sdn | technologies:sdn | Scanlink PAX: the additional card exhausts the card (commit before the draw). |
| `exploration.planet_cost` | MODIFY | agenda:absol_sites | agendas:absol_sites | "1 influence to explore industrial, 2 to explore cultural planets" while the law is For. |
| `fleet_pool.capacity` | MODIFY | relic:absol_plenaryorbital | relics:absol_plenaryorbital | Plenary Orbital (PAX): Up to 2 non-fighter ships in this system do not count against your |
| `fleet_pool.capacity` | MODIFY | faction:letnev | abilities:armada | Armada: The maximum number of non-fighter ships you can have in each system is equal to 2 |
| `fleet_pool.fighters_overflow` | PERMIT | technology:hcf2 | technologies:hcf2 | Hybrid Crystal Fighter II: This unit may move without being transported (Move z wariantu |
| `fleet_pool.fighters_per_ship` | MODIFY | technology:hcf2 | units:naalu_fighter2 | „count as 1/2 of a ship” - 2 myśliwce ponad pojemność = 1 statek puli floty. |
| `fleet_pool.token_cap` | MODIFY | agenda:regulations | agendas:regulations | — |
| `fleet_pool.token_cap` | MODIFY | agenda:regulations | agendas:regulations | The holder's cap, or the other players' cap, while the law is For. |
| `fleet_pool.unlimited` | PERMIT | effect:leaders:letnevhero | — | — |
| `fleet_pool.unlimited` | PERMIT | effect:leaders:letnevhero | leaders:letnevhero | PAX Darktalon Treilla: ships are not limited by laws or the fleet pool this round. |
| `fleet_pool.unlimited` | PERMIT | effect:relics:absol_luxarchtreatise:fleet | — | Luxarch Treatise (PAX): you may ignore your fleet pool limit (this tactical action). |
| `galvanize.tokens` | MODIFY | faction:bastion | abilities:galvanize | Galvanize: When a game effect instructs a player to galvanize a unit: They place a galvanize |
| `hand_limit.action_cards` | MODIFY | technology:nm | technologies:nm | Neural Motivator PAX: the action-card hand limit is increased by 2 (7 -> 9). |
| `hand_limit.action_cards` | MODIFY | agenda:sanctions | agendas:sanctions | — |
| `hand_limit.action_cards` | MODIFY | agenda:sanctions | agendas:sanctions | The card's own holder limit for a token holder, the other limit for everyone else. |
| `hand_limit.unlimited` | PERMIT | faction:yssaril | abilities:crafty | Crafty: You can have any number of action cards in your hand. Game effects cannot prevent |
| `home.treated_planets` | FORBID | technology:dt2 | technologies:dt2 | Dimensional Tear II PAX: this space dock and this planet count as the owner's home. |
| `home.treated_planets` | FORBID | technology:ffac2 | technologies:ffac2 | Floating Factory II PAX: this space dock and your planets in this system count as home. |
| `home.treated_planets` | FORBID | technology:helios2 | technologies:helios2 | 4X41C "Helios" V2 PAX: this space dock and this planet count as the owner's home. |
| `home.treated_planets` | FORBID | technology:sd2 | technologies:sd2 | Space Dock II PAX: this space dock and this planet count as the owner's home system. |
| `imperial.mecatol_vp` | FORBID | agenda:absol_affirmation | agendas:absol_affirmation | While the law is in play with the Custodians token, no Imperial VP for Mecatol Rex. |
| `info.peek` | FORBID | leader:naalucommander | leaders:naalucommander | M'aban: At any time: You may look at your neighbors' hands of promissory notes and the top |
| `invasion.commit_blocked` | PERMIT | unit:keleres_mech | units:keleres_mech | The committer must be able to pay for EVERY planet of this commit. |
| `invasion.commit_from_planets` | PERMIT | leader:sardakkcommander | — | F_norr: G'hom Sek'kus działa także bez statków w aktywnym systemie - inwazja otwiera |
| `invasion.deploy_commit` | PERMIT | unit:crimson_mech | units:crimson_mech | ... even if you have no units in the system: the Commit Ground Forces step opens. |
| `invasion.ground_force_types` | FORBID | unit:naalu_flagship | units:naalu_flagship | Matriarch: During an invasion in this system, you may commit fighters to planets as if they |
| `invasion.skip_bombardment` | PERMIT | effect:leaders:sardakkhero | — | — |
| `invasion.skip_bombardment` | PERMIT | effect:leaders:sardakkhero:pax | leaders:sardakkhero | — |
| `invasion.strips_planetary_shield` | PERMIT | unit:letnev_flagship | units:letnev_flagship | Arc Secundus: Other player's units in this system lose PLANETARY SHIELD. |
| `invasion.strips_planetary_shield` | PERMIT | unit:muaat_warsun2 | technologies:pws2 | Prototype War Sun II PAX: other players' units in this system lose PLANETARY SHIELD. |
| `limits.pds_unlimited` | PERMIT | agenda:defense_act | agendas:defense_act | — |
| `map.gravity_rifts` | FORBID | unit:cabal_spacedock | units:cabal_spacedock | Dimensional Tear: This system is a gravity rift; your ships do not roll for this gravity |
| `map.gravity_rifts` | FORBID | unit:cabal_spacedock2 | technologies:dt2 | Dimensional Tear: This system is a gravity rift; your ships do not roll for this gravity |
| `map.gravity_rifts` | FORBID | unit:cabal_spacedock2 | technologies:dt2 | Dimensional Tear: This system is a gravity rift; your ships do not roll for this gravity |
| `movement.alpha_beta_adjacent` | PERMIT | effect:action_cards:lost_star | — | — |
| `movement.alpha_beta_adjacent` | PERMIT | agenda:wormhole_recon | agendas:wormhole_recon | Players treat alpha wormholes as beta (and the reverse) during movement. |
| `movement.enter_asteroids` | PERMIT | technology:amd | technologies:amd | Antimass Deflectors: statki mogą wchodzić do pól asteroid i przez nie przechodzić. |
| `movement.enter_asteroids` | PERMIT | technology:amd | technologies:amd | Antimass Deflectors: statki mogą wchodzić do pól asteroid i przez nie przechodzić. |
| `movement.enter_asteroids` | PERMIT | relic:circletofthevoid | — | Circlet of the Void: ruch przez/do pól asteroid (ignorowanie efektów anomalii). |
| `movement.extra_adjacent` | FORBID | effect:action_cards:lost_star | — | Systems with alpha / beta wormholes are adjacent to each other during this action. |
| `movement.extra_adjacent` | FORBID | effect:leaders:ghostagent:link | — | The linked system is adjacent to every other system with ANY wormhole (delta, epsilon, |
| `movement.extra_adjacent` | FORBID | effect:leaders:ghostagent:pax_link | leaders:ghostagent | The hub is adjacent to every system with an INCLUDED type (and back) this action. |
| `movement.extra_adjacent` | FORBID | technology:lgf | technologies:lgf | Lazax Gate Folding: During your tactical actions, if you do not control Mecatol Rex, treat |
| `movement.extra_adjacent` | FORBID | rule:pax:promissory_notes | promissory_notes:iff | Every system with a NON-delta wormhole is adjacent to every other one - across types |
| `movement.extra_adjacent` | FORBID | effect:technologies:lgf:pax_link | technologies:lgf | During the tactical action: Mecatol Rex is adjacent to each system with your structures. |
| `movement.extra_adjacent` | FORBID | effect:technologies:scc | — | Aktywny system sąsiaduje ze wszystkimi systemami z jednostkami gracza (i odwrotnie). |
| `movement.extra_adjacent` | FORBID | effect:technologies:scc:pax | technologies:scc | For one of your units, the systems that contain your structures are adjacent (movement). |
| `movement.ignore_anomalies` | PERMIT | effect:action_cards:nav_suite | — | — |
| `movement.ignore_anomalies` | PERMIT | agenda:shared_research | agendas:shared_research | During a tactical action the active player waives anomalies with NO frontier token. |
| `movement.ignore_anomalies_keep_rift` | PERMIT | relic:circletofthevoid | relics:circletofthevoid | Circlet of the Void: Your units do not roll for gravity rifts, and you ignore the effects |
| `movement.ignore_own_command_token` | PERMIT | technology:ah | technologies:ah | The unit may leave a system that holds both the owner's structures and their token. |
| `movement.ignore_own_command_token` | PERMIT | effect:leaders:nomadhero | — | Only the flagship (and the units it transports - the move passes it as the carrier). |
| `movement.ignore_own_command_token` | PERMIT | effect:relics:dominusorb | — | — |
| `movement.into_supernova` | PERMIT | technology:mr | technologies:mr | Magmus Reactor: Your ships can move into supernovas (cel ruchu i odwrót - R_space_combat). |
| `movement.into_supernova` | PERMIT | technology:mr | technologies:mr | Magmus Reactor: Your ships can move into supernovas (cel ruchu i odwrót - R_space_combat). |
| `movement.match_highest` | PERMIT | breakthrough:letnevbt | — | Gravleash Maneuvers: During movement, your non-fighter ships' move values are equal to the |
| `movement.move_value` | MODIFY | effect:action_cards:fs1 | — | — |
| `movement.move_value` | MODIFY | effect:action_cards:fs2 | — | — |
| `movement.move_value` | MODIFY | effect:action_cards:fs3 | — | — |
| `movement.move_value` | MODIFY | effect:action_cards:fs4 | — | — |
| `movement.move_value` | MODIFY | breakthrough:cabalbt | breakthroughs:cabalbt | Apply +1 to the MOVE value of each of your ships that start their movement in The |
| `movement.move_value` | MODIFY | breakthrough:crimsonbt | breakthroughs:crimsonbt | Resonance Generator: During your tactical actions, apply +1 to the move value of each of |
| `movement.move_value` | MODIFY | unit:firmament_flagship | units:firmament_flagship | Heaven's Eye: If the active system contains units that belong to a player who has a |
| `movement.move_value` | MODIFY | technology:gd | technologies:gd | Gravity Drive: po aktywacji +1 do wartości ruchu JEDNEGO statku w tej akcji. |
| `movement.move_value` | MODIFY | technology:gd | technologies:gd | Gravity Drive PAX: +1 to one ship's move, but only while the card is ready (exhausted). |
| `movement.move_value` | MODIFY | faction:ghost | abilities:slipstream | Slipstream: During your tactical actions: Apply +1 to the move value of each of your ships |
| `movement.move_value` | MODIFY | rule:pax:promissory_notes | promissory_notes:iff | +1 for a ship that starts its movement in a system containing a wormhole. |
| `movement.move_value` | MODIFY | effect:planets:tempesta | planets:tempesta | Ionian Fuel Refinery: +1 do wartości ruchu JEDNEGO statku w tej akcji taktycznej. |
| `movement.move_value` | MODIFY | effect:relics:dominusorb:move | — | +1 move for one ship while the activation's Dominus Orb effect is in play. |
| `movement.move_value` | MODIFY | effect:technologies:as:boost | — | — |
| `movement.move_value` | MODIFY | breakthrough:winnubt | — | After you activate a system that contains a legendary planet, apply +1 to the move value of 1 |
| `movement.moves_separately` | PERMIT | unit:ghost_flagship | units:ghost_flagship | During movement, this ship may move before or after your other ships (separate fleet move; |
| `movement.nebula_ignored` | PERMIT | faction:empyrean | abilities:voidborn | Voidborn: a ship starting in a nebula keeps its move value (also outside the Movement step |
| `movement.pass_foreign_ships` | PERMIT | effect:abilities:aetherpassage:allowed | — | Only the granting Empyrean player's ships may be flown through (another rival's still |
| `movement.pass_foreign_ships` | PERMIT | agenda:absol_hyperlane | agendas:absol_hyperlane | Ships may pass through another player's ships in an empty system if THAT player allows it. |
| `movement.pass_foreign_ships` | PERMIT | effect:action_cards:silence_space | — | Przelot przez obce statki dotyczy tylko statków startujących z wybranego systemu. |
| `movement.pass_foreign_ships` | PERMIT | unit:deepwrought_flagship | units:deepwrought_flagship | D.W.S. Luminous: This ship can move through systems that contain your units, even if other |
| `movement.pass_foreign_ships` | PERMIT | effect:leaders:firmamentagent:moving | — | — |
| `movement.pass_foreign_ships` | PERMIT | technology:lwd | technologies:lwd | Light/Wave Deflector: statki mogą przechodzić przez systemy z cudzymi statkami. |
| `movement.pass_foreign_ships` | PERMIT | unit:mentak_cruiser3 | units:mentak_cruiser3 | Corsair: If the active system contains another player's non-fighter ships, this unit can |
| `movement.pass_foreign_ships` | PERMIT | effect:relics:absol_syncretone:pass | — | The Syncretone (PAX): ships may move through other players' ships this action. |
| `movement.pass_foreign_ships` | PERMIT | unit:yssaril_flagship | units:yssaril_flagship | Y'sia Y'ssrila: This ship can move through systems that contain other player's ships |
| `movement.passage_blocked` | PERMIT | technology:ah | technologies:ah | Aerie Hololattice: Other players cannot move ships through systems that contain your |
| `movement.passage_blocked` | PERMIT | technology:ah | technologies:ah | PAX block: other players cannot move ships through a system with your structures unless |
| `movement.passage_blocked` | PERMIT | leader:ghostcommander | leaders:ghostcommander | PAX Sai Seravus: game effects cannot let other players pass a system containing the |
| `movement.planet_cargo_forbidden` | FORBID | unit:arborec_mech | units:arborec_mech | Letani Behemoth PAX: when this unit is on a planet, it cannot be transported. |
| `movement.rift_extra_bonus` | PERMIT | effect:promissory_notes:crucible | — | — |
| `movement.rift_no_roll` | FORBID | unit:cabal_spacedock | units:cabal_spacedock | Dimensional Tear: This system is a gravity rift; your ships do not roll for this gravity |
| `movement.rift_no_roll` | FORBID | unit:cabal_spacedock2 | technologies:dt2 | Dimensional Tear: This system is a gravity rift; your ships do not roll for this gravity |
| `movement.rift_no_roll` | FORBID | unit:cabal_spacedock2 | technologies:dt2 | Dimensional Tear: This system is a gravity rift; your ships do not roll for this gravity |
| `movement.route_bonus` | MODIFY | agenda:absol_hyperlane | agendas:absol_hyperlane | Each empty, non-anomaly system passed THROUGH costs no movement (card text). |
| `movement.route_bonus` | MODIFY | technology:ac2 | technologies:ac2 | Advanced Carrier II PAX: +1 move when it passes through at least 2 different systems that |
| `movement.route_bonus` | MODIFY | unit:deepwrought_flagship | — | +1 per system the route passes THROUGH that contains your units (d-w-s-luminous 1). |
| `movement.route_bonus` | MODIFY | relic:stellarconverter | relics:stellarconverter | Stellar Converter (PAX): When your ships move out of or through a supernova, apply +1 to |
| `movement.ship_abilities_locked` | PERMIT | effect:leaders:mentakhero:pax_lock | leaders:mentakhero | PAX Ipswitch: the opponent cannot resolve abilities that would move ships during this |
| `movement.single_ship_value` | MODIFY | effect:leaders:saaragent | — | Wartość ruchu wybranego statku (punkt ``movement.single_ship_value``). |
| `movement.structures_transported` | PERMIT | faction:ralnel | abilities:miniaturization | Miniaturization: Your structures can be transported by any ship; this does not require or |
| `movement.through_nebula` | PERMIT | faction:empyrean | abilities:voidborn | Voidborn: Nebulae do not affect your ships' movement (a nebula may be crossed). |
| `movement.through_nebula` | PERMIT | agenda:shared_research | agendas:shared_research | — |
| `movement.through_supernova` | PERMIT | faction:muaat | abilities:gashlai_physiology | Gashlai Physiology: Your ships can move through supernovas (węzeł pośredni trasy). |
| `movement.through_supernova` | PERMIT | relic:stellarconverter | relics:stellarconverter | Stellar Converter (PAX): Your ships may ignore the effects of supernovas. |
| `movement.transport_own_cc` | PERMIT | leader:solcommander | leaders:solcommander | PAX Claire Gibson: your ships may transport INFANTRY from systems containing your command |
| `movement.unit_extra_adjacent` | FORBID | unit:nomad_flagship | units:nomad_flagship | You may treat this unit as if it were adjacent to systems that contain 1 or more of your |
| `movement.unit_extra_adjacent` | FORBID | unit:nomad_flagship2 | units:nomad_flagship2 | You may treat this unit as if it were adjacent to systems that contain 1 or more of your |
| `movement.wormhole_laws_immune` | PERMIT | faction:ghost | abilities:quantum_entanglement | Game effects cannot prevent you from using this ability (Enforced Travel Ban, Nexus |
| `movement.wormhole_laws_immune` | PERMIT | rule:pax:promissory_notes | promissory_notes:iff | "Game effects cannot prevent you from using this ability. |
| `movement.wormholes_blocked` | FORBID | agenda:nexus | agendas:nexus | — |
| `movement.wormholes_blocked` | FORBID | agenda:nexus | agendas:nexus | Alpha/beta wormholes in the nexus have no movement effect, unless the turn is ignored. |
| `movement.wormholes_blocked` | FORBID | rule:sever_token | promissory_notes:sever | Wormholes in the sever token's system - all of them (sever/2) - have no effect during |
| `movement.wormholes_blocked` | FORBID | agenda:travel_ban | agendas:travel_ban | — |
| `movement.wormholes_blocked` | FORBID | agenda:travel_ban | agendas:travel_ban | Alpha/beta wormholes have no effect in movement, unless the player ignores the law. |
| `movement.wormholes_unusable` | FORBID | faction:crimson | abilities:sundered | Sundered: You cannot use wormholes other than epsilon wormholes. |
| `neighbors.extra` | FORBID | breakthrough:keleresbt | breakthroughs:keleresbt | You are neighbors with all players that have units or control planets in or adjacent to |
| `objectives.foreign_secrets` | PERMIT | faction:firmament | abilities:plotsplots | Plots Within Plots: You can score secret objectives already scored by other players if you |
| `objectives.ignore_home_control` | PERMIT | effect:relics:thesilverflame:scoring | relics:thesilverflame | The Silver Flame (PAX): "You may score public objectives while you control a planet in a |
| `objectives.ignore_home_control` | PERMIT | faction:saar | abilities:nomadic | Nomadic: You can score objectives even if you do not control the planets in your home |
| `objectives.ignore_home_control` | PERMIT | event:wild_wild_galaxy | galactic_events:wild_wild_galaxy | Wild, Wild Galaxy: public objectives need no home-system planets (R_status_phase 1.2). |
| `objectives.relic_instead_of_score` | PERMIT | agenda:minister_antiquities | agendas:minister_antiquities | The owner may draw a relic instead of scoring a public objective. |
| `objectives.secret_limit` | MODIFY | relic:obsidian | relics:obsidian | The Obsidian: You can have 1 additional scored or unscored secret objective. |
| `objectives.secret_limit` | MODIFY | relic:obsidian | relics:obsidian | The Obsidian (PAX): 1 additional scored or unscored secret objective. |
| `objectives.secret_planets` | FORBID | leader:firmamentcommander | leaders:firmamentcommander | Captain Aroz: You may treat planets in systems that contain your ships as if you |
| `payment.commodities_as_trade_goods` | PERMIT | leader:keleresagent | leaders:keleresagent | Xander is ready and the spender is its owner or a player the owner approved. |
| `payment.commodities_as_trade_goods` | PERMIT | technology:yso | technologies:yso | Yin Spinner PAX: when you spend resources to research a technology, you may spend |
| `payment.flex_spend` | PERMIT | breakthrough:xxchabt | breakthroughs:xxchabt | Archon's Gift: You can spend influence as if it were resources. You can spend resources as if |
| `payment.planet_swap` | PERMIT | breakthrough:xxchabt | breakthroughs:xxchabt | Archon's Gift PAX, clause 1: swap a planet's resource and influence values for that |
| `payment.trade_good_value` | MODIFY | technology:mc | technologies:mc | Mirror Computing: When you spend trade goods, each trade good is worth 2 resources or |
| `payment.trade_goods_paid` | PERSISTENT | technology:l4 | technologies:l4 | L4 Disruptors PAX: after you spend 2 or more trade goods, gain 1 trade good. |
| `payment.trade_goods_spent` | PERSISTENT | leader:keleresagent | leaders:keleresagent | Commodities were just spent as trade goods: Xander is exhausted NOW, for this single |
| `planet.legendary` | PERMIT | agenda:absol_affirmation | agendas:absol_affirmation | "Mecatol Rex is a legendary planet" while the law's For is in play. |
| `planet.resource_bonus` | MODIFY | unit:bastion_spacedock | units:bastion_spacedock | 4X41C "Helios" V1: This unit's PRODUCTION value is equal to 2 more than the resource value of |
| `planet.resource_bonus` | MODIFY | technology:helios2 | technologies:helios2 | 4X41C "Helios" V2: the resource value of this planet is increased by 2. |
| `planet.resource_bonus` | MODIFY | technology:helios2 | technologies:helios2 | 4X41C "Helios" V2: the resource value of this planet is increased by 2. |
| `planet.swap_values` | FORBID | effect:technologies:htp:swap | — | — |
| `planet.swap_values` | FORBID | effect:technologies:htp:swap | technologies:htp | — |
| `production.captured_free` | PERMIT | faction:cabal | abilities:amalgamation | Amalgamation: When you produce a unit: You may return 1 captured unit of that type to |
| `production.cost` | MODIFY | effect:action_cards:war_machine | — | — |
| `production.cost` | MODIFY | technology:bio | technologies:bio | Bioplasmosis PAX: 1 less for a production connected to the home system by your units. |
| `production.cost` | MODIFY | breakthrough:ghostbt | breakthroughs:ghostbt | Reduce the combined cost of units you produce in systems that contain wormholes by 1 for each |
| `production.cost` | MODIFY | effect:leaders:winnuagent:cut | — | — |
| `production.cost` | MODIFY | technology:st | technologies:st | Sarween Tools: gdy jednostki używają PRODUCTION, łączny koszt jest niższy o 1. |
| `production.cost` | MODIFY | technology:st | technologies:st | Sarween Tools: gdy jednostki używają PRODUCTION, łączny koszt jest niższy o 1. |
| `production.finished` | PERSISTENT | agenda:absol_pax | agendas:absol_pax | A player's production window is over: the next player is asked. |
| `production.finished` | PERSISTENT | agenda:absol_spending | agendas:absol_spending | The production purchase's window is over: the same player's menu continues. |
| `production.finished` | PERSISTENT | rule:pax:promissory_notes | promissory_notes:convoys | The card-granted production window ends (produced or skipped): the reduction ends too. |
| `production.finished` | PERSISTENT | relic:sigma_forgotten | relics:sigma_forgotten | The production window just ended (produced or skipped): give the exhausted card away. |
| `production.forbids` | FORBID | faction:arborec | — | Mitosis: Your space docks cannot produce infantry (R_production). |
| `production.forbids` | FORBID | unit:arborec_mech | units:arborec_mech | Letani Behemoth PAX: cannot be produced by Space Docks (any unit that counts as one). |
| `production.forbids` | FORBID | unit:naaz_voltron | — | Game effects cannot place or produce your mechs. |
| `production.free` | PERMIT | effect:leaders:hacanhero:free | — | — |
| `production.free_cargo` | PERMIT | breakthrough:solbt | breakthroughs:solbt | Bellum Gloriosum: When you produce a ship that has capacity, you may also produce any |
| `production.free_small_units` | MODIFY | leader:cabalcommander | leaders:cabalcommander | That Which Molds Flesh: When you produce fighter or infantry units: Up to 2 of those units |
| `production.free_types` | FORBID | leader:nomadcommander | leaders:nomadcommander | Navarch Feng: When you produce: You can produce your flagship without spending resources |
| `production.gain_trade_good` | PERMIT | leader:titanscommander | leaders:titanscommander | Tungstantus: When 1 or more of your units use PRODUCTION: You may gain 1 trade good. |
| `production.planet_value` | MODIFY | technology:ah | technologies:ah | Aerie Hololattice: Each planet that contains 1 or more of your structures gains the |
| `production.planet_value` | MODIFY | technology:ah | technologies:ah | Aerie Hololattice: Each planet that contains 1 or more of your structures gains the |
| `production.system_value` | MODIFY | breakthrough:ghostbt | breakthroughs:ghostbt | Each wormhole in a system that contains your ships gains PRODUCTION 1 as if it were a unit |
| `production.system_value` | MODIFY | technology:mr | technologies:mr | Each supernova that contains 1 or more of your units gains the PRODUCTION 5 ability as if |
| `production.system_value` | MODIFY | technology:mr | technologies:mr | Each supernova that contains 1 or more of your units gains the PRODUCTION 5 ability as if |
| `production.total_value` | MODIFY | effect:action_cards:war_machine | — | — |
| `production.total_value` | MODIFY | rule:pax:promissory_notes | promissory_notes:convoys | — |
| `production.units_per_cost` | MODIFY | agenda:conscription | agendas:conscription | — |
| `production.units_per_cost` | MODIFY | agenda:conscription | agendas:conscription | While the law is For: 1 fighter or infantry for its cost instead of 2. |
| `production.value` | MODIFY | agenda:minister_industry | agendas:minister_industry | The owner's space docks have PRODUCTION +4 (the PAX dock variants included). |
| `promissory.cannot_receive` | FORBID | agenda:absol_pax | agendas:absol_pax | While the law is "For", a player cannot RECEIVE their own colour's Ceasefire in a deal. |
| `promissory.cannot_receive` | FORBID | faction:mahact | — | Hubris: Other players cannot give you their "Alliance" promissory notes. |
| `retreat.anywhere` | PERMIT | technology:det | — | Dark Energy Tap: statki mogą wycofać się do sąsiedniego systemu bez cudzych jednostek. |
| `space_cannon.borrowed` | FORBID | unit:ralnel_destroyer | units:ralnel_destroyer | Linkship I: This unit can use the SPACE CANNON ability of one of your structures in its |
| `space_cannon.borrowed` | FORBID | unit:ralnel_destroyer2 | technologies:linkship2 | Linkship II: This unit can use the SPACE CANNON ability of one of your structures in its |
| `space_cannon.defense_immune` | PERMIT | technology:l4 | technologies:l4 | L4 Disruptors: During an invasion, units cannot use SPACE CANNON against your units. |
| `space_cannon.extra_dice` | MODIFY | leader:argentcommander | leaders:argentcommander | — |
| `space_cannon.extra_dice` | MODIFY | leader:argentcommander | leaders:argentcommander | — |
| `space_cannon.extra_dice` | MODIFY | effect:promissory_notes:ambuscade:die | — | — |
| `space_cannon.extra_dice` | MODIFY | technology:ps | technologies:ps | Plasma Scoring: 1 z jednostek używających SPACE CANNON rzuca 1 dodatkową kością. |
| `space_cannon.extra_dice` | MODIFY | technology:ps | technologies:ps | — |
| `space_cannon.granted` | FORBID | relic:lightrailordnance | relics:lightrailordnance | Lightrail Ordnance: Your space docks gain SPACE CANNON 5 (x2). You may use your space |
| `space_cannon.granted` | FORBID | relic:lightrailordnance | relics:lightrailordnance | Lightrail Ordnance (PAX): Your space docks gain SPACE CANNON 5 (x2). You may use your space |
| `space_cannon.offense_immune` | PERMIT | effect:action_cards:solar_flare | — | — |
| `space_cannon.offense_immune` | PERMIT | unit:argent_flagship | units:argent_flagship | Quetzecoatl: Other players cannot use space cannon against your ships in this system. |
| `space_cannon.offense_immune` | PERMIT | effect:leaders:firmamentagent:moving | — | Space Cannon cannot touch the ships that MOVED, not the whole fleet: a ship of the mover |
| `space_cannon.pds_disabled` | PERMIT | effect:action_cards:disable | — | — |
| `space_cannon.remote` | PERMIT | leader:argentcommander | leaders:argentcommander | PAX Trrakan: your units in systems that contain your command tokens and are adjacent to |
| `space_cannon.roll_modifier` | MODIFY | technology:amd | technologies:amd | Antimass Deflectors: -1 do wyniku kości Space Cannon rzucanych przeciw jego jednostkom. |
| `space_cannon.roll_modifier` | MODIFY | technology:amd | technologies:amd | Antimass Deflectors: -1 do wyniku kości Space Cannon rzucanych przeciw jego jednostkom. |
| `space_cannon.shooter_modifier` | MODIFY | technology:md | technologies:md | Magen PAX: +1 to the owner's Space Cannon rolls against units in the same system. |
| `speaker.cannot_take` | FORBID | agenda:absol_limits | agendas:absol_limits | — |
| `speaker.cannot_take` | FORBID | agenda:censure | agendas:censure | — |
| `status.action_cards` | MODIFY | rule:breakthroughs:titansbt:coexistence | breakthroughs:titansbt | Slumberstate Computing: During the status phase, for each player you are coexisting with, |
| `status.action_cards` | MODIFY | technology:nm | technologies:nm | Neural Motivator: w fazie statusu gracz dobiera 2 karty akcji zamiast 1. |
| `status.action_cards` | MODIFY | technology:nm | technologies:nm | Neural Motivator: w fazie statusu gracz dobiera 2 karty akcji zamiast 1. |
| `status.command_tokens` | MODIFY | technology:hm | technologies:hm | Hyper Metabolism: w fazie statusu gracz zdobywa 3 żetony dowodzenia zamiast 2. |
| `status.command_tokens` | MODIFY | faction:sol | abilities:versatile | Versatile: When you gain command tokens during the status phase: Gain 1 additional command |
| `strategy.give_chosen_card` | PERMIT | agenda:checks | agendas:checks | — |
| `strategy.give_chosen_card` | PERMIT | agenda:checks | agendas:checks | — |
| `strategy.secondary_as_primary` | PERMIT | faction:jolnar | abilities:brilliant | Brilliant: When you spend a command token to resolve the secondary ability of the |
| `strategy.secondary_as_primary` | PERMIT | faction:obsidian | genericcards:enervate | Enervate: for "Leadership," you can perform the primary ability instead. |
| `strategy.secondary_as_primary` | PERMIT | faction:obsidian | genericcards:enervate | Enervate: for "Leadership," you can perform the primary ability instead. |
| `strategy.secondary_free` | PERMIT | faction:hacan | abilities:master_of_trade | Masters of Trade: You do not have to spend a command token to resolve the secondary |
| `strategy.secondary_free` | PERMIT | agenda:minister_antiquities | agendas:minister_antiquities | — |
| `strategy.secondary_free` | PERMIT | agenda:minister_commerce | agendas:minister_commerce | — |
| `strategy.secondary_free` | PERMIT | agenda:minister_exploration | agendas:minister_exploration | — |
| `strategy.secondary_free` | PERMIT | agenda:minister_industry | agendas:minister_industry | — |
| `strategy.secondary_free` | PERMIT | agenda:minister_peace | agendas:minister_peace | — |
| `strategy.secondary_free` | PERMIT | agenda:minister_policy | agendas:minister_policy | — |
| `strategy.secondary_free` | PERMIT | agenda:minister_sciences | agendas:minister_sciences | — |
| `strategy.secondary_free` | PERMIT | agenda:minister_war | agendas:minister_war | — |
| `strategy.secondary_free` | PERMIT | faction:obsidian | genericcards:enervate | Enervate: You can perform the secondary abilities of the puppeted player's strategy cards |
| `strategy.secondary_free` | PERMIT | faction:obsidian | genericcards:enervate | Enervate: You can perform the secondary abilities of the puppeted player's strategy cards |
| `strategy.secondary_free` | PERMIT | breakthrough:xxchabt | breakthroughs:xxchabt | Archon's Gift PAX, clause 2: while your units coexist on a planet another player controls, |
| `structures.pds_as_mech` | PERMIT | unit:titans_mech | units:titans_mech | Hecatoncheires: DEPLOY: When you would place a PDS on a planet, you may place 1 mech and |
| `system.action_wormholes` | FORBID | effect:leaders:ghostagent:pax_link | leaders:ghostagent | Adds the included types and marks the excluded ones with a leading ``-`` (board_graph). |
| `system.action_wormholes` | FORBID | technology:lgf | technologies:lgf | "treat its system as if it has both an α and β wormhole" - the system counts as containing |
| `tactical.activate_own_token` | PERMIT | leader:mahactcommander | leaders:mahactcommander | Il Na Viroset: During your tactical actions: you can activate systems that contain your |
| `tactical.activate_own_token_normal` | FORBID | relic:absol_luxarchtreatise | relics:absol_luxarchtreatise | — |
| `tactical.activation_blocked` | PERMIT | technology:cm | technologies:cm | Other players cannot activate asteroid fields that contain 1 or more of your ships. |
| `tactical.activation_blocked` | PERMIT | unit:keleres_flagship | units:keleres_flagship | A player who cannot spend 2 influence cannot activate the system (artemiris 1). |
| `technology.assimilator_protected` | PERMIT | leader:bastioncommander | leaders:bastioncommander | Nip and Tuck: The Nekro Virus cannot place assimilator tokens on your components (tokens |
| `technology.captured_skip` | PERMIT | faction:cabal | abilities:riftmeld | Riftmeld: When you research a unit upgrade technology: You may return 1 captured unit of |
| `technology.cost_discounts` | FORBID | rule:deepwrought:any_player | leaders:deepwroughtcommander | Aello: When another player spends resources to research a technology: That player may |
| `technology.free_prerequisite_ignores` | MODIFY | faction:jolnar | abilities:analytical | Analytical: When you research a technology that is not a unit upgrade technology: You may |
| `technology.free_prerequisite_ignores` | MODIFY | rule:pax:promissory_notes | promissory_notes:fires | All missing prerequisite symbols of the war sun unit upgrade are ignored. |
| `technology.free_prerequisite_ignores` | MODIFY | agenda:prophecy | agendas:prophecy | The owner ignores the prerequisites of fighter unit upgrade technologies. |
| `technology.free_prerequisite_ignores` | MODIFY | agenda:schematics | agendas:schematics | — |
| `technology.free_prerequisite_ignores` | MODIFY | agenda:schematics | agendas:schematics | Every player ignores the prerequisites of unit upgrades of the elected technology's type. |
| `technology.ignore_prerequisite` | FORBID | relic:prophetstears | relics:prophetstears | — |
| `technology.ignore_prerequisite` | FORBID | relic:prophetstears | relics:prophetstears | — |
| `technology.ignore_prerequisite_passive` | PERMIT | relic:prophetstears | relics:prophetstears | The PAX "ignore 1 prerequisite" is a passive: the relic is never exhausted by it. |
| `technology.infantry_skip` | PERMIT | leader:yincommander | leaders:yincommander | Brother Omar Ω: When you research a tech owned by another player, you may return 1 of your |
| `technology.paid_ignore_all` | FORBID | technology:is | technologies:is | Inheritance Systems: You may exhaust this card and spend 2 resources when you research a |
| `technology.paid_ignore_all` | FORBID | technology:is | technologies:is | Inheritance Systems: You may exhaust this card and spend 2 resources when you research a |
| `technology.prerequisite_multiplier` | MODIFY | agenda:revolution | agendas:revolution | "Double the prerequisites on all technologies" while the For law is in play. |
| `technology.ready_cost` | MODIFY | technology:hm | technologies:hm | Hyper Metabolism PAX: during the action phase the card is readied only for 2 influence. |
| `technology.research_replaced` | PERMIT | faction:nekro | abilities:propagation | Propagation: You cannot research technology. When you would research a technology: Gain 3 |
| `technology.specialty_pays` | PERMIT | breakthrough:jolnarbt | breakthroughs:jolnarbt | Specialist Compounds: When you research technology using the 'Technology' strategy card, |
| `technology.specialty_without_exhaust` | PERMIT | technology:pa | — | Psychoarchaeology: specjalności technologii działają bez wyczerpywania planet, także |
| `technology.specialty_without_exhaust` | PERMIT | technology:pa | technologies:pa | Psychoarchaeology: specjalności technologii działają bez wyczerpywania planet, także |
| `technology.strategy_card_free` | PERMIT | agenda:minister_sciences | agendas:minister_sciences | — |
| `technology.strategy_card_free` | PERMIT | agenda:minister_sciences | agendas:minister_sciences | — |
| `technology.synergy_all` | PERMIT | relic:quantumcore | — | The Quantumcore: You have SYNERGY for all technology types. |
| `technology.virtual_prerequisites` | MODIFY | technology:absol_techquantumcore | technologies:absol_techquantumcore | Quantumcore (PAX): one technology that is both red and yellow (C_relics/quantumcore/2). |
| `technology.virtual_prerequisites` | MODIFY | leader:yincommander | leaders:yincommander | Brother Omar Ω: This card satisfies a green technology prerequisite. |
| `transaction.action_cards` | PERMIT | faction:hacan | abilities:arbiters | Arbiters: When you are negotiating a transaction, action cards can be exchanged as part of |
| `transaction.any_player` | PERMIT | promissory:convoys | — | While this card is in your play area, you may negotiate transactions with players who are |
| `transaction.any_player` | PERMIT | faction:hacan | abilities:guild_ships | Guild Ships: You can negotiate transactions with players who are not your neighbor. |
| `transaction.any_player` | PERMIT | rule:space_stations | — | Two station controllers trade without being neighbours (notes/8, 8.1). |
| `transaction.extra_items` | PERMIT | effect:action_cards:blackmarketdealing | — | — |
| `transaction.planets` | FORBID | unit:hacan_mech | units:hacan_mech | Pride of Kenara: This planet's card may be traded as part of a transaction; if you do, move |
| `transaction.tradable_relics` | FORBID | relic:thesilverflame | relics:thesilverflame | „The Silver Flame may be exchanged as part of a transaction” - bez Black Market Dealings. |
| `transaction.tradable_relics` | FORBID | relic:thesilverflame | relics:thesilverflame | The Silver Flame (PAX): "The Silver Flame may be exchanged as part of a transaction" - |
| `turn.action_started` | PERSISTENT | effect:action_cards:extremeduress | — | Pierwsza akcja celu: strategiczna = bez kary; inna = karty, TG i tajne cele dla gracza. |
| `turn.actions` | MODIFY | effect:action_cards:master_plan | — | — |
| `turn.actions` | MODIFY | effect:agendas:minister_war:action | agendas:minister_war | — |
| `turn.actions` | MODIFY | technology:fl | technologies:fl | Fleet Logistics: w swojej turze fazy akcji gracz wykonuje 2 akcje zamiast 1. |
| `turn.actions` | MODIFY | technology:fl | technologies:fl | Fleet Logistics: w swojej turze fazy akcji gracz wykonuje 2 akcje zamiast 1. |
| `turn.actions` | MODIFY | effect:leaders:kelerescommander:actions | leaders:kelerescommander | — |
| `unit.immunity` | PERMIT | relic:absol_plenaryorbital | relics:absol_plenaryorbital | Plenary Orbital (PAX): this unit cannot be affected by an opponent's action cards or an |
| `unit.immunity` | PERMIT | relic:absol_tyrantslament | relics:absol_tyrantslament | Tyrant's Lament (PAX): not affected by action cards, anomalies, or the owner's own faction |
| `unit_ability.remote` | PERMIT | leader:argentcommander | leaders:argentcommander | PAX Trrakan: your units in systems that contain your command tokens and are adjacent to |
| `units.abilities_lost` | PERMIT | unit:crimson_flagship | units:crimson_flagship | Quietus: While this unit is in a system that contains an active breach, other players' |
| `units.destroyed_in` | FORBID | rule:sundered_home | abilities:sundered | Sundered: Other players' units that move or are placed into your home system are destroyed. |
| `units.floating_structure` | PERMIT | unit:saar_spacedock | units:saar_spacedock | This unit is placed in the space area instead of on a planet. This unit can move and |
| `units.floating_structure` | PERMIT | unit:saar_spacedock2 | technologies:ffac2 | This unit is placed in the space area instead of on a planet. This unit can move and |
| `units.floating_structure` | PERMIT | unit:saar_spacedock2 | technologies:ffac2 | This unit is placed in the space area instead of on a planet. This unit can move and |
| `units.ground_force_structures` | FORBID | unit:arborec_mech | units:arborec_mech | Letani Behemoth PAX: treated as both a structure and a ground force (F_ul.md:42-46). |
| `units.ground_moves_as_ship` | PERMIT | unit:naaz_voltron | — | Statek: rusza się sam (Move 3), liczy się do puli floty (eidolon-maximum 1). |
| `units.place_forbidden` | FORBID | unit:naaz_voltron | — | Game effects cannot place or produce your mechs (nigdy dwa Eidolon Maximum - 4). |
| `units.structure_ground_forces` | FORBID | unit:titans_pds | units:titans_pds | Hel-Titan I/II: This unit is treated as both a structure and a ground force. It cannot be |
| `units.structure_ground_forces` | FORBID | unit:titans_pds2 | technologies:ht2 | Hel-Titan I/II: This unit is treated as both a structure and a ground force. It cannot be |
| `units.sustain_lost` | FORBID | agenda:schematics | agendas:schematics | — |
| `units.sustain_lost` | FORBID | agenda:schematics | agendas:schematics | The elected unit upgrade loses SUSTAIN DAMAGE while the law is in play. |
| `units.zone_abilities_lost` | PERMIT | faction:ralnel | abilities:miniaturization | Miniaturization: While your structures are in the space area, they cannot use their unit |

Available hook points (`POINT_*` constants in `core/rules_hooks.py`):

- `action_cards.forbidden`
- `action_cards.skimmed`
- `action_cards.canceller`
- `action_cards.resolves`
- `action_cards.sabotage_immune`
- `turn.action_started`
- `adjacency.cut_for_player`
- `adjacency.extra_for_player`
- `agenda.cannot_vote`
- `agenda.votes_by_planet_count`
- `agenda.required_outcome`
- `agenda.single_vote`
- `agenda.voided`
- `agenda.votes_per_planet`
- `agenda.vote_first`
- `agenda.vote_modifier`
- `agenda.vote_unblockable`
- `board.linked_wormholes`
- `board.unit_wormholes`
- `bombardment.cancel_hits`
- `bombardment.extra_dice`
- `bombardment.forbidden_traits`
- `bombardment.granted_hits_on`
- `bombardment.ground_units`
- `bombardment.ignores_planetary_shield`
- `bombardment.prevention_immune`
- `bombardment.roll_modifier`
- `bombardment.empty_planets`
- `breaches.tokens`
- `breakthrough.fracture_no_roll`
- `speaker.cannot_take`
- `capacity.bonus`
- `capacity.cargo_exempt`
- `capacity.system_bonus`
- `capture.destroyed`
- `coexistence.ocean_cards`
- `combat.ability_hit_immune`
- `combat.afb_all_ships`
- `combat.afb_extra_dice`
- `combat.afb_granted`
- `combat.afb_infantry_kill`
- `combat.afb_raid`
- `combat.bonus_dice`
- `combat.champion`
- `combat.direct_hit_immune`
- `combat.extra_dice`
- `combat.extra_hits`
- `combat.granted_sustain`
- `combat.hits_to_non_fighters`
- `combat.hit_multiplier`
- `combat.hit_shields`
- `combat.natural_extra_hits`
- `combat.planetary_shield_sustain`
- `combat.reroll_misses`
- `combat.reroll_plus_one`
- `combat.roll_modifier`
- `combat.round_repairs`
- `combat.single_unit_bonus`
- `combat.space_ground_variant`
- `combat.sustain_cancels`
- `combat.sustain_denied`
- `economy.commodity_value`
- `control.structures_replaced`
- `custodians.free`
- `dice.adjust_result`
- `elimination.has_production`
- `exploration.extra_draw`
- `exploration.planet_cost`
- `fleet_pool.capacity`
- `fleet_pool.fighters_overflow`
- `fleet_pool.fighters_per_ship`
- `fleet_pool.token_cap`
- `fleet_pool.unlimited`
- `galvanize.tokens`
- `hand_limit.action_cards`
- `hand_limit.unlimited`
- `home.treated_planets`
- `imperial.mecatol_vp`
- `info.peek`
- `invasion.commit_blocked`
- `invasion.commit_from_planets`
- `invasion.deploy_commit`
- `invasion.ground_force_types`
- `invasion.skip_bombardment`
- `map.gravity_rifts`
- `movement.alpha_beta_adjacent`
- `movement.enter_asteroids`
- `movement.extra_adjacent`
- `movement.ignore_anomalies`
- `movement.ignore_anomalies_keep_rift`
- `movement.ignore_own_command_token`
- `movement.into_supernova`
- `movement.match_highest`
- `movement.moves_separately`
- `movement.move_value`
- `movement.nebula_ignored`
- `movement.passage_blocked`
- `movement.pass_foreign_ships`
- `movement.planet_cargo_forbidden`
- `movement.rift_extra_bonus`
- `movement.rift_no_roll`
- `movement.route_bonus`
- `movement.ship_abilities_locked`
- `movement.single_ship_value`
- `movement.structures_transported`
- `movement.through_nebula`
- `movement.through_supernova`
- `movement.transport_own_cc`
- `movement.unit_extra_adjacent`
- `movement.wormholes_blocked`
- `movement.wormholes_unusable`
- `movement.wormhole_laws_immune`
- `neighbors.extra`
- `objectives.foreign_secrets`
- `objectives.ignore_home_control`
- `objectives.secret_planets`
- `payment.commodities_as_trade_goods`
- `payment.flex_spend`
- `payment.planet_swap`
- `payment.trade_goods_paid`
- `payment.trade_goods_spent`
- `payment.trade_good_value`
- `space_cannon.pds_disabled`
- `limits.pds_unlimited`
- `agenda.planets_ready_limit`
- `planet.legendary`
- `planet.resource_bonus`
- `planet.swap_values`
- `production.captured_free`
- `production.cost`
- `production.finished`
- `production.forbids`
- `production.free`
- `production.free_cargo`
- `production.free_small_units`
- `production.free_types`
- `production.gain_trade_good`
- `production.planet_value`
- `production.system_value`
- `production.total_value`
- `production.units_per_cost`
- `production.value`
- `promissory.cannot_receive`
- `retreat.anywhere`
- `combat.roll_vs_player`
- `objectives.secret_limit`
- `space_cannon.borrowed`
- `space_cannon.defense_immune`
- `space_cannon.extra_dice`
- `space_cannon.granted`
- `space_cannon.offense_immune`
- `space_cannon.remote`
- `space_cannon.roll_modifier`
- `space_cannon.shooter_modifier`
- `status.action_cards`
- `status.command_tokens`
- `strategy.give_chosen_card`
- `strategy.secondary_as_primary`
- `strategy.secondary_free`
- `command_tokens.strategy_from_reinforcements`
- `invasion.strips_planetary_shield`
- `structures.pds_as_mech`
- `system.action_wormholes`
- `tactical.activate_own_token`
- `tactical.activate_own_token_normal`
- `tactical.activation_blocked`
- `technology.assimilator_protected`
- `technology.captured_skip`
- `technology.cost_discounts`
- `technology.free_prerequisite_ignores`
- `technology.ignore_prerequisite`
- `technology.ignore_prerequisite_passive`
- `technology.infantry_skip`
- `technology.paid_ignore_all`
- `technology.prerequisite_multiplier`
- `technology.ready_cost`
- `technology.research_replaced`
- `technology.strategy_card_free`
- `technology.specialty_without_exhaust`
- `technology.specialty_pays`
- `technology.synergy_all`
- `technology.virtual_prerequisites`
- `transaction.action_cards`
- `transaction.any_player`
- `transaction.extra_items`
- `transaction.planets`
- `transaction.tradable_relics`
- `turn.actions`
- `units.destroyed_in`
- `units.abilities_lost`
- `unit_ability.remote`
- `units.floating_structure`
- `units.ground_force_structures`
- `units.ground_moves_as_ship`
- `unit.immunity`
- `units.place_forbidden`
- `units.structure_ground_forces`
- `units.sustain_lost`
- `units.zone_abilities_lost`
