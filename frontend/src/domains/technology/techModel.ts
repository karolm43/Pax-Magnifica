/*
 * Model danych okna badania technologii (RULES.md 49). Dane drzewa liczy backend
 * (`core/technology.tree_view` przez `/strategy/options`), tu tylko typy i czyste
 * pomocnicze funkcje UI (układ drzewa, automatyczny dobór skipów, suma płatności).
 */

import { pickPayment } from "@/utils/pickPlanets";

export type TechColor = "PROPULSION" | "BIOTIC" | "CYBERNETIC" | "WARFARE";

export type TechStatus = "owned" | "exhausted" | "available" | "skippable" | "locked";

/** What the place of a technology in the tree depends on. */
export type TreeTech = {
  id: string;
  name: string;
  color: TechColor | null;
  unitUpgrade: boolean;
  faction: string | null;
  prerequisites: TechColor[];
};

export type TechRow = TreeTech & {
  baseUpgrade: string | null;
  missing: Partial<Record<TechColor, number>>;
  status: TechStatus;
  /** Tryb „gain” (Research Grant Reallocation): żetony do zdjęcia z puli za tę technologię. */
  tokenCost?: number;
  /** Brother Omar: zwrot 1 piechoty ignoruje wszystkie prerekwizyty tej technologii. */
  infantrySkip?: boolean;
  /** Riftmeld: przechwycone jednostki typu ulepszenia, których zwrot ignoruje prerekwizyty. */
  capturedSkips?: CapturedSkip[];
};

/** Riftmeld (RULES.md 62.17): skip `captured:<właściciel | token>` + chip jednostki. */
export type CapturedSkip = {
  value: string;
  unit: string;
  count: number;
  player: string;
  faction: string | null;
  color: string | null;
};
export const CAPTURED_SKIP_PREFIX = "captured:";

/** Brother Omar: skąd zwrócić piechotę (skip = `infantry:<pozycja>|<strefa>`). */
export type InfantrySkip = { value: string; label: string };
export const INFANTRY_SKIP_PREFIX = "infantry:";
/** Karta, która za wyczerpanie i OSOBNĄ zapłatę ignoruje wszystkie prerekwizyty (Inheritance Systems). */
export type PaidSkip = { card: string; name: string; cost: number };
export const PAID_SKIP_PREFIX = "paid:";

/** Skip `paid:<karta>|<planety>|<tg>` - zapłata osobno od kosztu badania. */
export function paidSkipValue(card: string, planets: string[], tradeGoods: number): string {
  return `${PAID_SKIP_PREFIX}${card}|${planets.join(",")}|${tradeGoods}`;
}

/** `paid:<karta>|<planety>|<tg>` -> its parts (null for any other skip). */
export function parsePaidSkip(
  skip: string,
): { card: string; planets: string[]; tradeGoods: number } | null {
  if (!skip.startsWith(PAID_SKIP_PREFIX)) return null;
  const [card = "", planetsRaw = "", tgRaw = "0"] = skip
    .slice(PAID_SKIP_PREFIX.length)
    .split("|");
  return {
    card,
    planets: planetsRaw ? planetsRaw.split(",").filter(Boolean) : [],
    tradeGoods: Number.parseInt(tgRaw, 10) || 0,
  };
}

/**
 * Tryb „GAIN” okna: technologia przychodzi bez płatności i bez prerekwizytów (Research Grant
 * Reallocation). ``tokenPool`` - pula, z której zdejmuje się żetony (koszt na kaflu).
 */
export type GainMode = {
  mandatory: boolean;
  tokenPool: string | null;
  tokens: number;
  note: string;
};

export type DiscountHolder = { player: string; faction: string | null; name: string };

/**
 * One source of a technology symbol of a colour (`symbol_sources`): a technology owned, a planet
 * specialty (one entry per specialty; `usable` is false for an exhausted planet unless
 * Psychoarchaeology lets it count), or another effect (Brother Omar, the Quantumcore's second
 * colour) named after its component.
 */
