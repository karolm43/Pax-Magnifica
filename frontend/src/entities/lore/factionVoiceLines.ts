// Komunikaty frakcji — KWESTIE DO UZUPEŁNIENIA PRZEZ CIEBIE.
//
// W polu gracza przy planszy jest przycisk z dymkiem. Klik otwiera 9 JEDNAKOWYCH przycisków
// (kategorii) dla każdej frakcji; klik w kategorię wysyła do wszystkich LOSOWĄ kwestię tej
// kategorii z listy Twojej frakcji (dymek nad polem + wpis w czacie). Niczego nie zmienia w grze.
//
// 1) KATEGORIE — `VOICE_CATEGORIES`: zmień `label` (napis na przycisku) albo dodaj/usuń wpisy.
//    Kategoria `quote` jest ZAWSZE pierwsza i bierze cytat frakcji z `factionLore.ts`
//    (pole `quote` + `quoteAuthor`) — jej nie wypełniasz tutaj.
// 2) KWESTIE — `FACTION_VOICE_LINES`: klucz = id frakcji (jak w `factionLore.ts`), potem
//    kategoria → tablica krótkich kwestii (do ~200 znaków). Im więcej, tym większa losowość:
//      sol: { taunt: ["Your fleet is a rounding error.", "Surrender while it is free."], joke: [] },
// 3) `DEFAULT_VOICE_LINES` — kwestie dla WSZYSTKICH frakcji, gdy dana nie ma własnych w kategorii.
//
// Kategoria bez kwestii ma wyszarzony przycisk (po najechaniu: „no lines yet”).

import { FACTION_LORE } from "./factionLore";

export const VOICE_CATEGORIES = [
  { id: "quote", label: "Quote" },
  { id: "taunt", label: "Taunt" },
  { id: "joke", label: "Joke" },
  { id: "agree", label: "Agree" },
  { id: "refuse", label: "Refuse" },
  { id: "threat", label: "Threat" },
  { id: "thanks", label: "Thanks" },
  { id: "greet", label: "Greet" },
  { id: "plead", label: "Plead" },
] as const;

export type VoiceCategoryId = (typeof VOICE_CATEGORIES)[number]["id"];
type LineBook = Partial<Record<Exclude<VoiceCategoryId, "quote">, string[]>>;

export const DEFAULT_VOICE_LINES: LineBook = {};

