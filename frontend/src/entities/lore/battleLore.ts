/*
 * NARRACJA BITEW — generowany opis wyniku walki („co się stało”). Czysta warstwa prezentacyjna:
 * niczego nie zmienia w regułach, a czyta tylko to, co silnik już zapisał (straty, rundy, zwycięzca).
 * Używana w ekranie wyniku bitwy (BattleSummary) i w historii bitew w teczce systemu
 * (SystemDossier) — ten sam tekst w obu miejscach dla tej samej bitwy (wariant wybiera ziarno).
 *
 * Teksty możesz dopisywać/zmieniać w `POOLS` poniżej. Znaczniki w tekście:
 *   {W} zwycięzca  {L} przegrany  {A} atakujący  {D} obrońca  {where} miejsce (system/planeta)
 *   {lostL} straty przegranego („4 ships”)  {lostW} straty zwycięzcy  {typesL} z czego
 *   („2 dreadnoughts and a carrier”)  {rounds} („a single round” / „3 rounds”)
 * Zestawy `attacker` / `defender` są losowane tylko, gdy wygrała ta strona.
 */

export type BattleKind = "space" | "ground";

export type BattleClass =
  | "crushing"
  | "decisive"
  | "hard_fought"
  | "pyrrhic"
  | "skirmish"
  | "annihilation"
  | "standoff"
  | "withdrawal";

export type BattleLoreInput = {
  kind: BattleKind;
  /** Nazwa miejsca: system (walka kosmiczna) albo planeta (naziemna). */
  where: string;
  attacker: string;
  defender: string;
  /** Strona, która utrzymała pole; `null` = remis / odwrót. */
  winner: "attacker" | "defender" | null;
  /** T-0561: battle ended by one side's withdrawal (a draw with ships left) — not an annihilation. */
  retreated?: boolean;
  rounds: number;
  attackerLost: number;
  defenderLost: number;
  /** Straty wg typu bazowego (np. `{ dreadnought: 2 }`) — do „z czego”. */
  attackerTypes?: Record<string, number>;
  defenderTypes?: Record<string, number>;
  /** Pełna nazwa jednostki (liczba pojedyncza) z typu bazowego; brak = pomijamy „z czego”. */
  typeName?: (baseType: string) => string;
  /** Stabilne ziarno (np. id bitwy) — ta sama bitwa zawsze dostaje ten sam tekst. */
  seed: string | number;
};

export type BattleLore = {
  cls: BattleClass;
  headline: string;
  text: string;
};

type Pool = { any: string[]; attacker?: string[]; defender?: string[] };