export type SymbolSource = {
  kind: "technology" | "planet" | "effect";
  id: string;
  name: string;
  usable?: boolean;
};

export type ResearchOptions = {
  tree: TechRow[];
  ownedColors: Partial<Record<TechColor, number>>;
  symbolSources: Partial<Record<TechColor, SymbolSource[]>>;
  /** Gotowe planety ze specjalnością → kolory (bez powtórzeń; podpowiedź UI). */
  specialties: Record<string, TechColor[]>;
  /**
   * Per-specialty colours of every ready planet (`specialty_options`): ONE entry per technology
   * specialty, so one exhaustion covers that many symbols (R_planets 4.1, R_technology 12.1).
   * A two-specialty planet (Olergodt: WARFARE + CYBERNETIC) covers two prerequisites at once.
   * With an active synergy pair each specialty may count as either colour of the pair.
   */
  specialtyOptions: Record<string, TechColor[][]>;
  aida: boolean;
  /** Gotowe relikty ignorujące 1 prerekwizyt (Prophet's Tears); skip = `relic:<id>`. */
  relicSkips: string[];
  /** Relics whose ignore is passive and never exhausts (PAX Prophet's Tears): reusable in the
   * second research of one window. Absent (older backend) = none, i.e. treat spent as spent. */
  passiveRelicSkips: string[];
  /** Psychoarchaeology: specialties work without exhausting planets, so a specialty planet
   * spent on the first research stays usable for the second. */
  specialtyWithoutExhaust: boolean;
  /** Doctor Carrina (RULES.md 62.26): granted "ignore 1 prerequisite" (skip `grant:<key>`). */
  grantSkips: { value: string; label: string }[];
  /** Aello: holders of a -1 resource discount the researcher may use (payload `discounts`). */
  costDiscounts: DiscountHolder[];
  /** Brother Omar: miejsca z piechotą do zwrotu (ignoruje prerekwizyty technologii innego gracza). */
  infantrySkips: InfantrySkip[];
  /** Inheritance Systems: wyczerpanie + osobna zapłata ignoruje wszystkie prerekwizyty. */
  paidSkips: PaidSkip[];
  /** Gotowe planety → zasoby (płatność). */
  planets: Record<string, number>;
  tradeGoods: number;
  /** Commodities that may be spent as trade goods with the opt-in (RULES.md 62.25). */
  commodities?: number;
  /** Wartość 1 TG w płatności (Mirror Computing: 2). */
  tradeGoodValue: number;
  cost: number;
  researched: string[];
  /** Przełom frakcji (Thunder's Edge) - synergia 2 kolorów, działa tylko odblokowany. */
  breakthrough: BreakthroughInfo | null;
  /** Zniżka kosztu (Doctor Sucaban), już odjęta od `cost`. */
  discount: number;
  /** Specialist Compounds: gotowe planety, które mogą zapłacić za badanie → ich kolory. */
  compoundPlanets: Record<string, TechColor[]>;
  /** Płatność wyłącznie w TG (Focused Research): bez planet, 1 TG = 1 do kosztu. */
  tradeGoodsOnly: boolean;
  /** Brilliant: secondary jak primary - druga technologia za `second.cost` (opcjonalna). */
  asPrimary: boolean;
  second: ResearchOptions | null;
  gain: GainMode | null;
  /** Propagation (Nekro, RULES.md 62.24): the pick is what the player "would research" - they
   * gain 3 command tokens instead of the technology. */
  propagation: boolean;
};

export type BreakthroughInfo = {
  id: string;
  name: string;
  synergy: TechColor[];
  unlocked: boolean;
  exhausted: boolean;
  /** Synergia działa teraz (przełom odblokowany i ma parę kolorów). */
  active: boolean;
};

