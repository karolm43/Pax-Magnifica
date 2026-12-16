# PAX 1.1 Units

Our own rulings for the PAX 1.1 unit set (`docs/rules_pax/README.md`, user decision 2026-12-07; texts from the
Black Spectrum Beta 0.1 update, user decision 2026-12-16). They apply only in a PAX game
(`decks.content_set == "pax-1.1"`). Authority inside a PAX game: PAX card text in `assets/` first, then this file,
then `docs/rules_tirules/`, then `docs/rules/R<NN>.md` (`R67.md` = PAX, §67.5 holds the user decisions).

Classes: **[A]** an official ruling carried over (the PAX entry keeps the official text, or changes only numbers or adds a clause that does not touch the point); **[B]** an analogy to an official ruling for a component that works the same way; **[C?]** a proposed ruling for a new interaction, **not in force** until reviewed, which becomes `[C]` (orchestrator) or `[U]` (user). Every point cites a resolvable `src`.

Scope: the PAX space dock and ship upgrades (T-0113) and the PAX mechs (T-0116). The four PAX infantry upgrades change capture and are ruled with it (`rules R67.md §67.10`). The relic units Tyrant's Lament and Plenary Orbital are ruled in `docs/rules_pax/C_relics.md` and only pointed to here.

## Units (general)

- [A] A mech is a ground force, so effects that name ground forces apply to it and effects that name infantry do not.
  src: tirules R_mechs.md#Notes
- [A] A mech unit card is not a technology.
  src: tirules R_mechs.md#Rules Reference
- [A] A unit upgrade is a technology, and its attributes and abilities replace the printed ones of the unit it upgrades.
  src: tirules R_unit_upgrades.md#Rules Reference
- [A] A faction-specific unit counts as its base unit type for all purposes.
  src: tirules R_units.md#Notes
- [A] A structure is a unit. PDS and space docks are structures, and structures go on planets except the Saar Floating Factory, which sits in space.
  src: tirules R_structures.md#Rules Reference
- [A] Units are limited to those in the game, except fighters and infantry. When a player has none of a type in reinforcements, they may remove one of their units from a system without their command token and place it instead.
  src: tirules R_component_limitations.md#Rules Reference
- [A] If a player's flagship is destroyed, it returns to their reinforcements and may be produced again.
  src: tirules C_units.md#Flagship
- [U] The home treatment of a PAX dock applies only during its owner's turn and only through the player-aware home check. The global home sets keep the true home, so board edges, audio, objectives and faction hooks do not change.
  src: rules R67.md §67.7; user 2026-12-05
- [U] Sarween Tools counts a treated dock. An "outside your home system" objective still uses the true home, because the treatment is the player's choice.
  src: rules R67.md §67.7; user 2026-12-05
- [U] Integrated Economy returns the spent command token through the treated home: a PAX space dock treated as home counts for both clauses of the card (this reverses the 2026-12-05 answer for Integrated Economy only).
  src: rules R67.md §67.7; user 2026-12-08
- [C] The treated part is the dock and its planet, except Floating Factory II, which treats the dock and the owner's planets in its system. Another planet of the same system is not home.
  src: rules R67.md §67.7; ticket T-0113

## Space Dock II

- [A] A space dock has no capacity value. Its fighter allowance keeps fighters out of capacity, but it cannot hold ground forces in the space area. The PAX card prints 4 fighters instead of 3.
  src: card units/bsp_spacedock2; tirules C_units.md#Space Dock
- [A] A space dock's PRODUCTION value is not reduced by its planet being exhausted.
  src: card units/bsp_spacedock2; tirules C_units.md#Space Dock
- [A] A space dock is both a structure and a unit.
  src: card units/bsp_spacedock2; tirules R_space_dock.md#Notes
- [A] Each planet can have only one space dock.
  src: card units/bsp_spacedock2; tirules R_space_dock.md#Rules Reference
- [A] A space dock is destroyed if its planet contains another player's unit and none of its owner's ground forces.
  src: card units/bsp_spacedock2; tirules R_space_dock.md#Rules Reference
- [B] Each dock applies its own "up to 4 fighters", so two Space Dock II in one system cover 8 fighters, the same per-dock pattern as the official Space Dock ruling.
  src: card units/bsp_spacedock2; tirules C_units.md#Space Dock

## Floating Factory II

- [A] All official rulings apply unchanged.
  src: card units/bsp_saar_spacedock2; tirules F_saar.md#Floating Factory (Unit)

## Dimensional Tear II