const POOLS: Record<BattleKind, Record<BattleClass, Pool>> = {
  space: {
    crushing: {
      any: [
        "{W} destroyed {lostL} of {L}'s fleet above {where} in the first pass. Every ship of {W} came through the fight undamaged.",
        "Sensors above {where} were still reporting hits when the firing stopped. {L} lost {typesL}, and {W} lost none.",
        "{L} expected a fight at {where} and instead lost {lostL} in minutes. No ship of {W} was damaged.",
        "Above {where}, the void filled with the wreckage of {L}. {W} flew straight through it untouched.",
        "{W} destroyed {typesL} of {L} at {where} and kept the orbit. Every ship of {W} survived.",
        "After the fight at {where}, {W} had no damaged ships to report. {L} had lost {typesL}, and its surviving crews counted empty berths.",
        "{W}'s gunners destroyed {lostL} of {L}'s ships above {where} in {rounds}. Their own ships took no damage.",
        "Escape pods lit up the sky above {where} as {W} destroyed {typesL} from {L}'s fleet without losing a single hull.",
        "Quartermasters for {W} had nothing to repair after {where}. {L}, meanwhile, wrote off {lostL}.",
        "{W}'s salvos hit above {where} until {L} had lost {typesL}, while the winning fleet kept every ship.",
      ],
      attacker: [
        "{A} opened fire above {where} before the defender's shields were up, and {D} lost {lostL} in the first exchange.",
        "{A} assaulted {where}, destroyed {typesL} of {D}, and kept every attacking ship intact.",
        "{A} crossed {where} in one pass and destroyed {typesL} from {D}'s fleet without taking a hit.",
      ],
      defender: [
        "{D} shot down {lostL} from {A}'s invading fleet above {where} and lost no ships defending the orbit.",
        "{A} attacked {where} and ran into {D}'s prepared guns. The attack failed before it got started.",
        "{D}'s defense grid fired from {where} until {A} had lost {typesL}. The grid took no damage.",
      ],
    },
    decisive: {
      any: [
        "{W} broke {L} above {where} in {rounds}, losing {lostW} while destroying {lostL}.",
        "{where} fell silent after {rounds} of fire. {L} had lost {typesL}; {W} counted {lostW} lost and held the field.",
        "A clean victory for {W} at {where}: {lostL} destroyed against {lostW} lost.",
        "The line of {L} buckled above {where} and never recovered. {W} kept the orbit.",
        "{W} out-fought {L} at {where} in {rounds} and knocked {typesL} out of the fight.",
        "{W} took {where} from {L} after a short fight, lost {lostW} in the exchange, and destroyed {typesL}.",
        "Disciplined broadsides carried {W} through {where}. {L} lost {typesL} before the lane fell quiet.",
        "{W} outmaneuvered {L} above {where}, broke through the screen, and inflicted {lostL} in {rounds}.",
        "The jump-lanes around {where} are {W}'s now. {L} lost {lostL} trying to force a way through.",
        "By the end of {rounds}, the formation of {L} at {where} had broken apart, and {W}'s guns had destroyed {typesL}.",
      ],
      attacker: [
        "{A} forced the approach to {where} and shattered the defense of {D}: {lostL} destroyed, {lostW} lost.",
        "{A} seized the high orbit of {where} in {rounds}. {D} withdrew after losing {typesL}.",
      ],
      defender: [
        "{D} held {where}. {A} lost {typesL} in the attempt and withdrew from the orbit.",
        "{D} turned back {A}'s advance at {where} in {rounds}, costing the attackers {lostL}.",
      ],
    },
    hard_fought: {
      any: [
        "The fight above {where} lasted {rounds} and ended when {L}'s line broke under {W}'s fire. Losses were {lostW} for {W} and {lostL} for {L}.",
        "Both fleets were damaged at {where}. {W} came away holding the field, having lost {lostW} while the loser lost {lostL}.",
        "For {rounds}, {W} and {L} traded hits above {where}. The fight ended when {L}'s last shield failed.",
        "{where} was a long, close fight. {W} held the field at the end, with {lostW} lost and {typesL} of {L} destroyed.",
        "{W} outlasted {L} at {where}. Both fleets fired through damaged shields and split hulls until one broke.",
        "Neither fleet withdrew at {where}. {W} won by staying and firing until the other side broke off.",
        "Debris from both fleets still circles {where}. {W} claimed the orbit after {rounds}, though {lostW} never made it home.",
        "Both fleets left {where} badly damaged. {W} took the lane after destroying {typesL} of {L}, at a cost of {lostW}.",
        "Salvage crews will be busy at {where} for months: {W} lost {lostW} there, and {L} lost {typesL}.",
        "After {rounds} at close range above {where}, {W}'s surviving ships held the system despite heavy damage.",
      ],
      attacker: [
        "{A} advanced above {where} under heavy fire and lost {lostW} before breaking {D}'s line and destroying {typesL}.",
      ],
      defender: [
        "{D} held {where} across {rounds} and destroyed {typesL} of {A}. The defense cost the holders {lostW}.",
      ],
    },
    pyrrhic: {
      any: [
        "{W} holds {where} after a fight that cost it {lostW}. {L} lost {lostL} before it left the field.",
        "{W} held {where}, but the exchange cost it {lostW}. {L} lost {lostL}, no more than the winner.",
        "{W} took {where} and lost {lostW} doing it. The surviving crews had little to celebrate on the voyage home.",
        "{W} won at {where} despite losing {lostW} in the exchange. {L} lost {lostL} before giving up the field.",
        "{W} took {where} and lost {lostW} taking it. {L} gave up the ground after inflicting the heavier losses.",
        "{W} lost {lostW} clearing {typesL} of {L} from {where}, and the surviving fleet was short of ships afterward.",
        "{L} gave up {where} after inflicting {lostW} on {W}. The winner held the orbit with a thinner fleet.",
        "Admirals back home toasted the capture of {where}, omitting that {W} traded {lostW} for {L}'s {lostL}.",
        "The bridges of {W} were quiet when {where} fell silent. Destroying {lostL} had cost {lostW}.",
        "{W} holds {where} now, but its shipyards will need cycles to replace {lostW} lost in the fight.",
      ],
    },
    skirmish: {
      any: [
        "A brief exchange of fire above {where}. {W} drove off {L} in {rounds}, losing {lostW} while {L} lost {lostL}.",
        "Ships met briefly at {where}. {W} drove {L} away, and losses were light on both sides.",
        "Weapons fire flared briefly above {where}, and {W} kept the field after the short exchange.",
        "Scouts and screens clashed above {where}. {W} came out ahead, and everyone went back to the ledgers.",
        "{W} pushed {L} out of the lane above {where} after inflicting {lostL} in a brief exchange.",
        "Border pickets collided above {where} for {rounds} before {W} cleared the perimeter.",
        "A few salvos settled the fight at {where}. {W} held station, and {L} withdrew after losing {lostL}.",
        "The encounter at {where} was short. {W} drove off the other ships and secured the jump-lane.",
        "{L} sent ships to test {W} at {where} and withdrew them after {rounds} without gaining ground.",
        "Neither fleet committed its full weight at {where}, yet {W} came away holding the beacons.",
      ],
    },
    annihilation: {
      any: [
        "Above {where}, {A} lost {lostW} and {D} lost {lostL}. Neither fleet had a ship left flying.",
        "After {rounds} of fire at {where}, the fleets of {A} and {D} were both gone. No ship answered calls.",
        "The ships of {A} and {D} drift as wreckage above {where}. No survivors were recovered from either fleet.",
        "{A} and {D} kept firing at {where} until both fleets were destroyed. Nothing remained on either side.",
        "Sensors around {where} recorded the loss of {typesL} and then found no ships left to report.",
        "Both fleets at {where} were destroyed. Wreckage remained in orbit.",
        "Within {rounds}, every transponder at {where} had gone silent. The cooling hulls of {A} and {D} drifted on.",
        "At {where}, {A} and {D} destroyed each other completely. Salvage ships from nearby sectors arrived to strip the wreckage.",
        "Neither {A} nor {D} sounded retreat at {where}. Both fleets fought until their ships were destroyed.",
        "At {where}, {A} and {D} fought until both fleets were gone. The wreckage still marks the orbit.",
      ],
    },
    standoff: {
      any: [
        "{A} and {D} maneuvered above {where}, and neither broke formation. No ship was destroyed.",
        "A tense standoff at {where}: shields stayed raised and weapons stayed ready, and neither side fired.",
        "No ship was lost above {where}. The captains of {A} and {D} withdrew on their own orders without firing.",
        "Both sides measured the odds at {where} and withdrew beyond weapons range with every ship intact.",
        "Targeting locks chimed across {where} before {A} and {D} backed out of range.",
        "{A} and {D} watched each other across {where}, then withdrew in opposite directions with all ships intact.",
        "The standoff at {where} ended with a cold salute over open comms as {A} and {D} disengaged.",
        "The stare-down above {where} ended without damage. {A} and {D} withdrew with every ship intact.",
      ],
    },
    withdrawal: {
      any: [
        "At {where}, the fight ended after {rounds} when the fleets drew apart. {A} had lost {lostW} and {D} had lost {lostL}.",
        "{A} and {D} broke off the fight above {where} in {rounds}. Losses stood at {lostW} for {A} and {lostL} for {D}, and ships on both sides survived.",
        "The battle above {where} ended in a withdrawal after {rounds}. {A} lost {lostW} and {D} lost {lostL}, and ships from both fleets left the field.",
        "Neither fleet was destroyed at {where}. After {rounds}, {A} had lost {lostW} and {D} had lost {lostL}, and the ships of both sides withdrew.",
        "Neither side was destroyed above {where}. The fight closed after {rounds} with {lostW} lost for {A} and {lostL} lost for {D}.",
        "At {where}, {A} and {D} separated after {rounds}. The withdrawal left {A} short {lostW} and {D} short {lostL}, and ships remained in flight on both sides.",
      ],
    },
  },
  ground: {
    crushing: {
      any: [
        "Trenches and walls on {where} did not stop {W}. {L} lost {typesL} in the assault.",
        "The battle for {where} went one way from the first volley. {W} lost nothing and {L} lost {lostL}.",
        "Medics for {W} packed away their kits unused on {where}, while {L} lost {typesL} and every position it held.",
      ],
      attacker: [
        "{A} landed on {where} and overran the defenses. {D} lost {lostL}, and the landing force lost none.",
        "{A} came down the drop-ramps on {where} and destroyed {typesL} of {D}'s garrison before it could form a line.",
        "The ground of {where} belonged to {W} within the hour: {lostL} of {L} fell, while every soldier of {W} walked away whole.",
        "{L} dug in on {where} until {W} overran the defenses, destroyed {typesL} of the defenders, and lost no troops.",
        "{W} overran the defenses of {L} on {where} and lost no troops. The defenders lost {lostL}.",
        "Drop-pods landed on {where} and {L}'s line broke under the assault. {W} lost no troops taking the ground. The losing side lost {lostL}.",
        "The spaceports on {where} opened to {W} once {L} had lost {typesL}. The winners lost no troops.",
        "{W} made one concentrated push on {where} and destroyed {typesL} in {rounds}. No garrison held the ground afterward.",
        "{L} prepared defenses on {where} for a long fight. {W} broke through quickly and took the surface without losses.",
      ],
      defender: [
        "{A} attacked into prepared fire on {where}. {D} destroyed {lostL} of the attackers and lost no defenders.",
        "{D}'s bunkers on {where} fired until {A} had lost {typesL}. No defender was lost.",
      ],
    },
    decisive: {
      any: [
        "{W} took the ground of {where} from {L} in {rounds}, losing {lostW} while destroying {lostL}.",
        "Smoke rose over {where}. {L} lost {typesL}; {W} lost {lostW} and held the field.",
        "A decisive victory on {where}: {lostL} of {L} destroyed against {lostW} for {W}.",
        "{L} was driven from the ground of {where} in {rounds}. The banners of {W} now fly there.",
        "The line of {L} broke on {where}. {W} took the ground at a cost of {lostW}.",
        "{W} pushed through {L}'s perimeter on {where}, destroyed {typesL}, and secured the spaceports.",
        "After {rounds} of fighting on {where}, the survivors of {L} gave up their positions and yielded the ground to {W}.",
        "{L}'s command posts on {where} went dark one by one as {W} cleared {lostL} in {rounds}.",
      ],
      attacker: [
        "{A} fought its way across {where} and broke the defenders of {D}: {lostL} destroyed, {lostW} lost.",
        "{A} dropped behind {D}'s positions on {where}, destroyed {typesL}, and took the high ground.",
        "By the time {W}'s columns reached the capital of {where}, {L} had already lost {typesL}.",
        "The governors of {where} swore allegiance to {W} after the fighting destroyed {typesL} of {L}.",
      ],
      defender: [
        "{D} held {where} against {A}'s assault. The attackers lost {typesL} and withdrew from the ground.",
        "{D} pinned {A} in the drop zones of {where} and broke the assault in {rounds}. The attackers lost {lostL}.",
      ],
    },
    hard_fought: {
      any: [
        "After {rounds} of fighting on {where}, {W} held the ground. The cost was {lostW} for the winner and {lostL} for {L}.",
        "{W} prevailed over {L} on {where} after hard fighting cost the winner {lostW}. Every meter had to be taken under fire.",
        "{W} outlasted {L} on {where} in a close fight measured in ruined positions. The winner lost {lostW}.",
        "The fighting at {where} went on for {rounds}. When it ended, {W} stood on ground littered with {typesL} of {L}.",
        "The survivors on {where} said little about the fight afterward. {W} held the ground at the end.",
        "The trenches on {where} changed hands twice before {W} outlasted {L}. The winner paid {lostW} for {lostL}.",
        "{W} kept {where} after {rounds} under smoke-filled skies, destroying {typesL} of {L} and losing {lostW}.",
        "Veterans of {where} still flinch at the sound of drop-pods. {W} took the ground at the cost of {lostW}.",
        "By the end of {rounds} on {where}, both armies were exhausted and short of troops. {W} finally held the ridge.",
      ],
      attacker: [
        "{A} fought through {D}'s bunkers on {where} bunker by bunker. Silencing {typesL} cost the attackers {lostW}.",
        "Artillery flattened half the landing zones on {where} before {W} finally destroyed {typesL} of {L} in {rounds}.",
      ],
      defender: [
        "{D} held the ruins of {where}, lost {lostW}, and destroyed {typesL} of {A} before the assault failed.",
      ],
    },
    pyrrhic: {
      any: [
        "A bitter win: {L} lost {lostL} on {where}, and {W} lost even more ({lostW}).",
        "Med-evac shuttles flew run after run over {where} while {W} lost {lostW} destroying {typesL} of {L}.",
        "Markers for {W}'s fallen stand on the hills of {where}. Taking the hills cost {W} heavily.",
      ],
      attacker: [
        "{W} holds {where} after losing {lostW} taking it. The garrison left behind is thin for the next attack.",
        "{where} is taken, but {W} lost {lostW} taking it and has few troops left to hold the ground.",
        "Headquarters celebrated the capture of {where} by {W}. The casualty list that followed ran to {lostW}.",
        "{L} defended every ridge on {where} and made {W} pay heavily for each. The planet fell, but {W}'s assault force was shattered.",
        "Command called the landing on {where} a success, though {lostW} of {W}'s troops never lived to hear the broadcast.",
        "{W} began the occupation of {where} after losing {lostW} and driving out the defenders, who lost {lostL}.",
        "{W} raised its banner over {where} after {rounds}. It had lost {lostW} along the approach.",
      ],
    },
    skirmish: {
      any: [
        "A short, ugly fight on {where}. {W} prevailed over {L} with {lostW} lost and {lostL} destroyed.",
        "Troops fought briefly on {where}. {W} secured the ground and moved on.",
        "{L} resisted briefly on {where}, and {W} ended the fight quickly.",
        "Rifle fire echoed across {where} for {rounds} before {L} broke off, leaving {lostL} behind.",
        "A probing raid on {where} ended swiftly with {W} holding the ridge and {L} falling back.",
        "Patrol squads met outside the spaceport on {where}, and {W} came away owning the ground after {rounds}.",
        "{W} brushed aside {L}'s forward pickets on {where} with minimal fuss.",
        "Civilians on {where} were in the shelters before {W} finished the brief firefight.",
        "{W} cleared {L} from the approach to {where} in {rounds} after a brief fight.",
      ],
      attacker: [
        "{W} sent a small patrol onto {where} and took the ground after brief fire.",
      ],
    },
    annihilation: {
      any: [
        "No soldiers survived on {where}. {A} lost {lostW} and {D} lost {lostL}, and neither army remained.",
        "After {rounds} of close fighting, the ground of {where} was left to the dead of both {A} and {D}.",
        "Both armies were destroyed on {where}. {A} and {D} left craters and wreckage behind.",
        "Mutual annihilation on {where}: {typesL} destroyed, with no one left to claim the victory.",
        "The trenches of {where} are empty now. {A} and {D} wiped each other off the surface.",
        "When orbital scouts swept {where} at dawn, no transponder from {A} or {D} answered.",
        "The banners of {A} and {D} lie in the mud on {where}. No one survived to recover them.",
        "Both commanders on {where} ordered their troops to hold. Both armies were destroyed in {rounds}.",
        "Radio calls from {where} stopped during the fighting. Neither {A} nor {D} had a squad left alive.",
        "{A} and {D} committed every unit they landed on {where}. The planet remained unclaimed under ash and wreckage.",
      ],
    },
    standoff: {
      any: [
        "Troops of {A} and {D} faced each other across the ground of {where}. Nobody fired the first decisive shot.",
        "The armies on {where} held their positions without losses. Neither side gave ground.",
        "Both armies dug in on {where} and held their positions without a single casualty.",
        "Neither {A} nor {D} crossed the open ground on {where}. Both garrisons stayed intact.",
        "Scouts traded a few distant shots on {where}, yet both commanders chose to hold their trenches.",
        "Rain fell across {where} while {A} and {D} held their positions and did not attack the ridge.",
        "Snipers watched the ruins of {where} while {A} and {D} kept their troops behind their own lines.",
        "The skirmish lines on {where} held steady until nightfall without a single soldier falling.",
      ],
    },
    withdrawal: {
      any: [
        "The fight on {where} ended without a victor after {rounds}. {A} lost {lostW} and {D} lost {lostL}.",
      ],
    },
  },
};

