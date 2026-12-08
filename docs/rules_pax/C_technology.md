# PAX 1.0 Technology and Breakthroughs

Our own rulings for the PAX 1.0 technology set and the PAX breakthroughs (`docs/rules_pax/README.md`, user
decision 2026-12-07). They apply only in a PAX game (`decks.content_set == "pax-1.0"`). Authority inside a PAX
game: PAX card text in `assets/` first, then this file, then `docs/rules_tirules/`, then `docs/rules/R<NN>.md`
(`R67.md` = PAX).

Classes: **[A]** an official ruling carried over (the PAX entry keeps the official text, or changes only numbers
or adds a clause that does not touch the point); **[B]** an analogy to an official ruling for a component that
works the same way; **[C?]** a proposed ruling for a new interaction, **not in force** until reviewed - it
becomes `[C]` (orchestrator) or `[U]` (user). Every point cites a resolvable `src`.

Scope: this file covers the PAX technologies of T-0110, T-0111, T-0113 and T-0114 and the breakthroughs of
T-0116, plus E-Res Siphons (T-0092). The T-0112 capture technologies (Self-Assembly Routines and the four
infantry upgrades) belong to the capture batch and are not in this file.

## Technologies (general)

- [A] A unit upgrade has no colour and does not satisfy prerequisites.
  src: tirules R_technology.md#Rules Reference
- [A] An exhausted technology still satisfies prerequisites.
  src: tirules R_technology.md#Notes
- [A] Gaining a technology ignores its prerequisites, while researching it does not.
  src: tirules R_technology.md#Rules Reference
- [A] A player who owns a faction-specific unit upgrade cannot research or gain the generic upgrade for that unit type.
  src: tirules R_unit_upgrades.md#Notes
- [A] A breakthrough is not a technology. It cannot meet a technology prerequisite or an objective's technology requirement.
  src: tirules R_breakthroughs.md#Notes
- [C] In a PAX game a replaced card with no PAX registration is inert: no official hook runs for it, even where the PAX text repeats the official text.
  src: rules R67.md §67.8

## Antimass Deflectors

- [A] The -1 applies to Space Cannon rolls in both the Space Cannon Offense and the Space Cannon Defense steps.
  src: card technologies/bsp_amd; tirules C_technology.md#Antimass Deflectors
- [A] If a player gains then loses the technology, their ships may stay in and move out of asteroid fields they are in, but cannot move more units into or through them.
  src: card technologies/bsp_amd; tirules C_technology.md#Antimass Deflectors
- [C] The retreat penalty lowers the opponent's combat rolls for that combat round, in space combat only.
  src: card technologies/bsp_amd; ticket T-0110
- [A] The retreat penalty does not lower the opponent's anti-fighter barrage rolls, because effects on combat rolls do not affect anti-fighter barrage.
  src: card technologies/bsp_amd; tirules R_anti_fighter_barrage.md#Rules Reference; ticket T-0110

## Graviton Laser System

- [A] The +1 applies to every die rolled for the Space Cannon roll, including dice a unit rolls by using another unit's Space Cannon, such as the Ral Nel Linkships.
  src: card technologies/bsp_gls; tirules C_technology.md#Graviton Laser System
- [A] Hits produced under it may still be canceled by the SUSTAIN DAMAGE ability.
  src: card technologies/bsp_gls; tirules C_technology.md#Graviton Laser System
- [A] It has no effect during the Space Cannon Defense step, and that ruling applies to the PAX +1 too.
  src: card technologies/bsp_gls; tirules C_technology.md#Graviton Laser System; ticket T-0110
- [C] The card is exhausted before the Space Cannon Offense roll, and the hits must be assigned to non-fighter ships while able.
  src: card technologies/bsp_gls; ticket T-0110
- [C] The granted SUSTAIN DAMAGE may cancel any hit against any of your units in that system, not only a hit assigned to the shielded structure.
  src: card technologies/bsp_gls; tirules C_technology.md#Graviton Laser System

## Plasma Scoring

- [A] Only one additional die is rolled for each bombardment or Space Cannon roll, however many units use the ability.
  src: card technologies/bsp_ps; tirules C_technology.md#Plasma Scoring
- [A] During an invasion of several planets, each planet's Space Cannon Defense roll gets the additional die.
  src: card technologies/bsp_ps; tirules C_technology.md#Plasma Scoring
- [A] When a player makes separate Bombardment rolls against coexisting players on one planet, only one of those rolls gets the die.
  src: card technologies/bsp_ps; tirules C_technology.md#Plasma Scoring
- [A] A space dock using Space Cannon through Experimental Battlestation may roll the additional die.
  src: card technologies/bsp_ps; tirules C_technology.md#Plasma Scoring
- [A] The rulings for Trrakan Aun Zulok apply: the die is for anti-fighter barrage, Space Cannon and Bombardment only, never for combat rolls.
  src: card technologies/bsp_ps; tirules F_argent.md#Trrakan Aun Zulok (Commander); ticket T-0110
- [C] The player chooses which unit rolls the additional die.
  src: card technologies/bsp_ps; ticket T-0110

## Neural Motivator

- [A] The draw bonus applies only to the Draw Action Card step of the status phase. It does not apply to the Politics strategy card, the Minister of Policy law, the Functioning Base exploration card or The Prophet's Tears relic.
  src: card technologies/bsp_nm; tirules C_technology.md#Neural Motivator
