# PAX 1.0 Agendas

Our own rulings for the PAX 1.0 agenda deck: the 60 Absol agenda entries chosen in
`assets/config/pax.json` (`decks.agenda`). They apply only in a PAX game
(`decks.content_set == "pax-1.0"`); an official game never reads them. Authority inside a PAX game: the
PAX card text in `assets/` first, then this file, then `docs/rules_tirules/`, then
`docs/rules/R<NN>.md` (`R67.md` = PAX).

Classes: **[A]** an official ruling carried over (the PAX card keeps the official text, or changes only
numbers or adds a clause that does not touch the point); **[B]** an analogy to an official ruling for a
component that works the same way; **[C?]** a proposed ruling for an interaction nobody ruled on, **not
in force** until reviewed, so it is not coded; **[C]** a reading that the card text or a recorded
decision in a ticket settles; **[U]** a user decision. Every point cites a resolvable `src`.

Fifty deck entries keep an official id and replace that card (`assets/config/pax.json`,
`replaces.agendas`); seven cards are Absol additions: Affirmation of Divine Right, Discretionary
Spending, Emergency Session (four copies), Hyperlane Development Program, Pax Magnifica, Bellum
Gloriosum, Preservation of Historical Sites and Term Limits. No PAX agenda repeats its official text
word for word, so no section carries an official heading unchanged. The registry entry for Affirmation
of Divine Right spells the name "Affimation"; the heading here uses the card's real name.

## Agendas (general)

- [A] Abstaining means casting no votes; it is no vote for any outcome, and an outcome may still affect players who abstained.
  src: absol-faq 8 Agenda Phase
- [A] A player with no votes to cast or one who cannot vote is not abstaining, and is not counted among the players voting on the agenda.
  src: absol-faq 8 Agenda Phase; absol-faq Agenda Phase
- [A] An effect that lets a player vote while they are unable counts only if they use it; a player who does not use it is considered unable to vote.
  src: absol-faq 8 Agenda Phase
- [A] When several players tie for an effect of the resolved outcome, the speaker chooses one of them.
  src: absol-faq 8 Agenda Phase; absol-faq Agenda Phase
- [A] If the outcome needs an action from a player who voted for a different outcome, and nobody voted for that different outcome, the speaker performs the action.
  src: absol-faq 8 Agenda Phase
- [A] If all players abstain, the speaker counts as the player who cast the most votes for the resolved outcome.
  src: absol-faq 8 Agenda Phase; absol-faq Agenda Phase
- [A] An outcome that exhausts a strategy card first returns the trade goods on that card to the supply, then exhausts the card.
  src: absol-faq 8 Agenda Phase
- [A] During the agenda phase, an outcome that changes several players' victory points resolves in speaker order.
  src: tirules R_agenda_phase.md#Notes
- [C] A control token placed on a law comes from the player's reinforcements and returns there when the token is spent or the law leaves play.
  src: ticket T-0125

## Anti-Intellectual Revolution

Official rulings dropped: all five official rulings cover the official For (destroy a ship after research) and the official Against (exhaust a planet per technology), and the PAX card keeps neither.

- [C] While the law is For every printed prerequisite symbol counts twice, so a technology with one red symbol needs two red technologies; the printed card does not change.
  src: card agendas/absol_revolution; ticket T-0126
- [C] A player returns one of their technologies with the highest printed prerequisite count, and chooses among ties.
  src: card agendas/absol_revolution; ticket T-0126
- [C] The Against destroys units on the game board whose printed costs add up to at least 6; a player with less than 6 on the board destroys all of their units there.
  src: card agendas/absol_revolution; ticket T-0126

## Archived Secret

- [A] A player with three scored secret objectives may draw another one, and the extra card is shuffled back into the secret objective deck.
  src: card agendas/absol_secret; tirules C_agendas.md#Archived Secret
- [A] If the player draws Drive the Debate this way, they cannot score it immediately, because the timing window has passed.
  src: card agendas/absol_secret; tirules C_agendas.md#Archived Secret
- [C] The other top voter is the player with the most votes for the elected player, excluding the elected player; when nobody else voted for them, no note is given.
  src: card agendas/absol_secret; ticket T-0122

## Armed Forces Standardization

- [A] If the Mahact player is elected, they choose which command tokens leave their fleet pool, and other players' tokens in that pool return to those players' reinforcements.
  src: card agendas/absol_standardization; tirules C_agendas.md#Armed Forces Standardization
- [C] The other top voter hands one promissory note to the elected player, and that clause runs after the command tokens are set.
  src: card agendas/absol_standardization; ticket T-0122

## Arms Reduction

- [A] The For destroys only dreadnoughts and cruisers; fighters and ground forces left over capacity in a space area are removed, not destroyed.
  src: card agendas/absol_reduction; tirules C_agendas.md#Arms Reduction
- [C] Trade goods are paid for the ships actually destroyed: 2 per dreadnought and 1 per cruiser, the cruisers counted rounding up and each player picking which ones die.
  src: card agendas/absol_reduction; ticket T-0122
- [C] The top For voter adds one command token to their strategy pool from reinforcements; a player with an empty reinforcement pool gains nothing.
  src: card agendas/absol_reduction; ticket T-0122; tirules R_command_tokens.md#Rules Reference
- [A] The Against research is normal research, so the unit upgrade must meet its prerequisites.
  src: card agendas/absol_reduction; tirules R_technology.md#Notes
- [C] The placement needs a system that holds only the voter's own units, with at least one of their ships in the space area, and a ship still in reinforcements.
  src: card agendas/absol_reduction; ticket T-0122
- [U] The top voter places 1 dreadnought or 2 cruisers even when they do not research a unit upgrade, or cannot research one.
  src: card agendas/absol_reduction; ticket T-0123; user 2026-12-07

## Articles of War

- [A] Mechs lose every printed ability except SUSTAIN DAMAGE, including BOMBARDMENT, SPACE CANNON and PRODUCTION; cost, combat values and extra dice stay.
  src: card agendas/absol_articleswar; tirules C_agendas.md#Articles of War
- [C] A token spent while a tactical action runs ignores the law for every player during that action, not only for the holder.
  src: card agendas/absol_articleswar; ticket T-0125
