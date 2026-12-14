/*
 * TEKSTY KRONIKI IMPERIUM („Codex of the Lazax") — wszystko, co czyta się w księdze, jest tutaj.
 * Edytuj swobodnie: każda pula to lista wariantów, silnik wybiera jeden deterministycznie
 * (to samo zdarzenie zawsze dostaje ten sam tekst), więc im więcej wariantów, tym mniej powtórzeń.
 *
 * Znaczniki w tekście (nieznane zostają puste):
 *   {A} główny bohater zdarzenia   {Ae} to samo, ale z przydomkiem („the Federation of Sol")
 *   {B} druga strona               {Be} jej przydomek
 *   {Ae}/{Be} with an epithet close their own appositive comma when a word follows (see fill() in buildChronicle.ts)
 *   {planet} planeta               {system} system             {obj} cel (punktowany)
 *   {law} prawo/agenda             {tech} technologia          {relic} relikt
 *   {leader} lider                 {card} karta                {n} liczba
 *   {round} numer rundy            {ordinal} „first", „second"…
 * Tekst bitew pochodzi z `entities/lore/battleLore.ts` (ten sam co w oknie wyniku bitwy).
 */

export type ChronicleKind =
  | "prologue"
  | "battle"
  | "conquest"
  | "homeworld"
  | "settle"
  | "score"
  | "law"
  | "agenda"
  | "tech"
  | "relic"
  | "leader"
  | "hero"
  | "throne"
  | "fall"
  | "fracture"
  | "supernova"
  | "deal"
  | "strategy"
  | "explore"
  | "speaker"
  | "victory";

/** Zdarzenia „drugiego planu": ukryte w widoku „Major events", widoczne po przełączeniu. */
export const MINOR_KINDS: ReadonlySet<ChronicleKind> = new Set([
  "tech",
  "deal",
  "strategy",
  "explore",
  "speaker",
]);

/** Przydomki frakcji do zdań w stylu kronikarskim; brak wpisu = sama nazwa frakcji. */
export const FACTION_EPITHET: Record<string, string> = {
  arborec: "the Arborec, children of the Symphony",
  argent: "the Argent Flight, zealous wings of the Torus",
  bastion: "the Last Bastion, wardens of the unbroken wall",
  cabal: "the Vuil'raith Cabal, devourers of what they conquer",
  crimson: "the Crimson Rebellion, banner of the unbowed",
  deepwrought: "the Deepwrought Scholarate, keepers of the deep",
  empyrean: "the Empyrean, watchers of the Void",
  firmament: "the Firmament, quiet architects of the outer dark",
  ghost: "the Ghosts of Creuss, born of the gate",
  hacan: "the Emirates of Hacan, merchant-princes of the stars",
  jolnar: "the Universities of Jol-Nar, masters of the hidden law",
  keleresa: "the Council Keleres, wardens of the Argent wing",
  keleresm: "the Council Keleres, enforcers of the Fringe",
  keleresx: "the Council Keleres, keepers of the Lazax ledger",
  l1z1x: "the L1Z1X Mindnet, cybernetic heirs of the Lazax",
  letnev: "the Barony of Letnev, iron lords of the dark",
  mahact: "the Mahact Gene-Sorcerers, lords of the long memory",
  mentak: "the Mentak Coalition, corsairs of the Fringe",
  muaat: "the Embers of Muaat, forgers of war suns",
  naalu: "the Naalu Collective, readers of what is yet to come",
  naaz: "the Naaz-Rokha Alliance, tenders of the living machine",
  nekro: "the Nekro Virus, the endless hunger",
  nomad: "the Nomad, drifting blade of the lost",
  obsidian: "the Obsidian, sworn to no light",
  ralnel: "the Ral Nel Consortium, brokers of the rebuilt",
  saar: "the Clan of Saar, a people forever on the move",
  sardakk: "the N'orr, whose cry is war",
  sol: "the Federation of Sol, builders of the great shipyards",
  titans: "the Titans of Ul, sleepers beneath their world",
  winnu: "the Winnu, stewards of the Lazax court",
  xxcha: "the Xxcha Kingdom, patient as stone",
  yin: "the Yin Brotherhood, glad to walk into the fire",
  yssaril: "the Yssaril Tribes, masters of the quiet knife",
};