/** Kolumny drzewa: kolejność jak na kartach (niebieski, zielony, żółty, czerwony). */
export const COLUMNS: { color: TechColor; label: string; icon: string; hue: string }[] = [
  { color: "PROPULSION", label: "Propulsion", icon: "/blue.png", hue: "56 132 255" },
  { color: "BIOTIC", label: "Biotic", icon: "/green.png", hue: "52 199 89" },
  { color: "CYBERNETIC", label: "Cybernetic", icon: "/yellow.png", hue: "245 196 40" },
  { color: "WARFARE", label: "Warfare", icon: "/red.png", hue: "232 64 64" },
];

/** The painted backdrop; a file in `assets/extra/`, replaceable by the user. */
export const TECHNOLOGY_BG = "/static/extra/tech1.jpeg";

export const COLOR_NAME: Record<TechColor, string> = {
  PROPULSION: "propulsion",
  BIOTIC: "biotic",
  CYBERNETIC: "cybernetic",
  WARFARE: "warfare",
};

export const COLOR_ICON: Record<TechColor, string> = {
  PROPULSION: "/blue.png",
  BIOTIC: "/green.png",
  CYBERNETIC: "/yellow.png",
  WARFARE: "/red.png",
};

export const COLOR_HUE: Record<TechColor, string> = Object.fromEntries(
  COLUMNS.map((c) => [c.color, c.hue]),
) as Record<TechColor, string>;

/** Odczyt opcji z luźnego słownika backendu (snake_case → camelCase). */
export function toResearchOptions(raw: Record<string, unknown>): ResearchOptions {
  const tree = Array.isArray(raw.tree) ? (raw.tree as TechRow[]) : [];
  // Older backend (no `symbol_sources` field at all): show the technologies from the tree
  // instead of claiming no symbols. A present-but-empty value stays empty. A bare gain pick
  // is sent none on purpose and stays without them.
  const derivedSources: ResearchOptions["symbolSources"] = {};
  if (!("symbol_sources" in raw) && !(raw.gain && typeof raw.gain === "object")) {
    for (const r of tree) {
      if ((r.status === "owned" || r.status === "exhausted") && r.color != null)
        (derivedSources[r.color] ??= []).push({
          kind: "technology",
          id: r.id,
          name: r.name,
        });
    }
  }
  const symbolSources: ResearchOptions["symbolSources"] =
    raw.symbol_sources && typeof raw.symbol_sources === "object"
      ? (raw.symbol_sources as ResearchOptions["symbolSources"])
      : "symbol_sources" in raw
        ? {}
        : derivedSources;
  return {
    tree,
    ownedColors: (raw.owned_colors ?? {}) as ResearchOptions["ownedColors"],
    symbolSources,
    specialties: (raw.specialties ?? {}) as ResearchOptions["specialties"],
    specialtyOptions: (raw.specialty_options ?? {}) as ResearchOptions["specialtyOptions"],
    aida: raw.aida === true,
    relicSkips: Array.isArray(raw.relic_skips) ? (raw.relic_skips as string[]) : [],
    passiveRelicSkips: Array.isArray(raw.passive_relic_skips)
      ? (raw.passive_relic_skips as string[])
      : [],
    specialtyWithoutExhaust: raw.specialty_without_exhaust === true,
    grantSkips: Array.isArray(raw.grant_skips)
      ? (raw.grant_skips as ResearchOptions["grantSkips"])
      : [],
    costDiscounts: Array.isArray(raw.cost_discounts)
      ? (raw.cost_discounts as DiscountHolder[])
      : [],
    infantrySkips: Array.isArray(raw.infantry_skips)
      ? (raw.infantry_skips as InfantrySkip[])
      : [],
    paidSkips: Array.isArray(raw.paid_skips) ? (raw.paid_skips as PaidSkip[]) : [],
    planets: (raw.planets ?? {}) as Record<string, number>,
    tradeGoods: typeof raw.trade_goods === "number" ? raw.trade_goods : 0,
    commodities: typeof raw.commodities === "number" ? raw.commodities : 0,
    // Karta „Spend N trade goods” liczy sztuki TG, nie ich wartość (Mirror Computing nie działa).
    tradeGoodValue:
      raw.trade_goods_only !== true && typeof raw.trade_good_value === "number"
        ? raw.trade_good_value
        : 1,
    tradeGoodsOnly: raw.trade_goods_only === true,
    cost: typeof raw.cost === "number" ? raw.cost : 0,
    researched: Array.isArray(raw.researched) ? (raw.researched as string[]) : [],
    breakthrough:
      raw.breakthrough && typeof raw.breakthrough === "object"
        ? (raw.breakthrough as BreakthroughInfo)
        : null,
    discount: typeof raw.discount === "number" ? raw.discount : 0,
    compoundPlanets: (raw.compound_planets ?? {}) as Record<string, TechColor[]>,
    asPrimary: raw.as_primary === true,
    propagation: raw.propagation === true,
    gain:
      raw.gain && typeof raw.gain === "object" ? (raw.gain as GainMode) : null,
    second:
      raw.second && typeof raw.second === "object"
        ? toResearchOptions(raw.second as Record<string, unknown>)
        : null,
  };
}

