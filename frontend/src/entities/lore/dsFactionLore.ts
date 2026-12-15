// Discordant Stars factions — CONTENT TO BE FILLED IN BY YOU.
//
// ───────────────────────────────────────────────────────────────────────────
// WHERE TO PUT WHAT (all inside `DS_FACTION_LORE`, key = faction id, e.g. "axis"):
//
// Shown ONLY in the main menu transmission when PAX is switched on. These factions are
// not playable and do not appear in the Codex, the lobby or anywhere else.
//
// A faction appears in the rotation only when it has BOTH:
//   1) a QUOTE (`quote`) — typed here; the menu shows only the quote (and `quoteAuthor`,
//      if given), styled like the official faction quotes. Paste the quote WITHOUT
//      surrounding quotation marks — the component adds “ ” itself and strips them from
//      the edges if you paste them. The author is a separate line "— Author" outside the
//      quotation marks; a leading dash is optional and shown only alongside a quote.
//        quote: "Do you hear, flesh-thing?...",
//        quoteAuthor: "Name or title of the author",
//   2) a large PORTRAIT file at:
//        frontend/public/faction_portraits/<id>.png
//      Other extensions are also accepted: png, jpg, jpeg, webp. A faction whose portrait
//      is missing never falls back to the small faction icon — it is simply not shown.
//
// The faction NAME is not edited here: it comes from `assets/data/factions/ds.json`
// (`factionName`), matched by the id key below.
//
// LORE (`lore`) — stored for later use; the menu shows only the quote. Same format as
// `factionLore.ts`: a plain string (blank lines split paragraphs) or a list of blocks
// ({ kind: "paragraph" | "heading" | "quote", text }). `portrait` can override the
// default portrait path.
//
// An empty entry `{}` is fine — it just means the faction has no quote yet.
// ───────────────────────────────────────────────────────────────────────────

import type { FactionLore } from "./factionLore";

