# PAX 1.1 Objectives

Our own rulings for the PAX 1.1 objective decks: 31 public objectives and 21 secret objectives, all Black
Spectrum (`assets/config/pax.json` `cards.public_objectives` and `cards.secret_objectives`; texts from the
Black Spectrum Beta 0.1 update, user decision 2026-12-16). They apply only in a PAX game
(`decks.content_set == "pax-1.1"`); an official game never reads them. Authority inside a PAX game: the PAX
card text in `assets/` first, then this file, then `docs/rules_tirules/`, then `docs/rules/R<NN>.md` (`R41.md`
holds our objective rules, `R67.md` = PAX, §67.5 holds the user decisions).

Classes: **[A]** an official ruling carried over (the PAX card keeps the official text, or changes only
numbers or adds a clause that does not touch the point); **[B]** an analogy to an official ruling for a
component that works the same way; **[C?]** a proposed ruling for an interaction nobody ruled on, **not in
force** until reviewed, so it is not coded; **[C]** a reading that the card text or a recorded decision in a
ticket settles; **[U]** a user decision. Every point cites a resolvable `src`.

Every PAX objective follows its Black Spectrum Beta 0.1 text (T-0647, T-0649, T-0650): 20 public objectives are
rewritten, 11 change only their numbers, and all 21 secret objectives are rewritten. Each PAX entry keeps its
official id and replaces that card in place. The "may be scored again" decision and the Checks and Balances
ledger live in `docs/rules_pax/C_agendas.md`; this file never repeats them.

## Objectives (general)

- [C] A replaced objective scores by its PAX text only: progress, threshold and payment come from the PAX card, and the official condition never runs.
  src: rules R67.md §67.8; ticket T-0108; ticket T-0109
- [C] "Non-home" means every player's home system, an eliminated player's included; "your home system" excludes only the scoring player's home.
  src: user 2026-12-08; ticket T-0108; rules R41.md §41.5
- [C] A system in The Fracture never counts for a card that says "non-Fracture" or "outside of The Fracture", although The Fracture lies at the edge of the board; every other card treats it as an ordinary system.
  src: ticket T-0108; tirules R_fracture.md#Notes
- [U] A planet that Space Dock II treats as home still counts as outside the player's home system when scoring, because the treatment is the player's choice.
  src: rules R67.md §67.7; user 2026-12-05
- [A] The Tyrant's Lament is not a flagship but an untyped ship, so objectives that name a flagship never count it and the relic cannot satisfy them.
  src: absol-faq Tyrant's Lament; card units/tyrantslament
- [U] An objective that compares you with "each of 2 of your neighbors" or with "the combined total of 2 of your
  neighbors" cannot be scored with fewer than 2 neighbors (U4, user decision 2026-12-16).
  src: rules R67.md §67.5; ticket T-0648; user 2026-12-16
- [U] A system that must not contain other players' units is disqualified by any unit of another player in that
  system: ships, ground forces, structures or coexisting units. Neutral units follow point 3 of Populate the
  Outer Rim (P20, user decision 2026-12-16).
  src: rules R67.md §67.5; ticket T-0649; user 2026-12-16

## Adapt New Strategies

- [A] A Valefar Assimilator technology counts while it copies another player's faction technology.
  src: card secret_objectives/bsp_ans; tirules C_objectives.md#Adapt New Strategies
- [C] Each planet's specialty must match the printed colour of one of the player's faction technologies, and a copied technology keeps the colour of the card it copies.
  src: card secret_objectives/bsp_ans; ticket T-0109
- [C] Unit upgrade technologies have no colour, so they never match a planet's specialty.
  src: card secret_objectives/bsp_ans; ticket T-0109

## Amass Wealth

- [A] All official rulings apply unchanged: the influence, resources and trade goods are spent during the status phase, and trade goods may pay as influence or resources.
  src: card public_objectives/bsp_amass_wealth; tirules C_objectives.md#Amass Wealth