- [C] The top Against voter places any number of mechs from reinforcements as one optional offer per mech.
  src: card agendas/absol_articleswar; ticket T-0125

## Checks and Balances

Official rulings dropped: the official Against (each player readies three planets) is not in the PAX card.

- [A] Players choose strategy cards in the normal order, and each gives the chosen card to a player who does not yet have their full number; a player keeps the card only when nobody can receive it.
  src: card agendas/absol_checks; tirules C_agendas.md#Checks and Balances
- [A] A player who was given a strategy card still chooses a card on their turn and gives it away.
  src: card agendas/absol_checks; tirules C_agendas.md#Checks and Balances
- [A] Public Disgrace may be played after a player announced which player receives the card; that player then chooses a different card.
  src: card agendas/absol_checks; tirules C_agendas.md#Checks and Balances
- [C] The Against removes the control tokens of every revealed public objective and returns every scored secret objective to the deck; the victory points stay and an objective may be scored again.
  src: card agendas/absol_checks; ticket T-0125; ticket T-0190
- [C] A token holder may keep the card they chose only while they hold no strategy card.
  src: card agendas/absol_checks; ticket T-0125

## Clandestine Operations

- [A] A removed command token may come from any pool on the command sheet.
  src: card agendas/absol_operations; tirules C_agendas.md#Clandestine Operations
- [C] The player to the left is the next player clockwise, and the removing player chooses which pool to take from.
  src: card agendas/absol_operations; ticket T-0123
- [C] The top For voter splits the two gained command tokens between their pools themselves.
  src: card agendas/absol_operations; ticket T-0123
- [C] The speaker token moves before any command token is removed.
  src: card agendas/absol_operations; ticket T-0123

## Classified Document Leaks

- [A] When only one secret objective is in play, players may vote only for it or abstain; with no votes the speaker decides for it, and riders may still be played.
  src: card agendas/absol_leak; tirules C_agendas.md#Classified Document Leaks
- [A] The elected objective becomes a public objective and stops being a secret, and it leaves the original player's secret objective limit.
  src: card agendas/absol_leak; tirules C_agendas.md#Classified Document Leaks
- [A] The original owner of the elected secret objective cannot score it again once it is public.
  src: card agendas/absol_leak; tirules C_agendas.md#Classified Document Leaks
- [A] If the law is discarded, the elected objective stays in play, is not returned to its owner and cannot be scored.
  src: card agendas/absol_leak; tirules C_agendas.md#Classified Document Leaks
- [A] The limit of one objective per combat covers the elected objective and the player's own secret objectives together.
  src: card agendas/absol_leak; tirules C_agendas.md#Classified Document Leaks
- [A] A Firmament control token on the elected objective gives no victory point and blocks a second score.
  src: card agendas/absol_leak; tirules C_agendas.md#Classified Document Leaks
- [C] The top voter draws the two action cards when they cannot score, and the original owner always falls into that case.
  src: card agendas/absol_leak; ticket T-0123

## Colonial Redistribution

Official rulings dropped: the official ruling that the controller may choose themselves no longer holds, because the PAX text asks for "one other player".

- [A] A planet that contains neutral infantry cannot be elected, because votes are cast for a planet a player controls.
  src: card agendas/absol_redistribution; tirules C_agendas.md#Colonial Redistribution
- [A] If Demilitarized Zone is attached to the elected planet, the infantry are not placed there and control stays with the original controller.
  src: card agendas/absol_redistribution; tirules C_agendas.md#Colonial Redistribution
- [C] The controller places every removed unit, whatever its owner, on one planet they control in their home system.
  src: card agendas/absol_redistribution; ticket T-0122
- [C] The other player with the fewest victory points is chosen from the players other than the controller, and their three infantry are optional.
  src: card agendas/absol_redistribution; ticket T-0122

## Committee Formation

- [A] The card resolves after the riders, and a rider resolves when its predicted outcome matches the player the card elected.
  src: card agendas/absol_formation; tirules C_agendas.md#Committee Formation
- [A] Confusing Legal Text and Confounding Legal Text may be played after the card was discarded to change the elected player, which cancels the card's effect.
  src: card agendas/absol_formation; tirules C_agendas.md#Committee Formation
- [A] Deadly Plot may be played after the card was discarded to discard the agenda without resolving it.
  src: card agendas/absol_formation; tirules C_agendas.md#Committee Formation
- [A] The Nekro player may own and resolve the card even though they cannot vote.
  src: card agendas/absol_formation; tirules C_agendas.md#Committee Formation
- [C] The owner discards the card before the vote, chooses the elected player without a vote, and counts as the top voter for that outcome.
  src: card agendas/absol_formation; ticket T-0125
- [C] The elected player gives one note to each other player who voted for them, from most votes to fewest.
  src: card agendas/absol_formation; ticket T-0122

## Compensated Disarmament

Official rulings dropped: the official ruling that each destroyed unit pays one trade good is void, because a mech now pays two.

- [A] All trade goods are gained together.
  src: card agendas/absol_disarmament; tirules C_agendas.md#Compensated Disarmament
- [A] A planet with no ground forces on it can be elected.
  src: card agendas/absol_disarmament; tirules C_agendas.md#Compensated Disarmament
- [A] Structures are not affected.
  src: card agendas/absol_disarmament; tirules C_agendas.md#Compensated Disarmament
- [A] The Titans of Ul's Hel-Titans are also ground forces, so they are removed.
  src: card agendas/absol_disarmament; tirules C_agendas.md#Compensated Disarmament
- [A] With coexisting units on the planet, the controller gains the trade goods for every removed unit.
  src: card agendas/absol_disarmament; tirules C_agendas.md#Compensated Disarmament
- [C] A ground force that is also a structure pays no trade goods, because the card counts infantry and mechs only.
  src: card agendas/absol_disarmament; ticket T-0122
- [C] The other top voter is read before the units leave the planet.
  src: card agendas/absol_disarmament; ticket T-0122

## Conventions of War

- [A] The law blocks the BOMBARDMENT ability only; the Tactical Bombardment action card and the Stellar Converter relic still reach cultural planets.
  src: card agendas/absol_conventionswar; tirules C_agendas.md#Conventions of War
