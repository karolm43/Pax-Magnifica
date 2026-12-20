import type {
  ProductionBody,
  ProductionPlanet,
  ProductionProducer,
  ProductionUnit,
} from "./useProduction";

/*
 * Rachunek okna produkcji (czyste funkcje; lustro reguł z core/production.py, RULES.md 33.3).
 * Silnik i tak waliduje - tu liczymy, żeby gracz widział limity ZANIM kliknie.
 */

export type CartLine = { baseType: string; zone: string; count: number };
export type Payment = { planets: string[]; tradeGoods: number };

export const SPACE = "space";

export const cartCount = (cart: CartLine[]): number =>
  cart.reduce((n, l) => n + l.count, 0);

export const countOf = (cart: CartLine[], baseType: string): number =>
  cart
    .filter((l) => l.baseType === baseType)
    .reduce((n, l) => n + l.count, 0);

const CARGO_TYPES = ["fighter", "infantry", "mech"];

/**
 * Bellum Gloriosum (RULES.md 62.4): ile sztuk koszyka NIE liczy się do limitu PRODUCTION -
 * min(łączna capacity statków w koszyku, liczba myśliwców i sił naziemnych w koszyku).
 */
export function freeCargo(view: ProductionBody, cart: CartLine[]): number {
  if (!view.freeCargo) return 0;
  let capacity = 0;
  let cargo = 0;
  for (const line of cart) {
    if (CARGO_TYPES.includes(line.baseType)) {
      cargo += line.count;
      continue;
    }
    const unit = view.units.find((u) => u.baseType === line.baseType);
    if (unit?.placement === "space") capacity += (unit.capacity ?? 0) * line.count;
  }
  return Math.min(capacity, cargo);
}

const SMALL_TYPES = ["fighter", "infantry"];

/** That Which Molds Flesh (RULES.md 62.17): myśliwce/piechota koszyka poza limitem PRODUCTION. */
export function freeSmall(view: ProductionBody, cart: CartLine[]): number {
  const small = cart
    .filter((l) => SMALL_TYPES.includes(l.baseType))
    .reduce((n, l) => n + l.count, 0);
  return Math.min(view.freeSmallUnits ?? 0, small);
}

/** Sloty PRODUCTION zajęte przez koszyk (bez ładunku i sztuk poza limitem). */
export const slotsUsed = (view: ProductionBody, cart: CartLine[]): number =>
  cartCount(cart) - freeCargo(view, cart) - freeSmall(view, cart);

/** Wybór Amalgamation: typ → właściciel ("token" = żeton) → ile zwracanych sztuk. */
export type CapturedPick = Record<string, Record<string, number>>;

/** Ile sztuk danego typu idzie za przechwycone jednostki. */
export const capturedFor = (picks: CapturedPick, baseType: string): number =>
  Object.values(picks[baseType] ?? {}).reduce((n, c) => n + c, 0);

/**
 * Koszyk, za który się PŁACI: bez sztuk wyprodukowanych za przechwycone jednostki
 * (Amalgamation - lustro `production.paid_orders`).
 */
export function paidCart(cart: CartLine[], picks: CapturedPick): CartLine[] {
  const left: Record<string, number> = {};
  for (const type of Object.keys(picks)) left[type] = capturedFor(picks, type);
  const out: CartLine[] = [];
  for (const line of cart) {
    const take = Math.min(left[line.baseType] ?? 0, line.count);
    left[line.baseType] = (left[line.baseType] ?? 0) - take;
    if (line.count - take > 0) out.push({ ...line, count: line.count - take });
  }
  return out;
}

/** Wybór Amalgamation obcięty do tego, co jest w koszyku (po zdjęciu sztuk z koszyka). */
export function trimPicks(picks: CapturedPick, cart: CartLine[]): CapturedPick {
  const out: CapturedPick = {};
  for (const [type, owners] of Object.entries(picks)) {
    let room = countOf(cart, type);
    for (const [owner, n] of Object.entries(owners)) {
      const keep = Math.min(n, room);
      room -= keep;
      if (keep > 0) out[type] = { ...(out[type] ?? {}), [owner]: keep };
    }
  }
  return out;
}

/** Zmienia liczbę sztuk w linii (typ + strefa); linia o zerowej liczbie znika. */
export function bumpCart(
  cart: CartLine[],
  baseType: string,
  zone: string,
  delta: number,
): CartLine[] {
  const found = cart.find((l) => l.baseType === baseType && l.zone === zone);
  if (!found) {
    return delta > 0 ? [...cart, { baseType, zone, count: delta }] : cart;
  }
  return cart
    .map((l) => (l === found ? { ...l, count: l.count + delta } : l))
    .filter((l) => l.count > 0);
}

/** Koszt koszyka: sztuki tego samego typu łączą się w pary (fighter/infantry = 2 za koszt). */
export function cartCost(units: ProductionUnit[], cart: CartLine[]): number {
  let total = 0;
  for (const unit of units) {
    const n = countOf(cart, unit.baseType);
    if (n > 0) total += Math.ceil(n / unit.unitsPerCost) * unit.cost;
  }
  return total;
}

