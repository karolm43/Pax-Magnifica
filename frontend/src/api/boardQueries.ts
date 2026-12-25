import { useCallback } from "react";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { fetchJson } from "@/api/fetchJson";
import { usePushStatus } from "@/api/pushStatus";
import { feedBeforeReveal, useRevealScreen } from "@/state/revealScreen";
import type { ExtraDie } from "@/shared/ui/ExtraDicePicker";
import type { MoveRouteData } from "@/domains/movement/routeTypes";
import type { TransactionStateView } from "@/api/useBoardEditor";
import type { ProposalData } from "@/entities/data/types";
import type {
  ActivityAction,
  ActivityFactType,
  ActivityKind,
} from "@/entities/data/activity.gen";

export type { ActivityAction, ActivityFactType, ActivityKind } from "@/entities/data/activity.gen";

/*
 * Zapytania planszy TYLKO do odczytu (react-query): walka, capacity, pula floty, transakcje,
 * Space Cannon, zasięg i trasa ruchu, produkcja, karty strategii, feed Activity, czat, historia.
 * Wydzielone z ``useBoardEditor.ts`` (który eksportuje je dalej); akcje zmieniające stan są tam.
 */

export type ProducibleUnitHelp = {
  baseType: string;
  asyncId: string;
  unitId: string;
  name: string;
  cost: number;
  unitsPerCost: number;
  /** "space" → statek (przestrzeń), "planet" → siła naziemna / struktura. */
  placement: "space" | "planet";
};

export type ProductionHelp = {
  playerId: string;
  availableResources: number;
  /** Łączna wartość PRODUCTION jednostek gracza w aktywnym systemie (limit sztuk). */
  productionLimit: number;
  units: ProducibleUnitHelp[];
};

// --- Walka: okno pola bitwy (RULES.md 39) ---

export type BattleUnit = {
  baseType: string;
  asyncId: string;
  name: string;
  count: number;
  damaged: number;
  /** Galvanized units of the group and how many of them are damaged (RULES.md 62.27). */
  galvanized?: number;
  galvanizedDamaged?: number;
  /** Próg trafienia PO modyfikatorze (np. mgławica obrońcy). */
  hitsOn: number;
  baseHitsOn: number;
  modifier: number;
  dicePerUnit: number;
  totalDice: number;
  expectedHits: number;
  sustain: boolean;
  sustainable: number;
  afbHitsOn: number | null;
  afbDice: number;
  /** Not a combatant: only cancels hits against its owner's ships with Sustain Damage
   * (Quantum Manipulator in the space area, RULES.md 62.21) - no dice, never destroyed here. */
  shield?: boolean;
  /** ONE ship of the group fights with other values (The Cavalry, RULES.md 62.21). */
  championName?: string | null;
  championHitsOn?: number | null;
  championDice?: number;
};

export type BattleSide = {
  faction: string;
  playerId: string;
  role: "attacker" | "defender";
  units: BattleUnit[];
  unitCount: number;
  totalDice: number;
  expectedHits: number;
  /** Trafienia, które strona może jeszcze przyjąć (jednostki + Sustain Damage × anulowane). */
  hp: number;
  /** Ile trafień anuluje jedno użycie Sustain Damage (1; Non-Euclidean Shielding: 2). */
  sustainCancels?: number;
};

export type BattleRoll = {
  baseType: string;
  asyncId: string;
  name: string;
  hitsOn: number;
  modifier: number;
  dice: number[];
  hits: number;
};

export type BattleLogEntry = {
  round: number;
  /** `REWOUND`: a round's combat rolls undone by The Thundarian (RULES.md 62.21). */
  phase: "AFB" | "AMBUSH" | "BOMBARDMENT" | "COMBAT" | "RETREAT" | "REWOUND";
  /** Zdolność wpisu spoza rund (np. „Harrow” przy BOMBARDMENT w walce naziemnej). */
  label?: string;
  /**
   * Proxima Targeting VI (T-0156): which side the roll aimed at ("own"/"enemy"; empty for any
   * other BOMBARDMENT entry). An old save may still hold the target player id, so only the two
   * engine values count as a fact. `cancelled` = hits the target's galvanized units cancelled
   * after modifiers (null on an old save).
   */
  target?: string;
  cancelled?: number | null;
  rolls: Record<string, BattleRoll[]>;
  /** Strony, które rzuciły wcześniej osobno (ich salwa już się odegrała). */
  early?: string[];
  hits: Record<string, number>;
  losses: Record<string, Record<string, number>>;
  sustained: Record<string, Record<string, number>>;
  /** Wykonany odwrót (tylko wpis RETREAT): strona, system, przeniesione jednostki. */
  retreat: {
    player: string;
    destination: string;
    units: Record<string, number>;
    tokenPlaced: boolean;
  } | null;
};

