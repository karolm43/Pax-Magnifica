# PAX 1.0 Relics

Our own rulings for the PAX 1.0 relic deck (`docs/rules_pax/README.md`, user decision 2026-12-07). They apply
only in a PAX game (`decks.content_set == "pax-1.0"`). Authority inside a PAX game: PAX card text in `assets/`
first, then this file, then `docs/rules_tirules/`, then `docs/rules/R<NN>.md` (`R67.md` = PAX).

Classes: **[A]** an official ruling carried over (the PAX entry keeps the official text, or changes only numbers
or adds a clause that does not touch the point); **[B]** an analogy to an official ruling for a component that
works the same way; **[C?]** a proposed ruling for a new interaction, **not in force** until reviewed - it
becomes `[C]` (orchestrator) or `[U]` (user). Every point cites a resolvable `src`.

## Relics (general)

- [A] An exhausted relic can still use any ability that does not require exhausting it; only an ability that needs the card to be exhausted is blocked (LRR Exhausted 34.4a).
  src: absol-faq Relics (general)
- [A] Relic units are in addition to a player's normal units of that type and do not replace them; the player takes the unit from an unused colour (73.4).
  src: absol-faq 73 Relics

## Dominus Orb

- [A] The purge clause does not increase the distance a ship may move; every moving ship must still be able to reach the active system.
  src: card relics/absol_dominusorb; tirules C_relics.md#Dominus Orb
- [A] When the purge ability is used, the +1 move is still gained: the card is purged last, so its other abilities are in effect while the ability resolves.
  src: card relics/absol_dominusorb; absol-faq Dominus Orb
- [C] The added "+1 to the move value of 1 of your ships" has no "may", and abilities on a component in play are mandatory, so it cannot be declined once a ship is chosen for it. Reasoning: the ship is chosen during movement.
  src: card relics/absol_dominusorb; tirules R_abilities.md#Rules Reference; ticket T-0185
- [C] The +1 is a relic effect, not one of the owner's faction abilities or technologies, so it applies to Tyrant's Lament. Reasoning: T-0176 keeps only faction abilities and technologies out.
  src: card units/tyrantslament; ticket T-0176; ticket T-0185

## Dynamis Core

- [A] After the purge, the player returns commodities above their now lower commodity value to the supply.
  src: card relics/absol_dynamiscore; tirules C_relics.md#Dynamis Core
- [A] Neuraloop purging this card has the same effect: excess commodities return to the supply.
  src: card relics/absol_dynamiscore; tirules C_relics.md#Neuraloop
- [C] The purge is the cost and is paid first; the amount uses the printed commodity value, so the order does not change it.
  src: card relics/absol_dynamiscore; ticket T-0185

## Heart of Ixth

- [A] The "0" side of the d10 represents a result of 10.
  src: card relics/bsp_heartofixth; tirules C_relics.md#Heart of Ixth
- [C] The added end-of-turn ready makes the card usable more than once per game round, because the official card readies only in the status phase. Reasoning: the official ruling covers only the die result, not readiness.
  src: card relics/bsp_heartofixth; tirules R_abilities.md#Rules Reference; ticket T-0185
- [C] "After any die is rolled" includes an opponent's combat roll and the dice rolled on The Crown of Thalnos. Reasoning: the text has no owner or combat restriction.
  src: card relics/bsp_heartofixth; card relics/absol_thalnos; ticket T-0185
- [C] The +/-1 may be applied to a Tyrant's Lament roll. Reasoning: a relic is neither the owner's faction ability nor a technology.
  src: card units/tyrantslament; ticket T-0176; ticket T-0185

## JR-XS455-O

- [A] JR-XS455-O is an agent, so all agent and leader rules apply; Temporal Command Suite can ready it and the Yssaril agent Ssruu can duplicate it.
  src: card relics/absol_jr; tirules C_relics.md#JR–XS455–O
- [C] The PAX card chooses a planet, so only a planet with a controller is offered, and the controller of that planet decides. Reasoning: the card reads "the player that controls that planet".
  src: card relics/absol_jr; rules R59.md §59.9; ticket T-0185
- [C] The structure placed cannot be the Plenary Orbital, because a Deploy ability places a unit from reinforcements only and the relic unit is one fixed piece. Reasoning: the Plenary enters play through its own DEPLOY.
  src: card units/plenaryorbital; tirules R_deploy.md#Rules Reference; ticket T-0185
- [C] "1 trade good for each structure on that planet" counts the Plenary Orbital, which is a structure and a space dock.
  src: card units/plenaryorbital; tirules R_space_dock.md#Rules Reference; ticket T-0185