- [C] The other player with the most cultural planets excludes the giver, and ties go in speaker order.
  src: card agendas/absol_conventionswar; ticket T-0123

## Covert Legislation

- [A] A hidden agenda that would be replaced when revealed, such as Miscount Disclosed, is resolved by its own text, and the speaker draws another agenda.
  src: card agendas/absol_covert; tirules C_agendas.md#Covert Legislation
- [A] Effects that happen when or after an agenda is revealed wait until the speaker announced the possible outcomes of the hidden agenda.
  src: card agendas/absol_covert; tirules C_agendas.md#Covert Legislation
- [A] If Veto discards Covert Legislation, both it and the hidden agenda are discarded.
  src: card agendas/absol_covert; tirules C_agendas.md#Covert Legislation
- [A] Confusing Legal Text, Confounding Legal Text and Deadly Plot must be played before the hidden agenda is revealed.
  src: card agendas/absol_covert; tirules C_agendas.md#Covert Legislation
- [A] The speaker may still vote on Covert Legislation.
  src: card agendas/absol_covert; tirules C_agendas.md#Covert Legislation
- [C] A hidden Emergency Session is played as normal, which places it in the common play area, and the speaker then draws the next card, also hidden.
  src: card agendas/absol_covert; ticket T-0191
- [C] A second Emergency Session found as the replacement repeats the clause.
  src: card agendas/absol_covert; ticket T-0191
- [C] A hidden Emergency Session drawn by an Executive Order grants nothing there, so it is discarded and the speaker draws again, still hidden.
  src: card agendas/absol_covert; ticket T-0191; rules R51.md §51.11
- [C] A Veto of Covert Legislation does not remove an Emergency Session already in the common play area, because that card entered play before the hidden agenda was announced.
  src: card agendas/absol_covert; ticket T-0191
- [C] When Covert Legislation is drawn from the bottom of the deck, the hidden agenda comes from the bottom too, and so does every replacement draw.
  src: card agendas/covert; ticket T-0191

## Economic Equality

- [A] The Mentak player may resolve Pillage against each neighbour when the For outcome returns the trade goods.
  src: card agendas/absol_equality; tirules C_agendas.md#Economic Equality
- [C] The commodity value of 3 is a set value that replaces the faction value and ignores modifiers, and a player above it returns the excess commodities to the supply.
  src: card agendas/absol_equality; ticket T-0122; ticket T-0190; tirules C_relics.md#Dynamis Core
- [C] Returning the trade goods is a forced return, not a spend.
  src: card agendas/absol_equality; ticket T-0122
- [C] Against: every other player loses one trade good per three the top voter gained, rounding down.
  src: card agendas/absol_equality; ticket T-0122

## Enforced Travel Ban

Official rulings dropped: the official Against (destroy each PDS in or next to a wormhole system) is replaced by the trade goods and commodities clause.

- [A] The law does not affect the Creuss player.
  src: card agendas/absol_travelban; tirules C_agendas.md#Enforced Travel Ban
- [A] The law blocks only movement through the normal adjacency of wormholes; another effect that creates adjacency still allows movement between those systems.
  src: card agendas/absol_travelban; tirules C_agendas.md#Enforced Travel Ban
- [A] Units cannot move through wormholes by effects outside the movement step, such as a retreat.
  src: card agendas/absol_travelban; tirules C_agendas.md#Enforced Travel Ban
- [A] SPACE CANNON may still be used through wormholes, and players stay neighbours through systems adjacent by wormholes.
  src: card agendas/absol_travelban; tirules C_agendas.md#Enforced Travel Ban
- [C] Any holder of a control token may discard it at any time so that the active player ignores the law for their turn.
  src: card agendas/absol_travelban; ticket T-0125

## Executive Sanctions

- [A] The law does not affect the Yssaril player.
  src: card agendas/absol_sanctions; tirules C_agendas.md#Executive Sanctions
- [A] Neural Motivator still raises the hand limit, counted from the law's new baseline of 5 for a token holder or 3 for everyone else.
  src: card agendas/absol_sanctions; absol-faq Executive Sanctions

## Fleet Regulations

- [A] When the law resolves, command tokens above the new limit return to reinforcements and cannot move to another pool, and ships above the new fleet pool limit are removed.
  src: card agendas/absol_regulations; tirules C_agendas.md#Fleet Regulations
- [A] The law does not prevent the Letnev player from using Armada, so Armada still raises the number of non-fighter ships a system can hold.
  src: card agendas/absol_regulations; tirules C_agendas.md#Fleet Regulations
- [A] The Mahact player may use Edict at the limit and then returns one command token from the fleet pool to reinforcements.
  src: card agendas/absol_regulations; tirules C_agendas.md#Fleet Regulations

## Galactic Crisis Pact

- [A] If Leadership is elected, players may still spend influence to gain extra command tokens with its secondary ability.
  src: card agendas/absol_crisis; tirules C_agendas.md#Galactic Crisis Pact
- [A] The secondary ability resolves immediately, during the agenda phase.
  src: card agendas/absol_crisis; tirules C_agendas.md#Galactic Crisis Pact
- [A] Players still pay the influence or resource costs of the Leadership, Warfare and Technology secondaries, and the planets used ready at the end of the agenda phase.
  src: card agendas/absol_crisis; tirules C_agendas.md#Galactic Crisis Pact
- [A] If Technology is elected, a player may exhaust a technology specialty planet to ignore a prerequisite; the planet readies at the end of the agenda phase.
  src: card agendas/absol_crisis; tirules C_agendas.md#Galactic Crisis Pact
- [A] A player may exhaust AI Development Algorithm to ignore a prerequisite on a unit upgrade, and that technology does not ready at the end of the agenda phase.
  src: card agendas/absol_crisis; tirules C_agendas.md#Galactic Crisis Pact
- [A] A strategy card a player holds because of Political Stability may be elected.
  src: card agendas/absol_crisis; tirules C_agendas.md#Galactic Crisis Pact
- [C] Instead is exclusive: a top voter who resolved the free secondary cannot also buy the primary with a strategy token.
  src: card agendas/absol_crisis; ticket T-0124