/** Specialist Compounds: planety, które mogą zapłacić za TĘ technologię (kolor, bez ulepszeń). */
export function compoundChoices(
  row: TechRow | null,
  options: ResearchOptions,
  skips: string[],
): string[] {
  if (!row || row.unitUpgrade || row.color == null || options.cost <= 0) return [];
  return Object.entries(options.compoundPlanets)
    .filter(([id, colors]) => colors.includes(row.color as TechColor) && !skips.includes(id))
    .map(([id]) => id)
    .sort();
}

/**
 * Options of the second research after the first one (computed locally - Technology primary and
 * Brilliant pick both in one window): the first technology counts as owned (its colour helps the
 * prerequisites), and whatever the first research exhausted (`spent`: specialty planets, paying
 * planets, AIDA, relics, grants) is no longer offered. The engine still validates everything.
 *
 * Propagation (`second.propagation`): the first pick is REPLACED - the player gains command
 * tokens instead of the technology. In the engine `apply_research` returns before
 * `grant_technology` and before anything is exhausted for prerequisites, so the pick is not
 * owned, nothing it used is spent (specialty planets, AIDA, relics, the paid skip and its
 * payment all stay), and the same technology may be picked again. What does happen: grants
 * end (`consume_research_grants` runs before the return), and a research COST is paid before
 * `apply_research` is called, so cost planets stay exhausted. The draft's `researched` list
 * still names the pick (the strategy card appends it either way).
 */
