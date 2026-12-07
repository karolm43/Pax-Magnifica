# PAX 1.0 The Firmament / The Obsidian

Our own rulings for the PAX 1.0 versions of The Firmament and its late form, The Obsidian. They apply only in a PAX game (`decks.content_set == "pax-1.0"`); an official game never reads them.

Authority inside a PAX game: PAX card text in `assets/` first, then this file, then `docs/rules_tirules/`, then `docs/rules/R<NN>.md` (`R62.md` §62.30 and `R67.md` §67.12, §67.13 cover this module).

PAX uses the Black Spectrum versions of the five plot cards, the two mechs, the two breakthroughs and the Obsidian promissory note. They replace the official cards in place (`rules R62.md §62.30`, ticket T-0115). The faction abilities, the leaders, the two technologies and both flagships keep their official text; their sections carry the official rulings.

`docs/rules_tirules/F_firmament.md` holds both halves of the faction. Its `##` headings start with `o` (The Firmament) or `x` (The Obsidian); the `src` lines below keep that prefix so the heading resolves.

Classes: **[A]** an official ruling carried over; **[B]** an analogy to an official ruling for a component that works the same way; **[C?]** a proposed ruling for a new interaction, **not in force** until reviewed (it becomes `[C]` or `[U]`); **[C]** a reviewed reading of the card text; **[U]** a user decision. Every point cites a resolvable `src`.

## Plot cards (general)

- [U] A plot counts as a faction ability for every effect that names faction abilities, because the plot cards are printed on the faction sheet.
  src: card genericcards/bsp_assail; card units/plenaryorbital; ticket T-0186; user 2026-12-07
- [A] Plot cards are hidden information once the game starts; players may look at them before the game begins.
  src: card genericcards/bsp_siphon; tirules F_firmament.md#o Plots Within Plots
- [A] A plot card may hold the control tokens of several players, never two tokens of one player, and never a token of the plot's owner.
  src: card leaders/firmamenthero; tirules F_firmament.md#o Plots Within Plots
- [A] If a player is eliminated, their control tokens leave every plot card, and a plot left with no tokens returns to the Firmament player's hand.
  src: tirules F_firmament.md#o Plots Within Plots; rules R62.md §62.30
- [C] The reveal clause of a plot resolves once for each puppeted player on it, because Marionettes makes every token holder a puppeted player.
  src: card genericcards/bsp_extract; card abilities/marionettes; rules R62.md §62.30; ticket T-0115

## Assail

Official rulings: no tirules heading covers this plot card, so nothing is carried; the +1 clause is kept and the new clauses are ruled here.

- [U] The Obsidian cannot name a relic unit: plots count as faction abilities, the Tyrant's Lament refuses them, and as an untyped ship it has no ship type to offer.
  src: card genericcards/bsp_assail; card units/tyrantslament; ticket T-0186; user 2026-12-07; absol-faq Tyrant's Lament
- [C] The puppeted player destroys the ships and picks which copies die; the Obsidian only names the ship type.
  src: card genericcards/bsp_assail; ticket T-0115
- [C] The copied flagship ability reads its "you" as the Obsidian and runs until the end of the Obsidian's turn, so a puppeted flagship without an ability gives nothing.
  src: card genericcards/bsp_assail; ticket T-0115

## Enervate

- [C] The free secondary needs the puppeted player to perform a strategic action, so a Strategize play on that player's card does not make the secondary free by itself. The carried ruling (F_firmament.md:8, the Strategize case) was written for the official card, whose trigger the PAX text replaced.
  src: card genericcards/bsp_enervate; tirules F_firmament.md#o Plots Within Plots; ticket T-0115
- [C] The reveal performs a strategic action with the puppeted player's readied card: the Obsidian resolves the primary, the card is exhausted, and then the other players may resolve the secondary.
  src: card genericcards/bsp_enervate; ticket T-0115