## Lightrail Ordnance

- [A] The granted Space Cannon may be used in both the Space Cannon Offense and the Space Cannon Defense step.
  src: card relics/bsp_lightrailordnance; tirules C_relics.md#Lightrail Ordnance
- [C] "Your space docks" includes the Plenary Orbital, so it gains SPACE CANNON 5 (x2) usable against ships adjacent to its system. Reasoning: the Plenary counts as a space dock for every rule (decision 2026-12-06).
  src: card units/plenaryorbital; rules R59.md §59.10; ticket T-0185
- [C] The purge clause is the owner's own relic, so the Plenary's immunity to opponents' action cards does not block it; it may destroy the Plenary and destroys every ship in that system, Tyrant's Lament included. Reasoning: a relic is not an action card, an anomaly or an owner technology.
  src: card units/plenaryorbital; card units/tyrantslament; ticket T-0176; ticket T-0185

## Luxarch Treatise

- [B] The rules forbid activating a system that already contains the player's own command token. The Warfare primary is the official exception, and this card clause is an exception of the same kind. Why the same: a card clause allows an activation the rules forbid.
  src: card relics/absol_luxarchtreatise; tirules R_active_system.md#Rules Reference
- [A] The activation still spends a token from the tactics pool, and that token is returned to the player's reinforcements instead of being placed in the system (5.2a).
  src: card relics/absol_luxarchtreatise; absol-faq Luxarch Treatise; absol-faq 5 Active System 5.2a
- [C] The exemption from the fleet pool limit lasts only for that action; once the card is purged, the fleet pool limit applies again and excess ships are removed. Reasoning: the fleet pool limit is checked at any time.
  src: card relics/absol_luxarchtreatise; tirules R_fleet_pool.md#Notes; ticket T-0185
- [C] The +2 combat-roll bonus applies to Tyrant's Lament. Reasoning: a relic is neither the owner's faction ability nor a technology.
  src: card units/tyrantslament; ticket T-0176; ticket T-0185
- [U] Placed next to the game board, the card is out of the play area, so Neuraloop cannot purge it and relic effects cannot reach it.
  src: card relics/absol_luxarchtreatise; tirules R_relics.md#Rules Reference; user 2026-12-07

## Maw of Worlds

- [A] The player does not have to meet the prerequisites of the technology gained.
  src: card relics/absol_mawofworlds; tirules C_relics.md#Maw of Worlds
- [A] The planets exhausted for the purge are readied at the end of the agenda phase.
  src: card relics/absol_mawofworlds; tirules C_relics.md#Maw of Worlds
- [A] It cannot stand in for a technology or legendary planet card ability that is already exhausted: the other card must be readied and able to be exhausted, and Maw of Worlds is exhausted instead of that card.
  src: card relics/absol_mawofworlds; absol-faq Maw of Worlds
- [C] The engine pays the cost first and offers the swap right after: the card is announced as exhausted, and accepting the offer readies it and exhausts Maw. The net result is the card's text, because the transient exhaustion is not a second cost. Reasoning: a card's exhaust cost is paid deep inside another ability, so the substitute must be chosen at that call site (`core/exhaust._announce_exhausted`) and not deferred to a later request.
  src: card relics/absol_mawofworlds; absol-faq Maw of Worlds; ticket T-0199
- [C] The number of planets exhausted must equal the number of prerequisites of the technology gained; the prerequisites are a price, not a check. Reasoning: the PAX text ties the count to the planets, and C_relics waived only the prerequisite check.
  src: card relics/absol_mawofworlds; rules R59.md §59.10; ticket T-0185
- [C] The Triad is not a planet and is not exhausted by this relic; the official Triad ruling applies unchanged.
  src: card relics/thetriad; tirules C_relics.md#The Triad; ticket T-0185

## Nano-Forge

- [A] The attached planet is legendary for objectives, for transferring Shard of the Throne and for the Winnu commander.
  src: card relics/absol_nanoforge; tirules C_relics.md#Nano–Forge
- [A] Neuraloop may purge the attached Nano-Forge when the player controls the planet; the planet then loses +2/+2 and is no longer legendary.
  src: card relics/absol_nanoforge; tirules C_relics.md#Neuraloop
- [A] The Triad cannot be attached.
  src: card relics/thetriad; tirules C_relics.md#The Triad
- [U] Its "corresponding legendary planet ability card" is RECONSTRUCTION MATRIX, printed on this card; there is no separate card to take.
  src: card relics/absol_nanoforge; rules R59.md §59.10; user 2026-12-07