export type Pool = string[];

const ORDINALS = [
  "zeroth",
  "first",
  "second",
  "third",
  "fourth",
  "fifth",
  "sixth",
  "seventh",
  "eighth",
  "ninth",
  "tenth",
];

export const ordinalWord = (n: number): string => ORDINALS[n] ?? `${n}th`;

/** O czym była poprzednia runda — wybiera kronikarza i pulę zdań otwierających. */
export type OpenerTheme =
  | "start"
  | "throne"
  | "fall"
  | "homeworld"
  | "hero"
  | "war"
  | "law"
  | "relic"
  | "score"
  | "quiet";

export type Chronicler = { name: string; title: string; themes: OpenerTheme[] };

/**
 * KANON: dziesięciu kronikarzy Scriptorium Custodianów na Mecatol Rex — archiwistów, którzy
 * od upadku Lazax spisują dzieje galaktycznych potęg (motto Custodia Vigilia z assetów:
 * „Pax magnifica, bellum gloriosum"). Imiona w stylu Winnu (Berekar Berekon, Rickar Rickani:
 * podwojony rdzeń). Rozdział cytuje kronikarza, którego specjalność pasuje do tego, co
 * wydarzyło się w POPRZEDNIEJ rundzie; ten sam kronikarz nie wraca, dopóki są wolni.
 */
export const CHRONICLERS: Chronicler[] = [
  { name: "Tavorin Tavoris", title: "Archivist of the Silent Court", themes: ["start", "quiet"] },
  { name: "Marek Maranth", title: "Warden of the Long Record", themes: ["war"] },
  { name: "Halvar Halvanis", title: "Scribe of the Fallen Throne", themes: ["fall", "homeworld"] },
  { name: "Ilvar Ilvanor", title: "Voice of the Last Council", themes: ["law"] },
  { name: "Corvan Corvinus", title: "Keeper of the Lazax Ledger", themes: ["score"] },
  { name: "Seldin Seldara", title: "Reader of Ashes", themes: ["war", "homeworld"] },
  { name: "Doran Doravel", title: "Chronicler of Mecatol", themes: ["throne"] },
  { name: "Pelor Pelanis", title: "Keeper of the Unwritten Hours", themes: ["quiet", "score"] },
  { name: "Berenik Berenis", title: "Seeker of Relics", themes: ["relic"] },
  { name: "Ostrin Ostravel", title: "Last Witness of the Custodians", themes: ["hero", "fall"] },
];

/**
 * Zdania otwierające rozdział — o tym, co działo się w poprzedniej rundzie. Znaczniki:
 * {A} {B} bohaterowie (z najważniejszego zdarzenia), {place} miejsce, {n} liczba bitew,
 * {detail} nazwa prawa/reliktu/celu, {lead} lider wyścigu, {vp} jego punkty.
 */