- [A] A system containing a Dimensional Tear is an anomaly, so it qualifies for objectives such as Make History.
  src: card units/bsp_cabal_spacedock2; tirules F_vuilraith.md#Dimensional Tear (Unit)
- [A] Multiple Dimensional Tears in one system have no additional effect.
  src: card units/bsp_cabal_spacedock2; tirules F_vuilraith.md#Dimensional Tear (Unit)
- [A] In a system that is also a nebula, the rift's +1 applies after the nebula sets each ship's move value to 1.
  src: card units/bsp_cabal_spacedock2; tirules F_vuilraith.md#Dimensional Tear (Unit)
- [A] If the plastic figure is destroyed, the dimensional tear token is removed with it.
  src: card units/bsp_cabal_spacedock2; tirules F_vuilraith.md#Dimensional Tear (Unit)
- [A] As a gravity rift, the system gives +1 move to a ship that moves out of or through it and forces a removal roll for each such ship.
  src: card units/bsp_cabal_spacedock2; tirules R_gravity_rift.md#Rules Reference
- [C] "Your ships" means only the owner's ships; other players' ships roll for this gravity rift.
  src: card units/bsp_cabal_spacedock2; tirules F_vuilraith.md#Dimensional Tear (Unit)

## 4X41C "Helios" V2

- [A] The planet's resource value is increased by 2, not 3, and the bonuses of Helios I and Helios II do not stack.
  src: card units/bsp_bastion_spacedock2; tirules F_bastion.md#4X41C “Helios” (Unit)
- [A] PRODUCTION is calculated from the modified resource value, after the +2.
  src: card units/bsp_bastion_spacedock2; tirules F_bastion.md#4X41C “Helios” (Unit)

## Super Dreadnought II

- [A] A faction-specific unit counts as its base unit type, so the Super Dreadnought II is a dreadnought.
  src: card units/bsp_l1z1x_dreadnought2; tirules R_units.md#Notes
- [C] The after-invasion ability triggers at the end of that invasion, and it counts only planets gained in that invasion. A planet counts when it was captured and its previous owner is not the attacker.
  src: card units/bsp_l1z1x_dreadnought2; ticket T-0113
- [C] It needs at least one gained planet, a number gained at least equal to the owner's dreadnoughts in the system, one exhausted technology and a spendable strategy token.
  src: card units/bsp_l1z1x_dreadnought2; ticket T-0113
- [C] Any exhausted technology can be readied. The card does not restrict the type.
  src: card units/bsp_l1z1x_dreadnought2; ticket T-0113
- [C] The after-invasion ability resolves once per invasion, even when several Super Dreadnought II are in the system; the condition already counts all your dreadnoughts in the system.
  src: card units/bsp_l1z1x_dreadnought2; ticket T-0113

## Advanced Carrier II

- [C] "Moves through" means intermediate systems only. The start and destination systems do not count, and at least 2 different intermediate systems with the owner's command tokens give +1.
  src: card units/bsp_sol_carrier2; ticket T-0113; rules R67.md §67.9
- [C] The bonus is +1 however many qualifying systems the carrier crosses.
  src: card units/bsp_sol_carrier2; ticket T-0113
- [A] A ship cannot move through a system that contains another player's fighters during the Movement step, unless an effect allows it.
  src: card units/bsp_sol_carrier2; tirules C_units.md#Fighter
- [A] Capacity is the maximum number of fighters and ground forces a ship can transport, and the Advanced Carrier II is still a carrier.
  src: card units/bsp_sol_carrier2; tirules R_capacity.md#Rules Reference

## Prototype War Sun II

- [A] The Muaat player may produce a war sun without owning Prototype War Sun II.
  src: card units/bsp_muaat_warsun2; tirules C_units.md#War Sun
- [A] When a war sun removes Planetary Shield from every unit on a planet, Magen Defense Grid cannot be used in ground combat there. Magen Defense Grid Ω and ΩΩ are unaffected.
  src: card units/bsp_muaat_warsun2; tirules C_units.md#War Sun
- [A] A supernova is an anomaly that affects movement. A ship cannot move into or through it, but the system may be activated and a ship inside may move out.
  src: card units/bsp_muaat_warsun2; tirules R_supernova.md#Rules Reference
- [A] A ship that finds itself in a supernova by an uncommon effect may remain there without harm.
  src: card units/bsp_muaat_warsun2; tirules R_supernova.md#Notes
- [C] The chosen system must contain the owner's flagship, must not be the Mecatol Rex system and must not already be a supernova.
  src: card units/bsp_muaat_warsun2; ticket T-0113