- [C] The PAX Stellar Converter may target legendary planets, so the official ruling (the planet can no longer be chosen by effects that require a non-legendary planet) no longer protects it. Reasoning: the PAX target list dropped the non-legendary restriction.
  src: card relics/absol_stellarconverter; tirules C_relics.md#Nano–Forge; ticket T-0185
- [C] RECONSTRUCTION MATRIX exhausts the relic card, not the planet, and the card readies in the status phase with the other relics. Reasoning: it is the relic that is exhausted.
  src: card relics/absol_nanoforge; rules R59.md §59.1; ticket T-0185

## Plenary Orbital

- [U] It is not affected by opponents' action cards or opponents' faction abilities, plots included (Assail, Siphon and any other plot); the owner's own faction abilities and technologies affect it normally.
  src: card units/plenaryorbital; user 2026-12-07

- [A] As a space dock it is a structure and a unit, it is placed on a planet, and a planet may hold only one space dock.
  src: card units/plenaryorbital; tirules R_space_dock.md#Rules Reference
- [A] It is a separate, additional space dock unit with its own stats; the player's existing space docks do not interact with it (use a dock from an unused colour).
  src: card units/plenaryorbital; absol-faq Plenary Orbital
- [B] "Up to 8 fighters in this system do not count against your ships' capacity" is the space dock's fighter allowance, which is not a capacity value. Why the same: a space dock exempts fighters instead of having capacity.
  src: card units/plenaryorbital; tirules C_units.md#Space Dock
- [C] "Up to 2 non-fighter ships in the system do not count against your fleet pool" applies only to ships present in that system; the allowance comes from the unit data (fleetSupplyBonus 2). Reasoning: the exemption applies to ships actually present, capped at 2.
  src: card units/plenaryorbital; rules R59.md §59.10; ticket T-0185
- [A] A blockaded Plenary can still produce ground forces but cannot produce ships.
  src: card units/plenaryorbital; tirules R_blockaded.md#Rules Reference
- [A] It is destroyed, and this relic purged, if its planet contains another player's ground forces and none of its owner's.
  src: card units/plenaryorbital; tirules R_space_dock.md#Rules Reference
- [A] It cannot be captured, because structures are not a capturable category.
  src: card units/plenaryorbital; tirules R_capture.md#Rules Reference
- [A] An opponent's Reactor Meltdown cannot target it, and the owner cannot target it either, because Reactor Meltdown cannot destroy the player's own space dock.
  src: card units/plenaryorbital; tirules C_action_cards.md#Reactor Meltdown
- [A] Compensated Disarmament does not affect structures.
  src: card units/plenaryorbital; tirules C_agendas.md#Compensated Disarmament
- [B] It has no cost, so effects that count a unit's cost cannot choose it. Why the same: structures have no cost.
  src: card units/plenaryorbital; tirules R_construction.md#Notes
- [C] An agenda that removes every unit on its planet (Colonial Redistribution) is neither an action card nor a faction ability, so it removes the Plenary and purges this relic. Reasoning: the immunity covers opponents' action cards and faction abilities only.
  src: card units/plenaryorbital; tirules C_agendas.md#Colonial Redistribution; ticket T-0185
- [C] The owner's own Quantumcore technology may destroy the Plenary to return committed ground forces to space, which purges this relic. Reasoning: the Plenary is a structure and the owner's own technologies affect it normally.
  src: card relics/absol_quantumcore; card units/plenaryorbital; ticket T-0185
- [U] When Neuraloop or any other effect purges this relic card, the unit is removed from the board too.
  src: card units/plenaryorbital; tirules C_relics.md#Neuraloop; user 2026-12-07
- [U] Siphon cannot take this relic card: plots count as faction abilities, and the Plenary is not affected by opponents' plots or faction abilities.
  src: card genericcards/bsp_siphon; card units/plenaryorbital; user 2026-12-07
- [C] DEPLOY may be used only once, from reinforcements; it is not production and cannot be repeated while the unit is on the board.
  src: card units/plenaryorbital; tirules R_deploy.md#Notes; ticket T-0185
- [C] It may be deployed into a system that contains another player's ships; it is then blockaded, not destroyed. Reasoning: Deploy has no battle or empty-system condition.
  src: card units/plenaryorbital; tirules R_blockaded.md#Rules Reference; ticket T-0185
- [C] Its PRODUCTION 10 is not reduced by the planet being exhausted.
  src: card units/plenaryorbital; tirules C_units.md#Space Dock; ticket T-0185

