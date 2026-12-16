# PAX 1.1 Promissory Notes

Our own rulings for the PAX 1.1 promissory notes (`docs/rules_pax/README.md`, user decision 2026-12-07; texts
from the Black Spectrum Beta 0.1 update, user decision 2026-12-16). They apply only in a PAX game
(`decks.content_set == "pax-1.1"`). Authority inside a PAX game: PAX card text in `assets/` first, then this file,
then `docs/rules_tirules/`, then `docs/rules/R<NN>.md` (`R67.md` = PAX, §67.5 holds the user decisions).

The 15 Black Spectrum notes replace their official namesakes in place, Political Secret is Absol's version, and Alliance stays the official note (`R67.md` §67.6). Notes PAX does not replace keep their official rulings and have no heading here.

Classes: **[A]** an official ruling carried over (the PAX entry keeps the official text, or changes only numbers or adds a clause that does not touch the point); **[B]** an analogy to an official ruling for a component that works the same way; **[C?]** a proposed ruling for a new interaction, **not in force** until reviewed; after review it becomes `[C]` (orchestrator) or `[U]` (user). Every point cites a resolvable `src`.

## Promissory notes (general)

- [A] A player cannot play their own colour's or faction's note.
  src: tirules R_promissory_notes.md#Rules Reference
- [A] A note returns to its owner after its ability has completely resolved, and the owner may give it again later.
  src: tirules R_promissory_notes.md#Rules Reference
- [A] An unrevealed note is not subject to a return condition in its ability text; the condition reads only a note in a play area.
  src: tirules R_promissory_notes.md#Rules Reference
- [A] One transaction carries at most one note, and a note in a play area cannot be traded.
  src: tirules R_promissory_notes.md#Rules Reference
- [A] A player who receives a note during its timing window may play it at once.
  src: tirules R_promissory_notes.md#Rules Reference
- [A] Returning a note is not a transaction, so the two players need not be neighbours.
  src: tirules R_promissory_notes.md#Rules Reference
- [A] When a player is eliminated, every note matching their colour or faction goes to the box, while other players' notes return to their owners.
  src: tirules R_promissory_notes.md#Rules Reference
- [A] A note is not mandatory unless its text says so; Support for the Throne and Malevolency are the exceptions in this file.
  src: tirules R_promissory_notes.md#Rules Reference
- [A] A note placed faceup in a play area is public, while a note in a hand stays hidden.
  src: tirules R_promissory_notes.md#Notes
- [A] A replaced PAX note is served only by PAX registrations, and no official evaluator runs under its PAX text.
  src: rules R67.md §67.8
- [U] A promissory note with no legal target cannot be played.
  src: user 2026-12-08

## Political Secret

PAX uses Absol's text (`R67.md` §67.2). Official rulings dropped: the official text is not in PAX, and Absol's note has a different effect, so the rulings about silencing the owner do not carry.

- [C] The note is played in the vote window, when the holder casts votes, not when the agenda is revealed.
  src: card promissory_notes/absol_<color>_ps; ticket T-0124
- [C] The holder may exhaust up to 3 planets of the giver and cast votes as if they controlled them; the influence counts as the holder's votes.
  src: card promissory_notes/absol_<color>_ps; ticket T-0124
- [C] The holder chooses the planets, and with notes from two givers the cap is 3 planets for each giver.
  src: card promissory_notes/absol_<color>_ps; ticket T-0124
- [C] The cap comes from the card text.
  src: card promissory_notes/absol_<color>_ps; ticket T-0124
- [C] The note returns to the giver after the holder plays it.
  src: card promissory_notes/absol_<color>_ps; ticket T-0124
- [C] The marker is spent by the holder's vote or abstention.
  src: card promissory_notes/absol_<color>_ps; ticket T-0124
- [C] The giver still casts their own vote with the planets the holder did not exhaust, because the note lends only the exhausted planets.
  src: card promissory_notes/absol_<color>_ps; tirules C_promissory_notes.md#Political Secret