const HEADLINES: Record<BattleClass, string[]> = {
  crushing: [
    "A Crushing Victory",
    "Total Domination",
    "Without a Scratch",
    "Broken on Contact",
    "A One-Sided Slaughter",
    "Clean Sweep",
  ],
  decisive: [
    "A Decisive Victory",
    "The Field Is Taken",
    "Clean and Quick",
    "The Line Breaks",
    "Superior Firepower",
    "Firmly Secured",
  ],
  hard_fought: [
    "A Hard-Fought Victory",
    "Won by Inches",
    "Blood on Both Sides",
    "Through Fire and Wreckage",
    "Battered and Standing",
    "A Brutal Slugfest",
  ],
  pyrrhic: [
    "A Pyrrhic Victory",
    "A Bitter Win",
    "Won at Terrible Cost",
    "A Hollow Triumph",
    "Bought in Blood",
    "Too Steep a Price",
  ],
  skirmish: [
    "A Brief Skirmish",
    "A Short Clash",
    "A Quick Exchange",
    "Testing the Line",
    "Border Clash",
    "Sharp Contact",
  ],
  annihilation: [
    "Mutual Annihilation",
    "Nobody Left",
    "No Victor",
    "Nothing Survived",
    "Double Wreckage",
    "Silence After the Fire",
  ],
  standoff: [
    "A Tense Standoff",
    "Nobody Fired",
    "The Line Held",
    "An Uneasy Truce",
    "Nobody Blinked",
    "Deadlock",
  ],
  withdrawal: ["A Withdrawal", "No Victor", "Broken Off"],
};