- [C] The action card hand limit is increased by 2.
  src: card technologies/bsp_nm; ticket T-0110

## Magen Defense Grid

Official rulings dropped: the Magen Defense Grid Ω and ΩΩ rulings describe other cards, and the PAX entry is a new effect.

- [C] "Action cards" covers any opponent action card that would damage or destroy a war sun; in the engine today that is Direct Hit.
  src: card technologies/bsp_md; ticket T-0110
- [U] The start-of-ground-combat hits come one per PLANETARY SHIELD unit on the planet, and the technology's owner picks which opposing ground force takes each hit (type and damage state); only that chosen unit may cancel the hit with SUSTAIN DAMAGE.
  src: card technologies/bsp_md; tirules C_technology.md#Magen Defense Grid ΩΩ; ticket T-0110; user 2026-12-08
- [C] The +1 applies only against units in the firing unit's own system. A unit firing into another system, such as a PDS firing at an adjacent system, gets no bonus.
  src: card technologies/bsp_md; tirules C_technology.md#Magen Defense Grid ΩΩ
- [A] The card's owner picks any opposing ground force, a damaged one included, and only that chosen ground force may cancel the hit with SUSTAIN DAMAGE, and only if it is undamaged.
  src: card technologies/bsp_md; tirules C_technology.md#Magen Defense Grid ΩΩ; tirules R_sustain_damage.md#Rules Reference; ticket T-0110

## Sarween Tools

- [A] If units are produced without any unit using its PRODUCTION ability, the first clause gives no reduction.
  src: card technologies/bsp_st; tirules C_technology.md#Sarween Tools
- [C] The exhaust clause works only during your turn, when a space dock in your home system uses PRODUCTION, and gives -1 for each of your space docks on a planet in a home system.
  src: card technologies/bsp_st; ticket T-0110
- [C] A space dock whose planet counts as home through Space Dock II is counted, and only while its owner is the active player.
  src: card technologies/bsp_st; rules R67.md §67.7; ticket T-0113
- [C] A standalone strategy-card grant (Construction or Warfare secondary) can use the toggle, because it is a regular dock PRODUCTION use. A free card grant (Sling Relay, Integrated Economy) cannot.
  src: card technologies/bsp_st; rules R55.md §55.4; ticket T-0110
- [C] Both reductions apply to the same production, and the exhaust applies once for each PRODUCTION use.
  src: card technologies/bsp_st; ticket T-0110

## Duranium Armor

Official rulings dropped: the repair is now optional and paid, so the "mandatory repair each round" rulings no longer hold.

- [A] Only units participating in the combat may be repaired.
  src: card technologies/bsp_da; tirules C_technology.md#Duranium Armor
- [A] It may repair a unit damaged by Space Cannon or Bombardment hits from just before the combat, in the first combat round.
  src: card technologies/bsp_da; tirules C_technology.md#Duranium Armor
- [A] It may repair a unit damaged during the round without using SUSTAIN DAMAGE.
  src: card technologies/bsp_da; tirules C_technology.md#Duranium Armor
- [C] The repair is optional. It costs 1 resource only when the repaired unit used SUSTAIN DAMAGE this round; a free repair needs no payment.
  src: card technologies/bsp_da; ticket T-0110
- [C] It is still resolved once per combat round, at the end of the Assign Hits substep.
  src: card technologies/bsp_da; tirules C_technology.md#Duranium Armor; ticket T-0110

## Assault Cannon

- [A] The destruction clause is mandatory when its condition is met.
  src: card technologies/bsp_asc; tirules C_technology.md#Assault Cannon
- [A] If the player loses ships before it resolves and has fewer than three non-fighter ships, it cannot be used.
  src: card technologies/bsp_asc; tirules C_technology.md#Assault Cannon
- [A] SUSTAIN DAMAGE and other hit-canceling effects cannot prevent the destroyed ship.
  src: card technologies/bsp_asc; tirules C_technology.md#Assault Cannon
- [A] An ability that adds ships at the start of combat can bring the count to three, and then it may be used.
  src: card technologies/bsp_asc; tirules C_technology.md#Assault Cannon
- [C] The second clause is optional: at the start of a space combat round, exhaust the card and choose one non-fighter, non-ground-force unit type in the active system. Your units of that type roll twice that round.
  src: card technologies/bsp_asc; ticket T-0110
- [C] The unit rolls all of its dice twice, bonus dice included.
  src: card technologies/bsp_asc; ticket T-0110

## Gravity Drive

- [A] The +1 may be combined with the +1 from the Flank Speed action card, for +2 to one ship's move value.
  src: card technologies/bsp_gd; tirules C_technology.md#Gravity Drive
- [C] Using the +1 exhausts the card, while the official version is free.
  src: card technologies/bsp_gd; ticket T-0110
- [C] After movement the player may spend 1 resource to ready the card only if the +1 was used this tactical action and a ship started in, passed through or ended in a gravity rift, supernova or wormhole system. Asteroid fields do not count.
  src: card technologies/bsp_gd; ticket T-0110

## Transit Diodes

- [A] The player may remove ground forces from a system that contains their command token, from a planet or a space area, and from different systems, and may place them on different planets.
  src: card technologies/bsp_td; tirules C_technology.md#Transit Diodes
- [A] A damaged mech stays damaged when it is removed and placed.
  src: card technologies/bsp_td; tirules C_technology.md#Transit Diodes