export function afterFirstResearch(
  second: ResearchOptions,
  firstId: string,
  spent: { skips?: string[]; planets?: string[] } = {},
): ResearchOptions {
  const skips = spent.skips ?? [];
  // A paid skip (`paid:<card>|<planets>|<tg>`) exhausts its card, its planets and its trade
  // goods; the planets paid for the research cost are exhausted too. Under Psychoarchaeology
  // a specialty planet is NOT exhausted by the specialty use (engine:
  // `technology.specialty_without_exhaust`), so it stays usable - but a planet that PAID still
  // leaves the payment dict. The two "gone" sets say which.
  const replaced = second.propagation;
  const paidCards = new Set<string>();
  const paidPlanets: string[] = [];
  let paidTradeGoods = 0;
  for (const skip of skips) {
    const parsed = parsePaidSkip(skip);
    if (!parsed) continue;
    if (parsed.card) paidCards.add(parsed.card);
    paidPlanets.push(...parsed.planets);
    paidTradeGoods += parsed.tradeGoods;
  }
  // Planet skips recognised explicitly: a bare skip that names a specialty planet of the
  // second options (never `aida`, never a prefixed skip).
  const planetSkips = skips.filter(
    (s) => s in second.specialties || s in second.specialtyOptions,
  );
  const costPlanets = spent.planets ?? [];
  // Planets exhausted by the first research: cost planets always (paid before
  // `apply_research`); paid-skip planets and specialty planets only when it really happened
  // and the specialty use exhausts (not under Psychoarchaeology). One set for the payment
  // dict and for Specialist Compounds (both need a ready planet).
  const exhaustedPlanets = new Set<string>([
    ...costPlanets,
    ...(replaced ? [] : paidPlanets),
    ...(replaced || second.specialtyWithoutExhaust ? [] : planetSkips),
  ]);
  const specialtyGone = new Set<string>(
    second.specialtyWithoutExhaust
      ? []
      : [...costPlanets, ...(replaced ? [] : [...planetSkips, ...paidPlanets])],
  );
  const keep = <V,>(record: Record<string, V>, gone: Set<string>) =>
    Object.fromEntries(Object.entries(record).filter(([id]) => !gone.has(id)));
  const spentRelics = new Set(
    skips
      .filter((s) => s.startsWith("relic:"))
      .map((s) => s.slice("relic:".length)),
  );
  const passiveRelics = new Set(second.passiveRelicSkips ?? []);
  const first = second.tree.find((r) => r.id === firstId);
  const color = replaced ? null : (first?.color ?? null);
  const tree = replaced ? second.tree : second.tree.map((r) => {
    if (r.id === firstId) return { ...r, status: "owned" as TechStatus };
    if (!color || r.status === "owned" || r.status === "exhausted") return r;
    const need = r.missing[color] ?? 0;
    if (need <= 0) return r;
    const missing = { ...r.missing, [color]: need - 1 };
    if (missing[color] === 0) delete missing[color];
    const none = Object.values(missing).every((n) => (n ?? 0) <= 0);
    return { ...r, missing, status: none ? ("available" as TechStatus) : r.status };
  });
  const ownedColors = color
    ? { ...second.ownedColors, [color]: (second.ownedColors[color] ?? 0) + 1 }
    : second.ownedColors;
  const symbolSources: ResearchOptions["symbolSources"] = Object.fromEntries(
    Object.entries(second.symbolSources).map(([c, entries]) => [
      c,
      entries.map((e) =>
        e.kind === "planet" && specialtyGone.has(e.id) ? { ...e, usable: false } : e,
      ),
    ]),
  );
  if (color && first)
    symbolSources[color] = [
      ...(symbolSources[color] ?? []),
      { kind: "technology", id: first.id, name: first.name },
    ];
  return {
    ...second,
    tree,
    ownedColors,
    symbolSources,
    planets: keep(second.planets, exhaustedPlanets),
    specialties: keep(second.specialties, specialtyGone),
    specialtyOptions: keep(second.specialtyOptions, specialtyGone),
    // Specialized Compounds pays with a READY planet (`specialty_payment_planets`):
    // a planet exhausted by the first research cannot pay, even with Psychoarchaeology.
    compoundPlanets: keep(second.compoundPlanets, exhaustedPlanets),
    tradeGoods: replaced
      ? second.tradeGoods
      : Math.max(0, second.tradeGoods - paidTradeGoods),
    aida: replaced ? second.aida : second.aida && !skips.includes(AIDA_SKIP),
    // Relic ids are compared bare with the `relic:<id>` skips; a passive relic (PAX) is
    // never exhausted, so it stays. Without the flag (older backend) it counts as spent.
    relicSkips: replaced
      ? second.relicSkips
      : second.relicSkips.filter((s) => !spentRelics.has(s) || passiveRelics.has(s)),
    paidSkips: replaced
      ? second.paidSkips
      : second.paidSkips.filter((s) => !paidCards.has(s.card)),
    // The engine ends every granted ignore with the first research, used or not
    // (`consume_research_grants` in `apply_research`): none survive into the second.
    grantSkips: [],
    researched: [...second.researched, firstId],
  };
}

/** Liczba symboli prerekwizytów = „poziom" w kolumnie (0..3). */
export function tier(row: TreeTech): number {
  return row.prerequisites.length;
}