## Homeland Defense Act

Official rulings dropped: the official ruling about removing PDS when the law is discarded has no subject, because the PAX card does not lift the limit of two PDS per planet.

- [A] The top For voter may place two PDS, because the law's own extra placement applies to their placement too.
  src: card agendas/absol_defenseact; absol-faq Homeland Defense Act
- [C] The extra PDS is offered on every placement of one or more PDS, on the same planet.
  src: card agendas/absol_defenseact; ticket T-0126

## Imperial Arbiter

- [A] In a three- or four-player game the owner chooses which of their strategy cards is swapped.
  src: card agendas/absol_arbiter; tirules C_agendas.md#Imperial Arbiter
- [C] The law stays in play and the owner may use it once per strategy phase.
  src: card agendas/absol_arbiter; ticket T-0124
- [C] Paying with a planet of higher influence than the declared amount is legal, and the influence actually spent caps the target's initiative.
  src: card agendas/absol_arbiter; ticket T-0124

## Incentive Program

Official rulings dropped: the C_agendas.md#Incentive Program heading holds no rulings, so the official deck gives nothing to carry.

- [U] The top voter chooses between scoring the revealed objective and drawing the action cards, and a voter who cannot score draws with no choice.
  src: card agendas/absol_incentive; user 2026-12-06; ticket T-0130
- [C] Scoring the objective uses its normal requirements and payment, and the agenda phase does not block the score.
  src: card agendas/absol_incentive; ticket T-0130

## Ixthian Artifact

- [A] A player must still meet the prerequisites of the technologies they research, and the first technology may satisfy a prerequisite of the second.
  src: card agendas/absol_artifact; tirules C_agendas.md#Ixthian Artifact
- [A] A player may exhaust a planet with a technology specialty to ignore a prerequisite; the planet readies at the end of the agenda phase.
  src: card agendas/absol_artifact; tirules C_agendas.md#Ixthian Artifact
- [A] AI Development Algorithm may be exhausted to ignore a prerequisite on a unit upgrade, and it does not ready at the end of the agenda phase.
  src: card agendas/absol_artifact; tirules C_agendas.md#Ixthian Artifact
- [A] A player with three or fewer units in a system adjacent to Mecatol Rex destroys all of their units in that system.
  src: card agendas/absol_artifact; tirules C_agendas.md#Ixthian Artifact
- [A] All units are destroyed simultaneously.
  src: card agendas/absol_artifact; tirules C_agendas.md#Ixthian Artifact
- [A] Quantum Entanglement does not add systems adjacent to Mecatol Rex, while a Hil Colish in the Mecatol Rex system makes the Creuss home system and the Creuss Gate adjacent.
  src: card agendas/absol_artifact; tirules C_agendas.md#Ixthian Artifact
- [A] To cast votes against the agenda or to play a rider on it is to commit heresy.
  src: card agendas/absol_artifact; tirules C_agendas.md#Ixthian Artifact
- [B] The 0 on the die counts as 10, so a 0 destroys units instead of granting research. Why the same: the card reads one d10 result, as Heart of Ixth does.
  src: card agendas/absol_artifact; tirules C_relics.md#Heart of Ixth
- [C] The Against attaches the card to Mecatol Rex; its controller gains one victory point and loses one on losing control, and the next controller gains one.
  src: card agendas/absol_artifact; ticket T-0123

## Judicial Abolishment

Official rulings dropped: the official election rulings (one law in play, riders) describe the official election, which the PAX card does not hold.

- [C] The For is a start-of-the-agenda-phase offer from the speaker, shown only when they can pay 6 influence and a law is in play.
  src: card agendas/absol_abolishment; ticket T-0123
- [C] Against: the top Against voter is treated as the law's top voter and chooses its outcome, and the law resolves in its own tally, so it never reads the Abolishment votes.
  src: card agendas/absol_abolishment; ticket T-0123
- [C] Non-law cards revealed on the way return to the bottom of the deck shuffled among themselves, and the search stops with a note when the deck holds no law.
  src: card agendas/absol_abolishment; ticket T-0123

## Minister of Antiquities

Official rulings dropped: the C_agendas.md#Minister of Antiquities heading holds no rulings, so the official deck gives nothing to carry.

- [A] The owner does not need to meet a public objective's requirements to draw a relic instead; they may draw with no public objective left to score, or without controlling all planets in their home system.
  src: card agendas/absol_minsantique; absol-faq Minister of Antiquities
- [A] With Incentive Program, an owner who draws a relic and does not meet the objective's requirements still draws the action cards.
  src: card agendas/absol_minsantique; absol-faq Minister of Antiquities
- [C] The free Imperial secondary is the strategy card's secondary ability, resolved with no command token.
  src: card agendas/absol_minsantique; ticket T-0124

## Minister of Commerce

- [A] The card triggers when the owner's commodities are replenished by any game effect; gaining a fixed number of commodities does not trigger it.
  src: card agendas/absol_minscomm; tirules C_agendas.md#Minister of Commerce
- [A] The owner gains the trade goods even while already at their commodity value, and all trade goods are gained together.
  src: card agendas/absol_minscomm; tirules C_agendas.md#Minister of Commerce
- [A] The trade goods for the owner's neighbours are gained all at once, so an effect that reacts to one gain sees a single gain.
  src: card agendas/absol_minscomm; absol-faq Minister of Commerce

## Minister of Exploration

Official rulings dropped: the official ruling about gaining trade goods for several planets in one invasion refers to a clause the PAX card does not keep.

- [C] The extra command token from the Leadership secondary comes from reinforcements, and the owner chooses the pool.
  src: card agendas/absol_minsexp; ticket T-0124
- [C] After a tactical action the owner may explore one frontier token or one planet with their units in the active system, and the offer appears only when such a target exists.
  src: card agendas/absol_minsexp; ticket T-0124

## Minister of Industry

Official rulings dropped: the official rulings about placing a space dock and using PRODUCTION in that system describe the official text, which the PAX card replaces.

- [C] The +4 applies to every space dock the owner has, the PAX dock variants included.
  src: card agendas/absol_minsindus; ticket T-0124