- [C] The second clause is used before the dice of a ground combat round. The player removes all their ground forces in that combat and places them on one other planet they control that contains a structure. The combat planet is never offered.
  src: card technologies/bsp_td; ticket T-0110
- [C] "All your ground forces in that combat" means the infantry and mechs on the combat planet.
  src: card technologies/bsp_td; ticket T-0110
- [A] If the last of the player's ground forces leaves the combat planet, the ground combat ends at once and the emptied side loses.
  src: card technologies/bsp_td; tirules R_ground_combat.md#Rules Reference; ticket T-0110

## Scanlink Drone Network

- [A] For the activation explore, the unit must be on the planet before the Movement step.
  src: card technologies/bsp_sdn; tirules C_technology.md#Scanlink Drone Network
- [C] The extra card comes from the same deck as the first card of that planet. The card is exhausted as the cost before the draw, and "2 or more structures" is read from the units on that planet.
  src: card technologies/bsp_sdn; ticket T-0111
- [C] When another effect already allows the same extra draw (the Naaz-Rokha Distant Suns mech), the exhaust is charged only if no other permit allows it.
  src: card technologies/bsp_sdn; ticket T-0111

## Psychoarchaeology

Official rulings dropped: the PAX card has no trade-goods clause, so the rulings about exhausting planets for trade goods describe the official card only.

- [A] A planet with two technology specialties can ignore either or both matching prerequisite symbols in one exhaustion.
  src: card technologies/bsp_pa; tirules R_technology.md#Rules Reference
- [C] The first clause lets specialties be used without exhausting planets, even exhausted ones.
  src: card technologies/bsp_pa; ticket T-0111
- [C] The second ability needs a ready planet with a technology specialty and an exhausted technology of the matching colour. The technology's prerequisites of that colour must not exceed the matching specialties on controlled planets, and Tiamat's two specialties count twice.
  src: card technologies/bsp_pa; ticket T-0111
- [C] This counts as using specialties for SYNERGY and other effects.
  src: card technologies/bsp_pa; ticket T-0111
- [C] The ability is offered even when the technology is already readied; paying then does nothing.
  src: card technologies/bsp_pa; ticket T-0111

## Predictive Intelligence

- [A] The card cannot cast its additional votes while it is exhausted.
  src: card technologies/bsp_pi; tirules C_technology.md#Predictive Intelligence
- [C] Structures on the whole board count, in space and on planets. With no structure there is no offer.
  src: card technologies/bsp_pi; ticket T-0111
- [C] The card is exhausted when the votes are cast and readied only if the outcome voted for resolves. A losing outcome leaves it exhausted.
  src: card technologies/bsp_pi; ticket T-0111

## Dacxive Animators

The official heading is empty, so there is nothing to carry.

- [C] "Your infantry on a planet is destroyed" covers any destruction (bombardment, ground combat, card effects), not only combat. Mech losses do not count.
  src: card technologies/bsp_dxa; ticket T-0111
- [C] The once-per-planet-per-action limit is keyed by the planet and the player's action counter, and applies to both the destroyed trigger and the ground-combat win.
  src: card technologies/bsp_dxa; ticket T-0111
- [C] The infantry may be placed on that planet even if the player does not control it.
  src: card technologies/bsp_dxa; ticket T-0111

## Sling Relay

- [A] The produced unit must be paid for, and the ACTION cannot be used without producing a unit.
  src: card technologies/bsp_sr; tirules C_technology.md#Sling Relay
- [C] The adjacent placement is legal only if that system contains your units or a planet you control. Its cost is doubled and paid normally, and the production rules of the target system still apply (blockade, capacity).
  src: card technologies/bsp_sr; ticket T-0111
- [C] The doubled cost is twice the printed total, with no rounding.
  src: card technologies/bsp_sr; ticket T-0111

## Integrated Economy

Official rulings dropped: the PAX ACTION is a normal PRODUCTION use, so "no unit is using its Production ability" no longer holds and Sarween Tools can apply; the planet-gain clause is gone.

- [A] The produced units must be paid for.
  src: card technologies/bsp_ie; tirules C_technology.md#Integrated Economy
- [A] Effects that let a player produce a unit for less than its cost do not change that unit's cost.
  src: card technologies/bsp_ie; tirules C_technology.md#Integrated Economy
- [C] The ACTION is a regular PRODUCTION use, so Sarween Tools applies.
  src: card technologies/bsp_ie; ticket T-0111; rules R55.md §55.4
- [C] The token comes from the strategy pool and is gained back only when the chosen system is the home system.
  src: card technologies/bsp_ie; ticket T-0111
- [U] The fresh placement works only when the PRODUCTION use is in your home system (the card's "When you use the PRODUCTION abilities in your home system"): a production in any other system gets no adjacent placement, its own ACTION included, unless a PAX space dock whose own text treats it as home produces there (user 2026-12-08: that dock counts for this clause and for the ACTION's command token alike). Count all of your structures on the board. Floor(structures / 2) produced units may go to systems adjacent to the producing home system that contain your units, and only that many per PRODUCTION use (several produce calls share the allowance).
  src: card technologies/bsp_ie; ticket T-0111; ticket T-0206; ticket T-0225; user 2026-12-08
- [C] A ship cannot be placed in an adjacent system in which another player has ships (blockade), because the placement follows the production rules of the target system.
  src: card technologies/bsp_ie; tirules C_technology.md#Integrated Economy; card technologies/bsp_sr; ticket T-0206