/** Siatka drzewa: kolumna koloru → poziom → technologie (frakcyjne na końcu poziomu). */
export function layoutColumns<T extends TreeTech>(tree: T[]): Record<TechColor, T[][]> {
  const grid = Object.fromEntries(
    COLUMNS.map((c) => [c.color, [[], [], [], []] as T[][]]),
  ) as Record<TechColor, T[][]>;
  for (const row of tree) {
    if (row.unitUpgrade || row.color == null) continue;
    const level = Math.min(3, tier(row));
    grid[row.color][level].push(row);
  }
  for (const column of Object.values(grid)) {
    for (const cell of column) {
      cell.sort((a, b) => Number(!!a.faction) - Number(!!b.faction) || a.name.localeCompare(b.name));
    }
  }
  return grid;
}

/** Ulepszenia jednostek posortowane po liczbie prerekwizytów (jak rosnąca siła). */
export function unitUpgrades<T extends TreeTech>(tree: T[]): T[] {
  return tree
    .filter((r) => r.unitUpgrade)
    .sort((a, b) => tier(a) - tier(b) || a.name.localeCompare(b.name));
}

/** Pozostałe technologie bez koloru (np. frakcyjne specjalne). */
export function otherTechs<T extends TreeTech>(tree: T[]): T[] {
  return tree.filter((r) => !r.unitUpgrade && r.color == null);
}

export const AIDA_SKIP = "aida";
export const GRANT_SKIP_PREFIX = "grant:";

/**
 * Colours each technology specialty of the planet can ignore, one option per specialty
 * (engine: `technology.specialty_skip_options`). Falls back to the unique-colour hint for
 * payloads from before the per-specialty list existed.
 */
export function specialtyChoices(options: ResearchOptions, planet: string): TechColor[][] {
  const perSpecialty = options.specialtyOptions[planet];
  if (perSpecialty && perSpecialty.length > 0) return perSpecialty;
  return (options.specialties[planet] ?? []).map((color) => [color]);
}

/**
 * How many missing symbols ONE exhaustion of a specialty planet covers - mirror of the engine's
 * `technology._covered_by`: every specialty covers at most ONE symbol, its own colour first and
 * the synergy pair after that; a specialty with no missing colour of its own is wasted
 * ("either or both", R_planets 4.1). Returns the symbols to subtract.
 */
export function coveredBy(
  choices: TechColor[][],
  missing: Partial<Record<TechColor, number>>,
): Partial<Record<TechColor, number>> {
  const covered: Partial<Record<TechColor, number>> = {};
  for (const colors of choices) {
    const color = colors.find((c) => (missing[c] ?? 0) - (covered[c] ?? 0) > 0);
    if (color) covered[color] = (covered[color] ?? 0) + 1;
  }
  return covered;
}

/** `left` minus `covered` (never below 0), without empty entries. */
function withoutCovered(
  left: Partial<Record<TechColor, number>>,
  covered: Partial<Record<TechColor, number>>,
): Partial<Record<TechColor, number>> {
  const next: Partial<Record<TechColor, number>> = { ...left };
  for (const [color, count] of Object.entries(covered) as [TechColor, number][]) {
    const rest = (next[color] ?? 0) - count;
    if (rest > 0) next[color] = rest;
    else delete next[color];
  }
  return next;
}

/**
 * Automatyczny dobór skipów: dla każdego brakującego symbolu najtańsza (najmniej zasobów)
 * gotowa planeta ze specjalnością tego koloru; brak planety → AIDA (tylko ulepszenia).
 * Planeta z dwiema specjalnościami pomija OBA pasujące symbole jednym wyczerpaniem.
 * Zwraca listę skipów i resztę brakujących symboli (pusta = da się zbadać).
 */