## Become a Legend

PAX 1.0 ruling dropped (PAX 1.1, 2026-12-16, P20): the beta 0.1 text requires that the system contain no other
players' units, so two players can no longer count the same system.

- [A] One unit in a system is enough, and a ship, a ground force or a structure all qualify.
  src: card public_objectives/bsp_become_legend; tirules C_objectives.md#Become a Legend
- [C] Dropped in PAX 1.1 (2026-12-16): two players may count the same system, one through a ship and the other
  through a ground force or structure. The beta 0.1 text forbids other players' units in the system.
  src: card public_objectives/bsp_become_legend; tirules C_objectives.md#Become a Legend; ticket T-0648
- [A] A system that holds both a legendary planet and an anomaly counts once, and Mirage or Nano-Forge inside an anomaly adds no second system.
  src: card public_objectives/bsp_become_legend; tirules C_objectives.md#Become a Legend
- [A] A system containing a Vuil'raith Dimensional Tear is an anomaly.
  src: card public_objectives/bsp_become_legend; tirules C_objectives.md#Become a Legend
- [C] Mecatol Rex no longer counts, and the system must lie outside every player's home system.
  src: card public_objectives/bsp_become_legend; ticket T-0108
- [C] While Affirmation of Divine Right is For, Mecatol Rex is a legendary planet, so its system counts like any other non-home system that holds a legendary planet.
  src: card public_objectives/bsp_become_legend; card agendas/absol_affirmation; ticket T-0126
- [U] A system counts only when it holds none of another player's units (ships, ground forces, structures,
  coexisting units); the card asks for 5 non-home systems that contain legendary planets or anomalies.
  src: card public_objectives/bsp_become_legend; rules R67.md §67.5; ticket T-0649; user 2026-12-16

## Become the Gatekeeper

Official rulings dropped: the ruling that a ship in the wormhole nexus, or in any system with both wormholes, qualifies on its own, because the PAX card needs two different systems.

- [A] Ground forces and structures do not count; only ships do.
  src: card secret_objectives/bsp_btgk; tirules C_objectives.md#Become the Gatekeeper
- [A] Creuss Quantum Entanglement only makes the alpha and beta systems adjacent, so a player still needs ships in both.
  src: card secret_objectives/bsp_btgk; tirules C_objectives.md#Become the Gatekeeper
- [C] The alpha system and the beta system must be different, so ships only in the wormhole nexus, which holds both wormholes, do not qualify.
  src: card secret_objectives/bsp_btgk

## Brave the Void

- [A] A system that contains a Vuil'raith Dimensional Tear is an anomaly.
  src: card secret_objectives/bsp_btv; tirules C_objectives.md#Brave the Void
- [C] Only a won space combat against a player counts, and the winner needs 3 or more ground forces in the space area.
  src: card secret_objectives/bsp_btv; ticket T-0109; rules R41.md §41.x
- [C] A neutral force is not a player, so a combat against neutral units does not count.
  src: card secret_objectives/bsp_btv; ticket T-0109

## Centralize Galactic Trade

- [A] All official rulings apply unchanged: the trade goods are spent during the status phase.
  src: card public_objectives/bsp_centralize_trade; tirules C_objectives.md#Centralize Galactic Trade

## Command an Armada

- [C] The single system must lie outside every player's home system, an eliminated player's included.
  src: card public_objectives/bsp_command_armada; ticket T-0108

## Control the Borderlands

PAX 1.0 text changed (PAX 1.1, 2026-12-16, P20): the card now asks for 6 non-Fracture systems, the system must
contain no other players' units, and the player's own home system counts.

- [A] One unit is enough and a ship, a ground force or a structure all count.
  src: card public_objectives/bsp_control_borderlands; tirules C_objectives.md#Control the Borderlands