## Minister of Peace

- [A] Once the owner resolves the card, the active player cannot use "after you activate a system" abilities, and no player can use "after another player activates" abilities.
  src: card agendas/absol_minspeace; tirules C_agendas.md#Minister of Peace
- [A] The active player may still use "at the end of your turn" abilities when the owner ends their turn.
  src: card agendas/absol_minspeace; tirules C_agendas.md#Minister of Peace
- [A] The owner does not need units in the active system; one unit of any other player there is enough.
  src: card agendas/absol_minspeace; tirules C_agendas.md#Minister of Peace
- [C] The offer exists only while the owner holds a strategy token and a giveable note for the active player, and the law stays in play.
  src: card agendas/absol_minspeace; ticket T-0124

## Minister of Policy

Official rulings dropped: the three official rulings (the extra draw in the status phase, Scheming, Neural Motivator) describe the official one-card draw, which the PAX deal replaces.

- [C] The deal replaces the random draw for every player: the owner looks at one card per player plus one, keeps two and gives one to each other player, and a player who may draw more than one card draws the extra cards as normal.
  src: card agendas/absol_minspolicy; ticket T-0124

## Minister of Sciences

Official rulings dropped: the C_agendas.md#Minister of Sciences heading holds no rulings, so the official deck gives nothing to carry.

- [C] The owner resolves the secondary ability of the Technology strategy card without spending a command token.
  src: card agendas/absol_minssci; ticket T-0124
- [C] The no-resources clause covers both abilities of the Technology strategy card, because the card names the strategy card rather than one ability.
  src: card agendas/absol_minssci; tirules C_agendas.md#Minister of Sciences

## Minister of War

Official rulings dropped: the three official rulings about performing an action and one more action describe the official trigger, which the PAX ACTION replaces.

- [C] The ACTION is a component action: it uses the turn's action and exhausts the card, so it is available once per round.
  src: card agendas/absol_minswar; ticket T-0124

## Miscount Disclosed

- [A] When only one law is in play, players may vote only for it or abstain; with no votes the speaker decides, and riders may still be played.
  src: card agendas/absol_miscount; tirules C_agendas.md#Miscount Disclosed
- [A] The elected law remains in play while it is being voted on.
  src: card agendas/absol_miscount; tirules C_agendas.md#Miscount Disclosed
- [A] Riders on Miscount Disclosed resolve after the law is elected; the elected law is then treated as revealed, and riders on it may be played.
  src: card agendas/absol_miscount; tirules C_agendas.md#Miscount Disclosed
- [A] Veto and Quash may be played on the elected law, which is then discarded and replaced.
  src: card agendas/absol_miscount; tirules C_agendas.md#Miscount Disclosed
- [A] If Classified Document Leaks is elected and no other secret objective can be elected, it is discarded and replaced.
  src: card agendas/absol_miscount; tirules C_agendas.md#Miscount Disclosed
- [A] Planets are not readied between the two votes, and the revote does not use up the second agenda, so a phase may vote on three agendas.
  src: card agendas/absol_miscount; tirules C_agendas.md#Miscount Disclosed
- [A] Deadly Plot may be played after the vote on Miscount Disclosed or after the vote on the elected law.
  src: card agendas/absol_miscount; tirules C_agendas.md#Miscount Disclosed
- [A] A player who made a transaction during Miscount Disclosed may make another one during the revote.
  src: card agendas/absol_miscount; tirules C_agendas.md#Miscount Disclosed
- [A] The extra votes go to the player who cast the most votes on Miscount Disclosed to elect the law that is re-voted.
  src: card agendas/absol_miscount; absol-faq Miscount Disclosed

## Mutiny

- [A] Whichever outcome resolves, players gain or lose victory points in speaker order.
  src: card agendas/absol_mutiny; tirules C_agendas.md#Mutiny
- [A] A player who cannot vote or has no votes is not counted when checking whether all players voted For or Against; only the players who voted or abstained are counted.
  src: card agendas/absol_mutiny; absol-faq Mutiny
- [C] The speaker named in the "all players voted For" clause is the player who took the speaker token.
  src: card agendas/absol_mutiny; ticket T-0123
- [C] The other top Against voter excludes the speaker, and a For voter with no note in hand gives none.
  src: card agendas/absol_mutiny; ticket T-0123

## New Constitution

Official rulings dropped: the official ruling about planets in another player's home system belongs to the official For, which the PAX card replaces.

- [C] The revealed law enters play only if the revote resolves it For, so it is not a law in play during the vote.
  src: card agendas/absol_constitution; ticket T-0123
- [C] The other agendas revealed while searching are shuffled back into the agenda deck.
  src: card agendas/absol_constitution; ticket T-0123
- [C] Against: each Against voter and abstainer chooses both the receiver (a For voter) and the note, and gives none when their hand is empty.
  src: card agendas/absol_constitution; ticket T-0123

## Nexus Sovereignty

- [A] The law does not affect the Creuss player.
  src: card agendas/absol_nexus; tirules C_agendas.md#Nexus Sovereignty
- [A] Units cannot move through the alpha and beta wormholes in the nexus by effects outside the movement step, such as a retreat.
  src: card agendas/absol_nexus; tirules C_agendas.md#Nexus Sovereignty
- [A] DEEP SPACE CANNON may still produce hits through a wormhole during the Space Cannon Offense step, and players stay neighbours through wormhole systems.
  src: card agendas/absol_nexus; tirules C_agendas.md#Nexus Sovereignty
- [C] The controller of Mallice may spend 1 influence at any time so that the active player ignores the law for their turn.
  src: card agendas/absol_nexus; ticket T-0125

## Political Censure

- [A] An elected player may play Confusing Legal Text before the card resolves.
  src: card agendas/absol_censure; tirules C_agendas.md#Political Censure
- [A] If Miscount Disclosed elects the card, the previous owner loses one victory point when they lose it and the new owner gains one.
  src: card agendas/absol_censure; tirules C_agendas.md#Political Censure
- [A] While the law is voted on again it stays in play, so the current owner still cannot play action cards until the vote resolves.
  src: card agendas/absol_censure; tirules C_agendas.md#Political Censure