- [C] "Each other player" means every player except the Obsidian, so the puppeted player may resolve the secondary of their own card.
  src: card genericcards/bsp_enervate; ticket T-0115

## Siphon

Official rulings: none for this plot card; the commodities clause is kept and the new clause is ruled here.

- [C] The Obsidian chooses which of the puppeted player's relics to take.
  src: card genericcards/bsp_siphon; ticket T-0115
- [U] Siphon cannot take the Plenary Orbital or the Tyrant's Lament card, because plots count as faction abilities and both relics refuse them.
  src: card genericcards/bsp_siphon; card units/plenaryorbital; card units/tyrantslament; ticket T-0186; user 2026-12-07

## Extract

Official rulings: none for this plot card; the 4-resource clause is kept and the new clause is ruled here.

- [C] "Non-unit upgrade" excludes unit upgrade technologies, so the Obsidian names a technology with a colour.
  src: card genericcards/bsp_extract; ticket T-0115
- [C] The puppeted player returns the technology to their deck before the Obsidian gains it; a technology the Obsidian already owns or has purged is named and simply not gained.
  src: card genericcards/bsp_extract; ticket T-0115
- [C] The technology returns to the puppeted player's own technology deck, so that player may research it again later.
  src: card genericcards/bsp_extract; ticket T-0115

## Seethe

Official rulings: none for this plot card; the PAX card replaces destruction with capture, so the new clauses are ruled here.

- [B] Structures are not captured and stay on the planet. Why the same: the capture rules exclude structures from every capture.
  src: card genericcards/bsp_seethe; tirules R_capture.md#Rules Reference
- [U] The reveal captures every unit on the planet, including other players' units that coexist there, but never the Obsidian's own units.
  src: card genericcards/bsp_seethe; rules R62.md §62.30; user 2026-12-07
- [U] A relic unit on the planet is not captured, because plots count as faction abilities.
  src: card genericcards/bsp_seethe; card units/tyrantslament; ticket T-0186; user 2026-12-07
- [C] The combat clause works once in each combat where the Obsidian is the defender, and it may capture a unit destroyed in any round of that combat.
  src: card genericcards/bsp_seethe; ticket T-0115
- [C] The status-phase return is optional; the Obsidian may keep every captured unit.
  src: card genericcards/bsp_seethe; ticket T-0115
- [U] A returned ship is placed in the space area of the chosen system. A returned ground force goes to a planet the Obsidian controls in that system, or to the space area of that system when the Obsidian chooses.
  src: card genericcards/bsp_seethe; ticket T-0115; user 2026-12-07

## o Plots Within Plots

- [A] The Firmament may score a secret objective another player has already scored when it meets the requirements, and that score does not count against its secret objective limit or the number it may score in a round.
  src: card abilities/plotsplots; tirules F_firmament.md#o Plots Within Plots
- [A] The Firmament gains no victory point for that score; it places a facedown plot card with that player's control token instead.
  src: card abilities/plotsplots; tirules F_firmament.md#o Plots Within Plots
- [A] If Classified Document Leaks elects such a secret, the Firmament gains no victory point and cannot score it again.
  src: card abilities/plotsplots; tirules F_firmament.md#o Plots Within Plots; tirules C_agendas.md#Classified Document Leaks
- [U] The Firmament needs a plot card in its hand to score another player's secret objective this way. With no plot card it cannot score the secret.
  src: card abilities/plotsplots; rules R62.md §62.30; user 2026-12-07
- [C] A secret scored this way counts as a secret objective the Firmament has scored, since the ability scores it, even though it gives no victory point and stays outside the limit.
  src: card abilities/plotsplots; tirules F_firmament.md#o Plots Within Plots

## o Puppets of the Blade

- [A] Units on Cronos go to Cronos Hollow and units on Tallin go to Tallin Hollow; units in the space area stay in the space area.
  src: card abilities/puppetsoftheblade; tirules F_firmament.md#o Puppets of the Blade