export const readyPlanets = (planets: ProductionPlanet[]) =>
  planets.filter((p) => !p.exhausted);

/** Wszystkie zasoby do wydania: gotowe planety + trade goods. */
export const fundsTotal = (view: ProductionBody): number =>
  readyPlanets(view.planets).reduce((n, p) => n + p.payValue, 0) +
  view.tradeGoods * (view.tradeGoodValue ?? 1);

/**
 * Effective order cost: mirror of `production.order_cost` for the view's grant fields
 * (`costOverride`, `costMultiplier`), free unit types, flat discounts and the free-cost permit
 * (`freeCost`), plus the window's own discount toggles (AIDA, Sarween) and Amalgamation picks.
 * ONE function for the displayed total and every `whyNotAdd` probe.
 */
export function orderCost(
  view: ProductionBody,
  cart: CartLine[],
  opts: { discount?: number; picks?: CapturedPick } = {},
): number {
  const paid = paidCart(cart, opts.picks ?? {});
  if (cartCount(paid) === 0) return 0;
  const free = new Set((view.freeTypes ?? []).map((f) => f.baseType));
  const priced = free.size > 0 ? paid.filter((l) => !free.has(l.baseType)) : paid;
  let total = cartCost(view.units, priced);
  const grant = view.grant;
  if (grant?.costOverride != null) total = grant.costOverride;
  if (grant?.costMultiplier != null && grant.costMultiplier !== 1)
    total *= grant.costMultiplier;
  total = Math.max(0, total - (view.costReduction ?? 0));
  total = Math.max(0, total - (opts.discount ?? 0));
  if (view.freeCost) return 0; // Harrugh Gefhara: pinned after every other cost effect
  return total;
}

/** Cost / funds pair shared by the window's display and its add checks. */
export type Pricing = {
  cost: (cart: CartLine[]) => number;
  funds: number;
};

export const viewPricing = (view: ProductionBody): Pricing => ({
  cost: (cart) => orderCost(view, cart),
  funds: fundsTotal(view),
});

/** ``tgValue`` = ile zasobów jest wart 1 TG (Mirror Computing: 2; RULES.md 62.8). */
export const paymentTotal = (
  planets: ProductionPlanet[],
  payment: Payment,
  tgValue = 1,
): number =>
  planets
    .filter((p) => payment.planets.includes(p.planet))
    .reduce((n, p) => n + p.payValue, 0) + payment.tradeGoods * tgValue;

/** Automatyczna płatność: najpierw planety (od największych), zbędne zdejmij, TG tylko na resztę. */
export function autoPay(
  planets: ProductionPlanet[],
  tradeGoods: number,
  cost: number,
  tgValue = 1,
): Payment {
  const need = Math.ceil(cost);
  if (need <= 0) return { planets: [], tradeGoods: 0 };
  const ranked = readyPlanets(planets)
    .filter((p) => p.payValue > 0)
    .sort((a, b) => b.payValue - a.payValue || a.planet.localeCompare(b.planet));
  const chosen: ProductionPlanet[] = [];
  let total = 0;
  for (const p of ranked) {
    if (total >= need) break;
    chosen.push(p);
    total += p.payValue;
  }
  for (const p of [...chosen].sort((a, b) => a.payValue - b.payValue)) {
    if (total - p.payValue >= need) {
      chosen.splice(chosen.indexOf(p), 1);
      total -= p.payValue;
    }
  }
  return {
    planets: chosen.map((p) => p.planet),
    tradeGoods: Math.min(tradeGoods, Math.ceil(Math.max(0, need - total) / tgValue)),
  };
}

/**
 * Czy da się rozdzielić `counts` (typ → sztuki) między OSOBNE zdolności PRODUCTION (warunek Halla;
 * lustro `core/production.fits_producers`). Każda sztuka zajmuje 1 z wartości producenta, który
 * może ją wyprodukować (typ nie jest w jego `forbids`).
 */
export function fitsProducers(
  producers: ProductionProducer[],
  counts: Record<string, number>,
): boolean {
  const types = Object.keys(counts).filter((t) => counts[t] > 0);
  for (let mask = 1; mask < 1 << types.length; mask += 1) {
    const chosen = types.filter((_, i) => (mask >> i) & 1);
    const need = chosen.reduce((n, t) => n + counts[t], 0);
    const have = producers
      .filter((p) => chosen.some((t) => !p.forbids.includes(t)))
      .reduce((n, p) => n + p.value, 0);
    if (need > have) return false;
  }
  return true;
}

/** Już wyprodukowane w tej akcji + koszyk, wg typu. */
function demandWithCart(
  view: ProductionBody,
  cart: CartLine[],
): Record<string, number> {
  const total: Record<string, number> = { ...view.usedByType };
  for (const line of cart) {
    total[line.baseType] = (total[line.baseType] ?? 0) + line.count;
  }
  // Ładunek Bellum Gloriosum i sztuki commandera nie zajmują PRODUCTION (lustro backendu).
  let free = freeCargo(view, cart) + freeSmall(view, cart);
  for (const type of CARGO_TYPES) {
    const take = Math.min(free, total[type] ?? 0);
    if (take > 0) {
      total[type] -= take;
      free -= take;
    }
  }
  return total;
}

