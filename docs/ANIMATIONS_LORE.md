# Faction animations and the lore

Facts for T-0043, step 4: what each of the 87 `/dev/fx` animations draws, what the faction's own text
says, and whether the picture belongs to that faction. Written for the orchestrator, who decides the
verdicts; nothing here changes code, recipes or timings.

**Counts.** 122 yes, 12 weak, 1 no. Every one of the 135 ids appears in exactly one table row (checked by
a script over the tables, see the last section). Details of method and sources at the bottom.

## The `no` entries, worst first

1. `hero:argenthero` — a DNA double helix. A pun on "Helix Protocol"; the Shikrai are birds.
2. `moment:sundered` — predator claws. Claws are the N'orr's body; the Crimson are armoured energy
   beings with no claws in any text.
3. `moment:sever` — a straight sword cutting the wormhole. A pun on the word; the Crimson emblem is a
   banner, and the giant blade is the Firmament/Obsidian's.
4. `signature:units:empyrean_mech` — an eye. The Empyrean are explicitly faceless, and the eye is the
   Obsidian's emblem.

## The `weak` entries, worst first

1. `hero:bastionhero` — the phoenix behind Apollo's sun. Real-world myth; the Bastion emblem is a star.
2. `moment:icon` — the standard is right, the gold phoenix on it is not (the lore's standard is white
   iron).
3. `moment:galvanize` — lightning bolts: an electricity pun on the word.
4. `signature:technologies:nanomachines` — a nano-grid: a pun on the card name.
5. `moment:miniaturize` — a 3D-printer scan: a pun on the card name.
6. `signature:technologies:subatomic` — fragments folding into a ship: a pun on "Splicer".
7. `moment:seethe` — a boiling planet for a card that destroys infantry; the targets are invisible.
8. `moment:mirrorswap` — a glass mirror plane; the card is a positions swap.
9. `hero:jolnarhero` — a printed circuit and a chip: any sci-fi faction.
10. `hero:letnevhero` — a red targeting reticle: generic lock-on (the ship shadows are good).
11. `hero:mentakhero` — boarding hooks: genre pirates, not the card's salvage.
12. `hero:xxchahero-te` — a plain force dome; the Xxcha carapace is the natural version.
13. `signature:abilities:peace_accords` — an olive branch: Earth's peace emblem.
14. `hero:saarhero` — an abstract blast ring with no Saar material in it.
15. `hero:empyreanhero` — an eye for a faceless watcher (the mist and frontier token are good).
16. `hero:ralnelhero` — a padlock labelled for the pass rule: a pun on the pass token.
17. `signature:technologies:parasite-obs` — a syringe needle: medical icon, not cosmic horror.
18. `signature:technologies:mi` — a shadow claw: generic thief.
19. `signature:breakthroughs:deepwroughtbt` — a lab beam and a chip: no ocean, no enclave.

---

## The Arborec

A vegetative and fungal hive from Nestphar; its cities are the floating Flaah forests and its
language is the Symphony, carried by quadrillions of spores (`assets/data/factions/base.json:3`). The
bodies that matter are the Letani, kraken-shaped mushrooms crossed with carnivorous flowers, and
Dirzuga — fungal puppets grown on dead bodies (same entry). Motifs: spore clouds, vines and roots,
mushroom bodies, green; no metal, no fire, no faces.

| id | card — what it does | what the SVG draws | fits? | reason (source) | idea from the lore |
|---|---|---|---|---|---|
| `hero:arborechero` | Letani Miasmiala — produce any number of units in any systems with your ground forces (`assets/data/leaders/pok.json:890`). | Eight curved arms from the centre, each ending in a leaf ellipse; fourteen drifting dots; the system hex glows. No units are shown. | yes | Spores and vines are the Arborec's body, not decoration: the Flaah spore cloud and the Letani (`factions/base.json:3`). | Keep; let the arms read as Letani tendrils and sprout infantry chevrons where the production lands. |
| `signature:abilities:mitosis` | Mitosis — status phase, place 1 infantry on any planet you control (`assets/data/abilities/base.json:3`). | Eight spore dots rising, a bold vine curl, one infantry chevron popping at its tip. | yes | Growth from spores is how the Arborec reproduce (`factions/base.json:3`); the single chevron is the one infantry the card places. | Keep; make the chevron grow out of a splitting pod so it reads as division. |
| `units:arborec_infantry` | Letani Warrior I/II: the Arborec faction infantry upgrade (`arborec_infantry`, `arborec_infantry2`). | plain sprite. Shot: a burst of green thorns tipped amber. Entrance: roots spread through the soil under it on touchdown. II: every second thorn comes from a sprout that bursts from the ground behind it, pollen drifts up off it, faint green halo on its map badge. | yes | arborec_infantry 'takes root wherever its sap spills'; lw2 'fine pollen ... taking root in the shell craters behind the advance' (`entities/lore/cardLore.ts`). | Done in T-0141: motion only, no hull parts (U1); the II map halo moved onto the badge (T-0159). |

## The Argent Flight

Avian Shikrai sworn to guard the galaxy against the Mahact's return; they live in the Atharal Gas
Torus, three moon-worlds inside a breathable ring around a neutron star, fly in flocks, and build
"gull-winged destroyers" (`assets/data/factions/pok.json:3`, `factionLore.ts:449-508`). Motifs:
wings and feathers, V-formations, the torus ring, spindle towers, orange-gold.

| id | card — what it does | what the SVG draws | fits? | reason (source) | idea from the lore |
|---|---|---|---|---|---|
| `hero:argenthero` | Mirik Aun Sissiri — move any ships into systems that contain your command tokens (`leaders/pok.json:909`). | The ships the card moved spiral in as one murmuration with short soft tails and settle on the command token (T-0133). | yes | A double helix is DNA and a pun on the card name "Helix Protocol"; the Shikrai are birds with no genetic motif (`factions/pok.json:3`). | Done in T-0133. |
| `signature:abilities:raid_formation` | Raid Formation — excess AFB hits damage a ship with SUSTAIN DAMAGE (`abilities/pok.json:3`). | Five destroyer sprites in a V with after-images, the armour plate of the target breaking in two. | yes | The V is how the Shikrai fly and how their destroyers strike (`factionLore.ts:503`); the pass is the barrage. | Done in T-0057. |
| `units:argent_destroyer` | Strike Wing Alpha I/II: the Argent faction destroyer upgrade (`argent_destroyer`, `argent_destroyer2`). | plain sprite. Steady gold drive that never flickers. Shot: twin gold autocannon tracers, raking hits; anti-fighter barrage as twin flak darts with gold starbursts. Entrance: a gold formation chevron streaks in and folds onto it. II: every second shot from a wingman chevron diving in beside it, a gold chevron breathing under the hull, faint gold halo on the map. | yes | argent_destroyer 'Gull-winged and flown by zealots who never break formation'; swa2 'dove in tight formation through the flak bursts, their twin autocannons raking' (`entities/lore/cardLore.ts`). | Done in T-0142: motion only, no hull parts (U1). |

## Last Bastion

Renegade Sol and Xxcha soldiers who refused to abandon the Lysantis Cluster, held Ordinian against
the Nekro, and raised a new banner over the ruin; two Seraphs, Helios and Hyperion, now guard them
(`assets/data/factions/te_factions.json:3`). Motifs: the white iron standard (`cardLore.ts:439`),
amber solar light, ragged metal guardians, the wreck of the FSS Orlando, Fortress Revelation. The
faction emblem is a pair of crossed sun crescents, not a bird (`assets/factions/bastion.png`).

| id | card — what it does | what the SVG draws | fits? | reason (source) | idea from the lore |
|---|---|---|---|---|---|
| `hero:bastionhero` | Lyra Keen — when a galvanized unit dies, roll a die per rival unit in its system and destroy on a hit (`leaders/te_leaders.json:33`). | Two Seraph guardians of ragged metal rise, their helm eyes light, one lance per destroyed rival piece, each piece breaks into burning shards; map and battle window. | yes | "a pair of massive, hovering guardians of ragged metal" (`factionLore.ts` The Seraphs); "hulls whose atoms were undergoing a rapid and violent disintegration" (`cardLore.ts` crisis). | Done in T-0162. |
| `signature:abilities:liberate` | Liberate — ready the planet, or place 1 infantry on it (`assets/data/abilities/te_abilities.json:3`). | A pole, a pennant, and one infantry chevron falling in beside it. | yes | The Bastion raised "a new banner ... over the blackened landscape of Ordinian" (`te_factions.json:3`); the standard is the faction's image (`cardLore.ts:439`). | Keep; make the pennant the white iron standard. |
| `units:bastion_spacedock` | 4X41C "Helios" V1/V2: the Bastion faction space dock upgrade (`bastion_spacedock`, `bastion_spacedock2`). | plain sprite; not in the battle window (no combat value). Production: plasma gantry rails light up under the dock with a bead cycling along them, the new units drop onto the rails with a blue flash. II: doubled rails and two shield pylons flaring; faint plasma-blue halo on the map. | yes | bastion_spacedock 'keeps its plasma gantries cycling'; helios2 'redundant plasma conduits' and 'a fresh cruiser frame dropped onto the assembly rails' (`entities/lore/cardLore.ts`). | Done in T-0143: motion only, no hull parts (U1). |
| `battle:galvanize` | Galvanize - galvanized units roll 1 additional die (`abilities/te_abilities.json:11`). | A white iron pole with a gold finial and a gold-edged swallowtail pennant at the unit's rear, about one slot tall, behind ground forces and ships alike; the pennant bears the Last Bastion emblem. It sways slowly and flares as the unit's side opens fire; reduced motion keeps it still and drops the flare. | yes | "the Bastion commander raised the white iron standard" (`cardLore.ts` galvanize); emblem iron and gold (`assets/factions/bastion.png`). | Done in T-0147; enlarged, given the Bastion emblem and shown in space combat in T-0155. |
| `battle:proxima` | Proxima Targeting VI - BOMBARDMENT 8 (x3) at the opponent, an identical roll at your own forces; galvanized units cancel hits (`technologies/te_techs.json:3`). | Dashed gold targeting lines from orbit, two crossed crescents closing on each ground force, white-gold lances; on the own roll, gold-rimmed iron wards over galvanized units take the cancelled hits. | yes | Harrow family (user), crescents of the emblem (`assets/factions/bastion.png`), the card text. | Done in T-0147. |