export function autoSkips(
  row: TechRow,
  options: ResearchOptions,
): { skips: string[]; left: Partial<Record<TechColor, number>> } {
  let left: Partial<Record<TechColor, number>> = { ...row.missing };
  const skips: string[] = [];
  const planets = Object.entries(options.specialties).sort(
    ([a], [b]) => (options.planets[a] ?? 0) - (options.planets[b] ?? 0) || a.localeCompare(b),
  );
  for (const [planet] of planets) {
    const covered = coveredBy(specialtyChoices(options, planet), left);
    if (Object.keys(covered).length === 0) continue;
    left = withoutCovered(left, covered);
    skips.push(planet);
  }
  const remaining = Object.values(left).reduce((s, n) => s + (n ?? 0), 0);
  if (remaining > 0 && row.unitUpgrade && options.aida) {
    const color = (Object.keys(left) as TechColor[]).find((c) => (left[c] ?? 0) > 0);
    if (color) {
      left = withoutCovered(left, { [color]: 1 });
      skips.push(AIDA_SKIP);
    }
  }
  // Relikt „ignore 1 prerequisite" (Prophet's Tears): pokrywa jeden brakujący symbol.
  for (const relic of options.relicSkips) {
    const color = (Object.keys(left) as TechColor[]).find((c) => (left[c] ?? 0) > 0);
    if (!color) break;
    left = withoutCovered(left, { [color]: 1 });
    skips.push(`relic:${relic}`);
  }
  // Granted ignore (Doctor Carrina): used when something is still missing.
  for (const grant of options.grantSkips) {
    const color = (Object.keys(left) as TechColor[]).find((c) => (left[c] ?? 0) > 0);
    if (!color) break;
    left = withoutCovered(left, { [color]: 1 });
    skips.push(grant.value);
  }
  // Brother Omar: gdy zwykłe skipy nie wystarczą, sama piechota ignoruje wszystko (bez planet).
  const rest = Object.values(left).reduce((s, n) => s + Math.max(0, n ?? 0), 0);
  if (rest > 0 && row.infantrySkip && options.infantrySkips.length > 0) {
    return { skips: [options.infantrySkips[0].value], left: {} };
  }
  // Riftmeld: tak samo - zwrot przechwyconej jednostki ignoruje wszystkie prerekwizyty.
  if (rest > 0 && row.capturedSkips && row.capturedSkips.length > 0) {
    return { skips: [row.capturedSkips[0].value], left: {} };
  }
  return { skips, left };
}

/** Ile symboli wciąż brakuje po zastosowaniu podanych skipów. */
export function remainingAfter(
  row: TechRow,
  skips: string[],
  options: ResearchOptions,
): Partial<Record<TechColor, number>> {
  if (
    skips.some(
      (s) =>
        s.startsWith(INFANTRY_SKIP_PREFIX) ||
        s.startsWith(PAID_SKIP_PREFIX) ||
        s.startsWith(CAPTURED_SKIP_PREFIX),
    )
  ) {
    return {};
  }
  let left: Partial<Record<TechColor, number>> = { ...row.missing };
  for (const skip of skips) {
    if (skip === AIDA_SKIP || skip.startsWith("relic:") || skip.startsWith(GRANT_SKIP_PREFIX)) {
      const color = (Object.keys(left) as TechColor[]).find((c) => (left[c] ?? 0) > 0);
      if (color) left = withoutCovered(left, { [color]: 1 });
      continue;
    }
    // One exhaustion of a specialty planet covers one symbol PER specialty (R_planets 4.1).
    left = withoutCovered(left, coveredBy(specialtyChoices(options, skip), left));
  }
  return left;
}

export function totalMissing(left: Partial<Record<TechColor, number>>): number {
  return Object.values(left).reduce((s, n) => s + Math.max(0, n ?? 0), 0);
}

/**
 * Najtańsza płatność: planety tracące najmniej, potem najmniejsza liczba TG zamykająca lukę
 * (``utils/pickPlanets.pickPayment`` - lustro ``core/payment.pick_payment``).
 */
export function autoPay(
  planets: Record<string, number>,
  exclude: string[],
  tradeGoods: number,
  cost: number,
  tgValue = 1,
): { planets: string[]; tradeGoods: number } {
  const values: Record<string, number> = Object.fromEntries(
    Object.entries(planets).filter(([id]) => !exclude.includes(id)),
  );
  return pickPayment(values, tradeGoods, cost, tgValue);
}