export const OPENERS: Record<OpenerTheme, Pool> = {
  start: [
    "No Emperor sat on Mecatol Rex, and the whole galaxy knew it. The Custodians keep the gate and I keep the record. Let the contenders begin.",
    "The throne of the Lazax stands empty. Pax magnifica, bellum gloriosum: peace is great, they said, and war is glorious. Every empire at the table will test both.",
    "A fresh volume opens in the Scriptorium, its pages blank and waiting. The fleets are fueled along the rim, and every envoy keeps one hand near the exit.",
    "The old Empire has been dust for centuries, yet its chair still commands the room. I dip my stylus and wait to see who moves first.",
  ],
  war: [
    "The last cycle belonged to the sword: {n} battles, and the fiercest at {place}, where {A} met {B}. I counted the dead, as I am bound to.",
    "Smoke still hung over {place} when the new cycle began. {A} and {B} had left the wreckage there.",
    "Last cycle, {A} struck and {B} answered at {place}. The ledger of the Custodians stays impartial, though it forgets nothing.",
    "My ink barely dried between dispatches last cycle. {n} engagements filled the star-charts, most of them between {A} and {B} over {place}.",
    "Diplomacy stepped aside for {n} battles in the last cycle. Above {place}, {A} and {B} spent the cycle shooting, and their envoys have gone quiet.",
    "{n} clashes filled the last cycle. The worst of them came at {place}, where {A} and {B} fought until one side broke off.",
    "The repair yards worked through the night after {n} engagements last cycle. None left deeper scars than the fight between {A} and {B} at {place}.",
    "Warships had the floor last cycle: {n} battles logged, the worst of them between {A} and {B} at {place}.",
  ],
  homeworld: [
    "A thing I never thought to write: {place}, the cradle of {B}, has fallen to {A}. The new cycle opens over that wound.",
    "{A} stands on {place} now, the heart of {B}. It took one cycle to get there, and word of it outran {A}'s own transports.",
    "The banners of {A} fly over {place}, where {B} once felt untouchable. Every other capital doubled its watch before dawn.",
    "{B} lost {place} to {A} last cycle. The news reached the Council before the smoke cleared, and half the delegations went home to count their own shields.",
  ],
  fall: [
    "A great power is gone: {A}. I write its name once more, because after this cycle no one else will.",
    "The last cycle took {A} from the table. The stars do not mourn, so the scribes must.",
    "One fewer seat was filled when the Conclave bells rang. {A} was gone by the end of the last cycle; its creditors and rivals are already dividing the wreckage.",
    "I closed the ledger of {A} before sunrise. Empires rarely end in song; most simply run out of worlds.",
  ],
  throne: [
    "The seal of Mecatol Rex is broken. {A} lifted it, and the Custodians stepped aside. From this cycle on, the throne is an open prize.",
    "The Custodians have left their post on Mecatol, and {A} holds the keys. Fleets across the galaxy are already burning for the Core.",
    "The ancient gates of Mecatol City stand wide after {A} claimed the square. Every fleet in the galaxy recalculated its jump to the Core that night.",
    "{A} cleared the Custodians from Mecatol Rex last cycle. Every rival fleet is now measuring its jump to the Core.",
  ],
  hero: [
    "In the last cycle {A} did something the old war songs never managed. Half the Conclave wants to applaud. The other half has started locking its doors.",
    "{A} did something formidable last cycle. I will write down what it cost and let later scribes argue about whether it was worth it.",
    "Ordinary tactics stopped working last cycle when {A} made its move. Admirals across the sector are rewriting their plans around it.",
    "{A} unleashed something last cycle that half the Council is still trying to explain. The other half has gone quiet.",
  ],
  law: [
    "The Council spoke last cycle: \"{detail}\" is now law. The voting hall went quiet, and the losing delegates went straight to their comms.",
    "A new decree, \"{detail}\", binds the galaxy. Those who voted for it are smiling; those who opposed it are reading the fine print.",
    "After hours of bargaining, \"{detail}\" entered the imperial code. Rival delegations are already testing how far the wording bends.",
    "The last cycle belonged to the pen as \"{detail}\" passed the Conclave. By nightfall the first exemption requests were on the clerks' desks.",
    "The previous cycle ended beneath the Speaker's gavel with \"{detail}\" inscribed in the ledger. Half the chamber left furious.",
    "Senators traded favors until dawn to pass \"{detail}\". Now the fleets must live with what the diplomats signed.",
  ],
  relic: [
    "{A} came away from the last cycle with {detail}. The Scriptorium is still arguing over why anyone buried it in the first place.",
    "{detail} has a new keeper: {A}. The Scriptorium has had its own relic vaults recounted since the report came in.",
    "From the dust of forgotten ages, {A} claimed {detail}. The Scriptorium sent readers to verify the claim within the hour.",
    "{A} secured {detail} last cycle, and rival delegations asked the Scriptorium to confirm the find the same day.",
  ],
  score: [
    "{A} finished \"{detail}\" and the ledger leaned their way. {lead} leads the race with {vp} points, and every rival now knows exactly who to stop.",
    "The last cycle paid out quietly. \"{detail}\" went to {A}, and {lead} stands first with {vp} points.",
    "Progress rarely looks dramatic until you check the tally. After {A} claimed \"{detail}\", {lead} holds the front with {vp} points.",
    "{A} completed \"{detail}\", and the rivals stopped pretending they had not been watching. {lead} now paces the field on {vp} points.",
    "The clerks updated the imperial roll after {A} secured \"{detail}\". With {vp} points, {lead} sits closest to the crown.",
    "\"{detail}\" fell to {A} last cycle, and {lead} kept the top of the tally at {vp} points.",
    "As {A} checked off \"{detail}\", the race tightened across the Core. {lead} enters the new cycle ahead on {vp} points.",
  ],
  quiet: [
    "The last cycle passed in near silence. I have rarely had so little to write, and never trusted such a silence less.",
    "Nothing of note happened last cycle. I have written that sentence before, and I did not trust it then either.",
    "The fleets stayed in dock and the guns stayed cold last cycle. Everyone I asked about it wanted to talk about something else.",
    "A peaceful cycle, on paper at least. The repair yards finished their ledgers early for once.",
  ],
};