- [A] The units may stand in another player's home system, the Creuss Gate is not a home system, and the Wormhole Nexus and the Creuss home system both lie on the edge of the board.
  src: card public_objectives/bsp_control_borderlands; tirules C_objectives.md#Control the Borderlands
- [A] An edge touching a hyperlane tile does not put the system on the edge, and in the seven- and eight-player alternate setups only the designated Ring 3 tiles and home systems are on the edge.
  src: card public_objectives/bsp_control_borderlands; tirules C_objectives.md#Control the Borderlands
- [C] A system in The Fracture does not count, because the card names non-Fracture systems.
  src: card public_objectives/bsp_control_borderlands; ticket T-0108
- [C] The card asks for 6 non-Fracture systems.
  src: card public_objectives/bsp_control_borderlands; ticket T-0649; user 2026-12-16
- [U] A system counts only when it holds none of another player's units (ships, ground forces, structures,
  coexisting units).
  src: card public_objectives/bsp_control_borderlands; rules R67.md §67.5; ticket T-0649; user 2026-12-16
- [U] The player's own home system counts.
  src: card public_objectives/bsp_control_borderlands; rules R67.md §67.5; ticket T-0649; user 2026-12-16

## Demonstrate Your Power

Official rulings dropped: the rulings that a player need not win the combat, and that scoring after Skilled Retreat works, because the PAX card requires the win.

- [A] Units that are ships only for the duration of a space combat count, such as The Alastor and the Z-Grav Eidolon mechs.
  src: card secret_objectives/bsp_dyp; tirules C_objectives.md#Demonstrate Your Power
- [C] The player must win a space combat against a player and have 5 or more non-fighter ships in the active system at the end of it.
  src: card secret_objectives/bsp_dyp; ticket T-0109; rules R41.md §41.x
- [C] A player scores at most one objective during or after each combat: two objectives met in one combat are both offered, and scoring one closes the other.
  src: card secret_objectives/bsp_dyp; rules R41.md §41.5

## Develop Weaponry

Official rulings dropped: the official card counts unit upgrade technologies, and the PAX card counts ships, so the Nekro duplicate-upgrade ruling has nothing to apply to.

- [U] A player needs at least 2 neighbours, each with strictly fewer non-fighter ships on the board than the player (U4 confirms this reading, user decision 2026-12-16).
  src: card public_objectives/bsp_develop; ticket T-0108; ticket T-0648; user 2026-12-16
- [C] "On the game board" counts the player's non-fighter ships in every system, the home system included.
  src: card public_objectives/bsp_develop

## Dictate Policy

Official rulings dropped: the "three laws already in play at the start of the agenda phase" clause and the Deadly Plot case, because the PAX card needs a resolved For outcome.

- [A] The card is scored after the law resolves and before any rider action cards resolve.
  src: card secret_objectives/bsp_dp; tirules C_objectives.md#Dictate Policy
- [C] Only a For outcome of a law counts, and the law must be the third or a later law in play.
  src: card secret_objectives/bsp_dp; ticket T-0109
- [C] No offer is made at the start of the agenda phase.
  src: card secret_objectives/bsp_dp; ticket T-0109

## Diversify Research

- [C] The specialty planet is a fourth planet, different from the three trait planets.
  src: card public_objectives/bsp_diversify; ticket T-0108
- [C] The planets must be controlled and readied, so a coexisting player cannot exhaust the planet, and ocean and relic pseudo-planets never count.
  src: card public_objectives/bsp_diversify; ticket T-0108; tirules R_coexistence.md#Notes; rules R62.md §62.26
- [C] A planet keeps every trait it has, from the planet and from its attachments.
  src: card public_objectives/bsp_diversify; ticket T-0108
- [C] The payment exhausts exactly those 4 planets, and a choice that does not fit the card is refused.
  src: ticket T-0108; rules R41.md §41.5

## Engineer a Marvel

PAX 1.0 ruling rewritten (PAX 1.1, 2026-12-16, U4/P21): the card now compares each player's flagships and war
suns near Mecatol Rex or another player's home system with 2 neighbors.