## Quantumcore

Official rulings dropped: the `C_relics.md#The Quantumcore` heading is empty, so there is nothing to carry; the PAX card is a new effect, ruled below.

- [C] Siphon moves the card, so the taker gains the relic and with it this technology.
  src: card technologies/absol_techquantumcore; card relics/absol_quantumcore; rules R59.md §59.10; ticket T-0185
- [A] It is not a faction technology, so the Nekro player cannot copy it with Valefar Assimilator or gain it from their deck, and it counts as one technology that is both red and yellow (one prerequisite of each, one technology when a count matters).
  src: card technologies/absol_techquantumcore; absol-faq Quantumcore
- [U] It may move the Plenary Orbital to another planet the player controls in the active system; the card re-attaches there, and the destination must satisfy the DEPLOY conditions (non-home, not Mecatol Rex, no space dock).
  src: card units/plenaryorbital; tirules R_structures.md#Rules Reference; user 2026-12-07
- [C] Ground forces returned to the space area cannot be committed to another planet in the same invasion. Reasoning: units returned to space are no longer committed, so they cannot land during this invasion.
  src: card relics/absol_quantumcore; tirules C_action_cards.md#Parley; ticket T-0185
- [C] The structure moved or destroyed may be any of the player's structures, including a PDS, a space dock or the Plenary Orbital. Reasoning: the technology says "structure", not a type.
  src: card technologies/absol_techquantumcore; card units/plenaryorbital; ticket T-0185

## Scepter of Emelpar

- [A] It may be used whenever a token would be spent from the strategy pool, including a strategy card secondary, a faction ability and scoring an objective.
  src: card relics/absol_emelpar; tirules C_relics.md#Scepter of Emelpar
- [A] If the player has no tokens in reinforcements, they must spend a command token from their command sheet instead.
  src: card relics/absol_emelpar; tirules C_relics.md#Scepter of Emelpar
- [A] A token spent from reinforcements this way counts toward objectives that require spending command tokens.
  src: card relics/absol_emelpar; tirules C_relics.md#Scepter of Emelpar
- [A] The Muaat commander Magmus does not trigger, because no token from the strategy pool is spent.
  src: card relics/absol_emelpar; tirules C_relics.md#Scepter of Emelpar
- [C] The ACTION spends a token from the strategy pool, so Magmus does trigger for it. Reasoning: it is the mirror of the carried ruling.
  src: card relics/absol_emelpar; rules R59.md §59.10; ticket T-0185
- [A] The ACTION's strategy-pool token may be paid with a reinforcement token through the card's own exhaust ability, because the token cost is paid before the card is purged.
  src: card relics/absol_emelpar; absol-faq Scepter of Emelpar

## Shard of the Throne

- [A] The transfer is immediate and no abilities may be resolved before it.
  src: card relics/absol_shardofthethrone1; tirules C_relics.md#Shard of the Throne
- [A] A player who controls no legendary planet and no planet in their home system cannot lose it.
  src: card relics/absol_shardofthethrone1; tirules C_relics.md#Shard of the Throne
- [A] Neuraloop purging it costs the player 1 victory point.
  src: card relics/absol_shardofthethrone1; tirules C_relics.md#Neuraloop
- [A] With several copies only 1 Shard moves to the player who gained the planet; the loser keeps the other copies.
  src: card relics/absol_shardofthethrone2; absol-faq Shard of the Throne
- [C] Siphon moves the card: the taker gains 1 victory point and the previous holder loses 1.
  src: card genericcards/bsp_siphon; card relics/absol_shardofthethrone1; ticket T-0185
- [A] A planet with Nano-Forge attached counts as legendary for the transfer.
  src: card relics/absol_nanoforge; tirules C_relics.md#Nano–Forge

## Stellar Converter

- [A] A system that contains a planet destroyed by this relic, and no other planets, is considered to contain no planets.
  src: card relics/absol_stellarconverter; tirules C_relics.md#Stellar Converter
- [A] A player cannot target a planet they control.
  src: card relics/absol_stellarconverter; tirules C_relics.md#Stellar Converter
- [C] Legendary planets are legal targets, so a Nano-Forge planet and a planet holding a Shard may be destroyed. Destruction gives no control, so the Shard does not transfer. Reasoning: the transfer trigger needs another player gaining control.
  src: card relics/absol_stellarconverter; tirules C_relics.md#Nano–Forge; ticket T-0185