## The Vuil'raith Cabal

Demons that came through the rift where Acheron died: fleshy, no two alike, with flesh-ships and
crackling portals, led by a Cabal of rivals (`assets/data/factions/pok.json:39`). Motifs: the vortex,
tendrils and maws, red-violet flesh, gates, capture and devour.

| id | card — what it does | what the SVG draws | fits? | reason (source) | idea from the lore |
|---|---|---|---|---|---|
| `hero:cabalhero` | It Feeds on Carrion — each rival rolls for ships near a dimensional tear; you capture the failures (`leaders/pok.json:928`). | A black hole with six curved arms, an accretion ellipse, a halo, and six tendrils with prey dots reaching into neighbouring hexes. | yes | The Cabal came through the Acheron vortex as "ravenous demon-beasts" with flesh-ships (`factions/pok.json:39`); the drawing is that vortex taking ships. | Keep; the tendrils could be fleshy rather than geometric. |
| `signature:abilities:devour` | Devour — capture destroyed non-structure units (`abilities/pok.json:29`). | A dark maw (a body circle with five curved teeth) and a ship chevron pulled into it. | yes | Devouring is the faction's body and its main ability (`pok.json:39`). | Keep; leave a red wake behind the swallowed ship. |
| `units:cabal_spacedock` | Dimensional Tear I/II: the Cabal faction space dock upgrade (`cabal_spacedock`, `cabal_spacedock2`). | plain sprite, the Dimensional Tear token stays; not in the battle window. Production: a jagged violet wound opens above the dock, its rim swirling and pulling debris in; the new units crawl out of it. II: a wider wound bleeding violet haze; faint violet halo on the map. | yes | cabal_spacedock 'A jagged violet wound ... fresh flesh-and-steel hulls crawl out of the tear'; dt2 'Violet haze bled from the widening wound' (`entities/lore/cardLore.ts`). | Done in T-0143: motion only, no hull parts (U1). |
| `signature:technologies:vtx` | Vortex - capture 1 unit of a rival's unit type from their reinforcements, choosing a unit next to your space dock (`technologies`, pok). | A red maw with the white eye ring, swirl arms, three jagged shear lines, a ghost of the chosen unit reeled in, the maw implodes. | yes | "a localized gravity shear snapped outward from Acheron's rift ... reeling the helpless vessel straight into the Cabal's maw" (`cardLore.ts` vtx); eye ring from `assets/factions/cabal.png`. | Done in T-0147. |
| `moment:fracture:cabalbt` | Al'raith Ix Ianovar - The Fracture enters play without a roll (`breakthroughs/te_breakthroughs.json:70`). | Transponder static bands round the Cabal eye ring, then a violet tear splitting the screen top to bottom through the eye; title "The Fracture", "enters play without a roll". | yes | "Long before the violet tear split the sky above Acheron ... a low, grinding static ... call it Al'Raith Ix Ianovar" (`cardLore.ts` cabalbt). | Done in T-0147. |

## The Crimson Rebellion

Creuss Legionnaires freed from Mahact control, red-shifted energy beings whose "photons ... tear
themselves apart" outside their armour; they live in the parallel realm Ahk Creuxx and have no ruler
(`assets/data/factions/te_factions.json:242`, `leaders/te_leaders.json:100`). Motifs: crimson glow,
rune-carved armour, breaches (real tokens), banners (their emblem, `assets/factions/crimson.png`),
copies and replicas (`cardLore.ts:19`). No claws, no blades.

| id | card — what it does | what the SVG draws | fits? | reason (source) | idea from the lore |
|---|---|---|---|---|---|
| `hero:crimsonhero` | Homesick Phantom — store produced ships on the card, place them at the start of a space combat (`leaders/te_leaders.json:135`). | Nine kite-shaped glass shards with a ship silhouette in every third; five phantom ships; a rejoin ring. | yes | The Crimson are a broken copy of the Creuss who arrived from another reality (`te_factions.json:242`, `cardLore.ts:19`); the card hides a fleet off-board. | Keep; tint the shards crimson and lead with the flagship. |
| `hero:redcreusshero` | "A Tall Stranger" — identical text (`leaders/pok.json:100`). | Same drawing as the Homesick Phantom. | yes | Same ability text, so one drawing for two printings is correct. | Keep it shared. |
| `signature:technologies:subatomic` | Subatomic Splicer — when a ship is destroyed, produce the same type at your home dock (`technologies/te_techs.json:55`). | Three ship fragments converge and a ship outline appears. | weak | Reassembly from shards is a pun on "Splicer" and a stock teleport/repair image; the Crimson's own image is a ship stepping out of a breach (`factions/te_factions.json:242`). | A ship re-forming in the breach light over the home dock. |
| `units:crimson_destroyer` | Exile I/II: the Crimson faction destroyer upgrade (`crimson_destroyer`, `crimson_destroyer2`). | plain sprite. Baffled drive: short, dim iron-red. Shot: a thin crimson slash out of a breach that tears open at the hull; the hit is a cut. Entrance: a crimson breach opens where it settles and seals. II: every second slash leaves a breach that opens near the target, and the hull fades to a shadow now and then (cloak); a dark halo on the map. | yes | crimson_destroyer 'drops out of a crimson breach, rakes the convoy's escorts, and vanishes'; exile2 'baffled exhaust ports ... slip past orbital sensor buoys' (`entities/lore/cardLore.ts`). | Done in T-0142: motion only, no hull parts (U1). |

## The Deepwrought Scholarate

Hylar and Kieros ocean scholars who broke from the Universities; they settle enclaves in the pelagic
depths of other worlds and share research in exchange for coexistence (`assets/data/factions/te_factions.json:70`).
Their weapon is the Waveform Arbitrator; the Kieros sing. Motifs: water, ripples and bubbles,
waveforms, teal, domes under the sea.

| id | card — what it does | what the SVG draws | fits? | reason (source) | idea from the lore |
|---|---|---|---|---|---|
| `hero:deepwroughthero` | Ta Zern — purge a technology everywhere; everyone who owned it researches another (`leaders/te_leaders.json:84`). | Two sets of interference rings, three standing sine waves, three ghost technology cards, a collapse ring, shard triangles and bubbles. | yes | Waves are the Scholarate's whole technology (the Waveform Arbitrator) and their element is the ocean (`te_factions.json:70`); the card makes a technology cease to exist. | Keep; let the three cards sink as the rings collapse. |
| `signature:breakthroughs:deepwroughtbt` | Visionaria Select — others pay to research; you gain what they research (`breakthroughs/te_breakthroughs.json:336`). | A vertical light column, three ellipse rings, a small chip rising. | weak | A research beam and a chip is a stock laboratory icon; no ocean, enclave or song in it (`te_factions.json:70`). | A research dome surfacing, the technology chip rising in its airlock. |

## The Empyrean

Faceless beings who have crossed the void in sublight ships for tens of thousands of years, arriving
to watch every species that leaves its homeworld; they have "no visible sensory organs or orifices"
and communicate by radio (`assets/data/factions/pok.json:76`). Motifs: black leathery wings, the
Dark, void mist, observation. Their emblem is a winged shield with a white void, not an eye
(`assets/factions/empyrean.png`).

| id | card — what it does | what the SVG draws | fits? | reason (source) | idea from the lore |
|---|---|---|---|---|---|
| `hero:empyreanhero` | Conservator Procyon — place a frontier token in every planetless system, then explore the ones with your ships (`leaders/pok.json:963`). | Violet void mist, a sigil disc with nine stars, the frontier token sprite, then an almond eye with a flare and fourteen rays. | weak | The mist, the sigil and the real frontier token are theirs (`factions/pok.json:76`); the eye is a generic observer icon and the lore says they are faceless — while an eye is the Obsidian's emblem (`assets/factions/obsidian.png`). | A leathery wing folding over the token, its edges dissolving as it is read. |
| `signature:units:empyrean_mech` | Watcher — remove the mech to cancel a rival's action card (`units/pok.json:232`). | The real Watcher sprite with a black leathery wing (arm, four finger bones, scalloped membrane) that closes slowly over a face-up action card; the card crumbles into 12 flakes; wing and mech dissolve. On the map and in the battle window (T-0135). | yes | The drawing is only an eye: the Empyrean have no eyes (`factions/pok.json:76`) and the eye belongs to the Obsidian's emblem. | Done in T-0135. [Sources: `units/pok.json:232` card text; `cardLore.ts:676` "dismantle rival contingencies"; `factionLore.ts:695` the great leathery wings, no sensory organs; `factionLore.ts:715` black-winged ships.] |
| `signature:promissory_notes:dark_pact` | Both partners gain a trade good | Two trade goods separate from the note, one per partner, only on the bonus. | yes | `cardLore.ts:192` | The cargo changes hands without a visible crew. |
| `signature:promissory_notes:blood_pact` | Add four votes | Four red standards rise as one behind the note. | yes | `cardLore.ts:186` | The delegation stands without a spoken instruction. |