/** Wymuszony cel trafień (``BattleView.hitTargets``) — logika w ``battleAssign``. */
export type HitTarget = {
  types: string[];
  count: number;
  label: string;
  damaged: boolean | null;
  chooser: string;
  /** Typed hits at several different units: ``<type>[:damaged|:undamaged]`` -> hit count. */
  perType?: Record<string, number> | null;
};

/** Dozwolony system odwrotu (RULES.md 39.5 O4). */
export type RetreatOption = {
  position: string;
  systemId: string;
  /** Odwrót przez Ion Storm w systemie z własnym wormholem tego typu: gracz wybiera wormhole. */
  ionStormChoice?: boolean;
  /** Empty reinforcements and no token of mine in the target: command-sheet pools to pick. */
  tokenPools?: string[];
};

/** Cargo the retreating side may load (RULES.md 39.5 O5). */
export type RetreatLoad = {
  faction: string;
  capacity: number;
  cargo: {
    baseType: string;
    fromZone: string;
    zoneName: string;
    count: number;
    cost: number;
    /** Galvanized units of the group (RULES.md 62.27). */
    galvanized?: number;
  }[];
  /**
   * Fighter II: how many fighters may instead be declared as transported (`cargo` with
   * fromZone "space"); the rest move on their own (`R_gravity_rift` notes/8.1). 0 = no choice.
   */
  fighterChoices?: number;
};

export type BattleView = {
  active: boolean;
  kind: "space" | "ground" | null;
  position: string | null;
  planet: string | null;
  round: number;
  /** `TRIGGERS`: the engine waits for players' combat abilities. */
  step: "TRIGGERS" | "AFB" | "ANNOUNCE" | "ROLL" | "ASSIGN" | "RETREAT" | "DONE" | null;
  nebula: boolean;
  attacker: BattleSide | null;
  defender: BattleSide | null;
  pendingHits: Record<string, number>;
  /** Ile trafień gracz musi pokryć (min(trafienia, jednostki + Sustain)). */
  required: Record<string, number>;
  /** Gracz, który teraz pokrywa trafienia (okno COMBAT_ASSIGN_HITS). */
  assigning: string | null;
  /** Walka czeka na reakcje po Sustain Damage ostatniej strony (Direct Hit, Reflective). */
  sustainHold?: boolean;
  /**
   * Wymuszony cel trafień strony (Devotion: statek wskazany przez Yin; Impulse Core:
   * nie-myśliwce). Brak wpisu = strona przypisuje dowolnie.
   */
  hitTargets?: Record<string, HitTarget>;
  rolls: Record<string, BattleRoll[]>;
  /** Rzut strony, która rzuciła pierwsza w tej rundzie (druga jeszcze czeka na własny rzut). */
  sideRolls?: Record<string, BattleRoll[]>;
  afb: Record<string, BattleRoll[]>;
  /** Dodatkowe kości AFB do przypisania przed rzutem (klucz = strona walki, RULES.md 62.11). */
  afbExtra?: Record<string, (ExtraDie & { pick: string })[]>;
  log: BattleLogEntry[];
  /** Jednorazowe efekty poza rundami (Assault Cannon) — do animacji. */
  effects?: BattleEffect[];
  /**
   * TYLKO klient: kości/strzały ostatniej salwy jeszcze lecą — wynik (kto trafił, ile trafień
   * pokryć) czeka na koniec animacji (``useDiceHold`` w ``BattleOverlay``).
   */
  resolving?: boolean;
  winner: string | null;
  outcome: "winner" | "draw" | null;
  /** Kto teraz ogłasza odwrót (okno COMBAT_RETREAT; obrońca, potem atakujący). */
  announcing: string | null;
  /** Strony, które ogłosiły odwrót w tej rundzie (wykonanie w kroku RETREAT). */
  retreating: string[];
  /** Wykonane odwroty: strona → system docelowy. */
  retreated: Record<string, string>;
  /** Dozwolone cele odwrotu per strona (pusta lista = nie może się wycofać). */
  retreatOptions: Record<string, RetreatOption[]>;
  /** Set during the Retreat step: what the retreating side can carry. */
  retreatLoad?: RetreatLoad | null;
  /** Relikty zmieniające kości po rzucie, przed przypisaniem strat (RULES.md 59). */
  relicTools?: { faction: string; tool: "reroll" | "adjust" }[];
  /**
   * Zdolności frakcji zmieniające kości rundy, dostępne TERAZ (np. Munitions Reserves po
   * opłaceniu 2 TG): wybór kości ``min..max`` i użycie przez ``/faction-component/play``.
   */
  abilityTools?: BattleAbilityTool[];
};