- [A] The law blocks action cards and leaves strategy cards alone, and the owner cannot discard it themselves.
  src: card agendas/absol_censure; tirules C_agendas.md#Political Censure
- [C] "Cannot take or receive the speaker token" means a gift of the token does not happen, and an elected speaker passes it to the other top voter.
  src: card agendas/absol_censure; ticket T-0125

## Prophecy of Ixth

- [A] An effect that produces units without a unit using PRODUCTION does not make the owner return the card.
  src: card agendas/absol_prophecy; tirules C_agendas.md#Prophecy of Ixth
- [C] The common play area is the law in play with no player as its owner, and a player who produces 4 or more fighters takes it from there.
  src: card agendas/absol_prophecy; ticket T-0123
- [C] The redirection of the owner's fighter hits to non-fighter ships applies only while the owner's fighters are in the combat system.
  src: card agendas/absol_prophecy; ticket T-0123

## Public Execution

Official rulings dropped: the official ruling about resolving the card during the action phase loses its subject, because the PAX text has no voting ban.

- [A] The Yssaril player's Crafty ability does not stop the discard when they are elected, because the discard is not the hand limit.
  src: card agendas/absol_execution; tirules C_agendas.md#Public Execution
- [C] The elected player is not blocked from voting; that clause of the official card is not in the PAX text.
  src: card agendas/absol_execution; ticket T-0122
- [C] The takers are the players who voted for the elected player, in vote order, and each may take one card or nothing.
  src: card agendas/absol_execution; ticket T-0122

## Publicize Weapon Schematics

Official rulings dropped: the official war sun rulings (first to gain, Muaat Prototype War Sun, Nekro Valefar) belong to a law that named war suns, and the PAX card elects any owned non-faction unit upgrade.

- [A] A unit from an unused player colour is placed on the card to mark the elected unit type.
  src: card agendas/absol_schematics; absol-faq Publicize Weapon Schematics
- [C] The elected technology is the law's value: every player may ignore the prerequisites of unit upgrades of that unit type, that unit upgrade loses SUSTAIN DAMAGE, and the top voter may gain one unit upgrade of that type.
  src: card agendas/absol_schematics; ticket T-0123
- [B] The top voter's new unit upgrade needs no prerequisites. Why the same: a technology gained by an effect ignores prerequisites, as R_technology notes say for any gain.
  src: card agendas/absol_schematics; tirules R_technology.md#Notes; ticket T-0123

## Rearmament Agreement

- [A] A player who controls no planet in their home system does not place a mech.
  src: card agendas/absol_agreement; tirules C_agendas.md#Rearmament Agreement
- [A] A player with no mech left in reinforcements may remove one from a system without their command token and place that mech instead, undamaged.
  src: card agendas/absol_agreement; tirules C_agendas.md#Rearmament Agreement
- [A] A player with no mech on the game board is unaffected by the Against outcome.
  src: card agendas/absol_agreement; tirules C_agendas.md#Rearmament Agreement
- [C] The top For voter's extra mech goes on a planet they control, and the fleet token follows only when that mech was really placed.
  src: card agendas/absol_agreement; ticket T-0126
- [C] The top Against voter places one strategy token per two planets they control without ground forces, rounding down.
  src: card agendas/absol_agreement; ticket T-0126

## Regulated Conscription

Official rulings dropped: the C_agendas.md#Regulated Conscription heading holds no rulings, so the official deck gives nothing to carry.

- [C] The other player with the most industrial planets excludes the giver, and ties go in speaker order.
  src: card agendas/absol_conscription; ticket T-0123
- [C] The industrial planets are exhausted once, at the start of the next strategy phase.
  src: card agendas/absol_conscription; ticket T-0123

## Representative Government

Official rulings dropped: the C_agendas.md#Representative Government heading holds no rulings, so the official deck gives nothing to carry.

- [C] Every exhausted planet casts one vote, including a planet with 0 influence; Mecatol Rex casts one more, and no other source adds a vote.
  src: card agendas/absol_government; ticket T-0125
- [C] The Shard of the Throne never adds its two votes while this law is For, because the law bars additional votes from other sources.
  src: card agendas/absol_government; card relics/absol_shardofthethrone2; ticket T-0125

## Research Grant Reallocation

Official rulings dropped: the official fleet-pool rulings belong to a clause the PAX card does not have.

- [A] The elected player researches a non-faction technology normally: its prerequisites apply, a technology specialty planet or AI Development Algorithm may skip them, and the player pays no resources.
  src: card agendas/absol_grant; tirules R_technology.md#Notes; ticket T-0122
- [C] The other top voter pays 2 trade goods per prerequisite of that technology to gain it, and the offer is skipped when they already own it or cannot pay.
  src: card agendas/absol_grant; ticket T-0122

## Search Warrant

- [A] A player with three scored secret objectives may draw another one, and the extra card is shuffled back into the deck.
  src: card agendas/absol_warrant; tirules C_agendas.md#Search Warrant
- [A] A player at three secret objectives has the drawn card revealed before they choose which to discard, both when elected and later.
  src: card agendas/absol_warrant; tirules C_agendas.md#Search Warrant
- [A] Drive the Debate drawn this way cannot be scored immediately.
  src: card agendas/absol_warrant; tirules C_agendas.md#Search Warrant
- [C] The token holder is the non-elected player with the most votes for the elected player, and nobody places a token when no other player voted for them.
  src: card agendas/absol_warrant; ticket T-0125

## Seed of an Empire

Official rulings dropped: the official ruling gives the point to every tied player in speaker order, while the PAX card has the speaker pick one of them.

- [C] The speaker chooses among the players tied for the most or fewest victory points, and only the chosen player gains the point.
  src: card agendas/absol_seeds; ticket T-0122
- [C] The notes go from most to fewest votes, and players with equal votes keep the voting order.
  src: card agendas/absol_seeds; ticket T-0122

## Shared Research

Official rulings dropped: the official ruling about placing the token in a home system without planets belongs to the official Against.

- [A] The token comes from the player's reinforcements; a player with none in reinforcements has nothing taken, and no token is taken from their command sheet.
  src: card agendas/absol_shared; tirules C_agendas.md#Shared Research