- [C] For each player count that player's flagships and war suns in systems adjacent to Mecatol Rex or to
  another player's home system; an eliminated player's home still counts.
  src: card public_objectives/bsp_engineer_marvel; ticket T-0108; ticket T-0649; user 2026-12-16
- [U] The player needs a strictly higher count than each of 2 neighbors; a tie with a neighbor is not enough and
  fewer than 2 neighbors is not scorable (U4).
  src: card public_objectives/bsp_engineer_marvel; rules R67.md §67.5; ticket T-0649; user 2026-12-16

## Erect a Monument

- [A] All official rulings apply unchanged: the resources are spent during the status phase, and trade goods may pay as resources.
  src: card public_objectives/bsp_monument; tirules C_objectives.md#Erect a Monument

## Establish Hegemony

- [A] With the right attachments a single planet may meet the requirement.
  src: card secret_objectives/bsp_eh; tirules C_objectives.md#Establish Hegemony
- [A] The Xxcha Archon's Gift breakthrough does not apply; only the planets' influence values count.
  src: card secret_objectives/bsp_eh; tirules C_objectives.md#Establish Hegemony
- [U] "Outside of your home system" excludes only the scoring player's home, so another player's home planets count.
  src: card secret_objectives/bsp_eh; user 2026-12-08; ticket T-0109

## Expand Borders

- [U] Only the scoring player's own home system and The Fracture are excluded; another player's home planets count.
  src: card public_objectives/bsp_expand_borders; user 2026-12-08; ticket T-0108; user 2026-12-05
- [C] A planet card with no board position, such as Custodia Vigilia, counts for this card: it lies in no system, so it is outside The Fracture and outside the home system.
  src: card public_objectives/bsp_expand_borders; tirules F_keleres.md#Custodia Vigilia (Legendary Planet); ticket T-0109

## Explore Deep Space

- [A] One unit is enough, and a system whose only planet was destroyed by the Stellar Converter counts as containing no planets.
  src: card public_objectives/bsp_deep_space; tirules C_objectives.md#Explore Deep Space
- [C] A system in The Fracture does not count.
  src: card public_objectives/bsp_deep_space; ticket T-0108

## Foster Cohesion

- [A] The Hacan Guild Ships ability does not make a player neighbours with all other players.
  src: card secret_objectives/bsp_fc; tirules C_objectives.md#Foster Cohesion
- [A] A player with units or a planet in an alpha system is a neighbour of a player with units or a planet in a beta system.
  src: card secret_objectives/bsp_fc; tirules C_objectives.md#Foster Cohesion
- [C] "All other players" excludes eliminated players.
  src: card secret_objectives/bsp_fc; ticket T-0109
- [C] The two required neighbours must not be neighbours of each other.
  src: card secret_objectives/bsp_fc

## Found a Golden Age

- [A] All official rulings apply unchanged: the resources are spent during the status phase, and trade goods may pay as resources.
  src: card public_objectives/bsp_golden_age; tirules C_objectives.md#Found a Golden Age

## Fuel the War Machine

- [C] A second space dock in the same system adds no further system, and the three systems must be pairwise non-adjacent.
  src: card secret_objectives/bsp_fwm; ticket T-0109

## Galvanize the People

- [A] The tokens are spent during the status phase, and an effect that triggers on a spent command token triggers once for each token.
  src: card public_objectives/bsp_galvanize; tirules C_objectives.md#Galvanize the People
- [C] The PAX card raises the count to 8, so the Muaat commander Magmus gains one trade good for each strategy-pool token among those 8.
  src: card public_objectives/bsp_galvanize; rules R41.md §41.5

## Gather a Mighty Fleet

- [U] Only the scoring player's own home system is excluded, so a dreadnought in another player's home system counts.
  src: card secret_objectives/bsp_gamf; user 2026-12-08; ticket T-0109