- [C] The target may be in the same system as the bombarding unit ("contains or is adjacent to"), except a planet the player controls. Reasoning: the carried ruling still excludes the player's own planet.
  src: card relics/absol_stellarconverter; tirules C_relics.md#Stellar Converter; ticket T-0185
- [C] The supernova clause gives the owner's ships +1 move when leaving or passing a supernova; the Tyrant's Lament ignores supernovae anyway and this bonus is not one of the sources it ignores. Reasoning: a relic is not an owner technology or faction ability.
  src: card units/tyrantslament; ticket T-0176; ticket T-0185

## The Codex

- [A] The action card discard is shuffled into a new action card deck as soon as the deck has zero cards.
  src: card relics/absol_codex; tirules C_relics.md#The Codex
- [A] It is public knowledge which action cards a player takes with it.
  src: card relics/absol_codex; tirules C_relics.md#The Codex
- [C] The end-of-turn clause discards up to 3 cards and draws the same number, so fewer than 3 cards in hand means a smaller draw. Reasoning: the draw must equal the number discarded.
  src: card relics/absol_codex; ticket T-0185
- [C] The draw happens after the discards, so a reshuffle caused by an empty deck can return the cards just discarded. Reasoning: the discard is part of the same ability.
  src: card relics/absol_codex; tirules C_relics.md#The Codex; ticket T-0185

## The Crown of Emphidia

Official rulings dropped: the `C_relics.md#The Crown of Emphidia` heading is empty, so there is nothing to carry; the PAX text changed the timing and removed the exhaust.

- [B] Only planets with a trait can be explored, so a planet without a trait is not a legal choice even though the card does not repeat that rule. Why the same: exploration itself requires a trait.
  src: card relics/absol_emphidia; tirules R_exploration.md#Rules Reference
- [C] The explore is available after every tactical action, because the PAX card does not exhaust. Reasoning: the card has no exhaust in that clause.
  src: card relics/absol_emphidia; rules R59.md §59.9; ticket T-0185
- [C] The trigger is the end of any tactical action, including one that ended in a retreat or a lost combat. Reasoning: "after you perform a tactical action" is the whole action.
  src: card relics/absol_emphidia; tirules R_abilities.md#Rules Reference; ticket T-0185
- [C] The Tomb of Emphidia purge now happens at the start of the status phase, before objectives are scored. Reasoning: the PAX text moved it from the end.
  src: card relics/absol_emphidia; rules R59.md §59.9; ticket T-0185
- [C] The Tomb of Emphidia is an exploration attachment, so the same relic's explore can produce the Tomb and the purge for a victory point in the same game round. Reasoning: the attachment is a cultural exploration card.
  src: card explores/toe; card relics/absol_emphidia; ticket T-0185

## The Crown of Thalnos