## The Firmament and The Obsidian

The Firmament is a revolutionary network that became a criminal power; Sharsiss found the black
sword Obsidian on Oranth XI and the faction flips into the Obsidian, who rule through plot cards and
"puppeted" players (`assets/data/factions/te_factions.json:131`, `:198`; `factionLore.ts:368-437`).
The Obsidian lore card is a litany of eyes, knives, black tar and entropy (`factionLore.ts:96-190`).
Motifs: black glass, violet, the blade, marionette strings, eyes, plots.

| id | card — what it does | what the SVG draws | fits? | reason (source) | idea from the lore |
|---|---|---|---|---|---|
| `hero:firmamenthero` | Sharsiss — place a plot card with a rival's control token on it (`leaders/te_leaders.json:274`). | A serpent with a head, yellow eyes and a tongue winding twice round the planet, the black sword pinning a plot card with a control token. | yes | Sharsiss is a Druaa, and the Druaa/Naalu are the "serpentine race" (`factions/base.json:540`); the dagger is the Obsidian he never puts down (`te_factions.json:131`); the card and token are real components. | Done in T-0057. |
| `hero:obsidianhero` | Sharsiss Hollow — ready all of your planets (`leaders/te_leaders.json:317`). | An 18-facet shell of black glass over the hex, edges heating up, the facets flying off, violet fire round the owner's planets. | yes | Black glass and black tar are the Obsidian's material (`factionLore.ts:96-190`); the card readies planets, i.e. they burn awake. | Done in T-0057. |
| `signature:abilities:plotsplots` | Plots Within Plots — a face-down plot card with the scored player's control token (`abilities/te_abilities.json:89`). | A shadow ellipse, a face-down card with a dashed X sliding in, a control token dropping onto it. | yes | Plot cards and control tokens are the faction's real components, and the card must stay face-down (same entry; `genericcards/firmament_plots.json`). | Keep. |
| `signature:technologies:parasite-obs` | Neural Parasite (Obsidian) — start of turn, destroy 1 rival infantry in or next to your infantry (`technologies/te_techs.json:145`). | A straight violet needle, an infantry chevron squashed flat, six dots rising. | weak | A syringe is a medical icon; the Obsidian are cosmic horror — "the knife that draws across the veil of flesh", eyes in the dark (`factionLore.ts:126-145`). | A violet filament growing from your infantry's shadow into the rival's, who collapses. |

## The Ghosts of Creuss

Energy beings from the Shaleri anomaly who wear rune-carved metal to hold their forms together and
who own the wormhole gates (`assets/data/factions/base.json:66`). Motifs: wormhole vortices, runic
lattice, blue-violet light, "bad space".

| id | card — what it does | what the SVG draws | fits? | reason (source) | idea from the lore |
|---|---|---|---|---|---|
| `hero:ghosthero` | Riftwalker Meian — swap any two non-Fracture systems (`leaders/pok.json:943`). | Two five-armed vortices joined by a tether; the two old tiles lift and fly along the arcs; sparks. | yes | Wormhole gates are the Creuss' technology (`factions/base.json:66`) and the card moves real tiles. | Keep; this is the clearest read in the set. |
| `signature:technologies:ds` | Dimensional Splicer — 1 hit at the start of a wormhole space combat (`technologies/pok.json:847`). | A vertical ellipse portal with two rings, a beam and a flash. | yes | A wormhole mouth spitting a hit is how the Creuss fight (`base.json:66`). | Keep; put the faction's rune lattice on the portal rim. |

## The Emirates of Hacan

Desert merchants of the Kenara tri-system, whose cities move on dust-sleds and whose Quieron speaks
for all the trade clans (`assets/data/factions/base.json:134`). Motifs: gold, trade goods, caravans,
starflowers and gerr root, the Quieron.

| id | card — what it does | what the SVG draws | fits? | reason (source) | idea from the lore |
|---|---|---|---|---|---|
| `hero:hacanhero` | Harrugh Gefhara — reduce every unit's cost to 0 in one PRODUCTION (`leaders/pok.json:982`). | Six trade routes with caravan dots, twelve coins, and a large coin with a hexagon mark. | yes | Trade goods are the Hacan currency and the Quieron heads the trade clans (`factions/base.json:134`). | Keep; put the Quieron's face on the big coin. |
| `signature:technologies:pm` | Production Biomes — 4 trade goods, 2 of them to another player (`technologies/pok.json:797`). | Three golden stalks growing, five coins fountaining up. | yes | The card is Hacan agriculture and trade; the Hacan grow starflowers and gerr root under Kenara (`base.json:134`). | Keep; draw the stalks as the starflowers named in the lore. |

## The Universities of Jol-Nar

The aquatic Hylar whose laboratories supply most of the galaxy's technology (`assets/data/factions/base.json:203`).
Motifs: water and tanks, blue, virtual code, laboratories, the Hylar body.

| id | card — what it does | what the SVG draws | fits? | reason (source) | idea from the lore |
|---|---|---|---|---|---|
| `hero:jolnarhero` | Rin — replace each non-unit-upgrade technology with one of the same colour (`leaders/pok.json:1001`). | Eight circuit traces with nodes around a chip and a chip core. | weak | A printed circuit is a generic computer icon; nothing in it is the aquatic Hylar or the Universities (`factions/base.json:203`). | A laboratory tank with technology cards swapping through the water. |
| `signature:units:jolnar_flagship` | J.N.S. Hylarim — each natural 9 or 10 produces 2 extra hits (`units/pok.json:319`). | The Jol-Nar flagship sprite (owner colour, fleet angle) fades in, one die sits on its hull with its edge burning, the charge runs along the hull into the bow dish, and from the dish's focus on the hull one shaft leaves and splits into three parallel tines - the hit and its two extra hits (T-0136). | yes | The card's three hits are drawn as three tines and the flagship itself is on screen; the die burning on the hull is the natural 9/10, so the picture is Jol-Nar's own (`cardLore.ts` jolnar_flagship: "route auxiliary reactor draw straight into the experimental arrays"). | Done in T-0136: the dish's three-pronged lance and the die result burning on the hull. |

## The Council Keleres

The Galactic Council's own force of bureaucrats, soldiers and spies, commanded by three Tribunii from
Mecatol (`assets/data/factions/keleres.json:3`). Motifs: the gold tri-lobed Council seal
(`assets/factions/keleres.png`), votes and pillars, action cards, influence, gavels and quills.

| id | card — what it does | what the SVG draws | fits? | reason (source) | idea from the lore |
|---|---|---|---|---|---|
| `hero:keleresherokuuasi` | Kuuasi Aun Jalatai — place the flagship and up to 2 cruisers or destroyers (`leaders/pok.json:1017`). | The Tribunii seal (three rings, three-pointed star) and three chevrons in a wing with streak trails and two shockwaves. | yes | Exactly the three ships the card places; the seal is the Council's emblem (`assets/factions/keleres.png`). | Keep. |
| `hero:keleresheroharka` | Harka Leeds — reveal action cards until 3 component actions, draw those (`leaders/pok.json:1050`). | Twelve cards in a ring, three turning gold and lying in a fan, the Council emblem on two crossed quills. | yes | Three cards out of twelve is literally the card; the quills read as Council paperwork (`keleres.json:3`). | Done in T-0057. |
| `hero:keleresheroodlynn` | Odlynn Myrr — up to 6 extra votes, predict the outcome, gain trade goods and tokens (`leaders/pok.json:1035`). | Eighteen voting pillars in a ring, six of them taller; a hexagonal gavel; twelve trade and command tokens flying out. | yes | A senate of pillars is the Galactic Council (`keleres.json:3`); six tall pillars are the six votes and the tokens are the card's reward. | Keep; use the Council seal instead of a hammer. |
| `signature:units:keleres_flagship` | Artemiris — other players spend 2 influence to activate its system (`units/keleres.json:3`). | Three rings with a star, and two influence chips flying away. | yes | The toll is literally two influence, and the seal is the Council's. | Keep. |
| `signature:breakthroughs:keleresbt` | Gain Custodia Vigilia | Sensor towers rise over Mecatol and the blast doors close beneath them. | yes | `cardLore.ts:429` | Armoured doors close under a skyline of instruments. |

## The L1Z1X Mindnet

Cybernetic heirs of the Lazax from the planet Null, their bodies "almost entirely overtaken by
invasive cybernetic implants", with vacant red eyes (`assets/data/factions/base.json:274`). Motifs:
red, circuits, hex grids, glitches, red eyes, assimilation of machines.

| id | card — what it does | what the SVG draws | fits? | reason (source) | idea from the lore |
|---|---|---|---|---|---|
| `hero:l1z1xhero` | The Helmsman — move the flagship and any dreadnoughts into a system with no rival ships (`leaders/pok.json:1068`). | Honeycomb cells, a large red eye with a turning iris, the real flagship and dreadnoughts tearing into place, glitch bars. | yes | Hex materialisation is the Mindnet's machine space, and the red eye is their own "vacant red eyes" (`factions/base.json:274`). | Done in T-0057. |
| `signature:abilities:assimilate` | Assimilate — replace each PDS and dock on a gained planet with yours (`abilities/base.json:79`). | Six circuit paths crawling in, three glitch bars, a hex flipping, a scan ring. | yes | The Mindnet takes machines over and rebuilds them (`base.json:274`); the hex flip is the tile changing hands. | Keep. |
| `units:l1z1x_dreadnought` | Super Dreadnought I/II: the L1Z1X faction dreadnought upgrade (`sdn2`). | plain sprite. Red plasma drive (II hotter, longer). Battle window: slightly larger hull (II more). Entrance: a red optical-array sweep runs bow to stern as it arrives, then the drive ignites (II: two sweeps and a bow flare). Shot: red plasma-battery bolts (II triple with ion wake and shock ring); II fires every second bolt from a red optical eye that opens in space beside it (Mindnet relay). II: red bow glow and a faint red field in battle, a faint static red halo on the map. | yes | sdn2 flavour text: 'black iron and red optical arrays ... plasma batteries' (`entities/lore/cardLore.ts`). | Done in T-0138: motion only and a battle-only size step, no hull parts (U1). |

