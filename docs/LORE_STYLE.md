# Lore style guide

How to write the flavour line under a card in `frontend/src/entities/lore/` (`cardLore.ts`, `paxLore.ts`,
`dsCardLore.ts`). It was built by reading every published official TI4 flavour text in the corpus of
`uv run python scripts/lore_provenance.py --provenance official` (leaders, action cards, relics, explorations),
the Thunder's Edge galactic events (`assets/data/galactic_events/te_galactic_events.json`), and the published
variant texts of Black Spectrum, Absol and Discordant Stars (`assets/data/**`, `flavorText`).

The guide teaches by example. It has no length targets and no shares of anything: every rule here is a
judgement you make by reading one entry next to a printed one. Each official example is quoted exactly as it
appears in the corpus, `*italics*` and line breaks included; the id in backticks is its key in the lore file.
Entries marked "model" were written for this guide and are not in any lore file. They show the standard to
reach, not a shape to follow: do not reproduce their structure across a set (section 7).

**User verdict 2026-12-19.** The official-game entries in `cardLore.ts` as they stand at `7091eadd` are the house
reference for official content. The LORE-1 rewrites of official entries (T-0691..T-0693) were rejected; the
Discordant Stars rewrites (T-0688..T-0690) stay. The user kept the older captions, for example:

`ghost_ship` (Ghost Ship)
> Reports of Creuss vessels sighted in the area had surely been exaggerated. After all, the Creuss had no business this far from the Shaleri passage, and usually kept to themselves.

`distinguished` (Distinguished Councilor)
> Elder Junn was a wonder to behold. He knew the name of every senator, made small talk effortlessly, and commanded attention when he spoke. Magmus hated everything about him.

`ghost_squad` (Ghost Squad)
> The L1 advance team was expecting to find the outpost abandoned. What they found - unfortunately for them - was Connor.

A punchline ending is fine; every LORE-1 punchline was the same bad kind, a narrator's comment or restatement
(section 5, "Empty closer").

## 1. What card flavour is for

A flavour line shows one glimpse of the galaxy: a moment, a person, a faction, a place. The reader should
come away having seen something: a gesture, an object, a ship, a sentence somebody said in a room.

The line does not have to say what the card does (user decision 2026-12-17). Printed flavour usually sits
beside the effect, not on top of it. These two official cards have little to do with their mechanics and
work perfectly:

`solcommander` (Claire Gibson)
> Beloved in the House of the People, General Gibson sees the diversity of humanity spread across the stars as the Federation's greatest potential strength.

`ghost_ship` (Ghost Ship)
> Reports of Creuss vessels sighted in the area had surely been exaggerated. After all, the Creuss had no business this far from the Shaleri passage, and usually kept to themselves.

A line may also show or hint at the mechanic when that reads well. `decoy` (Decoy Operation) never mentions
moving ships out of a system, yet it shows enemy fire hitting empty positions while the flock is somewhere
else. Touching the effect is a free choice. When a line does touch it, it does so obliquely, through what
somebody sees or does. It is never a rules paraphrase.

The aim is variety across the whole set. Neighbouring cards should never sound like one template: some lines
are about the effect, some about a person, some about the galaxy; some are a scene, some a single overheard
line, some a motto; some run to a few sentences and some are one short clause. Read a kind's entries in a row
and you should hear different voices and different moods (section 2 lists the registers).

It is never a character sheet. A leader line does not list what the leader values or how they behave. It
puts them in a room with somebody else and lets one thing happen, or it gives one hard fact about them.

The one hard limit: it never contradicts the card or the faction lore. The card effect and the faction texts
(`factionLore.ts` for official factions, `dsFactionLore.ts` and the DS assets for Discordant Stars) are the
facts. Lore can leave things out; it cannot say something those sources rule out.

## 2. The official voice

Read the official corpus in one sitting and these habits show up on almost every card.

**Concrete nouns.** Official lines are made of things you can hold or point at: a slug pistol, a message
chip on a desk, stasis pods, bundled ingots, a gyro-spear, a cracked oculus, magno-coils, a message drone.
Abstract nouns (harmony, patience, devotion, ambition) appear only when a concrete scene has already earned
them.

**One telling detail.** A single odd, exact fact carries the whole entry and makes it believable:

`crimsoncommander` (Ahk Siever)
> After the battle had concluded, reports of a lone crimson figure, floating in the void, observing, were sent to command from not one, but nine Xxcha ships.

The line would be ordinary with "several ships". "Not one, but nine Xxcha ships" is the line. Other cards
do the same with "dead skin stretching over her teeth" (`dp4`), "singed, but still functional" (`sabo3`) and
the derelict found "with her drive dead and every crewmember vanished" (`dv2`).

**Dry wit and understatement.** The narrator reports something absurd or terrible in a flat voice and lets
the reader do the reaction:

`imp_rider` (Imperial Rider)
> In a sweeping victory that surprised absolutely no one, the Winnu representative singlehandedly elected himself to oversee the analysis of a recently uncovered Lazax data cache.

`naazcommander` (Dart and Tai)
> The Eidolon is a dual-role mech that needs a skilled pilot and a cunning commando who are both slightly crazy; requirements that describe Dart and Tai perfectly.

`vfs1` (Volatile Fuel Source)
> It turned out that the continuous lightning storms were an unlimited source of power, which was little consolation to those assigned to build the collection towers.

**Tonal range.** Dry wit is one register among several, and the one our own files lean on hardest. The
printed cards, Thunder's Edge most of all, move from register to register between neighbouring cards, and one
faction can own several. Choose the register for the card and the faction before the form, and do not let the
cards around it share it.

Black political comedy: the Council at its worst, told straight.

`hidden_agenda` (Hidden Agenda, galactic event)
> The speaker motioned dismissively as she spoke "...and so forth." Absolute silence filled the hall as the stunned councilors tried to process what had just happened.

Merchant irony: the trader's own voice, with the catch in plain view.

`ralnelagent` (Kan Kip Rel)
> "Yes sir, yes sir! From Jord to Elysium in the shortest time and insured to boot. Your parcels are particularly safe with us! No hassle, no worry! Just a one-time very reasonable shipment fee, convenience fee, regional tax, insurance premium...oh and a pittance just in case we have to pay off the Coalition..."

Cosmic dread: something old or wrong just past the edge of what people can see. Thunder's Edge carries it in
`thesilverflame` (Ix Ianovar, section 3) and in Dame Briar's unease aboard the Seraph.

`bastionagent` (Dame Briar)
> Briar marveled at the sheer size of the Seraph. The technology was incredible. The Icon had truly given them something amazing. Still. Something about it was... off. Sometimes, as she walked the corridors of Revelation at night, she could not help but feel a familiar sense of dread.

Military coldness: guns, orders and results, with no pity in the narration.

`l1z1xcommander` (2RAM)
> The newly integrated network flared to life, and the warships' guns spoke with one voice. The planetary shield flared and died under the concentrated barrage.

Religious fanaticism: faith that welcomes the cost.

`yinagent` (Brother Milor)
> "Brothers..." Milor said, openly weeping as he watched the ships break apart in the sky above. "They must not be forgotten! In Darien's name, we fight to the last!" The crowd roared in support.

Plain human warmth: one person caring about another, or about a place.

`deepwroughtcommander` (Aello)
> The Kieros were joyful and peace-loving - the Hylar reserved and calculating. Aello sought to bridge the gap between them, one verse, one lyric at a time.

The registers are a range to move around in, not boxes to fill. The model and fix entries in sections 4 and 5
are spread across them on purpose.

**The punchline goes in the last line of dialogue.** When someone speaks, the entry is built so that their
last words land the joke or the threat, and nothing follows them:

`veto` (Veto)
> Magmus batted the now charred corpse aside with the back of his golden gauntlet. "The Muaat reject your proposal."