- [U] The effect lasts the whole action, tactical, strategic or component: in practice to the end of the turn. A combat inside a component action does not end it.
  src: card units/bsp_muaat_warsun2; ticket T-0113; ticket T-0205; user 2026-12-08
- [C] Any hit assigned to the war sun opens the offer, with or without SUSTAIN DAMAGE: an undamaged war sun may use SUSTAIN DAMAGE and keep the hit cancelled, and a hit assigned without it destroys the war sun.
  src: card units/bsp_muaat_warsun2; ticket T-0205
- [C] A war sun destroyed by an effect that did not assign a hit to it was not a hit assignment and does not open the offer.
  src: card units/bsp_muaat_warsun2; ticket T-0205
- [C] The system stays a supernova for the rest of the action even if the flagship leaves it.
  src: card units/bsp_muaat_warsun2; ticket T-0113
- [B] Units already in that system are unharmed: a supernova only stops movement into or through it.
  src: card units/bsp_muaat_warsun2; tirules R_supernova.md#Notes

## Ember Colossus

- [A] Each Ember Colossus in or adjacent to the system places one infantry.
  src: card units/bsp_muaat_mech; tirules F_muaat.md#Ember Colossus (Mech)
- [A] The Nucleus also counts as a use of an ability, so adjacent mechs still place infantry.
  src: card units/bsp_muaat_mech; tirules F_muaat.md#Avernus — The Nucleus (Legendary Planet)
- [C] The flagship's ability is The Inferno ACTION, and it counts as a use for this card.
  src: card units/bsp_muaat_mech; ticket T-0116; rules R67.md §67.12
- [C] Each separate use of STAR FORGE or the flagship ability places 1 infantry, so two uses place two.
  src: card units/bsp_muaat_mech; tirules F_muaat.md#Ember Colossus (Mech)

## Letani Behemoth

Official ruling dropped: the Arborec player may no longer produce Letani Behemoth with their space docks, because the PAX text forbids production by Space Docks.

- [A] A mech is a ground force.
  src: card units/bsp_arborec_mech; tirules R_mechs.md#Notes
- [C] The FORBID applies to every producer that counts as a space dock. The Letani's own PRODUCTION 2 and other producers can still produce it.
  src: card units/bsp_arborec_mech; ticket T-0116
- [C] It is treated as both a structure and a ground force, but it is not a structure for scoring objectives.
  src: card units/bsp_arborec_mech; ticket T-0116
- [C] As a ground-force structure it cannot be captured.
  src: card units/bsp_arborec_mech; ticket T-0116; tirules R_capture.md#Rules Reference
- [C] When it is on a planet it cannot be transported, so tactical pickup, the route preview and retreat leave it behind.
  src: card units/bsp_arborec_mech; ticket T-0116; tirules R_transport.md#Rules Reference
- [C] Its PRODUCTION 2 follows the ordinary PRODUCTION rules.
  src: card units/bsp_arborec_mech; tirules R_production.md#Rules Reference

## Moll Terminus

- [A] A committed mech cannot use SUSTAIN DAMAGE to cancel Space Cannon hits while a Moll Terminus is on the planet.
  src: card units/bsp_mentak_mech; tirules F_mentak.md#Moll Terminus (Mech)
- [C] The denial reaches other players' ground forces on every planet of the system, and a Moll in the space area denies them too.
  src: card units/bsp_mentak_mech; ticket T-0116; rules R67.md §67.12
- [C] The trade-goods clause needs at least one structure destroyed on that planet during this invasion, and each qualifying planet gives one gain of 2.
  src: card units/bsp_mentak_mech; ticket T-0116
- [U] A Letani Behemoth destroyed in ground combat counts as a destroyed structure (user decision 2026-12-07).
  src: card units/bsp_mentak_mech; ticket T-0116; user 2026-12-07
- [A] Each gain of trade goods is separate, so the Mentak player may use Pillage for each one.
  src: card units/bsp_mentak_mech; tirules F_mentak.md#Pillage
- [U] Under PAX, Direct Hit names ground forces, so a mech that uses SUSTAIN DAMAGE can be destroyed by it.
  src: card units/bsp_mentak_mech; user 2026-12-12

## Moyin's Ashes

Official rulings changed: the total cost of three influence and the rule that the removed unit must be an infantry no longer hold for every use, because the PAX text adds a mech-for-mech option.