## The Barony of Letnev

Pale people of the lightless Arc Prime, ruled by a Baron with an armada that "will blot out their
sun" (`assets/data/factions/base.json:341`). Motifs: darkness, black metal, massed ships, red
instrument light, discipline.

| id | card — what it does | what the SVG draws | fits? | reason (source) | idea from the lore |
|---|---|---|---|---|---|
| `hero:letnevhero` | Darktalon Treilla — no limit on non-fighter ships for a round (`leaders/pok.json:1090`). | Board-wide ship shadows. Two ranks of black, red-rimmed shadows of the real fleet (2 per non-fighter ship, at most 8) come out of the dark in the free space of each Letnev system (T-0133). | yes | The shadows are the Baron's own image — an armada blotting out a sun (`factions/base.json:341`) — but the reticle is a stock lock-on and says nothing about an unlimited fleet. | Done in T-0133. |
| `signature:abilities:munitions` | Munitions Reserves — spend 2 trade goods to re-roll dice in a combat round (`abilities/base.json:102`). | Two trade-good coins drop in and press flat, each becomes a shell that slides heavily into a breech block, the block takes one short recoil as a hot seal line draws along its face, and the charge glows at each shell's base; no casings, and the real dice re-roll on the stage (T-0136). | yes | Two trade goods are the card's own cost and the shells are the Letnev's massed metal (`base.json:341`); `cardLore.ts` munitions: "double the plasma charge". | Done in T-0136: the two spent trade goods became two shells loaded into a breech, no casings. |
| `signature:breakthroughs:letnevbt` | Gravleash — one ship's roll bonus | A red orbital plot bends its real hull into a tight turn. | yes | `cardLore.ts:428` — Farran risks the gravity well. | A short slingshot instead of another number on the dice. |

## The Mahact Gene-Sorcerers

Kings and gene-sorcerers from Ixt who can "warp the forms of living beings" and "compel eternal
obedience with a gesture" (`assets/data/factions/pok.json:111`). Motifs: crimson and gold, gene
sigils and helices, chains, crowns, thralls.

| id | card — what it does | what the SVG draws | fits? | reason (source) | idea from the lore |
|---|---|---|---|---|---|
| `hero:mahacthero` | Benediction — force the two fleets into combat | A raised hand draws the displaced player's surviving ships along three command lines. A trailing hull indicates a stack. Six blades close around the destination, cutting off retreat. | yes | `cardLore.ts:22`; `leaders/pok.json:1110` | The single gesture that turns an army against itself is larger than the fleet it commands. |
| `signature:abilities:edict` | Edict — take a command token | Pincers close on the loser's triangle and force it into a gold recess. | yes | `mahact.py:222` | Carry the prison motif from the hero into the fleet pool. |
| `signature:units:mahact_mech` | Starlancer — end the activator's turn | Staff, lightning and a closing horizontal bar over the command token. | yes | `cardLore.ts:664` — stripping command codes. | Lock the order rather than explode the mech. |
| `signature:leaders:mahactcommander` | Activate again, return two tokens | A second command converges with the first; both lift away. | yes | `cardLore.ts:55`; `mahact.py:810` | A second order overtakes the first, not another fleet move. |
| `units:mahact_infantry` | Crimson Legionnaire I/II: the Mahact faction infantry upgrade (`mahact_infantry`, `mahact_infantry2`). | plain sprite. Shot: one sealed dark-red pulse with a muted glow, no burst, no recoil, and a muffled, dull report. As it fires and as it lands, a dark-red veil damps the light around it. II: a bigger, deeper pulse, a wider veil with crimson cracks, and a dark-red rune ring turning under it; a faint crimson halo on its map badge. | yes | mahact_infantry 'burn crimson inside bronze-sealed armor ... in eerie silence until their containment shells crack'; cl2 'marches through artillery fire without breaking stride ... runic armor' (`entities/lore/cardLore.ts`). | Done in T-0141: motion only, no hull parts (U1); the II map halo moved onto the badge (T-0159). |

## The Mentak Coalition

Descendants of a Lazax penal colony who became raiders; "scheme, pillage, and conquer" is their
mandate (`assets/data/factions/base.json:407`). Motifs: orange meet-grass plains, raiding, plunder,
salvage, the pirate fleet they deny having.

| id | card — what it does | what the SVG draws | fits? | reason (source) | idea from the lore |
|---|---|---|---|---|---|
| `hero:mentakhero` | Ipswitch — every rival ship destroyed this combat returns as a Mentak ship (`leaders/pok.json:1125`). | Chains with flat clamps across the combat; a wreck's plates hauled back and welded in Mentak orange into a ship of the taken type, or an empty berth when none is taken yet; map and battle window. | yes | the card text (place a ship of that type), `cardLore.ts` mentakhero ("The ship is ours!"); no hooks (T-0043). | Done in T-0162. |
| `signature:abilities:ambush` | Ambush — up to 2 cruisers or destroyers fire before the first round (`abilities/base.json:110`). | Three asteroids, a cruiser and a destroyer sprite slipping out from behind them, two double volleys. | yes | Raiders from cover firing first is the card and the faction (`base.json:407`); the asteroid is map-native. | Done in T-0057. |
| `units:mentak_cruiser3` | Corsair: the Mentak third cruiser level, from the flipped The Table's Grace (`mentak_cruiser3`). | plain sprite. Hot amber drive on black iron with afterburner kicks. Shot: a dark dart with an amber tip; on a hit, three brass glints, its share of the prize, fly back to it. Every second dart comes from the target's blind spot behind it, where a black-iron shadow with an amber rim opens. Entrance: a black slash with amber edges cuts across where it settles. Brass glints circle it; faint amber halo on the map. | yes | mentak_cruiser3 'cutting through the blockade's blind spot. We didn't come to trade broadsides'; mentakbt 'takes a fair share of the prize'. (`entities/lore/cardLore.ts`). | Done in T-0144: motion only, no hull parts (U1). |

## The Embers of Muaat

Fire-bodied Gashlai from volcanic Muaat, freed from Jol-Nar slavery, wearing golden Ember suits and
building War Suns (`assets/data/factions/base.json:475`). Motifs: fire and ember, gold-bronze, the war
sun, volcanoes.

| id | card — what it does | what the SVG draws | fits? | reason (source) | idea from the lore |
|---|---|---|---|---|---|
| `hero:muaathero` | Adjudicator Ba'al — destroy a system's units and replace its tile with the Muaat supernova (`leaders/pok.json:1146`). | A swelling star with corona flares, an implosion, a flash with diffraction spikes, a gas shell, ejecta, a nebula and a neutron star. | yes | The card literally replaces the tile with Muaat's supernova; the Gashlai are fire (`base.json:475`). | Keep; let the war sun's silhouette cross the flash. |
| `signature:abilities:star_forge` | Star Forge — 2 fighters or 1 destroyer in a system with a war sun (`abilities/base.json:133`). | A hot core swelling, a ring, three ember lines with ship chevrons leaving. | yes | Forging ships out of a war sun is the card and the Gashlai shipyards (`base.json:475`). | Keep. |
| `units:muaat_warsun` | Prototype War Sun I/II: the Muaat faction war sun upgrade (`muaat_warsun`, `muaat_warsun2`). | plain sprite. It comes out of its star forge with a white thermal glare (II: four gantry struts snap away outward and slag falls from it). Battle: a corona flickers unevenly (II: a whiter, faster core inside a tilted containment ring with a white-hot point racing round it). Shot: the main aperture opens and a prominence of orange-red plasma loops high out of the sun onto the target, which boils with bubbles and a steam puff (II: 11 brighter blobs; every second shot is slag raining from a molten ring above the target). Map: the forge gate flickers with glare (II: whiter, its struts breaking away and dripping slag); II faint white-gold halo at rest. | yes | muaat_warsun 'Rough-welded and radiating enough thermal glare to blind standard optics ... boils an ocean dry the moment its main aperture opens'; pws2 'Slag rained from the orbital rings of Muaat as the refined sphere broke clear of the gantry, its containment core burning brighter and faster' (`entities/lore/cardLore.ts`). | Done in T-0145: motion only, no hull parts (U1). |
| `signature:pws2_supernova` | Prototype War Sun II (PAX): a hit assigned to it turns a flagship system into a supernova for the action (`technologies/black_spectrum.json`, `hooks/factions/muaat.py`). | A small white-hot core whose containment ring breaks into four drifting arcs, two tapered heat plumes, ash rolling out; then the system banks into a static ember glow with darkened edges until the action ends (2.8 s, under the units). | yes | The war sun's core is the weapon: the card sacrifices it to make a star; Gashlai fire (`base.json:475`). Distinct from the hero's permanent supernova. | Done in T-0213. |
| `signature:breakthroughs:muaatbt` | Stellar Genesis — place or relocate Avernus | Plasma condenses into a rim-lit world at the actual token centre on placement or relocation. | yes | `cardLore.ts:438` | Show the moment gravity takes hold before the crust cools. |