## Hoard Raw Materials

- [A] With the right attachments a single planet may meet the requirement.
  src: card secret_objectives/bsp_hrm; tirules C_objectives.md#Hoard Raw Materials
- [A] The Xxcha Archon's Gift breakthrough does not apply; only the planets' resource values count.
  src: card secret_objectives/bsp_hrm; tirules C_objectives.md#Hoard Raw Materials
- [U] "Outside of your home system" excludes only the scoring player's home, so another player's home planets count.
  src: card secret_objectives/bsp_hrm; user 2026-12-08; ticket T-0109

## Hold Vast Reserves

- [A] All official rulings apply unchanged: the influence, resources and trade goods are spent during the status phase, and trade goods may pay as influence or resources.
  src: card public_objectives/bsp_vast_reserves; tirules C_objectives.md#Hold Vast Reserves

## Intimidate Council

- [A] Ships in the Mecatol Rex system are irrelevant, and ground forces and structures do not count.
  src: card public_objectives/bsp_intimidate; tirules C_objectives.md#Intimidate Council
- [C] A system in The Fracture does not count.
  src: card public_objectives/bsp_intimidate; ticket T-0108
- [C] The card asks for ships in 3 non-Fracture systems that are adjacent to Mecatol Rex.
  src: card public_objectives/bsp_intimidate; ticket T-0647; user 2026-12-16

## Lead From the Front

- [A] The tokens are spent during the status phase, and an effect that triggers on a spent command token triggers once for each token.
  src: card public_objectives/bsp_lead; tirules C_objectives.md#Lead From the Front
- [C] The PAX count is 4 tokens.
  src: card public_objectives/bsp_lead; rules R41.md §41.5

## Learn the Secrets of the Cosmos

- [A] The three systems may sit around one system or apart, and ground forces and structures do not count.
  src: card secret_objectives/bsp_lsc; tirules C_objectives.md#Learn the Secrets of the Cosmos
- [A] Ships inside an anomaly are irrelevant unless that system is also adjacent to another anomaly.
  src: card secret_objectives/bsp_lsc; tirules C_objectives.md#Learn the Secrets of the Cosmos
- [A] A system containing a Vuil'raith Dimensional Tear is an anomaly.
  src: card secret_objectives/bsp_lsc; tirules C_objectives.md#Learn the Secrets of the Cosmos
- [C] The three anomalies must be different, one matched to each system.
  src: card secret_objectives/bsp_lsc

## Make History

PAX 1.0 text changed (PAX 1.1, 2026-12-16, P20): a system holding other players' units no longer counts.

- [A] One unit in a system is enough, and a ship, a ground force or a structure all qualify.
  src: card public_objectives/bsp_make_history; tirules C_objectives.md#Make History
- [A] A system that holds both a legendary planet and an anomaly counts once, and Mirage or Nano-Forge inside an anomaly adds no second system.
  src: card public_objectives/bsp_make_history; tirules C_objectives.md#Make History
- [A] A system containing a Vuil'raith Dimensional Tear is an anomaly.
  src: card public_objectives/bsp_make_history; tirules C_objectives.md#Make History
- [C] Mecatol Rex no longer counts, the system must lie outside every player's home system, and the card asks for 3 systems.
  src: card public_objectives/bsp_make_history; ticket T-0108
- [C] While Affirmation of Divine Right is For, Mecatol Rex is a legendary planet, so its system counts like any other non-home system that holds a legendary planet.
  src: card public_objectives/bsp_make_history; card agendas/absol_affirmation; ticket T-0126
- [U] A system counts only when it holds none of another player's units (ships, ground forces, structures,
  coexisting units).
  src: card public_objectives/bsp_make_history; rules R67.md §67.5; ticket T-0649; user 2026-12-16

## Manipulate Galactic Law

- [A] All official rulings apply unchanged: the influence is spent during the status phase, and trade goods may pay as influence.
  src: card public_objectives/bsp_manipulate_law; tirules C_objectives.md#Manipulate Galactic Law

