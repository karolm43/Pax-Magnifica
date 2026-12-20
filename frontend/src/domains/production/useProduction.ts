import { useQuery } from "@tanstack/react-query";
import { fetchJson } from "@/api/fetchJson";
import { useAppStore } from "@/state/appStore";

/*
 * Okno PRODUKCJI (RULES.md 33.3): odczyt liczbowy kroku PRODUCTION
 * (`GET /tactical/production/view`). Samo zamawianie idzie przez `useBoardEditor().produce`
 * (silnik waliduje i płaci; 422 z powodem trafia do panelu komunikatów).
 */

export type ProductionUnit = {
  baseType: string;
  asyncId: string;
  name: string;
  /** Cena JEDNEJ produkcji (dla fighter/infantry: para = `unitsPerCost` sztuk). */
  cost: number;
  unitsPerCost: number;
  placement: "space" | "planet";
  /** CAPACITY wariantu jednostki (Bellum Gloriosum). */
  capacity?: number;
  /** Ile sztuk zostało w rezerwie; null = bez limitu (żetony fighter/infantry). */
  reinforcements: number | null;
  /** Ile sztuk tego typu stoi teraz na planszy (przestrzeń + planety, wszystkie systemy). */
  onBoard: number;
  /**
   * Gdy rezerwy zabraknie (R_component_limitations): jednostki, które gracz może zdjąć
   * z systemów bez swojego żetonu i od razu wyprodukować (`value` = "<pozycja>|<strefa>").
   */
  boardSources?: { value: string; label: string }[];
};

/** Przechwycona jednostka na arkuszu frakcji (RULES.md 61.5) - Amalgamation. */
export type CapturedUnit = {
  baseType: string;
  owner: string;
  count: number;
  faction: string | null;
  color: string | null;
};

export type ProductionPlanet = {
  planet: string;
  name: string;
  position: string;
  resources: number;
  influence: number;
  /** Ile planeta wnosi do płatności (zasoby; przy Freelancers wpływ liczy się jak zasoby). */
  payValue: number;
  planetType: string | null;
  exhausted: boolean;
  inActiveSystem: boolean;
};

/** A system a produced unit may be placed in (PAX Integrated Economy), next to the producing one. */
export type ProductionDestination = {
  position: string;
  /** Planets the player controls in that system - where a produced ground force may land. */
  planets: string[];
};

/**
 * PAX Integrated Economy (R67 §67.8): how many of the units produced in the home system may be
 * placed in adjacent systems, and where. Backend: `production.integrated_economy_allowance` /
 * `adjacent_placed` / `integrated_economy_destinations`; `allowance` is 0 outside the home system
 * and in an official game.
 */
export type ProductionIntegratedEconomy = {
  allowance: number;
  /**
   * Units earlier produce calls of this PRODUCTION use already placed next door (the allowance is
   * per use, not per call). The window starts each order with `allowance - placed` free slots.
   */
  placed: number;
  destinations: ProductionDestination[];
};

export type ProductionProducer = {
  /** "space" albo id planety, na której stoi producent (dok). */
  zone: string;
  baseType: string;
  asyncId: string;
  /** Czym jest producent: "unit" (sprite), "planet", "technology" (np. Magmus Reactor),
   *  "breakthrough" (karta przełomu) albo "other". */
  kind?: string;
  /** Id komponentu dającego zdolność (technologia Magmus Reactor itp.). */
  sourceId?: string | null;
  name: string;
  count: number;
  /** Łączna wartość PRODUCTION tej grupy. */
  value: number;
  /** Wartość PRODUCTION jednej sztuki (value = perUnit × count). */
  perUnit: number;
  /** Typy, których ta zdolność PRODUCTION NIE może produkować (np. dok Arborec → infantry). */
  forbids: string[];
};