## The Naalu Collective

Telepathic, serpentine, beautiful; they read minds and hide their home behind manipulated records,
and Q'uesh sees through the crystal Nefishh (`assets/data/factions/base.json:540`). Motifs: violet,
crystal, serpents, mind-waves, the eye that sees minds.

| id | card — what it does | what the SVG draws | fits? | reason (source) | idea from the lore |
|---|---|---|---|---|---|
| `hero:naaluhero` | The Oracle — force each player to give you a promissory note (`leaders/pok.json:1167`). | Four psionic rings and an eye with a slit pupil. | yes | The Naalu are telepaths and Q'uesh sees minds through the Nefishh (`base.json:540`); the mind-eye is their motif. | Keep; the notes could appear as small cards in the iris. |
| `signature:abilities:foresight` | Foresight — slip your ships to an adjacent system and place a strategy token (`abilities/base.json:141`). | Three ghost ships drifting out, two rings, a strategy token dropping. | yes | The card moves the fleet out from under an attack; after-images of the departing ships are the faction's grace (`base.json:540`). | Keep. |
| `signature:abilities:telepathic` | Take first initiative | The lead pilot and two wingmates stamp the strategy card in formation. | yes | `cardLore.ts:517`, `cardLore.ts:577` | One shared thought turns into a physical seal. |
| `units:naalu_fighter` | Hybrid Crystal Fighter I/II: the Naalu faction fighter upgrade (`naalu_fighter`, `naalu_fighter2`). | plain sprite. A silent, faint crystal-green wake. Shot: a thin pale-green crystal sliver with no glow; the hit is a small green facet that cuts in and shrinks. Entrance: as the wing settles, every crystal hull of the rank glows once at the same moment (silent unison). II: every second sliver leaves from beside the target after a hard turn traced by a thin green arc; a low crystal resonance glows slowly in unison across the wing; only a II group flying on its own trails a thin green line with a gold tail on the map, and a faint green halo marks the II badge at rest. | yes | naalu_fighter 'Grown in resonant crystal vats on Druaa ... Naalu interceptors bank in tight, silent unison before an opposing gunner can acquire a lock'; hcf2 'allowing turns that would shear a metal airframe in two' (`entities/lore/cardLore.ts`). | Done in T-0146: motion only, no hull parts (U1); its own glassy shot sound since T-0159. |

## The Naaz-Rokha Alliance

Naaz technological savants and Rokha felid mercenaries who merged into one society; relic-hunting
engineers of entropic-field taps (`assets/data/factions/pok.json:189`). Motifs: relics and runes,
archaeology, entropic machinery, teal.

| id | card — what it does | what the SVG draws | fits? | reason (source) | idea from the lore |
|---|---|---|---|---|---|
| `hero:naazhero` | Hesh and Prit — gain a relic and perform up to 2 strategy secondaries (`leaders/pok.json:1182`). | Three rune rings, embers, two strategy cards sliding out, a crystal relic rising. | yes | The Alliance are relic hunters and the card gains a relic plus strategy cards (`factions/pok.json:189`). | Keep; use a real relic sprite for the crystal. |
| `signature:units:naaz_mech` | Eidolon — flip into space form | Clamps part and foil wings open around the unchanged piece. | yes | `cardLore.ts:681` — kicks off the carrier. | Give the airborne form a different silhouette. |
| `signature:units:naaz_mech_space` | Return from space form | Vanes fold, boots land and the platform sends out two ripples. | yes | `cardLore.ts:681` | The launch in reverse, with the weight back on the boots. |
| `signature:breakthroughs:naazbt` | Assemble Maximum | Four armoured sections lock around a single piece. | yes | `cardLore.ts:419`, `cardLore.ts:616` | Synchronised operators turn four movements into one. |
| `signature:breakthroughs:naazbt:repair` | Repair Maximum | Clamps close across a red breach and a green cross settles. | yes | `naaz.py:701`, T-0917 | Reuse the assembly's interlocking edges to mend the machine. |
| `signature:breakthroughs:naazbt:return` | Return the card when Maximum is gone | The green card slides away from the field. | yes | `naaz.py:718` | The machine is gone, the shared control returns. |
| `volley:naaz_mech` | Eidolon — ground fire | Twin copper rails feed one dart through chevrons. | yes | `cardLore.ts:615` — shared railgun. | A paired weapon with one point of impact. |
| `volley:naaz_mech_space` | Z-Grav Eidolon — space fire | Opposed blue loops turn around the flight line. | yes | `cardLore.ts:681` — blue thrusters. | Carry the blue of the launch into combat. |
| `volley:naaz_voltron` | Eidolon Maximum — both theatres | Four nested diamonds and four blades close into one point. | yes | `cardLore.ts:616` — four frames lock together. | Combine the energy, never multiply the hit. |

## The Nekro Virus

Mordai's recursive machine plague, which consumes biology and copies technology (`assets/data/factions/base.json:607`).
Motifs: red, virus lattices, data streams, tech cores, the Nekro sigil.

| id | card — what it does | what the SVG draws | fits? | reason (source) | idea from the lore |
|---|---|---|---|---|---|
| `hero:nekrohero` | UNIT.DSGN.FLAYESH — destroy a planet's units, gain trade goods and a technology (`leaders/pok.json:1197`). | An eighteen-cell hex lattice, six tendrils, a code ring, an imploding planet, a tech core and the Nekro sigil (triangle and eye). | yes | The Virus is a machine plague that copies technology (`base.json:607`); the sigil is the faction's own mark. | Keep. |
| `signature:abilities:technological_singularity` | Technological Singularity — gain a technology when a rival unit dies (`abilities/base.json:176`). | A ship shrinking to nothing, seven data squares, a glitching chip. | yes | The virus reproduces and steals technology (`base.json:607`). | Keep. |

## The Nomad

A secretive data broker on Sumerian Station, drawn into galactic affairs by messages broadcast from
the future (`assets/data/factions/pok.json:147`). Motifs: time and probability, the flagship, cyan,
the station.

| id | card — what it does | what the SVG draws | fits? | reason (source) | idea from the lore |
|---|---|---|---|---|---|
| `hero:nomadhero` | Ahk-Syl Siven — the flagship may leave systems with your command tokens this round (`leaders/pok.json:1213`). | A sixty-tick chronometer with two hands spinning backwards, six ghost hexes, and an hourglass with sand running up over each token. | yes | The Nomad exists because of messages from the future (`factions/pok.json:147`) and the agent rewinds a combat round (`leaders/pok.json:371`); time running backwards is their story. | Keep; make the hourglass a Nomad instrument rather than a stock one. |
| `signature:leaders:nomadagentthundarian` | The Thundarian — return to the start of the combat round's Roll Dice step (`leaders/pok.json:371`). | Three imploding rings, a circular arrow, three dice flying back up. | yes | The card rewinds the round; dice flying back is literal and readable. | Keep. |
| `signature:units:nomad_flagship` | Memoria — jump | The exit clock opens before the entry, and the flagship draws the two apertures together. | yes | `cardLore.ts:641`; T-0917 | It knows the destination before it moves. |
| `signature:units:nomad_flagship2` | Memoria II — jump | Nested rose dials run against one another and the ship leaves two temporal echoes. | yes | `cardLore.ts:641`; T-0917 | Carry the upgrade's reverse-order volley lenses into the map. |
| `volley:nomad_flagship` | Memoria I — combat and barrage | Two violet clock sights open backwards along the line. | yes | `cardLore.ts:641` — tracks fighters before launch. | The target end knows the future first. |
| `volley:nomad_flagship2` | Memoria II — upgraded fire | Five bigger, nested rose clocks and a wider core. | yes | `units/pok.json:850` and `cardLore.ts:641` — upgraded Memoria. | More temporal echoes, not extra rolls. |

## The Ral Nel Consortium

A corporate oligarchy of fast ships and microprocessors, where everything is a debt (`assets/data/factions/te_factions.json:308`).
Motifs: signals and comms, circuits, courier beacons, green, contracts.

| id | card — what it does | what the SVG draws | fits? | reason (source) | idea from the lore |
|---|---|---|---|---|---|
| `hero:ralnelhero` | Director Nel — choose to no longer be passed; gain 2 tokens and a card (`leaders/te_leaders.json:188`). | Passed, then back in. The passed player's dead flat carrier is eaten by noise, and at the flash it jolts back as a beat and a strong green wave while the empty signal bars fill (T-0133). | yes | Signal intrusion is the Ral Nel's own technology (`te_factions.json:308`), but the padlock stands for the "passed" rule — a pun on the pass token, not an object of theirs. | Done in T-0133. |
| `signature:technologies:nanomachines` | Nanomachines — place a PDS, repair units, or swap action cards (`technologies/te_techs.json:80`). | Three dashed hexes, a PDS triangle rising, five sparks. | weak | A nano-grid is a pun on the card name; the Ral Nel motif is microprocessors and contracts (`te_factions.json:308`). | A PDS assembling out of a lattice of invoice-like tiles. |
| `units:ralnel_destroyer` | Linkship I/II: the Ral Nel faction destroyer upgrade (`ralnel_destroyer`, `ralnel_destroyer2`). | plain sprite. The longest, fastest-flickering signal-green drive. Shot: a train of green data packets; target-lock brackets snap shut on the hit. Entrance: telemetry rings ping out. II: every second shot fires from the batteries behind the line, where a dish ping fires it; a telemetry sweep turns around the hull; faint green halo on the map. | yes | ralnel_destroyer 'feeds live targeting telemetry across the entire consortium squadron'; linkship2 'telemetry dishes ... feeding unified firing solutions ... to the consortium's heavy batteries' (`entities/lore/cardLore.ts`). | Done in T-0142: motion only, no hull parts (U1). |