## Master the Laws of Physics

- [C] The planet must be controlled and carry a technology specialty of the same colour as the four technologies.
  src: card secret_objectives/bsp_mlp; ticket T-0109
- [A] The Quantumcore is one technology that is both red and yellow: it fills a place in either colour, and it stays a single technology when a number of technologies matters.
  src: card technologies/absol_techquantumcore; absol-faq Quantumcore

## Master the Sciences

- [U] A player needs 2 neighbours whose readied planets, added together, are fewer than the player's own; readied means controlled and not exhausted (U4 confirms this reading, user decision 2026-12-16).
  src: card public_objectives/bsp_master_science; ticket T-0108; ticket T-0648; user 2026-12-16
- [C] A coexisting player counts the planet as controlled for this card, and ocean and relic pseudo-planets never count.
  src: card public_objectives/bsp_master_science; ticket T-0108; tirules R_coexistence.md#Notes; rules R62.md §62.26

## Mechanize the Military

- [U] Only the scoring player's own home system is excluded, and only mechs standing on planets count.
  src: card secret_objectives/bsp_mtm; user 2026-12-08; ticket T-0109

## Negotiate Trade Routes

- [A] All official rulings apply unchanged: the trade goods are spent during the status phase.
  src: card public_objectives/bsp_trade_routes; tirules C_objectives.md#Negotiate Trade Routes

## Patrol Vast Territories

- [A] One unit is enough, and a system whose only planet was destroyed by the Stellar Converter counts as containing no planets.
  src: card public_objectives/bsp_vast_territories; tirules C_objectives.md#Patrol Vast Territories
- [C] A system in The Fracture does not count.
  src: card public_objectives/bsp_vast_territories; ticket T-0108

## Populate the Outer Rim

PAX 1.0 text changed (PAX 1.1, 2026-12-16, P20): the card now asks for 4 non-Fracture systems, the player's own
home system counts, and the system must contain no other players' units.

- [A] One unit is enough, the units may stand in another player's home system, the Creuss Gate is not a home system, and the Wormhole Nexus and the Creuss home system both lie on the edge of the board.
  src: card public_objectives/bsp_outer_rim; tirules C_objectives.md#Populate the Outer Rim
- [A] An edge touching a hyperlane tile does not put the system on the edge, and in the seven- and eight-player alternate setups only the designated Ring 3 tiles and home systems are on the edge.
  src: card public_objectives/bsp_outer_rim; tirules C_objectives.md#Populate the Outer Rim
- [C] Neutral units count as another player's units, so a system holding neutral units cannot be used.
  src: card public_objectives/bsp_outer_rim; ticket T-0108; tirules R_neutral_units.md#Notes
- [C] A system in The Fracture does not count.
  src: card public_objectives/bsp_outer_rim; ticket T-0108
- [C] The card asks for 4 non-Fracture systems.
  src: card public_objectives/bsp_outer_rim; ticket T-0649; user 2026-12-16
- [U] The player's own home system counts.
  src: card public_objectives/bsp_outer_rim; rules R67.md §67.5; ticket T-0649; user 2026-12-16
- [U] A system counts only when it holds none of another player's units (ships, ground forces, structures,
  coexisting units).
  src: card public_objectives/bsp_outer_rim; rules R67.md §67.5; ticket T-0649; user 2026-12-16

## Raise a Fleet

PAX 1.0 rulings rewritten (PAX 1.1, 2026-12-16, user decision): the beta 0.1 text says "3 systems other
than your home system", so only the scoring player's own home system is excluded; ships in another
player's home system count.

- [U] The three systems must differ and only the scoring player's own home system is excluded: ships in
  another player's home system count, and the scoring player's own home system never counts (user decision
  2026-12-16).
  src: card public_objectives/bsp_raise_fleet; ticket T-0647; user 2026-12-16