- [A] The Obsidian gains Sharsiss Hollow whether or not Sharsiss was purged as the Firmament.
  src: card abilities/puppetsoftheblade; tirules F_firmament.md#o Puppets of the Blade
- [A] Purging the Firmament's home planet cards does not let it score Become a Martyr.
  src: card abilities/puppetsoftheblade; tirules F_firmament.md#o Puppets of the Blade

## x Nocturne

- [A] All official rulings apply unchanged.
  src: card abilities/nocturne; tirules F_firmament.md#x Nocturne

## x The Blade’s Orchestra

- [A] All official rulings apply unchanged.
  src: card abilities/bladesorchestra; tirules F_firmament.md#x The Blade’s Orchestra

## x Marionettes

- [A] All official rulings apply unchanged.
  src: card abilities/marionettes; tirules F_firmament.md#x Marionettes
- [C] Only a revealed plot has puppeted players, because each plot works from the moment it is revealed.
  src: card abilities/marionettes; rules R62.md §62.30; ticket T-0115

## o Black Ops (Promissory Note)

- [A] The Firmament may choose not to place a plot; the rest of the card still resolves, including its purge.
  src: card promissory_notes/blackops; tirules F_firmament.md#o Black Ops (Promissory Note)
- [B] The receiver chooses the pools for the 2 command tokens and gains fewer when the reinforcements are short. Why the same: a command token comes from the reinforcements and the player picks the pool.
  src: card promissory_notes/blackops; tirules R_command_tokens.md#Rules Reference

## x Malevolency (Promissory Note)

- [A] The card stays in the receiving player's hand and is mandatory in the status phase, which is an exception to other promissory notes.
  src: card promissory_notes/bsp_malevolency; tirules F_firmament.md#x Malevolency (Promissory Note)
- [C] The PAX text drops "your" from the timing, so the holder may give the card at the end of any player's tactical action.
  src: card promissory_notes/bsp_malevolency; rules R67.md §67.13
- [C] The revelation is public, and a holder with an empty fleet pool reveals the card and removes nothing.
  src: card promissory_notes/bsp_malevolency; rules R67.md §67.13

## o Neural Parasite (Technology)

- [A] All official rulings apply unchanged.
  src: card technologies/parasite-firm; tirules F_firmament.md#o Neural Parasite (Technology)

## x Neural Parasite (Technology)

- [A] This technology cannot be researched, but a game effect that says "gain" can give it.
  src: card technologies/parasite-obs; tirules F_firmament.md#x Neural Parasite (Technology)

## o Planesplitter (Technology)

- [A] If The Fracture is already in play when the Firmament gains this card, the gain has no further effect.
  src: card technologies/planesplitter-firm; tirules F_firmament.md#o Planesplitter (Technology)
- [C] The card flips to the Obsidian version when the Obsidian faction comes into play.
  src: card technologies/planesplitter-firm; rules R62.md §62.30

## x Planesplitter (Technology)

- [A] The ingress token moves when the Obsidian performs the primary of its strategy card, before the other players decide about the secondary.
  src: card technologies/planesplitter-obs; tirules F_firmament.md#x Planesplitter (Technology)
- [A] The token cannot enter a system that already holds an ingress token.
  src: card technologies/planesplitter-obs; tirules F_firmament.md#x Planesplitter (Technology)
- [A] The token cannot enter a system in The Fracture.
  src: card technologies/planesplitter-obs; tirules F_firmament.md#x Planesplitter (Technology)
- [A] It resolves before the Coup d'Etat action card can be played and resolved.
  src: card technologies/planesplitter-obs; tirules F_firmament.md#x Planesplitter (Technology)
- [A] This technology cannot be researched, but a game effect that says "gain" can give it.
  src: card technologies/planesplitter-obs; tirules F_firmament.md#x Planesplitter (Technology)
- [B] "Your units" includes ground forces and structures, so a system with only the Obsidian's planets qualifies. Why the same: the rules name three unit types, ships, ground forces and structures.
  src: card technologies/planesplitter-obs; tirules R_units.md#Rules Reference

