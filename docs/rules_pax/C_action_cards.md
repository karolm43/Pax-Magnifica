# PAX 1.1 Action cards

Our own rulings for the PAX 1.1 action cards (`docs/rules_pax/README.md`, user decision 2026-12-07; texts from the
Black Spectrum Beta 0.1 update, user decision 2026-12-16). They apply only in a PAX game
(`decks.content_set == "pax-1.1"`). Authority inside a PAX game: PAX card text in `assets/` first, then this
file, then `docs/rules_tirules/`, then `docs/rules/R<NN>.md` (`R67.md` = PAX, §67.5 holds the user decisions).

`assets/config/pax.json` lists fourteen entries under `cards.action_cards` and maps each one to an official id under
`replaces`: eleven cards, with Direct Hit as four copies. Lucky Shot and Ancient Burial Sites replace the official
cards one for one (T-0652). The entries sit in
`assets/data/action_cards/black_spectrum.json`. `inherit_official` is empty, so no PAX action card keeps an official
effect and every one of them runs only its PAX registration. The four plot cards of the same set are in
`F_firmament.md`.

Classes: **[A]** an official ruling carried over (the PAX entry keeps the official text, or changes only numbers or
adds a clause that does not touch the point); **[B]** an analogy to an official ruling for a component that works the
same way; **[C]** a new ruling decided by the card text or a ticket; **[C?]** a proposed ruling, **not in force** until
reviewed, which becomes `[C]` or `[U]`. Every point cites a resolvable `src`.

## Action cards (general)

- [C] A PAX action card runs only its own registration, and no official effect of the card it replaced runs in a PAX game.
  src: card action_cards/bsp_bribery; rules R67.md §67.8; ticket T-0115
- [C] The twelve PAX entries replace the official cards in place, so the official card is never dealt beside its PAX version and the deck keeps the other official action cards.
  src: card action_cards/bsp_direct_hit1; rules R67.md §67.2

## Bribery

Official rulings dropped: the speaker-vote window and its two sub-rulings (the Argent speaker case and the
Distinguished Councilor interaction) no longer apply, because the PAX card is played after the votes are tallied.

- [A] A player may spend zero trade goods when they play Bribery.
  src: card action_cards/bsp_bribery; tirules C_action_cards.md#Bribery
- [U] A player must have cast at least 1 vote to play Bribery, and the added votes go to that same total.
  src: card action_cards/bsp_bribery; tirules C_action_cards.md#Bribery; user 2026-12-08
- [A] Bribery is played before any effect that changes the outcome of the agenda, so it comes before Confusing Legal Text and Hack Election.
  src: card action_cards/bsp_bribery; tirules C_action_cards.md#Bribery
- [A] When the added votes produce a tie, the speaker chooses which of the tied players receives the effect.
  src: absol-faq Agenda Phase; ticket T-0115
- [C] Representative Government blocks the card, because the law forbids additional votes.
  src: card action_cards/bsp_bribery; ticket T-0115; rules R53.md §53.5.f

## Confusing Legal Text

Official rulings dropped: none. The elected-player clause is kept and the new PAX text adds the top-voter treatment.

- [A] Predictions made on the agenda resolve against the newly elected player.
  src: card action_cards/bsp_confusing_legal; tirules C_action_cards.md#Confusing Legal Text
- [A] The card is played after any effect that casts additional votes, and before a hidden agenda is revealed.
  src: card action_cards/bsp_confusing_legal; tirules C_action_cards.md#Confusing Legal Text
- [U] The card's player is treated as the player who cast the most votes for the outcome being resolved, and the player who previously had the most votes is treated as having the most votes after them. A player who voted for another outcome or did not vote may be treated this way; with no votes for the outcome the speaker is that player (8.14c), a missing other-outcome voter is the speaker (8.18b), and a tie for the most votes is the speaker's decision (67.7). No votes move.
  src: card action_cards/bsp_confusing_legal; rules R67.md §67.5; absol-faq 8 Agenda Phase 8.14c; absol-faq 8 Agenda Phase 8.18b; user 2026-12-08; ticket T-0222
- [C] "Treated as" changes the top voter and the rank for the rest of that agenda, no votes move, and it overrides the rule that the top voter is the player who actually cast the most votes.
  src: card action_cards/bsp_confusing_legal; rules R67.md §67.5; tirules C_action_cards.md#Confusing Legal Text

## Construction Rider

- [A] After playing it a player may play other rider cards, including riders that predict a different outcome.
  src: card action_cards/bsp_construction_rider; tirules C_action_cards.md#Construction Rider