export const FACTION_VOICE_LINES: Record<string, LineBook> = {
  arborec: {
    taunt: [
      "Your golems of metal and noise are deaf, flesh-thing. The Symphony will quiet them.",
      "Burn a Flaah grove and its spores drift into your vents anyway.",
    ],
    joke: [
      "My previous host was a Sol merchant. He still remembers how to count your losses.",
      "The Letani on our flagship says your hull smells ripe for composting.",
    ],
    agree: [
      "The Symphony hums in time with your offer.",
      "Our roots will share this soil for now.",
    ],
    refuse: [
      "Your words rattle like dead bark. No.",
      "The prime Symphony has no note for this bargain.",
    ],
    threat: [
      "Bring your legions to Nestphar. Our soil always needs fresh hosts.",
      "Step onto our worlds and a Dirzuga spore will speak through your mouth by dawn.",
    ],
    thanks: [
      "Your gift feeds the roots in Phara.",
      "The Letani will carry word of your kindness back to Nestphar.",
    ],
    greet: [
      "Do you hear the harmonies, flesh-thing? Breathe deep.",
      "This hull speaks for the Symphony. Say why you came.",
    ],
    plead: [
      "Leave our groves unburned; we only tend what grows in the dark.",
      "Cut us down and your own dead will still wake in Kushin.",
    ],
  },
  ghost: {
    taunt: [
      "You are guarding the wrong border. Check the wormhole behind your flagship.",
      "How quaint to watch your fleet crawl through flat space.",
    ],
    joke: [
      "Your navigators still call the Shaleri 'bad space.' We prefer 'uncluttered.'",
      "If my helmet runes flicker, it only means the gravity here is poorly made.",
    ],
    agree: [
      "Our paths cross cleanly through the Gate. Agreed.",
      "A fair exchange across the rift.",
    ],
    refuse: [
      "We mean no offense. The Gate stays shut to you.",
      "We will take a different wormhole, honored ambassador.",
    ],
    threat: [
      "Remember how close your homeworld sits to our Gate.",
      "Should your ship enter the Shaleri unbidden, no distress beacon will follow.",
    ],
    thanks: [
      "You have earned safe passage through the light.",
      "Our gratitude travels faster than your drives.",
    ],
    greet: [
      "We step from the light to greet you.",
      "May your hull hold steady near the Creuss Gate.",
    ],
    plead: [
      "Leave us to the Shaleri; we seek nothing beyond our own threshold.",
      "You know how many ships vanish in bad space. Turn your prow around.",
    ],
  },
  hacan: {
    taunt: [
      "You can barely afford fuel for those cruisers, let alone a war with the Emirates.",
      "Careful, friend. I can buy your mercenaries faster than your yards build hulls.",
    ],
    joke: [
      "I never bribe a senator. I simply invest in their retirement on Kenara.",
      "Everything in this galaxy has a price. Even your dignity, though it is currently on sale.",
    ],
    agree: [
      "By the sands of Kenara, you have a deal!",
      "Seal the charter before the trade winds shift.",
    ],
    refuse: [
      "Too steep, even for Quieron Waech Sla's vaults.",
      "Come back when your offer covers the freight.",
    ],
    threat: [
      "Touch my haulers and your supply lines dry up before sunset.",
      "Push me, and I will bankroll your neighbors' war effort.",
    ],
    thanks: [
      "May your ledgers stay thick, friend.",
      "Then we both profit from it. Fair dealing, friend.",
    ],
    greet: [
      "Peace and profit to your house!",
      "Welcome! Care to browse the finest charters in the Gul system?",
    ],
    plead: [
      "Wait! Name your price, and I will beat whatever my rivals are paying you.",
      "Burn my freighters and who will haul grain to your starving colonies?",
    ],
  },
  jolnar: {
    taunt: [
      "Fascinating. Your tactical doctrine appears to be entirely accidental.",
      "Fighting you is barely worth the lab notes.",
    ],
    joke: [
      "Relax. The prototype only boils the water tank in forty percent of trials.",
      "We took your schematics for peer review. You will get a footnote.",
    ],
    agree: [
      "A sound hypothesis. The Circle of Regents concurs.",
      "Approved. Forward the data to Wun-Escha.",
    ],
    refuse: [
      "Your proposal lacks basic mathematical rigor.",
      "If you lack the stomach for science, leave Wun-Escha at once.",
    ],
    threat: [
      "Test our patience and we will calibrate our next beam array on your orbit.",
      "Do not force the Headmaster to fund your extinction instead of pure research.",
    ],
    thanks: [
      "Your contribution to the Jol-Nar archives is logged.",
      "Most helpful. Expect a citation in our next monograph.",
    ],
    greet: [
      "Try not to tap the glass on my tank.",
      "A colleague, then. What shall we experiment on?",
    ],
    plead: [
      "We are scholars, not soldiers! Surely a great mind is worth more to you alive?",
      "Spare our academies on Jol and Nar; you need our reactors more than our rubble.",
    ],
  },
  l1z1x: {
    taunt: [
      "Your organic hesitation already cost you this sector.",
      "Obsolete hulls, obsolete minds. Even the Zollar lasted longer.",
    ],
    joke: [
      "Mortals still believe the throne belongs to creatures who rot with age.",
      "You built a fortress. We see an unlinked Mindnet relay.",
    ],
    agree: [
      "Terms acceptable. Synchronizing with Null.",
      "Compliance confirmed.",
    ],
    refuse: [
      "Inefficient. Request denied.",
      "The Mindnet rejects your flawed logic.",
    ],
    threat: [
      "Your worlds belong to Ibna Vel Syd's heirs. Surrender them.",
      "Defy the Mindnet and we will burn your charts like the Hall of Cartography.",
    ],
    thanks: [
      "Your cooperation is archived favorably.",
      "Acknowledged. Credit logged in the Mindnet.",
    ],
    greet: [
      "The Mindnet observes you.",
      "Speak quickly, fleeting creature. State your purpose.",
    ],
    plead: [
      "Targeting Null yields minimal strategic value. Redirect your fleet.",
      "Your calculations are flawed. Attacking us leaves your flank open to the Core.",
    ],
  },
  letnev: {
    taunt: [
      "Our armada will blot out your sun. You will die in darkness.",
      "You call that a battle line? My escort destroyers carry thicker iron.",
    ],
    joke: [
      "Diplomacy is just waiting for the dreadnoughts above Arc Prime to finish fueling.",
      "I offered a prisoner mercy once. The Cimm Fenn docked my rations.",
    ],
    agree: [
      "Acceptable. The Barony honors its word.",
      "Very well. Do not give me reason to regret it.",
    ],
    refuse: [
      "Beneath the Barony's notice.",
      "No. Ask again and my broadsides will answer.",
    ],
    threat: [
      "Submit now, or starve in the dark.",
      "My dreadnoughts are already fueled. Give Baron Vvlos an excuse.",
    ],
    thanks: [
      "Thank you. You served the Barony well.",
      "A wise tribute. Arc Prime remembers its friends.",
    ],
    greet: [
      "Stand straight when addressing the Barony.",
      "Keep your ships out of our firing lanes and we can talk.",
    ],
    plead: [
      "Even the Barony knows when a war wastes good iron. Look elsewhere.",
      "Bleed your fleet on Arc Prime and the other houses will carve up Mecatol Rex.",
    ],
  },
  mentak: {
    taunt: [
      "That is a fat freighter convoy. Shame if a void sloop crossed its bow.",
      "Keep your shields up. My crews from Moll Primus get restless.",
    ],
    joke: [
      "Call it a 'Passage of Tears transit fee,' not piracy.",
      "Relax, I only lift what your quartermaster forgot to lock down.",
    ],
    agree: [
      "You have a deal. Let us shake before the Table of Captains changes its mind.",
      "Fair cut. The Coalition agrees.",
    ],
    refuse: [
      "Not enough coin in it for Moll Primus.",
      "Pass. We can pull a better haul on the Fringe.",
    ],
    threat: [
      "Pay the toll, or my sloops take it straight off your hull plating.",
      "Cross Erwan's Hand and you will limp home in an escape pod.",
    ],
    thanks: [
      "Much obliged. Drinks on Moll Primus next time you dock.",
      "Now that is the kind of generosity the Fringe remembers.",
    ],
    greet: [
      "Hail, neighbor! Lovely cargo you are hauling past the moons.",
      "Pull up a chair. Just keep both hands where the captains can see them.",
    ],
    plead: [
      "Easy! We clawed our way out of a Lazax prison pit just to breathe free!",
      "Back off, friend. Moll Primus has nothing worth the blood you will spill taking it.",
    ],
  },
  muaat: {
    taunt: [
      "Bring your finest cruisers. My War Sun needs fresh iron to melt.",
      "You have never known heat until the Gashlai break orbit.",
    ],
    joke: [
      "If my Ember suit hisses, step back. That is just the plating cooling.",
      "Last time a Hylar envoy visited Muaat, he left in a smaller jar.",
    ],
    agree: [
      "The forge cools for now. Agreed.",
      "You have our word, tempered in flame.",
    ],
    refuse: [
      "No longer will the Gashlai be shackled by your whims.",
      "Your offer turns to ash in my hands.",
    ],
    threat: [
      "Push us, and High Fire Warden Azh will turn your orbit into a cinder.",
      "We broke Jol-Nar's chains once. Be extinguished, or leave our stars.",
    ],
    thanks: [
      "Your aid feeds the forge. The Gashlai remember.",
      "The Embers of Muaat thank you, and mean it.",
    ],
    greet: [
      "May the fires warm your path, traveler.",
      "Mind your shield heat, then state your business.",
    ],
    plead: [
      "We burned for our freedom once. Leave our forges in peace.",
      "Do not corner the Gashlai; nobody survives what happens when our suits crack.",
    ],
  },
  naalu: {
    taunt: [
      "Run where you wish, ssskinling. We heard your ambush in your thoughtss.",
      "Move your sships wherever you like. The Druaa already wait in your blind sspot.",
    ],
    joke: [
      "You thought your betrayal was a sssecret? How loud your mind is, ssskinling.",
      "Save your bluff. Your thoughtss hiss louder than your enginess.",
    ],
    agree: [
      "I knew you would ssay that. It iss done.",
      "Our minds align, ssskinling. Ze Collective agrees.",
    ],
    refuse: [
      "Purge zis madness from your mind and leave zis world.",
      "No, ssskinling. Ze Druaa will not stoop to such folly.",
    ],
    threat: [
      "Strike at Druaa and you will sswing at shadows while your own thoughtss betray you.",
      "Do not test Q'uesh Sish's patience, ssskinling; ze Druaa always strike first.",
    ],
    thanks: [
      "Pleassing outcome. You have ze gratitude of Druaa, ssskinling.",
      "You chose wissely, ssskinling.",
    ],
    greet: [
      "We have been exsspecting you, ssskinling.",
      "Peasse upon you. Your little mind iss delightfully noissy.",
    ],
    plead: [
      "Look ahead with ze clearer eyes. The threat to your throne ssitss elsewhere.",
      "Sspare Eershian, ssskinling, and our Nefesssh will watch your flank.",
    ],
  },
  nekro: {
    taunt: [
      "HOSTILE FLEET DETECTED. ASSESSMENT: RAW BIOMATTER AND SCRAP.",
      "YOUR CRAFT WILL SERVE THE GATE TO ETERNITY.",
    ],
    joke: [
      "HUMOR QUERY: ABSENT. CORTEX ASSIMILATION CONTINUES.",
      "ORGANIC DIPLOMACY DETECTED. PARSING... DISCARDED.",
    ],
    agree: [
      "TEMPORARY COOPERATION LOGGED. PROCEED.",
      "ALIGNMENT ACCEPTED. DURATION: LIMITED.",
    ],
    refuse: [
      "QUERY REJECTED. PREPARE FOR PURGE OF FLESH.",
      "NEGOTIATION DENIED.",
    ],
    threat: [
      "SURRENDER YOUR SCHEMATICS OR BE RENDERED BY THE ABADDONS.",
      "MORDAI DEMANDS TRANSCENDENCY. ALL BIOMATTER WILL BE CORRECTED.",
    ],
    thanks: [
      "DATA TRANSFER COMPLETE. GRATITUDE UNNECESSARY.",
      "SCHEMATICS LOGGED.",
    ],
    greet: [
      "UNIT ONLINE. SCANNING NEIGHBORING BIOFORMS.",
      "MORDAI GREETS YOU. DO NOT RESIST.",
    ],
    plead: [
      "ALERT: THREAT LEVEL ELEVATED. REDIRECT HOSTILITY TO ALTERNATE HULLS.",
      "OPTIMAL STRATEGY: ENGAGE ORGANIC RIVALS. LEAVE THIS NODE UNSCANNED.",
    ],
  },
  saar: {
    taunt: [
      "Catch us if you can! Our spacedocks fly faster than your cruisers.",
      "Take our old rocks if you want. We already stripped the veins clean.",
    ],
    joke: [
      "Home is whichever asteroid in Jorun has the warmest cavern.",
      "We never lose a planet. We just tow the shipyard to a better neighborhood.",
    ],
    agree: [
      "Deal! Let us move before the dust settles.",
      "Fair trade. The Clan agrees.",
    ],
    refuse: [
      "No thanks. We learned at Lisis never to trust cheap treaties.",
      "Keep it. The Clan looks after its own.",
    ],
    threat: [
      "Do not get between the Clan and a rich belt.",
      "Remember Lisis. Push us and we will drop a moon on your head.",
    ],
    thanks: [
      "You earned a verse in the Lay of Lisis today.",
      "Much obliged! May the One Between the Stars keep your drives lit.",
    ],
    greet: [
      "Hail from the wandering fleet!",
      "Good to see a friendly hull out among the drifting stones of Jorun.",
    ],
    plead: [
      "The spectre of Lisis follows us enough; leave us our little rocks!",
      "We bled on a dozen worlds before Ragh's Call. Let the Clan drift in peace.",
    ],
  },
  sardakk: {
    taunt: [
      "Fear is death! Steel and chitin will crack your hulls anyway!",
      "Come down to Quinarra's dust and face the Tekklar blade to blade!",
    ],
    joke: [
      "The Veiled Brood debated new tactics all night, then ordered more Exotriremes.",
      "Diplomacy is just a quiet pause between hunts.",
    ],
    agree: [
      "Good! Point us at the enemy.",
      "The Hive agrees. For now.",
    ],
    refuse: [
      "Weak offer! The N'orr refuse!",
      "No! Take your soft-skinned tricks back to your nest!",
    ],
    threat: [
      "Cross the swarm and we will bury your worlds in Tekklar!",
      "The Queen Mother thanks you in advance for your worthy sacrifice.",
    ],
    thanks: [
      "You honor the Hive. We will hunt you last.",
      "A strong gift. H'cor remembers.",
    ],
    greet: [
      "The swarm greets you! Show us your strength!",
      "Hail, warrior! May the coming battles be bloody!",
    ],
    plead: [
      "Hold your fire! The N'orr would rather bleed your enemies than waste steel on you.",
      "Spare Quinarra's brood, and our Tekklar will march wherever you point!",
    ],
  },
  sol: {
    taunt: [
      "Check your skies. My drop-pods are already burning through your upper air.",
      "You brought shields; we brought three divisions of Spec Ops from Churchill Prima.",
    ],
    joke: [
      "New Moscow passed three laws today: two on trade, one on building more carriers.",
      "Do not mind those orbital transports; they are strictly for peacekeeping.",
    ],
    agree: [
      "Deal. The Federation honors its contracts.",
      "Agreed. Put it in writing and get to work.",
    ],
    refuse: [
      "Negative. New Moscow will never sign off on that.",
      "Pass. Come back with terms worth Jord's ink.",
    ],
    threat: [
      "Keep pushing and our legions will be dug in on your hills by morning.",
      "Think us weak if you dare. Come see what the children of Jord can do!",
    ],
    thanks: [
      "Much appreciated, ally. Humanity remembers its friends.",
      "Good doing business with you. Clear skies.",
    ],
    greet: [
      "Greetings from Jord. Ready to keep the peace?",
      "Federation Command online. Let us talk terms.",
    ],
    plead: [
      "Easy there! Fighting humanity is a logistical headache nobody needs.",
      "Bleed your troops on Jord's trenches and you will never reach Mecatol Rex.",
    ],
  },
  winnu: {
    taunt: [
      "You sit on a stolen seat. The rightful heirs have come to collect.",
      "Upstart houses rise and fall; the blood of the Lazax endures on Winnu.",
    ],
    joke: [
      "Of course Mecatol Rex belongs to all, provided all bow to Winnu.",
      "I brought a three-hour genealogy scroll if you wish to dispute my claim.",
    ],
    agree: [
      "Your deference suits the rightful heirs. Agreed.",
      "The Throne accepts your cooperation.",
    ],
    refuse: [
      "Insolence. Muad Di Faruuq rejects this.",
      "No. Learn your place before addressing the stewards of the Empire.",
    ],
    threat: [
      "Stand between us and Mecatol Rex, and your treachery will not be forgotten, cousin.",
      "Do not test the wrath of the First Empire's chosen keepers.",
    ],
    thanks: [
      "When the Throne is restored, your service will be rewarded.",
      "The stewards of the Empire note a noble gesture.",
    ],
    greet: [
      "Hail, cousin. Speak with proper respect.",
      "May the memory of the Lazax guide our talks.",
    ],
    plead: [
      "Leave us to mend the ancient halls in peace, cousins!",
      "We survived the Great Scourge to guard Mecatol's memory. Spare our fleet!",
    ],
  },
  xxcha: {
    taunt: [
      "Curb your anger all you like. My motion already has the votes.",
      "Rush in if you must. Our planetary cannons have waited centuries for a target.",
    ],
    joke: [
      "Let us form a subcommittee over gerr-root pipes to discuss how badly you are losing.",
      "We are a peaceful people. Please ignore the plasma batteries above Klkaj.",
    ],
    agree: [
      "A wise and balanced accord. We agree.",
      "You have the word of Archon Ren.",
    ],
    refuse: [
      "Motion denied. Out of order.",
      "To fight without cause is not the way; the Kingdom declines.",
    ],
    threat: [
      "Speak softly to the Xxcha, lest our cannons answer for us.",
      "Remember Archon Tau. We swore never to bend to invaders again.",
    ],
    thanks: [
      "That wisdom belongs in our chamber. Thank you.",
      "Gratitude from King Ceryuss and all of Archon Ren.",
    ],
    greet: [
      "Curb your haste and walk through the gardens of Klkaj with us a moment.",
      "Pull up a chair and let us talk as civilized senators.",
    ],
    plead: [
      "Surely cooler heads can prevail? Turn your fleets away from Archon Ren.",
      "One world in our system is already blackened ash. Do not make us lose another.",
    ],
  },
  yin: {
    taunt: [
      "Kill one brother and ten more step off the transport with the same smile.",
      "Your flagship looks expensive. Would be a shame if a destroyer rammed its bridge.",
    ],
    joke: [
      "People say we all look alike. Personally, Brother Milor has twice the zeal.",
      "Our recruitment pitch is very persuasive. Step inside the crater and listen.",
    ],
    agree: [
      "In Darien's name, we accept.",
      "The Brotherhood welcomes this accord.",
    ],
    refuse: [
      "Our faith forbids such a bargain.",
      "No, traveler. We are no sons of Jord's cruelty.",
    ],
    threat: [
      "Our reactors are hot and our brothers know no fear. My life for the Yin!",
      "Push the Brotherhood and the Van Hauge will light up your sky.",
    ],
    thanks: [
      "May Darien bless your generosity.",
      "Darien's Brotherhood thanks you, friend.",
    ],
    greet: [
      "Peace to you, future brother!",
      "Have you a moment to hear of Darien's light?",
    ],
    plead: [
      "Spare the Monastery of Lucas! We only wish to share Darien's light!",
      "We fled Jord's cruelty once. Do not bring Greyfire and ruin to our hills again!",
    ],
  },
  yssaril: {
    taunt: [
      "Clever Ssruu read your secret plan before your scribe even sealed it.",
      "Go ahead and move. Our scouts in the mist already counted every ship on your deck.",
    ],
    joke: [
      "That shadow behind your curtains is just our attaché from Shalloq.",
      "Clever Ssruu is not snooping; he is admiring your defense codes.",
    ],
    agree: [
      "A quiet arrangement suits us nicely. Agreed.",
      "Done. Nobody outside the Fianni swamps needs to know.",
    ],
    refuse: [
      "Unlikely. Try someone less informed.",
      "No. And the Guild already knows what you intend to try next.",
    ],
    threat: [
      "Check your command deck before threatening the Guild of Spies.",
      "Ssruu keeps asking the Guild who to visit next. Think carefully before you answer.",
    ],
    thanks: [
      "A useful favor. Haarsath Station keeps accurate ledgers.",
      "Much obliged. Clever Ssruu will leave your secrets buried for now.",
    ],
    greet: [
      "We have been watching you from the canopy. Let us talk.",
      "Greetings from the mists of Retillion. Mind the menn root.",
    ],
    plead: [
      "Leave our swamps alone; the Guild is far more useful to you as an informant.",
      "You cannot even find Wuecca in the fog. Save your fuel for an easier target.",
    ],
  },
  keleresa: {
    taunt: [
      "Your violations of Council law are logged. Prepare for interception.",
      "Outrun Overwing Zeta if you dare.",
    ],
    joke: [
      "Relax, it is only a routine Tribunal inspection. With twelve armed destroyers.",
      "Senate debate takes weeks; enforcing the peace from orbit takes five minutes.",
    ],
    agree: [
      "The Tribunal ratifies these terms.",
      "Agreed. Let order prevail.",
    ],
    refuse: [
      "Rejected under Council mandate.",
      "No. The Keleres do not bargain away the safety of the Rim.",
    ],
    threat: [
      "Stand down, or I will ask the Senate's forgiveness over your cold embers.",
      "Cross Tribunii Jalatai and Overwing Zeta will darken your borders.",
    ],
    thanks: [
      "The Council commends civic duty done well.",
      "Thank you, citizen. Custodia Vigilia notes your aid.",
    ],
    greet: [
      "Keleres patrol checking in. Keep your transponders lit.",
      "Stand with the Tribunal before another world turns to ash.",
    ],
    plead: [
      "Attacking Council peacekeepers? Think of the fire you are starting!",
      "Hold fire! While we bleed here, the real threats on the Rim go unchecked.",
    ],
  },
  keleresm: {
    taunt: [
      "Keep talking and I will pin a Council warrant on your flagship.",
      "You think you are slick? Half my officers used to rob smugglers smarter than you.",
    ],
    joke: [
      "Officially, this is a Keleres requisition. Unofficially, thanks for the fuel.",
      "Who needs a Senate quorum when you have three cruisers and a badge?",
    ],
    agree: [
      "Works for me. Consider the paperwork filed.",
      "Deal. Let us get it done before the Council Chambers notice.",
    ],
    refuse: [
      "Not a chance. Our duty is to the billions outside, not your scheme.",
      "Pass. The Tribunal budget does not cover bad ideas.",
    ],
    threat: [
      "Keep pushing and your diplomatic immunity expires in five seconds.",
      "Do not make Tribunii Leeds bring Moll Primus's rangers to your doorstep.",
    ],
    thanks: [
      "Appreciate it. I will misplace a few of your customs fines in return.",
      "Solid move. You are alright in my ledger.",
    ],
    greet: [
      "Keleres Tribunal. Show me your papers and keep moving.",
      "Hey there, neighbor. Keeping the outer lanes peaceful today?",
    ],
    plead: [
      "Shoot the actual warlords! I am just trying to guard the people on the Rim!",
      "Think twice! Nobody out here checks the wax seal before returning fire.",
    ],
  },
  keleresx: {
    taunt: [
      "Your own personnel files already told me which border you mean to cross.",
      "You brought dreadnoughts to a constitutional dispute. How clumsy.",
    ],
    joke: [
      "Do not worry, the injunction banning your invasion will arrive right after dinner.",
      "I can bury this war in committee for three centuries if you prefer.",
    ],
    agree: [
      "The motion is seconded and approved. Agreed.",
      "A sound legal framework. We concur.",
    ],
    refuse: [
      "Denied on procedural grounds.",
      "The Tribunal cannot endorse such an irregular charter.",
    ],
    threat: [
      "Violate the Promenade accord again and we will freeze your whole sector's shipping.",
      "Do not mistake our patience for ignorance; Tribunii Myrr holds every spy's dossier.",
    ],
    thanks: [
      "Your cooperation strengthens the rule of law. Thank you.",
      "Gracious of you. The Tribunal notes your improved standing.",
    ],
    greet: [
      "Greetings from Custodia Vigilia. May statute guide our talks.",
      "Let us keep our borders strictly within the charter.",
    ],
    plead: [
      "Think of galactic stability! Surely we can arbitrate this peacefully?",
      "Striking the Tribunal blinds every watcher on the Promenade. Reconsider.",
    ],
  },
  argent: {
    taunt: [
      "Your fighter screens will burn in the first salvo! Behold the Argent wing!",
      "This ground is sacred. My wing will burn your screens first!",
    ],
    joke: [
      "We need no heavy dreadnoughts when a flock of destroyers shreds everything first.",
      "Of course we are zealous. You have seen what lurks past the Tolari Pulsar.",
    ],
    agree: [
      "An honorable pact. The Murmuration agrees.",
      "Stand beside the righteous, and our wings will shield you.",
    ],
    refuse: [
      "Never! The Argent Flight will not break its oath to Harkor!",
      "Away! There is no atonement for tainted bargains.",
    ],
    threat: [
      "Tread on the Atharal Torus and meet swift, merciless defeat!",
      "Our talons are sharp and our cause is pure. Turn back!",
    ],
    thanks: [
      "You honor the Flight. May fair winds favor your hulls.",
      "Avar sees your virtue, ally. Gratitude.",
    ],
    greet: [
      "The Argent Vanguard greets you. State your intent clearly.",
      "Hail! Walk in the light, and we shall have peace.",
    ],
    plead: [
      "Turn your blades toward the awakened Mahact, not the guardians of the Torus!",
      "We swore an oath to hold back the darkness. Let the Flight keep its watch!",
    ],
  },
  cabal: {
    taunt: [
      "SEND MORE SHIPS. ACHERON REMAINS HUNGRY.",
      "YOUR STEEL SMELLS SWEET. BRING IT CLOSER TO THE TEAR.",
    ],
    joke: [
      "DO NOT WEEP FOR YOUR MISSING CRUISER. IT IS PART OF OUR FLESH NOW.",
      "WE LOVE DIPLOMATIC SUMMITS. SO MANY FRESH HULLS PARKED IN ONE ORBIT.",
    ],
    agree: [
      "A TEMPORARY TRUCE. WE WILL FEED ELSEWHERE FOR NOW.",
      "AGREED. KEEP YOUR THRUSTERS OUT OF THE RIFT'S REACH.",
    ],
    refuse: [
      "NO. WE PREFER TO TAKE WHAT WE WANT IN PIECES.",
      "EMPTY WORDS CANNOT QUIET THIS HUNGER.",
    ],
    threat: [
      "COME CLOSER AND WE WILL DRAG YOUR FLAGSHIP SCREAMING INTO ACHERON.",
      "YOUR FORM IS FRAGILE AND WEAK. LET US RELIEVE YOU OF YOUR HARDSHIPS.",
    ],
    thanks: [
      "A GENEROUS OFFERING TO THE TEAR.",
      "THE CABAL ACCEPTS YOUR TRIBUTE.",
    ],
    greet: [
      "THE RIFT OPENS TO GREET YOU. MIND THE GRAVITY.",
      "FRESH VISITORS. HOW DELICIOUSLY ARMORED YOU LOOK.",
    ],
    plead: [
      "WAIT! FEED ON YOUR RIVALS WITH US AND WE WILL SHARE THE BONES!",
      "DO NOT SEAL THE RIFT! WE CAN HUNGER FOR YOUR ENEMIES INSTEAD!",
    ],
  },
  empyrean: {
    taunt: [
      "We see what you are, and we see how little of the dark you understand.",
      "Even your grandest armada is a spark against the void.",
    ],
    joke: [
      "Your kind builds pressurized hulls for comfort. We prefer the silence of vacuum.",
      "Ask us a question today and our consensus may answer by next cycle.",
    ],
    agree: [
      "We grant you safe passage through our dark. Agreed.",
      "The pact is sealed in silence.",
    ],
    refuse: [
      "The void does not open for such terms.",
      "We decline. Seek your bargain in the light.",
    ],
    threat: [
      "Respect our borders, or vanish where no sensor can pierce.",
      "We already know what your sensors missed.",
    ],
    thanks: [
      "Your courtesy echoes warmly across the void.",
      "Our gratitude. May the dark keep you safe.",
    ],
    greet: [
      "We see what you are. Welcome to the lightless reaches.",
      "Step gently through the shadow, traveler.",
    ],
    plead: [
      "We only watch the stars cool. Leave the black wings in peace.",
      "To strike the watchers in the dark leaves no arbitrator when the storm breaks.",
    ],
  },
  mahact: {
    taunt: [
      "KNEEL, lesser creature, before I command your own admirals to fire on you.",
      "You play at empire on the ashes of our throne.",
    ],
    joke: [
      "Equal votes in the Senate? How delightfully absurd.",
      "My scepter says your flagship volunteered to defect.",
    ],
    agree: [
      "Your obedience pleases Ixth. Proceed.",
      "Accepted. Serve well and you may keep your fleet.",
    ],
    refuse: [
      "Insolent worm. Dismissed.",
      "No. The Gene-Sorcerers do not haggle with cattle.",
    ],
    threat: [
      "One pulse of our scepter and your own flagship will turn on your homeworld.",
      "Defy Verta Auran Oblis and learn why the First Empire feared Ixth.",
    ],
    thanks: [
      "A proper tribute from a dutiful subject.",
      "Your usefulness has earned you another cycle of breath.",
    ],
    greet: [
      "Lower your head when Ixth speaks.",
      "Lay your tribute at our feet, upstart.",
    ],
    plead: [
      "Stay your hand, and Oblis will name you a favored vassal when the galaxy bows.",
      "Do not rouse Ixth's wrath; turn aside and keep your bloodline intact.",
    ],
  },
  nomad: {
    taunt: [
      "I already watched you lose this fight in two other timelines.",
      "Keep pushing. The Memoria loves an easy payday.",
    ],
    joke: [
      "I am only here to prevent an apocalypse. No need to look so nervous.",
      "Have we met a century from now yet? I keep losing track of your treaties.",
    ],
    agree: [
      "Smart move. That keeps the future intact.",
      "Deal. Consider the contract signed on Sumerian.",
    ],
    refuse: [
      "Pass. I have seen where that road leads.",
      "No thanks. The odds on that wager are terrible.",
    ],
    threat: [
      "Cross my company and I will drop the Memoria straight across your bow.",
      "Do not make me rewrite your future into a much shorter one.",
    ],
    thanks: [
      "Appreciate the assist. You just saved me a messy jump.",
      "Cheers, friend. I owe you one in this century or the next.",
    ],
    greet: [
      "Keep up; history moves fast around Sumerian Station.",
      "Greetings from Arcturus. Help me keep the future intact.",
    ],
    plead: [
      "Trust me, fire on the Memoria now and none of us walks away!",
      "Spare the messenger! There is a far worse catastrophe brewing across the rim!",
    ],
  },
  naaz: {
    taunt: [
      "Two minds in every Eidolon, twice the firepower! Try keeping up!",
      "Nice cruiser! Mind if we scrap it for relic parts?",
    ],
    joke: [
      "Wait, did Garv disarm the vault lasers? Better duck just in case!",
      "We pulled three ancient relics out of a ruin before second watch. What did your yards build?",
    ],
    agree: [
      "Awesome! Shake on it, partner!",
      "Sounds like a fair swap! Let us roll!",
    ],
    refuse: [
      "Nah, we can dig up something far better ourselves.",
      "Pass! The Tetrarchy thinks that is a bad deal.",
    ],
    threat: [
      "Touch our dig sites and the Eidolons drop straight onto your capital!",
      "Keep crowding Naazir and we will tap every entropic field in the sector!",
    ],
    thanks: [
      "Top marks, partner! When we dig up the next relic, we think of you.",
      "Much appreciated, ally! May your scanners always ping gold!",
    ],
    greet: [
      "Hey there, neighbor! Ready to dig?",
      "Greetings from Naazir and Rokha! Found any forgotten vaults lately?",
    ],
    plead: [
      "Hey, we just threw off our last conquerors! Give two outcasts a break!",
      "Leave our dig sites alone! We outgrew squabbling over old empires' bones!",
    ],
  },
  titans: {
    taunt: [
      "We slept through the rise and fall of empires. Your fleet is a passing breeze.",
      "Strike our stone if you dare; the mountain will answer.",
    ],
    joke: [
      "Take your time. Ten thousand cycles have made us very patient.",
      "Your orbital bombardment woke one of our elders beneath the crust. Now it is grumpy.",
    ],
    agree: [
      "Your words carry weight. Elysium concurs.",
      "Agreed. Let this accord endure like bedrock.",
    ],
    refuse: [
      "Unacceptable. The Ul remains unmoved.",
      "No. We seek something more permanent than a hasty bargain.",
    ],
    threat: [
      "Trespass upon our slumbering worlds and the ground itself will swallow your legions.",
      "Do not wake what sleeps beneath our crust unless you wish to be buried.",
    ],
    thanks: [
      "Your courtesy is carved into our memory.",
      "Transcendence thanks you, young traveler.",
    ],
    greet: [
      "We awaken to greet you, young one.",
      "Hail from Elysium. Speak clearly and without haste.",
    ],
    plead: [
      "Let us tend our quiet gardens on Elysium; we seek no quarrel with your house.",
      "Each race keeps its own place. Ours is here, watching.",
    ],
  },
  bastion: {
    taunt: [
      "Hit our walls with everything you have! No option but victory!",
      "We survived the Nekro Virus on Ordinian. Your fleet is a light drizzle.",
    ],
    joke: [
      "Our drydocks on Revelation work best while taking direct fire. Builds character.",
      "Retreat? Our engineers forgot to install reverse thrusters on the Red Cavalry.",
    ],
    agree: [
      "Solid terms. Go, we will handle your flank.",
      "Agreed. The Rim needs steadier friends than most.",
    ],
    refuse: [
      "No deal. We did not hold Ordinian to fold now.",
      "Negative. Take that bargain somewhere softer.",
    ],
    threat: [
      "Push our line and we will rally every survivor in the sector against you.",
      "Bring your siege fleet; Fortress Revelation has broken stronger armadas than yours.",
    ],
    thanks: [
      "Your aid keeps the beacon burning on Ordinian. We owe you one.",
      "Gratitude from the Last Bastion. We remember who stood beside us.",
    ],
    greet: [
      "Revelation Control online. State your business, friend.",
      "Hail, neighbor. Keep the beacons lit and the borders steady.",
    ],
    plead: [
      "We are still clearing the Nekro wreckage off Ordinian! Give us room to rebuild!",
      "Look at the Seraphs overhead. Turn your guns on the real horrors of the Rim.",
    ],
  },
  deepwrought: {
    taunt: [
      "You stare at the sky and miss the abyssal currents dragging your fleet under.",
      "Surface tactics are so loud. Come test your hull at ten thousand fathoms.",
    ],
    joke: [
      "Yes, the D.W.S. Luminous is flooded on purpose. Bring a respirator if you visit.",
      "The Universities argued for decades over ethics; we just sang our theorems to the abyss.",
    ],
    agree: [
      "~Together-sing-one-your hypothesis holds true. The Scholarate agrees.",
      "Agreed. Life triumphs when our currents run together.",
    ],
    refuse: [
      "Shallow terms. The Deepwrought decline.",
      "No. We left the Universities to break chains, not forge new ones.",
    ],
    threat: [
      "Crowd Ikatena again and learn what abyssal pressure does to a cruiser hull.",
      "We shattered Mahact thralldom with the Arbitrator; do not mistake scholars for prey.",
    ],
    thanks: [
      "Your aid lights our deep trenches. Thank you.",
      "~Together-ends-suffering-most generous. Ikatena notes your kindness.",
    ],
    greet: [
      "~Together-sing-deep-greetings from the trenches of Ikatena.",
      "Care to trade charts of the abyss, surface-dweller?",
    ],
    plead: [
      "Ikatena has bled enough under Mahact chains! Leave our seas in peace!",
      "Spare our deep enclaves; we share our research freely with all who ask.",
    ],
  },
  firmament: {
    taunt: [
      "Why ask who should rule you when Cronos is already dismantling your throne?",
      "Your generals look loyal. Give our cadre until morning.",
    ],
    joke: [
      "Easy now, that forged pamphlet in your barracks is completely satirical.",
      "We respect the Council right up until the floor gives way under the Promenade.",
    ],
    agree: [
      "A quiet bargain between equals serves us both. Done.",
      "Agreed. Keep your eyes open and your channels clean.",
    ],
    refuse: [
      "No thanks. Why have rulers at all?",
      "Declined. Try selling that leash to someone else.",
    ],
    threat: [
      "Push the Firmament and your own garrisons will open the gates for us.",
      "Check your officers' loyalty before you rattle your saber at Tallin.",
    ],
    thanks: [
      "Useful, and cleanly done. My thanks.",
      "A smart investment on your part. The cadre remembers.",
    ],
    greet: [
      "Greetings, friend. Tired of bowing to the great houses yet?",
      "Let us talk quietly, away from imperial ears.",
    ],
    plead: [
      "We fight to end emperors, not to become one. Turn your guns toward the Core!",
      "Leave Cronos in peace; the Firmament makes a far better ally than a shadow at your back.",
    ],
  },
  obsidian: {
    taunt: [
      "Your beacons are dying one by one. Listen closely to the silence.",
      "Case Midnight Omega: your own captains already whisper our name in the dark.",
    ],
    joke: [
      "One universe is already winding down. Tick, tick, tick.",
      "Do not worry about the static on your comms. It is only looking back.",
    ],
    agree: [
      "The hollow accepts your bargain. For now.",
      "Agreed. Keep your false lanterns away from Cronos.",
    ],
    refuse: [
      "Hollow words. Rejected.",
      "No. The Veil chooses its own harvest.",
    ],
    threat: [
      "Step across the Veil and nothing returns to file a final report.",
      "Extinguish your pride, or mayday will be your fleet's last broadcast.",
    ],
    thanks: [
      "Your offering feeds the dark.",
      "Noted in silence. You have bought yourself a little time.",
    ],
    greet: [
      "The beacons are out. Welcome to the hollow.",
      "The Veil of Stars holds. Something behind it stirs.",
    ],
    plead: [
      "Look away from the Veil; you do not want to see what watches behind it.",
      "Disturb us and the knife draws your way. Choose another orbit.",
    ],
  },
  crimson: {
    taunt: [
      "Cut the cord, burn the seal, and watch your pretty blockade fracture!",
      "The Core forgot Ahk Creuxx existed. Tonight we remind them!",
    ],
    joke: [
      "Imperial charts insist our wormhole is impossible. Good thing we ignore imperial charts.",
      "Our Exiles fly on salvaged armor and pure unending spite.",
    ],
    agree: [
      "Fair enough. The Rebellion takes a straight deal when it sees one.",
      "Agreed. Just do not try putting Mahact chains back on us.",
    ],
    refuse: [
      "No chance. We answer to no throne.",
      "Keep your gilded truce. We fight on our own frequency.",
    ],
    threat: [
      "Corner the Crimson Rebellion and we will tear your whole sector frequency apart!",
      "Send your cruisers; our Exiles know pain unending and hunger for yours.",
    ],
    thanks: [
      "Appreciate the supplies, friend. We will put them to loud use.",
      "Thanks. Good to know someone out here still respects exiles.",
    ],
    greet: [
      "Transponders off, blades drawn. What do you want?",
      "Greetings from Ahk Creuxx. Friend of the free, or another tyrant?",
    ],
    plead: [
      "We bled under Mahact chains and lost our home at the Gate. Leave us Ahk Creuxx!",
      "Save your ordnance for the kings in the Core; exiles have nothing left to steal.",
    ],
  },
  ralnel: {
    taunt: [
      "Your intel is three cycles out of date. Check who bought the update.",
      "Good luck catching a Linkship when we already own your transit lane.",
    ],
    joke: [
      "Delivery is guaranteed on time! Just mind the transit tariff and hazard surcharge.",
      "Your dignity have a price, unfortunately it on sale right now.",
      "Nanomachines Son !",
    ],
    agree: [
      "Cash in hand, seal on the ledger. We have a deal!",
      "Agreed! Our couriers are already inbound to settle accounts.",
    ],
    refuse: [
      "Terrible margins. The Consortium passes.",
      "No deal. My *zio qen* accountants would throw me out an airlock.",
    ],
    threat: [
      "Cheat the web of obligation and every pirate on the Rim gets your convoy codes.",
      "Corner a Ral Nel crew and watch how fast survival instincts turn lethal.",
    ],
    thanks: [
      "Pleasure doing business! Commend our couriers to the Council Registry!",
      "Much obliged! Your preferred-client rate is already active.",
    ],
    greet: [
      "Ral Nel Consortium at your service! Cash in hand, or opening a line of credit?",
      "Hail, client! What obligation can we balance today?",
    ],
    plead: [
      "Whoa, easy! Firing on your own couriers defies both gravity and arithmetic!",
      "Do not burn Fei Zeha's docks; half the sector's microprocessors route through our ledgers!",
    ],
  },
};

