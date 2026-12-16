# Leaders

Our own rulings for the twenty-two PAX 1.1 leaders (`docs/rules_pax/README.md`, user decision 2026-12-07; texts
from the Black Spectrum Beta 0.1 update, user decision 2026-12-16). They apply only in a PAX game
(`decks.content_set == "pax-1.1"`). Authority inside a PAX game: PAX card text in `assets/` first, then this file,
then `docs/rules_tirules/`, then `docs/rules/R<NN>.md` (`R67.md` = PAX, §67.5 holds the user decisions).

Every PAX leader is the official leader of the same faction and type with new text. The link to the official template is
`homebrewReplacesID` on each entry in `assets/data/leaders/black_spectrum.json`; `assets/config/pax.json` lists the
twenty-two entries under `cards.leaders` and leaves them out of `replaces`, because the data carries the link itself.
`inherit_official` names no leader, so no PAX leader inherits the official effect. The ten `<faction> Alliance` promissory
notes in `assets/data/promissory_notes/black_spectrum.json` repeat the PAX commander texts word for word (for example
the Sol note at `promissory_notes/black_spectrum.json:188` and the Sol commander at `leaders/black_spectrum.json:119`).
`R67.md` §67.6 makes them reminders of the official Alliance note, not cards with an effect of their own.

The Absol FAQ has no leader section, because PAX takes no leaders from Absol, so no `absol-faq` line appears here and
`R_absol_rules.md` has nothing for these cards.

Classes: **[A]** an official ruling carried over (the PAX entry keeps the official text, or changes only numbers or
adds a clause that does not touch the point); **[B]** an analogy to an official ruling for a component that works the
same way; **[C]** a new ruling decided by the card text or a ticket; **[C?]** a proposed ruling, **not in force**
until reviewed, which becomes `[C]` or `[U]`. Every point cites a resolvable `src`.

## Leaders (general)

- [A] A PAX commander or hero unlocks on the condition printed on its PAX card, and the official condition keyed to the
  official id does not run in a PAX game.
  src: card leaders/bsp_l1z1xcommander; rules R67.md §67.6; rules R61.md §61.8
- [A] The Alliance promissory note gives its holder the owner's PAX commander ability once that commander is unlocked,
  and the owner keeps the ability too.
  src: rules R67.md §67.6; tirules C_promissory_notes.md#Alliance
- [A] The leader types keep their ordinary rules: an agent starts readied and readies in the status phase, a commander
  cannot be exhausted, and a hero is purged after its abilities resolve.
  src: tirules R_leaders.md#Rules Reference; card leaders/bsp_letnevhero

## I48S (Agent)

Official rulings dropped: the whole `F_lizix.md#I48S (Agent)` section describes the mech replacement, and the PAX card
removed it. The new trigger is a bombardment roll.

- [C] The trigger is one completed bombardment roll that destroyed at least 1 ground force, and the destroyed ground
  force must be in the invasion's system.
  src: card leaders/bsp_l1z1xagent; tirules R_bombardment.md#Rules Reference; ticket T-0117
- [C] The two infantry come from one area of the active system, either the space area or one planet; a split between
  areas is not offered.
  src: card leaders/bsp_l1z1xagent; ticket T-0117
- [C] The bombarding player makes both decisions: whether to remove the infantry and which area they leave.
  src: card leaders/bsp_l1z1xagent; ticket T-0117
- [C] The command token goes to that player's strategy pool from their reinforcements; with no token in reinforcements
  the player takes one from a pool of their choice.
  src: card leaders/bsp_l1z1xagent; tirules R_command_tokens.md#Rules Reference; ticket T-0117

## 2RAM (Commander)

- [A] The defending units keep PLANETARY SHIELD, so their owner may still use Magen Defense Grid; the PAX clause stops
  game effects from preventing bombardment and removes nothing from the shield.
  src: card leaders/bsp_l1z1xcommander; tirules F_lizix.md#2RAM (Commander)
- [C] "Game effects cannot prevent you from using BOMBARDMENT" covers a law that bans bombardment and a unit effect
  that blocks it, such as an Entropic Scar or Quietus.
  src: card leaders/bsp_l1z1xcommander; ticket T-0117
- [C] At the start of a space combat, if the active system holds at least as many planets as the player's dreadnoughts
  there, one of those dreadnoughts rolls 1 extra die and adds +1 to its results for that combat.
  src: card leaders/bsp_l1z1xcommander; ticket T-0117