Official rulings dropped: all five official rulings (reroll combat rolls only, roll a unit's dice separately, other rerolls do not destroy, destruction at the end of the Roll Dice step, Sustain Damage cannot save a unit) are void, because the PAX card places and rolls its own dice instead of rerolling combat dice.

- [C] The dice are limited by the capacity of your ships only; a space dock (the Plenary Orbital included) is not a ship and adds no dice.
  src: card relics/absol_thalnos; tirules C_units.md#Space Dock; ticket T-0185
- [U] It works in space combat only.
  src: card relics/absol_thalnos; user 2026-12-07
- [C] The hits are produced by the card, not by a unit, so they may be assigned to Tyrant's Lament, unlike hits produced by Reflective Shielding. Reasoning: the immunity covers card-made hits, and the Thalnos hits come from a relic.
  src: card units/tyrantslament; ticket T-0176; ticket T-0185
- [C] The 1-4 hits belong to the opponent and may be cancelled by Shields Holding as hits produced during space combat. Reasoning: they are hits produced during space combat by an ability.
  src: card relics/absol_thalnos; tirules C_action_cards.md#Shields Holding; ticket T-0185

## The Obsidian

Official rulings dropped: none - the PAX entry is an identical reprint of the official card, so the +1 secret objective limit is unchanged and only the Neuraloop ruling applies to it.

- [A] Neuraloop purging it forces the player to discard one unscored secret objective when they have four scored or unscored, and has no effect when all four are scored.
  src: card relics/absol_obsidian; tirules C_relics.md#Neuraloop
- [U] When it leaves play by Siphon or any other effect, a player holding more secret objectives than their limit discards 1 unscored secret objective; scored objectives are never discarded and no victory point is lost; if all are scored, nothing happens.
  src: card genericcards/bsp_siphon; card relics/absol_obsidian; user 2026-12-07
- [C] When Siphon moves the card, the taker gains it and draws 1 secret objective.
  src: card genericcards/bsp_siphon; card relics/absol_obsidian; ticket T-0185

## The Prophet's Tears

- [A] The ability cannot be used when a technology is directly gained rather than researched.
  src: card relics/absol_prophetstears; tirules C_relics.md#The Prophet’s Tears
- [A] The Nekro player may use it to draw an action card when a faction ability replaces research.
  src: card relics/absol_prophetstears; tirules C_relics.md#The Prophet’s Tears
- [A] The ACTION purges the card before the research, so its passive no longer applies: the two technologies are normal research (prerequisites apply, no prerequisite ignored and no action card drawn).
  src: card relics/absol_prophetstears; absol-faq The Prophet's Tears
- [C] "Faction abilities cannot prevent you from researching these technologies" overrides Nekro Propagation for the ACTION only, not for normal research.
  src: card relics/absol_prophetstears; tirules F_nekro.md#Propagation; ticket T-0185

## The Syncretone

- [B] As a pseudo-planet it is not a planet for other effects, so an "elect planet" agenda cannot elect it. Its text grants voting only, so it is never a payment. Why the same: The Triad is also a planet only where its text says so.
  src: card relics/absol_syncretone; tirules C_relics.md#The Triad
- [C] Exhausting it to vote spends it as if it were a planet with influence equal to the number of players, and it readies in the status phase with the other relics. Reasoning: relic readiness follows the relic rules.
  src: card relics/absol_syncretone; rules R59.md §59.1; ticket T-0185
- [C] "Even if you are prevented from voting" overrides prevention effects, the same clause the Xxcha commander Elder Qanoj has. Reasoning: the clause is identical.
  src: card relics/absol_syncretone; card leaders/bsp_xxchacommander; ticket T-0185
- [C] The purge clause lets ships move through systems that contain other players' ships; entering the active system that contains them is legal and starts a combat.
  src: card relics/absol_syncretone; tirules R_movement.md#Rules Reference; ticket T-0185
- [C] The purge clause does not let ships ignore anomalies or move through them. Reasoning: it names other players' ships only.
  src: card relics/absol_syncretone; tirules R_anomalies.md#Rules Reference; ticket T-0185

## Tyrant's Lament

- [A] "Cannot" is absolute, so "not affected by action cards" cannot be overridden by a card ability.
  src: card units/tyrantslament; tirules R_abilities.md#Rules Reference
- [C] The immunity covers being chosen as a card's target, card-made hits and card-driven eligibility (Direct Hit, Reflective Shielding, Waylay). Reasoning: "not affected" covers every way a card could change the unit.
  src: card units/tyrantslament; ticket T-0176; ticket T-0185
- [C] Every anomaly effect skips it, including unit-created anomalies (the Cabal dimensional tear, the PAX Prototype War Sun supernova) and entropic scars. Reasoning: T-0176 lists all anomaly effects.
  src: card units/tyrantslament; card technologies/bsp_pws2; ticket T-0176; ticket T-0185
- [C] The owner's faction abilities and technologies do not apply to it (unit upgrades, Gravity Drive, Duranium Armor, Assault Cannon), while other players' do, except plots (below). Reasoning: T-0176 names faction abilities and technologies only.
  src: card units/tyrantslament; card technologies/bsp_gd; ticket T-0176; ticket T-0185
- [A] It is an untyped ship, represented by a flagship or dreadnought from an unused colour, so it is not a flagship. Flagship abilities and flagship objectives (Unveil Flagship, Engineer a Marvel, Achieve Supremacy, Destroy Their Greatest Ship) do not apply to it.
  src: card units/tyrantslament; absol-faq Tyrant's Lament
- [U] Assail cannot choose it: plots count as faction abilities, the Tyrant is not affected by them, and as an untyped ship it has no ship type to choose, so its type is not offered.
  src: card genericcards/bsp_assail; card units/tyrantslament; ticket T-0185; user 2026-12-07; absol-faq Tyrant's Lament
- [U] Siphon cannot take this relic card: plots count as faction abilities and the Tyrant is not affected by them.
  src: card genericcards/bsp_siphon; card units/tyrantslament; user 2026-12-07
- [C] An opponent's Assault Cannon forces the owner to destroy 1 non-fighter ship, and the Tyrant is a legal choice. Reasoning: Assault Cannon is the opponent's technology, not the owner's.
  src: card technologies/bsp_asc; card units/tyrantslament; ticket T-0185
- [C] Ixthian Artifact destroys all units in the Mecatol Rex system, including it, because an agenda is not an action card or an anomaly. Reasoning: the immunity does not name agendas.
  src: card agendas/absol_artifact; tirules C_agendas.md#Ixthian Artifact; ticket T-0185
- [C] Wormhole Research and Nexus Sovereignty destroy non-fighter ships in their systems, so they can destroy it. Reasoning: neither is an action card or an anomaly.
  src: card agendas/absol_whresearch; tirules C_agendas.md#Wormhole Research; ticket T-0185
- [C] The Cabal hero's Dimensional Anchor captures non-fighter ships from the board, so it can capture the Tyrant; the relic is purged and the unit stays on the capturer's faction sheet. Reasoning: that ability does not require a cost.
  src: card leaders/cabalhero; tirules F_vuilraith.md#It Feeds on Carrion — Dimensional Anchor (Hero); ticket T-0185
- [C] Devour captures ships destroyed during combat, so a Tyrant destroyed in combat can be captured, but the relic is purged anyway because the unit was destroyed.
  src: card units/tyrantslament; tirules F_vuilraith.md#Devour; ticket T-0185
- [U] When this relic card is purged by any effect, the unit is removed from the board too.
  src: card units/tyrantslament; card relics/neuraloop; user 2026-12-07
- [C] DEPLOY may be used only once, from reinforcements; once on the board the unit cannot move itself again with its own Deploy. Reasoning: a Deploy ability never removes a unit from the board.
  src: card units/tyrantslament; tirules R_deploy.md#Notes; ticket T-0185
- [C] The owner's own Scuttle cannot target it, because the immunity has no owner exception (unlike the Plenary). Reasoning: the text says "action cards" without naming an opponent.
  src: card units/tyrantslament; ticket T-0176; ticket T-0185
- [C] It counts as one non-fighter ship against the fleet pool and blocks other players' ships from moving through its system. Reasoning: it is a ship and the movement rule names any ship.
  src: card units/tyrantslament; tirules R_movement.md#Rules Reference; ticket T-0185
- [C] The Plenary Orbital's exemption can cover it when both are in the same system. Reasoning: the Plenary exempts up to 2 non-fighter ships present.
  src: card units/plenaryorbital; card units/tyrantslament; ticket T-0185

## Book of Latvinia

- [A] All official rulings apply unchanged: research without prerequisites, the Nekro player gaining six command tokens and zero technologies, the purge in every outcome of the component action, and the mandatory victory point when all technology specialties are controlled.
  src: card relics/bookoflatvinia; tirules C_relics.md#Book of Latvinia

## Circlet of the Void

- [A] All official rulings apply unchanged: movement through and into supernovae and asteroid fields, nebulae without the move-value reduction, the gravity rift bonus still applying, and the effect working even while the card is exhausted.
  src: card relics/circletofthevoid; tirules C_relics.md#Circlet of the Void

## Metali Void Armaments

- [A] All official rulings apply unchanged.
  src: card relics/metalivoidarmaments; tirules C_relics.md#Metali Void Armaments
- [C] Its ANTI-FIGHTER BARRAGE 6 (x3) hits must be assigned to fighters unless an opponent plays Waylay, and Waylay cannot make the Tyrant's Lament eligible. Reasoning: the immunity covers card-driven eligibility.
  src: card relics/metalivoidarmaments; tirules R_anti_fighter_barrage.md#Rules Reference; ticket T-0176; ticket T-0185
- [U] The PAX text adds a round-start clause: the owner may purge the card at the start of a round of space combat to roll 1 die for each system on the game board that contains no planets and no frontier token (real tiles only; a destroyed planet counts as absent). Each 3-10 is 1 hit the opponent must assign to their non-fighter ships (they assign normally, SUSTAIN DAMAGE allowed); hits they cannot absorb go to the owner's non-fighter ships, and a hit the owner cannot assign is lost. The official ANTI-FIGHTER BARRAGE clause is unchanged.
  src: card relics/metalivoidarmaments; user 2026-12-08

## Metali Void Shielding

- [A] All official rulings apply unchanged, including the Direct Hit, Reflective Shielding, Waylay and Argent Raid Formation cases.
  src: card relics/metalivoidshielding; tirules C_relics.md#Metali Void Shielding
- [C] The relic adds nothing to the Tyrant's Lament, which already has SUSTAIN DAMAGE, and a unit may use Sustain Damage only once in each timing window. Reasoning: the granted ability is the same ability.
  src: card units/tyrantslament; tirules R_sustain_damage.md#Notes; ticket T-0185
- [U] The PAX text adds a purge clause: when 1 of the owner's non-fighter ships would be destroyed due to any hit or effect, the owner may purge the card to cancel that ship's destruction. It applies everywhere - combat hits, Direct Hit, SPACE CANNON, action cards and abilities, also after the ship used SUSTAIN DAMAGE; the ship stays on the board in its current state (damaged if it had used SUSTAIN DAMAGE). One ship per purge; fighters are never affected.
  src: card relics/metalivoidshielding; user 2026-12-08; tirules C_relics.md#Metali Void Shielding

## Neuraloop

- [A] All official rulings apply unchanged, including the relics that lose their purge ability, the Nano-Forge case and the Shard victory point loss.
  src: card relics/neuraloop; tirules C_relics.md#Neuraloop
- [U] Purging the Plenary Orbital or Tyrant's Lament card removes the unit from the board too, for Neuraloop and for any other effect.
  src: card units/plenaryorbital; card units/tyrantslament; user 2026-12-07

## The Forgotten

- [U] The Forgotten is the thirtieth card of the PAX relic deck: 28 unique relics plus the two extra Shard of the Throne copies.
  src: card relics/sigma_forgotten; user 2026-12-08
- [U] The action produces at most 2 units. A fighter or infantry pair counts as two of them, and producing only one unit of a pair still pays the full cost of the pair.
  src: card relics/sigma_forgotten; tirules R_producing_units.md#Rules Reference; user 2026-12-08
- [U] The chosen system must contain one of the owner's space docks. The units go to that system's space area or to a planet the owner controls in it.
  src: card relics/sigma_forgotten; tirules R_producing_units.md#Rules Reference; user 2026-12-08
- [U] The action reduces the combined cost of the produced units by 4. The cost never drops below 0, and resources spent above the reduced cost are lost.
  src: card relics/sigma_forgotten; tirules R_producing_units.md#Rules Reference; user 2026-12-08
- [U] The card goes to the other player with the fewest victory points. A tie goes to the tied player earliest in initiative order, and the owner is never chosen, even when the owner has fewer victory points than everyone else.
  src: card relics/sigma_forgotten; tirules R_initiative_order.md#Rules Reference; user 2026-12-08
- [U] The card is exhausted to pay for the action. The give happens after the production window ends, produced or skipped, and the new owner receives the card exhausted. It readies in the status phase like every other relic.
  src: card relics/sigma_forgotten; tirules R_readied.md#Rules Reference; user 2026-12-08

## The Silver Flame

- [A] All official rulings apply unchanged: the Saar exception, The Fracture entering play regardless of the roll, and the "0" side counting as 10.
  src: card relics/thesilverflame; tirules C_relics.md#The Silver Flame
- [C] If the purged home system contains the Plenary Orbital or Tyrant's Lament, the unit is removed with the system and its relic card is purged. Reasoning: purging the system removes every unit in it.
  src: card relics/thesilverflame; card units/plenaryorbital; ticket T-0185
- [U] The PAX text changes the ACTION: the card is purged only on a 10. On any other result its owner's home system is purged, the card is placed next to the game board (nobody owns it: it cannot be traded or used again) and its owner cannot score public objectives except while they control a planet in a player's home system ("a player's home system" = any player's, off-board homes included; every planet of such a system counts, and coexistence counts as control). The permission lasts the rest of the game; secret objectives are unaffected.
  src: card relics/thesilverflame; user 2026-12-08

## The Triad

- [A] All official rulings apply unchanged: The Triad is not a planet for other effects and cannot be elected; planet-readying effects ready it, and it may be used to vote. It is the fourth fragment type, Maw of Worlds does not exhaust it, and the Saar player gains no trade good from Scavenge when they gain The Triad.
  src: card relics/thetriad; tirules C_relics.md#The Triad
- [C] The Syncretone is a second pseudo-planet, so a player holding both may exhaust both to vote. Reasoning: each card grants its own votes.
  src: card relics/absol_syncretone; card relics/thetriad; ticket T-0185

## Open questions

None open.

## Implementation gaps

Not rulings: clauses whose text is clear but that have no engine route yet (fix tickets to follow).

None. (Maw of Worlds' "would exhaust" substitution and Lightrail Ordnance's "at any time" purge were
closed by T-0199: `core/exhaust.py` announces every technology / legendary card exhaustion and the relic
offers the swap, and `POST /relic/use` runs the declared at-any-time relic ability.)
