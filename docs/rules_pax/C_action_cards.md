# PAX 1.0 Action cards

Our own rulings for the PAX 1.0 action cards (`docs/rules_pax/README.md`, user decision 2026-12-07). They apply only in
a PAX game (`decks.content_set == "pax-1.0"`). Authority inside a PAX game: PAX card text in `assets/` first, then this
file, then `docs/rules_tirules/`, then `docs/rules/R<NN>.md` (`R67.md` = PAX).

`assets/config/pax.json` lists twelve entries under `cards.action_cards` and maps each one to an official id under
`replaces`: nine cards, with Direct Hit as four copies. The entries sit in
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
- [A] A player must have cast at least 1 vote to play Bribery, and the added votes go to that same total.
  src: card action_cards/bsp_bribery; tirules C_action_cards.md#Bribery
- [A] Bribery is played before any effect that changes the outcome of the agenda, so it comes before Confusing Legal Text and Hack Election.
  src: card action_cards/bsp_bribery; tirules C_action_cards.md#Bribery
- [A] When the added votes produce a tie, the speaker chooses which of the tied players receives the effect.
  src: absol-faq Agenda Phase; ticket T-0115
- [C] Representative Government blocks the card, because the law forbids additional votes.
  src: card action_cards/bsp_bribery; ticket T-0115; rules R53.md §53.5.f

## Confusing Legal Text

Official rulings dropped: none. The elected-player clause is kept and the PAX card adds the role clause.

- [A] Predictions made on the agenda resolve against the newly elected player.
  src: card action_cards/bsp_confusing_legal; tirules C_action_cards.md#Confusing Legal Text
- [A] The card is played after any effect that casts additional votes, and before a hidden agenda is revealed.
  src: card action_cards/bsp_confusing_legal; tirules C_action_cards.md#Confusing Legal Text
- [U] Proponent means the player who cast the most votes for the resolved outcome, and dissenter means the player who cast the most votes for another outcome.
  src: rules R67.md §67.5; user 2026-12-05
- [C] "Treated as" changes the role and the rank for the rest of that agenda, no votes move, and it overrides the rule that the proponent is the player who cast the most votes.
  src: card action_cards/bsp_confusing_legal; rules R67.md §67.5; tirules C_action_cards.md#Confusing Legal Text

## Construction Rider

- [A] After playing it a player may play other rider cards, including riders that predict a different outcome.
  src: card action_cards/bsp_construction_rider; tirules C_action_cards.md#Construction Rider
- [A] A correct prediction resolves after the effect of the agenda.
  src: card action_cards/bsp_construction_rider; tirules C_action_cards.md#Construction Rider
- [A] A player who cannot vote may still play it.
  src: card action_cards/bsp_construction_rider; tirules C_action_cards.md#Construction Rider
- [A] A space dock placed this way lets the player use the PRODUCTION of their units in that system, and planets exhausted for it cannot cast votes in the rest of the agenda phase.
  src: card action_cards/bsp_construction_rider; tirules C_action_cards.md#Construction Rider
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

## Hack Election

Official rulings dropped: both headings of the official card (Hack Election and Hack Election Ω) settle the vote
order, and the PAX text replaces that effect with a switch of vote totals.

- [C] The two chosen players are other players, and each one cast at least 1 vote on the agenda.
  src: card action_cards/bsp_hack_election; ticket T-0115
- [C] Only the number of votes switches; each voter keeps the outcome they voted for, and the tally is counted again.
  src: card action_cards/bsp_hack_election; ticket T-0115
- [C] Representative Government does not block the card, because the card casts no additional votes.
  src: card action_cards/bsp_hack_election; ticket T-0115
- [B] A card that changes the outcome may be played after another such card. Why the same: Confusing Legal Text may be played after Confounding Legal Text.
  src: card action_cards/bsp_hack_election; tirules C_action_cards.md#Confusing Legal Text

## Overrule

Official rulings dropped: `C_action_cards.md#Overrule` is empty, so there is nothing to carry, and the PAX text also
drops the "readied or unchosen" target of the official card.

- [C] The player needs at least 2 victory points more than every other player, and the card cannot be played without that lead.
  src: card action_cards/bsp_overrule; rules R67.md §67.5; user 2026-12-02
- [C] "Any strategy card" includes a card another player chose and a card that is exhausted.
  src: card action_cards/bsp_overrule; ticket T-0115
- [C] The primary resolves with no secondary window, the strategy card does not exhaust, and the action card is the player's action.
  src: card action_cards/bsp_overrule; rules R53.md §53.y; user 2026-11-28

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
- [C] Each hit exhausts 1 ready planet of another player in the system, and the owner of those planets chooses which ones.
  src: card action_cards/bsp_tactical_bombardment; ticket T-0115; user 2026-12-05
- [C] No capacity and no fleet pool check follows, because the card destroys nothing.
  src: card action_cards/bsp_tactical_bombardment; ticket T-0115
- [U] The player of the card assigns each hit to one of those planets, and each owner then chooses only which of their own planets becomes exhausted.
  src: card action_cards/bsp_tactical_bombardment; ticket T-0115; user 2026-12-07
- [C] Bunker's -4 does not apply, because it works only during an invasion and only against planets of its own player, while Assail's +1 does apply to these dice when the planets belong to the puppeted player.
  src: card action_cards/bsp_tactical_bombardment; card genericcards/bsp_assail; tirules C_action_cards.md#Bunker

## Open questions

None.

## Implementation gaps

Not rulings: places where the engine does not match the points above (fix tickets to follow).

- Confusing Legal Text: the proponent/dissenter clause has no consumer, so the card is declared `partial` and only the
  elected-player clause is coded (`src/core/hooks/reactions_agenda.py:1155-1160`, the partial at
  `src/core/hooks/reactions_agenda.py:1203-1207`).
- Direct Hit: a ground force that uses SUSTAIN DAMAGE against Space Cannon Defense leaves no record, because
  `assign_defense_hits` fires the event and writes no `sustain_trace` (`src/core/invasion_defense.py:203-243`), while
  the out-of-combat branch reads `state.sustain_trace` for ships in space
  (`src/core/hooks/reactions_combat.py:1261-1295`); the PAX ground-force clause therefore has no route there.
- Hack Election: the card is refused once another card changed the outcome (`src/core/hooks/reactions_agenda.py:1229`),
  while the PAX Confusing Legal Text has no such check (`src/core/hooks/reactions_agenda.py:1163-1166`) and the `[B]`
  point allows a second change.
- Ghost Squad: the move is limited to one source planet (`src/core/hooks/reactions_invasion.py:628-630`, the form at
  `:578-596`), while the card says "from any planet"; ticket T-0115 question 3 is still unanswered.
- Tactical Bombardment: the dice carry no modifier (`src/core/hooks/action_cards_economy.py:305-325`), so Assail's +1
  is missing; Bunker correctly does not apply.
- Salvage: the card is unplayable while the opponent has no hits to assign, because the condition needs pending hits
  (`src/core/hooks/reactions_combat.py:1480-1490`), while the point above allows a play with no effect.
- Tactical Bombardment: the player of the card never assigns the hits; each owner is offered the hits still left in seating order and chooses their own planets (`src/core/hooks/action_cards_economy.py:389-400` and `:419-426`).