/** Deterministyczny skrót tekstu → liczba (wybór wariantu bez losowania). */
function hash(value: string | number): number {
  const text = String(value);
  let h = 2166136261;
  for (let i = 0; i < text.length; i++) {
    h ^= text.charCodeAt(i);
    h = Math.imul(h, 16777619);
  }
  return h >>> 0;
}

const pick = <T>(items: T[], seed: number): T => items[seed % items.length];

/** „no ships”, „1 ship”, „4 ships” — rzeczownik wg rodzaju walki. */
function count(n: number, kind: BattleKind): string {
  const noun = kind === "space" ? "ship" : "unit";
  if (n === 0) return `no ${noun}s`;
  return `${n} ${noun}${n === 1 ? "" : "s"}`;
}

const NUMBER_WORDS = ["no", "one", "two", "three", "four", "five", "six", "seven", "eight"];

/** „two dreadnoughts and a carrier” z mapy strat; pusty string, gdy brak danych o typach. */
function describeTypes(
  types: Record<string, number> | undefined,
  typeName: ((base: string) => string) | undefined,
): string {
  if (!types || !typeName) return "";
  const parts = Object.entries(types)
    .filter(([, n]) => n > 0)
    .sort((a, b) => b[1] - a[1])
    .slice(0, 3)
    .map(([base, n]) => {
      const name = typeName(base).toLowerCase();
      if (n === 1) {
        const article = /^[aeiou]/.test(name) ? "an" : "a";
        return `${article} ${name}`;
      }
      const plural = name === "infantry" ? name : `${name}s`;
      return `${NUMBER_WORDS[n] ?? n} ${plural}`;
    });
  if (parts.length === 0) return "";
  if (parts.length === 1) return parts[0];
  return `${parts.slice(0, -1).join(", ")} and ${parts[parts.length - 1]}`;
}