## Support for the Throne

The beta 0.1 text reformats the card (U1; P18, 2026-12-16): it is received only from the [color] player, the 1 VP per token is continuous, and returning the card discards the tokens.

- [A] The receiving player must play it as soon as they receive it; it cannot be kept secret, and the active player cannot trade it on.
  src: card promissory_notes/<color>_bsp_sftt; tirules C_promissory_notes.md#Support For The Throne
- [A] It returns when the system is activated, even if the active player does nothing hostile, and activating a system with only the owner's structures still returns it.
  src: card promissory_notes/<color>_bsp_sftt; tirules C_promissory_notes.md#Support For The Throne
- [A] Activating a system that contains only another player's control tokens does not return it, because control tokens are not units.
  src: card promissory_notes/<color>_bsp_sftt; tirules C_promissory_notes.md#Support For The Throne
- [A] A command token placed by an effect other than a tactical action does not return it.
  src: card promissory_notes/<color>_bsp_sftt; tirules C_promissory_notes.md#Support For The Throne
- [A] A player who gave it away may activate systems containing the holder's units without penalty.
  src: card promissory_notes/<color>_bsp_sftt; tirules C_promissory_notes.md#Support For The Throne
- [A] A player may give it away even when that gives the other player the victory point they need to win.
  src: card promissory_notes/<color>_bsp_sftt; tirules C_promissory_notes.md#Support For The Throne
- [C] Received from its owner, it goes faceup to the play area with no victory point.
  src: card promissory_notes/<color>_bsp_sftt; rules R67.md §67.5
- [C] After the Score Objectives step, the holder places 1 control token if the note has none and their own
  Support for the Throne is not in the owner's play area, or 2 if no other Support for the Throne has a token;
  every copy counts, including other copies the holder has in their own play area. The card gives 1 victory
  point for each token.
  src: card promissory_notes/<color>_bsp_sftt; rules R67.md §67.5; ticket T-0655; user 2026-12-16
- [C] When the owner is eliminated or the holder activates a system with any of the owner's units, the tokens are
  discarded and the card returns to the owner; discarding the tokens removes those victory points.
  src: card promissory_notes/<color>_bsp_sftt; rules R67.md §67.5; ticket T-0655; user 2026-12-16
- [C] A mutual exchange gives no tokens, because each holder's own note sits in the other's play area.
  src: card promissory_notes/<color>_bsp_sftt; rules R67.md §67.5
- [U] A victory point lost to an Absol agenda never touches the tokens, and a later return still costs the holder victory points equal to the tokens.
  src: card promissory_notes/<color>_bsp_sftt; user 2026-12-06
- [B] When several players place tokens in one status phase, they resolve in initiative order, and each check reads the board after the previous placement. Why the same: the placements are simultaneous status-phase abilities.
  src: card promissory_notes/<color>_bsp_sftt; tirules R_abilities.md#Rules Reference
- [U] "No other Support for the Throne has a token" counts every copy, including other copies in the holder's own
  play area.
  src: card promissory_notes/<color>_bsp_sftt; rules R67.md §67.5; ticket T-0655; user 2026-12-16
- [U] Victory points from the card are continuous, 1 per token; discarding the tokens removes them.
  src: card promissory_notes/<color>_bsp_sftt; rules R67.md §67.5; ticket T-0655; user 2026-12-16
- [C] The card is placed faceup in the play area only when received from the [color] player.
  src: card promissory_notes/<color>_bsp_sftt; rules R67.md §67.5; user 2026-12-16

## Alliance

- [A] All official rulings apply unchanged.
  src: rules R67.md §67.6; tirules C_promissory_notes.md#Alliance

## Antivirus

Official rulings dropped: the return-on-activation rulings do not carry, because the PAX card returns after its effect.