## The Saar

Scavengers of the Jorun asteroid field, for whom the floating dock is home (`assets/data/factions/base.json:672`).
Motifs: asteroids and rock, scrap, floating docks, orange, the Tear of Lisis.

| id | card — what it does | what the SVG draws | fits? | reason (source) | idea from the lore |
|---|---|---|---|---|---|
| `hero:saarhero` | Gurno Aggero — destroy all rival infantry and fighters in a system next to a dock (`leaders/pok.json:1249`). | The dock's relay fires a lance from the dock's planet, and a band of glassed rock forms along the edge of the system, cooling from white-hot through orange to amber glass. It passes faintly under units and never lies over planets, names or values (T-0133). | yes | The card's own flavour describes a hemisphere "scoured down to ash and bedrock" (`cardLore.ts:49`), but the drawing is an abstract blast with nothing of the Saar in it (`factions/base.json:672`). | Done in T-0133. |
| `signature:breakthroughs:saarbt` | Deorbit Barrage — bombard a planet near an asteroid field (`breakthroughs/te_breakthroughs.json:375`). | Four rock chunks falling with trails, a hot flash, two dust rings. | yes | The Saar live in the Jorun field (`base.json:672`) and the card throws the field at a planet. | Keep. |
| `units:saar_spacedock` | Floating Factory I/II: the Saar faction space dock upgrade (`saar_spacedock`, `saar_spacedock2`). | plain sprite; not in the battle window. Production: arc welds stutter around the hull, sparks fall, the new units appear welded out hot. Map flight: I two mismatched salvaged burners, one sputtering; II five long burners and a wake of asteroid gravel. II: ore smelters glow molten at production; faint molten-orange halo on the map. | yes | saar_spacedock 'Welded from stripped freighter hulls and propelled by salvaged thrusters'; ffac2 'Massive maneuvering thrusters ... ore smelters ... out of the asteroid belt' (`entities/lore/cardLore.ts`). | Done in T-0143: motion only, no hull parts (U1). |

## Sardakk N'orr

Insectile swarms of Quinarra, whose "swarm will cover the stars" (`assets/data/factions/base.json:737`).
Motifs: chitin, claws, swarms, red dust, oval red cities.

| id | card — what it does | what the SVG draws | fits? | reason (source) | idea from the lore |
|---|---|---|---|---|---|
| `hero:sardakkhero` | Sh'val — skip to Commit Ground Forces and return your ships after landing (`leaders/pok.json:1231`). | Fourteen winged bug shapes diving, three claw gashes. | yes | The N'orr are insectile and swarm (`base.json:737`); the bugs are their bodies. | Keep; use the whale-like N'orr carriers as the shapes. |
| `signature:technologies:exo2` | Exotrireme II — after a round, destroy this ship to destroy up to 2 ships (`technologies/pok.json:643`). | Three bold claw arcs, two ships shrinking, a flash. | yes | N'orr claws and a ramming ship; the claw is this faction's body. | Keep. |
| `units:sardakk_dreadnought` | Exotrireme I/II: the Sardakk faction dreadnought upgrade (`sardakk_dreadnought`, `sardakk_dreadnought2`). | plain sprite. Heavy ember drive that heaves slowly (II: the thrusters are locked to full burn, the longest dreadnought flame, white-hot and rigid). Shot: a blunt carapace slug drops out of the ventral bomb-bay and drives in; the hit cracks the hull with ember fracture lines that hold for a beat (II: the ring caves in); never a missile. Entrance: an ember bow shock flattens in front of the bow as it settles (II: whiter, and the drive locks to full burn). II: every second slug is a ram, as the whole hull lunges at the target while two steel mandibles snap shut at the bow; a dashed ember collision vector runs from its bow at the enemy; the largest dreadnought in battle; faint steel halo with an ember edge on the map. | yes | sardakk_dreadnought 'Carapace-thick armor plates and oversized ventral bomb-bays ... a blunt instrument built to crack planetary fortresses'; exo2 'locked the main thrusters to full burn and set a collision vector straight into the opposing dreadnought's superstructure ... the brood-crew clamped their mandibles shut and held course' (`entities/lore/cardLore.ts`). | Done in T-0145: motion only, no hull parts (U1). |

## The Federation of Sol

Humans of Jord with orbital yards and a large fleet; the first to fire in the Twilight Wars
(`assets/data/factions/base.json:801`). Motifs: the Sol symbol, orbital drop, command tokens, gold.

| id | card — what it does | what the SVG draws | fits? | reason (source) | idea from the lore |
|---|---|---|---|---|---|
| `hero:solhero` | Jace X — remove every one of your command tokens from the board (`leaders/pok.json:1267`). | A wide beam of light with a bright core; a hex command token rising in it. | yes | The card removes command tokens and the token is the real component; the beam is the Helio Array named in the card's flavour (`cardLore.ts:58`). | Keep; put the Sol symbol on the lifting token. |
| `signature:abilities:orbital_drop` | Orbital Drop — 2 infantry on a planet you control (`abilities/base.json:208`). | Two capsules with burn trails, two dust rings, two infantry chevrons standing up. | yes | The card is exactly two infantry from orbit. | Keep. |
| `units:sol_infantry` | Spec Ops I/II: the Sol faction infantry upgrade (`sol_infantry`, `sol_infantry2`). | plain sprite. Shot: one aimed round after a thin cyan laser sight locks on. Entrance: a blue retro-burn under its feet just before touchdown. II: every second round comes from a flanking operative whose visor glints cyan beside the squad, a cyan reticle closes on it, faint cyan halo on its map badge. | yes | sol_infantry 'First through the cloud deck'; so2 'Black-visored Federation drop-troopers ... cutting through the perimeter wire' (`entities/lore/cardLore.ts`). | Done in T-0141: motion only, no hull parts (U1); the II map halo moved onto the badge (T-0159). |
| `units:sol_carrier` | Advanced Carrier I/II: the Sol faction carrier upgrade (`sol_carrier`, `sol_carrier2`). | plain sprite. Four steady, dull sun-yellow hauler drives that breathe slowly (II longer). Shot: an assault boat, never a missile - a blunt grey hull with one dim yellow drive point; the hit is a dark breach with a yellow rim that holds, and grey smoke. Entrance: it flies in under full burn and its drives burn down slowly to cruise as it settles (II longer). II: every second shot is a drop pod that falls from a lit drop-bay hatch below the hull and punches through two dark flak bursts at 40 % and 62 % of its path; a warm yellow drop-bay light under the hull; faint sun-yellow halo on the map. | yes | sol_carrier 'Built in the orbital yards of Jord to haul entire regiments across the frontier ... the backbone of every Sol expedition'; ac2 'patting the reinforced drop-bay hatch ... she'll punch them straight through planetary flak' (`entities/lore/cardLore.ts`). | Done in T-0146: motion only, no hull parts (U1); the II drop pod has its own sound since T-0159. |

## The Titans of Ul

Bio-mechanical giants made by the Mahact, who slept inside worlds and now rule the Dyson sphere
Elysium (`assets/data/factions/pok.json:227`). Motifs: metal plates over a living core, magma,
colossal scale, Elysium, the Ul.

| id | card — what it does | what the SVG draws | fits? | reason (source) | idea from the lore |
|---|---|---|---|---|---|
| `hero:titanshero` | Ul the Progenitor — Elysium gets +3/+3 and SPACE CANNON 5 (x3) (`leaders/pok.json:1285`). | Eight magma cracks, six armour plates around a core, an eye, three lances. | yes | The Titans are machines with a living core (`factions/pok.json:227`); three lances are the (x3) space cannon. | Keep; the plates could be Elysium's garden shell. |
| `signature:abilities:awaken` | Awaken — replace each sleeper token with a PDS (`abilities/pok.json:121`). | A dashed rune ring, four cracks, an armoured tower rising, a hot dot. | yes | Sleeper tokens waking into PDS towers is the card; the Titans buried themselves and rise (`pok.json:227`). | Keep. |
| `units:titans_cruiser` | Saturn Engine I/II: the Titans faction cruiser upgrade (`titans_cruiser`, `titans_cruiser2`). | plain sprite. Magenta-white fusion drive with a slow core throb (II longer, faster). Shot: a fusion lance that pushes out from the bow and bites, with stone-grey shards on the hit; never a missile. Entrance: flank-speed streaks collapse into the stern as it brakes. II: every second lance fires from a point ahead on the line, reached by a stone-grey closing dash; a stone-grey brace arc on the bow flares now and then; faint magenta halo on the map. | yes | titans_cruiser 'an ancient fusion core ... at flank speed'; se2 'Stone-gray armor plates ... built to take a dreadnought's broadside and keep closing'. (`entities/lore/cardLore.ts`). | Done in T-0144: motion only, no hull parts (U1). |
| `units:titans_pds` | Hel-Titan I/II: the Titans faction PDS upgrade, also a ground force (`titans_pds`, `titans_pds2`). | plain sprite. Space Cannon on the map: the monolith splits open on a magenta seam, then magenta rail rounds leave glowing rail lines (II: twin barrels beside the planet, firing left and right in turn). Ground battle: it charges, then fires a flat rail round with a lingering rail line, with no recoil; a magenta plasma spike on the hit. Entrance: lichen, moss and shale peel off while the seam glows. II: every second round from a barrel raised above a shoulder, and a stone stamp presses down at its foot now and then; faint stone-grey halo on the map. | yes | titans_pds 'lichen peel away ... stone shoulders split open, revealing both orbital plasma rails and armored legs built to hold the ground'; ht2 'Plasma barrels rose from the collarbone plates while internal bays began stamping out fresh infantry'. (`entities/lore/cardLore.ts`). | Done in T-0144: motion only, no hull parts (U1). |
| `signature:promissory_notes:terraform` | Terraform — attach and improve | A survey ring encloses the planet. The crust rises, water floods the disc and green continents settle. | yes | `cardLore.ts:221` | Three cycles of change happen on the existing world, not a floating diorama. |