- [A] A correct prediction resolves after the effect of the agenda.
  src: card action_cards/bsp_construction_rider; tirules C_action_cards.md#Construction Rider
- [A] A player who cannot vote may still play it.
  src: card action_cards/bsp_construction_rider; tirules C_action_cards.md#Construction Rider
- [U] A space dock placed this way gives no PRODUCTION in the agenda phase: the official ruling relies on the official Minister of Industry text, which the PAX Minister of Industry does not have.
  src: card action_cards/bsp_construction_rider; card agendas/absol_minsindus; tirules C_action_cards.md#Construction Rider; user 2026-12-08
- [B] With no structure of that type left in the reinforcements the player takes one from the board in a system without their command token. Why the same: Infiltrate replaces a structure of the same type the same way.
  src: card action_cards/bsp_construction_rider; tirules C_action_cards.md#Infiltrate; ticket T-0115
- [C] "1 structure" means 1 PDS or 1 space dock, limited by the placement rules of the chosen planet.
  src: card action_cards/bsp_construction_rider; ticket T-0115
- [A] The Saar player may place the space dock in a system that contains a planet they control, and a PDS still goes on a planet the player controls.
  src: card action_cards/bsp_construction_rider; tirules C_action_cards.md#Construction Rider

## Direct Hit

The four copies (`bsp_direct_hit1` to `bsp_direct_hit4`) carry one effect.

- [A] A Direct Hit may be played for each unit that uses SUSTAIN DAMAGE, and each card destroys 1 unit.
  src: card action_cards/bsp_direct_hit1; tirules C_action_cards.md#Direct Hit
- [A] The card may be played whenever hits produced by the player's units or abilities are cancelled by SUSTAIN DAMAGE, in combat and outside it.
  src: card action_cards/bsp_direct_hit1; tirules C_action_cards.md#Direct Hit
- [A] Outside combat, a ship with capacity that is destroyed this way forces the removal of fighters and ground forces above capacity at once.
  src: card action_cards/bsp_direct_hit1; tirules C_action_cards.md#Direct Hit
- [A] An opponent does not decide whether another of their units uses SUSTAIN DAMAGE until the Direct Hit is used or declined.
  src: card action_cards/bsp_direct_hit1; tirules C_action_cards.md#Direct Hit
- [C] The PAX text names a ground force, so a mech that used SUSTAIN DAMAGE is a legal target and the official ruling that a mech cannot be destroyed is void.
  src: card action_cards/bsp_direct_hit1; ticket T-0115; rules R53.md §53.5.f

## Ghost Squad

- [A] It is played after the active player assigns the planets for their committed ground forces.
  src: card action_cards/bsp_ghost_squad; tirules C_action_cards.md#Ghost Squad
- [A] It may answer any commitment of ground forces, such as the Yin hero, but not an effect that places ground forces without committing them, such as the Colonial Redistribution agenda.
  src: card action_cards/bsp_ghost_squad; tirules C_action_cards.md#Ghost Squad
- [A] A player may move zero ground forces.
  src: card action_cards/bsp_ghost_squad; tirules C_action_cards.md#Ghost Squad
- [A] The Ul player cannot move a Hel-Titan.
  src: card action_cards/bsp_ghost_squad; tirules C_action_cards.md#Ghost Squad
- [C] The player places 1 infantry on the planet the opponent landed on, and chooses that planet when the landing hit several planets they control.
  src: card action_cards/bsp_ghost_squad; ticket T-0115
- [C] With no infantry left in the reinforcements nothing is placed, and the move clause still resolves.
  src: card action_cards/bsp_ghost_squad; ticket T-0115
- [C] The card is playable when the landed-on planet is the only planet the player controls in the system, because the place clause needs no second planet.
  src: card action_cards/bsp_ghost_squad; ticket T-0115
- [C] "From any planet ... to any other planet" is read literally: the moved ground forces may come from several planets the player controls in the active system, and each of them differs from the destination.
  src: card action_cards/bsp_ghost_squad; ticket T-0204
- [C] The card reacts to any player's commit of ground forces, the card holder's own commit included ("a player" may be used on the player resolving it).
  src: card action_cards/bsp_ghost_squad; tirules R_abilities.md#Notes; ticket T-0310

## Hack Election