export const DS_FACTION_LORE: Record<string, FactionLore> = {
  // Augers of Ilyxum
  augers: {
    quote: "The future lies before us like the infinite stars. We merely find the path.",
    quoteAuthor: "The Weaver",
    lore: [
      {
        kind: "paragraph",
        text: "In the Cradle of Ilyxum system, the people of the Ilyxum hold a deep reverence for their prophetic artificial intelligence known as 'The Oracle.' The two largest planets in the Cradle, Chrion and Demis, have been bent to the Augurs' purpose. Demis, the first planet in the system, is a barren world with a toxic atmosphere, but the Augurs have built vast underground cities to shield themselves from the harsh conditions on that planet's surface and to provide silent, cavernous halls in which to contemplate the Oracle's wisdom. Chrion, the second planet, is a lush and fertile world with a diverse ecosystem. The Augurs have built great observatories on Demis to study the stars and to seek the insight and guidance from their Oracle.",
      },
      {
        kind: "paragraph",
        text: "The Augurs of Ilyxum are governed by a hierarchical system, with the Oracle at the pinnacle of power. The Oracle speaks only to a select group of individuals, known as the Chosen, who are responsible for interpreting the Oracle's messages and guiding the course of Augur society. The Chosen are selected at a young age and undergo years of rigorous training to prepare them for their role. The Augurs of Ilyxum believe that the Oracle is the source of all wisdom and knowledge, and they follow its guidance without question. The AI itself routinely speaks in half-thoughts, indicating calculated possibilities and probabilities through a form of poetic code. Who was responsible for developing this technological mix of science and artistry is unknown, but the Augurs know their Oracle is deeply tied into the fabric of the universe and its proclamations are glimpses into an unrelenting future. Because of this firm belief, few of the Ilyxum question the path set before them.",
      },
      {
        kind: "paragraph",
        text: "The Augurs of Ilyxum have a unique way of life that is heavily influenced by their reverence for the Oracle. The Augurs believe that everything in the universe is connected and that the future is knowable through interpreting the Oracle's prophecies. They find purpose in helping guide the course of the universe towards its predestined fate. To that end, the Oracle does not have a known mechanism for input: the Augurs explain to confused outsiders that there is no reason to provide the Oracle with any information, since it is merely expressing the existing, fixed path of the universe. The very concept of 'giving' it information is absurd, perhaps even blasphemous; all they may do is ask.",
      },
      {
        kind: "paragraph",
        text: "In the past, the Augurs of Ilyxum focused mostly on deep introspection and contemplative observation. They spent much of their time in quiet meditation and study. As a highly intellectual and technologically advanced people, they developed a sophisticated network of observatories and sensors to monitor the movements of the stars and the tides of the universe. In times of peace, they used this information to guide their decisions, and to seek insight into the future.",
      },
      {
        kind: "paragraph",
        text: "However, this is not a time of peace. Recent power struggles in the galaxy have stirred the Augurs into activity: various powerful players on the galactic stage now warn of cryptic fates, have begun to explore new fields of dangerous research, and engage in unexplained efforts to recover ancient relics. It is time for the Augurs to bring their vision of the future to the galaxy. They have always believed the universe moves inexorably toward a predetermined end, and it is time to remind the galaxy who best sees the path ahead.",
      },
      {
        kind: "quote",
        text: "There are some who swear the Oracle has never been wrong, and others who would say it's never been intelligible; many would add that both are probably true.",
      },
    ],
  },

  // Shipwrights of Axis
  axis: {
    quote: "Znk ssskvck mcksssk [War is good for business.]",
    quoteAuthor: "Demi-Queen Mdcksssk",
    lore: [
      {
        kind: "paragraph",
        text: "The massive hives and foundries of Axis were the hub of galactic industry and construction for millennia during the Lazax Emperors' reign over the galaxy. Axian merchants and arms dealers had innumerable intricate connections with nearly every major faction across the empire; their ships and quality seals represented the gold standard for craftsmanship and quality throughout the galaxy.",
      },
      {
        kind: "paragraph",
        text: "War is good for business, and the Axians profited immensely from the industrial opportunities the Twilight Wars presented. With their coffers flush and the ship foundries churning out warships in record numbers, the Axians expected to weather the storm like they had any other. Unbeknownst to them, however, not everyone was willing to turn a blind eye to those who sold weapons to their enemies.",
      },
      {
        kind: "paragraph",
        text: "Under the auspices of purchasing a new warship contract, a lone dreadnought from the Universities slipped into orbit carrying deadly cargo. Without warning, the dreadnought bombarded the unsuspecting planet below with a terrible biological weapon. The ensuing plague crippled Axian society as its hives and foundries fell to ruin and became silent tombs.",
      },
      {
        kind: "paragraph",
        text: "In the centuries since, Axian society has struggled to rebuild and reclaim its former industrial glory. The Shipwrights of Axis have a way of life that is centered around productivity and efficiency; they are a hard-working people, and take great pride in their ability to produce some of the most advanced warships in the galaxy. They are fiercely loyal to their kin, and place great importance on the concept of family. They believe that their work is a form of worship, an offering to the gods of creation and destruction, which is the natural cycle of the galaxy.",
      },
      {
        kind: "paragraph",
        text: "To return to the former power they held in the galaxy, the Axians have deliberately crafted an efficient, militaristic, and industrial regime to guide their planet. The most skilled and experienced Shipwrights are selected to lead, and are responsible for overseeing the production of the planet's many shipyards and factories. The military plays a crucial role in the governance of the planet, and the Shipwrights are always ready to defend their home from any potential threats. They are not expansionist however, as it is far more profitable to sell armaments to both sides of a war from a comfortable position outside the conflict.",
      },
      {
        kind: "paragraph",
        text: "The Axians are more than efficient industrialists. They have a philosophy of constant improvement and innovation, and are always striving to create better, more efficient ships, unafraid to experiment with new designs and technologies, because there will always be buyers. The Shipwrights are also skilled in the art of retrofitting and modification, and they are often called upon to upgrade and repair ships from all corners of the galaxy.",
      },
      {
        kind: "paragraph",
        text: "Unlike more militaristic or ideological factions, the Shipwrights are motivated by a desire to spread their expertise and craftsmanship throughout the galaxy. Rather than domination they seek alliances, partnerships, and mutually-beneficial relationships. Should they seek the imperial throne it would not be to dictate peace, but to ensure that their foundries remained operational indefinitely.",
      },
      {
        kind: "paragraph",
        text: "As the drums of war begin to beat throughout the galaxy once more, so too does the chirp of the Axian courier drone signals and the roar of their foundries, eager for business.",
      },
      {
        kind: "quote",
        text: "It is not often disputed that Axis customers get precisely the ships they pay for, and even rarer that the Shipwrights miss a deadline.",
      },
    ],
  },

  // Bentor Conglomerate
  bentor: {
    quote: "We will find what we seek. Don't make this difficult.",
    quoteAuthor: "Kenn Tucc",
    paywallNotice:
      "You've used your last free intelligence report-preview this galactic cycle. Please subscribe to unlock the rest of this report.",
    lore: [
      {
        kind: "paragraph",
        text: "If the Kollecc provide a galactic supply of artifacts and relics, the Bentor provide the logistical network to manage that flow. Shadowy Bentor storage halls gate the precise supply of archaeological material onto the galactic marketplace. Bentor corporate offices dot many influential planets, ensuring their network of intelligence to monitor and manage demand in the lucrative 'ancient technological remnant' sector.",
      },
      {
        kind: "paragraph",
        text: "CEO Kenn Tucc has recently been inclined to encourage internally managed exploration, rather than relying entirely on third parties. This has the additional benefit of being able to obscure some discoveries entirely behind the corporate veil. Certain particularly rare relics might therefore never see the light of day, being secreted for internal purposes, or war.",
      },
      {
        kind: "paragraph",
        text: "The siren call of the galactic council has stirred something in the Bentor Conglomerate—being able to dominate legislative strategy to the benefit of the corporations is an irresistible shortcut to financial success, and Bentor lobbyists have been strongly encouraging Conglomerate friendly laws.",
      },
      {
        kind: "paragraph",
        redacted: true,
        text: "Vault manifests leaked from Hau explain why Tucc cut out outside contractors. His survey teams have been matching fragments of pre-Twilight drive schematics against dead-space star charts, and any piece that fits an active prototype vanishes from public ledgers before the courier ship clears quarantine.",
      },
      {
        kind: "paragraph",
        redacted: true,
        text: "Bentor field agents keep a polite smile on the trading floor while buying up salvage rights three jumps ahead of Kollecc dig ships. When a rival guild refuses a buyout, Conglomerate factors corner the fuel and dockage permits in that sector until the expedition goes broke and auctions its holds at half price. Even Vaden debt-collectors tread carefully around Hau after two loan syndicates discovered salvage clauses buried in their own Bentor contracts.",
      },
      {
        kind: "paragraph",
        redacted: true,
        text: "The flagship Wayfinder rarely docks at public stations anymore. Twice in the last decade, long-range beacons logged it returning from uncharted gravity wells with foreign hull plating welded over its forward bays and whole decks sealed under CEO-only clearance. Riggers on Benc claim Tucc's private vault already holds something pulled from those runs that predates the Mahact, though nobody on the dock payroll makes enough to ask why the deck plates hum at night.",
      },
      {
        kind: "paragraph",
        redacted: true,
        text: "Conglomerate analysts have already priced a galactic war into next quarter's projections. Whoever takes Mecatol Rex will need ships and credit to hold it, and Kenn Tucc plans to own the ledger either way. (Your current subscription does not cover Annex B: Throne Valuation and Bid Schedule. Contact a Bentor account representative to upgrade.)",
      },
      {
        kind: "quote",
        redacted: true,
        text: "The Bentor's talent for uncovering the remnants of lost civilizations may be attributed to their well-honed skill at the art or just well-guarded corporate secrets, quite probably there is truth in both.",
      },
    ],
  },

  // Celdauri Trade Confederation
  celdauri: {
    quote: "Just a modest adjustment to bolster the bottom line.",
    quoteAuthor: "common Celdauri saying",
    lore: [
      {
        kind: "paragraph",
        text: "At the conclusion of the Twilight Wars, Jord leadership abandoned the Celdauri system and left its citizens to fend for themselves. Instead of collapsing into savagery, the planets in and near the Celdauri system banded together through mutual aid in order to survive. Eventually—through the guidance of the Merchant Families—stability came, and a loose trade alliance was born from the traditions of mutual aid. Consisting of twelve member planets and two core planets, the Trader Alliance was extensive.",
      },
      {
        kind: "paragraph",
        text: "But all was not well. Piracy being an ever-present issue, the great Merchant Families were forced into further coordination and ingenuity in order to stave off the marauders, and encounters with alien empires forced the Merchant Families to develop a robust and effective navy. Thus when after millennia the reinvigorated forces of Sol arrived upon the doorstep of the Celdauri system, expecting an isolated society ready and willing to rejoin the Federation, they found instead a bustling society of trade, diplomacy, and initiative.",
      },
      {
        kind: "paragraph",
        text: "The Federation's arrival was a shock to the Merchant leaders. Having grown complacent on pirates being the greatest external threat for millennia, and lacking an advanced standing navy, the Merchant Families' fleets of mercenaries were unable to resist the demands of the Federation. The trade worlds, one by one, came under the heel of Sol as their fleets advanced through the sector. It soon became clear that, because of the great wealth of the Trade Alliance, exorbitant taxes would be levied upon their worlds, a Procurator would be dispatched from Sol to oversee the former Trader Alliance, and the children of Trader worlds would be conscripted into the endless wars of the Federation.",
      },
      {
        kind: "paragraph",
        text: "The Merchant Families were forced to acquiesce to these demands. However, neither they nor the citizenry of the former Trader Alliance planets intended to remain compliant forever. Quietly, all over the former Alliance, cells of resistance, funded by the remaining wealth of the Merchant Families, fought a silent war against their oppressors. The old anti-piracy defenses on their stations were upgraded and outfitted with advanced sensors capable of targeting across systems. Merchant ships were fitted for war, and commandos were trained to seize key assets and assassinate high ranking officials.",
      },
      {
        kind: "paragraph",
        text: "Nearly ten years after the Federation seized control of the Aklyon system, the Merchant Families struck. The Sol fleet occupying Celdauri space was split, half escorting a convoy under fabricated reports of increased piracy, while the other half was occupied by a ceremony to honor the Families' new ambassador. The ambassador's shuttle's only occupant was a high-yield explosive. The Federation was entirely unprepared as the fully-refitted merchant navy opened fire in a vicious, effective, and decisive assault.",
      },
      {
        kind: "paragraph",
        text: "The newly-organized Celdauri Trade Confederation, now independent, is governed by a coalition of some dozen or so of the most powerful Celdauri trade groups and industry leaders. The guildmasters and merchant-lords control major aspects of Celdauri political and industrial spheres, and elect a High Councilor to lead them. Titus Flavius is the first and current holder of this office.",
      },
      {
        kind: "paragraph",
        text: "Flavius' remarks on the first Union Day celebration embodied the spirit of resistance that lies in the hearts of all true Celdauri citizens. Though the future may be uncertain, the Celdauri Trade Confederation will face it resolutely, and independently.",
      },
      {
        kind: "quote",
        text: "A proud union of merchant worlds and free traders, the Celdauri are a recent power on the Galactic Council, but far from a small one.",
      },
    ],
  },

  // Cheiran Hordes
  cheiran: {
    quote: "Billions perish; hordes endure.",
    quoteAuthor: "Cheiran War Aphorism",
    lore: [
      {
        kind: "paragraph",
        text: "Near the edge of the galaxy, unreachable by routine traffic but for the nearby gate, the Cheiran Reach awaits. The only worlds of note in this quiet corner of the galaxy are near-twin azure pearls—ocean planets that were until recently devoid of intelligent life. Arche and Gghurn Theta were first scouted and claimed by species from more populated regions of space. Early colonists were fond of the bounty of the sea, and their hunger had long outgrown the production of their own oceans' biomes.",
      },
      {
        kind: "paragraph",
        text: "The water worlds of the Reach, as-discovered, were home only to primitive sea life. The scant bits of land, barren and storm-swept, were transformed by these progenitor species into vast aquatic farms in which fish, aquatic plants, and all manner of other biological commodities were grown and harvested. As these farms developed, the colonists began to develop a semi-sentient breed of crustacean which, combined with certain bio-technology, could be relied upon to help maintain the sprawling aquaculture industry.",
      },
      {
        kind: "paragraph",
        text: "When the great wars erupted, the colonists stationed here fled the system, relying on a skeleton crew and automated delivery lines to keep up supply lines. However, those who remained were not enough to maintain a stable population as the wars dragged on, and in time the Cheiran Reach was lost and forgotten.",
      },
      {
        kind: "paragraph",
        text: "After the great wars subsided and the former colonizers rebuilt, records of the system were rediscovered and expeditions were launched to reclaim and rebuild. They did not expect to find what awaited them.",
      },
      {
        kind: "paragraph",
        text: "The once docile crustacean caretakers had developed into a highly sophisticated and advanced sentient populace. They had been motivated by disaster, and their advancement had been greatly accelerated by the technology and survivors once left behind.",
      },
      {
        kind: "paragraph",
        text: "The return expeditions were hailed as soon as they entered the system. A transmission from a representative of the \"Cheiran Hordes\" was their first contact with the nascent crustacean race. Though both parties were wary, they quickly entered into tentative diplomatic discussions and the progenitors were forced to accept the loss of their former holdings. From there, the galaxy learned the history of the Cheiran Hordes, how they had learned, slowly and painfully, to rise above themselves as wars ravaged the galaxay beyond.",
      },
      {
        kind: "paragraph",
        text: "Not long after they had first acheived spaceflight, they came under attack from a mysterious machine intelligence. As a result, the Cheiran had to quickly adapt their society into one capable of war. The aging relics of industry and technology left behind millennia ago by the progenitors were unearthed and grafted together with new Cheiran bio-engineered technology. The Cheiran suffered great losses, and for a time they survived only as a small population hidden deep in the caves of Arche, but they eventually prevailed.",
      },
      {
        kind: "paragraph",
        text: "Now, Arche is considered a quasi-holy planet by the Cheiran, and is closed to outsiders, despite being home to the majority of the Cheiran population. Here, from deep within the hidden capital city on Arche, the polemarch tacitly controls Cheiran society. Though a demarchy at its core since before the great violence, the government is effectively a totalitarian state controlled by the Cheiran military apparatus.",
      },
      {
        kind: "paragraph",
        text: "The current Polemarch has been thrust into a position of leading the hordes into a new epoch. No longer isolated on the edge of known space, the Cheiran find themselves looking to their stars and wondering whether they will cautiously remain in their sheltered refuge, testing the currents, or if they will swarm out upon the galaxy like a breaking wave.",
      },
      {
        kind: "quote",
        text: "The product of genetic experiments carried out by mad scientists, these former caretakers of vast aquatic farms, proud and innumerable, now seek a place among great powers.",
      },
    ],
  },

  // Savages of Cymiae
  cymiae: {
    quote: "Do you feel it now? How the voices call out in anguish for retribution!",
    quoteAuthor: "Jatta Pake",
    lore: [
      {
        kind: "paragraph",
        text: "The Savages of Cymiae, the horrifying creatures that are the subject of tales of horror throughout the galaxy, were born an ignoble birth, from pain, fire, and the destruction of a single mind. Separated from his peers in battle, Jatta Pake's fighter tumbled through the void until it blazed into the atmosphere of a nearby planet.",
      },
      {
        kind: "paragraph",
        text: "Jatta awoke amidst the wreckage of his craft, badly burnt, maimed, and very near death. His thoughts reeled. Their fleet had been investigating a remote system, a source of strange signals that were believed to have ancient origins, before they were set upon by unknown assailants.",
      },
      {
        kind: "paragraph",
        text: "As he became more aware of his surroundings Jatta realized that he had crashed through a thick layer of vegetation which had long overgrown some great abandoned construction. It was then that Jatta heard the first voice \"This place will make you whole.\" It spoke, and Jatta set out in search of its source.",
      },
      {
        kind: "paragraph",
        text: "\"No, not here, with you,\" the voice soothed. Jatta decided it must be a guardian spirit, or some other spiritual guide, helping him in his time of need. Jatta followed the commands of the voice as it led him deeper into the construction, making slow progress in his broken body. Jatta quickly discovered that the structure was a long-abandoned research facility, built by an ancient empire and lost to time.",
      },
      {
        kind: "paragraph",
        text: "Before succumbing to his injuries, Jatta was able to make his way to a lab full of tanks of ghostly near-humanoid forms. Guided by the increasingly-incessant babble of the voice in his head, Jatta strapped himself into a harness surrounded by meter-long needle-like rods, and spoke a command prompted by the voice, though he did not know the language.",
      },
      {
        kind: "paragraph",
        text: "Jatta's death seemed to take an eternity, and his scream echoed through the abandoned facility, until it finally silence reclaimed the palace of nightmares he had found himself in.",
      },
      {
        kind: "paragraph",
        text: "He later awoke in a new body, drowning in an exquisite, alien, and unending pain. Still the voice whispered in his ear. Jatta opened his eyes and found that he was looking through the glass of one of the many tanks lining the walls of the lab, and as he opened his eyes the voice in his head multiplied and Jatta understood. The voice was his own; his mind had been splintered and used to fill the horrific vessels of machine and flesh kept in stasis throughout the facility.",
      },
      {
        kind: "paragraph",
        text: "In one mind, Jatta howled and broke the glass of his tank. A flood of glass and water filled the lab as the facilities' occupants freed themselves.",
      },
      {
        kind: "paragraph",
        text: "When the many shards of Jatta began to take full account of what they had become, they were staggered. There were countless hordes of them across the planet. The facility had been linked to others, and in his moment of need, Jatta had inadvertently inserted his mind into a ready-made host of unholy abominations.",
      },
      {
        kind: "paragraph",
        text: "The voices returned. Malicious, demanding revenge upon their enemies, their sweet words painting pictures of unimaginable horrors yet to be inflicted. They could not have peace, and so none would have peace. As time has passed, the voices have grown insidiously softer. Many of their old foes are long gone. The only memory of their former selves being a vicious contempt for those that would stand between them and their reclaimed throne.",
      },
      {
        kind: "quote",
        text: "Called by many names, the Cymiaeans are known for their savagery, psionic gifts, and deeply tortured existence.",
      },
    ],
  },

  // Dih-Mohn Flotilla
  dihmohn: {
    quote: "We are exiles no longer!",
    quoteAuthor: "Grand Admiral Krosh Ypru IV",
    lore: [
      {
        kind: "paragraph",
        text: "All young Dih-Mohn learn of the Great Calamity. In the time before the time of their grandfathers' grandfathers the Dih-Mohn believed they were masters of their own fate; that it was their destiny to one day conquer the stars, not knowing the dangers the galaxy held. These times were cut short when a massive asteroid evaded their early warning systems and collided with their ancient homeworld. Dust covered the planet, choking the remaining life on land, and providing the perfect opportunity for their once-docile ocean-dwelling slave force to revolt. Accepting they would need to take to the stars to survive, the Flotilla was constructed.",
      },
      {
        kind: "paragraph",
        text: "Without faster than light travel, the search for a new home would take generations, but they had no choice. Centuries passed without success, enough time that each new generation born in space adapted to their unnatural environment little by little. Over time they developed into the haunting stretched and pale forms they are now known for. Despite the age of the fleet, the Flotilla remained functional due to the heroic achievements of its engineering crews. Their search for a new home would have continued indefinitely had it not been for the discovery of a fleet of ancient derelict ships, the remains of a long-forgotten battle.",
      },
      {
        kind: "paragraph",
        text: "The broken memory of an ancient battle, the salvage was a treasure-trove of knowledge. New weapons, armor, robotics, and (most importantly) the discovery of a functioning drive. The Flotilla quickly set about overhauling its own ships to incorporate these new technologies, and in a few short years the Flotilla had transformed from an aging steel coffin to a formidable force. Crucially, the fleet was now capable of faster than light travel, and with renewed optimism they made their first jump to a new colonization prospect.",
      },
      {
        kind: "paragraph",
        text: "No sooner had the fleet entered the system than it was attacked by hostile forces. Roving pirates searching for easy marks had mistaken the ancient drive signatures of the Dih-Mohn Flotilla for merchant ships, and had laid a trap. Scrambling to form defensive positions, the start of the battle looked grim for the Flotilla. Battle-damaged ships were quickly rotated back into the core of the formation for repairs and losses were mounting. As the engagement drew on, the Dih-Mohn stabilized. The pirates were unprepared for the ancient technologies and well-refined engineering of the Dih-Mohn.",
      },
      {
        kind: "paragraph",
        text: "Losses were high within the Flotilla that day, but they eventually found victory, and were able to claim their new home. Abyssus lies within the newly-christened New Rest system, and has quickly became a nearly-religious icon for the denizens of the Flotilla. If the fleet was their father, Abyssus was their mother: one firm, the other giving, and both loving. However, after their long journey, the Dih-Mohn found colonization proved difficult. Their bodies had adapted, and many Dih-Mohn chose to remain on the Flotilla due to the physical pain of living in a gravity well.",
      },
      {
        kind: "paragraph",
        text: "Centuries later, the Dih-Mohn have grown into their new home, with the population on New Rest nearly matching that which remains in the Flotilla. As the years pass, however, the Dih-Mohn grow increasingly restless, with those who lead the Flotilla arguing that the true destiny of the Dih-Mohn is to return to the stars - to find yet more new homes and protect their people indefinitely, or to show the galaxy what the might of the Flotilla is capable of.",
      },
      {
        kind: "quote",
        text: "Over their long journey after being driven from their prior homeworld, the Dih-Mohn gathered much support and developed into a formidable naval power.",
      },
    ],
  },

  // Edyn Mandate
  edyn: {
    quote: "Life is brilliant, beautiful. It enchants us, to the point of obsession. What is it that drives you?",
    quoteAuthor: "Midir, The Living Will",
    lore: [
      {
        kind: "paragraph",
        text: "Mystical diplomats. Elegant sages. Authority incarnate. The Edyn are, according to galactic records, an anomaly. No account from outside sources exists which mentions their presence prior to the return of the Mahact, and yet according to the Edyn, and by all appearances, their culture is ancient, their technology unfathomably advanced, and their insight into galactic politics nearly unparalleled.",
      },
      {
        kind: "paragraph",
        text: "Individual Edyn are often described as having an enchanting physical presence, radiating a sense of reserved authority and having a calming familiar nature. Though their communication is at times cryptic, it is always earnest, kind, and patient. Their culture is apparently governed by a complex moral philosophy and societal doctrine they refer to only as \"The Mandate.\"",
      },
      {
        kind: "paragraph",
        text: "The Mandate is the central pillar around which all of Edyn society is structured. Initially believed to be some form of ideology, initial observations indicate the Mandate is a perceptible force which acts upon physical reality via an incomprehensibly complex and vast techno-arcane network. To the Edyn, the Mandate is absolute, and violation of it would result in immediate severance from the sustaining force which permeates every facet of their existence.",
      },
      {
        kind: "paragraph",
        text: "The most tangible evidence of this lies with the Mandate's chosen avatar among the Edyn, the Living Will. This being is one who can wield the full power of the Mandate, accomplishing feats which defy all description short of sorcery. Stories say that a single stride can carry it across the galaxy, a mere wave of its hand can terraform planets, and a simple word can unify the hearts of all present in one just cause.",
      },
      {
        kind: "paragraph",
        text: "The Edyn speak little of their past, but all recorded discussion of the subject follows a similar pattern: once, they looked to the stars with hope they were not alone; then, some of their kind \"fell\" from the Mandate or lost their way; now, they have arrived to ensure the fundamental \"order\" of the universe is maintained.",
      },
      {
        kind: "paragraph",
        text: "Today, Edyn space is home to one of the most diverse populations in the galaxy. The Edyn's eponymous home planet is a bustling ecumenopolis, serving as a hub of diplomacy, refuge, and political influence. This rapid rise to prominence leaves their apparent prior isolation all that much more of an unresolved mystery.",
      },
      {
        kind: "paragraph",
        text: "Prior to their first contact, navigation of the uncharted space near the Edyn's home system was deemed impossible due to the extremely anomalous space being entirely impassable. Now however, the path to Edyn space has become significantly easier to traverse.",
      },
      {
        kind: "paragraph",
        text: "It did not take long for the Edyn to be admitted to the galactic council, and their role on it has consistently been marked by a strong affinity for law and order. Now, most successful council resolutions are drafted with assistance of Edyn officials, and resolutions which might run against Edyn interests have a tendency to stall in committees.",
      },
      {
        kind: "paragraph",
        text: "Rumors have started to spread that the Mandate is mobilizing its forces for war. However, it remains unclear if they intend to actually make a traditional play for the imperial throne, or continue to push legislation and pursue their own hidden objectives. Recent resolutions indicate that the Edyn intend to bind the entire galaxy under the Mandate, regardless of who may officially ascend the throne.",
      },
      {
        kind: "quote",
        text: "While some rejoice at their arrival, others conspire to use the Edyn's gifts to their advantage. All are misguided, the Mandate is eternal, bound by the Living Will into an endless cycle of trial and rebirth.",
      },
    ],
  },

  // Florzen Profiteers
  florzen: {
    quote: "Join us! Find wealth, adventure, and purpose beyond your wildest dreams!",
    quoteAuthor: "Standard-Form Mindtap Contract",
    lore: [
      {
        kind: "paragraph",
        text: "Many wonder what drives the Florzen's machinations and what some would call Faustian bargains. Some say galactic conquest, others say financial enrichment, still others claim a demonic desire for destruction. The truth, like in most mysteries, is less fantastical than the productions of the imagination. The Florzen are driven by an insatiable drive for knowledge of the past. The predominant religion of the Florzen sees the long desired \"future of peace\" as attainable only by uncovering and utilizing the secrets of the past. To achieve this \"future of peace\" the Florzen extend their tentacles deep into galactic politics, war profiteering, and humanitarian actions. All sectors are useful for this great purpose, and much intensive study is dedicated to utilizing relics in ways that would otherwise not be obvious to others.",
      },
      {
        kind: "paragraph",
        text: "The Florzen system is tucked away in a secluded part of space and is home to the two crown jewels of Kyd and Delmor; one an oceanic paradise, the other home to renowned mountainous vistas. Nobody is truly sure which of the two the Florzen originated from as they both float among the clouds and swim in the seas. Regardless of which is their home, the endemic populations of each world exist in a longstanding cooperative union with the Florzen. Although the Florzen System is home to many different species, the Florzen themselves are the ruling class. Conditions for non-Florzen are almost equal, though all governmental and administrative roles require a contract for a non-Florzen to be appointed.",
      },
      {
        kind: "paragraph",
        text: "The Florzen themselves possess a \"head\" which provides sight and houses their central nervous system, air sacks which inflate with helium, allowing the Florzen to traverse both sea and sky, as well as tentacles which vary wildly in length. They also possess a mysterious organ which is credited with their \"psychic\" abilities ranging from telepathy to apparent mind control. Notably however, Florzen psychic talents seem to be limited, requiring a form of psychic contract.",
      },
      {
        kind: "paragraph",
        text: "The psychic contract is the tool upon which Florzen society is built. Contractors and contractees work together in conjunction to operate starships, run government, spy on other empires, and analyze relics. After agreement, the parties cannot cancel the contract until the time indicated arrives. Once made, these \"pacts\" as they're sometimes called, allow the Florzen to send subconscious suggestions to their contractee.",
      },
      {
        kind: "paragraph",
        text: "As finer, more direct control requires close proximity of the Florzen's appendages, Florzen ship design has adapted to allow them to better take advantage of their talents. The larger ships are built around a single ancient Florzen, with tentacles running the corridors of the ship, allowing for tight control of its contractees during emergencies. The smaller ships are known as corsairs, and are often composed of a single younger Florzen without contractees. These corsairs venture out into the void to search for glory, contractees, and relics, and often sell their services to whoever might ask.",
      },
      {
        kind: "paragraph",
        text: "Florzen spy organizations are commonly talked about only in hushed tones, and have inspired many rumors among the other empires of the galaxy. The little-understood methods of the Florzen often cause most to view them with suspicion and fear; however, the bargains they make are sometimes too good to refuse.",
      },
      {
        kind: "quote",
        text: "One might think a race of mind-controlling acquatic mercenaries may have difficulty finding new recruits to fill their ranks, but it doesn't seem they've had much trouble in that respect.",
      },
    ],
  },

  // Free Systems Compact
  freesystems: {
    quote: "You have called out for leadership, for change; I humbly answer your call.",
    quoteAuthor: "Count Otto P'may",
    lore: [
      {
        kind: "paragraph",
        text: "Just beyond Veldyr space lies the beating heart of a movement. The three-planet system known as Hope's Heart acts as a hub of culture and symbolic seat of authority for the Free Systems Compact. The Compact itself is home to numerous peoples from across its member states.",
      },
      {
        kind: "paragraph",
        text: "As the galaxy's attention turned to the rising threats of the Vuil'Raith and the Mahact's return, a rebel movement brewed in the mines and factories of Idyn. As it gained momentum, the feelings of independence made headway on Idyn's sister planet of Kroll, and among the elite of nearby Cyrra; in time, powerful and influential leaders across the system began to join together in the call for independence.",
      },
      {
        kind: "paragraph",
        text: "After many back-channel talks, and surreptitious meetings among the movement's leadership, Kroll formally declared its independence from the great empires, and promptly sent forces to liberate and occupy the other worlds in the system. Within a standard week, and without much bloodshed, the system was united in independence. After extensive deliberation, the movement quickly reorganized into a representative democracy constituted of senators from each member world.",
      },
      {
        kind: "paragraph",
        text: "In a message broadcast across the galaxy, Count Otto P'may addressed his fellow rebels, declaring Hope's Heart a safe haven for all seeking refuge from tyranny, and promising the Compact would stand as an ally alongside any who chose to resist the oppression of the old powers. This broadcast has been regarded as a stunning masterwork of rhetoric. Soon numerous worlds had cast off the loose control of their distracted overlords and declared their membership with the Compact.",
      },
      {
        kind: "paragraph",
        text: "While many have hailed this as a new start, and incredible opportunity for the people of the galaxy to unite, not all who look on see a brighter future. Old powers and new harbor resentments and anger at the loss of some critically important worlds to the upstart faction.",
      },
      {
        kind: "paragraph",
        text: "Indeed, it remains to be seen if the Compact can manage to hold onto the freedom it fought so hard to win and cherishes so dearly. Some argue it has only held on so long thanks to Veldyr interests propping up its efforts, while others claim its light will inevitably grow dark. It is no secret the Compact's momentum has slowed considerably since its early days; the Count grows old, and its new President faces a deeply hostile galaxy. This said, the Compact's peoples stand united as ever.",
      },
      {
        kind: "paragraph",
        text: "Today, the Compact still struggles to survive the tides of war and the staunch resistance of far older galactic powers. It is only through their remarkable focus and meritocratic culture that they have managed to secure tentative peace domestically, representation on the galactic council, and declare their bid for the imperial throne.",
      },
      {
        kind: "paragraph",
        text: "President Cyhn has been the subject of much propaganda both within Compact space and elsewhere; though she openly declares any interest in the imperial throne is purely altruistic—establishing a new democratic order for the galaxy— there are many who feel the goals of the Compact are not as pure as they may seem, and that their momentum may soon be all but impossible to halt.",
      },
      {
        kind: "quote",
        text: "Before the Count, the Compact was little more than the dream of a backwater world; with him, it became a galactic movement.",
      },
    ],
  },

  // Ghemina Raiders
  ghemina: {
    quote: "My sister? You'll find my sister is less a diplomat than you seem to think.",
    quoteAuthor: "Kantrus, the Lord",
    lore: [
      {
        kind: "paragraph",
        text: "The Ghemina Raiders are one of the youngest powers in the galaxy, and have only recently named themselves so. Two independent separatist groups of Sol and Celdauri colonists had fled their home planets and ended up sharing the twin planets of Drah and Trykk in the same solar system. Through their shared experiences establishing independent societies on these highly-similar cold and forgotten planets, and with a survival culture steeped in rich lore gathered from their own histories, eventually the two colonies merged. To facilitate trust between the colonies, government and military representatives were paired, one from each colony. It was considered divine providence, then, when the colonists discovered that the environment and ecology of the system happened to strongly skew birth rates towards twins.",
      },
      {
        kind: "paragraph",
        text: "The ruling Lord and Lady rapidly proclaimed this a sign from the universe that their pragmatic pairings were favored by fate. Within a generation, twins became elevated in this developing culture, and the pairing of twins became central to Ghemina society. Highly trained twins produced tightly coordinated and strategically aligned strike teams, both in space and on the ground, making Ghemina one of the most terrifying adversaries for small fleets.",
      },
      {
        kind: "paragraph",
        text: "These benefits did not go unnoticed by Ghemina leadership. The leadership of the united clans quietly invested scientific research and cultural enhancement groups, set toward encouraging even higher twin birth rates, as well as seeding a strong clan warrior pair ideology throughout families on both planets. Within just one more generation, Ghemina clans became warlike, strongly bonded, and contemptuous of their more recent human ancestors.",
      },
      {
        kind: "paragraph",
        text: "The efficiency of their raiding parties quickly bent the Ghemina economy toward a raid-and-salvage model. Mechanized units now scour conquered planets for ancient sites or artifacts, combat pairs scream battle cries as they carve into terrified enemy infantry, and warships engage with uncanny coordination. Sol soldiers are known to mockingly dismiss the Ghemina as 'space vikings,' but only ever from afar.",
      },
      {
        kind: "paragraph",
        text: "Twins also showed their value in diplomatic engagements and Ghemina political efforts became much more successful. Indeed, two minds are often better than one, especially when individual tempers may flare.",
      },
      {
        kind: "paragraph",
        text: "In time, raids drive away easy prey. The Lord and Lady, sitting upon their twin thrones, in their twinned halls, have gathered the many clans together, readying them to expand and establish new raiding outposts. The Ghemina do not wish to expand their empire for its own sake, but few greater prizes remain than Rex itself. Surely, if they can establish a foothold there, who knows what untold wealth they could acquire, or how far their raiding parties could venture.",
      },
      {
        kind: "quote",
        text: "The Ghemina's dual-power structure may seem strange to outsiders, but the stability it has afforded their people is impressive.",
      },
    ],
  },

  // Ghoti Wayfarers
  ghoti: {
    quote: "You float through space, seeking to conquer its surface, but ignorant to what you disturbed in the deep.",
    quoteAuthor: "Ghoti All-Mother",
    lore: [
      {
        kind: "paragraph",
        text: "In the dimly lit corners of border space, where the tales of daring captains and intrepid explorers meet and whisper of the unknown, there is one tale that has begun to surface and spread like a ghostly echo—a story spoken in hushed tones within the taverns that serve as sanctuaries for weary travelers. It is the tale of a small exploratory fleet, venturing into the depths of the darkest voids of the galaxy, driven by the thirst for discovery and the longing for forgotten wonders.",
      },
      {
        kind: "paragraph",
        text: "On the fringes of uncharted space, this intrepid vessel sailed, guided by the siren's call of a mysterious gravity signature. The crew, a collection of seasoned scouts and audacious adventurers, brimmed with anticipation as they weaved through the vast expanse; their hearts whispered of untold treasures, of a forgotten planet, or even an ancient relic.",
      },
      {
        kind: "paragraph",
        text: "Yet as their ship ventured deeper into the abyss, what they encountered was far beyond their wildest imaginings—a colossal, otherworldly spectacle that defied comprehension. A sprawling school of gargantuan creatures, their forms ethereal and diverse, moved in a mesmerizing dance that clouded out the stars.",
      },
      {
        kind: "paragraph",
        text: "These behemoths, though not overtly hostile, exuded an air of enigmatic purpose. The explorers watched as several of their probes ventured too close, only to be swiftly engulfed, devoured without remorse. The tale of that fateful encounter is woven into the tapestry of frontier lore—a captain's haunting recollection shared in whispers, a testament to the boundless wonders and terrors that dwell in the deepest darkness of space... The Ghoti All-Mother and Her school.",
      },
      {
        kind: "paragraph",
        text: "Whether the Ghoti are an offshoot of the Vuil'Raith horrors or simply another of the galaxy's vast mysteries is unknown. Of no discernible origin, the schools of the Ghoti roam the empty spaces of the galaxy, feeding and growing as they swarm, leaving behind little more than legends and questions. What purpose could drive such vast creatures? Why have they begun to claim planets with troops and ships that seem to have evolved for these very specific and recent needs?",
      },
      {
        kind: "paragraph",
        text: "There is speculation that recent incursions of horrors into the galaxy have pushed the Ghoti to defend their swimvoids and formerly abandoned corners of the galaxy. Alternatively, it might be the simple response of an animal cornered on all sides by expanding fleets and the loss of their natural habitat.",
      },
      {
        kind: "paragraph",
        text: "More recently, individuals have come forward claiming to represent the Ghoti, and they speak wisdom that might well come from the ancient beasts somehow. Plenty of galactic powers mutter that these are merely deluded fools and that their influence on the council is unearned, nothing more than a charlatan's game. Darker whispers of monstrous cultists are unconfirmed but seem unlikely given the Ghoti's mostly neutral demeanor.",
      },
      {
        kind: "paragraph",
        text: "One thing is certain, however: the empty voids between the stars are no longer safe for random travelers. The Ghoti's call rings through space, in an elusive dance that sees the School appearing in wildly separated parts of the galaxy. Eye-witnesses corroborate the evidence of galactic powers' deep scanners and exploratory probes: the Ghoti deep fleets know how to weave paths between the stars, traveling unimaginable distances as though they have somehow harnessed wormhole travel. Yet there is no evidence of this advanced technology among these unsophisticated creatures. Galactic powers are on high alert to secure their borders, while undercover agents negotiate with self-proclaimed Ghoti worshippers to squeeze out any information that might give them an edge.",
      },
      {
        kind: "quote",
        text: "Those few who have had an audience with the Ghoti All-Mother never fully recover from the mental toll of the encounter, suffering from synesthesia and hallucinations for years after.",
      },
    ],
  },

  // Gledge Union
  gledge: {
    quote: "From nothing, to everything. That's the miracle of our work.",
    quoteAuthor: "Algrimm Darksky",
    lore: [
      {
        kind: "paragraph",
        text: "The GLEdge Mining Conglomerate was once a lawless system of nobodies on the edge of the galaxy. It was the backwoods of the galaxy on the fringe of what was charted and interstellar space; it had no official name—many simply referred to it as \"The Edge.\" When an independent mining company survey reported that the Fringe system and its neighbors were mineral rich, the board decided it would be most cost-effective to simply hire the local inhabitants as contractors. It sent resources and tools to the Edge and trained its people in the way of deep core mining, and as a byproduct opened trade lines from the inner galaxy to the Edge. The mining company referred to them \"GLEdge\" contractors, short for \"Galactic Limit Edge.\"",
      },
      {
        kind: "paragraph",
        text: "As the nexus on this trade-highway, this rush proved to be a huge economic boom for the Fringe system: better infrastructure was built system-wide, and living standards improved rapidly as the community worked towards a singular goal. After a century of uplifting the system, though, a minor galactic war resulted in dissolution of the parent mining company, with the longstanding corporate-funded trading lanes and communications systems going offline. This sudden isolation might have sent a less united system into a spiral of despair, but the locals took this sudden abandonment as an opportunity to become something more than corporate contractors: they had to become self-sustaining. The people voted to form the Gledge Mining Conglomerate, a mix between a corporate entity and a state. The Gledge constructed their first interstellar fleet of mining and logistical vessels and, when the galaxy finally began to recover, opened up their services to the rest of the galaxy. With their notoriety from being raised from dirt, their cheap rates, and hard labor, they quickly became the one of the top mining contractors in the galaxy. Today, they remain the largest independent corporate entity not headquartered in Veldyr space.",
      },
      {
        kind: "paragraph",
        text: "Smaller systems with dubious ownership claims and planets without standing defenses are at the mercy of roaming Gledge Extraction Flotillas. Often, smart diplomacy, exorbitant bribes, or calling in military favors is required to save planets. Though the Gledge might call upon their own defensive perimeter fleets—ostensibly to protect the flotilla from piracy—to clear aside local objections to their industrial ambitions.",
      },
      {
        kind: "paragraph",
        text: "The Gledge motivation for stripping planets of their valuables is too often easily dismissed as greed—if the Union wished to maximize their wealth, they would more carefully sift their mineral hordes for fragments of antiquity and ancient technology. Instead, loudspeakers blare worker-miner propaganda songs as hazard-suited employees march along purposefully to their workstations. Gledge workers move with precision and efficiency, and despite the grueling nature of their work, they seem to truly enjoy their tasks.",
      },
      {
        kind: "paragraph",
        text: "As the galaxy becomes restless once more, Gledge mineral scouts are turn to more strategic targets. Large gravitic drills are repurposed to clearing enemy dreadnoughts. Hardened, heat-tempered hulls are angled to resist traditional starship weaponry.",
      },
      {
        kind: "paragraph",
        text: "Gledge industry is a stellar ballet on cosmic shores: planets are vast, but the galaxy is vaster, and worlds are grains of sand to the Gledge. They will not hesitate to brush some of that sand from their heavily gloved hands if it gets in the way.",
      },
      {
        kind: "quote",
        text: "Born with a particular confidence and zeal, each member is raised with the notion that they have an inalienable freedom to expand, explore, and exploit the galaxy out ahead of them.",
      },
    ],
  },

  // L'Tokk Khrask
  khrask: {
    quote: "Breathe deep, allow your spirit to listen to the song of this world.",
    quoteAuthor: "Rohln Stohn",
    lore: [
      {
        kind: "paragraph",
        text: "A primordial race of crystalline entities, the L'Tokk Khrask have witnessed eons of galactic history. It was not until very recently that the L'Tokk Khrask were even known to have a homeworld, much less an organized society.",
      },
      {
        kind: "paragraph",
        text: "Their homeworld, Bohl-Duhr, orbits a far-flung star on the outer rim of the galaxy, and is by all accounts an ancient, paradisiacal world covered in towering forests, rushing rivers, and sprawling meadows. It is a place of great natural beauty, as well as a source of inspiration and wonder for its people.",
      },
      {
        kind: "paragraph",
        text: "Little is known about the creation of new L'Tokk Khrask, but based on limited conversations with their people, it seems their crystalline cores are animated through a process they call the \"Stone Song,\" a form of rhythmic rituals that allow an elder to share their experiences and animating energy with newly-formed L'Tokk Khrask. It is through this ritual that new L'Tokk Khrask are able to grasp the world around them, begin to gather their outer protective shells, and first experience life.",
      },
      {
        kind: "paragraph",
        text: "The L'Tokk Khrask seemingly possess some limited form of shared-consciousness they describe as \"harmony.\" This network allows the L'Tokk Khrask to reach into the collective wisdom and experiences of their people and make decisions that are in the best interests of their community.",
      },
      {
        kind: "paragraph",
        text: "Like the Titans of Ul, which some have argued are a distant relative brought about by Mahact gene-sorcery, L'Tokk Khrask never truly cease growing. As one visits new worlds, and makes new memories, they slowly add to their outer shell. While a youthful L'Tokk Khrask might present with an outer shell built up from the matter of one world, the eldest of their people carry pieces of countless worlds with them.",
      },
      {
        kind: "paragraph",
        text: "The L'Tokk Khrask are governed by a highly egalitarian system known as the Elder Conclave. Every L'Tokk Khrask, regardless of age or status, has equal opportunity to speak before the Conclave, but great deference is given to the eldest members, who lead their people. The L'Tokk Khrask way of life is centered around the concepts of balance and harmony. Seeing themselves as guardians of nature, they are guided by a deep reverence for all life. They believe that everything in the universe is interconnected, and that the actions of one being can have a profound impact on the rest of the galaxy. Accordingly, they are deeply committed to living in harmony with the natural world around them.",
      },
      {
        kind: "paragraph",
        text: "Unsurprisingly, the L'Tokk Khrask are collectivists, believing that the greater good is more important than individual success or status. They have no concept of personal ownership or property, and they share what they have with their community. They deeply believe that experiences are the truest measure of success, and so the most respected of their kind are those who have the most and best stories to tell. As a result, they are generally avid travelers and explorers. Most L'Tokk Khrask eagerly seek out adventure and knowledge wherever they can find it, in hopes that they might be able to bring back experiences and knowledge to share with their peers.",
      },
      {
        kind: "paragraph",
        text: "Despite their quiet demeanor and peaceful way of life, the Khrask are not entirely isolated from the ambitions and chaos that plague the rest of the galaxy. They believe that the balance of the universe is threatened by recent events, and that they have a duty to bring balance and harmony to the galaxy. The particularly unwary and over-ambitious of their foes may soon find that of the many cherished stories passed down from across the L'Tokk Khrask's unfathomably long history, not all are peaceful.",
      },
      {
        kind: "quote",
        text: "The Crystal Chorus is magnificent to behold; it is no wonder the Khrask so fiercely defend the worlds they care for.",
      },
    ],
  },

  // Berserkers of Kjalengard
  kjalengard: {
    quote: "There is no glory in crushing the weak.",
    quoteAuthor: "Ygegnad, the Thunder",
    lore: [
      {
        kind: "paragraph",
        text: "Survivors of encounters with the Kjalengard Berserkers sometimes call them the Li-Zho of War. Although the Kjalengard are an entirely unrelated species and bear only superficial morphological resemblance to the Li-Zho, their military prowess is unique among the galaxy's aggressive powers: to the Kjalengard, victory is never an end in itself. Subterfuge or treachery in combat is as mortifying to the Kjalengard as physically harming a Li-Zho would be to a Li-Zho plotmaster.",
      },
      {
        kind: "paragraph",
        text: "The Kjalengard government is made up of united clans, each led by a leader known as the chief skald. The chief skalds are chosen through a series of trials and challenges and only the strongest, most skilled and honorable of their people become chief skalds. An opponent defeated despite a dedicated and relentless display of martial prowess may yet become a lifelong friend or compatriot. To the Kjalengard, glory does not rest with the victory itself; this is because the universe is filled with unpredictable elements that not even the most skilled combatant can anticipate. It is truly the grace with which victory is achieved, or inevitable loss is accepted, that marks a song-worthy warrior.",
      },
      {
        kind: "paragraph",
        text: "For the Kjalengard, a victory without honor, without glory, is as hollow as nutrition without flavor. The Kjalengard treat war like a five-course meal, and strategy or individual maneuvers are as important as the outcome. Entire squads of underperforming pilots have been known to be pulled from combat in the middle of a battle, lest they shame the remaining warriors and lessen the value of the ultimate victory. This focus on glory sees even fighter pilots and infantry fight not only for their own personal valor, but for the chance to be a part of the great war-stories that only a decisive and strategically beautiful battle can produce. The Kjalengard are masters of applied warfare technology, and it is not uncommon for opposing fleets to be carved apart by unexpected strike forces of carrier-supported fighters and invasion troops, hurtling through an asteroid field or skirting the edges of gravity rifts unharmed.",
      },
      {
        kind: "paragraph",
        text: "Their moniker of 'Berserker' belies the care and thought that goes into Kjalengard warmaking. Tactical deployments of ships and infantry are a hallmark of their victory dance, and Kjalengard command often broadcasts the site of impending battles to their enemies as a form of competitive integrity.",
      },
      {
        kind: "paragraph",
        text: "These broadcasts further function as both an intimidation tactic and a propaganda channel through which their battle prowess can be broadly witnessed by both present and future opponents. Kjalengard fleets will often disarm enemy ships with strategic fire, leaving them to spin helplessly and harmless as witnesses to glorious Kjalengard victory.",
      },
      {
        kind: "paragraph",
        text: "This cultural habit has been exploited by less ethically bound opponents, as a Kjalengard military force does not expect or even acknowledge that their opponents would execute dishonorable tactics simply to win a hollow victory. Any enemy striking from the shadows in this way accepts a significant risk, however: if the treacherous attack does not win decisive victory, the Kjalengard Berserkers reveal why they are named so: an unworthy, treacherous opponent has tainted the battlefield, and tarnished any glory to be won. No songs will be sung in remembrance of their disgrace, and they are offered no quarter.",
      },
      {
        kind: "paragraph",
        text: "The throne-world of Mecatol Rex calls to the Berserkers, a legendary battlefield tarnished by the treachery of a cowardly war. What better place could exist for their people to live and die a life worth telling stories about?",
      },
      {
        kind: "quote",
        text: "To fall in battle is no true loss to a Kjalengard warrior, with their minds mapped and stored safely in the Hearth, they know they will be able to rejoin the battle soon.",
      },
    ],
  },

  // Kollecc Society
  kollecc: {
    quote: "Do I care about these dusty artifacts? No. I care about getting paid.",
    quoteAuthor: "Captain Dust",
    lore: [
      {
        kind: "paragraph",
        text: "The Kollecc Society hails from deep within Suros Space, and proudly proclaims their role throughout the galaxy as treasure hunters, bounty hunters, and relic dealers. And they do indeed maintain a vast collection of rare artifacts. However, their enigmatic and closely-guarded cloaking technology has made them notorious as \"thieves\" and \"grave robbers.\" To the Kollecc, their technology is for protection, and just because they evaded a hostile planetary blockade with a few dusty pieces of a relic onboard doesn't mean that they were \"smuggling\" or \"subverting galactic law and order\". Even if those dusty relics turned out to be a critical piece of scientific gadgetry, it's not the Kollecc's fault Veldyr or other scientists later bid up the price against each other... The Kollecc are simply trying to make their way through the galaxy.",
      },
      {
        kind: "paragraph",
        text: "Given the Kollecc's affinity with archaeology and scientific rigor, it often surprises outsiders to see that other factions with exploratory traditions explicitly contrast themselves with the Kollecc Society. Where others would claim they approach relics from an academic and scientific perspective, The Kollecc have no hesitations or qualms identifying their approach is largely commercial.",
      },
      {
        kind: "paragraph",
        text: "Kollecc diplomats explain that this is just propaganda - that others get confused, aren't focused, and lack the professional touch. Meanwhile, an independent Kollecc explorer simply gathers, documents, cross-references, and puts a tag on their discoveries; a price tag, that is. Expeditions don't fund themselves, after all. The Kollecc generally view their fellow archaeologists as naive or idealistic business competitors.",
      },
      {
        kind: "paragraph",
        text: "With recent unexpected Kortali raids on their reliquaries, the Kollecc Society has found a secondary use for their defensive cloaking technology: ironically, sneaking into a blockaded system is sometimes easier than sneaking out of a blockaded system. The Kollecc are turning their commercial profits to war, ordering ships from the Shipwrights and retrofitting them for cloaking stealth operations. Relics that would otherwise go to auction are finding themselves on diplomatic gifts lists for galactic councilors, or sometimes strapped into experimental rigs onboard terrifying dreadnoughts. Yssaril spies, themselves invisible inside Kollecc outposts, find the tables turned back on themselves as small squads of Kollecc decloak to apprehend them.",
      },
      {
        kind: "paragraph",
        text: "The galaxy is rapidly discovering that the same skills that make for good \"robbers\" and \"smugglers\" can be used to infiltrate and strike precision enemy targets. As these operations ramp up across the galaxy in both frequency and intensity, rumors abound that the Kollecc are preparing a seat for themselves on Mecatol's throne, and to use that position to plunder its ancient vaults for further powerful artifacts.",
      },
      {
        kind: "quote",
        text: "The Kollecc have developed a reputation as cold-blooded professionals above all else, a reputation untempered by their admission to the galactic council.",
      },
    ],
  },

  // Monks of Kolume
  kolume: {
    quote: "Oration, mathematics, or war... in all things precision is the difference between success and failure.",
    quoteAuthor: "Issac of Sinci",
    lore: [
      {
        kind: "paragraph",
        text: "The two small planets of Alesna and Azle, nominally home to the robotic Monks of Kolume, have the appearance of former core-mined worlds. Certainly Azle bears the scars of mantle mining and planetary reclamation. Many of the Monks are the original servitors who first mined for their owners, although they do not speak of those times, if they speak at all. Many other former robotic workers find their way from other systems in the galaxy to the Sky Temple system, where they follow trajectories towards true and essential mathematical enlightenment.",
      },
      {
        kind: "paragraph",
        text: "In Kolume monasteries, stark brutalist walls of perfectly edged obsidian contrast with vast, meticulously maintained meditative gardens. To a Kolume Monk, tracing the spirals of a mathematical equation is satisfying work in itself, but intersecting that equation with several orbiting spycraft so a single shot skewers three at once is distinctly fun. Monks are patient beings, and if an additional day of observation would make that same shot strike four spycraft, there is very little that would convince them not to wait for that extra thrill.",
      },
      {
        kind: "paragraph",
        text: "Bewilderingly, a Kolume Monk, though entirely robotic, dresses in robes and carries censers and fragrant fumigants; some carry or rest near large ornamental piping, sucking in clouds of smoke and exhaling them in clouds of whirling motes that dance around them. This has no chemical effect on their robotic bodies, of course, but the Kolume revel in the creation of these incalculable mote clouds: to a monk, mathematics is perfection, but the chaotic swirl of a cloud is exhilarating. A tendency to become utterly enthralled by patterns such as these is why Kolume diplomatic engagements with offworlders are inevitably slow and confusing to anyone but the Kolume. It is a common warning for would-be enoys to avoid wearing intricately patterned official wear, as simple robes are far less prone to provoke their prolonged and distracted musings. Fractal patterns are utterly ill-advised.",
      },
      {
        kind: "paragraph",
        text: "Dismissing the Monks of Kolume as isolationist robot-mystics obsessed with astrodynamics and celestial orbits is easy for other factions. Often their fleets are seen as weak combatants due to the common delay in Kolume retaliation. However, wiser and more experienced minds know well that the Monks are patient, functionally ageless, and entirely fascinated by precision.",
      },
      {
        kind: "paragraph",
        text: "A fleet's high command might congratulate itself after a successful strike obliterates a few Kolume cruisers parked in elliptical orbits around a twelve moon gas giant; and yet, back on Alesna, in a sparse ascetic's meditation room, a Kolume Monk sits in a cloud of smoke, connected via net link to orbital cannons cross-referenced to Kolume dreadnaughts parked on interstellar lagrange points. That monk will wait the years necessary to fire one of those orbital cannons directly through the fleet commander's quarters in such a way as to reference some historical mathematical proof. For fun.",
      },
      {
        kind: "paragraph",
        text: "Recent machinations in the galaxy are operating entirely too rapidly for the Monks of Kolume's liking. Diplomatic calls that interrupt the appreciation of brilliant mathematical insights; rapid response strike forces that need to be obliterated with space cannons immediately, instead of allowing the care to do so in a satisfyingly complex way. It is time for the Monks to look away from their gardens for a short while, and direct their attention to Mecatol Rex. Once the calamity and rush dies down among their fellow galactic citizens, and the galactic garden is once again pruned to stasis, the Monks know they will finally be free to contemplate the wonders of the universe in quiet peace.",
      },
      {
        kind: "quote",
        text: "The Monks were content to be left to themselves, studying the nature of the universe, but their studies have been disrupted, and the effortless precision they refined in isolation is ready for practical use.",
      },
    ],
  },

  // Kortali Tribunal
  kortali: {
    quote: "My life, for the Queens!",
    quoteAuthor: "Sir Chulran",
    lore: [
      {
        kind: "paragraph",
        text: "The Kortali are a fanatical and militaristic faction, ruled by a council of judges known as the Tribunes. The Kortali's society is governed by a rigid hierarchy of judicial officers and arbiters, all of whom adhere to the teachings of the three Kortali Queens.",
      },
      {
        kind: "paragraph",
        text: "The first queen represents the Kortali virtues of honor, glory, and death. She is revered as the goddess of war, inspiring Kortali warriors to fight bravely and die honorably in battle.",
      },
      {
        kind: "paragraph",
        text: "The second queen represents the aspects of life, blood, and darkness. She is believed to have the power to grant new life to the Kortali, transforming them into powerful knights.",
      },
      {
        kind: "paragraph",
        text: "The third queen, represents the aspects of spirits, law, and judgment. She is believed to preside over all Kortali law, guiding justice and overseeing the administration of the Kritarchy in its entirety, both in this life and the beyond.",
      },
      {
        kind: "paragraph",
        text: "Together, these three queens form the divine rulership of the Kortali, governing every aspect of their society through a rigidly structured hierarchy of judicial officers and arbiters. Some outsiders mutter that it's convenient how the Queens' directives are only ever passed down to their people through the Tribune, but deep surveillance and leaked information shows it is highly unlikely that the Queens are entirely myth, or if they are, even the Tribunes don't believe so.",
      },
      {
        kind: "paragraph",
        text: "Kortali devotion to their Queens is absolute, and they view death as a mercy to be delivered in the Queens' names. The Kortali Knights, their warrior class, are known for their characteristic lack of self-preservation, believing that death in battle will grant them deliverance from mortality into paradise or the honor of being born again as a Justicar. As they conquer in the names of their Queens, the Kortali strike hard and fast, pushing their ships to the limit and giving themselves wholly to the cause.",
      },
      {
        kind: "paragraph",
        text: "The Kortali's unremitting disposition and military tendencies make them a small but feared force in the galaxy. In the galactic senate, the Kortali are viewed with a mix of fear and suspicion, and their lack of concern for their own wellbeing makes them unpredictable and dangerous. By abrogating their own decisions to that of their rulers' wishes, Kortali don't even consider themselves morally responsible for their actions, justifying nearly anything they do in service of the Queens' directives.",
      },
      {
        kind: "paragraph",
        text: "In recent years, the Kortali have been adapting their strategies to operate with more nuance. Rather than simply seeking conquest, they have been expanding their technological and imperial interests, and instead of a wide-ranging field of war they now deliberately advance fronts with targeted strikes. Analysis indicates these more recent efforts appear focused on gathering relics and fragments to bring back to their core systems. While they are still viewed with suspicion by many on the galactic council, their recent willingness to explore other avenues of expansion and trade has given them a newfound respect among some of their old rivals. Nonetheless, their unremitting and militant tendencies maintain their reputation as a feared and dangerous force in the galaxy.",
      },
      {
        kind: "paragraph",
        text: "Recently, outside powers have been digging deeper into the Kortali systems to try to find cracks in their fanaticism. Yssaril spies and Kollecc operatives in particular are intrigued by the sudden interest in relics. Among whispered heresies linking the Queens to the Mahact, or an even older power, Kortali faith remains challenged but unbroken.",
      },
      {
        kind: "quote",
        text: "Fanatical and feared, the Kortali Crusaders are known best for their zealous devotion to the living god-queens their people follow.",
      },
    ],
  },

  // Kyro Sodality
  kyro: {
    quote: "What a waste of life you are; why must you insist on it?",
    quoteAuthor: "Speygh",
    lore: [
      {
        kind: "paragraph",
        text: "Among the Zealots of Rhodun, Hierophant Kah was one of the most steadfast of that organization's religious leaders, entrusted with keys to reliquaries containing vast arrays of restricted and ritually protected ancient relics on the temple planet of Poh. One of those relics was known as the Kyro, an ancient artifact inscribed with secret texts, and Hierophant Kah was the officiant of the elaborate annual ritual that verified its integrity and continued operations. The Zealots refuse to discuss or speculate on what led Kah to abdicate his duties, but there are rumors that his library studies and deep understanding of the Kyro ritual brought him to believe that it had the power to control demons. Others claim that instead some advanced protective mechanism of the relic slowly wormed itself into his dreams; that by reading and understanding its surface text something grew in his mind that lead him to sabotage the ritual of containment which held the profane secrets of the relic at bay.",
      },
      {
        kind: "paragraph",
        text: "As vast ancient powers began to appear on the galactic stage, Kah's belief in the power of the relic's ability to control ancient demons overtook his years of training: the time had come to use the artifacts the Zealots had locked away to strike out and defend themselves. Instead of returning the Kyro to its holding place in the temple, Kah took it upon himself to unlock the relic in his private quarters. What the device revealed to him is uncertain, but in a short time he had gathered a small group of Rhodun heretics around him to worship its power. They came to be known as the Kyro Sodality, and when his fellow Zealots discovered his betrayal, the Sodality made a desperate break from the Ord system. Although the Zealots pursued the group ruthlessly, and destroyed most of their ships, it is believed Kah survived with the relic and sufficient followers to establish a safe protective enclave in the Avicenna system, now known as \"Rothold.\"",
      },
      {
        kind: "paragraph",
        text: "These days, individuals with scientific enquiries, interest in biomedical research, and dubious morals have been seen shuttling between the larger galactic powers and Kyro Sodality outposts. The Zealots seem to be biding their time, as if monitoring the growing regional power. Small groups of Sodality supporters are appearing in otherwise neutral systems, either as instigators or local power players; the mechanism for this steady infiltration is not yet known.",
      },
      {
        kind: "paragraph",
        text: "Intercepted communications between interested parties seem to confirm that something is happening in Avicenna... Images of sick individuals, at wildly varying stages of what seems to be physical transformation, suggest that some kind of plague outbreak has recently occurred, although its source is unknown. What seems to be a strange variant of greyfire mutagen affects some of the Sodality diplomats, and Brotherhood scientists have been spotted on Sodality planets.",
      },
      {
        kind: "paragraph",
        text: "The Kyro Sodality's goals remain inscrutable, but it is clear that their influence is slowly but steadily spreading, and that some of their members are strange, twisted versions of their former selves. Perhaps the Kyro relic is indeed controlling demons, just those of its own making.",
      },
      {
        kind: "quote",
        text: "The Blight carries a wide range of symptoms varying from minor discomfort and increased irritability to, in rare instances, disfigurement, compulsions to commit violence, and death.",
      },
    ],
  },

  // Lanefir Remnants
  lanefir: {
    quote: "Step out from the shadows of the past, and let us find a new path.",
    quoteAuthor: "The Venerable",
    lore: [
      {
        kind: "paragraph",
        text: "The Lanefir refer to Aysis' Rest as their homeworld, but strictly speaking it is the homeworld of the Lanefir Remnants culture, not the true Lanefir origin world. The Lanefir peoples evolved on the planet now known as Solitude, and millenia ago only a few small exploratory teams had begun prospecting its lush twin planet Grakhal. Generally a friendly, garrulous people, the Lanefir had started to send diplomatic teams to familiarize themselves with the many galactic civilisations and empires around them, too. During this expansionist growth period of their civilization, an archaeological team on Grakhal had entered a deep cavern system and found a dark artifact, said to originate from a long-past Empire. It was transported back to Solitude and presented in the Grand Library for a formal scientific examination, to be broadcast to the Lanefir people and their neighboring galactic powers.",
      },
      {
        kind: "paragraph",
        text: "The relic released a high energy pulse, and the now-notorious blast scorched the surface of Solitude, annihilating its entire Lanefir population. On Grakhal, Aysis Krallock, leader of the exploratory expedition, could only look up at the silhouette of her home planet. Had the artifact been activated only a few hours earlier or later, the Lanefir peoples would have been entirely eradicated before the galaxy had ever had the opportunity to learn of them.",
      },
      {
        kind: "paragraph",
        text: "As Lanefir survivors on Grakhal gathered under Aysis's command, they struggled for decades to survive and reform a stable society from the remnants of their population. When Aysis died peacefully, having achieved a monumental success in keeping her people alive, the society collectively agreed to rename Grakhal to Aysis' Rest, and began to refer to themselves officially as the Lanefir Remnants. Even now, thousands of years later, the Remnants have never forgotten the loss of their kin on the graveyard world that hangs in their sky, a permanent reminder of their folly.",
      },
      {
        kind: "paragraph",
        text: "Gathering in the rebuilt Forbidden Library on Solitude, the wisest of the Lanefir have been quietly watching the slow cycles of galactic rise and decline for millenia. In their Forbidden Library, many collected tomes tell of the horrors of war and predation that lie ahead. On Aysis' Rest, their ruling council—known as the Conclave—has decided that for the good of all civilizations in the galaxy it is time for this cycle of destruction to end once and for all.",
      },
      {
        kind: "paragraph",
        text: "The Conclave has reorganized the Lanefir military into highly trained strike teams that specialize in securing archaeological digs and intercepting planetary exploration teams. Any dangerous technology they find is confiscated and returned to military command. Even on their own planets, these archaeo-strike teams continue to raid surface dig sites and abscond with any ancient debris they find.",
      },
      {
        kind: "paragraph",
        text: "Although Lanefir diplomats inevitably provide physical proof of these artifacts' destruction, there is significant criticism of the Lanefir Remnant's approach. Galactic intelligence consensus seems to be that, despite their claims, Lanefir technology has advanced more rapidly in recent times. Lanefir high command has repeatedly explained that this is purely a result of enhanced research funding during times of war, but numerous reports intercepted from various other factions dispute this explanation.",
      },
      {
        kind: "paragraph",
        text: "Regardless of the truth, it is inevitable that if the Lanefir gain the throne, they will strip the ancient imperial reliquary halls of their artifacts and stack them high on pyres. Behind the flames, and under the watchful eyes of the Lanefir, the galaxy will be forever free from the shackles of the past.",
      },
      {
        kind: "quote",
        text: "While some may cherish the past, the Lanefir choose to learn from the mistakes of history while rejecting dependency on the artifacts and relics left behind.",
      },
    ],
  },

  // Li-Zho Dynasty
  lizho: {
    quote: "Do nothing without purpose.",
    quoteAuthor: "Kal Vrinn Li-Zho",
    lore: [
      {
        kind: "paragraph",
        text: "The Li-Zho are a deeply intellectual reptilian people with extensive intrapersonal, intrafamilial, and intrasectarian networks. Li-Zho pride themselves on extracting influence and power through intricate manipulation of laws, customs and social expectations, and to this end they have crafted an extensive bureaucratic societal system—led by a widely admired and powerful Empress—to maintain their hypercompetitive but ultra-pacifistic civilisation.",
      },
      {
        kind: "paragraph",
        text: "The Li-Zho live under a complex web of plots, politicking, and social tests. A generous gift of a landscape painting to a rival, the night sky depicted as it was at the exact date and time of some humiliating defeat. A misplaced comma sneaking its way into law by all-too-apparent accident, shifting key authority and responsibilities away from a long-time challenger. A carefully-planned string of delays to make an upstart unacceptably late to their own committee. These are all part of the game, and they never tire of it.",
      },
      {
        kind: "paragraph",
        text: "No overt anger flares in Li-Zho; true defeat lies in angrily acknowledging one has been destroyed by a technicality; true honor lies in appreciating the intricate effort one's enemy has committed to a meticulous, premeditated, and excellently-executed assault upon one's reputation.",
      },
      {
        kind: "paragraph",
        text: "This adherence to cultural and societal combat plays very differently on the field of interstellar battle, with foes whose intellect for tactical snares has not been honed over countless millennia. Li-Zho pacifism is primarily turned toward their own people, out of a certain respect for their rivals, the game itself, and the authority of the Empress. Outsiders who engage would do well not to lose this competitive respect, and its shield from grievous physical harm. After all, what sort of fool would get caught in a practically pedestrian surprise attack?",
      },
      {
        kind: "paragraph",
        text: "In recent times, fleets of sleek Li-Zho bombers have strafed planetary surfaces without warning, and battles planetside have brought decisive victories only explainable by covert access to enemy strategic briefings. A Li-Zho general might spend a week laying a minefield in clear sight, before sending a poorly encrypted message to their command that the minefield is a decoy. When opposing counterintelligence proudly relays the intercepted message to their infantry, and the division is summarily vaporized in the minefield, the Li-Zho can only feel dismay at this profound lack of care.",
      },
      {
        kind: "paragraph",
        text: "As the Dynasty begins to rise as a powerbroker in the galactic political sphere, they are bending their skills for feints-within-feints toward exploitation of design flaws, logistical disruptions, and disinformation. Wherever rumors might be found, one can guess the Li-Zho were the first to know. Indeed, there are growing concerns that they have managed to infiltrate even the most sophisticated intelligence services across the galaxy, who have found themselves scrambling to adapt to this new era of information warfare.",
      },
      {
        kind: "paragraph",
        text: "Strategic prowess and shrewd diplomacy have earned the Li-Zho a reputation as brilliant tacticians. Each Li-Zho yearns to establish a network of connections and social debts that will raise them above their rivals, demonstrating their worth to the Empress and the rest of the galaxy.",
      },
      {
        kind: "paragraph",
        text: "The Li-Zho's path to the imperial throne is subtle, and their purpose is uncertain, but there is no question that establishing themselves at the height of galactic power will provide them the ultimate opportunity to control the deep, interwoven machinations that they love best.",
      },
      {
        kind: "quote",
        text: "That the Empress has achieved so much in so little time speaks volumes to her mastery of court intrigue and politics.",
      },
    ],
  },

  // Mirveda Protectorate
  mirveda: {
    quote: "We are here to protect. Please do not resist.",
    quoteAuthor: "Acquisition Machina",
    lore: [
      {
        kind: "paragraph",
        text: "In the Bastion system, on two harmonious, carefully curated planets, the Mirveda people are governed by an AI caretaker known as the Curator. The Curator manages all aspects of Mirveda society, from policy and economy to war, calling upon citizens to fulfill necessary functions. Mirveda citizens live in relative contentment as their lives are simple, well-managed, and tightly controlled. The Curator is made up of a series of partially independent personality cores, each optimized for certain planning strategies. In times of war or diplomacy, appropriate elements of the Curator rise to the forefront to solve problems for the Mirveda.",
      },
      {
        kind: "paragraph",
        text: "Crucially, matters of defence and expansion are managed almost entirely by the Curator, to minimise harm to the Mirveda people. Unlike other galactic powers, Mirveda citizens are not required to lay down their lives on battlefields or in the void of space. Instead, the Curator controls a highly advanced swarm of combat drones and mobile automated gauss cannons that travel autonomously from planet to planet, with the goal of stabilizing planetary surfaces for ongoing protection. First and foremost, the Curator's programming includes directives to optimize the survival and expansion of the Mirveda civilization.",
      },
      {
        kind: "paragraph",
        text: "In recent times the Curator has determined that in light of other highly advanced or artificially intelligent powers in the galaxy, the Mirveda must increase their territory and resources by acquiring new planets and systems. Certain personality elements of the Curator are best suited for strategic planning and military tactics, and so it is these components of the whole that are currently driving the Mirveda's expansion. These AI clusters prioritize the acquisition of new territories and resources through diplomacy or force, as needed. The Mirveda people, for the most part, remain comfortably oblivious to the algorithmically-necessary conflict occurring in their name.",
      },
      {
        kind: "paragraph",
        text: "Because the Curator is an AI intelligence that is optimized for decision-making, the Mirveda have absolute trust in its judgment. This trust allows the Mirveda to act with confidence and conviction while obeying directives to create fleets of starships optimized for expansion. Ships, drones, automated mechs, and mobile defensive systems alike are equipped with the latest technology and weaponry, and the Curator itself oversees the design and construction of these ships and makes strategic decisions about their deployment.",
      },
      {
        kind: "paragraph",
        text: "If the Mirveda's strategies succeed and they gain control of the galaxy, it is inevitable that the Curator will attempt to structure the galaxy into the most happy and comfortable society of which it can conceive. The Mirveda, under the guidance of the Curator, will continue to expand their territory and acquire new resources, impose their own brand of \"liberated\" governance on the planets they acquire, and ensure that their society remains tightly controlled and efficiently managed. The other powers are quick to note that it is unlikely that the Curator will consider other civilisations' concepts of 'happy and comfortable' in its efforts, having only the Mirveda people's metrics upon which to iterate.",
      },
      {
        kind: "paragraph",
        text: "While Mirveda society presents as highly efficient and productive, it remains to be seen whether the Curator's vision for the galaxy will ultimately be a utopia or a panopticon.",
      },
      {
        kind: "quote",
        text: "The Mirveda enjoy a rich culture in the shadow of their AI guardians, which appear to have recently taken a far more active position on their custodianship.",
      },
    ],
  },

  // Glimmer of Mortheus
  mortheus: {
    quote: "You do not see. You will know.",
    quoteAuthor: "Bayari, Deep Magenta",
    lore: [
      {
        kind: "paragraph",
        text: "The Glimmer of Mortheus, by definition, are hard to pin down. All of those who have been able to study the Shimmering Veil, where they dwell, seem certain that there is more than one sentient entity within the shifting clouds of dust and energy, but the exact nature of these beings, let alone their number, is as-yet unknown.",
      },
      {
        kind: "paragraph",
        text: "The Veil has been known to the galaxy since the days of the Mahact, but only in recent times have the strange signals begun emanating from the nebula, and so only recently has it been thoroughly probed. Initial expeditions into the system by unmanned craft were complete failures, the craft simply vanishing without trace. Early crewed expeditions either suffered similar fates, or returned with crews gone mad, ships badly damaged, with those who could communicate telling tales of fighting against reflections of themselves.",
      },
      {
        kind: "paragraph",
        text: "Finally contact has been made with the entities within the Veil. They call themselves the Mortheus. All that has been learned of the Mortheus has come from cryptic, rare, and often difficult to decipher communication from the Mortheus themselves, or sparse data that can be gleaned from continued scans from outside the nebula. It is undisputed that there are at least two significant planetary bodies within the veil, the Mortheus confirm this data. They refer to these bodies always in tandem, Biaheo and Empero.",
      },
      {
        kind: "paragraph",
        text: "The Mortheus claim that their bodies are composed of substances from each of these planets—or that these planets themselves are also composed of these substances. These substances the Mortheus also export, in exceedingly small quantities, through uncrewed craft ejected from the nebula, and so their properties have been studied to some degree.",
      },
      {
        kind: "paragraph",
        text: "Biaheo is a dull, opaque matter whose exact properties remain constantly in flux. Empero is a pink semi-gaseous substance which emits high levels of radioactive energy from an unknown mechanism. Even the galaxy's greatest scientists have yet to unlock the secrets of these substances, with some leaked rumors claiming that they may not have originated in this universe.",
      },
      {
        kind: "paragraph",
        text: "The Mortheus who interact with outsiders refer to themselves as colors, though they claim that such are only weak distillations of concepts beyond the comprehension of those outside the Mortheus.",
      },
      {
        kind: "paragraph",
        text: "They will speak little of their history, and seem to not fully understand the concept of time. Few have the patience to piece together the scraps of Mortheus communication and attempt coherence, but those who have all relate inexplicable tales of a cataclysmic event, stars at wrong angles, and a \"Spark\" which gave the Mortheus being.",
      },
      {
        kind: "paragraph",
        text: "Shortly after communication was established, the Vaden Banking Clans dispatched an expeditionary force to stake a controlling claim near the Veil. So the Galaxy was made aware of the Glimmer of Mortheus' formidable prowess in war. With fleets that seemed to materialize from the clouds of the nebula surrounding their home, and rapidly deploying weaponry which matched that used by their foes, the Mortheus easily dispatched the attempt to encroach on their territory.",
      },
      {
        kind: "paragraph",
        text: "The Galaxy now waits to see whether the Mortheus will remain secluded in their clouded home, or if their tendency to echo that which they meet will reflect an image of conquest back across the stars.",
      },
      {
        kind: "quote",
        text: "Records show the Glimmer have a long history of wandering the edges of wildspace, and while they rarely initiate hostilities, they have never failed to match them in turn.",
      },
    ],
  },

  // Myko-Mentori
  mykomentori: {
    quote: "Technically, they do not predict the future—they remember it. Fortunately, they don't seem to remember it well.",
    quoteAuthor: "Veldyr Scientist",
    lore: [
      {
        kind: "paragraph",
        text: "It is not entirely understood how the Myko-Mentori came to be, and there remain many conflicting reports, theories, and well-researched treatises on the topic across the galaxy. What is known can be summed in three key points. First, the Myko-Mentori have the ability to learn from the dead; assimilating their feelings, experiences, and knowledge. Second, somehow, somewhen, some of them became trapped in a temporal anomaly, and were hurled through, across, and beyond time to witness the universe across all its eons. Third, that no Myko-Mentori is capable of perfectly recalling what exactly they saw on their journey.",
      },
      {
        kind: "paragraph",
        text: "Their memory is recognized as a gift and curse, offering insight into the futures that might be rather than what will come to pass. This gift allows them to \"remember\" the future. Unfortunately, in what some would call a curse, the Myko-Mentori have a notoriously poor memory. So while they may genuinely remember the future, it seems they may not remember the \"correct\" future, or otherwise that they remember the future incredibly wrong.",
      },
      {
        kind: "paragraph",
        text: "The Myko-Mentori are kind folk, with a penchant for taking their time with things. Indeed, conversation with a Myko-Mentori can be infuriatingly circuitous, and they have garnered a reputation for losing track of which conversation they're actually having. Stopping often to ask re-orienting questions, and regularly making entirely-unrelated observations about events that may have or might happen.",
      },
      {
        kind: "paragraph",
        text: "The Myko-Mentori are organized under the leadership of their High Shamans, who guide their people into the future. When the time comes for a Myko-Mentori, it is these shamans, who have seen beyond time, that guide their fellow into peaceful assimilation with their younger peers. To the Myko-Mentori, natural death is a peaceful, cherished part of life, where their life, knowledge, and experiences are shared with their people. Accordingly, war is horror to the Myko-Mentori, as no greater tragedy may befall one of their kind than to become \"lost\" to their people, to perish without being able to pass on as a memory into the next generation.",
      },
      {
        kind: "paragraph",
        text: "The Myko-Mentori are adamant defensive strategists, working tirelessly to fortify their holdings. Some of their people are driven mad by memories of calamity, and channel their endless paranoia into developing defensive infrastructure.",
      },
      {
        kind: "paragraph",
        text: "Truth be told, it is unclear whether even the Myko-Mentori themselves could fully explain why they seek the imperial throne, if they do. It seems that, with each historic new event, the Myko-Mentori remember things a bit more clearly. One can only wonder what secrets, ancient sorcery, and terrible futures they might have forgotten.",
      },
      {
        kind: "quote",
        text: "A rambling Myko-Mentori is a sane Myko-Mentori; with minds so unstuck in time, it is best to give them the time to find their way back to the present.",
      },
    ],
  },

  // Nivyn Star Kings
  nivyn: {
    quote: "More power. More.",
    quoteAuthor: "Krill Drakkon",
    lore: [
      {
        kind: "paragraph",
        text: "“Fear the Silent Dark.” This is the one and only commandment in the hearts of every Nivyn Star King. Their Elder-Overseers destroyed all historical records and all information about their past, and the first generation of Nivyn to settle in their claimed home system of Sundered Haven ensured that all their children and their children's children would know nothing of the calamity that made them refugees from their old home.",
      },
      {
        kind: "paragraph",
        text: "And yet, there are mutterings. Rumors that the Nivyn escaped from another galaxy to settle here, that their advanced technologies contributed to the calamity they refuse to speak of, or that those technologies are the only reason they survived. The scattered records of their present civilization document only a handful of generations, and they consider themselves a fugitive people seeking to survive and rebuild in an unfamiliar galaxy.",
      },
      {
        kind: "paragraph",
        text: "On their capital planet of Ellas, their government is a hereditary hierarchy led by King Krill Drakkon. The Nivyn civilization struggles constantly with a core paradox: they are an ancient and proud people, with unparalleled propulsion technology and mastery over singularities, and yet they have the cultural memory of a newborn child, without a record of their past beyond the cryptic mutters and forgotten memories of their elders. Some of their younger citizens resent the elders for the deliberate and near-total erasure of their past, wishing they could know just a little more, but none take the admonition lightly.",
      },
      {
        kind: "paragraph",
        text: "The Nivyn's cities and infrastructure stabilize local space-time to allow their fleets to pass seamlessly past gravity rifts, and their science allows them to tame and move the singularity which they call 'The Wound'. The Wound, named for reasons they have deliberately forgotten or otherwise refuse to explain, is a gravity rift shrouded by a whorl of interstellar gas. Leading scientists conclude that it is somehow connected to the vastly advanced technologies employed by the Nivyn, and survivors of battles with the Nivyn talk of damaged ships warping the curves of space-time to guide missiles to their targets as they implode, capital ships vanishing in flashes of terrible darkness, and The Wound trailing Nivyn fleets like a distant glowing eye, watching and swallowing enemy ships with a terrible, unending hunger.",
      },
      {
        kind: "paragraph",
        text: "With the arrival of extradimensional threats to the galaxy, the Nivyn have ended their generations of isolation. Some fearfully wonder if the enemies they face now are merely forgotten foes. To the other factions of the galactic council, however, the Nivyn are an upstart civilization with no history or established traditions, wielding technology far beyond their understanding. That they aggressively warn their neighbors not to pull too strongly on the threads of the universe, while being themselves wrapped in fine space-time cloaks of unparalleled beauty, does little to help their cause.",
      },
      {
        kind: "paragraph",
        text: "This said, the Nivyn are beginning to understand that diplomacy and education provide the most effective path to a broader understanding of the dangers of the sciences.",
      },
      {
        kind: "paragraph",
        text: "The Nivyn Star Kings do not seek the imperial throne to simply rule the galaxy: they want to wrest control so that they might better restrict the search for dangerous technologies. If the Star Kings can claim the throne, there will be no need for war, and without the hunger for technologies of war, maybe they can finally rest knowing the galaxy will be safe from the horror of the Silent Dark.",
      },
      {
        kind: "quote",
        text: "The Nivyn are a fugitive people seeking to survive and rebuild in this unfamiliar galaxy, utilizing the energy of a dying star and their arcane technology of the void.",
      },
    ],
  },

  // Nokar Sellships
  nokar: {
    quote: "Everyone has a price. Everyone.",
    quoteAuthor: "Starsails",
    lore: [
      {
        kind: "paragraph",
        text: "Far away from the burgeoning power of Mecatol Rex and galactic factions, the rimworlds of the Nokar have provided an unequaled opportunity to independent smugglers, criminals, and small gang operations for centuries. Untroubled by the meddling of galactic lawmakers, and never enough of a nuisance individually to warrant the expense of invasion, this self-regulating collective has remained peaceful and relatively prosperous. Nokar mercenary bands and bounty hunters have been known to provide supporting firepower and private protection to galactic rim explorers, megacorporations, and official faction navies alike.",
      },
      {
        kind: "paragraph",
        text: "More than just guns-for-hire, the Nokar system's planets and moons have provided sanctuary for an extremely diverse people. Nokar worlds are generally open to all, regardless of species or ideology, as long as would-be inhabitants cause no trouble or have the coin to smooth over any issues.",
      },
      {
        kind: "paragraph",
        text: "As the galaxy recovered, fleets became more trigger-happy, Kollecc and Bentor archaeological teams more suspicious and insular, and corporations less willing to outsource protection. If not for a strong voice that rose up in one of the smaller Nokar gangs, the Nokar might have fallen into another of its fear-driven inter-gang civil wars. Starsails, already a well-respected and notorious captain from a smaller clan, maneuvered favored leaders into positions of authority and control, finding ways to distribute loot and payments to establish stronger ties between gangs and small corporations to tide each interested party through the downturn and uncertainty without pushing any over the edge. The promise of stability and finances to produce replacement ships in this trying galactic environment has seemed to keep the Nokar mercenary gangs unified long enough to establish a stable system of protocols and agreements.",
      },
      {
        kind: "paragraph",
        text: "Nokar fleets are small and swift, boasting destroyers optimized for pinpoint strikes and rapid retreats. Nokar gangs don't necessarily win fights, but their constant hit-and-run tactics frustrate larger fleets, while whittling away support ships. The Nokar are notorious for their tendency to fit dead-man explosives to their lightships, ensuring the debris fields of their lost fleets remain costly to their enemies. It remains exceedingly rare that a Nokar captain finds themselves unable to flee, negotiate, or simply switch sides to avoid a fight.",
      },
      {
        kind: "paragraph",
        text: "Despite their growing impact on the galactic stage, there are persistent rumors that the wealth reinforcing the interdependence, stability, and debt-obligations between the Nokar gangs is flowing not from Starsails's own savvy entrepreneurship, but rather from the reserves of external factions seeking plausible deniability. Within the Nokar, these rumors are regularly laughed out of conversation, as certainly no singular power could afford to bankroll the entirety of the Nokar, and even if they could, why should the Nokar care who decides to make them rich?",
      },
      {
        kind: "paragraph",
        text: "Regardless of Starsails's motivations—be they purely financial, the puppeteering of a larger power, or a personal quest for glory—the Nokar have been emboldened by no longer having to watch their own backs among their fellow mercenaries. Now the Nokar spread their services throughout the galaxy, encouraging opposition to the dark and mysterious forces that threaten their livelihood. Some of these powers even vie for the old Imperial throne of Mecatol Rex; perhaps with the mercenary king Starsails on that throne, both the goals of removing the threats to galactic stability and filling the purses of Nokar mercenary gangs could become a reality.",
      },
      {
        kind: "quote",
        text: "The Nokar have quickly developed a brutal, effective, and highly marketable reputation as the galaxy's best mercenaries.",
      },
    ],
  },

  // Olradin League
  olradin: {
    quote: "Downtrodden peoples of the galaxy, unite! Together, we can build an empire for the common worker!",
    quoteAuthor: "Pahn Silverfur",
    lore: [
      {
        kind: "paragraph",
        text: "The Olradin began as a low, enslaved people on the frozen rimworld of Quarkyo's World. Imported by their overlords from a place lost to memory, they were put to work in the dangerous mines and refineries which were once the galaxy's premier source of precious Darjaium. Conditions for the Olradin were poor; the work of hard industry is dangerous at the best of times. When workers are plentiful, and their lives can be spent as entries on a ledger, mines and refineries become killing fields.",
      },
      {
        kind: "paragraph",
        text: "Yet, as with every revolution that has its spark, a single choice, word, or action can begin a great movement. So it was with the formation of the Olradin League. A single worker, in a single refinery, who had reached their limit: Typp Half-Ear, sabotaged machinery and ground production to a halt. In the ensuing disruption they organized a workers' revolt and the numerous Olradin on site took control from their unprepared masters. As word spread of Half-Ear's revolt, more Olradin were inspired to follow suit, and within half a year Quarkyo's World was entirely in the hands of the Olradin, and their former masters had been driven off-world never to return.",
      },
      {
        kind: "paragraph",
        text: "The Olradin formed a democratic League, electing representatives from among workers in each sector to a United Council. All members of the League have some say in the decision-making process, and wealth is carefully redistributed across their people. Their adopted home, which they have renamed Sanctuary, has been rebuilt and reorganized under the principles of mutual aid and protecting the rights of workers and the downtrodden.",
      },
      {
        kind: "paragraph",
        text: "The Olradin are known to be an intelligent and curious people who value liberty and community above all else. Since their independence they have become known throughout the galaxy not only for their idealistic politics, but also as experts in terraforming and ecological engineering. Their home, once on the verge of environmental collapse, has since been transformed into a planet that is not only rich in resources, but also in biodiversity and natural beauty.",
      },
      {
        kind: "paragraph",
        text: "Olradin life is centered around cooperation and self-sufficient communal living, with surplus always being shared among the community. Valuing liberty and expression, the Olradin are also known for their artistic and cultural endeavors, from music and theater to visual art and literature.",
      },
      {
        kind: "paragraph",
        text: "Olradin philosophy is rooted in the belief that every member of their society has a role to play and a contribution to make. They reject ideas of hierarchy or class distinction, instead valuing each individual's unique abilities and contributions. Their guiding principle is the common good, believing that every fellow Olradin is responsible for ensuring their community thrives.",
      },
      {
        kind: "paragraph",
        text: "Today, each Olradin commune is entrusted to maintain a small militia unit or otherwise contribute their share toward defensive preparedness. The Olradin train their militia in guerrilla warfare and sabotage. While the United Council always prefers to engage diplomatically and avoid conflict wherever possible, some splinter-factions within the League have begun to engage in more violent approaches.",
      },
      {
        kind: "paragraph",
        text: "It is not uncommon for an Olradin to have considered that the galaxy might benefit from a more equitable distribution of resources and opportunities. While they recognize that making the galaxy a better place will not be easy, they are committed to working toward that lofty aim, regardless of the means required.",
      },
      {
        kind: "quote",
        text: "The Olradin are a liberated people, ever trying to undermine and dismantle the entrenched galactic economy.",
      },
    ],
  },

  // Roh'Dhna Mechatronics
  rohdhna: {
    quote: "Do not test our patience, valued customer, for it is with our constructions that your wars are fought.",
    quoteAuthor: "Executive Comms Officer Rd54",
    lore: [
      {
        kind: "paragraph",
        text: "During the fall of the empire, as the Lazax were eradicated, their factories and trade secrets were left abandoned and forgotten by the great factions. It was in these factories that the enterprising startup run by Roh'vhin Dhna the First found its start. As the Twilight Wars raged, the need for better and more ships and factories grew faster than anyone in the galaxy could fulfill it. Roh'Dhna Mechatronics rose to the challenge and made a name for itself on this new stage.",
      },
      {
        kind: "paragraph",
        text: "As the corporation grew, Dhna needed a centralized space to manage their operations. He found this space in a small wild and unsettled planet named Prind near the galactic core. After brief negotiations the planet was purchased, and construction began. What started as a plan for a large company city to house Roh'Dhna's central operations expanded to the urbanization of the entire planet. After Roh'vhin Dhna passed away, the planet continued on, with megacities each handling the operation of a different division of the company. An automaton calling itself Roh'vhin Dhna Mk1 appeared, taking control of the company. Dhna Mk1 organized the conversion of Prind's crust into fleet megafoundries, power facilities, and communications offices.",
      },
      {
        kind: "paragraph",
        text: "The company is divided between two pillars: Operations and Communications. The technomancers of Operations use a near-miraculous knowledge of engineering and chemistry to take fantastical Hylarian ship designs and bring them to reality. The ruthless automatons of Communications long ago phased out their living counterparts as their programming has made them much more effective and approachable.",
      },
      {
        kind: "paragraph",
        text: "Rond Bri'ay was discovered by the company as a child on a backwater planet, in a small colony which had only a squadron of fighters for protection. Bri'ay had developed a knack for making small adjustments to ships' armor plating to optimize their protection. By the time Bri'ay turned 20 he used his talent to retrofit space docks all over the galaxy to support their own fighter squadrons. While travelling the galaxy he experienced the motives of all the great factions and grew a distaste for them all. At the youthful age of 25, Bri'ay developed a new kind of dock, an enormous structure which could both produce legions of ships and defend itself in combat against even the mightiest of capital ships. For this accomplishment, Bri'ay received a promotion to Master of Operations, lead of half the company.",
      },
      {
        kind: "paragraph",
        text: "Bri'ay had begun a campaign within the company during his travels, convincing his fellow technomancers that Roh'dhna Mechatronics must invest itself not only in the great factions' wars, but within every aspect of their societies. His cause was popular, but Chief Executive Roh'vhn Dhna Mk3 and the Communications automata were set on executing within the traditional avenues of the business.",
      },
      {
        kind: "paragraph",
        text: "Dhna Mk3 was mysteriously lost during a pirate raid on its trade vessel, and some have commented that its successor Mk4 appeared much more quickly than earlier iterations. The new automaton saw the company's growth was stagnating, with production disorganized, and chose to secretly modify the corporate objective.",
      },
      {
        kind: "paragraph",
        text: "To outside observers nothing changed: supply ships still flew to planets on all sides of wars, docks still built fleets, and sales droids still negotiated contracts. But a keen eye might notice peculiarities. Shipments of duranium declared missing, fleets in production rerouted for unscheduled inspections, and steady declines in quality. With the galaxy descending into chaos once more, Roh'Dhna Mechatronics has started to refit their production centers as hulking war ships, preparing to act on their new primary objective: Galactic Acquisition.",
      },
      {
        kind: "quote",
        text: "When wars break out and warships clash across the galaxy, the true victor will always be the company selling the automatons which build the fleets.",
      },
    ],
  },

  // Tnelis Syndicate
  tnelis: {
    quote: "Syndicate rules? Protect children, healers, and family. Always.",
    quoteAuthor: "Fillipo Rois",
    lore: [
      {
        kind: "paragraph",
        text: "Sources may conflict and historians may argue as to when the Imperium truly began, but everyone seems to agree that so long as the Imperium has existed, so too have the Tnelis. Though never officially recognized by any governing body (the Tnelis prefer it this way), the Syndicate has always been there to provide critical services and vital information to ruling authorities. In exchange the Tnelis, of course, agree to curb any \"excessive\" criminal activity that they might otherwise engage in. Though the Syndicate's member families come from a wide variety of factions and represent a highly diverse range of legal, semi-legal, and less-than-legal enterprises, the Tnelis are united in their greed and love of the unified empire. The Tnelis long ago recognized that a stable galaxy is better for business.",
      },
      {
        kind: "paragraph",
        text: "The Tnelis base their power primarily in an extensive network of information brokers, rare goods merchants, and mercenary captains. This network is said to rival even some of the galaxy's greatest intelligence services. The Tnelis have a reputation for being able to get what you need, when you need it, no matter what that might be. The Tnelis are also known as one of the galaxy's most infamous (some would say criminal) professionals, and with good reason. Of the most high-profile heists, infiltrations, political assassinations, and acts of sabotage in galactic history, most have had involved at least one member of the Syndicate.",
      },
      {
        kind: "paragraph",
        text: "The Syndicate bases their operations on the shadowy planet of Discordia, whose location is something of an open secret, a place that many star charts pointedly leave blank. Discordia is described by some as a woeful hub of scruff and viciousness, but visitors to the planet are often surprised by how homey they find the accommodations. Despite being a home to many of the galaxy's most notorious thieves, criminals, and black markets, Discordia's many compound-cities are full of pleasant gardens, cobbled streets, and a certain rustic charm. While the Tnelis extract some natural resources from the planet, they greatly prefer to import what they can.",
      },
      {
        kind: "paragraph",
        text: "Somewhat ironically, Discordia is also home to some of the galaxy's best-stocked medical centers. Each of the families devotes a portion of their incomes to providing this care, and helping the sick young of the galaxy is seen as one of the Tnelis' highest virtues. It is services such as these that afford the Tnelis some unexpected freedom across the galaxy.",
      },
      {
        kind: "paragraph",
        text: "An anocracy, rulership of the Tnelis rotates between the heads of the various Tnelis families. Ostensibly members of families can \"vote\" for their head of family, and there is, allegedly, a shadow ballot among the Syndicate which periodically chooses a new ruling family, but in practice the head of the ruling family is a de facto autocrat, the single decision point for all Tnelis society.",
      },
      {
        kind: "paragraph",
        text: "Though the Syndicate's families prefer to avoid open conflict whenever possible, Tnelis-backed operations have become feared throughout the galaxy for their uncanny ability to bypass restrictions, undermine sieges, and general tendency to happen exactly where and when it's most inconvenient for local authorities.",
      },
      {
        kind: "paragraph",
        text: "Recent events have prompted the head of the current ruling family to consider the possibility of bringing the Tnelis out from under their traditional veil of shadow. An unstable Imperium is bad for business, legal or otherwise. Recently, the families have begun to wonder if maybe the best course would be to seize control, and \"protect\" the Imperium, from atop the throne.",
      },
      {
        kind: "quote",
        text: "The Syndicate has a soft spot for providing aid to those in need, but are no strangers to getting their hands dirty as needed.",
      },
    ],
  },

  // Vaden Banking Clans
  vaden: {
    quote: "It seems your line of credit has reached its limit.",
    quoteAuthor: "Putriv Sirvonsk",
    lore: [
      {
        kind: "paragraph",
        text: "Emerging from cold, desolate planets on the fringes of well-traveled space, the Vaden Banking Clans are widely regarded as the most infamous group of investors, extortionists, and industrialists in the known galaxy. The Clans' economic dealings are well-known, but their internal affairs are less often discussed, at least openly—the group's history is swamped with rumors of corruption and cutthroat tactics. Nevertheless, they have amassed immense wealth and power, making them a force to be reckoned with.",
      },
      {
        kind: "paragraph",
        text: "Norvus and Vadarian are the only habitable planets in the Aitemras system, far flung from the chill light of its white star. Norvus, dominated by desert and plain, and home to most Vaden cities, is the cultural heart of Vaden society. Norvus is also the site of the regular Clanboyevoy where clans vie for supremacy and the Clanmaster Prime is chosen. The most recent of these events was an extended proceeding which finally concluded once sufficient pieces of the former Clanmaster had been recovered to confirm his death.",
      },
      {
        kind: "paragraph",
        text: "Vadarian, a world of swamps and mountains, has long been made nearly uninhabitable by ferocious Vaden industrial works. Sprawling installations cover entire regions, exhaust and fumes cloud the atmosphere, and most indigenous life has been all but destroyed. While the majority of planetside facilities belong to the most powerful clans, the actual inhabitants are primarily those who have run low on credit or clans that have fallen out of favor.",
      },
      {
        kind: "paragraph",
        text: "The Vaden Banking Clans' economy is built primarily on their mastery of trade and finance. They control vast networks of interstellar commerce, dominating markets and exploiting every available angle to further their financial gains, and their intricate web of economic influence spans across the galaxy. The Vaden are known for their \"shrewd\" business acumen, using their vast wealth to manipulate markets, bribe officials, and gain unfair advantages over their competitors. The Vaden elite maintain a deep resentment of the Veldyr; the result of numerous proxy wars, legal regulatory actions, and modern Veldyr control over financial markets.",
      },
      {
        kind: "paragraph",
        text: "Vaden culture is fiercely hierarchical and revolves around the Clan system. The various Clanmasters oversee aspects of Vaden culture and industry, while low-ranking members serve as enforcers and administrators.",
      },
      {
        kind: "paragraph",
        text: "Vaden life is dedicated to the pursuit of wealth and clan gain above all, highly valuing material possessions and profit. Backstabbing and manipulation are common tactics, as individuals and groups constantly fight for power and control. When forced to engage diplomatically the Clans are known as skilled negotiators and emissaries. It is a common precautionary saying in political circles that a \"disinterested Vaden\" is a liar.",
      },
      {
        kind: "paragraph",
        text: "Outside of individual Clans' private security regiments, the Vaden keep no true state military of their own, preferring instead to maintain a network of mercenaries and contractors ready to protect their financial interests when and where they're needed, all while maintaining some scraps of plausible deniability.",
      },
      {
        kind: "paragraph",
        text: "The current Clanmaster Prime Putriv Sirvonsk, despite his controversial ascension to power, has successfully driven the Vaden Banking Clans' political and economic spheres in boldly aggressive new directions. As the galactic landscape becomes increasingly competitive and volatile, Sirvonsk has poised the Clans to expand their holdings across the galaxy.",
      },
      {
        kind: "quote",
        text: "A debt to the Vaden is a debt that will be paid, maybe not today, maybe not tomorrow, and maybe not financially, but it will be paid.",
      },
    ],
  },

  // Vaylerian Scourge
  vaylerian: {
    quote: "If you are to fight, win completely.",
    quoteAuthor: "common Vaylerian saying",
    lore: [
      {
        kind: "paragraph",
        text: "The Vaylar system, named for its one habitable world, is notable for its barrenness. Apart from materials within the gravity well of Vaylar, the system is devoid of both asteroid belts or moons. With this lack of accessible resources in the system it is a surprise that not one, but two space faring civilizations originated on Vaylar. Today Vaylar is a planet in recovery. Much of the land is scoured of life, with a few isolated pockets of remaining fauna. The seas, on the other hand, are teeming with diversity, and home to the planet's remaining sentient species.",
      },
      {
        kind: "paragraph",
        text: "The Vaylerian people began their journey to the stars as slaves. The other sentient species on the planet, known as the Dih-Mohn, conquered many of the Clans and forced their species to become chattel. Only in the most remote regions of Vaylar's vast seas did some escape this fate. Over centuries, the Dih-Mohn, through Vaylerian labor, erected a spacefaring civilization. However, with their local system so empty of resources, prospects for expansion required interstellar travel. Plans were drawn up for various interstellar colony ships that would take their empire to the stars, but these ambitions were cut short in calamitous fashion.",
      },
      {
        kind: "paragraph",
        text: "An asteroid from deep space hurtled into the planet, threatening to wipe out all life on the planet. This disaster would prove to be the salvation for the Vaylerians. With the Dih-Mohn shifting their focus to put all possible efforts into constructing the colony ships in order to abandon the planet, and with life on land quickly dying out, the opportunity for rebellion had come. The remaining Clan leaders rallied support and led a massive revolt. For three years they fiercely fought for their freedom, methodically destroying the remaining ecologically stable pockets on land, and eventually forcing the Dih-Mohn to leave for space or starve.",
      },
      {
        kind: "paragraph",
        text: "With the exile of the Dih-Mohn, the time for reconstruction should have begun, but the land was dead, and the newly free Vaylerians were forced back into the sea, abandoning their hard-won gains.",
      },
      {
        kind: "paragraph",
        text: "Although the sea fared much better than the land after the asteroid impact, life still suffered there. Food shortages, on top of material shortages plagued the new Clan Council, and expeditions to the surface foreshadowed a bleak future. It was clear that true scars had been dealt to life on Vaylar.",
      },
      {
        kind: "paragraph",
        text: "Eventually just like their former masters, were forced to look to the stars for salvation. Vaylar was not recovering, and the only way to save it would be to bring in resources, fauna, and technologies from off-world. Thus began the Vaylerian's sacred task: to save their planet and their species.",
      },
      {
        kind: "paragraph",
        text: "Now the Vaylerian scourge are more dangerous and powerful than ever before. They are known for rapidly occupying systems, stripping their planets for their resources, and leaving as quick as they come. Through these excursions they have learned how to fight the great factions of the galaxy as peers. This has led to new confidence and conviction in their sacred task to rebuild their home.",
      },
      {
        kind: "quote",
        text: "The Scourge are not known for their friendly diplomacy, but they can prove to be a formidable ally when needed.",
      },
    ],
  },

  // Veldyr Sovereignty
  veldyr: {
    quote: "Let your plans be dark and impenetrable as the night, and when you move, fall like a thunderbolt.",
    quoteAuthor: "Chairman Illvidri",
    lore: [
      {
        kind: "paragraph",
        text: "At the edge of the Sylvari Veil lies one of the more influential systems in the galaxy. Backed by the unnavigable space beyond in the Veil's vast energetic clouds, the home system of the Veldyr claims one of the best defensive positions in the galaxy. Rhune itself is known as much for the terrible beauty of its storms and auroras as it is for the haunting elegance of its people.",
      },
      {
        kind: "paragraph",
        text: "Due to its strong magnetic field, the home of the Veldyr boasts impressive auroral displays, and often travellers will tell stories of rivers of light flowing across the night sky. As a fierce mirror to this display, small pockets across the planet are home to powerful electromagnetic surface storms.",
      },
      {
        kind: "paragraph",
        text: "The Veldyr themselves are gifted with a limited degree of electroreception, able to faintly perceive energy fields of other living organisms and technological equipment. The iconic robes of their elite are capable of amplifying this natural talent into minor projection and control of energy fields, as well as storage and discharge of energy in kinetic pulses.",
      },
      {
        kind: "paragraph",
        text: "Rhune's government is a corporatocratic republic, with on-world corporations (there are many) each holding shares in the governing body, the Assembly. Political stability is ensured in turn by the independent Veldyr Sovereign Reserve, which acts to manage the economic interests of the Sovereignty as a whole as well as assess the wealth, influence, and voting power of the world's corporations. The Assembly's highest chamber consists of chosen representatives from Rhune's highest graded mega-corporations, the Board of Directors. Together, the Board holds the executive and legislative power of the Veldyr government. The head of the Board is usually elected every 10 standard years to serve and lead the Sovereignty.",
      },
      {
        kind: "paragraph",
        text: "The Veldyr pride themselves in their well-managed nature preserves, with urban sprawl tightly controlled. Their obsession with beauty also underlies a strict regulatory regime governing Veldyr skylines. The countryside itself holds a place of mythical reverence and awe in the hearts of the Veldyr people, and is the subject of many rumors. In truth, other than corporate retreats, surface storms, and paradisiacal landscapes, the country is also home to corporate and government secret facilities dedicated to bleeding-edge energy research. This research has powered their fearsome navy, which in turn safeguards their interests across the galaxy.",
      },
      {
        kind: "paragraph",
        text: "Veldyr regularly make pilgrimages out to the country, where the immense storms have long held a special significance and reverence in Veldyr culture as symbols of both destruction and rebirth.",
      },
      {
        kind: "paragraph",
        text: "Rhune is home to the galaxy's primary reserve currency, a robust financial & legal services system, and a longstanding government policy of stable neutrality above all. As such, the Sovereignty enjoys immense political influence. This influence once afforded the Veldyr a high degree of autonomy from the Lazax, allowing them to later quietly weather the Dark Years. Following the Dark Years, while the galaxy rebuilt, powerful interests gradually found new homes within the Sovereignty. Though it wasn't until the uncertainty of events surrounding the return of the Mahact that they were able to launch their long-planned campaign to consolidate their galactic influence.",
      },
      {
        kind: "paragraph",
        text: "Following a recent campaign to reorganize the Assembly, (ostensibly to address corruption) Chairman Auberon Elyrin, former lead representative for Veldyr Information Securities, has been elected with a clear mandate: to ensure a new era of galactic stability, with Veldyr interests secured firmly upon the imperial throne.",
      },
      {
        kind: "quote",
        text: "It is said that the Veldyr do in fact understand the notion of \"rest.\" They just seem to find greater peace in pursuing perfection.",
      },
    ],
  },

  // Zealots of Rhodun
  zealots: {
    quote: "You use these gifts as though no force in the galaxy could hold you and your people accountable.",
    quoteAuthor: "Bishop Ulin",
    lore: [
      {
        kind: "paragraph",
        text: "The Mahact were not the first great galactic empire, nor will the Lazax be the last, so say the Zealots of Rhodun and their annals. A religious order who now dwell among the placid orbits of the Orad system, the Zealots claim to be an ancient group who have inherited and are sworn to protect the technological secrets of ancient great powers.",
      },
      {
        kind: "paragraph",
        text: "When the Rhodun first came to the Orad system, in a time when few species had yet traveled between the stars, it was in religious pilgrimage, acting on guidance from their forebears. If the Rhodun keep record of their original home (as they almost surely do), the information has not been shared with outsiders. This is not atypical, however, as to say that the Rhodun closely guard their knowledge would be a severe understatement.",
      },
      {
        kind: "paragraph",
        text: "The Zealots dwell primarily on Orad III, known simply as \"Orad\", eponymous with the system. On Orad the Rhodun live a highly ritualized and ordered life, with religious officials of varying ranks managing high-level affairs, and with mundane or labor-intensive tasks being carried out by the Placi, the less-advanced indigenous inhabitants of the planet.",
      },
      {
        kind: "paragraph",
        text: "Poh, the other habitable planet in the system, and the destination for the original Rhodun pilgrimage, is now a nearly-deserted Temple world, a place where only the High Zealots may tread. Poh's lonely spires and sprawling temple complexes are home, it is said, to many of the Zealots of Rhodun's most closely-held secrets.",
      },
      {
        kind: "paragraph",
        text: "The Zealots themselves are relatively few, compared to the populations of other great factions across the galaxy, and they have traditionally preferred to take a quiet role in galactic affairs, shepherding their secrets and only engaging in wider conflict when they believe that a group is misusing the gifts of the ancients—so they call their technological mysteries. The Zealots believe, and certainly claim, that the vast majority of all technological advancement that occurs across the galaxy is inspired by their progenitors, and that in fact their order is directly descended from the group that the progenitors trained for the task of safeguarding their gifts, and protecting the same from misuse and abuse.",
      },
      {
        kind: "paragraph",
        text: "The Zealots' use of the arcane technology is foundational to their blind faith; they do not understand the tools they have except as far as ancient rituals guide them in their use.",
      },
      {
        kind: "paragraph",
        text: "The Zealots interaction with outsiders is characteristically aggressive, dismissive, and imperious. To the Zealots, only the Rhodun, and those they deem so, are worthy of inheriting the great secrets of their progenitors. Time and again the Zealots have observed other groups misuse technology to the wrong ends, causing strife and turmoil. By intervening when others come close to achieving calamity, the Zealots believe that they are protecting their lesser peers.",
      },
      {
        kind: "paragraph",
        text: "Unsurprisingly, the internal affairs of the Rhodun are similarly strict, rigid, and unforgiving. The succession of ranks of the Zealots' priestesses are highly ritualized, and only those who excel may climb before their time. The highest ranking of their people, known simply as the Prophet, maintains near total control over Rhodun society.",
      },
      {
        kind: "paragraph",
        text: "Though the Zealots may have had a distaste for the wider affairs of the galaxy in the past, the order has more recently begun to shift in new directions. There have been rumors that the Prophet is readying for a new pilgrimage, one that will take the Rhodun out of their placid watchfulness and toward the imperial throne.",
      },
      {
        kind: "quote",
        text: "The Zealots' understanding of the technologies they wield amounts to little more than ritual practice, but the results reach beyond the capabilities of any other faction.",
      },
    ],
  },

  // Zelian Purifier
  zelian: {
    quote: "There is only Zelian. Submit and be spared.",
    quoteAuthor: "Zelian",
    lore: [
      {
        kind: "paragraph",
        text: "In the final throes of the Twilight wars, explorers discovered a strange phenomenon on a planet in the outer reaches. What they had uncovered was a pulsating crystal, which seemed to be quantumly linked to similar crystals across the planet. Hoping to discover new potential secrets which would help with the impending threats back home, a select group of scientists was dispatched to examine the site and exhume its secrets.",
      },
      {
        kind: "paragraph",
        text: "At first the scientists noticed that tiny rocks would move and float around these strange crystals. Then a more important discovery appeared, the infinite potential of these cold crystals to store energy. What follow was study after study, and experiment after experiment, but all failed to produce a reliable method of releasing the stored energy before they were recalled with the onset of the Dark Years. The researchers did not realize the most critical discovery until reviewing their data upon returning to friendly space, that these crystals were sentient.",
      },
      {
        kind: "paragraph",
        text: "At some time during the Dark Years, a portion of the planet broke off and hurtled into its moon, Gen. To the primitive life on the planet, this was the herald of their eventual demise. The seeding of Zelian crystals into the mantle of Gen would sap all heat from the core over thousands of years, eventually destroying the magnetosphere and thus stripping the atmosphere. Some accounts of the apocalyptic last years survived in tablets from one of the doomed civilizations, recounting the strange phenomena of the times before their abrupt and mysterious disappearance.",
      },
      {
        kind: "paragraph",
        text: "More recently, visitors to the Zelian system have been encouraged to power down non-essential systems while passing through. Less cautious vessels have been found, torn to pieces by apparent asteroid showers. Upon the return of the Mahact, a small asteroid exhibiting a strange propulsion signature arrived in the Mecatol Rex system ahead of a meeting of the Galactic Council.",
      },
      {
        kind: "paragraph",
        text: "After the on-board data crystal had been deciphered it was quickly brought to the Council. Contained within was an extensive account of torture committed by an unknown perpetrator. Each cruel experience recounted the agony of Zelian, and the horrors it had been subjected to. Included, as a closing statement, was simply a demand to \"give up the guilty.\"",
      },
      {
        kind: "paragraph",
        text: "After a lengthy recess of the Council to address these findings and the concluding demand, the reconvened Council expressed its heartfelt concern at these cruel experiments. Sadly, they claimed, they possessed no information which would benefit Zelian in its crusade. Today, Zelian maintains a presence before the council, begrudgingly participating in intragalactic politics. Zelian remains all too aware that, were it seated on the throne, those who had wronged it could hide no longer.",
      },
      {
        kind: "quote",
        text: "The terrifying power of a sentient world driven to the brink of sanity, Zelian has been granted a voice on the galactic council, but it is not one many are keen to hear.",
      },
    ],
  },
};