- [C] One system needs 5 or more non-fighter ships and each of the other two 2 or more; a single system
  cannot fill two slots.
  src: card public_objectives/bsp_raise_fleet; ticket T-0108; ticket T-0647

## Reclaim Ancient Monuments

- [A] All official rulings apply unchanged: the number of attachments on a planet does not matter as long as it has one.
  src: card public_objectives/bsp_ancient_monuments; tirules C_objectives.md#Reclaim Ancient Monuments

## Revolutionize Warfare

Official rulings dropped: the official card counts unit upgrade technologies, and the PAX card counts neighbours.

- [U] A player needs at least 2 neighbours, each with strictly fewer neighbours than the player (U4 confirms this reading, user decision 2026-12-16).
  src: card public_objectives/bsp_revolutionize; ticket T-0108; ticket T-0647; ticket T-0648; user 2026-12-16

## Seize an Icon

- [U] The two legendary planets must lie outside the scoring player's own home system.
  src: card secret_objectives/bsp_sai; user 2026-12-08; ticket T-0109
- [C] A legendary planet card with no board position, such as Custodia Vigilia, lies outside every home system and counts.
  src: card secret_objectives/bsp_sai; tirules F_keleres.md#Custodia Vigilia (Legendary Planet); ticket T-0109
- [A] A planet with the Nano-Forge attached counts as legendary.
  src: card relics/absol_nanoforge; tirules C_relics.md#Nano–Forge

## Spark a Rebellion

- [A] A player who outright holds the most victory points cannot score the card.
  src: card secret_objectives/bsp_sar; tirules C_objectives.md#Spark a Rebellion
- [C] The opponent must hold strictly more victory points than the winner, so a tie for the most is not enough.
  src: card secret_objectives/bsp_sar; ticket T-0109; rules R41.md §41.x
- [C] A neutral force is not a player.
  src: card secret_objectives/bsp_sar; ticket T-0109

## Strengthen Bonds

- [A] Only a promissory note that says it is placed in the play area counts; a Trade Agreement held in hand never does, and Terraform attached to a planet counts as being in that planet owner's play area.
  src: card secret_objectives/bsp_sb; tirules C_objectives.md#Strengthen Bonds
- [C] The two notes must come from two different players.
  src: card secret_objectives/bsp_sb

## Subdue the Galaxy

- [U] Only the scoring player's own home system and The Fracture are excluded; another player's home planets count, and the card asks for 11 planets.
  src: card public_objectives/bsp_subdue; user 2026-12-08; ticket T-0108; user 2026-12-05
- [C] A planet card with no board position, such as Custodia Vigilia, counts for this card: it lies in no system, so it is outside The Fracture and outside the home system.
  src: card public_objectives/bsp_subdue; tirules F_keleres.md#Custodia Vigilia (Legendary Planet); ticket T-0109

## Sway the Council

- [A] All official rulings apply unchanged: the influence is spent during the status phase, and trade goods may pay as influence.
  src: card public_objectives/bsp_sway_council; tirules C_objectives.md#Sway the Council

## Threaten Enemies

- [A] Ships in another player's home system are irrelevant, the ships may sit next to an eliminated player's home, and ground forces and structures do not count.
  src: card secret_objectives/bsp_te; tirules C_objectives.md#Threaten Enemies
- [C] The card asks for 3 or more non-fighter ships in the one system.
  src: card secret_objectives/bsp_te; ticket T-0109

## Unveil Flagship

Official rulings dropped: the ruling that a flagship destroyed in the combat, then placed back into it, disqualifies the player; the PAX card drops that disqualifier.

- [C] The player must win a space combat against a player and have the flagship and 3 or more fighters in the active system at the end of the combat.
  src: card secret_objectives/bsp_uf; ticket T-0109; rules R41.md §41.x

## Build Defenses

New objective in PAX 1.1 (T-0650, U4/P22): the PAX entry replaces the official Build Defenses.