Official rulings dropped: both headings of the official card (Hack Election and Hack Election Ω) settle the vote
order, and the PAX text replaces that effect. PAX 1.0 rulings dropped (PAX 1.1, 2026-12-16): the switch of vote
totals between two other players no longer describes the card. The beta 0.1 text moves all of one voter's votes;
the deck holds one copy of the card, so repeated use is moot.

- [C] Dropped in PAX 1.1 (2026-12-16): the two chosen players are other players, and each one cast at least 1 vote
  on the agenda.
  src: card action_cards/bsp_hack_election; ticket T-0115; ticket T-0648
- [C] Dropped in PAX 1.1 (2026-12-16): only the number of votes switches; each voter keeps the outcome they voted
  for, and the tally is counted again.
  src: card action_cards/bsp_hack_election; ticket T-0115; ticket T-0648
- [C] Representative Government does not block the card, because the card casts no additional votes.
  src: card action_cards/bsp_hack_election; ticket T-0115; ticket T-0651
- [C] Dropped in PAX 1.1 (2026-12-16): a card that changes the outcome may be played after another such card. The
  deck holds one copy, so a second play cannot arise.
  src: card action_cards/bsp_hack_election; tirules C_action_cards.md#Confusing Legal Text; ticket T-0648
- [U] The card is played after another player casts votes on the agenda, in the per-voter window; all votes that
  player has cast on this agenda move to one other outcome the player of the card chooses, and the chosen outcome
  must differ from the one that player voted for.
  src: card action_cards/bsp_hack_election; rules R67.md §67.5; ticket T-0651; user 2026-12-16
- [U] The votes that move include additional votes that player cast on the agenda.
  src: card action_cards/bsp_hack_election; rules R67.md §67.5; ticket T-0651; user 2026-12-16

## Overrule

Official rulings dropped: `C_action_cards.md#Overrule` is empty, so there is nothing to carry, and the PAX text also
drops the "readied or unchosen" target of the official card. PAX 1.0 ruling dropped (U2, 2026-12-16): the text no
longer has the "at least 2 victory points more" condition; the card is now played after you gain control of a
planet that was controlled by another player.

- [C] Dropped in PAX 1.1 (2026-12-16): the player needs at least 2 victory points more than every other player,
  and the card cannot be played without that lead (U2 supersedes the 2026-12-02 decision).
  src: card action_cards/bsp_overrule; rules R67.md §67.5; user 2026-12-02; user 2026-12-16; ticket T-0648
- [C] The player chooses 1 of that player's strategy cards, even if it is exhausted; when that player holds two
  strategy cards, the player picks one.
  src: card action_cards/bsp_overrule; ticket T-0651; user 2026-12-16
- [C] The secondary ability is performed without spending a command token while every other cost and condition
  still applies; when the planet is in that player's home system, the primary ability is performed alone, with no
  secondary window for the other players.
  src: card action_cards/bsp_overrule; rules R53.md §53.y; ticket T-0651; user 2026-12-16
- [U] The card is played after the player gains control of a planet that was controlled by another player; "that
  player" is the previous controller, one play is allowed per planet gained, and the card cannot be played when
  that player holds no strategy card.
  src: card action_cards/bsp_overrule; rules R67.md §67.5; ticket T-0651; user 2026-12-16
- [U] An exhausted strategy card can be chosen, and the chosen card's exhausted or readied state does not change.
  src: card action_cards/bsp_overrule; rules R67.md §67.5; ticket T-0651; user 2026-12-16

Known gap (2026-12-16). PAX 1.1: offered only after gains during a tactical action; non-tactical gains are a known
gap (the engine records the planet-control gain trace only while a tactical action is active).

## Lucky Shot

Official rulings dropped: the official card's effect is replaced. Its two rulings still hold for the PAX card: the
card cannot target your own units, and SUSTAIN DAMAGE cannot prevent the destruction.

- [U] The card is played after the player makes a Space Cannon Defense roll; one card is played per Space Cannon
  Defense roll, and each die of that roll picks at most one target.
  src: rules R67.md §67.5; ticket T-0652; user 2026-12-16
- [U] A target is any other player's non-structure unit in or adjacent to the active system whose printed cost is
  lower than the final result of that die after modifiers; ground forces on planets are legal targets, and
  fighters and infantry have a printed cost of 0.5 each.
  src: rules R67.md §67.5; tirules C_action_cards.md#Lucky Shot; ticket T-0652; user 2026-12-16
- [U] Structures have no cost and are never targets.
  src: rules R67.md §67.5; ticket T-0652; user 2026-12-16