- [C] The extra die receives the same +1, because the bonus belongs to the chosen dreadnought and not to one die.
  src: card leaders/bsp_l1z1xcommander; ticket T-0117
- [C] "The number of planets in the active system" counts every planet in that system.
  src: card leaders/bsp_l1z1xcommander; ticket T-0117
- [C] The unlock needs 4 different systems that each contain at least one dreadnought, not 4 dreadnoughts anywhere on
  the board.
  src: card leaders/bsp_l1z1xcommander; ticket T-0117

## Evelyn DeLouis (Agent)

- [A] The ability applies to combat rolls only, so it never adds a Bombardment die, and an Annihilator mech does not
  gain a die from it.
  src: card leaders/bsp_solagent; tirules F_sol.md#Evelyn DeLouis (Agent)
- [C] The card is exhausted once at the start of a ground combat round, and the chosen ground force keeps the extra die
  in every later round of that combat, because the PAX text says "during this combat".
  src: card leaders/bsp_solagent; ticket T-0117

## Claire Gibson (Commander)

Official rulings dropped: the whole `F_sol.md#Claire Gibson (Commander)` section describes placing infantry at the
start of a ground combat, and the PAX card dropped that clause.

- [C] A ship may pick up infantry in a system that contains the player's own command token, and it still cannot begin
  its movement there.
  src: card leaders/bsp_solcommander; tirules R_transport.md#Rules Reference; ticket T-0117
- [C] Only infantry is exempt from that pickup ban; fighters and mechs follow the ordinary transport rule.
  src: card leaders/bsp_solcommander; ticket T-0117
- [U] After the player's ships move, the player may land the infantry those ships carry on their own planets in the
  systems along the movement path (intermediate systems included); declining keeps the infantry in the destination
  space area. The landing happens during the movement, while the ordinary transport rule allows a landing only in the
  Invasion step of a tactical action.
  src: card leaders/bsp_solcommander; user 2026-12-08; ticket T-0224
- [C] The defender may resolve one transaction with one neighbor during that combat, although the turn belongs to
  another player and the one-per-turn limit of the active player would otherwise apply.
  src: card leaders/bsp_solcommander; tirules R_transactions.md#Rules Reference; ticket T-0117

## Dannel of the Tenth (Hero)

The official card in the data is the Ω(Ω) reprint, so the rulings at `F_yin.md#Dannel of the Tenth Ω(Ω) — Quantum
Dissemination Ω(Ω) (Hero)` apply to it. The PAX card changes the target list and the protection clause.

- [A] The player may place all three infantry on one planet or split them between planets.
  src: card leaders/bsp_yinhero; tirules F_yin.md#Dannel of the Tenth Ω(Ω) — Quantum Dissemination Ω(Ω) (Hero)
- [A] Only the Commit Ground Forces, Ground Combat and Establish Control steps resolve on the chosen planets.
  src: card leaders/bsp_yinhero; tirules F_yin.md#Dannel of the Tenth Ω(Ω) — Quantum Dissemination Ω(Ω) (Hero)
- [A] The player commits every infantry before resolving any ground combat, and only infantry from reinforcements may
  be committed.
  src: card leaders/bsp_yinhero; tirules F_yin.md#Dannel of the Tenth Ω(Ω) — Quantum Dissemination Ω(Ω) (Hero)
- [A] The player may use Indoctrination and a mech's DEPLOY during these combats.
  src: card leaders/bsp_yinhero; tirules F_yin.md#Dannel of the Tenth Ω(Ω) — Quantum Dissemination Ω(Ω) (Hero)
- [A] The action does not activate the systems, so abilities that trigger on an activation do not trigger.
  src: card leaders/bsp_yinhero; tirules F_yin.md#Dannel of the Tenth Ω(Ω) — Quantum Dissemination Ω(Ω) (Hero)
- [A] Parley may be used on one of those planets, and infantry with no capacity in the system are then removed from
  the board.
  src: card leaders/bsp_yinhero; tirules F_yin.md#Dannel of the Tenth Ω(Ω) — Quantum Dissemination Ω(Ω) (Hero)
- [U] Mallice is a legendary planet, so infantry cannot be committed to it. The PAX card allows only non-home, non-legendary planets.
  src: card leaders/bsp_yinhero; user 2026-12-12