## o Heaven’s Eye (Flagship)

- [A] All official rulings apply unchanged.
  src: card units/firmament_flagship; tirules F_firmament.md#o Heaven’s Eye (Flagship)
- [B] The repair removes the damage, so the flagship may use SUSTAIN DAMAGE again in a later combat round. Why the same: a damaged unit cannot use SUSTAIN DAMAGE until it is repaired, and the repair allows a later use.
  src: card units/firmament_flagship; tirules R_sustain_damage.md#Rules Reference

## x Heaven’s Hollow (Flagship)

- [A] All official rulings apply unchanged.
  src: card units/obsidian_flagship; tirules F_firmament.md#x Heaven’s Hollow (Flagship)

## o Myru Vos (Agent)

- [A] Space cannon cannot be used against any of the moving ships, and only ships that are not transporting units may move through systems that contain other players' ships.
  src: card leaders/firmamentagent; tirules F_firmament.md#o Myru Vos (Agent)
- [C] The protection covers only the ships that move, so a ship of the mover that was already in the active system can still be shot at.
  src: card leaders/firmamentagent; tirules F_firmament.md#o Myru Vos (Agent)

## x Vos Hollow (Agent)

- [A] All official rulings apply unchanged.
  src: card leaders/obsidianagent; tirules F_firmament.md#x Vos Hollow (Agent)

## o Captain Aroz (Commander)

- [A] It helps only with secret objectives that require controlling planets, so Mechanize the Military and Occupy the Fringe gain nothing.
  src: card leaders/firmamentcommander; tirules F_firmament.md#o Captain Aroz (Commander)
- [A] It can score Stake Your Claim with ships in a single-planet system where another player controls the planet.
  src: card leaders/firmamentcommander; tirules F_firmament.md#o Captain Aroz (Commander)
- [A] Only the Firmament may treat the planet as controlled, and only for secret objectives; the real controller keeps it for every objective.
  src: card leaders/firmamentcommander; tirules F_firmament.md#o Captain Aroz (Commander)

## x Aroz Hollow (Commander)

- [A] All official rulings apply unchanged.
  src: card leaders/obsidiancommander; tirules F_firmament.md#x Aroz Hollow (Commander)

## o Sharsiss — The Blade Beckons (Hero)

- [A] All official rulings apply unchanged.
  src: card leaders/firmamenthero; tirules F_firmament.md#o Sharsiss — The Blade Beckons (Hero)
- [A] The Firmament cannot put its own token on a plot card, and one plot never holds two tokens of the same player.
  src: card leaders/firmamenthero; tirules F_firmament.md#o Plots Within Plots

## x Sharsiss Hollow — The Blade Revealed (Hero)

- [A] All official rulings apply unchanged.
  src: card leaders/obsidianhero; tirules F_firmament.md#x Sharsiss Hollow — The Blade Revealed (Hero)

## o Viper EX–23 (Mech)

- [A] The Firmament may use the ability while it is the active player, to commit the mech and start coexisting.
  src: card units/bsp_firmament_mech; tirules F_firmament.md#o Viper EX–23 (Mech)
- [C] The DEPLOY places the mech from reinforcements at the end of the status phase, once per mech, and it coexists at once.
  src: card units/bsp_firmament_mech; rules R67.md §67.12
- [C] A planet in any player's home system counts as home for the DEPLOY, an eliminated player's home included, so only planets outside every home system are legal.
  src: card units/bsp_firmament_mech; rules R67.md §67.12
- [C] The controller must have no scored secret objective at the moment of placement, and a later score does not remove the mech.
  src: card units/bsp_firmament_mech; rules R67.md §67.12

## x Viper Hollow (Mech)

- [A] All official rulings apply unchanged.
  src: card units/bsp_obsidian_mech; tirules F_firmament.md#x Viper Hollow (Mech)