**Named recurring cast, used sparingly.** The same people come back across many cards: Connor, Suffi An,
Harrugh, Magmus, Elder Junn, Ciel, T'esla, Mendosa, Viscount Unlenn, Dart and Tai. A name is there because
that person does something in the scene, never as a tag. Four-card sets (`dh1`..`dh4` Direct Hit,
`mb1`..`mb4` Morale Boost, `mjets1`..`mjets4` Maneuvering Jets) tell one short story across the copies, one
beat per card.

**Openings.** Printed flavour, and leader cards most of all, usually opens on someone speaking or on the
scene. The named character comes in later, sometimes only by a title or a role, sometimes only in the
signature under a quote. The T-0688 Discordant Stars leader map opened on "<Name> verb-ed ..." far more
often than the printed leaders do (counted on 2026-12-17: 51 of our 103 entries, 15 of the 90 printed ones),
and the user noticed it at the checkpoint. The printed leaders open in several ways.

The scene comes first and the leader steps into it:

`muaathero` (Adjudicator Ba'al)
> The star's corona began to boil and writhe, bathing the doomed worlds around it in a terrible glow. Aboard the war sun, Ba'al spread his arms wide. "Behold," he said, "The instrument of your deliverance."

Someone else speaks first, and the leader answers:

`winnuhero` (Mathis Mathinus)
> "You cannot enter," the Custodian shouted, struggling against the Winnu soldiers' grips. "It is forbidden!" Mathinus paused before the doorway to the hidden vault. "We are the children of the Lazax. Nothing of theirs is forbidden to us."

The leader acts and is never named, only seen:

`yssarilagent` (Ssruu)
> The black shadow dropped from the skylight and into the bedroom. The sleeping man did not stir as it plucked the communicator from his wrist and activated it. "This is Governor Singh," the figure said in a voice that was not its own. "On my authority, deactivate the defense grid."

The leader speaks and the only person named is the listener:

`hacancommander` (Gila the Silvertongue)
> "Elder Qanoj. I have heard the Xxcha's work to restore Archon Tau has run short of resources. Perhaps the Emirates may be of some assistance?"

In `keleresagent` (section 3) the leader is "the man" and the only name is Suffi An's, in the signature.
Other printed openings start on an event already under way ("The blast doors exploded inwards" in
`mentakhero`) or on a time hinge that sets up a turn ("Three times, the freetrader ship had flown..." in
`cabalagent`, "Once, Artuno was the head of security..." in `nomadagentartuno`). Opening on the name is
printed usage too ("Berekon strode down the corridor" in `winnuagent`); it reads well when the cards around
it start some other way. Printed lines almost never open by describing a setting or summarising a faction.

Two openings from the T-0688 map, each with a rewrite that keeps every fact and only changes where the line
starts:

`vadenagent` (Yudri Sukhov)
> Yudri Sukhov walked the governor's capital at dusk and counted its lit windows into a small black book. The governor took it as a compliment.

Rewrite, scene first:
> Lights came on across the governor's capital at dusk, one window at a time, and Yudri Sukhov walked beneath them counting each one into a small black book. The governor took it as a compliment.

`tnelisagent` (Davish S'Norri)
> Davish S'Norri looked at the destroyer's flak batteries, then at the fortress below, and asked the gunnery officer whether the guns knew the difference. The officer admitted that they did not.

Rewrite, speech first:
> "Do the guns know the difference?" Davish S'Norri asked, looking from the destroyer's flak batteries to the fortress below. The gunnery officer admitted that they did not.

Either original would be fine on its own. Read in a row, a map where most leaders open on the name and a
verb sounds like one template with the names swapped.

**How official lines end.** On the last spoken words; on a consequence the reader sees ("The fourth time,
the freetrader ship did not return." in `cabalagent`); on a short deflating beat ("Ciel was furious." in
`const_rider`, "Backup had arrived." in `fire_team`, "Magmus hated everything about him." in
`distinguished`). They never end on a moral, a summary of what the scene meant, or a second sentence that
restates the first.

**What the official corpus does less well.** Not every printed line is a model. Thunder's Edge leans on rows
of fragments ("He was the master, the king. There were no limits to Nel's ambition." in `ralnelhero`;
"Life, blood, love, life, fear, fear, fear." in `strategize4`), and some leaders read like encyclopedia
entries (`saaragent`, `hacanagent`). When a printed line is weaker than its neighbours, copy the neighbours.

## 3. The forms

Nearly every official entry uses one of these shapes. Pick the shape before writing the sentence, and pick a
different one from the cards around it when you can. The punchline form below is one form among several, not
the default: many official entries simply stop on the strongest image or fact, with no turn at the end. Vary
the endings across a set as carefully as the openings (section 5, "Empty closer").

### Scene, then the punchline in dialogue

A few sentences of action set up a person and a pressure; the last spoken line turns it.

`winnuagent` (Berekar Berekon)
> Berekon strode down the corridor, imperiously ignoring the nervous yard-master at his side. "But Arbiter," the yard-master yelped. "There's no way I can meet these new quotas." Berekon spared him a withering glance. "You're mistaken. The Emperor has decreed it. That means there is no way that you will not."

`letnevagent` (Viscount Unlenn)
> "The Alliance carrier has struck her colors," the master gunner reported. "Shall we switch fire to their destroyers?" Unlenn smiled cruelly and leaned over his warship's command pulpit. "No. Bring all guns to bear on that carrier. I want it dead."

`coup` (Coup d'Etat)
> Artuno shoved the slug pistol into Huro's face as armored mercenaries stormed into the office. "I'm afraid the station's undergoing a change in management."

`investments` (Manipulate Investments)
> "But my good fellow," the envoy sputtered. "Surely you can't expect me to agree to those prices!" Durruq leaned in close. "Check again. You may find your goods are trading for less than you think."

It works because the reader watches a person under pressure, and the person's own words, not the narrator,
tell us what kind of person they are.

### Overheard single line

One line of speech with no narrator at all. The reader supplies the room.

`exp2` (Expedition)
> "We've lost two companies of scouts to whatever is in those canyons."

`mo3` (Mercenary Outfit)
> "Morse's Marauders are the most affordable soldiers of fortune on-planet. And trust me, you get exactly what you pay for."

`shard` (Shard of the Throne)
> "What power does a broken piece of the Throne of Emperors hold? To me, none. But to everyone else..."

`prophetstears` (The Prophet's Tears)
> "So you're going to drink a vial of murky liquid we found in a stasis vault on a dead world because you think it's the concentrated genetic essence of an entire species' most brilliant minds...and you think *I'm* being irrational?"

It works because the speaker is talking to someone else about something in front of them, so the line
carries a situation as well as a voice.

### In medias res

The entry starts and stops in the middle of an action. No setup, no aftermath.

`decoy` (Decoy Operation)
> Enemy fire lashed the abandoned positions on the ridgeline as Trilossa's flock slipped unseen around their flanks.

`deadly_plot` (Deadly Plot)
> The hooded envoy erupted into a nightmare of black metal, lunging at the shocked diplomats.

`lucky` (Lucky Shot)
> The missile - an insignificant spark against the darkness - struck the hull of the dreadnought. Moments later, the starboard flank erupted in flames.

`waylay` (Waylay)
> The destroyers sprayed fire with their secondary batteries as they advanced. The Mahact dreadnought began to list, fire and atmosphere gushing from a thousand tiny wounds.

It works because the card is played at exactly that instant, and the line freezes it.

### Motto or epitaph

A short inscription: what is carved on the thing, chanted over it, or said of the dead. Fragments are allowed
here and nowhere else.

`firmamentcommander` (Captain Aroz)
> Resolute in the Firmament, the Black Flag flies.

`obsidiancommander` (Aroz Hollow)
> Shattered, tattered, the broken dreams of empire fallen.

`thesilverflame` (The Silver Flame)
> Shen're Ix Ianovar. The flame beyond time and space.

`neuraloop` (Neuraloop)
> Knowledge. Creation. Control. Have a wonderful day.

It works because it is short enough to be engraved, and the best ones (`neuraloop`) carry a turn inside the
inscription itself.

### Log or transmission

A document, a distress call, a machine query. Use it for machine voices, broadcasts and the cut-off signal;
it is rare in the corpus and should stay rare in ours.

`nekroagent` (Nekro Malleon)
> UNIT.MALLEON.QUERY: NEED ORGANIC SUBSTANCES 18.9-75.1 FOR PROJECT SCOUR.
> ORGANIC SUBSTANCES PRESENT IN BIOFORMS CAPTURED DURING COMBAT ACTION 181.9-DXI.
> RENDER CAPTURED BIOFORMS: Y/N?

`lc1` (Lost Crew)
> "Mayday, mayday...this is the free trader *Hrothgar*...losing pressure fast...abandoning ship... Mayday..."

`crimsonhero` (Homesick Phantom)
> "We're picking up heat signatures from over thirty C- and B- class vessels! I think they are Creuss. We - " The transmission ended abruptly, cut off at the source.

`lf1` (Local Fabricators)
> Edict 281: All indigenous production facilities are placed under control of the occupational authorities until further notice.

It works because the format itself is the detail: the bureaucratic edict number, the Y/N prompt, the
transmission that stops mid-word.

### Aside from a named observer

The scene is reported through someone watching it, and the last beat is that person's private reaction or a
dry aside about them.

`distinguished` (Distinguished Councilor)
> Elder Junn was a wonder to behold. He knew the name of every senator, made small talk effortlessly, and commanded attention when he spoke. Magmus hated everything about him.

`xxchahero-te` (Xxekir Grom)
> Grom's harnessing of the council's inter-agency connections to expedite the Xxcha's defense proposal surprised no one. It turned out nearly everyone owed Xxekir Grom a favor.

`mentakcommander` (S'ula Mentarion)
> The Table of Captains appreciates self-reliant military expeditions, but the ships under Captain Mentarion's command make being "self-funded" into an art form.

`keleresagent` (Xander Alexin Victori III)
> "It's honestly incredible, the way that he manages to stretch a couple aurei. To find money where there is none. The man could fund an army at the same cost you or I might get lunch. Terrifying, really."
>  - Suffi An

It works because the praise or the description is undercut by someone who has a stake in it.

### Field note

A plain statement of fact in the voice of a surveyor, an old spacer or a catalogue. This is the exploration
and relic voice, and the one most of our blank kinds borrow.

`cm3` (Core Mine)
> Without the proper machinery, a core mine can be a more hostile environment than a star's corona.

`dv2` (Derelict Vessel)
> Missing for fifty years, the *Errasthua* was found drifting off the Celder Nebula with her drive dead and every crewmember vanished.

`gamma` (Gamma Relay)
> Old spacers would tell stories of a black gateway in the deep space beyond the outer Oort Cloud.

`bookoflatvinia` (Book of Latvinia)
> A collector's item of incalculable value, none have been able to unlock its secrets - assuming its contents aren't just the ravings of a madwoman.

It works when one fact in it is strange or wry ("every crewmember vanished", "the ravings of a madwoman").
A field note without that fact is a tourist brochure.

### Quote with attribution

A line of speech or writing, then the speaker after a spaced hyphen: on a new line (`\n - Suffi An` in the
lore file) or at the end of the text. The signature can be a name from the sources, a name with a title, or a
role.

`keleresagent` (Xander Alexin Victori III)
> "It's honestly incredible, the way that he manages to stretch a couple aurei. To find money where there is none. The man could fund an army at the same cost you or I might get lunch. Terrifying, really."
>  - Suffi An

`call_of_the_void` (Call of the Void, galactic event)
> This place...it is a graveyard. I can't see it, but I can feel it. Souls all around me, yelling, screaming at me to leave. But I can't leave. Not yet. Maybe not ever. There is something here, I know it. I can find what happened here, I can. - Last log of Kel Zin, explorer

Discordant Stars uses the same form on a published card, `morale_boost_ds` (Morale Boost):

> "Drink deep, be hearty! Tomorrow we die!" - Ghemina war song

The signature does work the words cannot do alone: who said it changes what it means. A known commander gives
the line weight and builds the speaker as well as the subject (Suffi An's praise of Xander also tells you about
Suffi An). An anonymous soldier, a war song or an explorer's last log shows how ordinary people live with the
thing. An enemy speaking about a faction says more about both of them than either would say about itself.

Choose the signed quote when the speaker's identity is the point. Choose a third-person scene when the reader
needs to see a body move, a place, or a consequence the speaker could not know, and when the cards around it
are already signed quotes. Never sign with an invented name: use a name from the sources or a plain role
("Hacan route broker", "Letnev gunnery log").

### The leader dossier (use with care)

Some leader cards are a short file on the person. The good ones are made of facts that happen to be
characterful; the weak ones describe a habit in general terms.

`naalucommander` (M'aban)
> First amongst Q'uesh's sorceresses, M'aban has been gifted with radium crystal enhancements, allowing her mind to sing to thousands of Naalu at once.

`solagent` (Evelyn DeLouis)
> Daughter of Supreme Admiral Alastair DeLouis. Lauded for her contribution to the massively successful Centauri campaign. A brilliant tactician possessed by a fierce love for Jord, she is every bit her father's daughter.

Both name a specific enhancement, a specific campaign, a specific father. A dossier that says only that the
leader is patient, stern or devout is the DS failure mode in section 5.

## 4. Per kind

Each kind below lists the forms that fit it, the angles open to it, its typical pitfalls and two model
entries. The forms are a menu, not a rotation: the aim inside every kind is variety. Within one kind, mix the
angles (the effect seen obliquely, a person, the faction, the wider galaxy), the forms (scene, overheard line,
motto, field note, log) and the lengths, so that two cards printed side by side never read like the same
sentence with the nouns swapped. Whether a line touches the mechanic is the writer's choice for that card.

### Published kinds

#### Leader (agent, commander, hero)

Forms: scene with the punchline in dialogue, the leader's own line spoken to somebody, the aside from an
observer, occasionally a dossier of hard facts. Heroes often get the big moment (`muaathero`, `sardakkhero`).

Angles: the leader acting once in a situation like the one the ability creates (an agent helping or selling
to someone, a commander making one call, a hero at the turning point); or the leader seen from outside, in a
moment that has nothing to do with the ability (`solcommander`, `nomadhero`); or one hard fact from their
file (`naalucommander`).

Pitfalls: the leader describing their own personality; the narrator listing their values; the leader's line
addressed to nobody (in the corpus a leader's speech nearly always has a listener: Elder Qanoj in
`hacancommander`, a roaring crowd in `yinagent`).

Openings: printed leader lines usually start on speech or on the scene and bring the leader in later; see
"Openings" in section 2 before opening on the leader's name.

`ghostagent` (Emissary Taivra)
> When the Jol-Nar fleet emerged from their hidden ambush amongst the planet's rings, they found...nothing. The Creuss convoy had simply vanished. All that remained was a message drone for the Hylar commodore from Taivra, regretting that they would not be able to meet in person.

`yssarilcommander` (So Ata)
> As the blockade fleet approached Retillion, the admiral returned to her quarters to find a message chip on her desk. After reading it, her fleet quickly left the system.

`yssarilcommander` never says what was on the chip. Leaving it out is the whole effect.

#### Action card

Forms: in medias res, scene with punchline, overheard line, and the four-copy sequence. Angles: the instant
the card is played (the shot, the vote, the retreat order), or a moment from the same corner of the galaxy
that only rhymes with it (`ghost_ship`, `confusing`).

Pitfalls: explaining the trick after showing it; a moral at the end; four copies of one card that say the
same thing four ways instead of telling one short story in four beats.

`ghost_squad` (Ghost Squad)
> The L1 advance team was expecting to find the outpost abandoned. What they found - unfortunately for them - was Connor.

`bunker` (Bunker)
> Elder Junn crossed his arms and steadied his breathing. The bombs could not reach them, not this far down. At least, that is what the soldiers had told him.

#### Relic

Forms: field note on the object's legend, motto or inscription, an overheard line from someone holding it,
the moment it is first used (`thalnos`, `lightrailordnance`).

The reader should feel the object's age and danger. Relics are the one kind where a sentence of history is
welcome, provided it ends on something strange.

Pitfalls: a list of powers; "ancient and mysterious" without one fact that makes it so.

`codex` (The Codex)
> No single tome could contain the collected knowledge of millennia of rulers. Thus, the last Emperor built a massive cruiser, its holds bulging with crystal info-matrices. It roams the outer reaches of the Mecatol system, awaiting a summons that will never come.

`heartofixth` (Heart of Ixth)
> "It should be impossible." Feng glanced sidelong at his compatriot. The Thundarian merely stared ahead, as if he did not hear. Feng snorted. "One day I mean to know the source of this so-called power of yours."

#### Exploration

Forms: field note, overheard line from a survey team, distress call or edict. The reader should see what the
explorers found on that world, through the eyes of whoever found it.

Pitfalls: describing the planet without an observer; a find that is merely "valuable".

`fb4` (Functioning Base)
> "Yes commander, the base appears completely abandoned. No sign of what happened to the garrison."

`mirage` (Mirage)
> The star wasn't supposed to have a habitable planet, but one lay directly in the cruiser's path. And a cloud of starfighters was rising from the world's surface to greet it.

#### Galactic event (Thunder's Edge)

These are longer and set the mood of a whole game. They are not in our lore maps, but they are part of the
official corpus and show both the best and the worst of the Thunder's Edge voice.

Worth copying, `hidden_agenda` (Hidden Agenda):
> The speaker motioned dismissively as she spoke "...and so forth." Absolute silence filled the hall as the stunned councilors tried to process what had just happened.

Worth copying, `stellar_atomics` (Stellar Atomics):
> Light blossomed on the planet's surface, a silent, almost peaceful procession of red-orange glow across the planet's northern hemisphere. Viktor grimaced. This was extreme, even for the Baron.

Not worth copying, `age_fighters` (Age of Fighters):
> The two fighters shot past the flagging cruiser, reflective hulls blazing a crisp blue, a mirror of the icy halo that served as the duel's stage. Neck and neck, dipping and diving amongst the rings. They were enemies. Lovers. Killers. Creators. Their connection was beyond definition. It transcended the grit and desperation of war and attained something divine.

The first two end on a flat human reaction to something enormous. `age_fighters` stacks fragments and then
explains that the moment was transcendent; the reader is told what to feel instead of being shown something.
`cowabunga` (Conventions of War Abandoned) has the same problem with its repeated "stillness".

#### The variant tier

Black Spectrum mostly reprints official text: Direct Hit 1 to 4, Confusing Legal Text, Ghost Squad, Hack
Election and most of its relics and explorations are the printed lines, sometimes with small changes (the
*Van Hague* for the *Van Hauge*, plain `I'm` instead of `*I'm*`). `bsp_prophetstears` is a good line because
it is the official one; the joke survives even without the italics. Its own additions are short and sound
right, for example `bsp_special_session` (Special Session):

> "What is it that you seek?" Kadryn asked the Council. "You yourselves cannot even say."

Absol also reprints most official relics. Its own relic texts are mixed. Good, `absol_shardofthethrone2`:

> *Qanoj watched the light reflect off of the shard and dance about his chambers.  It was such a pretty thing.  And yet, so many had died for it.*

Good, `absol_syncretone`:

> *One of many Guild secrets involves a tiny object known as the Syncretone.  Connor had heard the damn thing referred to by the Yssaril as 'innocuous' so many times now that he was absolutely positive it must be his by day's end.*

Weak, `absol_plenaryorbital`:

> *To many, the ring represented hope - a testament to the preseverance of the Gashlai.  To Magmus, it represented waste.  Extravagance.  Foolishness.  He sneered.*

Weak, `absol_luxarchtreatise`:

> *Written thousands of years before the fall of the Lazax, the Luxarch Treatsie contained detailed analyses of the Lazax's greatest victories.  With the return of the Mahact, it was imperative that the document be found.*

The Qanoj and Connor lines put one person in front of the object and give them a reaction with a turn in it.
The Plenary Orbital line spells out its contrast and then piles up fragments; the Luxarch Treatise line is
exposition that ends on "it was imperative". Absol's texts also carry typos (Treatsie, preseverance); never
copy them.

The Discordant Stars action cards (`assets/data/action_cards/uncharted_space.json`) are the closest published
model for our DS lore, and they are uneven. Good:

`psionic_hammer` (Neural Hammer)
> The Cymiaen locked eyes with the diplomat. It didn't move again until the screams had stopped.

`illusory_duplication_ds` (Illusory Duplication)
> Sensors indicated only one Mortheus ship; it remained unclear which of the visible dozen it actually was.

`escape_clause` (Escape Clause)
> “What do you mean?” The Vaden smiled, baring rows upon rows of teeth. “You read the contract, right?”

Weak:

`arbitrage` (Arbitrage)
> The Sovereignty's Corporations have mastered the art of using money to make money.

`forbidden_knowledge` (Forbidden Knowledge)
> The Zealots knew many secrets long forgotten.

`free_trade_network` (Free Trade Initiative)
> Celdauri trade ports were a sight to behold, boasting goods from across the known galaxy.

The good ones each have one physical thing (locked eyes, a dozen visible ships, rows of teeth) and an
ending that turns. The weak ones are summaries: a faction "has mastered" something, "knew many secrets", is
"a sight to behold". Nobody is in the scene and nothing happens.

### Kinds the printed game leaves blank

None of these kinds has printed flavour, so every entry is ours. Each borrows printed forms. The "current"
entry is from our lore files and already works; the two "model" entries were written for this guide and
checked against the card text in `assets/`. Several models touch the effect because that is the easiest
angle to check; a real set should also have plenty of lines that look elsewhere, at the people, the faction
or the place. The models are also spread across the registers of section 2 (dread, cold, zeal, warmth, wit)
on purpose; a real set should be too.

#### Technology

Borrows the action-card moment of use (the first time the technology works, seen from the deck or the yard)
or the field note (what the crews call it, what it cost, who hates it). Show its result on a ship or a crew
rather than explain how the machine works.

Pitfalls: an engineering paragraph about how the device functions; "advanced" or "revolutionary" in place
of a result.

Current, `gd` (Gravity Drive):
> Space folded ten kilometers ahead, dragging the cruiser forward in a bone-rattling lurch.

Model, Sarween Tools (production costs 1 less):
> The yard boss fed the offcuts from the last hull back into the hopper and nodded at the screen. "Same cruiser, less steel," he said. "Don't tell the brass, or they'll want it cheaper again."

Model, Plasma Scoring (one more die for BOMBARDMENT or SPACE CANNON):
> The gunnery chief let the barrel glow white and fired again before the first shell had landed. Down on the surface, the bunker commander had been counting on the pause.

#### Faction ability

Borrows the overheard line, the aside or the motto: the faction's habit caught once, in a single situation,
or something the faction says about itself to outsiders. The reader recognises the faction from what someone
does or says, without being told what the faction is like.

Pitfalls: a summary of the faction's culture; a motto that could belong to any faction.

Current, `imperia` (Imperia, Mahact):
> Kneel, and a Gene-Sorcerer might spare your house. Refuse, and your own admirals will turn your guns against you.

Model, Munitions Reserves (Letnev; spend trade goods to re-roll in space combat):
> The first salvo missed. Viscount Unlenn did not look up from the casualty lists. "Again," he said, and the quartermaster wrote the price of the shells in the column beside the names.

Model, Stall Tactics (Yssaril; discard an action card as an action):
> The Yssaril envoy requested a recess, then a second recess, then a ruling on whether the recess had been in order. By the time the chamber reconvened, nobody could remember who had been winning.

#### Breakthrough

Borrows the relic voice (a thing unveiled for the first time) or in medias res. A breakthrough is a faction
reaching something new: the moment it becomes real, or what the faction's own people make of it.

Pitfalls: a manifesto; a list of what the breakthrough enables.

Current, `l1z1xbt` (Fealty Uplink):
> One burst of red carrier-code locked every helm in the squadron to the flagship.

Model, Archon's Gift (Xxcha; spend influence as resources and resources as influence):
> Elder Qanoj never asked a colony how it meant to repay him. He asked about the harvest, and the river, and whether the new well had held.

Model, Vaults of the Heir (Mahact; purge a technology to gain a relic):
> The Gene-Sorcerer fed the schematic into the vault lock and watched it burn. The door accepted the price and opened onto something far older than the knowledge it had cost.

#### Promissory note

Borrows the handover scene or the giver's line: the moment one player puts the note in another's hand, or
what the giver says when they do. The debt between two people is the usual angle; the giving faction's
manners are another.

Pitfalls: describing the note's effect as a ceremony; a line from nobody to nobody.

Current, `gift` (Gift of Prescience, Naalu):
> The Naalu courier placed a small crystal shard on the admiral's map table before the fleet had even broken orbit. "Your enemy will sstrike the northern flank at the third bell," she whispered. "Move firsst."

Model, Ceasefire (the holder stops the giver moving into a system, then returns the card):
> The envoy set the folded flag on the table between them. "If my fleet ever comes for one of yours, show them this and they will turn back," he said. "Once. After that, I'll want it returned."

Model, Trade Agreement (the giver hands over their commodities when they replenish):
> The first load went across at the end of the harvest, carried crate by crate by both dock crews. They had argued over the terms for a year. That night they ate at one table.

#### Unit

Borrows the field note or the crew's own motto: what the people who fly it, fight beside it or face it say
about it, or one scene aboard it. The reader learns how the unit feels to be near.

Pitfalls: a spec sheet; restating the unit's abilities as prose ("its sustain damage armor").

Current, `keleres_mech` (Omniopiares):
> An Omniopiares walker standing at a starport gate speaks with the Council's authority, even if the pilot inside hasn't been paid in three months.

Model, Dreadnought:
> "She'll take one for the fleet," the dreadnought crews say, "and then she'll take it personally."

Model, Fighter:
> Fighter pilots are rotated off the line once they have survived a fortnight. Hardly anyone has.

#### Agenda

Borrows the council action cards (Ciel, Elder Junn, the riders): the chamber at the moment of the vote or
just after it, or the law's consequence far from the chamber. Show how the decision lands on someone.

Pitfalls: summarising the law; restating the vote outcome in rules words.

Current, `censure` (Political Censure):
> His microphone clicked dead, and the delegations beside him slipped away to other benches.

Model, Minister of War (the owner may later take an additional action):
> The new minister read the appointment, folded it, and left the chamber before the applause had ended. The fleets had their orders by the time she reached the corridor.

Model, Mutiny (those who vote for it gain or lose a point together):
> The vote to unseat the old order was public, and the clerks wrote down every name. Whichever way it went, half the chamber had just bet their careers on it.

#### Public objective

Borrows the aside from an observer: what the galaxy notices once someone has done it, or one scene on the
way there. One reaction shows the scale of the achievement better than a list of deeds.

Pitfalls: a triumphal speech; a list of three accomplishments.

Current, `deep_space` (Explore Deep Space):
> Nothing out here is worth naming or taxing. Picket ships sit in the dark with their engines cold, listening.

Model, Expand Borders (control planets in non-home systems):
> "Every world we settle is one more place where our children will be born under an open sky."
>  - colonial recruitment broadcast

Model, Negotiate Trade Routes (spend trade goods):
> The convoy pilot had flown the new route so many times that she had named the stars along it after the crew who used to fly it with her.

#### Secret objective

Borrows the overheard line or the private log: the thing a player would never say in the council chamber.
The reader overhears something they were not meant to.

Pitfalls: announcing the secret aim in the narrator's voice; heroic framing of something cynical.

Current, `dhw` (Destroy Heretical Works):
> "Into the smelter," the Yin brother ordered as the pre-Lazax shards hissed against the molten slag. "We do not build the future on Mahact bone."

Model, Become a Martyr (lose control of a planet in a home system):
> When the enemy landers came down over the capital, the faithful put on their festival robes and lined the processional way, singing.

Model, Spark a Rebellion (win a combat against the player with the most points):
> "Everyone bows to the frontrunner," the admiral said, checking her firing solutions. "I just want to see whether they bleed."

#### Plot (Firmament)

Borrows the transmission (the handler's order) or in medias res: the plot taking hold inside the puppeted
player's own house, or the Firmament's handlers at work. The floor moves under the victim.

Pitfalls: naming the plot's mechanic; villain monologues.

Current, `seethe` (Seethe):
> A forged promotion docket, a whispered slight, and soon rival captains watched each other instead of the border.

Model, Siphon (the Firmament gains trade goods when the puppeted player gains commodities):
> Every ledger on the planet balanced. The ration lines still grew longer each week, and nobody could find where the grain had gone.

Model, Assail (the Firmament rolls better against the puppeted player):
> The enemy gunners had trained on the same simulators as the Firmament pilots. Nobody had told them who wrote the simulators.

#### Attachment

Borrows the field note of an exploration card: what the survey team found on the planet, or who lives
around it now. The reader pictures the place.

Pitfalls: describing the bonus ("a world rich in influence"); generic grandeur.

Current, `lazaxsurvivors` (Lazax Survivors):
> Deep beneath the collapsed foundations of an imperial archive, a handful of ancient Lazax still keep the old court calendar, their pale hands steady on the brass astrolabe.

Model, Paradise World (the planet's influence increases):
> Diplomats who winter here come back to the Council tanned and agreeable, and the delegations who were not invited have started to notice.

Model, Tomb of Emphidia (a holder of the Crown of Emphidia can score it here):
> The survey team left the tomb's seal intact and filed a report with one line underlined: the lock had a space shaped for a crown.

#### Feature (anomalies, wormholes, map tokens)

Borrows the old spacer's tale (`gamma`) or the field note: what it is like to fly into it, from someone
who did, or what people tell each other about it in port.

Pitfalls: physics lectures; restating movement rules as numbers.

Current, `gravityrift` (Gravity Rift):
> Black vacuum twists the starlight around the vortex rim. Ride the outer shear at full burn and a cruiser clears an extra sector; slip a degree inward and the keel snaps.

Model, Nebula (the defender fights with an advantage inside it):
> Inside the cloud, a captain fights the ship in front of her and the dust in her sensors. The defenders have had years to learn where the dust thins; the attacker has had minutes.

Model, Supernova (no ship moves through it):
> No charted route runs through the star. The routes that used to are the reason the charts were redrawn.

#### System

This covers three sets of tiles: the official systems (`assets/systems/<number>.json`), the Discordant Stars
faction home systems (source `ds`, `assets/systems/d01.json` onward, for example `d01` Rhune for the Veldyr)
and the Uncharted Space systems (source `uncharted_space`, `assets/systems/d100.json` onward, for example
`d104` Domna, `d118` an empty system, `d119` the Beta Nebula). The facts differ by set: an official tile has
`factionLore.ts` and the planet cards; a Discordant Stars home system has its faction's entry in
`dsFactionLore.ts`; an Uncharted Space tile has only what its asset shows (its name, planets, wormholes,
anomalies and any legendary planet ability), so its lore stays with what a passing ship would see and never
invents a history or an owner.

Borrows the exploration field note: one thing a passing ship would notice, or one story told about the place.
The reader should be able to tell this system from the next one. A home system can also take the motto form
or a line from the people who live there.

Pitfalls: describing two planets in two unrelated clauses; "busy trade lanes" that could be anywhere; every
system entry opening on a description of its sky.

Current, `34` (Centauri/Gral, official):
> Old Twilight Wars treaty monuments still stand above Centauri, looking out toward the modest vehicle foundries of Gral. Historians come for the monuments, quartermasters for the vehicles.

Current, `d121` (Asteroid Rift, Uncharted Space):
> Iron slabs tumble through a shear that bends their paths with every pass. Pilots thread the outer belt when they have to and take the long way around when they can.

Model, an empty system:
> Nothing orbits here. Ships crossing the system run every light they have, and crews who have made the crossing before keep the cabin doors open.

Model, an asteroid field:
> Prospectors claim every rock in the field by painting their mark on it. The paint lasts longer than most of the prospectors.

Model, `d01` Rhune (Discordant Stars, Veldyr home; storms, auroras and the galaxy's reserve currency in `dsFactionLore.ts`):
> At night the whole of Rhune goes up onto the roofs to watch rivers of light flow across the sky, and the trading floors stay silent until it goes dark again. Only the districts nearest the surface storms keep their shutters down.

#### Planet

Covers official planets, Discordant Stars planets (source `ds`, mostly faction home worlds) and Uncharted
Space planets (source `uncharted_space`, for example Domna, Echo, Prism, Silence). Borrows the exploration
voice: the surveyor's note or the overheard line from a landing party. Use the planet card as the facts
(trait, values, specialty, legendary ability) and, for a Discordant Stars home world, the faction's entry in
`dsFactionLore.ts`. Never give a planet a history, an owner or an institution the assets and faction lore do
not.

Pitfalls: brochure language ("a world of breathtaking contrasts"); listing every trait; turning a legendary
ability into a paragraph of how it works.

Current, `kraag` (Kraag, official):
> A heavily irradiated world known only for its dust mines. Recently, a massive "tomb" of dormant Titans was discovered in the southern hemisphere.

Model, Abyz (official; hazardous, rich in resources, no influence):
> The survey drone came back from Abyz with its casing etched raw and a hold full of samples worth more than the drone.

Model, Wellon (official; industrial, cybernetic specialty):
> The factory lights on Wellon have burned for so long that the birds nest under them and sing at the wrong hour.

Model, Echo (Uncharted Space; hazardous, legendary Bi-Phasic Generators place a frontier token in an empty system):
> Echo answers every hail twice. Survey crews have learned to listen to the second answer, because it comes from somewhere nobody has charted yet.

#### DS tokens (Glory, Core, Wound, Sigil and the like)

Borrows the motto or the field note, told from the faction's side. A token marks the board, so the reader
should see the mark being made and what it means to the people who made it.

Pitfalls: two sentences that describe the same marker twice; poetic grammar ("skalds reading the ground like
a hall argument").

Current, `gledge_core` (Core, Gledge Union):
> Gledge crews drive the core marker into claimed soil at dawn, and surveyors thereafter read that ground as spoken for, whatever the charts promised.

Model, Glory (Kjalengard; placed after a won combat):
> No skald will sing of a battle until its bronze marker is set. Rival captains have learned to dread the sight of a Kjalengard engineer with a spade.

Model, Core (Gledge; a core placed on a planet pays out trade goods):
> Nobody holds a ceremony when the core goes in. Within a week the claim is paying, and every month after that the planet is a little lighter than it was.

## 5. Anti-patterns

Every quote below is verbatim from `frontend/src/entities/lore/dsCardLore.ts`. Each comes with what is wrong
and a rewrite that does not contradict the card (`assets/data/leaders/ds.json`) or the faction lore
(`dsFactionLore.ts`). The card effect is given next to each fix so a reviewer can check it. Most fixes happen
to touch the effect because that makes them easy to check; `kortaliagent` and `nokarhero` look elsewhere
(a motto, an overheard line about a person), which is just as valid. In a real rewrite the set should be
more varied than this section. The rewrites show the direction; the rewrite tickets may do better.

### Proper-noun stuffing, two sentences circling one trait

The entry names the leader, the home world, the faction and an institution, then spends a second sentence
restating the first in different words. Nobody does anything.

`freesystemscommander` (President Cyhn)
> Border alarms find President Cyhn awake on Hope's Heart, voting already taking shape in her mind while blockades gather. Cyhn leads the Compact with democratic stubbornness, Hope's Heart behind her like a held breath.

Wrong: Cyhn three times, Hope's Heart twice, and both sentences say "she is a determined democrat under
siege". "Like a held breath" is decoration.

Fix (card: after you gain a non-home planet, produce a ship there):
> The new member world had voted to join the Compact an hour before. President Cyhn was already in its orbital yard, asking the foreman how soon he could lay a keel. "Tonight, if you sign," he said. She had brought her own pen.

`khraskcommander` (Hkot Tokal)
> Falling crystal sings around Hkot Tokal whenever grove worlds stand surety for threatened kin across Khrask skies. Tokal gathers outer shell from distant skies, and towns feel steadier knowing such old patience stands among them.

Wrong: "skies" twice, "grove worlds stand surety for threatened kin" means nothing a reader can picture, and
the second sentence is a second, unrelated portrait.

Fix (card: one more infantry joins the invasion; a newly formed Khrask gathers its first shell from the world it lands on):
> Before each landing, Hkot Tokal sang over the youngest crystal in the hold until it woke. "You came here empty," the druid told it. "Go down and gather your first stone."

`kortalihero` (Queen Nadalia)
> Queen Nadalia presides over Kortali faith where death counts as deliverance rather than loss among the Tribunal, fallen devotion transformed into knights reborn under Queens' law while Kritarchy holds souls accountable.

Wrong: one sentence of doctrine with five proper nouns (Nadalia, Kortali, Tribunal, Queens, Kritarchy) and
no event. "Fallen devotion transformed into knights" is not grammatical English.

Fix (card: take the loser's relic after a won combat; the Queens' will reaches people through their servants):
> The defeated captain offered his sidearm. The Justicar walked past it and lifted the reliquary from his shrine instead. "Queen Nadalia does not want your life," she said. "Only what you were keeping from her."

`mortheushero` (Bayan)
> Deep Magenta belongs to Bayan, whose messages from the Veil arrive cryptic, rare and difficult to decipher past cataclysm and wrong-angled stars. Bayan speaks defiance patiently from shimmering home clouds over Mortheus space.

Wrong: a stack of faction-lore phrases (cryptic, rare and difficult to decipher; wrong-angled stars;
shimmering clouds) copied into two sentences that both say "Bayan is mysterious". "Speaks defiance patiently"
is an abstraction.

Fix (card: one chosen ship in each system gets a copy from reinforcements):
> Between one sweep of the picket's scope and the next, one ship in every Mortheus formation had a twin, flying beside it like a hull and its reflection. The Veil sent a single message, in magenta and nothing else: TWO BY TWO.

### The same idea said twice in one entry

The narrator states the leader's idea, then the leader says it again in quotation marks.

`nokaragent` (Sal Sparrow)
> Sal Sparrow sailed the rim lanes buying trouble cheap and selling escape dear as a privateer: "I buy trouble cheap and sell escape dear, and patience keeps my gangs from turning on their fellows when loot, pride or boredom makes patience thin."

Wrong: "buying trouble cheap and selling escape dear" twice, word for word, and "patience" twice inside one
quote. Nobody talks like the second half.

Fix (card: give another player a destroyer, then trade with them):
> "One destroyer, crewed, fuelled and already in your system," Sal Sparrow said over the open channel. "I'll take payment now, Admiral. My prices go up once the shooting starts."

`khraskagent` (Udosh B'rtul)
> Groves on Bohl-Duhr rustled after rain while Udosh B'rtul listened for harmony among crystal shells and young growth. "Listen for harmony after the rain has passed, and tend the young growth as patiently as the shells," B'rtul murmured.

Wrong: the quote repeats the narration (harmony, rain, young growth, shells). B'rtul murmurs to nobody.

Fix (card: spend a planet's resources as influence):
> The envoy had no favours left to call in. Udosh B'rtul set a basket of fruit from the envoy's own colony on the council table. "Let them taste it," the grove tender said. "A world that grows this much should have a say."

`olradinagent` (Baggil Wildpaw)
> In commune workshops on Quarkyo's World, where refinery scars date from old masters, Baggil Wildpaw talked surplus into shared stores. "Argue it out over stew, with the music playing, and the surplus ends up in shared stores," Wildpaw told the commune.

Wrong: "surplus" and "shared stores" twice; the quote explains the scene we were just shown.

Fix (card: exhaust one planet, ready another of a different trait):
> The mining town had nothing left to give this season. Baggil Wildpaw circled a commune two systems over on the map. "They've got a harvest and no buyers," he said. "Write it down as a loan. Communes always pay back."

### A character reciting their own personality

The leader speaks a sentence that only a narrator would say about them. People do not describe their own
temperament to strangers.

`kyroagent` (Tox)
> Fever cultures steamed around Tox, far from Poh's temple spires, tended like orchards in Sodality enclaves. "I breed transformation the way gardeners breed orchards, and I stay serene among symptoms outsiders find horrifying," Tox murmured.

Wrong: Tox announces that she is serene and that outsiders find her horrifying. "Orchards" twice, and the
"the way" simile on top.

Fix (card: after a lost or drawn ground combat, the loser replenishes commodities and Tox gains infantry):
> The beaten garrison woke in clean cots with fresh supplies stacked by the door. Nobody remembered agreeing to the injections. A week later, a dozen of them turned up on Rothold, smiling, asking where Tox wanted them to stand.

`lizhoagent` (Vasra Ivo)
> "I notice commas before crowds, and I plant delays, rumours and gifts dated by the night sky. Rival houses ruin themselves politely enough inside Empress Khaz-Rin's web."

Wrong: a résumé in the first person, built from the faction lore's examples (the comma, the delays, the
dated painting) with no scene.

Fix (card: place two fighters at the end of a turn):
> "Your carrier logged two more fighters than it launched," Vasra Ivo told the admiral. "I would not correct the record. That clerical error took me a month to arrange."

`kortaliagent` (Queen Lucreia)
> "Mercy comes through judgement or it is not mercy at all. Severity kept beside forgiveness makes the verdict clean, and cleaner than indulgence."

Wrong: an aphorism that circles one word (mercy, judgement, verdict, clean, cleaner) and says nothing a
reader can see.

Fix (card: take a random relic fragment after a won ground combat; written as an inscription, the motto form):
> Cut above the door of every Kortali court, in Queen Lucreia's name: *What judgement takes is not stolen.*

`kjalengardagent` (Merkismathr Asvand)
> "We treasure honest exchange the way chief skalds treasure clean fights. Insulting offers get paid with silence, and trade horns sound fair warning before our ships reach stranger ports."

Wrong: a code of conduct read aloud, opening on a "the way" simile.

Fix (card: move a Glory token to a battle; the active player gains commodities per neighbour; the Kjalengard announce their battles in advance):
> Asvand broadcast the time and place of the battle to every neighbouring system. By the time the lines formed, the neighbours had sent fuel, food and a great many paying spectators.

`nokarhero` (Starsails)
> "Peace pays the rim better than war does. Fleets keep flying, and rumours of outside backing can wash past me all day."

Wrong: Starsails answers a question nobody asked (the faction lore's rumours about his backers) and states
his own outlook.

Fix (card: every planet you control can build ships this round; this fix is an overheard line about the man, not the mechanic):
> "Starsails never threatens anybody," the dock boss said. "He just mentions what the last dock was paid."

### The "X the way Y" simile tic

A comparison of the form "does X the way Y does Z" or "like Y", used out of habit. It adds a second picture
that competes with the first and usually makes the sentence harder to read.

`gledgecommander` (Voldun)
> Voldun told his crews over forge smoke: "Angle the hull the way you angle a drill against stone, and stubborn ground will give way at last." Heat-tempered hulls hold equity in the Union wherever miners persist.

Wrong: the simile drives the quote; the closing sentence ("hold equity in the Union wherever miners
persist") has no meaning.

Fix (card: more PRODUCTION for each space dock):
> Voldun ordered every Union dock to run its lines in the same shift. "One dock builds a ship," he told the foremen. "All of them together build a fleet. Now sing louder."

`gledgeagent` (Durran)
> Pithead lamps flare for Durran as crews march to gravitic drills with propaganda songs loud in the dust of a Union claim. Durran treats fresh ground the way contractors treat payday, clear it, dig it, celebrate later.

Wrong: two halves about two different things (a mining march, then a simile about payday), joined by a
comma splice and a list.

Fix (card: +3 PRODUCTION for another player):
> Durran's crew marched onto the client's slipways singing a Union work song, and the dock turned out more hulls in one shift than its own foreman had promised for the week. "Pay us at the end," Durran said. "Everybody does."

`rohdhnaagent` (Rond Bri'ay)
> Rond Bri'ay adjusted armour plating on Prind the way childhood tinkering taught him: "Make small corrections, and they carry galaxy-wide consequences when the docks themselves are built to fight back."

Wrong: the simile announces his backstory, then he recites a principle.

Fix (card: gain a command token when producing; Bri'ay's talent is small adjustments):
> Rond Bri'ay walked the client's production floor with a torque wrench in his pocket. When the new cruiser rolled out, the admiral's staff found an empty afternoon in their schedule that nobody could account for.

`kjalengardcommander` (Sdallari Tvungovot)
> Banner smoke rises behind Sdallari Tvungovot, whose strike forces emerge from asteroid fields carved clean through in Kjalengard fashion. Tvungovot plans battles like meals, courses arranged and timing honoured, nothing won by accident.

Wrong: "plans battles like meals" lifts the faction lore's five-course image into a simile and then lists
it.

Fix (card: unit upgrades count as prerequisites for research; a published DS card refers to Tvungovot as "they"):
> Every unit upgrade the Kjalengard field ends up in a song, and Sdallari Tvungovot reads the songs before the schematics. "The skalds noticed what the engineers missed," they said, and sent the verse to the yards.

### Broken grammar and headline-ese

Articles and verbs dropped to cram in more facts, or word order bent until the sentence reads like a
newspaper headline.

`olradincommander` (Knak Halfear)
> Knak Halfear negotiates like somebody who sabotaged ore crushers before breakfast and apologised never over Sanctuary basins, and grizzled patience hides militia training behind Halfear's grin while communes listen warily across frozen ground.

Wrong: "apologised never" is not English; the sentence runs on through three clauses. It also gets the facts
wrong: in `dsFactionLore.ts` the worker who sabotaged the ore crushers is Typp Half-Ear, not Knak Halfear.

Fix (card: when you pass, exhaust a planet for trade goods):
> Knak Halfear brings one page from the old refinery ledgers to every negotiation: the page where the overseers wrote down dead workers as routine losses. He has never had to take it out of his coat.

`rohdhnahero` (Roh'Vhin Dhna mk4)
> Roh'Vhin Dhna mk4 arrives suspiciously soon after predecessor loss aboard pirate-raided trade vessels over Prind lanes, and the Ruthless Executive redirects Roh'Dhna toward acquisition, sales droids masking refitted war foundries behind contracts.

Wrong: "after predecessor loss aboard pirate-raided trade vessels" is headline grammar; the entry is a
summary of the faction lore's last two paragraphs.

Fix (card: build with anyone's PRODUCTION in the system):
> The dock crew heard their own foundry start up in the middle of the night shift. Nobody had given an order. By morning every hull on the slip carried a Roh'Dhna serial number, and the control room no longer opened for them.

`mirvedacommander` (Assault Machina)
> Shields hum along Assault Machina as mobile batteries roll between Mirveda worlds under Curator orders from Bastion orbit. Response arrives formatted, calm and perfectly managed so citizens never lay down lives in space.

Wrong: "Response arrives formatted" has no subject anyone can picture; "so citizens never lay down lives in
space" is a faction-lore fact bolted on with "so".

Fix (card: transported infantry become fighters; SPACE CANNON into adjacent systems):
> The transports left Bastion with no soldiers aboard, only drones folded into the troop racks. Two systems away, a Mirveda gun battery was already tracking the enemy fleet. "Please remain calm," it broadcast. "You are being protected."

### Fake attribution

A quote is credited to a crowd ("the court says of her") so the narrator can praise the character without
anyone in the scene doing it.

`lizhohero` (Khaz-Rin Li-Zho)
> Inside Empress Khaz-Rin Li-Zho's court, reputations can be dismantled without a raised voice while rival nobles admire her and fear her. "Admire her if you like. Fear her anyway, all of you," the court says of her.

Wrong: a court cannot speak a line, and "admire her and fear her" is said twice.

Fix (card: place traps, then fighters at every trapped world):
> The enemy admiral had spent a month clearing Li-Zho snares from his worlds. The Empress sent him a letter praising his diligence. It arrived on the same morning as her fighters, which were waiting over every snare he had missed.

### Empty closer

A short last sentence that only comments on the scene, winks at the reader, restates what came before or tags
the faction. The user rejected the LORE-1 endings of this kind on 2026-12-19. Three from
`frontend/src/entities/lore/dsCardLore.ts`:

`lanefir_mech` (Troubadour) ends on "The walker stood up." The fragment burning in the Troubadour's chest is
the image the entry already has; the last sentence adds only a beat the reader can picture without it.

`corporate_entity` (Corporate Entity) ends on "Dividends, first." The notice on the embassy door has already
made the joke; the tag is the narrator's wink.

`fortune_seekers` (Fortune Seekers) ends on "Billing it as a survey." The agent's report of finding nothing
already carries the scene; the closing line only tells the reader how to feel about him.

Official short endings carry something the scene has not shown yet: a fact, a consequence or a character's own
words (`const_rider`: "Ciel was furious."; `fire_team`: "Backup had arrived."; `distinguished`: "Magmus hated
everything about him."; `veto`: "The Muaat reject your proposal."). A punchline stays when it adds something
the scene has not shown yet; it is cut when it only tells the reader how to feel about what they just read.
Punchline endings must not become the house shape either: read the set and vary the endings.

## 6. Per-entry checklist

A writer answers these before handing an entry over, and a reviewer answers them again. Most can be answered
from the entry alone. Questions 7 and 10 need the card text in `assets/` and the faction lore at hand, and
questions 9 and 13 need the entries around it in the lore file. Any "no" sends the entry back.

1. Could this line sit on a printed card next to `winnuagent` or `decoy` without standing out?
2. Is there one thing in it I can picture: an object, a gesture, a ship, a place?
3. Does it show a moment, rather than describe a character, a faction or a philosophy?
4. Does every sentence say something the other sentences do not?
5. If someone speaks, would a person say these words aloud to someone else in that scene?
6. Is every proper noun earning its place, so that the line would lose something without it?
7. Does every name, world and institution come from the card, `factionLore.ts`, `dsFactionLore.ts` or the
   assets?
8. Does it end on its strongest beat, with nothing after it that explains or restates, and if it ends on a
   short punchline, does that line add a fact, a consequence or a character's words, rather than comment on
   the scene?
9. Read next to the entries around it in the file, does it sound like its own card rather than the same
   template as its neighbours (another form, voice, register, length or angle)?
10. Is it free of anything the card text or the faction lore contradicts, and free of rules words if it
    touches the effect at all?
11. Is every sentence whole English, with its articles and verbs where they belong?
12. If there is a comparison ("like", "the way"), does it show something a plain sentence could not?
13. Would this opening sit among the printed openings of the same kind, or does it start with the name like
    its neighbours do?

## 7. Process for rewrite tickets

1. Read the facts first: the card text in `assets/`, the faction's entry in `factionLore.ts` or
   `dsFactionLore.ts`, and the official neighbours of the same kind (the published leaders of other
   factions, the printed action cards). Note the one fact you want the entry to turn on.
2. Choose the angle (the effect seen obliquely, a person, the faction, the galaxy), the register from
   section 2 and the form from section 3 before writing a word, and decide who is in the scene. Look at the entries already written
   around it and pick something they are not.
3. Write the entry.
4. Read it aloud. Anything you stumble over or would not say to a friend gets rewritten.
5. Run the `humanizer` pass on it (`.agents/skills/humanizer`) under its "Pax Magnifica Lore Mode (TI4)"
   section, which lists the devices the printed cards use on purpose and defers to this guide.
6. Cut whatever survives only as decoration: the second adjective, the second place name, the closing clause
   that explains the scene.
7. Put the entry between two official neighbours of the same kind and read all three. If yours is the one
   that sounds weaker or out of place, go back to step 3. Then read it among our own entries of the same
   kind; if it shares their shape, change one of them.
8. Answer the checklist in section 6.
9. For a ticket that rewrites a whole map (the LORE-1 tickets T-0689..T-0695, now closed), read the map top
   to bottom once more when every entry is done, looking only at how each entry opens. Where a run of entries
   starts the same way (the name and a verb, "Every ...", "When ...", a quoted line), rewrite some of them so
   the openings vary the way the printed ones do ("Openings" in section 2).

LORE-1 is closed. T-0694 and T-0695 were cancelled by the user on 2026-12-19, and the official-game rewrites of
T-0691..T-0693 were rejected. No ticket rewrites official-game entries in bulk unless the user asks for it.

Every lore ticket also follows these rules (user decisions 2026-12-17 and 2026-12-19):

- User sample gate. Every lore ticket first writes about 10 entries spread over its scope, stops with
  `status: blocked` and a `## Question`, and waits. The user approves or rejects the sample; the rest is
  written only after approval, with the user's notes applied. The user's verdict on the sample is final.
- Batches. Write one faction, or a dozen or so entries, at a time. After each batch, read the whole map
  written so far for repeated openers, closers, registers and scene templates. Step 9 is this same read; do
  it after every batch as well as at the end.
- Models. The model entries in this guide show the standard to reach. Do not copy their structure: a set of
  system entries that all end on how crews behave there is the `d121` and empty-system models repeated.
- Model families. Writer and reviewer come from different model families: the reviewer never reviews text
  written by their own family.

The LORE-1 blind rounds kept finding templates that each entry passed on its own and that showed only when
many entries were read together. Check every batch for these:

- a statement of the faction's habit, then a short dry closer naming the faction;
- a council chamber and the delegates' reaction;
- a quoted question, "the envoy asked", and a witty deflection;
- a turn on dusk or nightfall;
- closers about who comes later: witnesses who arrive afterwards, visitors who stay;
- a setting sentence followed by "crews do X";
- dry wit crowding out the other registers of section 2.

Rewrite freely. An entry that exists is not a reason to keep it; keeping a weak line because it is already
in the file is the failure this guide exists to stop.

Format rules for the lore files: one entry per line (`"id": "Text", // Card Name`); escape quotes as `\"` and
line breaks as `\n`; `*...*` italics are allowed; the document or transmission form is rare and belongs to
machine voices, broadcasts and logs. Never reveal the Bentor `redacted` blocks.

Punctuation in new entries: straight quotes only (`"` and `'`), and no em dashes (—), en dashes (–) or
double hyphens (`--`). A spaced hyphen (` - `) is allowed only where the printed cards use it: for an
interrupted line (`crimsonhero`, "We - "), for a pause inside a sentence (`lucky`, `ghost_squad`), and before
the name in a signed quote (`keleresagent`). The spaced hyphen that joins two clauses in
`deepwroughtcommander` (section 2) is published usage, not a model for new entries. The curly quotes in the `escape_clause` example in section 4 are
the published text, quoted exactly; do not copy them into new entries.