- [C] The active player decides during their own tactical action whether an anomaly affects their movement, and an anomaly that contains a frontier token still does.
  src: card agendas/absol_shared; ticket T-0125

## Swords to Plowshares

Official rulings dropped: the official ruling that a planet with one infantry loses it and pays one trade good is void, because the PAX card rounds down.

- [A] All trade goods are gained together, so the Mentak player may use Pillage against each affected neighbour once.
  src: card agendas/absol_swords; tirules C_agendas.md#Swords to Plowshares
- [A] Mechs are ignored by the For.
  src: card agendas/absol_swords; tirules C_agendas.md#Swords to Plowshares
- [A] Neutral infantry are unaffected, because there is no neutral player.
  src: card agendas/absol_swords; tirules C_agendas.md#Swords to Plowshares
- [C] Half of the infantry on each planet is removed rounding down, so a planet with one infantry keeps it.
  src: card agendas/absol_swords; ticket T-0122
- [C] Against: only the top Against voter places the infantry, one on each planet they control.
  src: card agendas/absol_swords; ticket T-0122

## Unconventional Measures

Official rulings dropped: the C_agendas.md#Unconventional Measures heading holds no rulings, so the official deck gives nothing to carry.

- [A] The strategy card the top For voter chooses is exhausted through the card's outcome, so its trade goods return to the supply first.
  src: card agendas/absol_measures; absol-faq 8 Agenda Phase
- [B] "Each player who voted Against gains 1 command token": the token comes from the player's reinforcements, the player chooses the pool, and an empty pool grants nothing. Why the same: every gained token from reinforcements is capped by that pool.
  src: card agendas/absol_measures; tirules R_command_tokens.md#Rules Reference

## Wormhole Reconstruction

Official rulings dropped: the official Against (place a command token in every wormhole system with ships) is replaced, and the official ruling that Enforced Travel Ban has no effect no longer follows from the PAX text.

- [A] Against: with no vote for For, the speaker places the command tokens that the player with the most For votes would place.
  src: card agendas/absol_recon; absol-faq Wormhole Reconstruction
- [C] With Enforced Travel Ban in play, swapping alpha and beta wormholes has no effect on movement, because that law removes the wormhole effect on movement for both types.
  src: card agendas/absol_recon; tirules C_agendas.md#Enforced Travel Ban; tirules C_agendas.md#Wormhole Reconstruction

## Wormhole Research

Official rulings dropped: the official case of a system holding a delta and an alpha or beta wormhole, and the Vuil'raith flagship cases, belong to the old destruction clause.

- [A] A player with ships in a system holding a delta wormhole may research, and those ships are not destroyed.
  src: card agendas/absol_whresearch; tirules C_agendas.md#Wormhole Research
- [A] A player must still meet the prerequisites of the technology they research, and may use a technology specialty planet (which readies at the end of the agenda phase) or AI Development Algorithm (which does not).
  src: card agendas/absol_whresearch; tirules C_agendas.md#Wormhole Research
- [A] The Saar player's Floating Factories are not destroyed, because a space dock is not a ship.
  src: card agendas/absol_whresearch; tirules C_agendas.md#Wormhole Research
- [A] Ground forces in the space area are removed afterwards for lack of capacity and trigger no destroyed effects, while destroyed fighters do trigger them.
  src: card agendas/absol_whresearch; tirules C_agendas.md#Wormhole Research
- [C] The allowed prerequisite count is one per wormhole type present in the systems with the player's ships, so a system holding an alpha and a beta wormhole allows a technology with two prerequisites.
  src: card agendas/absol_whresearch; tirules C_agendas.md#Wormhole Research
- [B] The top For voter may gain a technology researched this way, and a gained technology needs no prerequisites. Why the same: a gained technology ignores prerequisites, as R_technology notes say.
  src: card agendas/absol_whresearch; tirules R_technology.md#Notes

## Affirmation of Divine Right

- [A] With the Against outcome in play, the Imperial primary still draws a secret objective for a player who controls Mecatol Rex (the victory point is blocked).
  src: card agendas/absol_affirmation; absol-faq Affirmation of Divine Right
- [C] The card stays with the laws and holds the Custodians token, and the player who scored the Custodians token loses one victory point.
  src: card agendas/absol_affirmation; ticket T-0126
- [C] If the law is discarded, the Mecatol Rex controller gains the Custodians token and one victory point, and the Custodians point is never scored twice in a game.
  src: card agendas/absol_affirmation; ticket T-0126
- [C] Mecatol Rex counts as a legendary planet while the law is For.
  src: card agendas/absol_affirmation; ticket T-0126
- [C] At the end of each strategy phase every other player gives one promissory note from their hand to the controller of Mecatol Rex, if able.
  src: card agendas/absol_affirmation; ticket T-0126

## Discretionary Spending

- [A] The effects may be resolved in any order, for example research, explore, research a second technology, then produce units.
  src: card agendas/absol_spending; absol-faq Discretionary Spending
- [A] With Agency Supply Network, the player finishes the agenda and every purchase first, then uses the PRODUCTION of a unit that did not produce during the agenda.
  src: card agendas/absol_spending; absol-faq Discretionary Spending
- [C] The purchases go in voting order, one decision at a time, and a system or planet may be chosen once per card.
  src: card agendas/absol_spending; ticket T-0126
- [C] The research is normal research, so the chosen technologies must meet their prerequisites.
  src: card agendas/absol_spending; ticket T-0126; tirules R_technology.md#Notes
- [C] Against: every player except the top Against voter loses half of their trade goods, rounding up, and the loss is not a spend.
  src: card agendas/absol_spending; ticket T-0126

## Emergency Session

- [A] After the second agenda, each copy of Emergency Session in the common play area is resolved one at a time until all copies have been resolved.
  src: card agendas/absol_emergency1; absol-faq 8 Agenda Phase
- [A] When the Against of Pax Magnifica, Bellum Gloriosum resolves, the Emergency Session window is skipped, and the cards stay in the common play area for the next agenda phase.
  src: card agendas/absol_emergency1; absol-faq Pax Magnifica, Bellum Gloriosum