- [C] Legendary planets are excluded, so the PAX card now differs from the official text on that point.
  src: card leaders/bsp_yinhero; ticket T-0117
- [C] Without the SPACE CANNON clause, other players may use Space Cannon Defense normally during this action.
  src: card leaders/bsp_yinhero; tirules F_yin.md#Dannel of the Tenth Ω(Ω) — Quantum Dissemination Ω(Ω) (Hero); ticket T-0117
- [C] Other players cannot play action cards from the moment the action starts until it ends, and the player keeps
  their own action cards.
  src: card leaders/bsp_yinhero; ticket T-0117

## Viscount Unlenn (Agent)

- [A] The extra die is a combat die and never an ANTI-FIGHTER BARRAGE die.
  src: card leaders/bsp_letnevagent; tirules F_letnev.md#Viscount Unlenn (Agent)
- [A] The extra die is mandatory for the chosen ship.
  src: card leaders/bsp_letnevagent; tirules F_letnev.md#Viscount Unlenn (Agent)
- [C] The chosen ship belongs to either combatant, because both players make combat rolls in that round and the card
  names "that player".
  src: card leaders/bsp_letnevagent; ticket T-0117
- [C] After the round, that player gains trade goods equal to the number of their ships of the chosen type in the
  active system, and only if one of those ships produced a hit in that round.
  src: card leaders/bsp_letnevagent; ticket T-0117
- [C] The trade goods go to the chosen ship's owner, while the card and its tracking stay with the agent's owner.
  src: card leaders/bsp_letnevagent; ticket T-0117

## Rear Admiral Farran (Commander)

- [A] All official rulings apply unchanged: a Dunlain Reaper and a Hel-Titan PDS using SUSTAIN DAMAGE both count, a
  unit damaged without SUSTAIN DAMAGE does not, trade goods are gained one at a time, and a player over the fleet pool
  must remove ships before the commander unlocks.
  src: card leaders/bsp_letnevcommander; tirules F_letnev.md#Rear Admiral Farran (Commander)
- [C] At the start of a space combat the player places 2 trade goods on the card for each of their non-fighter ships in
  the system, and one of those trade goods moves to the player on each SUSTAIN DAMAGE use.
  src: card leaders/bsp_letnevcommander; ticket T-0117
- [C] The trade goods on the card are not the player's until gained, and the ones left on the card are discarded when
  the combat ends.
  src: card leaders/bsp_letnevcommander; tirules R_sustain_damage.md#Rules Reference; ticket T-0117
- [C] The pool can run out before the combat does, so a later SUSTAIN DAMAGE use gives nothing.
  src: card leaders/bsp_letnevcommander; ticket T-0117

## Darktalon Treilla (Hero)

Official rulings dropped: none to carry, because `F_letnev.md#Darktalon Treilla — Dark Matter Affinity (Hero)` is an
empty heading.

- [U] The card stays in play after its ACTION and is purged at the end of that game round, when the 2 command tokens are gained; it cannot be used again while it waits in play (user 2026-12-08).
  Reasoning: a hero is purged after its abilities resolve, and the card sets its own moment ("At the end of that game round ... purge this card").
  src: card leaders/bsp_letnevhero; tirules R_leaders.md#Rules Reference; tirules R_purge.md#Rules Reference; ticket T-0117; user 2026-12-08
- [C] The player gains 2 command tokens at the end of that round and chooses the pools before the fleet limit returns.
  src: card leaders/bsp_letnevhero; ticket T-0117
- [B] When fewer than 2 command tokens are left in the player's reinforcements, the player gains only the tokens
  available. Why the same: a player cannot gain a command token that is not in reinforcements.
  src: card leaders/bsp_letnevhero; tirules R_command_tokens.md#Rules Reference
- [C] The player gains 1 trade good for each ship actually removed by the excess fleet decision, and no trade good for
  a ship the limit does not force out.
  src: card leaders/bsp_letnevhero; tirules R_fleet_pool.md#Rules Reference; ticket T-0117

## Dirzuga Rophal (Commander)

- [A] All official rulings apply unchanged: the produced unit must be paid for, a ship may be produced only when no
  other player has ships in that system, no unit uses PRODUCTION and Sarween Tools does not apply, an infantry may be
  produced even when only a space dock has PRODUCTION, and a unit may be taken from the board when reinforcements are
  empty.
  src: card leaders/bsp_arboreccommander; tirules F_arborec.md#Dirzuga Rophal (Commander)