/** Rodzaj rozstrzygnięcia z samych strat i długości walki (progi stałe, patrz testy). */
export function classifyBattle(input: Pick<
  BattleLoreInput,
  "winner" | "rounds" | "attackerLost" | "defenderLost" | "retreated"
>): BattleClass {
  const { winner, rounds, attackerLost, defenderLost, retreated } = input;
  const total = attackerLost + defenderLost;
  // T-0561: a draw ended by a withdrawal (Skilled Retreat) is not an annihilation.
  if (winner === null && retreated) return "withdrawal";
  if (winner === null) return total === 0 ? "standoff" : "annihilation";
  const winnerLost = winner === "attacker" ? attackerLost : defenderLost;
  const loserLost = winner === "attacker" ? defenderLost : attackerLost;
  if (winnerLost === 0 && loserLost >= 4) return "crushing";
  if (total <= 2) return "skirmish";
  if (winnerLost >= 3 && winnerLost >= loserLost) return "pyrrhic";
  if (winnerLost === 0) return "decisive";
  if (rounds >= 3 || winnerLost * 2 >= loserLost) return "hard_fought";
  return "decisive";
}

/** Ziarno wyboru wariantu z danych bitwy — to samo w ekranie wyniku i w historii systemu. */
export function battleSeed(
  position: string | null,
  planet: string | null,
  rounds: number,
  attackerLost: number,
  defenderLost: number,
): string {
  return `${position ?? ""}:${planet ?? ""}:${rounds}:${attackerLost}:${defenderLost}`;
}