/** Efekt komponentu w walce (np. Assault Cannon: kto strzela, czyj statek, jaki typ). */
export type BattleEffect = {
  kind: string;
  player: string;
  victim: string;
  unit: string;
};

export type BattleAbilityTool = {
  faction: string;
  /** Silnikowe id gracza (``player_id`` dla ``/faction-component/play``). */
  playerId: string;
  kind: "leader" | "ability" | "breakthrough" | "technology";
  componentId: string;
  name: string;
  text: string;
  min: number;
  max: number;
};

/** Plan pokrycia trafień: Sustain Damage + niszczone nieuszkodzone/uszkodzone (baseType → liczba). */
export type BattleAssignPlan = {
  sustain: Record<string, number>;
  destroy: Record<string, number>;
  destroyDamaged: Record<string, number>;
  /** How many of the units in each part are galvanized (only types that have such units). */
  galvanized?: {
    sustain: Record<string, number>;
    destroy: Record<string, number>;
    destroyDamaged: Record<string, number>;
  };
};

/** One part of the plan as request items. */
export function planItems(
  plan: BattleAssignPlan,
  part: "sustain" | "destroy" | "destroyDamaged",
): { baseType: string; count: number; galvanized?: number }[] {
  return Object.entries(plan[part])
    .filter(([, count]) => count > 0)
    .map(([baseType, count]) => {
      const galvanized = plan.galvanized?.[part][baseType];
      return galvanized === undefined ? { baseType, count } : { baseType, count, galvanized };
    });
}

/** Stan okna pola bitwy (strony, jednostki, rzuty, straty, historia). */
export function useBattle(enabled: boolean) {
  return useQuery<BattleView>({
    queryKey: ["battle"],
    enabled,
    queryFn: async () =>
      fetchJson<BattleView>("/bot/tactical/battle", "battle"),
    staleTime: 0,
  });
}

// --- Limit pojemności (RULES.md 39.6) ---

export type CapacityCargo = {
  baseType: string;
  asyncId: string;
  name: string;
  count: number;
  /** Galvanized units of the type (RULES.md 62.27). */
  galvanized?: number;
  /** Ile pojemności zajmuje jedna sztuka (capacityUsed). */
  cost: number;
};

export type CapacityView = {
  active: boolean;
  position: string | null;
  /** Klucz encji (kolor) bieżącego respondenta okna CAPACITY. */
  player: string | null;
  playerId: string | null;
  /** Pojemność statków (ogólna). */
  general: number;
  /** Przydział doków na planetach — tylko dla myśliwców. */
  fighterOnly: number;
  /** Fighter II: myśliwce ponad capacity liczą się do fleet pool, nie są nadwyżką capacity. */
  fightersToFleet?: boolean;
  used: number;
  excess: number;
  cargo: CapacityCargo[];
  /** Podpowiedź „Auto" (najtańsze jednostki najpierw). */
  suggestion: Record<string, number>;
  remaining: number;
};