- [A] A unit with PRODUCTION in an entropic scar still counts for the trigger.
  src: card leaders/bsp_arboreccommander; tirules F_arborec.md#Dirzuga Rophal (Commander)
- [C] "With the reduced cost of 1" makes the total cost of the production 1, and the player still pays it.
  src: card leaders/bsp_arboreccommander; ticket T-0117

## Ggrocuto Rinn (Agent)

The official rulings at `F_xxcha.md#Ggrocuto Rinn (Agent)` describe a card that readies a planet and may remove infantry
from that planet. The PAX card keeps "ready any planet" and widens the removal to any ground force in an adjacent
system.

- [A] A planet must be exhausted before Ggrocuto can ready it.
  src: card leaders/bsp_xxchaagent; tirules F_xxcha.md#Ggrocuto Rinn (Agent)
- [A] Ggrocuto may ready a planet another player controls.
  src: card leaders/bsp_xxchaagent; tirules F_xxcha.md#Ggrocuto Rinn (Agent)
- [A] A planet is adjacent to the system it is in and to every system adjacent to that one, so the ground force may
  come from the readied planet's own system.
  src: card leaders/bsp_xxchaagent; tirules F_xxcha.md#Ggrocuto Rinn (Agent)
- [C] The removal may take any player's ground force, infantry or mech, from a planet in a system adjacent to the
  readied planet.
  src: card leaders/bsp_xxchaagent; ticket T-0117
- [C] The planet is readied first, and the removal is optional and comes after it.
  src: card leaders/bsp_xxchaagent; ticket T-0117

## Elder Qanoj (Commander)

- [A] All official rulings apply unchanged: a planet with zero influence still casts one additional vote, the player
  may play rider cards and vote on the same agenda, Political Secret does not stop the vote, and a Nekro player holding
  the Alliance note may vote.
  src: card leaders/bsp_xxchacommander; tirules F_xxcha.md#Elder Qanoj (Commander)
- [C] The coexistence move happens right after any planet is readied during the action phase, and the player moves one
  of their own ground forces from that planet.
  src: card leaders/bsp_xxchacommander; tirules R_coexistence.md#Notes; ticket T-0117
- [C] The destination must hold another player's ground forces at that moment, because without them the move is a
  placement, not coexistence.
  src: card leaders/bsp_xxchacommander; tirules R_coexistence.md#Notes; ticket T-0117
- [U] Only a ground force may be moved into coexistence; a structure cannot.
  src: card leaders/bsp_xxchacommander; tirules R_coexistence.md#Notes; user 2026-12-07

## Emissary Taivra (Agent)

The official rulings at `F_creuss.md#Emissary Taivra (Agent)` describe the official link to every wormhole system. The
PAX card replaces that effect. PAX 1.0 rulings rewritten or dropped (PAX 1.1, 2026-12-16, P13 as changed by the
user): the trigger needs a non-delta, non-epsilon wormhole, the player chooses at least 1 of the alpha, beta and
gamma types present on the board (delta and epsilon are never offered), and the active system's own wormholes
are ignored for the tactical action.

- [C] The activated system must hold a wormhole that is neither delta nor epsilon at the moment of activation.
  src: card leaders/bsp_ghostagent; tirules F_creuss.md#Emissary Taivra (Agent); ticket T-0655; user 2026-12-16
- [A] A delta wormhole in the system does not stop the ability when the system also holds a wormhole that is
  neither delta nor epsilon.
  src: card leaders/bsp_ghostagent; tirules F_creuss.md#Emissary Taivra (Agent)
- [C] The inactive Wormhole Nexus contains a gamma wormhole, so choosing gamma makes the active system adjacent
  to it, and moving ships there flips the Nexus.
  src: card leaders/bsp_ghostagent; tirules R_wormhole_nexus.md#Rules Reference; ticket T-0655; user 2026-12-16
- [C] The player chooses at least 1 wormhole type among the alpha, beta and gamma types present on the board; an
  empty choice is refused.
  src: card leaders/bsp_ghostagent; ticket T-0118; ticket T-0655; user 2026-12-16
