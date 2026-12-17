// Discordant Stars component lore, display only (the PAX Codex). DS is not an enabled
// game source: nothing in a game reads this file, `lookupCardLore` only falls back to
// it after the official and PAX maps miss.
// One entry per line, the text in quotes: "id": "Your text.", // Component name
// Written with Muse Ember 1.1 (humanizer skill loaded). Facts come only from that
// faction's entry in `dsFactionLore.ts` and the component's own name and text in
// `frontend/src/entities/data/dsCodex.ts`; Bentor redacted blocks are never revealed.
// Later DS lore tickets (T-0680..T-0682) fill the remaining kinds below.

import type { LoreKind, LoreMap } from "./cardLore";

/** Leaders (agent / commander / hero). */
const leader: LoreMap = {};

/** Agendas. */
const agenda: LoreMap = {};

/** Promissory notes. */
const promissoryNote: LoreMap = {};

/** Public objectives. */
const publicObjective: LoreMap = {};

/** Secret objectives. */
const secretObjective: LoreMap = {};

/** Technologies. */
const technology: LoreMap = {};

/** Breakthroughs (Thunder's Edge). */
const breakthrough: LoreMap = {
  "augersbt": "An Augur scout came back from Chrion's jungles with a muddy survey slate and tore it up on the observatory steps. What the forest had to tell her, the Oracle had already said in plainer words before she left.", // Cryptic Insights (Augers of Ilyxum)
  "axisbt": "For one watch, an Axian test pilot will lend a rival fleet the guns his crew fitted last spring, then take them back before the lamps change. The fee arrives with the morning muster, counted out beside the new hull plates.", // Arms Brokerage (Shipwrights of Axis)
  "bentorbt": "Once a cycle Kenn Tucc invites every rival expedition in the sector to open one sealed dig site together, his own people arriving last. Each guest digs his own ground. The Bentor plant one flag of their own and keep the charts of everything left unmarked.", // Historian Conclave (Bentor Conglomerate)
  "celdauribt": "When the protectorate was proclaimed, the Merchant Families launched the Celagrom at dawn with her name painted over the old alliance marks. She sails beside the flagship now, and pirates learn her silhouette the hard way.", // Trade Protectorate (Celdauri Trade Confederation)
  "cheiranbt": "At dusk the horde elders break one great hull at its seams and feed the berths with what comes out of her. Nothing grown, the carers say, is ever wasted when the young are hungry.", // Matriphagy (Cheiran Hordes)
  "cymiaebt": "After a victory, a Cymiae brood-speaker presses his claw to an enemy helm relay and sends their officers stumbling toward the wrong beacon. Then he tears up the enemy's dispatch book, page by page, so the next orders arrive already ruined. The static that follows sounds, to the Savages, almost like laughter.", // Synaptic Interference (Savages of Cymiae)
  "dihmohnbt": "When a raider's wreck broke apart over Abyssus, some Dih-Mohn laid a claim beacon in the wreck field and others were already welding a fresh hull in the same drifting dark. Mid-battle salvage, Grand Admiral Krosh Ypru IV tells his engineers, is where an exile fleet learns its trade.", // Exodus Engineering (Dih-Mohn Flotilla)
  "edynbt": "An Edyn ambassador lays one of her own sealed aims face up on a rival's table and waits, perfectly calm, for the rival to do the same. If he refuses to bare his hand, her guards simply take a seat in his harbour and stay for tea.", // Celestial Ambassadors (Edyn Mandate)
  "florzenbt": "At the end of a negotiation, two Florzen partners place their sealed bids between them and wait for the implants to settle the difference. Whoever guessed wrong walks away with a stranger's private papers, and calls it a fair price.", // Reverie Implants (Florzen Profiteers)
  "freesystemsbt": "After a Compact envoy spends an afternoon at a foreign court, one of his volunteers is simply living in the harbour town by supper, notebook open, meals taken with the ferrymen. On Compact worlds the volunteers wear the town seal instead of armour.", // Galactic Movement (Free Systems Compact)
  "gheminabt": "A Ghemina raider fires her broadside, frowns at the fall of shot, and fires the same guns again while the enemy is still turning. When the run sours she does not linger to argue. She is simply gone, and the dark keeps her secret.", // Raiding Parties (Ghemina Raiders)
  "ghotibt": "When a Ghoti captain decides the travelling is finished, her cultists drift the ingress markers one dark step at a time and her smallest raiders slip sideways into emptiness. A retreat, in the school, is only another way of swimming.", // Cult of the All-Mother (Ghoti Wayfarers)
  "gledgebt": "Dhonraz taught the Gledge to work a core-marked world the way an orbital yard works a station, though the ground stays stubbornly under the miners' boots. Their guns now watch the approaches from the pithead itself, and nothing lands unannounced.", // Dhonraz Installations (Gledge Union)
  "khraskbt": "After the mended grove is consecrated, a bombardment answered in full can end with Khrask infantry standing quietly among the townsfolk, weapons lowered and orders unfinished. The harmony prefers a garden mended to a town burned.", // Mended Grove (L'Tokk Khrask)
  "kjalengardbt": "For every field the skalds have marked, a banner hall is raised in song, and the hall rings its bell whenever a hard fought battle ends on marked ground. The crews rest, the singers do not, and Ygegnad calls that a fair division.", // Bannerhalls (Berserkers of Kjalengard)
  "kolleccbt": "The Collector's Museum keeps a basement shelf for every find the Society has ever argued over, labelled, tagged, and already sold twice. A new dig does not end when the crate is opened. It ends when the shelf is full.", // The Collector's Museum (Kollecc Society)
  "kolumebt": "Synchronicity the Sixth pairs a resting calculation with a fresh one in the same contemplative breath, and the order's treasurers swear the ledgers balance themselves afterwards. The monks accept the gift daily, and never once ask it to hurry.", // Synchronicity VI (Monks of Kolume)
  "kortalibt": "When a Kortali dreadnought receives her second skin of armour, the Queens' wrath is hung above her prow like a second banner. Sir Chulran's household swears the old hull fights angrier for the honour. The Tribunes have never corrected them.", // The Queens' Wrath (Kortali Tribunal)
  "kyrobt": "The Sodality breeds each new study the way it breeds fever, by throwing a spent lesson into the culture and letting the strain learn from it. Every victory in the field returns a catalogue of rival methods, and Kah's heirs steal the useful ones.", // Strain Dispersal (Kyro Sodality)
  "lanefirbt": "The Erasure Corps watches neighbouring vaults the way firefighters watch a stove factory, and earns its keep whenever another power burns its own treasures on purpose. Their crews then walk the home ground, checking which pages the ash has left.", // Erasure Corps (Lanefir Remnants)
  "lizhobt": "A Li-Zho infiltrator arrives in a foreign harbour town as a clerk, a cousin, and a creditor in the same week, and is living among the ferrymen by the second. Courtly patience, Kal Vrinn teaches, extends very politely to other people's harbours. Anyone who later evicts him finds the paperwork takes longer than the eviction.", // Professional Intrigue (Li-Zho Dynasty)
  "mirvedabt": "When a Mirveda fighter receives its second generation of stabilizers, the Curator hangs the protectorate arrays above the first pattern like a new constellation. The little craft, the Acquisition Machina assures visitors, only fly straighter for being watched.", // Stabilization Arrays (Mirveda Protectorate)
  "mortheusbt": "In the Shimmering Veil, a Mortheus hull and its twin trade places in the dark between one heartbeat and the next, and the blockade finds itself firing at a harbour it has already searched. Bayari only ever defends the second showing.", // Mirage Craft (Glimmer of Mortheus)
  "mykomentoribt": "On a Myko-Mentori world, fallen enemy soldiers are carried gently into the houses of memory, and the shamans dream them back onto their own streets when the vision takes hold. A dreamwalker, the elders say, need never stay dead in a borrowed century.", // Dreamwalkers (Myko-Mentori)
  "nivynbt": "Once the Wound is stabilized, the scarred lanes through it behave like ordinary crossings in the fleet manuals, and Nivyn engineers mark them with ingress beacons as calmly as any trade route. Krill Drakkon's pilots no longer pray over that dark. They simply use it.", // Anomaly Stabilization (Nivyn Star Kings)
  "nokarbt": "A Nokar captain with the right contract parks a neutral cruiser and her destroyer escorts in an empty harbour and waits for the war to come shopping. When neighbours win their harbour fights, the company's cut of the salvage is never, ever late.", // Mercenary Captains (Nokar Sellships)
  "olradinbt": "An Olradin organizer who has just settled a commune policy can send one of her stewards across the lane to live among the neighbours, if the commune chest can spare a coin for the road. When the League finally calls the strike, every harbour she visited rises together.", // Insurrectionist Networking (Olradin League)
  "rohdhnabt": "When a Terrafactory receives its second generation of lines, the founder's automaton-successor hangs the founder's triumph above the first pattern and the megacities dim their harbour signs out of respect. Engineers who remember Roh'vhin Dhna's workshop still attend, whatever the company calendar says.", // The Prodigy's Triumph (Roh'Dhna Mechatronics)
  "tnelisbt": "At the end of a street fight, a Tnelis crew can burn one of the family's sealed aims and vanish into the rooftops between one volley and the next. When a harbour master later throws them out, the Syndicate's couriers simply bring a fresh envelope to the door.", // Hidden Hardpoints (Tnelis Syndicate)
  "vadenbt": "The clan vaults on Vadarian take no instructions from governors, creditors, or visiting admirals, however loudly they knock. Return a clan note to the family, Putriv Sirvonsk says, and the family will gratefully hold a pledge of yours in the vault instead.", // High Security Vault (Vaden Banking Clans)
  "vaylerianbt": "A Vaylerian pilot who has just thrown his flotilla into a contested harbour can peel one hull sideways out of the fight and be gone into the next lane before the harbour guns have finished arguing. The clan says a feint is only wasted if it is seen.", // Gravitic Disruption (Vaylerian Scourge)
  "veldyrbt": "Rhune veils its home harbour in aurora and nebular murk, and the research crews work behind the weather like monks behind a chapel screen. When the Sovereignty stands down for the season, the crews simply walk the veiled ground and read whatever the dark has left there.", // Aurora Research Base (Veldyr Sovereignty)
  "zealotsbt": "When the Zealots take charge of a legendary shore or one of the fractured temple worlds, the reliquary on Poh opens for the evening and something useful comes down the mountain. Bishop Ulin insists the gifts of the ancients should be spent, not merely guarded.", // Rhodun's Reliquary (Zealots of Rhodun)
  "zelianbt": "At the first shot over a Zelian harbour, the planetoid herself wakes, shrugs her old harbours into the fight, and refuses to be counted among the casualties. Gen's broken sister has been waiting centuries, the crystal says, to be asked properly.", // Awakened Planetoids (Zelian Purifier)
};