/** Stan okna limitu pojemności (kto usuwa nadwyżkę i z czego wybiera). */
export function useCapacity(enabled: boolean) {
  return useQuery<CapacityView>({
    queryKey: ["capacity"],
    enabled,
    queryFn: async () =>
      fetchJson<CapacityView>("/bot/tactical/capacity", "capacity"),
    staleTime: 0,
  });
}

// --- Fleet pool (RULES.md 42) ---

export type FleetShip = {
  baseType: string;
  asyncId: string;
  name: string;
  count: number;
  /** Galvanized units of the type (RULES.md 62.27). */
  galvanized?: number;
};

export type FleetPoolView = {
  /** true = trwa okno FLEET_POOL (usunięcie wymuszone); false = tylko ostrzeżenie. */
  active: boolean;
  known: boolean;
  position: string | null;
  player: string | null;
  playerId: string | null;
  /** Żetony w puli floty = maks. liczba statków nie-myśliwskich w systemie. */
  pool: number;
  /** Limit puli nie obowiązuje (np. Darktalon Treilla do końca rundy). */
  unlimited?: boolean;
  total: number;
  excess: number;
  ships: FleetShip[];
  /** Podpowiedź „Auto" (najtańsze statki najpierw). */
  suggestion: Record<string, number>;
  remaining: number;
  /** Pojemność w przestrzeni systemu (RULES.md 39.6) - prognoza dla produkcji. */
  capacity: {
    /** Pojemność statków. */
    general: number;
    /** Miejsca doków TYLKO dla myśliwców (np. „do 3 myśliwców nie liczy się"). */
    fighterOnly: number;
    fighters: number;
    fighterCost: number;
    /** Zajęta pojemność przez resztę ładunku (piechota, mechy w przestrzeni). */
    otherLoad: number;
    /** Fighter II: myśliwce ponad capacity liczą się do fleet pool. */
    fightersToFleet?: boolean;
    /** Myśliwce ponad capacity już teraz liczone do fleet pool (Fighter II). */
    fleetFighters?: number;
    excess: number;
  };
};

/**
 * Stan fleet pool: respondent okna FLEET_POOL albo aktywny gracz w aktywnym systemie
 * (ostrzeżenie w produkcji / ruchu, zanim nadwyżka zostanie wymuszona).
 */
export function useFleetPool(enabled: boolean) {
  return useQuery<FleetPoolView>({
    queryKey: ["fleetPool"],
    enabled,
    queryFn: async () =>
      fetchJson<FleetPoolView>("/bot/tactical/fleet-pool", "fleetPool"),
    staleTime: 0,
  });
}

// --- Space Cannon Offense (RULES.md 38) ---

export type SpaceCannonShooter = {
  baseType: string;
  asyncId: string;
  name: string;
  count: number;
  hitsOn: number;
  dicePerUnit: number;
  totalDice: number;
  expectedHits: number;
  position: string;
  zone: string;
  /** Wariant ma Deep Space Cannon (może strzelać z systemu sąsiedniego). */
  deep: boolean;
  /** Strzela z systemu SĄSIEDNIEGO do aktywnego. */
  remote: boolean;
  /** Klucz grupy - wybór jednostki z dodatkową kością (Plasma Scoring). */
  key: string;
  /** Ile kości dodałby Plasma Scoring jednej jednostce tej grupy (0 = brak technologii). */
  plasmaDice: number;
};

export type SpaceCannonSide = {
  faction: string;
  playerId: string;
  shooters: SpaceCannonShooter[];
  /** Źródła dodatkowych kości (Plasma Scoring, commander Argent, Ambuscade) - każde osobno. */
  extraDice?: ExtraDie[];
  totalDice: number;
  expectedHits: number;
  /** Legalne cele (klucze graczy). */
  targets: string[];
  /** Whether the OFFICIAL Graviton Laser System exhaust is legal now (absent for a PAX card). */
  glsExhaustAvailable: boolean;
};

export type SpaceCannonRoll = {
  baseType: string;
  asyncId: string;
  name: string;
  hitsOn: number;
  position: string;
  zone: string;
  dice: number[];
  hits: number;
  /** Modyfikator wyniku każdej kości (Antimass Deflectors celu: -1). */
  modifier: number;
  /** Kości dodane przez Plasma Scoring. */
  extraDice: number;
};

