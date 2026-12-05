# Card texts: editorial notes and broken names (T-0088)

Date: 2026-12-05. Status: awaiting the user's per-card decision; **no card text has been changed**.

Scope of the list: every `[Note …]` occurrence and every broken card name in the card texts that the
frontend can render, found in `frontend/src/entities/data/*.ts` and cross-checked against `assets/data/**`.
`assets/enabled_sources.json` and `assets/config/pax.json` decided the *Enabled* / *PAX* columns.

## Where the texts live

- `assets/data/**` is the engine catalog read by `StaticDataRegistry`. It contains **no** `[Note …]` strings
  (grep over `assets/data`: 0 hits). The notes are frontend-only.
- `frontend/src/entities/data/actionCards.ts` and `agendas.ts` are generated from
  `assets/data/action_cards` and `assets/data/agendas` by `scripts/sync_card_texts.py`. The script strips
  `[Note …]` only for its comparison (`_NOTE`), so notes already present survive a sync; it never removes them.
- The other eleven files (`abilities`, `breakthroughs`, `explorations`, `leaders`, `planets`,
  `promissoryNotes`, `publicObjectives`, `relics`, `secretObjectives`, `tech`, `units`) are hand-maintained
  copies of an older AsyncTI4 export. Nothing regenerates them from `assets/`.
- Consequence: the cleanup edits the TS copies. For the broken names the same placeholder is also in
  `assets/`, so that is the place to fix first; a generated copy must not be the only file touched.

## Counts

- **120 occurrences**: 117 `[Note …]` + 3 broken names.
- Classes: **101 clarification**, **9 chatter**, **6 rules-change**, **4 typo-or-format**.
- Reachability: **48** in sources enabled by `assets/enabled_sources.json` (base, pok, codex4, thunders_edge), **4** in PAX-only sources (absol), **68** in disabled sources.
- PAX: **3** notes sit on cards selected into PAX (`absol_spending`, `absol_emelpar`, `absol_luxarchtreatise`). No Black Spectrum card carries a note.
- Broken names: all three are on enabled `pok` cards (`nekroc4r`, `nekroc4y`, `nekroagent`).

## How rows were classified

- `chatter` — bot/Async implementation status or meta commentary, no card rule. Proposed: drop.
- `clarification` — explains timing, targeting or an edge case of the printed text. Proposed: move to a
  ruling and drop from the card popup.
- `rules-change` — the note itself asserts wording, numbers or behaviour different from the printed card
  (Async errata, designer ruling, bot-only timing). Proposed: move to a ruling and verify against the
  asset/engine before dropping.
- `typo-or-format` — spelling, abbreviation, bracket or placeholder defect. Proposed: fix.

No TI4 rule was inferred from memory: each class follows the note's own wording and, where available,
the matching asset text.

## Cards by file

### abilities.ts (9)