/** Powód, dla którego NIE wolno dodać kolejnej sztuki (null = wolno). */
export function whyNotAdd(
  view: ProductionBody,
  cart: CartLine[],
  unit: ProductionUnit,
  zone: string | null,
  pricing: Pricing = viewPricing(view),
): string | null {
  const grant = view.grant;
  // Integrated Economy: brak limitu sztuk, liczy się tylko łączny koszt (poniżej).
  const costCapped = grant?.maxCost != null;
  const placed = unit.placement === "space" ? SPACE : (zone ?? "");
  if (!costCapped && slotsUsed(view, bumpCart(cart, unit.baseType, placed, 1)) > view.remaining)
    return "No production slots left";
  if (grant?.shipsOnly && unit.placement === "planet") return `${grant.source} produces ships only`;
  if (grant?.allowedTypes?.length && !grant.allowedTypes.includes(unit.baseType))
    return `${grant.source}: only a ship type destroyed in the combat`;
  if (grant?.maxUnitCost != null && unit.cost > grant.maxUnitCost)
    return `${grant.source} produces only units that cost ${grant.maxUnitCost} or less`;
  const typeLimit = grant?.typeLimits?.[unit.baseType];
  if (typeLimit != null && countOf(cart, unit.baseType) >= typeLimit)
    return `${grant?.source ?? "This ability"} can produce at most ${typeLimit} ${unit.baseType}`;
  if (unit.placement === "space" && view.blockaded)
    return "Blockaded: enemy ships in the system";
  if (
    unit.reinforcements !== null &&
    countOf(cart, unit.baseType) >= unit.reinforcements
  )
    return "None left in reinforcements";
  if (unit.placement === "planet" && (!zone || !view.groundZones.includes(zone)))
    return "No place for ground forces (needs a dock on a planet)";
  const target = unit.placement === "space" ? SPACE : (zone ?? "");
  const next = bumpCart(cart, unit.baseType, target, 1);
  // Produkcja z karty nie korzysta z PRODUCTION jednostek, więc producentów nie sprawdzamy.
  if (!grant && !fitsProducers(view.producers, demandWithCart(view, next))) {
    return view.producers.some((p) => p.forbids.includes(unit.baseType))
      ? "The rest of your PRODUCTION can't make this unit"
      : "No production slots left";
  }
  if (grant?.maxCost != null && cartCost(view.units, next) > grant.maxCost)
    return `Over the planet's resource value (${grant.maxCost})`;
  if (pricing.cost(next) > pricing.funds) return "Not enough resources";
  return null;
}

/** A unit whose next copies are free, and how many of them. */
export type FreeExtra = { unit: ProductionUnit; count: number };

/**
 * Units whose next copies cost nothing: a 2-for-1 unit (fighter/infantry) with an odd count in
 * the cart already paid for the pair. The count comes from the same `whyNotAdd` / `cartCost`
 * rules as the + button, so the hint never promises a copy the button would refuse (slots,
 * reinforcements, producers, blockade, ground zone, grant limits, funds).
 */
export function freeExtra(
  view: ProductionBody,
  cart: CartLine[],
  zone: string | null,
  pricing: Pricing = viewPricing(view),
): FreeExtra[] {
  const baseCost = pricing.cost(cart);
  const out: FreeExtra[] = [];
  for (const u of view.units) {
    const n = countOf(cart, u.baseType);
    if (u.unitsPerCost < 2 || n === 0 || n % u.unitsPerCost === 0) continue;
    const target = u.placement === "space" ? SPACE : (zone ?? "");
    let probe = cart;
    let count = 0;
    const missing = u.unitsPerCost - (n % u.unitsPerCost);
    // At most the copies missing from the last group; stop at the first one the + button refuses
    // or the first one that would raise the cost.
    while (count < missing && whyNotAdd(view, probe, u, zone, pricing) === null) {
      const next = bumpCart(probe, u.baseType, target, 1);
      if (pricing.cost(next) !== baseCost) break;
      probe = next;
      count += 1;
    }
    if (count > 0) out.push({ unit: u, count });
  }
  return out;
}

/** Ile jeszcze sztuk tej jednostki można dodać (limit PRODUCTION, rezerwa, zasoby). */
export function maxMore(
  view: ProductionBody,
  cart: CartLine[],
  unit: ProductionUnit,
  zone: string | null,
  pricing: Pricing = viewPricing(view),
): number {
  const target = unit.placement === "space" ? SPACE : (zone ?? "");
  let probe = cart;
  let n = 0;
  while (n < 99 && whyNotAdd(view, probe, unit, zone, pricing) === null) {
    probe = bumpCart(probe, unit.baseType, target, 1);
    n += 1;
  }
  return n;
}