- ⚠️ ASSUMPTION: the card names only the system, so a produced GROUND FORCE placed in an adjacent system goes onto a planet the player controls in that system; with no controlled planet there only ships may be placed.
  src: card technologies/bsp_ie; tirules C_technology.md#Integrated Economy; ticket T-0206 (user decision pending)

## Fleet Logistics

- [A] The card may be used in the same turn it is gained.
  src: card technologies/bsp_fl; tirules C_technology.md#Fleet Logistics
- [A] If a turn is ended by a game effect, it cannot give an additional action.
  src: card technologies/bsp_fl; tirules C_technology.md#Fleet Logistics
- [A] It cannot be used to pass in the same turn the player performed an action.
  src: card technologies/bsp_fl; tirules C_technology.md#Fleet Logistics
- [A] If the second action would be a component action playing an action card and the card is canceled, no alternate second action is required.
  src: card technologies/bsp_fl; tirules C_technology.md#Fleet Logistics
- [A] If the first action is a strategic action, the other players resolve the secondary ability before the second action.
  src: card technologies/bsp_fl; tirules C_technology.md#Fleet Logistics
- [A] Start and end of turn effects do not trigger between the two actions.
  src: card technologies/bsp_fl; tirules C_technology.md#Fleet Logistics
- [C] The ACTION moves one ship, never a fighter, to an adjacent system that contains your ships. It costs half the ship's printed cost rounded up, and anomalies are not special.
  src: card technologies/bsp_fl; ticket T-0111
- [A] The moved ship may transport fighters and ground forces up to its capacity.
  src: card technologies/bsp_fl; tirules R_transport.md#Rules Reference; ticket T-0111

## X-89 Bacterial Weapon

Official rulings dropped: the X-89 Bacterial Weapon ΩΩ rulings describe the official double-hits card, not this one.

- [C] "Ground forces" means infantry and mechs.
  src: card technologies/bsp_x89c4; ticket T-0111
- [C] The first clause needs the player to be the active player, the planet to be in the active system and a tactical action to be running. A destruction caused by a third party during that action also counts.
  src: card technologies/bsp_x89c4; ticket T-0111