| # | Line | Card id | Name | Source | Enabled | PAX | Field | Note / broken text | Class | Proposed action |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 919 | `diplomats` | Diplomats | ds | no | no | windowEffect | [Note: this can be used during other players actions as well as your own] | clarification | Move to a ruling, drop from card text. |
| 2 | 955 | `the_lady_and_the_lord` | The Lady & The Lord | ds | no | no | permanentEffect | [Note: In async, this ability has been changed to bestowing the Lady, with the Lord being the default flagship. This only affects franken] | rules-change | Async-only variant; move to a ruling, drop from card text. |
| 3 | 1198 | `plague_reservoir` | Plague Reservoir | ds | no | no | permanentEffect | [Note: designer intent seems to be that during invasion should refer to immediately after the space cannon defense window (this is the same as when ground combat normally starts)] | clarification | Move to a ruling, drop from card text. |
| 4 | 1494 | `binding_debts` | Binding Debts | ds | no | no | permanentEffect | [Note: when you have this ability, you cannot use normal debt, as this ability utilizes the bot's debt system. Track normal debt manually if at all.] | chatter | Drop from card text. |
| 5 | 1552 | `corporate_entity` | Corporate Entity | ds | no | no | permanentEffect | [Note: they still count towards strengthen bonds and betray a friend, as they are promissory notes] | clarification | Move to a ruling, drop from card text. |
| 6 | 1684 | `tempest_squads` | Tempest Squads | ds | no | no | permanentEffect | [Note: think of this as sort of like a mild Sardakk hero] | chatter | Drop from card text. |
| 7 | 1709 | `living_metals` | Living Metals | ds | no | no | permanentEffect | [Note: protects against ixthian] | clarification | Move to a ruling, drop from card text. |
| 8 | 1781 | `thwart` | Thwart (2 Dishonor) | ds | no | no | permanentEffect | [Note: not automated, have your neighbors subtract with /player stats] | chatter | Drop from card text. |
| 9 | 1797 | `scourge` | Scourge (8 Dishonor) | ds | no | no | permanentEffect | [Note: even ones in other players hands/play areas] | clarification | Move to a ruling, drop from card text. |

### actionCards.ts (36)

| # | Line | Card id | Name | Source | Enabled | PAX | Field | Note / broken text | Class | Proposed action |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 429 | `boarding_party` | Boarding Party | action_deck_2 | no | no | text | [Note: If the unit is a ground force or structure that the other player is treating as a ship, you cannot place that unit.] | clarification | Move to a ruling, drop from card text. |
| 2 | 440 | `boarding_torpedoes` | Boarding Torpedoes | action_deck_2_old | no | no | text | [Note: SUSTAIN DAMAGE is before the assignment of hits. If the unit is a ground force or structure that the other player is treating as a ship, you cannot place that unit.] | clarification | Move to a ruling, drop from card text. |
| 3 | 772 | `corruption_acd2` | Corruption | action_deck_2_old | no | no | text | [Note: You cannot play this card if you would not otherwise be eligible to pass.] | clarification | Move to a ruling, drop from card text. |
| 4 | 854 | `cripple` | Cripple Defenses | base | yes | no | text | [Note: You can play this on a planet with 0 PDS] | clarification | Move to a ruling, drop from card text. |
| 5 | 895 | `cryypter_dp1` | Diplomatic Pressure | voices_of_the_council | no | no | text | [Note: one player cannot play multiple of these on another player in the same agenda] | clarification | Move to a ruling, drop from card text. |
| 6 | 905 | `cryypter_dp2` | Diplomatic Pressure | voices_of_the_council | no | no | text | [Note: one player cannot play multiple of these on another player in the same agenda] | clarification | Move to a ruling, drop from card text. |
| 7 | 915 | `cryypter_dp3` | Diplomatic Pressure | voices_of_the_council | no | no | text | [Note: one player cannot play multiple of these on another player in the same agenda] | clarification | Move to a ruling, drop from card text. |
| 8 | 925 | `cryypter_dp4` | Diplomatic Pressure | voices_of_the_council | no | no | text | [Note: one player cannot play multiple of these on another player in the same agenda] | clarification | Move to a ruling, drop from card text. |
| 9 | 955 | `custodian_support` | Custodian Support | action_deck_2_old | no | no | text | [Note: You cannot play this card if you would not otherwise be eligible to pass.] | clarification | Move to a ruling, drop from card text. |
| 10 | 1246 | `diplomatic_pressure_ds` | Diplomatic Pressure | ds | no | no | text | [Note: one player cannot play multiple of these on another player in the same agenda] | clarification | Move to a ruling, drop from card text. |
| 11 | 1500 | `early_voting` | Early Voting | action_deck_2_old | no | no | text | [Note: This ability works like Argent Zeal. Argent votes before the chosen player.] | clarification | Move to a ruling, drop from card text. |
| 12 | 1521 | `economic_initiative` | Economic Initiative | base | yes | no | text | [Note: You can play this even if you control 0 cultural planets.] | clarification | Move to a ruling, drop from card text. |
| 13 | 1531 | `efficiency_initiative` | Efficiency Initiative | action_deck_2 | no | no | text | [Note: These trade goods are available to be spent during this PRODUCTION.] | clarification | Move to a ruling, drop from card text. |
| 14 | 1606 | `espionage` | Espionage | action_deck_2 | no | no | text | [Note: Their choice. If they have no secrets, they must show you their action cards.] | clarification | Move to a ruling, drop from card text. |
| 15 | 1787 | `firing_solution_` | Continuous Barrage | action_deck_2_old | no | no | text | [Note: This AFB still only targets fighters.] | clarification | Move to a ruling, drop from card text. |
| 16 | 1914 | `freedom_fighters` | Freedom Fighters | action_deck_2 | no | no | text | [Note: These infantry cannot be targeted by PDS.] | clarification | Move to a ruling, drop from card text. |
| 17 | 2064 | `grand_operation` | Grand Operation | action_deck_2_old | no | no | text | [Note: You can transport ground forces during this movement.] | clarification | Move to a ruling, drop from card text. |
| 18 | 2105 | `heist` | Heist | action_deck_2 | no | no | text | [Note: This is any combination of, e.g. 1 trade good and 1 fragment.] | clarification | Move to a ruling, drop from card text. |
| 19 | 2210 | `industrial_initiative` | Industrial Initiative | base | yes | no | text | [Note: This can be played even if you have 0 industrial planets] | clarification | Move to a ruling, drop from card text. |
| 20 | 2315 | `ixthian_gift` | Ixthian Gift | action_deck_2 | no | no | text | [Note: This does not trigger PDS.] | clarification | Move to a ruling, drop from card text. |
| 21 | 2415 | `lucky` | Lucky Shot | base | yes | no | text | [Note: You cannot destroy your own units. You cannot play this card to no effect.] | clarification | Move to a ruling, drop from card text. |
| 22 | 2809 | `miraculous_escape` | Miraculous Escape | action_deck_2 | no | no | text | [Note: Combat hits are assigned simultaneously, and thus excess hits will not destroy this ship.] | clarification | Move to a ruling, drop from card text. |
| 23 | 3137 | `pi_lucky` | Lucky Shot | project_pi | no | no | text | [Note: This card cannot be played to no effect] | clarification | Move to a ruling, drop from card text. |
| 24 | 3232 | `plague` | Plague | base | yes | no | text | [Note: You can target a planet with 0 infantry] | clarification | Move to a ruling, drop from card text. |
| 25 | 3734 | `reparations` | Reparations | base | yes | no | text | [Note: This can be played even if all the opponents planets are exhausted. If any are unexhausted, you must exhaust one though.] | clarification | Move to a ruling, drop from card text. |
| 26 | 3764 | `reveal_prototype` | Reveal Prototype | pok | yes | no | text | [Note: Unless you are Nekro, you still need to meet the prerequisites of the technology before you can research it. Nekro just gets command tokens from this card, no technology.] | clarification | Move to a ruling, drop from card text. |
| 27 | 3775 | `reveal_prototype2` | Reveal Prototype | pok | yes | no | text | [Note: Unless you are Nekro, you still need to meet the prerequisites of the technology before you can research it.] | clarification | Move to a ruling, drop from card text. |
| 28 | 3786 | `reveal_prototype3` | Reveal Prototype | pok | yes | no | text | [Note: Unless you are Nekro, you still need to meet the prerequisites of the technology before you can research it.] | clarification | Move to a ruling, drop from card text. |
| 29 | 3797 | `reveal_prototype4` | Reveal Prototype | pok | yes | no | text | [Note: Unless you are Nekro, you still need to meet the prerequisites of the technology before you can research it.] | clarification | Move to a ruling, drop from card text. |
| 30 | 4099 | `seize` | Seize Artifact | pok | yes | no | text | [Note the neighbor requirement.] | clarification | Move to a ruling, drop from card text. |
| 31 | 4491 | `smuggler_routes` | Smuggler Routes | action_deck_2 | no | no | text | [Note: You can transport units during this movement.] | clarification | Move to a ruling, drop from card text. |
| 32 | 4501 | `smuggler_routes_acd2` | Smuggler Routes | action_deck_2_old | no | no | text | [Note: You can transport units during this movement.] | clarification | Move to a ruling, drop from card text. |
| 33 | 4653 | `strategic_withdrawal` | Strategic Withdrawal | action_deck_2_old | no | no | text | [Note: 'Into' specifically refers to a destination system, not systems you move 'through'.] | clarification | Move to a ruling, drop from card text. |
| 34 | 4683 | `tactical` | Tactical Bombardment | base | yes | no (replaced by `bsp_tactical_bombardment`) | text | [Note, this does not have to result in any planets being exhausted] | clarification | Move to a ruling, drop from card text. |
| 35 | 4838 | `unstable` | Unstable Planet | base | yes | no | text | [Note: You can use this on an exhausted planet and still kill the infantry. Also note the planet does not need to contain infantry. No targetting your own planet though] | clarification | Move to a ruling, drop from card text. |
| 36 | 4870 | `uprising` | Uprising | base | yes | no | text | [Note: You cannot use this on an exhausted planet.] | clarification | Move to a ruling, drop from card text. |

### agendas.ts (4)

| # | Line | Card id | Name | Source | Enabled | PAX | Field | Note / broken text | Class | Proposed action |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 627 | `absol_spending` | Discretionary Spending | absol | PAX only | yes (own id) | text1 | [Note: You cannot explore the same planet multiple times] | clarification | Move to a ruling, drop from card text. |
| 2 | 3211 | `little_omega_redistribution` | Colonial Redistribution ω | little_omega | no | no | text1 | [Note: You always choose another player, even if you are the only one with the fewest victory points.] | clarification | Move to a ruling, drop from card text. |
| 3 | 4357 | `travel_ban` | Enforced Travel Ban | base | yes | no (replaced by `absol_travelban`) | text1 | [Note: this only affects normal wormhole adjacency. Creuss agent, other agenda laws, and the _Lost Star Chart_ action card will overrule this.] | clarification | Move to a ruling, drop from card text. |
| 4 | 4414 | `wormhole_recon` | Wormhole Reconstruction | base | yes | no (replaced by `absol_recon`) | text1 | [Note that this will essentially overrule any effect of the Enforced Travel Ban agenda] | clarification | Move to a ruling, drop from card text. |

### breakthroughs.ts (2)

| # | Line | Card id | Name | Source | Enabled | PAX | Field | Note / broken text | Class | Proposed action |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 110 | `deepwroughtbt` | Visionaria Select | thunders_edge | yes | no | text | [Note: the 3tg cost cannot be reduced by the deepwrought commander.] | clarification | Move to a ruling, drop from card text. |
| 2 | 388 | `naazbt` | Absolute Synergy | thunders_edge | yes | no | text | [Note: this unit can be direct hit while fighting on the ground or in space.] | clarification | Move to a ruling, drop from card text. |

### explorations.ts (1)

| # | Line | Card id | Name | Source | Enabled | PAX | Field | Note / broken text | Class | Proposed action |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 703 | `fowplus_wave` | Gravity Wave | fowplus | no | no | text | [Note: Infantry will not survive.] | clarification | Move to a ruling, drop from card text. |

### leaders.ts (15)

| # | Line | Card id | Name | Source | Enabled | PAX | Field | Note / broken text | Class | Proposed action |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 97 | `crimsonagent` | Ahk Ravin | thunders_edge | yes | no | abilityText | [Note: async has decided that a swap is likely to be a move and thus will obey anomaly movement restrictions.] | rules-change | Move to a ruling; verify asset/engine; drop from card text. |
| 2 | 565 | `nekroagent` | Nekro Malleon | pok | yes | no | tfTitle | tfTitle: _ERROR_ERROR_ERROR_ERROR_ | typo-or-format | Restore the real name at the asset source (frontend copy then mirrors it). |
| 3 | 596 | `nomadagentmercer` | Field Marshal Mercer | pok | yes | no | abilityText | [Note: The timing window of this agent should probably be end of tactical action, not end of turn. The bot treats it as such, and it is more consistent with the rules] | rules-change | Move to a ruling; verify asset/engine; drop from card text. |
| 4 | 721 | `yinagent` | Brother Milor | pok | yes | no | abilityWindow | [Note: "during combat" is wording from the latest version of this agent] | clarification | Move to a ruling, drop from card text. |
| 5 | 877 | `mahactcommander` | Il Na Viroset | pok | yes | no | abilityText | [Note, this is not really a tactical action and does not trigger any on activation effects. It's really a component action in effect, and the bot treats it as such. You can find it under component actions] | rules-change | Move to a ruling; verify asset/engine; drop from card text. |
| 6 | 1079 | `argenthero` | Mirik Aun Sissiri | pok | yes | no | abilityText | [Note: This can move/carry ground forces and fighters up to capacity, but cannot land them] | clarification | Move to a ruling, drop from card text. |
| 7 | 1218 | `l1z1xhero` | The Helmsman | pok | yes | no | abilityText | [Note: This can move/carry ground forces and fighters up to capacity, but cannot land them] | clarification | Move to a ruling, drop from card text. |
| 8 | 2748 | `nivynagent` | Suldhan Wraeg | ds | no | no | abilityText | [Note: Mech and flagship powers are not unit abilities] | clarification | Move to a ruling, drop from card text. |
| 9 | 2930 | `atokeraagent` | Magruda | ds | no | no | abilityText | [Note: not automated in the bot yet. You can add votes with the modify votes button before final submission, and ready planet and exhaust agent with slash commands] | chatter | Drop from card text. |
| 10 | 3191 | `khraskcommander` | Hkot Tokal | ds | no | no | abilityText | [Note: this occurs even if you control all planets in the system] | clarification | Move to a ruling, drop from card text. |
| 11 | 3202 | `mirvedacommander` | Assault Machina | ds | no | no | abilityWindow | [Note: any movement, not only the movement step] | clarification | Move to a ruling, drop from card text. |
| 12 | 3204 | `mirvedacommander` | Assault Machina | ds | no | no | abilityText | [Note: not reliant on the first half of this ability] | clarification | Move to a ruling, drop from card text. |
| 13 | 3245 | `nivyncommander` | Thussad Krath | ds | no | no | unlockCondition | [Note, different means different types of anomaly, i.e. cannot be unlockeed via 2 asteroid fields] | clarification | Move to a ruling, drop from card text. |
| 14 | 3940 | `belkoseahero` | Spike | ds | no | no | abilityText | [Note: this hero does not purge] | clarification | Move to a ruling, drop from card text. |
| 15 | 5121 | `researchagent` | Research Genome | twilights_fall | no | no | abilityWindow | [Note: in async, play this before starting the splice] | chatter | Drop from card text. |

### planets.ts (2)

| # | Line | Card id | Name | Source | Enabled | PAX | Field | Note / broken text | Class | Proposed action |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 2725 | `domna` | Domna | uncharted_space | no | no | legendaryAbilityText | [Note: Place means ignore all anomaly restrictions. Transport is not possible with placing] | clarification | Move to a ruling, drop from card text. |
| 2 | 3013 | `echo` | Echo | uncharted_space | no | no | legendaryAbilityText | [Note: only 1 frontier token can be in a system at any time] | clarification | Move to a ruling, drop from card text. |

### promissoryNotes.ts (2)

| # | Line | Card id | Name | Source | Enabled | PAX | Field | Note / broken text | Class | Proposed action |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 248 | `crucible` | Crucible | pok | yes | no | text | [Note: This promissory note will only ever add +1 movement total, regardless of how many gravity rifts you pass through] | clarification | Move to a ruling, drop from card text. |
| 2 | 577 | `dspnqhet` | Alloy Shipments | ds | no | no | text | [Note: this means that sustain damage cannot be used against these hits.] | clarification | Move to a ruling, drop from card text. |

### publicObjectives.ts (3)

| # | Line | Card id | Name | Source | Enabled | PAX | Field | Note / broken text | Class | Proposed action |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 123 | `control_borderlands` | Control the Borderlands | pok | yes | no | text | [Note: Mallice and the Fracture count as on the edge] | clarification | Move to a ruling, drop from card text. |
| 2 | 179 | `distant_lands` | Rule Distant Lands | pok | yes | no | text | [Note: The two planets need to be next to or in TWO seperate players HS.] | typo-or-format | Fix 'seperate'/'HS' and move the clarification to a ruling. |
| 3 | 795 | `outer_rim` | Populate the Outer Rim | pok | yes | no | text | [Note: Mallice and the Fracture count as on the edge] | clarification | Move to a ruling, drop from card text. |

### relics.ts (9)

| # | Line | Card id | Name | Source | Enabled | PAX | Field | Note / broken text | Class | Proposed action |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 40 | `absol_emelpar` | Scepter of Emelpar | absol | PAX only | yes (own id) | text | [Note: You can still use the ACTION if this card is exhausted] | clarification | Move to a ruling, drop from card text. |
| 2 | 70 | `absol_luxarchtreatise` | Luxarch Treatise | absol | PAX only | yes (own id) | text | [Note: still costs a command token] | clarification | Move to a ruling, drop from card text. |
| 3 | 352 | `circletofthevoid` | Circlet of the Void | codex4 | yes | no | text | [Note: you must have an available DET token in order to use this action. It cannot just be a stall] | clarification | Move to a ruling, drop from card text. |
| 4 | 697 | `stellarconverter` | Stellar Converter | pok | yes | no | text | [Note: You cannot choose a planet that you control] | clarification | Move to a ruling, drop from card text. |
| 5 | 706 | `superweaponavailyn` | Superweapon Availyn | ds | no | no | text | [Note: You must be participating in the combat] | clarification | Move to a ruling, drop from card text. |
| 6 | 713 | `superweaponcaled` | Superweapon Caled | ds | no | no | text | [Note: You must be participating in the combat. Cannot hit its own system. Treats hyperlanes as empties for purposes of line drawing.] | clarification | Move to a ruling, drop from card text. |
| 7 | 720 | `superweaponglatison` | Superweapon Glatison | ds | no | no | text | [Note: the AFB is not automated] | chatter | Drop from card text. |
| 8 | 762 | `thesilverflame` | The Silver Flame | thunders_edge | yes | no | text | [Note: Per Dane, you can score become a martyr off of this, and Saar can still score public objectives] | clarification | Move to a ruling, drop from card text. |
| 9 | 777 | `throne_of_the_false_emperor` | Forgotten Throne | ds | no | no | text | [Note, this does not enable you to score the same secret twice, or to have more than 3 scored secrets] | clarification | Move to a ruling, drop from card text. |

### secretObjectives.ts (14)

| # | Line | Card id | Name | Source | Enabled | PAX | Field | Note / broken text | Class | Proposed action |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 67 | `baf` | Betray a Friend | pok | yes | no | text | [Note: In your play area is not the same as in your hand. Only Alliances, Supports, and some faction specific notes will go into the play area. Terraform counts for this.] | clarification | Move to a ruling, drop from card text. |
| 2 | 75 | `bam` | Become a Martyr | pok | yes | no | text | [Note: If you would also lose shard of the throne, shard is lost before you can score this] | clarification | Move to a ruling, drop from card text. |
| 3 | 83 | `btgk` | Become the Gatekeeper | base | yes | no | text | [Note: this can be fulfilled with just 1 system if it has both types of wormholes] | clarification | Move to a ruling, drop from card text. |
| 4 | 91 | `btv` | Brave the Void | pok | yes | no | text | [Note: only 1 objective can be scored during or after each combat] | clarification | Move to a ruling, drop from card text. |
| 5 | 635 | `dsat_little_omega` | Defy Space and Time ω | little_omega | no | no | text | [Note: This does not require you to have ships in 3 systems, if the systems contain multiple wormholes.] | clarification | Move to a ruling, drop from card text. |
| 6 | 651 | `dtgs` | Destroy Their Greatest Ship | base | yes | no | text | [Note: only 1 objective can be scored during or after each combat] | clarification | Move to a ruling, drop from card text. |
| 7 | 659 | `dts` | Darken the Skies | pok | yes | no | text | [Note: only 1 objective can be scored during or after each combat] | clarification | Move to a ruling, drop from card text. |
| 8 | 675 | `dyp` | Demonstrate Your Power | pok | yes | no | text | [Note: can be scored even if the opponent uses skilled retreat. Also note that only 1 objective can be scored during or after each combat] | clarification | Move to a ruling, drop from card text. |
| 9 | 811 | `fwp` | Fight with Precision | pok | yes | no | text | [Note: only 1 objective can be scored during or after each combat] | clarification | Move to a ruling, drop from card text. |
| 10 | 1091 | `pem` | Produce en Masse | pok | yes | no | text | [Note: PRODUCTION value is not related to the value or number of ships in the system. PRODUCTION value is how much you could produce if you activated that system; it's represented by a gear icon number in async.] | clarification | Move to a ruling, drop from card text. |
| 11 | 1212 | `sar` | Spark a Rebellion | base | yes | no | text | [Note: only 1 objective can be scored during or after each combat] | clarification | Move to a ruling, drop from card text. |
| 12 | 1228 | `sb` | Strengthen Bonds | pok | yes | no | text | [Note: In your play area is not the same as in your hand. Only Alliances, Supports, and some faction specific notes will go into the play area. Titans PN counts for this. Shares a name with an async podcast] | clarification | Move to a ruling, drop from card text. |
| 13 | 1428 | `uam_little_omega` | Unveil a Masterpiece ω | little_omega | no | no | text | [Note: Your flagship must be in the system at the end of the combat.] | clarification | Move to a ruling, drop from card text. |
| 14 | 1436 | `uf` | Unveil Flagship | base | yes | no | text | [Note: only 1 objective can be scored during or after each combat] | clarification | Move to a ruling, drop from card text. |

### tech.ts (10)

| # | Line | Card id | Name | Source | Enabled | PAX | Field | Note / broken text | Class | Proposed action |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 638 | `absol_sar` | Self-Assembly Routines | absol | PAX only | no | text | [Note: think of mechs as now similar to fighters and infantry, buy 2 for the price of 1] | clarification | Move to a ruling, drop from card text. |
| 2 | 1518 | `da` | Duranium Armor | base | yes | no | text | [Note: this only occurs after the normal assign hits step in a combat round, which occurs after both sides roll combat dice. It occurs even if the opponent rolled no hits.] | clarification | Move to a ruling, drop from card text. |
| 3 | 1595 | `dsatoky` | Modular Designs | ds | no | no | text | [Note: not currently automated by the bot] | chatter | Drop from card text. |
| 4 | 1762 | `dsdihmy` | Impressment Programs | ds | no | no | text | [Note: this cannot produce ships if enemy ships are present] | clarification | Move to a ruling, drop from card text. |
| 5 | 1954 | `dskolly` | Seeker Drones | ds | no | no | text | [Note the neighbor requirement] | clarification | Move to a ruling, drop from card text. |
| 6 | 2072 | `dsmirvpds` | Gauss Cannon II | ds | no | no | text | [Note: this unit cannot fire into adjacent systems by itself. Needs Mirveda commander. Also note that if it is alone and an enemy ship moves into its space, it will be blockaded and die before it can shoot PDS.] | clarification | Move to a ruling, drop from card text. |
| 7 | 2137 | `dsnivymf` | Voidflare Warden II | ds | no | no | text | [Note: this system refers to the system the mech is in. It does not refer to the active system] | clarification | Move to a ruling, drop from card text. |
| 8 | 3319 | `nekroc4r` | ???\_ERROR\_ERROR\_??? | pok | yes | no | name | name: ???\_ERROR\_ERROR\_??? | typo-or-format | Restore the real name at the asset source (frontend copy then mirrors it). |
| 9 | 3331 | `nekroc4y` | ???\_NULL\_REFERENCE\_??? | pok | yes | no | name | name: ???\_NULL\_REFERENCE\_??? | typo-or-format | Restore the real name at the asset source (frontend copy then mirrors it). |
| 10 | 4997 | `tf-tcs` | Temporal Command Suite | twilights_fall | no | no | text | [Note: Cost changed from 3 influence to 1 CC, to combat infinite loops and with Dane's assent.) | rules-change | Change is already in the asset text; drop the note and record the rationale in a ruling. |

### units.ts (13)

| # | Line | Card id | Name | Source | Enabled | PAX | Field | Note / broken text | Class | Proposed action |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 1016 | `atokera_flagship` | Kohi | ds | no | no | ability | [Note: not currently implemented by the bot] | chatter | Drop from card text. |
| 2 | 2266 | `dihmohn_flagship` | Maximus | ds | no | no | ability | [Note: this cannot produce ships if enemy ships are present] | clarification | Move to a ruling, drop from card text. |
| 3 | 2935 | `ghost_mech` | Icarus Drive | pok | yes | no | ability | [Note: this system refers to the system the mech is in. It does not refer to the active system] | clarification | Move to a ruling, drop from card text. |
| 4 | 3487 | `kjalengard_carrier` | Star Dragon I | ds | no | no | ability | [Note: This does not ignore Gravity Rifts Rolls/non-movement-effects!] | clarification | Move to a ruling, drop from card text. |
| 5 | 3507 | `kjalengard_carrier2` | Star Dragon II | ds | no | no | ability | [Note: This does not ignore Gravity Rifts Rolls/non-movement-effects] | clarification | Move to a ruling, drop from card text. |
| 6 | 3631 | `kolume_flagship` | Halberd | ds | no | no | ability | [Note: this means you cannot use sustain damage on them] | clarification | Move to a ruling, drop from card text. |
| 7 | 3910 | `lanefir_mech` | Troubadour | ds | no | no | ability | [Note: Treated as a component action in the bot, despite not entirely being one] | chatter | Drop from card text. |
| 8 | 5110 | `mirveda_pds` | Gauss Cannon I | ds | no | no | ability | [Note that if this unit is alone and an enemy ship moves into its space, it will be blockaded and die before it can shoot PDS.] | clarification | Move to a ruling, drop from card text. |
| 9 | 5133 | `mirveda_pds2` | Gauss Cannon II | ds | no | no | ability | [Note: this unit cannot fire into adjacent systems by itself. Needs Mirveda commander. Also note that if it is alone and an enemy ship moves into its space, it will be blockaded and die before it can shoot PDS.] | clarification | Move to a ruling, drop from card text. |
| 10 | 7293 | `qhet_flagship` | Khage | ds | no | no | ability | [Note: this means that sustain damage cannot be used to take one of these hits. Not in space combat or bombardment.] | clarification | Move to a ruling, drop from card text. |
| 11 | 9936 | `tf-yinclone` | Yin Clone | twilights_fall | no | no | ability | [Note: abilities that remove and then place will not trigger this ability.] | clarification | Move to a ruling, drop from card text. |
| 12 | 9951 | `tf-yssarilinfantry` | Guild Agents | twilights_fall | no | no | ability | [Note: in async, and with Dane's assent, this ability was modified to trigger only once per action] | rules-change | Asset already says 'Once per action'; drop the note. |
| 13 | 10175 | `tnelis_mech` | Daedalon | ds | no | no | ability | [Note: can DEPLOY 1 mech for each destroyer that moves] | clarification | Move to a ruling, drop from card text. |

## Findings

1. **Notes are frontend-only.** `assets/data/**` is clean, so a cleanup edits the TS copies. Regenerating
   `actionCards.ts`/`agendas.ts` with `scripts/sync_card_texts.py` would not remove a note either: the
   script ignores notes when comparing and leaves matching text untouched. The follow-up must strip them
   explicitly (or the sync must learn to drop `[Note …]`).
2. **The two `???` technology names are broken at the source, not only in the frontend.**
   `assets/data/technologies/pok.json` has the same `???\_ERROR\_ERROR\_???` / `???\_NULL\_REFERENCE\_???`,
   with placeholder `shortName` values (`Error\nError`, `Null\nRef'rence`) and image URLs
   (`error_error.jpg`, `null_ref.jpg`). The real names are not recoverable from the data, so this needs a
   user/rules decision; the frontend copy then mirrors the asset.
3. **A third broken name was not in the audit list.** `frontend/src/entities/data/leaders.ts:565` renders
   `tfTitle: "_ERROR_ERROR_ERROR_ERROR_"` for `nekroagent` (Nekro Malleon). The same placeholder is in
   `assets/data/leaders/pok.json` (`tfTitle`) and `assets/data/leaders/tk_nova_genomes.json` (`title`).
4. **`tf-tcs` (Temporal Command Suite) combines a rules change with a format defect.** The note has no
   closing `]` and ends with `.)`; it says the cost changed from 3 influence to 1 command token. The asset
   text already says "spend 1 command token from any pool", so the engine data carries the change and the
   note is rationale, not card text.
5. **`tf-yssarilinfantry` (Guild Agents)** has the same pattern: the note says the ability was modified to
   trigger only once per action, and the asset ability already starts with "Once per action". The note is
   redundant.
6. **Several frontend card texts are stale relative to the asset, independently of the note.** After
   stripping the note and matching by source, 12 cards differ beyond punctuation, for example
   `boarding_party` ("matching ship" vs asset "damaged ship of that type"), `espionage`, `miraculous_escape`,
   `mirvedacommander` (frontend lacks the second half), `dspnqhet` (frontend lacks the return clause) and all
   three `superweapon*` relics. Cleaning the note is not enough for those cards; a text re-sync is a separate
   decision.
7. **PAX is not note-free.** Three selected PAX cards carry notes (`absol_spending`, `absol_emelpar`,
   `absol_luxarchtreatise`), and `absol_sar` (PAX-only source, not selected into the PAX catalog) carries a
   fourth. All four are clarification/chatter; no Black Spectrum card has one.
8. **Two spelling/abbreviation defects are inside notes, not card text.** `distant_lands` writes "seperate"
   and "HS" (home system); the asset text itself is clean.
9. `leaders.ts` has one entry with two notes (`mirvedacommander`), which is why 117 note lines come from 116
   cards.

## Proposed follow-up order

1. Broken names: fix the asset placeholders and mirror them in the frontend copy (needs real names).
2. Drop the 9 chatter notes (no rules content).
3. Move the 101 clarifications to rulings, then drop them from the popups; batch by category is mechanical
   but large, so it deserves its own ticket.
4. Resolve the 6 rules-change rows one by one: a ruling entry, an asset/engine check, then drop.
5. Fix the 4 typo/format rows.

## Open question

Approve the per-card actions in the tables above. The cleanup itself is a follow-up ticket after the
user's answer; until then no card text changes.