export type SpaceCannonPending = {
  roller: string;
  target: string;
  hits: number;
  /** Ile trafień pokryć: min(trafienia, statki celu + Sustain Damage). */
  required: number;
  rolls: SpaceCannonRoll[];
  /** Ile trafień anuluje jedno użycie Sustain Damage celu (Non-Euclidean Shielding: 2). */
  cancels?: number;
};

export type SpaceCannonShip = {
  baseType: string;
  asyncId: string;
  name: string;
  count: number;
  /** Ile już uszkodzonych. */
  damaged?: number;
  /** Galvanized units of the group and how many of them are damaged (RULES.md 62.27). */
  galvanized?: number;
  galvanizedDamaged?: number;
  /** Czy typ może jeszcze użyć Sustain Damage. */
  sustain?: boolean;
};

export type SpaceCannonLogEntry = {
  roller: string;
  target: string;
  hits: number;
  passed: boolean;
  rolls: SpaceCannonRoll[];
  destroyed: Record<string, number>;
};

export type SpaceCannonPanel = {
  position: string | null;
  isOpen: boolean;
  /** Okno zamknięte, ale było rozstrzygnięcie (dziennik niepusty). */
  resolved: boolean;
  /** T-0558: the assignment is paused at a destruction offer - nobody fires or passes. */
  paused: boolean;
  queue: string[];
  responded: string[];
  current: string | null;
  sides: SpaceCannonSide[];
  pending: SpaceCannonPending | null;
  targetShips: SpaceCannonShip[];
  log: SpaceCannonLogEntry[];
};

/**
 * Stoły transakcji gracza ``player`` (RULES.md 47.1b) i gracze, z którymi może usiąść. ``stamp``
 * (publiczny skrót stołów z web-data) wymusza odświeżenie, gdy ktoś inny coś położy.
 */
export function useTransactionState(stamp: string, player: string | null = null) {
  return useQuery<TransactionStateView>({
    queryKey: ["transactionState", stamp, player],
    staleTime: 0,
    // Klucz zmienia się po każdym ruchu przy stole - bez tego dane na chwilę znikały i cały
    // stół odmontowywał się i wracał (skakanie i miganie przy dokładaniu weksli).
    placeholderData: keepPreviousData,
    queryFn: () =>
      fetchJson<TransactionStateView>(
        `/bot/transactions/state${player ? `?player=${encodeURIComponent(player)}` : ""}`,
        "transactionState",
      ),
  });
}

/** Stan panelu Space Cannon Offense (kolejka, strzelcy, straty do przypisania, dziennik). */
export function useSpaceCannon(enabled: boolean) {
  return useQuery<SpaceCannonPanel>({
    queryKey: ["spaceCannon"],
    enabled,
    queryFn: async () =>
      fetchJson<SpaceCannonPanel>("/bot/tactical/space-cannon", "spaceCannon"),
    staleTime: 0,
  });
}

export type MoveRange = {
  active: string | null;
  /** {pozycja źródłowa -> lista base_type statków, które mogą stamtąd ruszyć}. */
  sources: Record<string, string[]>;
};

/**
 * Podgląd zasięgu ruchu (RULES.md 32): które systemy mają statki gracza mogące
 * legalnie ruszyć do aktywnego systemu. Do podświetlenia zasięgu/ścieżki na mapie.
 * Pusta mapa ``sources`` = brak legalnego ruchu (albo brak aktywnego systemu).
 */
export function useMoveRange(
  faction: string | null,
  enabled: boolean,
  gravityDrive = false,
  tempesta = false,
  imperator = false,
) {
  return useQuery<MoveRange>({
    queryKey: ["moveRange", faction, gravityDrive, tempesta, imperator],
    enabled: enabled && faction !== null,
    queryFn: async () =>
      fetchJson<MoveRange>(
        `/bot/tactical/move-range?faction=${encodeURIComponent(faction ?? "")}&gravity_drive=${gravityDrive}&tempesta=${tempesta}&imperator=${imperator}`,
        "moveRange",
      ),
    staleTime: 0,
  });
}