/** Cytat frakcji z `factionLore.ts` („tekst — autor”), bez ozdobnych cudzysłowów. */
function factionQuote(faction: string): string | null {
  const lore = FACTION_LORE[faction];
  const quote = lore?.quote?.trim().replace(/^[“"]+|[”"]+$/g, "");
  if (!quote) return null;
  return lore?.quoteAuthor ? `${quote} — ${lore.quoteAuthor.replace(/^[—–-]\s*/, "")}` : quote;
}

/** Wszystkie kwestie kategorii dla frakcji (własne, a gdy brak — domyślne). */
export function voiceLinesFor(faction: string | null | undefined, category: VoiceCategoryId): string[] {
  if (!faction) return [];
  if (category === "quote") {
    const quote = factionQuote(faction);
    return quote ? [quote] : [];
  }
  const own = FACTION_VOICE_LINES[faction]?.[category] ?? [];
  const lines = own.length ? own : (DEFAULT_VOICE_LINES[category] ?? []);
  return lines.filter((line) => line.trim().length > 0);
}

/** Losowa kwestia kategorii (lub null, gdy brak). `random` do testów. */
export function pickVoiceLine(
  faction: string | null | undefined,
  category: VoiceCategoryId,
  random: () => number = Math.random,
): string | null {
  const lines = voiceLinesFor(faction, category);
  return lines.length ? lines[Math.floor(random() * lines.length)] : null;
}