- [C] During this tactical action every player ignores all wormholes in the active system and treats that system
  as containing exactly 1 wormhole of each chosen type; systems that share a printed border stay adjacent.
  src: card leaders/bsp_ghostagent; tirules R_wormholes.md#Rules Reference; ticket T-0118; ticket T-0655; user 2026-12-16
- [C] Treating the system as containing a type makes it adjacent to the systems of that type for every player during
  that tactical action.
  src: card leaders/bsp_ghostagent; ticket T-0118
- [U] Delta and epsilon are never offered as types, even when present on the board.
  src: card leaders/bsp_ghostagent; rules R67.md §67.5; ticket T-0655; user 2026-12-16

## Sai Seravus (Commander)

- [A] Fighters are placed one at a time until one is placed for each eligible ship or the system's capacity is reached,
  and the player cannot remove a ground force to make room.
  src: card leaders/bsp_ghostcommander; tirules F_creuss.md#Sai Seravus (Commander)
- [A] A space dock in the active system can hold some of the placed fighters to keep the placement going.
  src: card leaders/bsp_ghostcommander; tirules F_creuss.md#Sai Seravus (Commander)
- [A] The ability works whenever the player's ships move, not only in the movement step of a tactical action; after a
  retreat there is no capacity in the active system.
  src: card leaders/bsp_ghostcommander; tirules F_creuss.md#Sai Seravus (Commander)
- [A] A ship triggers only if it moves through a wormhole, including one in the system where it started; a ship that
  passes a system containing a wormhole without using it does not trigger.
  src: card leaders/bsp_ghostcommander; tirules F_creuss.md#Sai Seravus (Commander)
- [A] Systems that contain Creuss wormhole tokens count for the unlock.
  src: card leaders/bsp_ghostcommander; tirules F_creuss.md#Sai Seravus (Commander)
- [C] The player places one fighter for each non-fighter ship that moved through a wormhole; a ship without capacity
  can trigger the ability, but the fighters still need unused capacity in the active system.
  src: card leaders/bsp_ghostcommander; ticket T-0118
- [C] Game effects cannot move other players' ships through a system that contains the owner's flagship unless the
  owner allows it, and the allowance lasts that tactical action.
  src: card leaders/bsp_ghostcommander; ticket T-0118

## Suffi An (Agent)

The `F_mentak.md#Suffi An (Agent)` heading is empty, so there is nothing to carry for the draw. The PAX card adds the
explore choice.

- [B] An action card drawn this way is not the status phase draw, so an effect that adds action cards to the Draw
  Action Cards step adds none here. Why the same: those additional cards come only from that step.
  src: card leaders/bsp_mentakagent; tirules F_ul.md#Slumberstate Computing (Breakthrough)
- [B] When another player copies Suffi An, the copying player and the pillaged player each draw, and the Mentak player
  does not. Why the same: the copy uses the same trigger for its own owner.
  src: card leaders/bsp_mentakagent; tirules F_yssaril.md#Ssruu (Agent)
- [C] After both draws the Mentak player may let one of the two players explore 1 of their own planets; the card names
  no chooser, so the Mentak's single offer names both the player and the planet.
  src: card leaders/bsp_mentakagent; tirules R_exploration.md#Rules Reference; ticket T-0118
- [C] A player who copies this agent is "you": they draw and they choose whether one of the two players explores.
  src: card leaders/bsp_mentakagent; tirules F_yssaril.md#Ssruu (Agent)

## S'ula Mentarion (Commander)

- [A] The opponent chooses which promissory note they give, and giving it is not a transaction.
  src: card leaders/bsp_mentakcommander; tirules F_mentak.md#S’ula Mentarion (Commander)
- [A] The ability cannot be used when the fourth cruiser comes from Salvage Operations after the win, and it can be
  used when the fourth cruiser is placed during the combat, even if that cruiser does not survive.
  src: card leaders/bsp_mentakcommander; tirules F_mentak.md#S’ula Mentarion (Commander)
- [C] The note and the action card are taken from the opponent's hand together, and each piece is taken only when the
  opponent has one.
  src: card leaders/bsp_mentakcommander; ticket T-0118
- [C] The opponent chooses both the note and the action card they give, the same way they choose the note alone on the
  official card.
  src: card leaders/bsp_mentakcommander; ticket T-0118

## Ipswitch, Loose Cannon (Hero)