/** Wiersz o stanie punktów na koniec rozdziału. */
export const STANDINGS_LEAD: Pool = [
  "At the close of the cycle, {A} stood highest in the race for the throne with {n} points.",
  "When the cycle ended, {A} led the race with {n} points. The others spent the recess doing sums.",
  "The ledgers closed with {A} ahead on {n} points.",
  "By nightfall, {A} held the front of the pack with {n} points. Every other delegation left the chamber having recalculated its plans.",
  "The Speaker tallied the marks and placed {A} first at {n} points.",
  "With {n} points recorded, {A} ended the cycle ahead of every rival.",
  "The Scriptorium sealed the chapter with {A} at the top of the tally on {n} points.",
  "Every envoy left the rotunda calculating how to stop {A}, now standing at {n} points.",
  "The cycle's final reckoning favored {A}, who held the lead on {n} points.",
  "At {n} points, {A} finished the cycle in first place, and the gap did not go unnoticed.",
  "Clerks pinned {A}'s seal at the top of the roll with {n} points as the bells rang.",
];

export const STANDINGS_TIE: Pool = [
  "At the close of the cycle, the race was tied at {n} points. The throne itself stayed unclaimed.",
  "The cycle ended in a dead heat at {n} points.",
  "No single power pulled clear; the leaders finished level on {n} points.",
  "The ledgers closed with the frontrunners locked together at {n} points.",
  "Equal on {n} points at the cycle's end, the leaders watched each other across the table and said very little.",
  "The tally gave no clear leader, leaving the foremost rivals deadlocked at {n} points.",
  "As the chapter closed, the top seats shared {n} points and very little trust.",
];