/** Jednorazowa produkcja z karty (np. Freelancers) - poza krokiem PRODUCTION. */
export type ProductionGrant = {
  source: string;
  units: number;
  influenceAsResources: boolean;
  /** Integrated Economy: limit ŁĄCZNEGO kosztu (zamiast limitu liczby sztuk); null = brak. */
  maxCost?: number | null;
  /** Sling Relay: tylko statki. */
  shipsOnly?: boolean;
  /** Salvage Operations: tylko te typy (base_type); puste = bez ograniczenia. */
  allowedTypes?: string[];
  /** Sling Relay (T-0805): mnożnik kosztu całego zamówienia (2 = podwojony). */
  costMultiplier?: number;
  /** Dirzuga Rophal (T-0805): koszt całego zamówienia staje się tą wartością (nadal płatny). */
  costOverride?: number | null;
  /** Subatomic Splicer (T-0805): maksymalna liczba sztuk każdego typu; puste = bez limitu. */
  typeLimits?: Record<string, number>;
  /** Umbat (T-0805): koszt jednej sztuki nie może przekroczyć tej wartości. */
  maxUnitCost?: number | null;
};

export type ProductionBody = {
  active: true;
  grant: ProductionGrant | null;
  position: string;
  /** Produkcja z karty strategii (Construction / Warfare), poza akcją taktyczną. */
  standalone?: boolean;
  /** Zniżka łącznego kosztu z hooków (np. Sarween Tools) - działa od razu. */
  costReduction?: number;
  /** Źródła zniżki (nazwa karty z danych + ile zdejmuje) - podpis przy koszcie. */
  costReductionSources?: { name: string; amount: number }[];
  /** Unit types produced without spending resources (Navarch Feng: the flagship). */
  freeTypes?: { baseType: string; name: string }[];
  /** Harrugh Gefhara: the whole order costs 0 for this PRODUCTION use (limits stay). */
  freeCost?: boolean;
  /** AI Development Algorithm: gotowy i ile kosztu zdejmie (tylko gdy gracz go wyczerpie). */
  aida?: { ready: boolean; discount: number };
  /** PAX Sarween Tools second clause: exhaust for -1 per home-system dock. */
  sarween?: { ready: boolean; discount: number };
  playerId: string;
  faction: string | null;
  limit: number;
  used: number;
  remaining: number;
  /** Bellum Gloriosum: myśliwce i siły naziemne do capacity produkowanych statków poza limitem. */
  freeCargo?: boolean;
  /** That Which Molds Flesh: ile myśliwców/piechoty jeszcze nie liczy się do limitu PRODUCTION. */
  freeSmallUnits?: number;
  /** Amalgamation: przechwycone jednostki do zwrotu zamiast zasobów (owner "token" = żeton). */
  captured?: CapturedUnit[];
  /** Tungstantus: nazwa źródła „gain 1 trade good” przy użyciu PRODUCTION (null = niedostępne). */
  commanderTradeGood?: string | null;
  /** Co już wyprodukowano w tej akcji, wg typu (do rozdziału między osobne zdolności). */
  usedByType: Record<string, number>;
  blockaded: boolean;
  producers: ProductionProducer[];
  /** Strefy, gdzie wolno postawić siły naziemne (planety z producentem / "space"). */
  groundZones: string[];
  planets: ProductionPlanet[];
  tradeGoods: number;
  /** Commodities that may be spent as trade goods with the opt-in (RULES.md 62.25). */
  commodities?: number;
  /** Wartość 1 TG w płatności (Mirror Computing: 2); brak = 1. */
  tradeGoodValue?: number;
  /** PAX Integrated Economy: units produced here may go to adjacent systems (0 / empty otherwise). */
  integratedEconomy?: ProductionIntegratedEconomy;
  units: ProductionUnit[];
};

export type ProductionView = { active: false } | ProductionBody;

/** Stan okna produkcji; `enabled` = trwa krok PRODUCTION. */
export function useProductionView(enabled: boolean) {
  return useQuery<ProductionView>({
    queryKey: ["production", "view"],
    enabled,
    queryFn: async () =>
      fetchJson<ProductionView>("/bot/tactical/production/view", "production"),
    staleTime: 0,
  });
}

/** Rezygnacja z jednorazowej produkcji z karty (Freelancers: "you may produce"). */
export async function skipProductionGrant(): Promise<void> {
  const response = await fetch("/bot/tactical/production/skip-grant", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: "{}",
  });
  if (!response.ok) {
    const raw = await response.text().catch(() => "");
    let message = raw || `Error ${response.status}`;
    try {
      const parsed = JSON.parse(raw) as { detail?: unknown };
      if (typeof parsed.detail === "string") message = parsed.detail;
    } catch {
      // nie-JSON - zostaje surowy tekst
    }
    useAppStore.getState().setNotice(message, "error");
    throw new Error(message);
  }
}