- [U] Count the structures outside the counted player's own home system, for the player and for each neighbor
  alike.
  src: card public_objectives/bsp_build_defenses; rules R67.md §67.5; ticket T-0650; user 2026-12-16
- [U] The player needs strictly more such structures than each of 2 neighbors; fewer than 2 neighbors is not
  scorable and a tie with a neighbor is not a win (U4).
  src: card public_objectives/bsp_build_defenses; rules R67.md §67.5; ticket T-0650; user 2026-12-16

## Construct Massive Cities

New objective in PAX 1.1 (T-0650, U4/P22): the PAX entry replaces the official Construct Massive Cities.

- [U] Count the structures outside the counted player's own home system, for the player and for each neighbor
  alike.
  src: card public_objectives/bsp_massive_cities; rules R67.md §67.5; ticket T-0650; user 2026-12-16
- [U] The player needs strictly more such structures than the combined total of the 2 neighbors with the lowest
  counts; fewer than 2 neighbors is not scorable (U4).
  src: card public_objectives/bsp_massive_cities; rules R67.md §67.5; ticket T-0650; user 2026-12-16

## Destroy Heretical Works

New objective in PAX 1.1 (T-0650, P24): the PAX entry replaces the official Destroy Heretical Works.

- [C] The player purges 2 relic fragments of any type and exhausts 1 ready planet they control whose trait
  matches the type of one of the purged fragments; an Unknown Relic Fragment matches any trait, and no relic is
  gained (official ruling 1).
  src: rules R67.md §67.5; tirules C_objectives.md#Destroy Heretical Works; ticket T-0650; user 2026-12-16

## Form a Spy Network

New objective in PAX 1.1 (T-0650, P24): the PAX entry replaces the official Form a Spy Network.

- [C] The player discards 5 action cards during the status phase and has 1 or more ships in a system adjacent to
  Mecatol Rex or to another player's home system.
  src: rules R67.md §67.5; tirules C_objectives.md#Form a Spy Network; ticket T-0650; user 2026-12-16

## Improve Infrastructure

New objective in PAX 1.1 (T-0650, U5/P23): the PAX entry replaces the official Improve Infrastructure. The
official ruling `C_objectives/improve-infrastructure/3` is dropped under PAX (U5).

- [U] Count systems other than the player's home system that contain at least 1 of the player's structures; the
  card asks for 3 systems. Another player's home system counts, and one system counts once.
  src: rules R67.md §67.5; ticket T-0650; user 2026-12-16
- [U] Floating Factory (Saar) counts as a structure in its system (U5).
  src: rules R67.md §67.5; ticket T-0650; user 2026-12-16

## Produce en Masse

New objective in PAX 1.1 (T-0650, P24): the PAX entry replaces the official Produce en Masse.

- [U] The player needs a combined PRODUCTION value of at least 9 among their units in one system that is no
  player's home system.
  src: rules R67.md §67.5; ticket T-0650; user 2026-12-16
- [U] Planet PRODUCTION from Aerie Hololattice is not a unit and does not count.
  src: rules R67.md §67.5; tirules F_argent.md#Aerie Hololattice (Technology); ticket T-0650; user 2026-12-16

## Protect the Border

New objective in PAX 1.1 (T-0650, U5/P23): the PAX entry replaces the official Protect the Border. The official
ruling `C_objectives/protect-the-border/3` is dropped under PAX (U5).

- [U] Count systems other than the player's home system that contain at least 1 of the player's structures; the
  card asks for 5 systems. Another player's home system counts, and one system counts once.
  src: rules R67.md §67.5; ticket T-0650; user 2026-12-16
- [U] Floating Factory (Saar) counts as a structure in its system (U5).
  src: rules R67.md §67.5; ticket T-0650; user 2026-12-16

## Open questions

None.

## Implementation gaps

Not rulings: where the engine disagrees with a point above (fix tickets to follow).

None.
