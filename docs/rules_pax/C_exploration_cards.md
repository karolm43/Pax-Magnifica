# PAX 1.0 Exploration Cards

Our own rulings for the PAX 1.0 exploration deck: 8 cards of 3 names, all Black Spectrum (`assets/config/pax.json`
`cards.explores`): Abandoned Warehouses (4 copies, `aw1`-`aw4`), Demilitarized Zone (`dmz`) and Freelancers (3
copies, `frln1`-`frln3`). They apply only in a PAX game (`decks.content_set == "pax-1.0"`); an official game
never reads them. Authority inside a PAX game: the PAX card text in `assets/` first, then this file, then
`docs/rules_tirules/`, then `docs/rules/R<NN>.md` (`R46.md` holds our exploration rules, `R67.md` = PAX).

Classes: **[A]** an official ruling carried over (the PAX card keeps the official text, or changes only
numbers or adds a clause that does not touch the point); **[B]** an analogy to an official ruling for a
component that works the same way; **[C?]** a proposed ruling for an interaction nobody ruled on, **not in
force** until reviewed, so it is not coded; **[C]** a reading that the card text or a recorded decision in a
ticket settles; **[U]** a user decision. Every point cites a resolvable `src`.

No PAX exploration card repeats its official text: Abandoned Warehouses and Demilitarized Zone are rewritten,
and Freelancers keeps the official clause and adds a discount (T-0120). Each PAX entry keeps its official id and
replaces that card in place, so the official handler of that id never runs in a PAX game.

## Exploration cards (general)

- [C] A replaced exploration card resolves with its PAX text only, and the official handler of the same card never runs.
  src: rules R67.md §67.8; ticket T-0120
- [A] An exploration card that is not a relic fragment or an attachment goes to its discard pile after it resolves, even when it changes nothing.
  src: tirules R_exploration.md#Rules Reference; rules R67.md §67.8

## Abandoned Warehouses

- [A] A player cannot hold more commodities than their commodity value, so the gain from the industrial planets stops at that value.
  src: card explores/bsp_abandoned_warehouses1; tirules C_exploration_cards.md#Abandoned Warehouses
- [C] The trade good and the optional conversion come first, and the industrial planets are counted after it, so a converted commodity leaves room for the later gains.
  src: card explores/bsp_abandoned_warehouses1; ticket T-0120
- [C] "Each industrial planet you control" counts every controlled planet with the industrial trait, from the planet itself or from an attachment.
  src: card explores/bsp_abandoned_warehouses1; ticket T-0120

## Demilitarized Zone

- [A] The Xxcha player may use Peace Accords to gain control of a planet with Demilitarized Zone attached.
  src: card explores/bsp_demilitarized_zone; tirules C_exploration_cards.md#Demilitarized Zone
- [A] Ground forces cannot be committed to a planet with Demilitarized Zone attached.
  src: card explores/bsp_demilitarized_zone; tirules C_exploration_cards.md#Demilitarized Zone
- [C] The units of every player leave the planet, not only the explorer's, and each unit keeps its owner on its new planet.
  src: card explores/bsp_demilitarized_zone; ticket T-0120
- [C] A unit that goes to another planet goes to one the explorer controls, never to a planet that already has a Demilitarized Zone and never to a space station.
  src: card explores/bsp_demilitarized_zone; ticket T-0120
- [C] Ground forces may go to the space area of this system instead of another planet, and they may always do so, so they are never stranded.
  src: card explores/bsp_demilitarized_zone
- [C] A structure cannot sit in space, so one with no other planet the explorer controls returns to its owner's reinforcements.
  src: card explores/bsp_demilitarized_zone; ticket T-0120

## Freelancers

- [A] A player who is to gain several planets in a system chooses the order and explores each one as they gain it, so a unit cannot be placed on a planet they do not control yet.
  src: card explores/bsp_freelancers1; tirules C_exploration_cards.md#Freelancers
- [A] With no unit of that type left in reinforcements, the player may take one from a system that holds no command token of theirs and place it undamaged.
  src: card explores/bsp_freelancers1; tirules C_exploration_cards.md#Freelancers
- [C] The unit is produced in the explored planet's system, even when that system is not the active one.
  src: card explores/bsp_freelancers1
- [C] The discount of 1 applies to the one unit the card produces, and its cost never drops below 0.
  src: card explores/bsp_freelancers1; ticket T-0120
- [C] Influence may be spent as resources for that unit.
  src: card explores/bsp_freelancers1

## Open questions

None.

## Implementation gaps

Not rulings: where the engine disagrees with a point above (fix tickets to follow).

- The Demilitarized Zone attach clause "units cannot be committed to, produced on, or placed on this planet" is enforced for commits only (`src/core/invasion.py:314-315`): production offers a Demilitarized Zone planet as a zone for ground forces (`src/core/production.py:586-600`), and no other placement path checks the planet.
- Demilitarized Zone with no other planet controlled: the engine refuses the space area and removes the ground forces (`src/core/exploration.py:986-987`, `:1015-1018`), while the rules place them in space.