- [A] A Deploy ability places only a unit from reinforcements. With all four Moyin's Ashes on the board no more may be deployed, and one destroyed during combat may be deployed later in the same invasion.
  src: card units/bsp_yin_mech; tirules F_yin.md#Moyin’s Ashes (Mech)
- [A] The influence cost may be paid by exhausting one planet.
  src: card units/bsp_yin_mech; tirules F_yin.md#Moyin’s Ashes (Mech)
- [C] The discount applies once per use when the Yin has a Moyin's Ashes on the combat planet.
  src: card units/bsp_yin_mech; ticket T-0116
- [C] The mech-for-mech option replaces one opposing mech with one mech, so Indoctrination is possible against an opponent who has only mechs.
  src: card units/bsp_yin_mech; ticket T-0116; rules R67.md §67.12
- [U] The reduction is 1 influence in total, however many Moyin's Ashes are on the planet.
  src: card units/bsp_yin_mech; ticket T-0116; user 2026-12-07
- [C] The 1-influence reduction applies to the whole INDOCTRINATION spend, including the additional influence of the DEPLOY replacement.
  src: card units/bsp_yin_mech; ticket T-0116

## Reclaimer

PAX 1.0 text changed (PAX 1.1, 2026-12-16, P16): the infantry option needs a legendary planet; Mecatol Rex is
not named any more and counts only while it is legendary.

- [A] All official rulings apply unchanged.
  src: card units/bsp_winnu_mech; tirules F_winnu.md#Reclaimer (Mech)
- [C] The infantry alternative is one choice per Reclaimer, so several Reclaimers each choose.
  src: card units/bsp_winnu_mech; ticket T-0116; tirules F_winnu.md#Reclaimer (Mech)
- [C] The official structure-placement rulings do not apply to the infantry option.
  src: card units/bsp_winnu_mech; tirules F_winnu.md#Reclaimer (Mech)
- [U] The infantry alternative is available only on a legendary planet; a planet made legendary (Nano-Forge, an
  agenda) is legendary, and Mecatol Rex counts only while it is legendary.
  src: card units/bsp_winnu_mech; rules R67.md §67.12; ticket T-0647; ticket T-0654; user 2026-12-16

## Valkyrie Exoskeleton

- [A] The hit is added to the hits of the Roll Dice step just resolved.
  src: card units/bsp_sardakk_mech; tirules F_norr.md#Valkyrie Exoskeleton (Mech)
- [A] Using SUSTAIN DAMAGE during ground combat mandatorily produces a hit.
  src: card units/bsp_sardakk_mech; tirules F_norr.md#Valkyrie Exoskeleton (Mech)
- [U] Under PAX, Direct Hit names ground forces, so a mech that uses SUSTAIN DAMAGE can be destroyed by it.
  src: card units/bsp_sardakk_mech; user 2026-12-12
- [C] The capacity exemption opens when a space combat ends in the system and closes with the invasion step or the production step. It needs the owner's ships in the system.
  src: card units/bsp_sardakk_mech; ticket T-0116
- [C] A Valkyrie destroyed during ground combat produces its hit only while a hit assignment is running. One destroyed by an effect outside the assignment produces no hit.
  src: card units/bsp_sardakk_mech; ticket T-0116
- [C] The +1 applies to one infantry per system. Several Valkyries do not add a second infantry.
  src: card units/bsp_sardakk_mech; ticket T-0116

## Viper EX-23

Ruled with the faction in `docs/rules_pax/F_firmament.md`. The points below are the unit-level ones that file does not carry.

- [A] A Deploy ability is optional and places only a unit from reinforcements.
  src: card units/bsp_firmament_mech; tirules R_deploy.md#Rules Reference
- [C] After the faction flips, the card is Viper Hollow and that card has no DEPLOY.
  src: card units/bsp_firmament_mech; card units/bsp_obsidian_mech

## Viper Hollow

Ruled with the faction in `docs/rules_pax/F_firmament.md`. The points below are the unit-level ones that file does not carry.

- [A] A mech is a ground force.
  src: card units/bsp_obsidian_mech; tirules R_mechs.md#Notes
- [C] A mech that was not coexisting at the flip does nothing.
  src: card units/bsp_obsidian_mech

## Tyrant's Lament

Ruled in `docs/rules_pax/C_relics.md` under its own name. Its immunity, the plot immunity and the purge rule are not repeated here.

## Plenary Orbital

Ruled in `docs/rules_pax/C_relics.md` under its own name. Its immunity, the plot immunity and the purge rule are not repeated here.

## Open questions

None.

## Implementation gaps

None.