- [A] The holder may play it only at the start of a combat they are in, and the Nekro owner need not be in that combat.
  src: card promissory_notes/bsp_antivirus; tirules F_nekro.md#Antivirus (Promissory Note)
- [A] It has no effect while it is in a hand.
  src: card promissory_notes/bsp_antivirus; tirules F_nekro.md#Antivirus (Promissory Note)
- [C] A combat against the Nekro player is not a legal window, because the card reads "against a player other than the Nekro".
  src: card promissory_notes/bsp_antivirus; rules R67.md §67.13
- [C] The ban lasts one combat round and covers only the opponent's action cards; the holder's own cards are unaffected.
  src: card promissory_notes/bsp_antivirus; ticket T-0119
- [C] The card returns right after the ban is placed, not when a system is activated.
  src: card promissory_notes/bsp_antivirus; ticket T-0119
- [B] The ban does not touch the Nekro player's faction abilities, Galactic Threat included. Why the same: the note forbids action cards only.
  src: card promissory_notes/bsp_antivirus; tirules F_nekro.md#Antivirus (Promissory Note)

## Creuss Iff

Official rulings dropped: the wormhole-token rulings do not carry, because the PAX card places no token.

- [A] It cannot be played twice in one timing window.
  src: card promissory_notes/bsp_iff; tirules F_creuss.md#Creuss IFF (Promissory Note)
- [C] During that tactical action every system with a non-delta wormhole is adjacent to every other one, across alpha, beta and gamma.
  src: card promissory_notes/bsp_iff; rules R67.md §67.13
- [C] Delta wormholes are excluded, so the Creuss home system is not in the group.
  src: card promissory_notes/bsp_iff; ticket T-0119
- [C] The adjacency is a tactical-action layer and does not change the map graph.
  src: card promissory_notes/bsp_iff; rules R67.md §67.13
- [C] Each ship that starts its movement in a system with a wormhole gets +1 move, once per ship.
  src: card promissory_notes/bsp_iff; rules R67.md §67.13
- [C] "Game effects cannot prevent you from using this ability" is a permit that beats effects that would stop the adjacency or the move bonus.
  src: card promissory_notes/bsp_iff; rules R67.md §67.13
- [C] A wormhole token counts as a wormhole for this note, because the card names the wormhole and not its source; delta stays excluded.
  src: card promissory_notes/bsp_iff; tirules F_creuss.md#Creuss IFF (Promissory Note)

## Fires of the Gashlai

Official rulings dropped: the fleet-pool token cost is gone, so the ruling about paying it does not carry.

- [C] Only a real research of the war sun unit upgrade uses the note; gaining the technology without research does not.
  src: card promissory_notes/bsp_fires; rules R67.md §67.13; ticket T-0119
- [C] It ignores every missing prerequisite of that technology, not a fixed number.
  src: card promissory_notes/bsp_fires; rules R67.md §67.13
- [C] The note returns after that research.
  src: card promissory_notes/bsp_fires; rules R67.md §67.13
- [C] It has no manual play action; the free-ignore hook runs while the holder keeps the note.
  src: card promissory_notes/bsp_fires; ticket T-0119
- [B] If the player already owns the war sun unit upgrade, the note cannot be used, because there is nothing left to research. Why the same: the official ruling also refuses it when the technology is owned.
  src: card promissory_notes/bsp_fires; tirules F_muaat.md#Fires of the Gashlai (Promissory Note)
- [C] Any research of the war sun unit upgrade uses the note, whatever grants the research, because the card triggers on the act of research.
  src: card promissory_notes/bsp_fires; rules R67.md §67.13

## Gift of Prescience

- [A] The holder keeps the Naalu "0" token even if an effect makes them lose the strategy card it was on, and places it on another strategy card.
  src: card promissory_notes/bsp_gift; tirules F_naalu.md#Gift of Prescience (Promissory Note)
- [A] Placing the Naalu "0" token is mandatory unless the Naalu player gave it away with this note.
  src: card promissory_notes/bsp_gift; tirules F_naalu.md#Telepathic