/**
 * Podgląd trasy ruchu (RULES.md 32.1, 32.3): trasa przez waypointy ``via``, alternatywy,
 * statki ze źródła (czy dolecą) i ładunek leżący po drodze. Zero mutacji stanu gry.
 */
export function useMoveRoute(
  faction: string | null,
  from: string | null,
  via: string[],
  gravityDrive: boolean,
  tempesta: boolean,
  imperator = false,
) {
  return useQuery<MoveRouteData>({
    queryKey: ["moveRoute", faction, from, via, gravityDrive, tempesta, imperator],
    enabled: faction !== null && from !== null,
    queryFn: async () =>
      fetchJson<MoveRouteData>(
        `/bot/tactical/move-route?faction=${encodeURIComponent(faction ?? "")}&from_position=${encodeURIComponent(from ?? "")}&via=${encodeURIComponent(via.join(","))}`,
        "moveRoute",
      ),
    placeholderData: keepPreviousData,
    staleTime: 0,
  });
}

/** Pomoc liczbowa produkcji (dostępne zasoby + koszty jednostek gracza). */
export function useProductionHelp(faction: string | null) {
  return useQuery<ProductionHelp>({
    queryKey: ["production", faction],
    enabled: faction !== null,
    queryFn: async () =>
      fetchJson<ProductionHelp>(
        `/bot/tactical/production?faction=${encodeURIComponent(faction ?? "")}`,
        "production",
      ),
    staleTime: 0,
  });
}

export type StrategyCardState = {
  initiative: number;
  id: string;
  name: string;
  primary_texts: string[];
  secondary_texts: string[];
  colour_hex_code: string | null;
  trade_goods: number;
  picked_by: string | null;
  exhausted: boolean;
};

/** Pula kart strategii aktywnego zestawu + ich stan w bieżącej grze. */
export function useStrategyCards() {
  return useQuery<StrategyCardState[]>({
    queryKey: ["strategyCards"],
    queryFn: async () =>
      fetchJson<StrategyCardState[]>("/bot/strategy/cards", "strategyCards"),
    staleTime: 0,
  });
}

// --- Asystent walki (E3) ---

export type CombatUnitHelp = {
  baseType: string;
  asyncId: string;
  unitId: string;
  name: string;
  count: number;
  combatHitsOn: number;
  combatDieCount: number;
  expectedHits: number;
};

export type CombatSideHelp = {
  faction: string;
  playerId: string;
  units: CombatUnitHelp[];
  totalDice: number;
  expectedHits: number;
};

export type CombatHelp = {
  position: string;
  planet: string | null;
  kind: "space" | "ground";
  sides: CombatSideHelp[];
};

/**
 * Pomoce liczbowe walki w danym miejscu (asystent — zero rzucania). ``planet``
 * ustawione → walka naziemna; brak → kosmiczna. Pusty ``sides`` = brak walki.
 */
export function useCombatHelp(position: string | null, planet: string | null) {
  return useQuery<CombatHelp>({
    queryKey: ["combat", position, planet],
    enabled: position !== null,
    queryFn: async () => {
      const q = planet ? `?planet=${encodeURIComponent(planet)}` : "";
      return fetchJson<CombatHelp>(
        `/bot/tactical/combat/${position}${q}`,
        "combat",
      );
    },
    staleTime: 0,
  });
}

export type ZoneOdds = {
  /** "space" or a planet id. */
  zone: string;
  kind: "space" | "ground";
  attacker: string;
  defender: string;
  attackerWin: number;
  defenderWin: number;
  draw: number;
};

/**
 * Estimated win probability for each two-sided zone of a system (hover tooltip).
 * Simulated on the backend; `enabled` is false for systems nobody contests.
 */
export function useSystemOdds(position: string, enabled: boolean) {
  return useQuery<{ position: string; zones: ZoneOdds[] }>({
    queryKey: ["systemOdds", position],
    enabled,
    queryFn: () =>
      fetchJson<{ position: string; zones: ZoneOdds[] }>(
        `/bot/tactical/odds/${position}`,
        "system odds",
      ),
    staleTime: 0,
  });
}