- [C] "And ready it" adds no second step, because gaining control readies the planet except through an invasion.
  src: card units/bsp_obsidian_mech; rules R67.md §67.12

## o The Sowing (Breakthrough)

Official rulings dropped: the heading is empty, so there is nothing to carry; the PAX card is a new effect, ruled below.

- [C] The trade good from the supply is placed at the end of the status phase and the clause is mandatory, while placing your own trade goods on the card stays optional.
  src: card breakthroughs/bsp_firmamentbt; rules R67.md §67.12
- [C] A secret objective counts once, even when two other players have scored the same card.
  src: card breakthroughs/bsp_firmamentbt; rules R67.md §67.12
- [C] A foreign secret scored through Plots Within Plots counts for this card, because the Firmament has scored it.
  src: card breakthroughs/bsp_firmamentbt; card abilities/plotsplots; rules R62.md §62.30

## x The Reaping (Breakthrough)

- [A] Any trade goods that were on The Sowing transfer to The Reaping when the card flips.
  src: card breakthroughs/bsp_obsidianbt; tirules F_firmament.md#x The Reaping (Breakthrough)
- [A] The trade goods from The Reaping are gained as two separate gains, so the Mentak player may use Pillage for each.
  src: card breakthroughs/bsp_obsidianbt; tirules F_firmament.md#x The Reaping (Breakthrough)
- [C] The win counts every control token of that player on a plot card, revealed or facedown.
  src: card breakthroughs/bsp_obsidianbt; rules R62.md §62.30

## Open questions

None.

## Implementation gaps

Not rulings: clauses and readings where the engine does not match the points above (fix tickets to follow).

- Assail: "treat your flagship as if it had the text ability of 1 of the puppeted players' flagship" has no route; the reveal and the +1 are coded (`src/core/hooks/firmament_pax.py:354-359` is the declared partial, `src/core/hooks/firmament_pax.py:336-352` the reveal).
- Enervate: the reveal resolves one borrowed strategic action, not one per puppeted player (`src/core/hooks/firmament_pax.py:425-430` returns after the first puppet; the partial is declared at `src/core/hooks/firmament_pax.py:436-441`).
- Extract: `extract_pax_options` skips a technology without a colour, so a unit upgrade, which carries `UNITUPGRADE` in `types` (`src/core/technology.py:46`), is still offered (`src/core/hooks/firmament_pax.py:538-544`).
- Seethe: the status-phase return is forced whenever a legal pair exists, so the Obsidian cannot keep its captured units (`src/core/hooks/firmament_pax.py:899-903` opens a mandatory offer, `src/core/hooks/firmament_pax.py:852-862` requires one pair).
- The Sowing: a secret scored through Plots Within Plots is kept in `objectives.plot_scored` (`src/core/objectives.py:533-546`), so `_shared_secrets` counts only `scored_secrets` and misses it (`src/core/hooks/factions/firmament.py:1446-1452`).
- Malevolency: the status clause is skipped when the holder has no fleet pool token, so the mandatory reveal never happens (`src/core/hooks/factions/firmament.py:1340-1343`), and the removal publishes no note for the reveal (`src/core/hooks/factions/firmament.py:1349-1353`).
- Myru Vos: the immunity hook answers true for every shot in that tactical action (`src/core/hooks/factions/firmament.py:845-848`), so space cannon is barred against every ship of the mover in the system, including ships that did not move (`src/core/space_cannon.py:726-729`).
- Seethe: the reveal captures the Obsidian's own units on the planet too, because the loop takes every owner's units and `capture.from_board` accepts the capturer as the owner (`src/core/hooks/firmament_pax.py:663-678`, `src/core/capture.py:137-139`).
- Seethe: a returned ground force can only go to a planet, because the ground zone list drops the space area and `space_zone_fits` refuses a ground force there (`src/core/hooks/firmament_pax.py:804-809` and `:928`, `src/core/capture.py:361`).