- [C] A non-Naalu holder places the note faceup in their play area on receipt.
  src: card promissory_notes/bsp_gift; rules R67.md §67.13
- [C] The token is placed at the end of the strategy phase, or after the turn of the highest-initiative player during the action phase.
  src: card promissory_notes/bsp_gift; rules R67.md §67.13
- [C] If the note is received during the action phase, the token is placed at once.
  src: card promissory_notes/bsp_gift; ticket T-0119
- [C] The Naalu player cannot use Telepathic during that game round.
  src: card promissory_notes/bsp_gift; rules R67.md §67.13
- [C] The note returns at the end of the status phase.
  src: card promissory_notes/bsp_gift; rules R67.md §67.13
- [C] The holder takes the single "0" token even if the Naalu player placed it with Telepathic this round; the token moves.
  src: card promissory_notes/bsp_gift; tirules F_naalu.md#Telepathic

## Malevolency

- [A] It stays in the receiving player's hand, not their play area, and it is mandatory in the status phase; this is an exception to other notes.
  src: card promissory_notes/bsp_malevolency; tirules F_firmament.md#x Malevolency (Promissory Note)
- [C] The give clause is the official one: the holder spends 1 influence and gives the card to a neighbour, the Obsidian included.
  src: card promissory_notes/bsp_malevolency; rules R67.md §67.13
- [C] At the end of the status phase a non-Obsidian holder reveals it and returns 1 fleet-pool token, and the player who revealed it keeps it in their own hand.
  src: card promissory_notes/bsp_malevolency; rules R67.md §67.7
- [C] Dropped in PAX 1.1 (2026-12-16): the PAX text drops "your" from the timing, so the holder may give it at
  the end of any player's tactical action. The beta 0.1 text restores "your tactical action".
  src: card promissory_notes/bsp_malevolency; rules R67.md §67.13; ticket T-0648; user 2026-12-16
- [C] The reveal is public, and a holder with no fleet-pool token still reveals the card and removes nothing.
  src: card promissory_notes/bsp_malevolency; rules R67.md §67.13; tirules F_firmament.md#x Malevolency (Promissory Note)
- [U] The give clause is available only at the end of the holder's own tactical action; it is not offered at the
  end of another player's tactical action.
  src: card promissory_notes/bsp_malevolency; rules R67.md §67.5; ticket T-0655; user 2026-12-16

## Military Support

- [A] It cannot be played twice in one timing window, even if the holder regains it in the same turn.
  src: card promissory_notes/bsp_ms; tirules F_sol.md#Military Support (Promissory Note)
- [C] The primary clause is offered at the strategy-card declaration window, and the secondary at the STRATEGY_SECONDARY window.
  src: card promissory_notes/bsp_ms; ticket T-0119
- [C] The holder places 2 infantry from reinforcements on a planet they control.
  src: card promissory_notes/bsp_ms; rules R67.md §67.13
- [C] It needs no command token in the Sol player's strategy pool, because the PAX card removes none.
  src: card promissory_notes/bsp_ms; rules R67.md §67.13
- [B] If the holder controls no planet, the note cannot be played. Why the same: a card that targets a specific number of objects cannot be played when they do not exist.
  src: card promissory_notes/bsp_ms; rules R61.md §61.2; tirules R_action_cards.md#Notes; user 2026-12-08

## Political Favor

- [B] A player who cannot vote may still play the note and predict. Why the same: a rider is also played by a player who cannot vote.
  src: card promissory_notes/bsp_favor; tirules F_keleres.md#Keleres Rider (Promissory Note)
- [C] The holder cannot vote on that agenda.
  src: card promissory_notes/bsp_favor; rules R67.md §67.13
- [C] The prediction is read when the outcome resolves.
  src: card promissory_notes/bsp_favor; rules R67.md §67.13