export const POOLS: Record<Exclude<ChronicleKind, "battle">, Pool> = {
  prologue: [
    "{n} powers answered the call of the empty throne. This is the chronicle of what they did.",
    "The Lazax are gone. {n} empires remain, and every one of them has already ordered its fleets toward the Core.",
    "{n} banners gathered along the edges of the star-charts, each fleet already plotting its jump to Mecatol Rex.",
    "From {n} distant capitals, fleets broke orbit toward the Core. The Scriptorium opens its pages.",
    "When the great seal cracked, {n} contenders stepped forward to claim what the First Empire left behind.",
  ],
conquest: [
    "{Ae} took {planet} from {B}. The banners above {planet} changed in a single day.",
    "{planet} fell to {Ae}. {B} watched it go and did not forgive.",
    "The garrisons of {B} on {planet} were broken, and {A} raised a new flag over the ruins.",
    "{A} marched onto {planet} and {B} marched off it, leaving the spaceports to the newcomers.",
    "By the end of the day, {planet} belonged to {Ae}. {B}'s flag came down before nightfall.",
    "{B}'s governors surrendered {planet} before dusk, handing the spaceports to {Ae}.",
    "The borders shifted at {planet}, where {A} took the world from {B} in a single ground campaign.",
    "{A} secured {planet} over {B}'s protests. By evening the world flew {A}'s colors.",
    "Local beacons on {planet} switched from {B}'s codes to {A}'s before the dust even settled.",
    "{B} lost its foothold on {planet} as {Ae} put troops on every landing field.",
    "The mapmakers crossed out {B}'s seal over {planet} and inked in {A}.",
    "After a short fight, {planet} passed from {B} to {Ae}. No treaty followed; none was offered.",
    "{A} struck {planet} from {B}'s ledger and added its docks and taxes to {A}'s own.",
    "Supply lines for {B} snapped at {planet} the hour {A}'s troops claimed the capital.",
    "What {B} built on {planet} now answers to {Ae}.",
    "{planet} changed hands in the last push: {A} drove {B} off the surface.",
  ],
  homeworld: [
    "{Ae} stood on {planet}, the cradle of {B}, and the sky was full of strangers.",
    "{planet} was the heart of {B}. Now {A} holds it, and the capital's ministries answer to {A}.",
    "{planet}, ancestral seat of {B}, fell into the hands of {Ae} after a siege the whole galaxy had been watching.",
    "The founding monuments of {B} on {planet} now stand in the shadow of {A}'s transports.",
    "{A} breached the inner defenses of {planet}. {B} has no home left to retreat to.",
    "When {Ae} occupied {planet}, {B}'s fleets lost their home port in the same hour.",
  ],
settle: [
    "{Ae} claimed {planet} and put down roots.",
    "No fleet defended {planet}. {A} simply arrived, and it was theirs.",
    "{A} planted a claim on {planet}, and their realm grew by one world.",
    "{planet} gained a new master in {Ae}.",
    "Survey beacons belonging to {A} flickered to life across {planet}. The world was on {A}'s charts by nightfall.",
    "Unopposed in orbit, {Ae} landed garrisons on {planet} and drafted its first tax charter.",
    "{A} extended its reach to {planet}, an empty dot on the charts until that day.",
    "Local beacons above {planet} switched to {A}'s frequencies without a single shot fired.",
    "Drop-shuttles from {A} touched down on {planet}, and the empire's flag went up before dark.",
    "{Ae} staked a banner on {planet} before any rival scout could reach the jump-point.",
    "{planet} entered the imperial charts under {A}'s seal.",
    "{A} annexed {planet} without firing a shot, and its docks now service {A}'s border patrols.",
    "With no garrison to object, {Ae} brought {planet} under imperial administration.",
    "The star-charts updated at dawn to list {planet} under {A}'s rule.",
  ],
score: [
    "{Ae} fulfilled \"{obj}\", and the clerks entered it without argument.",
    "\"{obj}\" was finished by {A}, and the Speaker had no choice but to mark it.",
    "{A} achieved \"{obj}\", moving one step closer to the throne.",
    "\"{obj}\" was entered in the Codex under the name of {Ae}.",
    "Clerks in the Conclave logged \"{obj}\" under {A}'s seal, nudging the race forward.",
    "With \"{obj}\" complete, {A} forced every rival to redraw its timetable.",
    "{A} met every demand of \"{obj}\", earning another notch in the imperial tally.",
    "The chroniclers inked \"{obj}\" beside the name of {Ae}.",
    "Envoys murmured as {A} presented proof of \"{obj}\" before the Council floor.",
    "{Ae} sealed \"{obj}\" and had the entry made in the Codex.",
    "{A} claimed credit for \"{obj}\". The Conclave's tally moved in {A}'s favor.",
    "No rival could dispute it: \"{obj}\" stood completed under {A}'s banner.",
    "The tally shifted in {A}'s favor the moment \"{obj}\" was verified by the scribes.",
    "Quiet applause and loud glares greeted {Ae} upon completing \"{obj}\".",
    "{A} entered \"{obj}\" in its ledger, and the scribes copied the entry into the Codex.",
    "When \"{obj}\" was called complete, {A} stepped forward to receive the mark.",
  ],
law: [
    "The Council passed \"{law}\". The vote was close enough to be remembered.",
    "\"{law}\" became the law of the galaxy, and the voting hall fell quiet for a moment.",
    "The Council enacted \"{law}\". The ink was barely dry before someone began looking for a way around it.",
    "By the will of the Council, \"{law}\" now binds every fleet in the Core and beyond.",
    "The gavel fell on \"{law}\", and the losing delegations left the hall already reading it for loopholes.",
    "After a tense tally, \"{law}\" entered the statutes while the losing delegates drafted reprisals in the cloakroom.",
    "\"{law}\" carried the chamber, and the corridors filled with aides carrying the news to their fleets.",
    "With \"{law}\" ratified, imperial clerks spent the night rewriting half the sector charters.",
    "The Conclave stamped its seal upon \"{law}\", leaving half the delegates cheering and the rest reaching for their comms.",
    "\"{law}\" passed into imperial precedent, enforced by custom and the threat of a blockade.",
    "A narrow majority pushed \"{law}\" through the chamber before the opposition could rally.",
    "The scribes inscribed \"{law}\" in the great book, and the opposition benches emptied before the ink dried.",
  ],
 agenda: [
    "The Council convened to hear \"{law}\".",
    "\"{law}\" was brought before the Council, and every delegate began to count their votes.",
    "A new matter was laid before the Conclave: \"{law}\".",
    "The Speaker unsealed \"{law}\", sending aides scrambling across the rotunda floor.",
    "Debate opened on \"{law}\". The first speaker had barely sat down before the threats started.",
    "Clerks distributed copies of \"{law}\" to every seat, and the quiet bargaining began.",
    "The chamber doors sealed as \"{law}\" was read into the record.",
    "Whispers rippled through the gallery the instant \"{law}\" appeared on the docket.",
    "Delegates leaned forward over their voting plinths to weigh \"{law}\".",
    "The Conclave paused its wars long enough to argue over \"{law}\".",
    "\"{law}\" took the floor, and delegations began checking old alliances against its clauses.",
    "Every faction weighed the cost of \"{law}\" while the Speaker called for order.",
    "Aides raced between booths with encrypted notes as \"{law}\" came up for a vote.",
    "The rotunda grew loud as the Speaker placed \"{law}\" before the assembled powers.",
  ],
tech: [
    "{Ae} mastered {tech}. Rival laboratories heard the news before the tests ended.",
    "{A} finished work on {tech} and moved it straight from blueprint to fleet.",
    "In the laboratories of {A}, {tech} stopped being a theory.",
    "Field trials put {tech} into active service for {A} across their sector.",
    "Engineers serving {Ae} cracked the final barrier on {tech}.",
    "Spies across the galaxy scrambled to copy {tech} the moment {A} unveiled it.",
    "{A} unlocked {tech}. Rival engineers were sent back to their drawing boards the same week.",
    "Drydocks across {A}'s territory began retrofitting hulls with {tech} before dawn.",
    "The archives logged a fresh advance for {Ae}: {tech}.",
    "What began as an expensive rumor in {A}'s academies became working hardware under the name {tech}.",
    "{A} brought {tech} online, and neighboring fleets revised their patrol plans within the week.",
    "Research teams under {A}'s banner delivered {tech} ahead of schedule.",
    "{Ae} perfected {tech} last cycle, and the news went out on every fleet channel.",
    "{A} finalized {tech}, and its first hulls left the yards that week.",
    "Quiet celebrations broke out in {A}'s research spires upon the completion of {tech}.",
    "Encrypted schematics for {tech} began circulating through {A}'s command channels.",
  ],
  relic: [
    "{Ae} claimed the relic {relic}, a thing older than the Lazax themselves.",
    "{relic} passed into the hands of {A}. The vault it came from had held it since before the Lazax fell.",
    "From the dust of a forgotten world, {A} lifted {relic}.",
    "Ancient seals gave way before {Ae}, and {relic} came out of the vault into daylight.",
    "Word spread quickly across the net: {A} now holds {relic}.",
    "Archivists on Mecatol Rex read the report on {relic} twice before they believed it had gone to {Ae}.",
  ],
leader: [
    "{leader} answered the call of {Ae}.",
    "{A} brought {leader} into active command. Neighboring fleets updated their files.",
    "The service of {leader} to {Ae} was sworn that day.",
    "Fleet channels crackled as {leader} assumed their post under {A}'s banner.",
    "{A} unlocked the full authority of {leader}. Rival commanders started watching {A}'s borders more closely.",
    "With {leader} stepping onto the bridge, war plans stopped being exercises for {Ae}.",
    "Orders signed by {leader} began flowing out of {A}'s headquarters.",
    "Rival fleets named {leader} on their channels within hours of the appointment under {A}.",
  ],
hero: [
    "{leader} of {Ae} entered the war in person. The fighting is still being mapped.",
    "{A} called upon {leader}, and the course of the war bent around them.",
    "The great champion {leader} acted for {Ae}. Scout reports from that sector are still coming in.",
    "{leader} made one move for {A}, and the sector's borders were redrawn around it.",
    "The hour {leader} moved at {A}'s command is already being entered in the fleet logs.",
    "The Scriptorium set aside a full page for {leader}, whose act for {Ae} the Conclave is still trying to classify.",
    "When {leader} intervened for {A}, even veteran admirals fell silent at their holomaps.",
    "The hour belonged to {leader}, whose decisive act for {Ae} every neighboring fleet had to answer.",
  ],
  throne: [
    "The Custodians left Mecatol Rex. {Ae} lifted the seal of the Lazax and opened the throne room to the galaxy.",
    "{A} broke the old seal on Mecatol Rex. The Custodians stood down, and every fleet turned for the Core.",
    "On Mecatol Rex, the Custodians gave way to {Ae}, placing the throne within reach of every contender.",
    "The ancient wardens of Mecatol City yielded their keys to {A}. Their post, held for centuries, stood empty by nightfall.",
    "When {Ae} stepped across the threshold of the Imperial Palace, every rival fleet turned toward the Core.",
  ],
  fall: [
    "{A} was lost. Their banners vanished from the charts, and the stars closed over their name.",
    "The realm of {A} fell silent. Its last worlds were gone, and no relief fleet came.",
    "With their last world taken, {Ae} faded from the race for the throne.",
    "The seat of {A} stood empty in the Conclave. Its worlds had been divided before the bells finished ringing.",
    "History closed the book on {Ae}. Neighboring powers took its border worlds within the cycle.",
  ],
  fracture: [
    "{Ae} tore open the Fracture. Every chart in the Scriptorium was marked wrong within the hour.",
    "{A} breached the Fracture, and every listening post in range logged the tear.",
    "Space split like cracked glass at {A}'s touch, exposing the dark corridors of the Fracture.",
    "Ignoring every warning from the Scriptorium, {Ae} stepped straight into the Fracture.",
    "A tear widened along the rim as {A} forced the Fracture open.",
  ],
  supernova: [
    "{A} detonated the Nova Seed. {system} was a living sector; now its worlds are ash and its lanes are closed.",
    "A new sun was born where {system} had been. {Ae} has answered no inquiries since.",
    "Blinding fire swallowed {system} at {A}'s command, erasing every chart of the region in a heartbeat.",
    "Where {system} once turned, only an incandescent maelstrom remains, and {Ae} put it there.",
    "{A} cracked the heavens over {system}, leaving behind a star that no conventional hull can cross.",
  ],
deal: [
    "{A} and {B} came to an agreement in a closed booth. Their cargo shuttles were loading as doors opened.",
    "{Ae} and {B} sat down together and rose with a deal. Neither put the price in writing.",
    "{A} traded with {B}. The cargo moved that same cycle, under sealed manifests.",
    "Envoys from {A} and {B} exchanged sealed manifests away from the Council's ears.",
    "A handshake between {A} and {B} shifted resources across the border before anyone else could bid.",
    "{A} and {B} found common profit for a cycle. Their aides kept copies of everything.",
    "Coin and favors passed between {A} and {B} under the table.",
    "Cargo shuttles moved smoothly between {A} and {B} under a newly inked understanding.",
    "{A} and {B} struck a quiet bargain. Within a week, neighboring courts were asking what it contained.",
    "Terms were settled between {A} and {B} in a back corridor of the rotunda.",
    "For one brief cycle, {A} and {B} chose profit over plasma.",
    "The ledgers recorded a private transfer between {A} and {B}, with no further explanation offered.",
    "{A} and {B} signed a quick compact, each convinced they had gotten the better end.",
    "Diplomats for {A} and {B} left the booth smiling. The other delegations watched in silence.",
    "A discreet exchange of goods and promises linked {A} and {B} for the cycle.",
    "What {A} and {B} settled behind closed doors had fleets changing course by nightfall.",
  ],
strategy: [
    "{Ae} played {card}.",
    "{A} played {card}, and every plan after it bent.",
    "{card} was {A}'s chosen instrument.",
    "The tempo shifted as {Ae} activated {card}. Every neighboring fleet had to answer it.",
    "{A} committed to {card}, setting the pace for the rest of the round.",
    "Across the holomaps, admirals paused to answer {A}'s use of {card}.",
    "With crisp timing, {Ae} put {card} into motion.",
    "Dispatches flared across the sector as {A} invoked {card}.",
    "Every rival checked their reserves the instant {A} triggered {card}.",
    "{A} seized the initiative of the hour by playing {card}.",
    "All eyes in the Conclave went to {Ae} when {card} was activated.",
    "{A} played {card} cleanly, and the table spent the round answering it.",
    "Command channels lit up across the galaxy as {A} called {card}.",
    "{Ae} waited for its moment, then brought {card} to bear.",
    "{A}'s seal went on {card}, and the cycle bent around it.",
    "When {A} enacted {card}, fleets and treasuries shifted to meet it.",
  ],
explore: [
    "{Ae} explored {planet} and found ground the imperial charts had never marked.",
    "{A} sent surveyors to {planet}; they returned carrying {card}.",
    "Beneath the dust of {planet}, scouts for {A} uncovered {card}.",
    "{A}'s expedition on {planet} paid off handsomely, logging {card} into their manifests.",
    "Frontier teams from {Ae} combed the ruins of {planet} and emerged with {card}.",
    "{A} pulled {card} out of the frontier of {planet} and entered it in the ledger.",
    "Deep scans of {planet} rewarded {A} with {card}.",
    "A salvage crew working for {A} broke open an old vault on {planet} and found {card}.",
    "{Ae} recovered {card} from {planet}, unmarked on every chart.",
    "Survey drones dispatched by {A} mapped the wilds of {planet} and flagged {card}.",
    "Between the storms and rubble of {planet}, {A}'s scouts secured {card}.",
    "{A}'s teams left {planet} carrying {card}, and the hold manifest was sealed before launch.",
    "Field notes from {planet} credited {Ae} with recovering {card}.",
    "Scouts for {A} dug deeper than anyone before them on {planet} and came back with {card}.",
  ],
speaker: [
    "{Ae} took the gavel and became Speaker.",
    "The right to speak first passed to {A}.",
    "{A} assumed the Speaker's podium. The docket for the next vote was now {A}'s to set.",
    "The golden baton moved to {Ae}, and the envoys near the podium straightened their collars.",
    "Order of business now bends to {A}, newly seated as Speaker of the Conclave.",
    "With the gavel in {A}'s hand, the next round of politics will run on {A}'s schedule.",
    "The Speaker's chair changed hands and settled under {A}'s banner.",
    "{A} claimed the high lectern on Mecatol Rex. Who spoke first, and for how long, was now {A}'s call.",
    "Clerks bowed to a new Speaker as {Ae} took command of the floor.",
    "The gavel rested before {A}. The first word in the next Conclave would be {A}'s.",
  ],
  victory: [
    "{Ae} took the throne of the Lazax. The scribes sealed the volume the same night.",
    "{A} sat on the throne of Mecatol Rex. The rivals who had opposed {A} came to kneel in the square within the week.",
    "The race was over. {A} stood crowned as Emperor, and the heralds proclaimed the name before noon.",
    "The banners of {Ae} rose above the Imperial Palace, closing this volume of the Codex of the Lazax.",
    "One power outlasted them all: {Ae} claimed Mecatol Rex, and the scribes sealed the final page.",
  ],
};