- [U] The second clause applies to every destruction of the owner's ground forces on a planet, not only ground combat: any site that destroys them asks one central point first (`core/destruction`). The owner chooses which half, rounded up, survives. At a site whose hits are still waiting for the owner's assignment (ground combat's Assign Hits step, BOMBARDMENT, SPACE CANNON DEFENSE) the card shrinks those hits by ceil(destroyed / 2) - `destroyed` counts the losses after every SUSTAIN DAMAGE the owner could use - and the owner assigns the rest, so the owner picks the survivors. At a planned removal (the action cards Plague, Unstable Planet and Cripple Defenses, the faction abilities Seethe, Devour, Alarum, Armageddon Relay, Deorbit Barrage and the Bastion hero, the L1Z1X Assimilate excess, Neural Parasite, PAX Direct Hit) the units stay on the board while the offer waits and the owner picks the survivors through the offer's form; the effect's own tail fires while the offer waits - `cards.action_played/AFTER` for an action card, `component.action/AFTER` for a component action - that is the intended "would be destroyed" timing. Stellar Converter never asks: that one effect removes the planet, so no survivor could stay (`destruction.destroy(..., planet_removed=True)`, site metadata). Agenda destructions ask too (T-0239): both Compensated Disarmaments, both Swords to Plowshares, both Colonial Redistributions, the Ixthian Artifact disaster and its neighbour losses, and the Absol Anti-Intellectual Revolution pause per owner and then finish their tail from the post-choice board - control, the trade goods paid per unit destroyed, and the units the controller of the planet moves. The faction sites finish their own tail from the board too (T-0240): the `units` of Seethe's effect, Devour's trade goods and technology (which never read the board, so that removal is a pure deferral), Alarum's transfer of the survivors, Armageddon Relay's note, Deorbit Barrage's next owner, Apollo's note and roll summary, and Neural Parasite's note. Under PAX the Seethe plot captures and returns units instead of destroying them (`hooks/firmament_pax.py`), so that official site is routed for completeness - no PAX game reaches it with a destruction. PAX Direct Hit names ONE unit, so the plan carries its exact state: declining destroys that unit and a survivor keeps it. A queued destruction only joins a pause of the same effect (`destruction.destroy(..., effect=)`, T-0239 review): another key raises like an unrelated pause.
  src: card technologies/bsp_x89c4; ticket T-0111; ticket T-0205; ticket T-0226; ticket T-0240; user 2026-12-08
- [C] "Ground forces" includes a structure that is also a ground force (Hel-Titan PDS: tirules `C_agendas.md`, Compensated Disarmament). It asks the point itself, is a clause-1 target, and is never an "exposed structure" under R_pds/4 - it holds the planet like infantry does. One classification (`ship_roles.ground_types`) serves the point, clause 1 and every site.
  src: card technologies/bsp_x89c4; tirules C_agendas.md#Compensated Disarmament; user 2026-12-08; ticket T-0240

## Hyper Metabolism

Official rulings dropped: the tirules ruling describes the official card ("gain 3 command tokens instead of 2").

- [C] At the end of your turn you may exhaust the card to gain 1 command token, and you choose the pool. The reinforcement cap applies.
  src: card technologies/bsp_hm; ticket T-0111
- [C] During the action phase the card can be readied by a game effect only if its owner pays 2 influence. The status-phase bulk ready is free, and trade goods may pay the influence.
  src: card technologies/bsp_hm; ticket T-0111
- [C] The card's owner pays the 2 influence, whoever readies it.
  src: card technologies/bsp_hm; ticket T-0111

## Space Dock II

- [A] A space dock does not have a capacity value. It lets fighters in its system not count against capacity, and two docks exempt up to six fighters.
  src: card technologies/bsp_sd2; tirules C_units.md#Space Dock
- [A] A space dock's PRODUCTION value is not affected by whether its planet is exhausted.
  src: card technologies/bsp_sd2; tirules C_units.md#Space Dock
- [C] During your turn the dock and its planet count as your home system, only through the player-aware central point. Another planet of the same system does not.
  src: card technologies/bsp_sd2; ticket T-0113; rules R67.md §67.7
- [C] Sarween Tools counts a dock treated as home only in PAX and only during the owner's turn. An official game keeps the old count.
  src: card technologies/bsp_sd2; ticket T-0113
- [C] The PRODUCTION value is the planet's resources plus 5, and up to 4 fighters are exempt. Both numbers come from the PAX card text, not from the copied official data fields.
  src: card technologies/bsp_sd2; ticket T-0113
- [C] An "outside your home system" objective still uses the true home system, because the treated home is a benefit the player chooses to apply.
  src: card technologies/bsp_sd2; ticket T-0113

## Floating Factory II

- [A] A Floating Factory does not count toward the fleet pool, and there is no limit on how many may be in one system.
  src: card technologies/bsp_ffac2; tirules F_saar.md#Floating Factory (Unit)
- [A] When it produces ground forces they may be placed in the space area or on a planet they control in that system.
  src: card technologies/bsp_ffac2; tirules F_saar.md#Floating Factory (Unit)
- [A] It may move into the active system and use PRODUCTION in the same tactical action.
  src: card technologies/bsp_ffac2; tirules F_saar.md#Floating Factory (Unit)
- [A] Game effects that affect ship movement, such as Gravity Drive, Flank Speed, Light/Wave Deflector and Antimass Deflectors, may affect it.
  src: card technologies/bsp_ffac2; tirules F_saar.md#Floating Factory (Unit)
- [A] It must roll for removal when it moves through or out of a gravity rift, and it receives the +1 to its movement.
  src: card technologies/bsp_ffac2; tirules F_saar.md#Floating Factory (Unit)
- [C] During your turn the dock and your planets in its system count as home. Another player's planet in that system does not.
  src: card technologies/bsp_ffac2; ticket T-0113
- [C] If it is blockaded it is destroyed, as the ordinary Floating Factory rules say.
  src: card technologies/bsp_ffac2; tirules F_saar.md#Floating Factory (Unit); ticket T-0113

## Dimensional Tear II

- [A] A system containing it is an anomaly and qualifies for Make History and similar objectives.
  src: card technologies/bsp_dt2; tirules F_vuilraith.md#Dimensional Tear (Unit)
- [A] Multiple Dimensional Tears in one system have no additional effects.
  src: card technologies/bsp_dt2; tirules F_vuilraith.md#Dimensional Tear (Unit)
- [A] If a ship moves through or out of the same gravity rift several times, the rift gives +1 only once, but the ship rolls for removal each time.
  src: card technologies/bsp_dt2; tirules F_vuilraith.md#Dimensional Tear (Unit)
- [A] In a system that is already a gravity rift, the owner's ships do not roll for removal.
  src: card technologies/bsp_dt2; tirules F_vuilraith.md#Dimensional Tear (Unit)
- [A] In a nebula, the +1 applies after the nebula sets the move value to 1.
  src: card technologies/bsp_dt2; tirules F_vuilraith.md#Dimensional Tear (Unit)
- [A] If the plastic figure is destroyed, the token is removed too.
  src: card technologies/bsp_dt2; tirules F_vuilraith.md#Dimensional Tear (Unit)
- [C] This system is a gravity rift the owner's ships do not roll for. Up to 13 fighters are exempt, and the dock and its planet count as home during the owner's turn.
  src: card technologies/bsp_dt2; ticket T-0113
- [A] If the Nekro player copies this unit upgrade with Valefar Assimilator, systems with Nekro docks are gravity rifts for the Vuil'raith player.
  src: card technologies/bsp_dt2; tirules F_vuilraith.md#Dimensional Tear (Unit); ticket T-0113

## 4X41C "Helios" V2

- [A] The planet's resource value is increased by two, and the bonuses of Helios I and Helios II do not stack.
  src: card technologies/bsp_helios2; tirules F_bastion.md#4X41C “Helios” (Unit)
- [A] The PRODUCTION value is calculated from the modified resource value, after this unit's increase.
  src: card technologies/bsp_helios2; tirules F_bastion.md#4X41C “Helios” (Unit)
- [C] Up to 4 fighters are exempt, and during your turn the dock and its planet count as home.
  src: card technologies/bsp_helios2; ticket T-0113

## Super Dreadnought II

The F_lizix heading "Super Dreadnought (Unit)" is empty, so there is nothing to carry.

- [A] A player who owns the L1Z1X faction unit upgrade cannot also gain the generic Dreadnought II.
  src: card technologies/bsp_sdn2; tirules R_unit_upgrades.md#Notes
- [C] The Direct Hit immunity covers the Direct Hit action card only.
  src: card technologies/bsp_sdn2; ticket T-0113
- [C] The after-invasion window is the end of that invasion. It counts only planets gained in it and the owner's dreadnoughts in the system. The player may ready any one exhausted technology.
  src: card technologies/bsp_sdn2; ticket T-0113
- [C] Readying a Hyper Metabolism in the action phase still costs 2 influence. Without that payment it is not offered.
  src: card technologies/bsp_sdn2; card technologies/bsp_hm; ticket T-0111

## Advanced Carrier II

The F_sol heading "Advanced Carrier (Unit)" is empty, so there is nothing to carry.

- [A] A player who owns the Sol faction unit upgrade cannot also gain the generic Carrier II.
  src: card technologies/bsp_ac2; tirules R_unit_upgrades.md#Notes
- [C] "Moves through" means intermediate systems only. The +1 applies when the route passes through at least 2 different systems that contain the owner's command tokens.
  src: card technologies/bsp_ac2; ticket T-0113

## Prototype War Sun II

The F_muaat heading "Prototype War Sun (Unit)" is empty, so there is nothing to carry.

- [A] A player who owns the Muaat faction unit upgrade cannot also gain the generic War Sun.
  src: card technologies/bsp_pws2; tirules R_unit_upgrades.md#Notes
- [C] Other players' units in its system lose PLANETARY SHIELD. The engine applies this through the invasion hook, so it covers more than the ordinary attacking war sun ignore.
  src: card technologies/bsp_pws2; ticket T-0113
- [U] During an action the owner may assign a hit to this unit. One system other than Mecatol Rex that contains their flagship is treated as a supernova for that whole action, in practice to the end of the turn; a combat does not end it.
  src: card technologies/bsp_pws2; ticket T-0113; user 2026-12-08
- [C] The system is a supernova in every respect for that action: ships cannot move into or through it, and it counts as an anomaly.
  src: card technologies/bsp_pws2; ticket T-0113

## Bioplasmosis

- [A] No infantry may move beyond an adjacent system. Different infantry may still chain, one moving A to B while another moves B to C.
  src: card technologies/bsp_bio; tirules F_arborec.md#Bioplasmosis (Technology)
- [A] It cannot move a Letani Behemoth.
  src: card technologies/bsp_bio; tirules F_arborec.md#Bioplasmosis (Technology)
- [C] The ACTION moves ground forces (mechs included) and structures, uses the movement adjacency layer (wormholes count), never places into a space area, and recomputes control on every touched planet.
  src: card technologies/bsp_bio; ticket T-0114
- [C] The production discount applies when the system is connected to the home system by a path of adjacent systems that contain your units.
  src: card technologies/bsp_bio; ticket T-0114
- [C] Every system on the path must contain your units.
  src: card technologies/bsp_bio; ticket T-0114

## Production Biomes

The F_hacan heading "Production Biomes (Technology)" is empty, so there is nothing to carry.

- [C] The ACTION exhausts the card to gain 3 trade goods and give 2 trade goods to one other player. It costs no strategy token.
  src: card technologies/bsp_pm; ticket T-0114

## Yin Spinner

- [A] The infantry may be placed on a planet that does not contain a unit with PRODUCTION.
  src: card technologies/bsp_yso; tirules F_yin.md#Yin Spinner (replaced by Ω) (Technology)
- [A] It places infantry each time the player's units use PRODUCTION, regardless of how many units are produced.
  src: card technologies/bsp_yso; tirules F_yin.md#Yin Spinner (replaced by Ω) (Technology)
- [C] When spending resources to research, the player may spend commodities as resources. The payment's purpose gates it, so commodities never become trade goods elsewhere.
  src: card technologies/bsp_yso; ticket T-0114
- [C] The PAX Integrated Economy ACTION triggers Yin Spinner, because the units use PRODUCTION and the premise of the official F_yin ruling is gone.
  src: card technologies/bsp_yso; card technologies/bsp_ie; tirules F_yin.md#Yin Spinner (replaced by Ω) (Technology)

## Impulse Core

- [A] It resolves before the Anti-Fighter Barrage step of a space combat, so destroyers it destroys do not make an anti-fighter barrage roll.
  src: card technologies/bsp_ic; tirules F_yin.md#Impulse Core (Technology)
- [A] The owner of the units that are hit assigns the hits, and the chosen ship must be in the target system.
  src: card technologies/bsp_ic; tirules F_yin.md#Impulse Core (Technology)
- [C] Hits outside combat use the Sh'val path. The target player assigns them and must choose non-fighter ships while able. SUSTAIN DAMAGE stays their choice.
  src: card technologies/bsp_ic; ticket T-0114
- [C] "Produce infantry in your home system" is a free placement from reinforcements on one planet you control there, up to the number of destroyed ships.
  src: card technologies/bsp_ic; ticket T-0114
- [C] All hits go into one adjacent system.
  src: card technologies/bsp_ic; ticket T-0114

## Instinct Training

- [A] All official rulings apply unchanged: it may cancel Sabotage, a second copy of a canceled card may be played, no costs are paid for a canceled card, the target is announced before the cancel, and dice are rolled and cards drawn only after every player declines.
  src: card technologies/bsp_it; tirules F_xxcha.md#Instinct Training (Technology)
- [C] The PAX card costs only its exhaust, not a strategy-pool token.
  src: card technologies/bsp_it; ticket T-0114

## L4 Disruptors

Official rulings dropped: the tirules ruling (Space Cannon against Letnev ships) describes the official card, whose text the PAX entry replaces.

- [C] One trigger per spend, not per trade-good pair. Only trade goods paid as a cost trigger it. A gift in a transaction is not a spend, and commodities spent as trade goods do not count.
  src: card technologies/bsp_l4; ticket T-0114
- [C] Two payments of 1 trade good are two spends, so neither triggers the card.
  src: card technologies/bsp_l4; ticket T-0114

## Inheritance Systems

- [A] The 2 resources are paid in addition to and separately from any other research cost, and the owner of Minister of Sciences still pays them.
  src: card technologies/bsp_is; tirules F_lizix.md#Inheritance Systems (Technology)
- [A] It may be used when researching a unit upgrade, including the L1Z1X Super Dreadnought II.
  src: card technologies/bsp_is; tirules F_lizix.md#Inheritance Systems (Technology)
- [A] If it is researched as the first of two technologies researched back to back, it may be used immediately for the second.
  src: card technologies/bsp_is; tirules F_lizix.md#Inheritance Systems (Technology)
- [C] The second clause gains a copy of 1 non-faction technology owned by the planet's previous controller. It never removes the technology from the owner and excludes unit upgrades.
  src: card technologies/bsp_is; ticket T-0114
- [C] It resolves at the WHEN point of Planet Control Gained, before Assimilate replaces the structures, so it reads the previous controller from the window, not the live board.
  src: card technologies/bsp_is; ticket T-0114

## E-Res Siphons

- [A] All official rulings apply unchanged: it triggers when the system is activated even if no hostile act follows, and not when an effect other than activation (for example Diplomacy) places a command token.
  src: card technologies/bsp_ers; tirules F_jol_nar.md#E–Res Siphons (Technology)
- [C] The PAX amount is 3 trade goods, read from the card text, with prerequisites YYY. The official card gives 4.
  src: card technologies/bsp_ers; ticket T-0092; rules R62.md §62

## Spatial Conduit Cylinders

- [A] The card is exhausted after the system is activated and before movement, and the active system must already contain one of the owner's units.
  src: card technologies/bsp_scc; tirules F_jol_nar.md#Spatial Conduit Cylinder (Technology)
- [A] The owner's PDS II in systems made adjacent may use Space Cannon against the active system.
  src: card technologies/bsp_scc; tirules F_jol_nar.md#Spatial Conduit Cylinder (Technology)
- [A] Other players may use the Deep Space Cannon ability of units in the same system as an owner's unit during Space Cannon Offense.
  src: card technologies/bsp_scc; tirules F_jol_nar.md#Spatial Conduit Cylinder (Technology)
- [C] The PAX reading is that a system with your units is adjacent to every system with your structures for that tactical action, and the card may be used after any player's activation.
  src: card technologies/bsp_scc; ticket T-0114

## Lazax Gate Folding

- [A] Other players may use Deep Space Cannon in systems with alpha or beta wormholes during the Winnu player's turn when Mecatol Rex is active, may retreat to such a system, and the Creuss player may use Dimensional Splicer in the Mecatol Rex system during that action.
  src: card technologies/bsp_lgf; tirules F_winnu.md#Lazax Gate Folding (Technology)
- [C] The first clause treats Mecatol Rex as adjacent to each system with your structures for this tactical action.
  src: card technologies/bsp_lgf; ticket T-0114
- [C] The ACTION does not require controlling Mecatol Rex; the PAX card overrides the official ruling. Landing while the Custodians token is there still needs its removal for 6 influence.
  src: card technologies/bsp_lgf; tirules F_winnu.md#Lazax Gate Folding (Technology); ticket T-0114
- [C] The ACTION places and commits 2 infantry, or 3 unless the player holds the Custodians token. A token still on Mecatol Rex and one held by another player both give 3.
  src: card technologies/bsp_lgf; ticket T-0114; user 2026-12-06

## Hegemonic Trade Policy

- [A] Swapping a planet's resource value affects the PRODUCTION value of a Space Dock on that planet.
  src: card technologies/bsp_htp; tirules F_winnu.md#Hegemonic Trade Policy (Technology)
- [C] The PAX card has no exhaust, so the swap works whenever your units use PRODUCTION, and it lasts the tactical action (or the turn outside one).
  src: card technologies/bsp_htp; ticket T-0114

## Valkyrie Particle Weave

- [A] The additional hit is added to the Roll Dice step just before, is produced before hits may be canceled, is still produced when the N'orr produces zero hits, and is mandatory when the opponent produced a hit.
  src: card technologies/bsp_vpw; tirules F_norr.md#Valkyrie Particle Weave (Technology)
- [U] Clause 1 repeats the G'hom Sek'kus commander text, so it keeps that commander's official rules: the gravity-rift roll when a ground force leaves a rift, destinations on planets in the active system, and no exhaust of the technology. It is not a copy error.
  src: card technologies/bsp_vpw; card leaders/sardakkcommander; user 2026-12-08

## Magmus Reactor

- [B] The commodity is gained after the placement and cannot pay for the placed units. Why the same: the official Magmus trade good is gained after production and cannot pay for it.
  src: card technologies/bsp_mr; tirules F_muaat.md#Magmus Reactor (replaced by Ω) (Technology)
- [C] The commodity clause is offered once per action, with a marker for the tactical action (or turn), because one production places several orders.
  src: card technologies/bsp_mr; ticket T-0114
- [C] The supernova counts as a unit using PRODUCTION for Sarween Tools and production limits, but it is not a space dock.
  src: card technologies/bsp_mr; ticket T-0114

## Dimensional Splicer

- [A] Any wormhole triggers it, including the one from Hil Colish.
  src: card technologies/bsp_ds; tirules F_creuss.md#Dimensional Splicer (Technology)
- [A] The Shields Holding action card may cancel the hits.
  src: card technologies/bsp_ds; tirules F_creuss.md#Dimensional Splicer (Technology)
- [A] The chosen ship may cancel its hit with SUSTAIN DAMAGE, and then Direct Hit may be used against it. A different ship with SUSTAIN DAMAGE cannot.
  src: card technologies/bsp_ds; tirules F_creuss.md#Dimensional Splicer (Technology)
- [B] The Creuss player chooses which ship gets each hit. Why the same: the official card also has the Creuss player choose the ship.
  src: card technologies/bsp_ds; tirules F_creuss.md#Dimensional Splicer (Technology); ticket T-0114
- [C] The number of hits is half the number of wormholes in the system, rounded up. This overrides the official one-hit ruling.
  src: card technologies/bsp_ds; ticket T-0114
- [A] Each hit is assigned to a named ship.
  src: card technologies/bsp_ds; tirules F_creuss.md#Dimensional Splicer (Technology); ticket T-0114

## Aerie Hololattice

- [A] A player with Light/Wave Deflector cannot move ships through systems that contain the Argent player's structures.
  src: card technologies/bsp_ah; tirules F_argent.md#Aerie Hololattice (Technology)
- [A] The planet with PRODUCTION 1 counts as being on itself for producing ground forces.
  src: card technologies/bsp_ah; tirules F_argent.md#Aerie Hololattice (Technology)
- [C] "Unless you allow it" is an allow or deny offer to the named player in that tactical action, following the PAX Sai Seravus pattern.
  src: card technologies/bsp_ah; ticket T-0114
- [C] The move-out clause is a permit that carries the source system; that system must contain both a structure and a command token of the owner.
  src: card technologies/bsp_ah; ticket T-0114
- [B] The PRODUCTION 1 is usable while the planet is exhausted and counts for Sarween Tools, but it is not a space dock. Why the same: a space dock's PRODUCTION value does not depend on the planet being ready, and the card grants PRODUCTION 1 "as if it were a unit".
  src: card technologies/bsp_ah; tirules C_units.md#Space Dock; ticket T-0114

## Breakthroughs (general)

- [A] A breakthrough is a faction card with one or more abilities and a synergy. The Nekro has no synergy.
  src: tirules R_breakthroughs.md#Notes
- [A] If a breakthrough has a passive ability and an exhaust ability, the passive ability stays in effect while the card is exhausted.
  src: tirules R_breakthroughs.md#Notes
- [A] A breakthrough is not a technology. It cannot meet a technology prerequisite or an objective's technology requirement.
  src: tirules R_breakthroughs.md#Notes

## The Sowing

- [C] At the end of the status phase, place 1 trade good from the supply on the card for each secret objective you scored that another player also scored, then you may place up to three of your own trade goods on it. A secret is shared when the same card is in another player's scored list.
  src: card breakthroughs/bsp_firmamentbt; ticket T-0116
- [C] The card has no "when you gain this card" clause.
  src: card breakthroughs/bsp_firmamentbt; ticket T-0116
- [A] When the card flips to The Obsidian, the trade goods on it transfer to The Reaping.
  src: card breakthroughs/bsp_firmamentbt; tirules F_firmament.md#The Reaping (Breakthrough); ticket T-0116

## The Reaping

- [C] After you win a combat against a puppeted player, place 1 trade good on the card for each control token of that player on a plot card. At the start of the status phase, gain all trade goods on it, then gain an equal number from the supply. These are two separate gains.
  src: card breakthroughs/bsp_obsidianbt; ticket T-0116

## Archon's Gift

- [C] The swap uses the larger of the two values automatically for spending and for agenda votes.
  src: card breakthroughs/bsp_xxchabt; ticket T-0116
- [C] While your units coexist on a planet another player controls, you may resolve the secondary ability of that player's strategy card without spending a command token. It stays optional.
  src: card breakthroughs/bsp_xxchabt; ticket T-0116
- [C] Only the command token is waived. Every other cost and condition of the secondary ability still applies.
  src: card breakthroughs/bsp_xxchabt; ticket T-0116

## Open questions

None.

## Implementation gaps

Not rulings: clauses whose text is clear but that have no engine route yet (fix tickets to follow).

- X-89 Bacterial Weapon: a ground force destroyed *as it arrives* by a "units are destroyed in this system" effect (Sundered / Ahk Creuxx, `units.destroyed_in`) is not offered the point. That destruction is state-based and lives in `unit_ops.destroy_intruders`, called from the central `place_units`/`transfer_units` and from `sweep_intruders` after every step (T-0240 review, finding 5): a pause there would have to be honoured by every production, deploy and move path, and a repeated sweep could queue the same loss twice. Every other site routes. Follow-up ticket needed.
- Lazax Gate Folding: the ACTION opens its component invasion through
  `invasion.start_component_invasion(..., space_cannon_defense=False)` (`src/core/hooks/factions/winnu.py`),
  so the Space Cannon Defense step is skipped although the card has no "players cannot use SPACE
  CANNON" clause. Follow-up ticket (T-0202 review).