- [C] The card is not an agenda: when revealed it goes to the common play area and the speaker reveals the next card for the same agenda slot.
  src: card agendas/absol_emergency1; ticket T-0126
- [C] Each copy in play adds one agenda after the phase's own agendas, and several copies stack.
  src: card agendas/absol_emergency1; ticket T-0126
- [C] A copy drawn by Executive Order grants no agenda and is discarded at once.
  src: card agendas/absol_emergency1; ticket T-0126
- [C] A copy is discarded once the additional agenda it granted has resolved.
  src: card agendas/absol_emergency1; ticket T-0126

## Hyperlane Development Program

- [C] The propulsion technology is researched, so its prerequisites apply, and a technology specialty planet or AI Development Algorithm may skip them as usual.
  src: card agendas/absol_hyperlane; ticket T-0126; tirules R_technology.md#Notes
- [C] A non-anomaly system with no planets costs no movement to move through, and the source and destination systems are not counted.
  src: card agendas/absol_hyperlane; ticket T-0126
- [C] Each player may let other players' ships pass through their ships in those systems, and the route opens only when every other player with ships there allows it.
  src: card agendas/absol_hyperlane; ticket T-0126
- [C] Against: the top Against voter places one cruiser or destroyer in each system that holds their ships and no planets or anomalies, for as long as they have ships in reinforcements.
  src: card agendas/absol_hyperlane; ticket T-0126

## Pax Magnifica, Bellum Gloriosum

- [A] Against: the Emergency Session window is skipped, and those cards stay in the common play area for the next agenda phase.
  src: card agendas/absol_pax; absol-faq Pax Magnifica, Bellum Gloriosum
- [C] Against: after the outcome the phase skips to the Ready Planets step, and the riders and card decisions of this agenda finish first.
  src: card agendas/absol_pax; ticket T-0126
- [C] Each player reveals each Ceasefire in their hand and gives each own-colour Ceasefire to another player in voting order, one note each.
  src: card agendas/absol_pax; ticket T-0126
- [C] The ban on receiving one's own Ceasefire covers every hand-over, not only transactions, and blocks only the receiver's own colour.
  src: card agendas/absol_pax; ticket T-0126
- [C] Against: every player may open the ordinary production window in one system, in voting order, and the phase waits for each window to close.
  src: card agendas/absol_pax; ticket T-0126

## Preservation of Historical Sites

- [C] A planet that is both legendary and has an attachment counts once.
  src: card agendas/absol_sites; ticket T-0126
- [C] The exploration cost is 1 influence for an industrial planet and 2 for a cultural planet, paid automatically, and a planet the player cannot pay for is not explored.
  src: card agendas/absol_sites; ticket T-0126
- [C] Against: the top Against voter chooses one system and explores every explorable planet they control there.
  src: card agendas/absol_sites; ticket T-0126
- [C] A planet with the Nano-Forge attached counts for the trade goods and counts once, because the relic makes it legendary and is itself an attachment.
  src: card agendas/absol_sites; card relics/absol_nanoforge; ticket T-0126

## Term Limits

- [C] For: the speaker places one control token, every player who takes or receives the speaker token places one, and a player whose token is on the card cannot take or receive the token.
  src: card agendas/absol_limits; ticket T-0125
- [C] When every player has a control token on the card, all tokens are removed.
  src: card agendas/absol_limits; ticket T-0125
- [C] Against: the top Against voter draws two action cards, Politics is exhausted, and each Against voter or abstainer gives one note to a player who voted For.
  src: card agendas/absol_limits; ticket T-0125

## Open questions

None.

## Implementation gaps

Not rulings: where the engine disagrees with a point above (fix tickets to follow).

- Unconventional Measures, Wormhole Reconstruction and Wormhole Research have no PAX registration, so in a PAX game they resolve with no effect (`docs/PAX_COVERAGE.md:382-384`, status `text-only`; the only hooks are the official ones at `src/core/hooks/agendas_directives.py:826-827`, `src/core/hooks/agendas_laws.py:341-344`, `src/core/hooks/agendas_directives.py:1078-1079` and `src/core/hooks/agendas_directives.py:861-879`).
- An exhausted strategy card keeps its trade goods: `src/core/exhaust.py:79-84` sets the exhaustion and never returns the tokens (the trade goods sit on the card, `src/core/strategy_phase.py:354-355`).
- The speaker is not recorded as the top voter when all players abstain: `src/core/agenda_tally.py:146-151` returns no top voter, and `src/core/agenda_phase.py:1654-1661` records a deemed top voter only for Committee Formation.
- A missing voter's action is skipped instead of taken by the speaker: `src/core/hooks/agendas_pax.py:184-186` and `:200-202` return without handing the action to the speaker.
- Affirmation of Divine Right against the Imperial primary: `src/core/strategy_cards/imperial.py:76-90` blocks the Mecatol Rex victory point and grants nothing, while the Absol FAQ has the player draw a secret objective; the T-0126 decision that nothing is granted in its place is superseded by the FAQ (an official source).
- Research Grant Reallocation researches without prerequisites: `src/core/hooks/agendas_pax.py:524-551` offers any technology and grants it at `:535`, while the ruling has the elected player research normally, so the T-0122 free-gain reading is superseded.
- Mutiny's "all players voted For" check counts players who could not vote: `src/core/hooks/agendas_pax_1.py:979` compares the For voters with every player instead of the players who voted or abstained.
- Minister of Antiquities cannot draw a relic instead of scoring: `src/core/hooks/agendas_pax_2.py:177-182` declares the clause partial.
- Minister of Policy has no status-phase action-card deal: `src/core/hooks/agendas_pax_2.py:433-438` declares the clause partial.
- Search Warrant cannot hand a discarded secret objective to a token holder: `src/core/hooks/agendas_pax_3.py:840-845` declares the clause partial.
- Shared Research explores one frontier token at a time and ignores the frontier-token exception on movement: `src/core/hooks/agendas_pax_3.py:969-974` declares the clause partial.
- Arms Reduction: the placement is chained to the research, so a voter who declines or has no unit upgrade to research is never offered the ships (`src/core/hooks/agendas_pax_1.py:481-490`, `:503-510`, `:552-557`).