/** Uchylenie prawa przez Radę. */
export const REPEAL: Pool = [
  "The Council repealed \"{law}\". Clerks struck it from the codex the same hour.",
  "\"{law}\" was struck from the books by a vote of the Council.",
  "With a single motion, the Conclave erased \"{law}\" from the imperial code.",
  "Clerks fed \"{law}\" into the shredder after the Council voted to repeal its own precedent.",
  "\"{law}\" stood until the Council found it inconvenient, then repealed it in a single vote.",
];

/** Podtytuły (małe nagłówki) wpisów. */
export const KIND_LABEL: Record<ChronicleKind, string> = {
  prologue: "Prologue",
  battle: "Battle",
  conquest: "Conquest",
  homeworld: "A Homeworld Falls",
  settle: "New Colony",
  score: "A Deed Recorded",
  law: "The Council Decides",
  agenda: "The Council Convenes",
  tech: "Technology",
  relic: "Relic Found",
  leader: "A Leader Rises",
  hero: "A Hero Acts",
  throne: "The Throne Opens",
  fall: "A Power Falls",
  fracture: "The Fracture",
  supernova: "Nova Seed",
  deal: "A Deal Struck",
  strategy: "Strategy",
  explore: "Exploration",
  speaker: "Speaker",
  victory: "The Throne Is Taken",
};