- [A] Ships destroyed before the ability is used cannot be placed.
  src: card leaders/bsp_mentakhero; tirules F_mentak.md#Ipswitch, Loose Cannon — Sleeper Cell (Hero)
- [A] Capacity is not checked, so any number of fighters may be placed, while the fleet pool limit applies at all
  times.
  src: card leaders/bsp_mentakhero; tirules F_mentak.md#Ipswitch, Loose Cannon — Sleeper Cell (Hero)
- [A] No cost is paid for the placed ships, and when none of that type is left in reinforcements the player takes one
  from the board.
  src: card leaders/bsp_mentakhero; tirules F_mentak.md#Ipswitch, Loose Cannon — Sleeper Cell (Hero)
- [A] Both players choose and destroy their losses before the Mentak player places ships, and a ship placed for a
  Direct Hit arrives at once.
  src: card leaders/bsp_mentakhero; tirules F_mentak.md#Ipswitch, Loose Cannon — Sleeper Cell (Hero)
- [A] If all of the Mentak player's ships are destroyed, they may still place ships and the combat continues.
  src: card leaders/bsp_mentakhero; tirules F_mentak.md#Ipswitch, Loose Cannon — Sleeper Cell (Hero)
- [C] The opponent cannot resolve abilities that would move ships during this combat, and a retreat is not such an
  ability.
  src: card leaders/bsp_mentakhero; ticket T-0118

## Magmus (Commander)

- [A] All official rulings apply unchanged: the trade good is gained after the secondary ability resolves, several
  spent tokens give several trade goods one at a time, and the Scepter of Emelpar gives no trade good.
  src: card leaders/bsp_muaatcommander; tirules F_muaat.md#Magmus (Commander)
- [A] The commander must be unlocked before the token is spent, so the token spent on the action that produces the
  second war sun gives nothing.
  src: card leaders/bsp_muaatcommander; tirules F_muaat.md#Magmus (Commander)
- [C] Each of the player's war suns gains +1 capacity for each of their war suns and flagships on the board and for
  each supernova that contains their units.
  src: card leaders/bsp_muaatcommander; tirules R_capacity.md#Rules Reference; ticket T-0118
- [C] A supernova counts once, and a supernova created by the Prototype War Sun counts too.
  src: card leaders/bsp_muaatcommander; ticket T-0118
- [C] The unlock needs 2 war suns on the board at the same time, so producing a war sun no longer unlocks the
  commander by itself.
  src: card leaders/bsp_muaatcommander; ticket T-0117

## Rickar Rickani (Commander)

- [A] All official rulings apply unchanged: the +2 applies during the combat that unlocked him, and a system that
  meets several conditions still gives one +2.
  src: card leaders/bsp_winnucommander; tirules F_winnu.md#Rickar Rickani (Commander)
- [U] The added flagship clause gives +2 to the flagship's combat rolls against the player holding the Custodians
  token, and it stacks with the location bonus: a flagship fighting that player in a special system gets +4, while
  each clause alone still gives +2.
  src: card leaders/bsp_winnucommander; user 2026-12-08
- [C] The Custodians holder is the player who took the token, so the clause gives nothing while the Winnu player holds
  it.
  src: card leaders/bsp_winnucommander; ticket T-0118

## Mathis Mathinus (Hero)