- [A] The destroyed unit is destroyed directly, so SUSTAIN DAMAGE cannot prevent it.
  src: tirules C_action_cards.md#Lucky Shot; ticket T-0652
- [C] The card never targets the player's own units, and neutral units are not "another player's units".
  src: rules R67.md §67.5; tirules C_action_cards.md#Lucky Shot; ticket T-0652; user 2026-12-16
- [U] Reaction windows go through players starting with the active player in relative turn order; whichever player's
  window comes first plays first, and that action card resolves completely. A later Scramble Frequency reroll does not
  undo a Lucky Shot that has already resolved.
  src: card action_cards/scramble; user 2026-12-17; ticket T-0685
- [U] Lucky Shot does not consume, cancel or replace the dice's hits: after it resolves, the normal hits of that Space
  Cannon Defense roll are still produced and assigned as usual.
  src: user 2026-12-17; ticket T-0685

## Ancient Burial Sites

Official rulings dropped: the official text exhausts one chosen player's cultural planets; the beta 0.1 text
exhausts each player's planets of a chosen trait. The official start-of-phase timing stays.

- [C] The card is played at the start of the agenda phase; the player chooses a planet trait, and each player
  exhausts each planet of that trait they control. Only planets controlled by a player are exhausted, and an
  already exhausted planet stays exhausted.
  src: rules R67.md §67.5; tirules C_action_cards.md#Ancient Burial Sites; ticket T-0652; user 2026-12-16
- [U] The traits are cultural, hazardous and industrial, including traits granted by attachments; a trait no one
  has may be chosen and exhausts nothing.
  src: rules R67.md §67.5; ticket T-0652; user 2026-12-16
- [U] This is a plain exhaust, so effects that trigger when a planet is exhausted to spend do not apply.
  src: rules R67.md §67.5; ticket T-0652; user 2026-12-16

## Salvage

Official rulings dropped: `C_action_cards.md#Salvage` is empty, so there is nothing to carry, and the PAX text
replaces the official commodities effect.

- [C] The card is played at the pause before the opponent assigns the hits of a space combat, and it captures only ships destroyed in that step.
  src: card action_cards/bsp_salvage; rules R67.md §67.10
- [C] Fighters are ships and are captured as tokens, and ground forces never appear in a space combat.
  src: card action_cards/bsp_salvage; rules R67.md §67.10; tirules R_capture.md#Rules Reference
- [C] Each captured non-fighter ship gives 1 trade good, and a captured fighter gives none.
  src: card action_cards/bsp_salvage; rules R67.md §67.10
- [A] The card may be played while there is nothing to capture, and it then has no effect.
  src: card action_cards/bsp_salvage; tirules R_action_cards.md#Notes

## Tactical Bombardment

Official rulings dropped: the ruling that a system with no readied planet of another player may be chosen is void,
because the PAX text requires one.

- [A] The player needs at least 1 unit with BOMBARDMENT to play and resolve the card.
  src: card action_cards/bsp_tactical_bombardment; tirules C_action_cards.md#Tactical Bombardment
- [C] The chosen system contains another player's ready planet and contains or is adjacent to the player's BOMBARDMENT units, and the dice come from the units in both places.
  src: card action_cards/bsp_tactical_bombardment; ticket T-0115
- [U] Each hit exhausts 1 ready planet of another player in the system. The player of the card chooses which planets are exhausted.
  src: card action_cards/bsp_tactical_bombardment; ticket T-0115; user 2026-12-12
- [C] No capacity and no fleet pool check follows, because the card destroys nothing.
  src: card action_cards/bsp_tactical_bombardment; ticket T-0115
- [U] The player of the card assigns each hit to a planet. That choice is binding, so the owner exhausts exactly those planets and chooses nothing.
  src: card action_cards/bsp_tactical_bombardment; ticket T-0115; user 2026-12-12
- [C] Bunker's -4 does not apply, because it works only during an invasion and only against planets of its own player, while Assail's +1 does apply to these dice when the planets belong to the puppeted player.
  src: card action_cards/bsp_tactical_bombardment; card genericcards/bsp_assail; tirules C_action_cards.md#Bunker

## Open questions

None.

## Implementation gaps

Not rulings: places where the engine does not match the points above (fix tickets to follow).

None. (Confusing Legal Text's role clause, Direct Hit on a ground force under Space Cannon Defense,
Hack Election after another outcome change, Ghost Squad from several planets, Tactical Bombardment's
roll modifier and hit assignment, and Salvage with nothing to capture were closed by T-0204.)