## The Winnu

Lazax loyalists who claim the imperial inheritance and Mecatol Rex by right (`assets/data/factions/base.json:866`).
Motifs: gold, the crown and laurel, the imperial seal, Mecatol.

| id | card — what it does | what the SVG draws | fits? | reason (source) | idea from the lore |
|---|---|---|---|---|---|
| `hero:winnuhero` | Mathis Mathinus — perform the primary of any strategy card (`leaders/pok.json:1305`). | Twelve long rays, three seal rings, a laurel of eighteen leaves, a crown. | yes | The Winnu claim the Lazax throne (`factions/base.json:866`); crown, laurel and seal are imperial. | Keep; put the Lazax crest in the seal. |
| `signature:abilities:reclamation` | Reclamation — place 1 PDS and 1 dock on Mecatol Rex (`abilities/base.json:231`). | A hex stamp, a crown, a PDS and a dock rising. | yes | The card places those two structures on Mecatol; the Winnu are the imperial claimants. | Keep; stamp the Mecatol tile outline. |
| `signature:technologies:lgf` | Gate Folding — place infantry | Palace pillars close around a luminous aperture; infantry touches down. | yes | `cardLore.ts:362` | The old transit works wake under the capital. |

## The Xxcha Kingdom

The oldest interstellar kingdom: shelled reptiles, diplomats and gardeners of Archon Ren and Archon
Tau (`assets/data/factions/base.json:938`). Motifs: the carapace shell, green, gardens, the twin
Archons, patient defence.

| id | card — what it does | what the SVG draws | fits? | reason (source) | idea from the lore |
|---|---|---|---|---|---|
| `hero:xxchahero-te` | Xxekir Grom — place up to 4 PDS or mechs on planets you control (`leaders/te_leaders.json:208`). | Three concentric domes with base ellipses and a hex line pattern. | weak | A force dome is a generic shield icon; the Xxcha are shelled reptiles and gardeners (`factions/base.json:938`) and their carapace is the natural dome. | Draw the dome as a Xxcha shell with growth rings. |
| `signature:abilities:peace_accords` | Peace Accords — annex an empty adjacent planet (`abilities/base.json:240`). | A carapace rim of 12 marginal scutes with growth rings closes round the planet in two halves; three unequal fern fronds with fiddlehead tips unfurl from under it (T-0134). | yes | The shell seal is theirs (`base.json:938`), but the olive branch is Earth's peace emblem, not Xxcha flora. | Done in T-0134. [Sources: `factions/base.json:938` shelled reptiles; `factionLore.ts:1391` "walk through the gardens"; `factionLore.ts:1423` the leafy forests and flower gardens of Archon Ren; `cardLore.ts:497` the charter.] |

## The Yin Brotherhood

The cloned "brothers" of the monastery of Lucas on Darien, grown from Moyin's egg — the Yin — with
genetic spinner looms, the Blessed and the Untouched (`assets/data/factions/base.json:1004`,
`cardLore.ts:27`, `cardLore.ts:34`). Motifs: the egg, gestation and spinners, rows of identical
brothers, the windy hills of Darien. Their emblem is an egg in a two-armed vortex
(`assets/factions/yin.png`), not a black-and-white taijitu.

| id | card — what it does | what the SVG draws | fits? | reason (source) | idea from the lore |
|---|---|---|---|---|---|
| `hero:yinhero` | Dannel of the Tenth — commit up to 3 infantry to non-home planets and fight there (`leaders/pok.json:1337`). | One small violet pod for each infantry really placed (at most 3) comes down, its golden light goes out, it opens and the infantry stands there (T-0063; the three pods and seven brothers on every planet of T-0059 were too strong for a card of 3 infantry). | yes | The emblem `assets/factions/yin.png` (violet, pink rim, golden egg), `cardLore.ts:414` (gestation pods). | Done in T-0063. |
| `signature:abilities:indoctrination` | Indoctrination — spend 2 influence to replace a rival infantry with one of yours (`abilities/base.json:264`). | A violet spinner thread winds round the rival's infantry sprite, closes into the dark violet egg with a golden core, the egg opens and the Yin infantry or mech stands in it (T-0063). | yes | `cardLore.ts:27` (genetic spinner loom), `:1240` (the holy egg), the emblem `assets/factions/yin.png`. | Done in T-0063. |
| `signature:abilities:devotion` | Devotion — sacrifice for one hit | An accelerating hull meets the target in one bright seam. | yes | `yin.py:442–477` — named sacrifice and restricted hit. | Keep the target on screen; sustain remains possible. |
| `signature:breakthroughs:yinbt` | Receive an alliance ability | Two identical halves meet to form one shield. | yes | `cardLore.ts:449` | Another brother takes the place of the first. |

## The Yssaril Tribes

Swamp-dwellers of Retillion ruled by the Guild of Spies (`assets/data/factions/base.json:1067`).
Motifs: jungle fronds, shadow, keys and locks, stolen action cards.

| id | card — what it does | what the SVG draws | fits? | reason (source) | idea from the lore |
|---|---|---|---|---|---|
| `hero:yssarilhero` | Kyver, Blade and Key — each player shows a card; take it or make them discard 3 (`leaders/pok.json:1355`). | Nine jungle fronds, an eye slit, a keyhole with a key, a blade slash, a card rising, three shards. | yes | The Yssaril are swamp-dwellers and spies, and the card is named "Kyver, Blade and Key" (`factions/base.json:1067`); the fronds are the Fianni swamps. | Keep. |
| `signature:technologies:mi` | Mageon Implants — look at a rival's hand and take a card (`technologies/pok.json:720`). | A pool of shadow; a fan of three face-down cards rises out of its dark lip, one peels away, the rest sink back (T-0134). | yes | A shadow claw is a generic thief icon; the Yssaril are spies, not beasts (`base.json:1067`). | Done in T-0134. [Sources: `technologies/pok.json:720` card text; `cardLore.ts:367` the hidden wetware implant; `factions/base.json:1067` the Guild of Spies.] |

---

## Tokens, relics and special moments

The 22 recipes that are not a faction signature or hero: the four Creuss wormhole tokens, the relic,
and the faction moments (breaches, plot, tides, the Bastion standard, the Ral Nel calls, the Obsidian
puppet show). They are grouped here as the ticket asks, but each still belongs to the faction named
in its row.

### Creuss wormhole tokens (`TOKEN_BOARD_FX`, `heroBoardFx.ts:1146-1152`)

| id | card — what it does | what the SVG draws | fits? | reason (source) | idea from the lore |
|---|---|---|---|---|---|
| `token:creussalpha` | Creuss alpha wormhole placed or moved (Wormhole Generator, Creuss IFF, Icarus Drive). | A four-arm vortex, a halo, two rings, the alpha token sprite dropped into the mouth. | yes | The Creuss own the gates (`assets/data/factions/base.json:66`); the sprite is the real token. | Keep. |
| `token:creussbeta` | Beta wormhole token, same trigger. | Same vortex in the token's blue, the beta sprite. | yes | As above. | Keep. |
| `token:creussgamma` | Gamma wormhole token, same trigger. | Same vortex in violet, the gamma sprite. | yes | As above. | Keep. |
| `token:whdelta` | Hil Colish carries its delta wormhole to another system. | Same vortex in teal-green, the delta sprite. | yes | As above; the flagship's own wormhole. | Keep. |

### Empyrean, Deepwrought, Bastion moments

| id | card — what it does | what the SVG draws | fits? | reason (source) | idea from the lore |
|---|---|---|---|---|---|
| `moment:tether` | Void Tether — a border stops being an adjacency for other players (`breakthroughs/te_breakthroughs.json:30`). | A glowing seam along the shared edge, five chain links, two arcs where the systems recoil, the void-tether token sprite. | yes | The token is real and the seam is the border itself; the Empyrean's gift is exactly this severing. | Keep. |
| `moment:tide` | Oceanbound — gain an ocean card when your units begin coexisting (`abilities/te_abilities.json:46`). | A pool, three ripples, two sine swells, ten bubbles. | yes | The Deepwrought's element and their coexistence mechanic (`factions/te_factions.json:70`). | Keep. |
| `moment:dive` | Eanautic — the coexisting mech returns to a home planet (`units/te_units.json:90`). | A whirlpool, a current arc with seven travelling dots, the mech surfacing in three rings. | yes | The Eanautic is a diving mech and the lore is the ocean (`te_factions.json:70`). | Keep. |
| `moment:galvanize` | Galvanize — place a galvanize token under a unit (`abilities/te_abilities.json:11`). | Six lightning bolts converging on a spark, a shock ring, the galvanize token sprite. | weak | The token is real, but the bolts are an electricity pun on the word "galvanize"; the Bastion's imagery is the standard and the Seraphs (`factions/te_factions.json:3`). | Removed in T-0065. |
| `moment:icon` | The Icon — place produced ships in a system with your token, a ground force and no rival ships (`breakthroughs/te_breakthroughs.json:282`). | A launch ring, a golden trail with five chevrons, a light column, and a banner carrying a phoenix. | weak | The standard is sourced — the "white iron standard atop the citadel spire" (`cardLore.ts:439`) — but it is drawn gold with an Earth phoenix; the faction's gift is the Seraphs (`cardLore.ts:33`). | The white iron standard on the spire, chevrons streaming to it. |