/** Opis bitwy: rodzaj, nagłówek i tekst — deterministyczny dla danego ziarna. */
export function describeBattle(input: BattleLoreInput): BattleLore {
  const cls = classifyBattle(input);
  const seed = hash(`${input.seed}|${input.where}|${input.attacker}|${input.defender}`);
  const pool = POOLS[input.kind][cls];
  const rolePool =
    input.winner === "attacker" ? pool.attacker : input.winner === "defender" ? pool.defender : undefined;
  const variants = [...pool.any, ...(rolePool ?? [])];
  const winnerName = input.winner === "attacker" ? input.attacker : input.defender;
  const loserName = input.winner === "attacker" ? input.defender : input.attacker;
  const winnerLost = input.winner === "defender" ? input.defenderLost : input.attackerLost;
  const loserLost = input.winner === "defender" ? input.attackerLost : input.defenderLost;
  const loserTypes = input.winner === "defender" ? input.attackerTypes : input.defenderTypes;
  // Remis: {lostW} = straty atakującego, {lostL} = straty obrońcy; {typesL} = obie strony razem.
  const lostL = count(input.winner === null ? input.defenderLost : loserLost, input.kind);
  const typesL =
    describeTypes(
      input.winner === null ? mergeTypes(input.attackerTypes, input.defenderTypes) : loserTypes,
      input.typeName,
    ) || lostL;
  const values: Record<string, string> = {
    W: winnerName,
    L: loserName,
    A: input.attacker,
    D: input.defender,
    where: input.where,
    lostL,
    lostW: count(input.winner === null ? input.attackerLost : winnerLost, input.kind),
    typesL,
    rounds: input.rounds === 1 ? "a single round" : `${input.rounds} rounds`,
  };
  const text = pick(variants, seed).replace(/\{(\w+)\}/g, (_, key: string) => values[key] ?? "");
  return { cls, headline: pick(HEADLINES[cls], seed >>> 3), text };
}

function mergeTypes(
  a: Record<string, number> | undefined,
  b: Record<string, number> | undefined,
): Record<string, number> {
  const merged: Record<string, number> = { ...(a ?? {}) };
  for (const [base, n] of Object.entries(b ?? {})) merged[base] = (merged[base] ?? 0) + n;
  return merged;
}