- [C] A correct prediction lets the holder produce 1 ship in a system with their space dock, outside the active system, and the ship is paid normally.
  src: card promissory_notes/bsp_favor; rules R67.md §67.13
- [C] The note returns after the prediction is recorded, not after the agenda resolves.
  src: card promissory_notes/bsp_favor; rules R67.md §67.13
- [U] A player with no space dock on the board cannot play the note: its production clause names a system that contains their space dock as the target.
  src: card promissory_notes/bsp_favor; user 2026-12-08

## Promise of Protection

Official rulings dropped: the return-on-activation and Pillage rulings do not carry, because the PAX card has a combat effect and returns after it.

- [A] It has no effect while it is in a hand.
  src: card promissory_notes/bsp_pop; tirules F_mentak.md#Promise of Protection (Promissory Note)
- [C] It triggers at the start of a round of space combat against a player other than the Mentak.
  src: card promissory_notes/bsp_pop; rules R67.md §67.13
- [C] The Mentak owner removes 1 cruiser or destroyer from the board, and the holder places 1 ship of that type from reinforcements in the active system.
  src: card promissory_notes/bsp_pop; rules R67.md §67.13
- [C] The holder names the exact Mentak ship that is removed.
  src: card promissory_notes/bsp_pop; ticket T-0119
- [C] A combat against the Mentak player does not trigger it.
  src: card promissory_notes/bsp_pop; rules R67.md §67.13
- [B] If the Mentak player has no cruiser or destroyer on the board, the note cannot be played. Why the same: a card that targets a specific number of objects cannot be played when they do not exist.
  src: card promissory_notes/bsp_pop; ticket T-0119; tirules R_action_cards.md#Notes; user 2026-12-08

## Ragh's Call

Official rulings dropped: all three official rulings are about returning the Saar player's ground forces, which the PAX card no longer does.

- [U] After the holder gains control of a planet other than Mecatol Rex that the Saar player did not control, the holder moves 1 of their own space docks from the board onto that planet.
  src: card promissory_notes/bsp_ragh; rules R67.md §67.13; user 2026-12-08
- [C] The holder picks the dock.
  src: card promissory_notes/bsp_ragh; ticket T-0119
- [C] The destination is checked like any structure placement: control, one dock per planet, no station or DMZ, and the dock comes from the board.
  src: card promissory_notes/bsp_ragh; rules R67.md §67.13
- [C] Only the space dock moves, and fighters, ground forces and other units on the source planet stay.
  src: card promissory_notes/bsp_ragh; rules R67.md §67.13

## Spy Net

- [A] A player who already has Spy Net may play it, receive it again in a transaction, but cannot play it again that turn, because the start-of-turn timing has passed.
  src: card promissory_notes/bsp_spynet; tirules F_yssaril.md#Spy Net (Promissory Note)
- [A] A player may receive it during their turn and play it at once if it arrives at the start of their turn.
  src: card promissory_notes/bsp_spynet; tirules F_yssaril.md#Spy Net (Promissory Note)
- [C] The Yssaril player chooses 2 action cards from their hand and shows them; the holder takes 1 and the other is discarded.
  src: card promissory_notes/bsp_spynet; rules R67.md §67.13
- [C] The Yssaril needs at least 2 action cards.
  src: card promissory_notes/bsp_spynet; rules R67.md §67.13
- [C] The Yssaril's choice and the holder's pick are both decisions, with no auto.
  src: card promissory_notes/bsp_spynet; ticket T-0119
- [A] The discarded action card goes to the action-card discard pile, not back to the Yssaril hand.
  src: card promissory_notes/bsp_spynet; tirules R_action_cards.md#Rules Reference
- [C] Two copies of one action card in the Yssaril hand count as two cards for the show, because the card counts cards and not distinct names.
  src: card promissory_notes/bsp_spynet; rules R67.md §67.13

## Strike Wing Ambuscade

Official rulings: the `F_argent.md` heading is empty, so nothing is carried.