### Crimson moments (`CRIMSON_BOARD_FX`, `heroBoardFx.ts:219-320`)

| id | card — what it does | what the SVG draws | fits? | reason (source) | idea from the lore |
|---|---|---|---|---|---|
| `moment:breachopen` | Breach token placed or flipped (Incursion, `abilities/te_abilities.json:65`). | A jagged vertical tear with seven cracks; the breach token drops in. | yes | The breach token is real (`tokens/thundersedge.json:16`) and breaches are the Rebellion's mechanic. | Keep. |
| `moment:breachignite` | The breach flips to its active side. | The tear plus eight flames; the token flips. | yes | As above; systems with active breaches are adjacent. | Keep. |
| `moment:breachquiet` | The breach flips back and the fire dies. | The tear with no flames; the token flips back. | yes | As above. | Keep. |
| `moment:breachseal` | A breach in the system is removed. | Five stitches across the tear; the token disappears. | yes | As above; the stitches read as sealing. | Keep. |
| `moment:mirrorswap` | Ahk Ravin — a player may swap two of their ships anywhere (`leaders/te_leaders.json:100`). | Two ship arcs crossing a mirror plane, three echoes per arc, two ring pairs. | weak | A glass mirror is a real-world prop; the card is a positions swap. Duplication is theirs — "a copied copy" (`cardLore.ts:19`) — but the plane is invented. | Two identical ship echoes swapping in a red shimmer, no glass. |
| `moment:sundered` | Sundered — rival units that enter your home system are destroyed (`abilities/te_abilities.json:57`). | Four crimson claw strokes and sixteen ash dots. | no | Claws are the N'orr's body (`factions/base.json:737`); red energy beings in armour have no claws in any text (`factions/te_factions.json:242`). | The intruders' hulls shredding into red static as they cross into Ahk Creuxx. |
| `moment:sever` | Sever (promissory note) — a system's wormholes stop working (`core/hooks/factions/crimson.py:1070`). | A wormhole mouth (dark throat, two slow rings) cut by a crimson shear arc; the two lips drift apart and go dark; the sever token settles (T-0135). | yes | The sword is a pun on the word "sever"; the Crimson emblem is a banner (`assets/factions/crimson.png`) and the giant blade is the Firmament's Obsidian. | Done in T-0135. [Sources: `promissory_notes/thunders_edge.json:41` card text; `cardLore.ts:213` "A crimson arc sheared the jump-lane"; `cardLore.ts:578` severed token "cuts straight across the hyperlane".] |

### Ral Nel moments (`RALNEL_BOARD_FX`, `heroBoardFx.ts:333-377`)

| id | card — what it does | what the SVG draws | fits? | reason (source) | idea from the lore |
|---|---|---|---|---|---|
| `moment:survival` | Survival Instinct — move up to 2 ships in from adjacent systems (`abilities/te_abilities.json:29`). | Three alarm rings in the active system, a beacon arc, two ships running along it. | yes | The card literally calls the ships in from next door; Ral Nel ships are the fastest (`factions/te_factions.json:308`). | Keep. |
| `moment:miniaturize` | Miniaturization — place structures from space onto your planets (`abilities/te_abilities.json:72`). | Nineteen nano-grid dots, a tower and dish printing in, a scan line. | weak | A printer grid is a pun on the word; the card is about carrying structures in hulls. | Removed in T-0065. |
| `moment:dispatch` | Last Dispatch — when the flagship retreats, destroy 1 ship without SUSTAIN DAMAGE (`units/te_units.json:181`). | The flagship pulling away, a lance back into the system, a burst and eight debris squares. | yes | The unit is named Last Dispatch and the shot is its ability. | Keep. |

### Obsidian moments (`OBSIDIAN_BOARD_FX`, `heroBoardFx.ts:390-430`)

| id | card — what it does | what the SVG draws | fits? | reason (source) | idea from the lore |
|---|---|---|---|---|---|
| `moment:orchestra` | The Blade's Orchestra — flip your home, components and plots (`abilities/te_abilities.json:115`); the plot-token players are "the puppeted players" (`:124`). | Three beats: a black-glass slab turns over the home (the tile flips edge-on), one card per revealed plot turns face up, strings snap taut to every puppeted home and one blade cut falls on all of them at once. | yes | The ability flips the home and the Marionettes rule names the puppeted players; the strings are the mechanic's own metaphor. | Redrawn (T-0164): card text (flip home + plots) and lore `cardLore.ts` bladesorchestra 'every cut falls in rhythm'. |
| `moment:seethe` | Seethe (plot) — destroy all units on a non-home planet of the puppeted player (`genericcards/firmament_plots.json:17`). | Eleven violet blisters, a pressure ring, a burst. | weak | The card destroys ground forces but the drawing shows only a boiling planet; "seethe" is the card's name, though the lore does say "bubbling the black tar" (`factionLore.ts:147`). | The puppeted player's infantry silhouettes dissolving in the blisters. |

### The relic

| id | card — what it does | what the SVG draws | fits? | reason (source) | idea from the lore |
|---|---|---|---|---|---|
| `relic:stellarconverter` | Stellar Converter — destroy a planet and place the destroyed-planet token (`relics/pok.json:35`). | Firing ships charge, three-layer beams lance out, a containment lattice squeezes the planet, the crust cracks, a burst throws 22 shards, an ash belt remains. | yes | The relic is factionless; the drawing follows the card exactly, including the destroyed-planet token under the flash. | Keep. |
| `signature:relics:shard` | Gain or transfer a point | The fragment seats in a golden throne beside a victory star. An empty throne points to it only on transfer. | yes | `cardLore.ts:852` | One piece carries the authority of the whole. |
| `signature:relics:obsidian` | Draw or discard a secret | A dark blade crosses the back of the card. | yes | `cardLore.ts:860` | The promise stays private even in the public animation. |
| `signature:relics:thesilverflame` | Resolve the recorded roll | A cold flame blooms around a laurel-framed victory star on 10 or a shattered home hex otherwise. No second die. | yes | `cardLore.ts:863`; `relics_actions.py:571` | Leave the physical roll to the table and show only the aftermath. |

---

## Method and the bar

**How the rows were built.** The animation list is `frontend/src/pages/DevFxPage.catalog.ts`. "What is
drawn" was read from the drawings themselves — `heroBoardFx.ts` / `signatureFx.ts` for the recipe,
then the SVG in `HeroFxMarks.tsx`, `SignatureMarks/SignatureMarks.tsx`, `CreussFxMarks.tsx`,
`EmpyreanFxMarks.tsx`, `NomadFxMarks.tsx`, `YssarilFxMarks.tsx`, `MahactFxMarks.tsx`, `NekroFxMarks.tsx`,
`KeleresFxMarks.tsx`, `DeepwroughtFxMarks.tsx`, `BastionFxMarks.tsx`, `CrimsonFxMarks.tsx`,
`RalNelFxMarks.tsx`, `FirmamentFxMarks.tsx`, `StellarConverterMark.tsx` — not from the comment above
it.

**Card text** comes from `assets/data` through the active sources (`assets/enabled_sources.json`: base,
pok, codex1-4, thunders_edge); homebrew such as `black_spectrum` is ignored. **Prose lore** comes from
`frontend/src/entities/lore/factionLore.ts` and `cardLore.ts`, plus the faction emblems in
`assets/factions/*.png`. File references are `file:line`; JSON references point at the entry's
`alias`/`id` line.

**The bar.** `no` = a pun on the name, an Earth symbol, or another faction's icon; `weak` = the idea is
right but the drawing is a stock icon that would fit anyone; `yes` = the shape is the faction's own
thing (a real token, machine, place, body or ritual) and reads in one second. The Yin yin-yang
(`docs/tickets/T-0043-faction-animation-review.md`, "Verdicts of the user") is the model for `no`.

## Sources used, and what is missing

- Faction prose: `assets/data/factions/{base,pok,te_factions,keleres}.json`; the same texts are
  mirrored in `frontend/src/entities/lore/factionLore.ts` (with the Obsidian lore card, which has no
  prose `lore` field in the assets: `factionLore.ts:96-190`).
- Card text: `assets/data/{abilities,leaders,technologies,units,breakthroughs,relics,tokens,genericcards}`;
  flavour: `frontend/src/entities/lore/cardLore.ts`.
- Faction emblems: `assets/factions/{yin,crimson,bastion,empyrean,obsidian,firmament,keleres,mahact}.png`.
- **No source found**: no faction's prose names a *visual* object for every animation, and the four
  Creuss wormhole tokens have no card text at all (tokens carry none; their trigger is in
  `heroBoardFx.ts:1127-1152`). Separately, the Obsidian has no prose `lore` field
  (`te_factions.json:198`); the lore card in `factionLore.ts:96-190` and the leader flavour texts
  stand in for it.
- **Internet**: one search on public game terms plus the FFG news article that the search returned
  (fantasyflightgames.com, "Newcomers to the Galactic Stage", 2025-09-25). The article now redirects
  to the news index, so only the search summary was usable; it mentions a standard at the end of
  combat and Helios/Revelation tokens. No fact in this file rests on it — every claim above is from
  the repository. Nothing from the project or the user was sent anywhere.

## Coverage check

A script counted the first cell of every table row: 91 distinct ids, each appearing exactly once,
equal to the catalogue plus the faction unit looks (`31` signatures + `34` heroes + `22` tokens, moments and the relic + 4 units). The run
is reproducible with a three-line parser over the `| \`kind:key\` |` cells.