export type ActivityFact = {
  /** vp, tech, tech_lost, tech_exhausted, repaired, planet_gained/lost, tg + jawne karty: action_card, agenda,
   *  explore_card, relic_fragment, promissory_in_play, objective_revealed,
   *  secret_scored + zasoby/plansza: commodities, cc, hand, units, system_token,
   *  relic, frontier_card, leader, breakthrough_unlocked, strategy_card_gained, strategy_card_returned,
   *  law_enacted, law_repealed, attached, objective_scored, effect, speaker,
   *  custodians_removed, fracture_entered, winner. Pełna lista: `core/activity.py`. */
  type: ActivityFactType;
  /** Null dla zdarzeń talii/stołu bez jednego właściciela. */
  player_id: string | null;
  value: string | null;
  delta: number | null;
  /** Kontekst, np. talia eksploracji. */
  detail: string | null;
  /** Only `relic`: which physical copy of a repeated relic moved (PAX Shard of the Throne,
   *  T-0245). `value` keeps the single state id; the viewer adds " (n)" and that copy's lore. */
  copy_number?: number | null;
  /** Only `move_route`: ordered route (source -> destination), how each hop was crossed
   *  (`lane` / `wormhole` / `portal` / `jump`) and anomalies of route systems. */
  route?: string[] | null;
  hops?: string[] | null;
  anomalies?: Record<string, string[]> | null;
  /** Only `cannon_shot` (`delta` = hits): dice the roll group threw; `value` = target player,
   *  `detail` = shooter zone (`space` / planet id), `route` = [shooter system, active system]. */
  dice?: number | null;
  /** The system a fact is anchored in: `faction_token(_removed)` / `unit_wormhole(_removed)`
   *  placement (Creuss wormholes); `ability_used`: the system a signature moment happens in
   *  (RULES.md 64.5, may be null); an exploration `card_revealed` draw's system (T-0487). */
  position?: string | null;
  /** `ability_used`: the planet inside that system where the effect happens (RULES.md 64.5); the
   *  mark is drawn on it, the flash spreads from it. Also `obsidian_fx` (Seethe burns one planet)
   *  and an exploration `card_revealed` draw (T-0487: the explored planet; frontier: position only). */
  planet?: string | null;
  /** Only `ability_used`: the system the acting units came FROM when the effect happens in another
   *  system (PAX Trrakan remote ANTI-FIGHTER BARRAGE / BOMBARDMENT, T-0235); `position` stays the
   *  system of the effect. */
  source_position?: string | null;
  /** `ability_used`: base types with counts of the units the effect placed, in the order of
   *  placing (RULES.md 64.5, e.g. `{ destroyer: 1 }`); `{}` = nothing was placed. Also the units
   *  a board moment destroyed/moved: `sundered`, `crimson_swap`, `obsidian_fx`, `icon_rally`.
   *  Absent = an old save; the glyph then keeps its default specimen. */
  units?: Record<string, number> | null;
  /** Only `ability_used`: the player the effect took something from (RULES.md 64.5) - the rival
   *  infantry Indoctrination replaces, the command token Edict takes. The mark shows that
   *  player's piece; absent = an old entry that keeps the guess. */
  victim?: string | null;
  /** Only `ability_used`: base types with counts of the units the effect destroyed or captured
   *  (RULES.md 64.5, Exotrireme II / Devour); `victim` is their owner. The glyph draws those real
   *  sprites instead of its silhouette; absent = an old entry. */
  lost?: Record<string, number> | null;
  /** Only `ability_used`: an opaque routing tag of a note that continues its component's own
   *  scene instead of opening a new one (RULES.md 64.5) - `sleeper_taken` = the ships Sleeper Cell
   *  hauls out of the wrecks in a later entry, played as Ipswitch's hero scene (T-0172). Absent =
   *  an ordinary note, never a hero replay. */
  marker?: string | null;
  /** The leader really used when `value` is only the text it borrowed (`yssarilagent` = Ssruu as
   *  another player's agent, RULES.md 62.22). Absent = the component itself. */
  via?: string | null;
};