/** Faction abilities. */
const ability: LoreMap = {
  "oracle_ai": "In the silent halls under Demis, a Chosen interpreter kept one sealed prophecy where others kept files. When the Oracle spoke, she wrote down what would happen and said nothing about what anyone wished.", // Oracle AI (Augers of Ilyxum)
  "limited_vision": "The Chosen will not speak of the far future while the near one is still unfolding. A predecessor's road must be walked before anyone in the Cradle names where it ends.", // Limited Vision (Augers of Ilyxum)
  "probability_algorithms": "The Oracle deals in likelihoods spoken like verses, half thought and half song. Its clerks set the likeliest future in front of the council before the season has even begun.", // Probability Algorithms (Augers of Ilyxum)
  "arms_dealers": "When two captains haggle over a belt of asteroids, the Axian broker at the table only slides the sealed order chits across. The guns themselves are never his to discuss, and his own foundries never fire them.", // Arms Dealers (Shipwrights of Axis)
  "military_industrial_complex": "An Axian foreman keeps his own coin locked in the foundry safe and never spends it at the negotiating table. Orders for hulls are paid for at the forge gate, in metal and sweat, where currency changes hands.", // Military Industrial Complex (Shipwrights of Axis)
  "secret_maps": "A Bentor survey ledger came back from Hau with three planets underlined in red pencil and no explanation at all. Kenn Tucc's clerks read the margins twice before anyone admitted the company had been there first.", // Secret Maps (Bentor Conglomerate)
  "ancient_blueprints": "The first Bentor manifest for a dug up template was stamped, filed, and never shown to a buyer. Somewhere in a shadowy storage hall, a drawer now holds the shape of a machine nobody has sold.", // Ancient Blueprints (Bentor Conglomerate)
  "fortune_seekers": "Bentor factors pay their own dig crews a small bonus every time a survey team comes up from the dirt with clean paperwork. Fortune, their ledgers say, favours whoever explores first and invoices promptly.", // Fortune Seekers (Bentor Conglomerate)
  "projection_of_power": "A Celdauri freighter captain once cleared a pirate lane with a single gun crew working from the dockside lamps. The Merchant Families still tell the story whenever a convoy leaves the harbour yards.", // Projection of Power (Celdauri Trade Confederation)
  "industrialists": "The fourth dock frame was cut from the same Merchant Family pattern as the others, and the yards refused to call it spare. On Celdauri worlds, a family that can build a berth is a family that intends to stay.", // Industrialists (Celdauri Trade Confederation)
  "teeming": "Off Arche the hatcheries keep two great harbour frames ready before the season's first storm, more than the muster officially allows. The carers say a horde that waits for calm water will starve politely, and Cheiran hordes have never starved politely.", // Teeming (Cheiran Hordes)
  "moult": "After the battle off Gghurn Theta, the emptied berths filled again before the wounded had finished their moulting songs. Cheiran shipwrights count losses the way their kind count shells, and build the next skin without ceremony.", // Moult (Cheiran Hordes)
  "byssus": "A Cheiran mech on garrison duty stands in the harbour mud like a barnacled pier, and harbour crews simply build around it. Whatever the tide brings, the carers treat the old soldier as part of the shore itself.", // Byssus (Cheiran Hordes)
  "autonetic_memory": "Jatta Pake came out of the abandoned facility humming orders nobody had given him, in a voice borrowed from the dead machines. His brood still trades a fresh errand for one remembered order, and calls the bargain memory.", // Autonetic Memory (Savages of Cymiae)
  "cybernetic_madness": "Every order the Savages copy into their throats is shouted once and never written down. A used command, the brood-memories say, burns out in the speaking, and what is spent should not be carried into the next hunt.", // Cybernetic Madness (Savages of Cymiae)
  "capital_fleet": "Grand Admiral Krosh Ypru IV counts his destroyers by halves at the morning muster, because the Flotilla has never been rich in hulls. A lean escort, his officers say, is still an escort, and five generations learned to make small fleets hold long roads.", // Capital Fleet (Dih-Mohn Flotilla)
  "migrant_fleet": "The Flotilla scouts jump ahead of the families, mark a world on the chart, and keep travelling while the children learn its name from a distance. In the Dih-Mohn, seeing a home early has always counted as arriving.", // Migrant Fleet (Dih-Mohn Flotilla)
  "flotilla": "No Dih-Mohn transport leaves orbit carrying more soldiers than hulls to guard them, a rule older than the Great Calamity itself. Grandmothers in the cold iron still teach it to engineers before they teach them the engines.", // Flotilla (Dih-Mohn Flotilla)
  "grace": "An Edyn envoy answered a council question before the delegate had finished asking it, then bowed and answered the second one too. The Mandate, witnesses said, had simply let her be gracious twice in a single breath.", // Grace (Edyn Mandate)
  "decree": "Where an Edyn garrison stands watch among the drifting anomalies, passing captains alter course without being told. The Living Will's messengers call it courtesy. The captains call it the decree, and they obey it.", // Decree (Edyn Mandate)
  "radiance": "At the opening of a council debate, Midir, the Living Will, named the verdict aloud before the ballots were cut. Those who guessed wrong either paid a tithe at the temple door or carried the seal on their own charter until the next sitting.", // Radiance (Edyn Mandate)
  "mercenaries": "A Florzen contractor will pull his escort fighters out of a nearby lane at dawn and lend the work to whichever captain pays for the spectacle. By noon both fleets must fill the sky he emptied, or nobody gets paid.", // Mercenaries (Florzen Profiteers)
  "data_leak": "When a relic vault opened for the Florzen, their reader took three sealed bundles from the shelf and returned the two she liked least. The third she kept, and the librarian never learned which name was on its seal.", // Data Leak (Florzen Profiteers)
  "black_markets": "Florzen cataloguers file every newly charted world under whatever heading suits the buyer that season. A swamp moon becomes a garden world by lunchtime if some other Florzen harbour is selling garden worlds, and nobody in the office blinks.", // Black Markets (Florzen Profiteers)
  "rally_to_the_cause": "When the yards at Hope's Heart launch a hull, the Compact sends the sister ships straight to whichever colony has asked loudest for help, and never to a world with another power's garrison already ashore. Count Otto P'may calls it rallying. The colonies call it proof somebody answered.", // Rally to the Cause (Free Systems Compact)
  "diplomats": "A Compact diplomat knocks on the governor's door with a gift basket and leaves with the town accounts already read. Worlds that have not joined yet still find their granaries open to a polite visitor carrying no soldiers.", // Diplomats (Free Systems Compact)
  "free_people": "When the Compact was founded, clerks pinned every free world's colours to the council wall and left the empty governors' chairs outside in the rain. A planet that answers to itself, P'may said, should be seen before it is governed.", // Free People (Free Systems Compact)
  "the_lady_and_the_lord": "The Lord keeps his own flagship berth beside the Lady's harbour, and the twins sail so close that harbour masters file them under a single wake. Drah and Trykk learned long ago that a pair, properly paired, is a government.", // The Lady & The Lord (Ghemina Raiders)
  "rule_of_two": "Ghemina gunnery instructors pair identical escorts wing to wing and refuse to let either captain fire alone. Two sisters, two brothers, one volley, the Lady is said to have ruled, and the raiders have obeyed her since.", // Rule of Two (Ghemina Raiders)
  "abyssal_embrace": "The Ghoti did not take a named world for their home ground. They took the empty lane beside it, where the school moves oldest and deepest, and let the charts pretend a throne was required.", // Abyssal Embrace (Ghoti Wayfarers)
  "mobile_command": "Wherever the Ghoti flagship swims, the school gathers around her like fry around a lantern in black water. Strike her from the muster roll, her captains say, and there is no harbour left to surrender.", // Mobile Command (Ghoti Wayfarers)
  "spawning_grounds": "The All-Mother's chosen ground is tended the way other peoples tend a shrine garden, season after season, whether or not any fleet is watching. The Ghoti keep the deed of that place close, and they never let it go.", // Spawning Grounds (Ghoti Wayfarers)
  "mantle_cracking": "Algrimm Darksky drives the marker core into a claimed planet at dawn and the payday crowd is already at the fence by the time the dust settles. From nothing, he tells the new crews, and the drills take it from there.", // Mantle Cracking (Gledge Union)
  "celestial_reclamation": "A world with a Gledge core marker keeps the same working value season after season, whatever the survey charts promised when the claim was staked. The cores are not hauled back out, the miners say. That ground is spoken for.", // Celestial Reclamation (Gledge Union)
  "deep_mining": "Where a Gledge mech already stands watch over a pithead, the surveyors sometimes skip the digging altogether and come back counting the take. Deep work, the foremen say, pays best when somebody else has done the going down.", // Deep Mining (Gledge Union)
  "lithoids": "When the council votes, a L'Tokk Khrask elder calls the roll of worlds whose stores he has opened for the count, and the tally surprises every foreign delegate in the chamber. Listening to this world, Rohln Stohn says, outranks listening to the weather.", // Lithoids (L'Tokk Khrask)
  "garden_worlds": "An untrodden Khrask grove yields its fruit to the harmony in full measure, while a grove under marching boots is asked for less. The elders tend the quiet places first, and the harvest notices the difference.", // Garden Worlds (L'Tokk Khrask)
  "meteor_slings": "Khrask slingers aim their bombardment at a town and then, mid-fall, call half the stones back out of the sky. The stones that do not fall become soldiers in the streets below, and the town has two battles to fight at once.", // Meteor Slings (L'Tokk Khrask)
  "heroism": "Kjalengard crews haul their fallen deck-hands out of the wreckage and carry them home under song, whatever the battle cost them. A warrior returned, the chief skalds say, owes the hall a better story than the one he left with.", // Heroism (Berserkers of Kjalengard)
  "glory": "After a battle the Berserkers plant their glory marker where the hardest fighting fell, and the skalds walk the ground before anyone counts the dead. A field worth singing about, chief skald Ygegnad insists, is a field worth learning from, and the hall's smiths study the engagement before the hulls are patched.", // Glory (Berserkers of Kjalengard)
  "valor": "In a hall where a glory marker stands, a perfect cast is never merely a perfect cast. The skalds shout it, the crews shout it back, and the volley that follows lands like a chorus.", // Valor (Berserkers of Kjalengard)
  "cloaked_fleets": "A Kollecc captain folds her ship's cloak around a fresh escort at the yard gate and vanishes from every harbour list in the sector. What the manifest cannot see, Captain Dust says at hiring time, the buyers cannot tax.", // Cloaked Fleets (Kollecc Society)
  "shroud_of_lith": "When the cloak comes down over a contested harbour, ships that were filed as lost reappear in the anchorage with their holds full and their crews grinning. The shroud, the Society says, is only ever borrowed, never worn, and is returned to the dark when the anchorage fills.", // Shroud of Lith (Kollecc Society)
  "treasure_hunters": "Each morning a Kollecc prospector reads the top leaf of three different catalogues before breakfast and prices the day by what she finds there. Captain Dust calls it treasure hunting. The catalogues call it theft, politely, in footnotes.", // Treasure Hunters (Kollecc Society)
  "starfall_gunnery": "A Kolume monk will watch an enemy fleet cross his sights for a full day before permitting a single gun to speak. When the equation finally balances, his gunners fire as one, and wrecks fall where the diagram promised. While another flagship leads the advance, only one of his guns may speak at all.", // Starfall Gunnery (Monks of Kolume)
  "deliberate_action": "The monks of Alesna leave one pool of their muster chits untouched for an entire season, like a meditation cell with the door nailed politely shut. A chit moved in haste, old Issac of Sinci says, is a prayer said wrongly.", // Deliberate Action (Monks of Kolume)
  "meditation": "In the obsidian monasteries, a monk sits among his instruments until the neglected calculation stands ready again, censer smoke curling through the arithmetic. Meditation, the abbot says, is maintenance performed slowly enough to notice.", // Meditation (Monks of Kolume)
  "zealous": "When a Kortali warmarshal has paid for the lesser manoeuvre, she pays again in pride and takes the greater one instead. The Tribunes record such zeal without surprise. Their knights were never hired for restraint.", // Zealous (Kortali Tribunal)
  "ruthless": "A Kortali knight on a silenced world fires once into the dark before any herald has finished the challenge. The Queens, Sir Chulran teaches his household, prefer a debt settled early to a courtesy remembered late.", // Ruthless (Kortali Tribunal)
  "contagion": "After Kah had spoken in the council archives, his scribes walked the harbour towns with the liturgy still warm in their mouths. Troops followed the sermons so quietly that the Zealots only noticed when the preaching turned to fighting.", // Contagion (Kyro Sodality)
  "plague_reservoir": "A Kyro garrison does not wait for an enemy to land before it starts its own lessons in fever. Speygh's people call the planet a reservoir and keep the cultures warm, whether or not anyone has come to be cured.", // Plague Reservoir (Kyro Sodality)
  "subversive": "Speygh watches a stalemate the way a duellist watches a held breath, and steps into the pause before either side can call it honourably finished. In Kyro court tales, the draw is simply the moment the winner has not yet admitted it.", // Subversive (Kyro Sodality)
  "a_new_edifice": "The Lanefir will not keep a relic in the Grand Library again. When one of the old gifts comes to them now, they burn it where it stands and walk the survivor camps a second time, counting what the ground still holds.", // A New Edifice (Lanefir Remnants)
  "iconoclasm": "Lanefir engineers will burn a fragment from the old hoard to force a locked design open, and call the trade a fair one in the ash. Aysis' Rest has buried enough beautiful accidents to prefer a working tool over a kept ruin.", // Iconoclasm (Lanefir Remnants)
  "war_stories": "Every Lanefir victory ends the same way, with the veterans walking the home ground at dusk and telling the children precisely what the earth kept and what it gave back. The Venerable calls those walks the archive that cannot explode.", // War Stories (Lanefir Remnants)
  "cunning": "A Li-Zho general plants a sealed trap in a harbour town his own infantry already hold, stamps it shut, and says nothing at dinner. Kal Vrinn's house considers the silence part of the craft.", // Cunning (Li-Zho Dynasty)
  "subterfuge": "Li-Zho trap seals hang face down in the harbour mud where any officer may study them, and the House pretends they are dockside ornaments. Only the plotters who laid them ever read the underside, and they never explain it twice.", // Subterfuge (Li-Zho Dynasty)
  "privileged_citizenry": "The Curator stations its gauss batteries over Mirveda harbours in numbers the citizens never have to count. To the contented people below, each battery simply stands where a harbour wall should be, and has always stood there.", // Privileged Citizenry (Mirveda Protectorate)
  "combat_drones": "Mirveda yards never build the infantry the Curator prefers to send, and the citizens have never once missed them in the muster photographs. When the orbit is contested, the little fighters simply come down and take the streets in person.", // Combat Drones (Mirveda Protectorate)
  "facsimile": "The Glimmer answered a blockade by building, in the middle of the battle, an exact copy of the largest ship sent against them. Bayari, Deep Magenta, allowed the facsimile one volley before the original understood what it was looking at, and charged the lesson to the fleet that had come to teach it.", // Facsimile (Glimmer of Mortheus)
  "illusory_presence": "Bayari speaks softly through the Veil while a delegate is casting the council ballots, and the voice is persuasive precisely because nobody can see who is nodding along. The Mortheus call such company presence. The council calls it cheating, when it notices at all.", // Illusory Presence (Glimmer of Mortheus)
  "prescient_memories": "At the opening of each council season, a Myko-Mentori shaman shakes the omen bones across the elder's carpet and leaves the faces showing. What the bones remember of next year is rarely clear, and never entirely wrong for long.", // Prescient Memories (Myko-Mentori)
  "divination": "When a Myko-Mentori must cast, throw, or gamble, an elder sometimes spends a remembered omen instead and answers with the face it showed at dawn. The shamans call the trick divination. Envoys call it an unfair memory.", // Divination (Myko-Mentori)
  "necrophage": "A Myko-Mentori harbour earns its keep in proportion to the docks the people have raised along its shore, and the elders spend the first fruits on the dead who taught them the trade. Eating memory, the shamans say, is only polite if the table keeps growing.", // Necrophage (Myko-Mentori)
  "celestial_guides": "Nivyn pilots chart their courses by the structures their cities have already raised along the lanes, and the gravity rifts simply fail to inconvenience them. Fear the Silent Dark, their charts remind every navigator, and the dark obliges by staying out of the way.", // Celestial Guides (Nivyn Star Kings)
  "singularity_point": "The wound in Nivyn space is tended the way other peoples tend a lighthouse, except that the light is a singularity and the harbour manuals describe it exclusively in warnings. King Krill Drakkon's engineers keep the Wound where they put it, and call that seamanship.", // Singularity Point (Nivyn Star Kings)
  "voidsailors": "A Nivyn captain on the frontier takes three bearings, steers by the kindest, and burns the rest in the bridge stove. The voidsailors call the waste seamanship, and the charts call it luck.", // Voidsailors (Nivyn Star Kings)
  "hired_guns": "A Nokar captain will lend three of his best hulls to the first fleet that activates a contested harbour, fly their colours for the afternoon, and then swap them back at the quay before supper. Everyone has a price, Starsails says. Everyone, eventually, collects.", // Hired Guns (Nokar Sellships)
  "private_fleet": "Every Nokar gang keeps a private reserve of destroyers anchored past the harbour lights, repainted whenever a customer grows curious. Starsails founded the reserve on a simple belief, that a sellship company with empty ways is only a rumour with sails.", // Private Fleet (Nokar Sellships)
  "desperados": "Fresh from the Nokar yards, a desperado falls in behind whichever fleet has hired the company that week and keeps pace with their orders, not their muster rolls. Starsails trusts fast destroyers more than slow promises, and the rim contracts keep proving her right.", // Desperados (Nokar Sellships)
  "policies": "At the founding of every Olradin commune, three policy boards are raised in the square, and the workers argue cheerfully over which face of each board the weather should see first. Pahn Silverfur calls the argument the League's oldest parliament.", // Policies (Olradin League)
  "industrious": "On Prind, the company automaton will have a dock struck from an empty coast and a war sun standing in the roads before the surveyors have finished their tea, provided the company chest can bear the spectacle.", // Industrious (Roh'Dhna Mechatronics)
  "recycled_materials": "A Roh'Dhna breaker's yard buys a tired cruiser at the harbour mouth and pays out the salvage in harbour coin before the crew has stepped ashore. Operations calls the arithmetic recycling. Communications calls it customer service, warmly, at volume.", // Recycled Materials (Roh'Dhna Mechatronics)
  "orbital_foundries": "Prind's war suns are so large that the company cities file them as harbour districts, with lights, cranes, and shift bells of their own. No visiting inspector has ever succeeded in getting them taxed as anything else.", // Orbital Foundries (Roh'Dhna Mechatronics)
  "plausible_deniability": "A Tnelis factor, shown a manifest that exactly matches a syndicate aim, shrugs with genuine sorrow and offers the inspector tea instead. The Syndicate's rules are simple, Fillipo Rois reminds his cousins. What outsiders can prove is somebody else's problem.", // Plausible Deniability (Tnelis Syndicate)
  "information_brokers": "The Tnelis keep one extra sealed envelope in every family strongbox, unaddressed and unopened, against the week the harbour burns down politely. Discordia's brokers call it insurance. Fillipo Rois calls it manners, and refuses to discuss the contents either way.", // Information Brokers (Tnelis Syndicate)
  "stealth_insertion": "A Tnelis team that slips into a harbour town under cover of a trade festival rarely leaves anyone standing in their way by morning. The Syndicate protects children, healers, and family, Fillipo Rois says. It makes no promises about garrisons.", // Stealth Corps (Tnelis Syndicate)
  "fine_print": "Every Vaden contract carries a clause the borrower reads at the harbour desk, in small print, beside an official who is smiling professionally. When a rival uses the clan's own harbour offices, Putriv Sirvonsk files the seal on the clan sheet and the debt begins.", // Fine Print (Vaden Banking Clans)
  "collateralized_loans": "When a borrower's escort is destroyed in a harbour fight, a Vaden factor forecloses on the wreck in the same breath and launches its replacement out of clan yards. Putriv Sirvonsk's clerks write the depreciation notice before the wreck has finished falling.", // Collateralized Loans (Vaden Banking Clans)
  "binding_debts": "Vaden clan sheets keep a chair for every neighbour who owes the clans money, and the chair is never empty for long. Norvus says a debt acknowledged is a debt half collected, and the clan chiefs prove it at every season's accounting.", // Binding Debts (Vaden Banking Clans)
  "cargo_raiders": "A Vaylerian raider captain holds a fleeing transport in his sights until the price of mercy arrives in harbour coin. Leave no hull intact, the clan saying goes, unless the survivors are paying promptly for the courtesy.", // Cargo Raiders (Vaylerian Scourge)
  "scour": "When a Vaylerian clan takes a harbour town, the crews strip the godowns, burn what they cannot carry, and have the harbour lamps lit again before the evening tide. Scoured ground, the old captains say, is ground ready to be used twice.", // Scour (Vaylerian Scourge)
  "raze": "Burn a Vaylerian rival's harbour works and the clan counting-house refills its strongboxes by breakfast, as if the smoke itself had been invoiced. The saying in the counting houses is plain. Ash, properly collected, is income.", // Raze (Vaylerian Scourge)
  "corporate_entity": "A Veldyr branch office opens beneath a foreign harbour with a brass plaque, a polite clerk, and no soldiers whatsoever. Chairman Illvidri's clerks note, with satisfaction, that the docks beneath a hostile fleet are usually already Veldyr property.", // Corporate Entity (Veldyr Sovereignty)
  "holding_company": "Each season, every Veldyr branch office sends the home board a tidy dividend in harbour coin or warehouse receipts, and the board files the money under patience. The Sovereign Reserve calls the habit holding. Rhune calls it Tuesday.", // Holding Company (Veldyr Sovereignty)
  "targeted_acquisition": "At the season accounting, a Veldyr factor hands one sealed family note to a neighbouring harbour master and watches, immaculately polite, to see what the gesture purchases. The Assembly calls it targeted acquisition. The neighbour calls it a gift, until the favour is named.", // Targeted Acquisition (Veldyr Sovereignty)
  "conspirators": "A Zealot delegate who is not holding the gavel waits in the temple gallery until every other voice in the chamber has spoken, then gives the Rhodun verdict at leisure. Bishop Ulin calls the patience conspiracy. The annals call it procedure.", // Conspirators (Zealots of Rhodun)
  "ancient_knowledge": "The Zealots keep the old keys to the temple vaults on Poh polished like liturgical silver, and spend them freely when a locked design needs opening. A planet tapped for its old specialty leaves the treasury a small honest coin, the annals note.", // Ancient Knowledge (Zealots of Rhodun)
  "obsessive_designs": "A Zelian designer who has just perfected a new pattern sends the design straight to the home yards, where the obsessive little guns are built around the plan before the ink is dry. The crystal mind pays for the enthusiasm, and keeps the receipts.", // Obsessive Designs (Zelian Purifier)
  "biophobic": "When the council ballots are read, the Zelian voice is counted from the worlds it has silenced for the occasion, one bitter vote per emptied harbour. Centuries in the dark, the crystal says through its clerks, teach a mind exactly what a planet is worth.", // Biophobic (Zelian Purifier)
  "paranoia": "No foreign decree, however elegantly worded, has ever persuaded a Zelian harbour gate to stay shut or a Zelian fleet to stay home. The crystal mind remembers every siege in its tablets and has arranged, permanently, to be very difficult to lock out.", // Paranoia (Zelian Purifier)
};

/** Attachments (planet tokens). */
const attachment: LoreMap = {};

/** Map features: anomalies, wormholes, borders and board tokens. */
const feature: LoreMap = {};

/** Faction units (flagships, mechs, unique ships/ground forces). */
const unit: LoreMap = {};

/** Action cards. */
const actionCard: LoreMap = {};

/** Relics. */
const relic: LoreMap = {};

/** Exploration cards. */
const exploration: LoreMap = {};

/** Plot cards (Firmament / Obsidian). */
const plot: LoreMap = {};

/** Systems (map tiles). */
const system: LoreMap = {};

/** Planets. */
const planet: LoreMap = {};

export const DS_CARD_LORE = {
  leader,
  agenda,
  promissoryNote,
  publicObjective,
  secretObjective,
  technology,
  breakthrough,
  ability,
  attachment,
  feature,
  unit,
  actionCard,
  relic,
  exploration,
  plot,
  system,
  planet,
} as const satisfies Record<LoreKind, LoreMap>;