- [C] The note gives one chosen unit that makes a unit ability roll 1 additional die.
  src: card promissory_notes/bsp_ambuscade; rules R67.md §67.13
- [C] It is limited to rolls against units not controlled by the Argent player.
  src: card promissory_notes/bsp_ambuscade; rules R67.md §67.13
- [C] The opponent is read from the active combat or the invasion, and the roll is allowed when the engine has no target controller.
  src: card promissory_notes/bsp_ambuscade; ticket T-0119
- [A] "Unit ability" includes anti-fighter barrage and space cannon, which are unit abilities.
  src: card promissory_notes/bsp_ambuscade; tirules F_argent.md#Strike Wing Ambuscade (Promissory Note); tirules R_abilities.md#Rules Reference

## Tekklar Legion

- [A] It does not affect anti-fighter barrage, bombardment or space cannon rolls.
  src: card promissory_notes/bsp_tekklar; tirules F_norr.md#Tekklar Legion (Promissory Note)
- [C] It triggers at the start of a ground combat against a player other than the N'orr.
  src: card promissory_notes/bsp_tekklar; rules R67.md §67.13
- [C] Each of the holder's units gets +1 to its combat rolls, and +1 more while the holder is the active player.
  src: card promissory_notes/bsp_tekklar; rules R67.md §67.13
- [C] Both numbers come from the card text.
  src: card promissory_notes/bsp_tekklar; rules R67.md §67.13
- [C] The card returns as soon as the bonus is applied, and the bonus lasts for the combat.
  src: card promissory_notes/bsp_tekklar; rules R67.md §67.13

## Trade Convoys

- [C] When the holder's units use PRODUCTION, they may reduce the combined value by up to 3, never below 0, and gain 1 commodity per point reduced.
  src: card promissory_notes/bsp_convoys; rules R67.md §67.13
- [C] The commodity cap applies.
  src: card promissory_notes/bsp_convoys; rules R67.md §67.13
- [C] The reduction is applied before the order's cost and is consumed, not refunded.
  src: card promissory_notes/bsp_convoys; rules R67.md §67.13
- [C] It ends with that production: at the end of the tactical action, or at the finish of a card-granted production.
  src: card promissory_notes/bsp_convoys; rules R67.md §67.13
- [C] If nothing is produced, the end of the action clears it.
  src: card promissory_notes/bsp_convoys; rules R67.md §67.13
- [U] A 0 reduction is a legal play; the holder gains 0 commodities and the card returns.
  src: card promissory_notes/bsp_convoys; rules R67.md §67.13; user 2026-12-08

## War Funding

- [A] It may reroll only combat rolls, not anti-fighter barrage rolls or similar.
  src: card promissory_notes/bsp_war_funding; tirules F_letnev.md#War Funding (replaced by Ω) (Promissory Note)
- [A] It cannot be played twice in the same combat round.
  src: card promissory_notes/bsp_war_funding; tirules F_letnev.md#War Funding (replaced by Ω) (Promissory Note)
- [A] A player who already has it may play it, receive it again, and play it in a later round of the same combat.
  src: card promissory_notes/bsp_war_funding; tirules F_letnev.md#War Funding (replaced by Ω) (Promissory Note)
- [C] After the holder rolls dice in space combat against a player other than the Letnev, they may reroll any number of their own dice.
  src: card promissory_notes/bsp_war_funding; rules R67.md §67.13
- [C] It cannot reroll the opponent's dice, because the PAX text dropped that clause.
  src: card promissory_notes/bsp_war_funding; rules R67.md §67.13
- [C] It is played after the roll and before hits are assigned.
  src: card promissory_notes/bsp_war_funding; rules R67.md §67.13
- [C] A combat against the Letnev player does not trigger it.
  src: card promissory_notes/bsp_war_funding; rules R67.md §67.13

## Open questions

None.

## Implementation gaps

Not rulings: engine readings that disagree with a point above (fix tickets to follow).

None.