export type Activity = {
  kind: ActivityKind;
  action: ActivityAction;
  actor_id: string | null;
  target_id: string | null;
  subject: string | null;
  detail: string | null;
  round: number;
  phase: string;
  /** Player id whose turn the entry happened in; null outside the action phase / old saves. */
  turn_player?: string | null;
  /** Tactical step ("ACTIVATION", "MOVEMENT", …); null outside a tactical action / old saves. */
  step?: string | null;
  /** As `ActivityFact.via`, for the component in `subject`. */
  via?: string | null;
  facts: ActivityFact[];
};

export type ActivityEntry = {
  seq: number;
  is_current: boolean;
  /** Sekundy epoki; null dla migawek sprzed wprowadzenia feedu. */
  created_at: number | null;
  activity: Activity;
};

export type ActivityPlayer = {
  faction: string | null;
  color: string | null;
  display_name: string;
  is_bot: boolean;
  /** Pełna nazwa frakcji (uzupełniana na froncie z web-data; pierwszeństwo przed `display_name`). */
  faction_name?: string;
};

export type ActivityFeed = {
  entries: ActivityEntry[];
  players: Record<string, ActivityPlayer>;
  /** Bieżąca migawka; wpisy o większym `seq` są cofnięte (gałąź redo). */
  current_seq: number | null;
};

/**
 * Feed „kto co zrobił" (powiadomienia o akcjach graczy). Klucz zaczyna się od
 * ``history``, więc każda mutacja, która unieważnia historię, odświeża też feed.
 *
 * Push unieważnia go po każdej zmianie. Gdy socket nie jest otwarty (boty, timery,
 * zerwane połączenie) feed odświeża się sam, żeby panel wydarzeń i plakietka
 * nie zamarzały — rzadziej niż web-data, bo historia bywa długa.
 *
 * While this screen still turns the new public objective, the feed waits before it (T-0944).
 */
export function useActivityFeed() {
  const push = usePushStatus();
  const held = useRevealScreen((s) => s.held);
  const select = useCallback((feed: ActivityFeed) => feedBeforeReveal(feed, held), [held]);
  return useQuery<ActivityFeed>({
    queryKey: ["history", "activity"],
    queryFn: () =>
      fetchJson<ActivityFeed>("/bot/history/activity", "activity feed"),
    select,
    staleTime: 0,
    refetchInterval: push === "open" ? false : 10_000,
  });
}

/** Wiadomość czatu z perspektywy oglądającego (RULES.md 47.6): cudzy szept ma ``text = null``. */
export type ChatMessage = {
  seq: number;
  sender: string;
  /** Adresat szeptu; ``null`` = do wszystkich. */
  to: string | null;
  whisper: boolean;
  text: string | null;
  /** Czas wysłania (s UNIX, zegar serwera). */
  at: number;
  /** Komunikat frakcji: gotowa kwestia z pola gracza (publiczna, z dymkiem). */
  voice?: boolean;
  /** "proposal": the message announces the proposal number `params.id` (R47 47.9). */
  kind?: "chat" | "proposal";
  /** The number, and a copy of the terms unless it is a private one of two other players. */
  params?: { id?: number } & Partial<Omit<ProposalData, "id" | "state">>;
};

/** Dziennik czatu oglądającego ``player`` (w sieci serwer i tak bierze gracza z tokenu). */
export function useChat(player: string | null) {
  return useQuery<ChatMessage[]>({
    queryKey: ["chat", player],
    queryFn: async () => {
      const data = await fetchJson<{ messages: ChatMessage[] }>(
        `/bot/chat${player ? `?player=${encodeURIComponent(player)}` : ""}`,
        "chat",
      );
      return data.messages;
    },
    staleTime: 0,
    placeholderData: keepPreviousData,
  });
}

export type HistoryEntry = { seq: number; label: string; is_current: boolean };

/** Lista migawek historii (Event Sourcing) do panelu historii. */
export function useHistory() {
  return useQuery<HistoryEntry[]>({
    queryKey: ["history"],
    queryFn: async () => {
      const data = await fetchJson<{ entries: HistoryEntry[] }>(
        "/bot/history",
        "history",
      );
      return data.entries;
    },
    // Odświeżaj przy każdym wejściu — po edycjach historia się zmienia.
    staleTime: 0,
  });
}