Official rulings dropped: the three rulings at `F_winnu.md#Mathis Mathinus — Imperial Seal (Hero)` describe the official
ACTION, its chosen players and their command tokens, and the PAX card removed that shape. PAX 1.0 ruling
rewritten (PAX 1.1, 2026-12-16, P15): the trigger is narrower (another player's strategy card, during that
player's strategic action), and the card is not readied or exhausted again.

- [C] The ability is offered only after the player performs the secondary ability of another player's strategy
  card during that player's strategic action; it performs that card's primary alone, with no secondary window
  for other players, and the card is not readied or exhausted again.
  src: card leaders/bsp_winnuhero; ticket T-0118; ticket T-0655; user 2026-12-16
- [C] The PAX card is not an ACTION, so the component action button does not appear for it.
  src: card leaders/bsp_winnuhero; ticket T-0118
- [U] The primary ability performed through this hero is not a strategic action, so Acquiescence and other effects
  that trigger on a strategic action do not trigger.
  src: card leaders/bsp_winnuhero; tirules F_winnu.md#Mathis Mathinus — Imperial Seal (Hero); user 2026-12-07

## T'ro (Agent)

The `F_norr.md#T’ro (Agent)` heading is empty, so there is nothing to carry. The PAX card adds the alternative.

- [C] At the end of any player's tactical action the player may exhaust the card, and the active player may then place
  2 infantry on a planet they control in the active system.
  src: card leaders/bsp_sardakkagent; ticket T-0118
- [C] Only when that player declines the placement may they instead remove infantry from the active system equal to
  their tokens in the fleet pool to remove their command token from that system.
  src: card leaders/bsp_sardakkagent; ticket T-0118
- [C] With no tokens in the fleet pool the player removes no infantry and still removes the command token.
  src: card leaders/bsp_sardakkagent; ticket T-0118
- [C] The infantry for that alternative may come from the space area or from planets of the active system.
  src: card leaders/bsp_sardakkagent; ticket T-0118
- [U] Infantry has no component limit, so T'ro always places 2 infantry and never takes them from the board.
  src: card leaders/bsp_sardakkagent; user 2026-12-12
- [U] The 2 infantry come from reinforcements and go on one planet the player controls in the active system.
  src: card leaders/bsp_sardakkagent; ticket T-0647; user 2026-12-16

## Sh'val, Harbinger (Hero)

- [A] The Space Cannon Offense, Space Combat and Bombardment steps are skipped.
  src: card leaders/bsp_sardakkhero; tirules F_norr.md#Sh’val, Harbinger — Tekklar Conditioning (Hero)
- [A] The player's ships return to reinforcements and are not destroyed, so abilities that trigger on destruction do
  not apply, and abilities that trigger after a ship move cannot be used.
  src: card leaders/bsp_sardakkhero; tirules F_norr.md#Sh’val, Harbinger — Tekklar Conditioning (Hero)
- [A] Parley places the committed ground forces in the space area, where they must be removed to meet capacity.
  src: card leaders/bsp_sardakkhero; tirules F_norr.md#Sh’val, Harbinger — Tekklar Conditioning (Hero)
- [C] Each returned ship produces 1 hit on the defender's ground forces, and the defender assigns those hits at once,
  Sustain Damage included.
  src: card leaders/bsp_sardakkhero; ticket T-0118
- [C] Other players cannot play action cards during that action.
  src: card leaders/bsp_sardakkhero; ticket T-0118
- [C] The hits may be split among the defender's ground forces on several planets of the active system; the defender
  assigns them.
  src: card leaders/bsp_sardakkhero; ticket T-0118
- [C] "The defender" is the player who controls the planet. There is only one defender. If several controlling
  players hold eligible ground forces in the active system, the N'orr player picks a planet among those with an
  eligible controller, and its controller is the sole defender.
  src: card leaders/bsp_sardakkhero; user 2026-12-12

## Trrakan Aun Zulok (Commander)

- [A] All official rulings apply unchanged: a ship that gains BOMBARDMENT from Blitz counts for the unlock and
  Experimental Battlestation does not.
  src: card leaders/bsp_argentcommander; tirules F_argent.md#Trrakan Aun Zulok (Commander)
- [A] "Combat" is a unit attribute rather than a unit ability, so the extra die applies to ANTI-FIGHTER BARRAGE,
  SPACE CANNON and BOMBARDMENT rolls only and never to a combat roll.
  src: card leaders/bsp_argentcommander; tirules F_argent.md#Trrakan Aun Zulok (Commander)
- [U] Your units in systems that contain your command tokens and are adjacent to the active system may use
  ANTI-FIGHTER BARRAGE, SPACE CANNON and BOMBARDMENT; the clause buffs every unit ability (user 2026-12-08).
  Remote ANTI-FIGHTER BARRAGE is automatic: it happens with the combat like any AFB and has no downside for its
  owner, so the player is not asked (orchestrator decision 2026-12-08).
  src: card leaders/bsp_argentcommander; user 2026-12-08; tirules F_argent.md#Trrakan Aun Zulok (Commander); ticket T-0235
- [C] The remote ability still needs the system to be adjacent to the active system, and a missing map offers no
  remote fire.
  src: card leaders/bsp_argentcommander; ticket T-0118

## Open questions

None.

## Implementation gaps

Not rulings. Each entry is a place where the engine disagrees with a point above; each fix needs its own ticket.

None.
