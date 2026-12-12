import { describe, expect, it } from "vitest";
import {
  autoPay,
  bumpCart,
  cartCost,
  fitsProducers,
  freeCargo,
  freeExtra,
  freeSmall,
  fundsTotal,
  paidCart,
  trimPicks,
  maxMore,
  slotsUsed,
  whyNotAdd,
} from "./productionMath";
import type {
  ProductionBody,
  ProductionPlanet,
  ProductionProducer,
  ProductionUnit,
} from "./useProduction";

const planet = (id: string, resources: number, exhausted = false): ProductionPlanet => ({
  planet: id,
  name: id,
  position: "000",
  resources,
  influence: 0,
  payValue: resources,
  planetType: null,
  exhausted,
  inActiveSystem: true,
});

const unit = (over: Partial<ProductionUnit>): ProductionUnit => ({
  baseType: "cruiser",
  asyncId: "ca",
  name: "Cruiser",
  cost: 2,
  unitsPerCost: 1,
  placement: "space",
  reinforcements: 8,
  onBoard: 0,
  ...over,
});

const producer = (over: Partial<ProductionProducer>): ProductionProducer => ({
  zone: "jord",
  baseType: "spacedock",
  asyncId: "sd",
  name: "Space Dock",
  count: 1,
  value: 6,
  perUnit: 6,
  forbids: [],
  ...over,
});

const infantry = unit({
  baseType: "infantry",
  asyncId: "gf",
  name: "Infantry",
  cost: 1,
  unitsPerCost: 2,
  placement: "planet",
  reinforcements: null,
});

const view = (over: Partial<ProductionBody> = {}): ProductionBody => ({
  active: true,
  grant: null,
  position: "000",
  playerId: "p1",
  faction: "sol",
  limit: 6,
  used: 0,
  remaining: 6,
  usedByType: {},
  blockaded: false,
  producers: [producer({})],
  groundZones: ["jord"],
  planets: [planet("jord", 4), planet("spent", 3, true)],
  tradeGoods: 1,
  units: [unit({}), infantry],
  ...over,
});

describe("cartCost", () => {
  it("łączy piechotę z różnych stref w pary", () => {
    let cart = bumpCart([], "infantry", "jord", 1);
    cart = bumpCart(cart, "infantry", "other", 1);
    expect(cartCost([infantry], cart)).toBe(1);
  });
  it("nieparzysta liczba płaci pełną parę", () => {
    expect(cartCost([infantry], bumpCart([], "infantry", "jord", 3))).toBe(2);
  });
});

describe("autoPay", () => {
  it("bierze planety, TG tylko na resztę", () => {
    const planets = [planet("a", 4), planet("b", 2)];
    expect(autoPay(planets, 5, 4)).toEqual({ planets: ["a"], tradeGoods: 0 });
    expect(autoPay(planets, 5, 7)).toEqual({ planets: ["a", "b"], tradeGoods: 1 });
  });
  it("pomija wyczerpane planety", () => {
    expect(autoPay([planet("x", 5, true)], 3, 2)).toEqual({ planets: [], tradeGoods: 2 });
  });
  it("Mirror Computing: 1 TG = 2 zasoby (RULES.md 62.8)", () => {
    expect(autoPay([planet("a", 4)], 5, 7, 2)).toEqual({ planets: ["a"], tradeGoods: 2 });
    expect(fundsTotal(view({ tradeGoodValue: 2 }))).toBe(fundsTotal(view()) + view().tradeGoods);
  });
});

describe("limity", () => {
  it("zasoby = gotowe planety + TG", () => {
    expect(fundsTotal(view())).toBe(5);
  });
  it("blokada odcina statki, nie siły naziemne", () => {
    const v = view({ blockaded: true });
    expect(whyNotAdd(v, [], v.units[0], null)).toMatch(/Blockaded/);
    expect(whyNotAdd(v, [], infantry, "jord")).toBeNull();
  });
  it("maxMore uwzględnia zasoby i sloty", () => {
    const v = view();
    expect(maxMore(v, [], v.units[0], null)).toBe(2); // 5 zasobów / koszt 2
    expect(maxMore(v, [], infantry, "jord")).toBe(6); // 3 pary, ale limit 6 sztuk
  });
  it("siły naziemne wymagają strefy z producentem", () => {
    const v = view();
    expect(whyNotAdd(v, [], infantry, "nowhere")).toMatch(/No place/);
  });
});

describe("osobne zdolności PRODUCTION (Arborec)", () => {
  const dock = producer({ forbids: ["infantry"] });
  const letani = producer({
    baseType: "infantry",
    name: "Letani Warrior",
    count: 2,
    value: 2,
    perUnit: 1,
  });
  it("dok Arborec nie produkuje piechoty, piechota tak", () => {
    expect(fitsProducers([dock, letani], { infantry: 2 })).toBe(true);
    expect(fitsProducers([dock, letani], { infantry: 3 })).toBe(false);
    expect(fitsProducers([dock, letani], { infantry: 2, fighter: 6 })).toBe(true);
    expect(fitsProducers([dock, letani], { infantry: 2, fighter: 7 })).toBe(false);
  });
  it("maxMore piechoty ogranicza jej własna produkcja, nie suma", () => {
    const v = view({
      limit: 8,
      remaining: 8,
      producers: [dock, letani],
      planets: [planet("jord", 20)],
    });
    expect(maxMore(v, [], infantry, "jord")).toBe(2);
    expect(whyNotAdd(v, bumpCart([], "infantry", "jord", 2), infantry, "jord")).toMatch(
      /can't make this unit/,
    );
  });
});

describe("Bellum Gloriosum (freeCargo)", () => {
  const carrier = unit({ baseType: "carrier", asyncId: "cv", name: "Carrier", capacity: 4 });
  const cart = [
    { baseType: "carrier", zone: "space", count: 1 },
    { baseType: "infantry", zone: "jord", count: 5 },
  ];

  it("ładunek do capacity statków nie zajmuje slotów PRODUCTION", () => {
    const v = view({ freeCargo: true, units: [carrier, infantry] });
    expect(freeCargo(v, cart)).toBe(4);
    expect(slotsUsed(v, cart)).toBe(2);
  });

  it("bez przełomu liczy się każda sztuka", () => {
    const v = view({ units: [carrier, infantry] });
    expect(freeCargo(v, cart)).toBe(0);
    expect(slotsUsed(v, cart)).toBe(6);
  });
});

describe("Vuil'raith Cabal (RULES.md 62.17)", () => {
  it("Amalgamation: units paid with captured units cost nothing", () => {
    const cruiser = unit({ baseType: "cruiser", cost: 2 });
    const fighter = unit({ baseType: "fighter", asyncId: "ff", cost: 0.5, unitsPerCost: 2 });
    const cart = [
      { baseType: "cruiser", zone: "space", count: 2 },
      { baseType: "fighter", zone: "space", count: 2 },
    ];
    const picks = { cruiser: { p2: 1 }, fighter: { token: 2 } };
    expect(paidCart(cart, picks)).toEqual([{ baseType: "cruiser", zone: "space", count: 1 }]);
    expect(cartCost([cruiser, fighter], paidCart(cart, picks))).toBe(2);
  });

  it("Amalgamation picks never exceed the order", () => {
    const cart = [{ baseType: "cruiser", zone: "space", count: 1 }];
    expect(trimPicks({ cruiser: { p2: 2 }, carrier: { p2: 1 } }, cart)).toEqual({
      cruiser: { p2: 1 },
    });
  });

  it("That Which Molds Flesh: 2 fighters/infantry outside the PRODUCTION limit", () => {
    const v = view({ freeSmallUnits: 2 });
    const cart = [
      { baseType: "fighter", zone: "space", count: 3 },
      { baseType: "cruiser", zone: "space", count: 1 },
    ];
    expect(freeSmall(v, cart)).toBe(2);
    expect(slotsUsed(v, cart)).toBe(2);
  });
});

describe("freeExtra", () => {
  it("hints the free copy of an odd 2-for-1 order", () => {
    const v = view();
    const cart = bumpCart([], "infantry", "jord", 1);
    expect(freeExtra(v, cart, "jord").map((e) => [e.unit.baseType, e.count])).toEqual([
      ["infantry", 1],
    ]);
  });

  it("stays quiet when the pair is complete", () => {
    const v = view();
    expect(freeExtra(v, bumpCart([], "infantry", "jord", 2), "jord")).toEqual([]);
  });

  it("needs a free PRODUCTION slot", () => {
    const v = view({ remaining: 1 });
    const cart = bumpCart([], "infantry", "jord", 1);
    expect(freeExtra(v, cart, "jord")).toEqual([]);
  });

  it("needs a reinforcement left", () => {
    const v = view({ units: [{ ...infantry, reinforcements: 1 }] });
    const cart = bumpCart([], "infantry", "jord", 1);
    expect(freeExtra(v, cart, "jord")).toEqual([]);
  });

  it("refuses when the producer cannot make the unit (Arborec dock)", () => {
    const v = view({ producers: [producer({ forbids: ["infantry"] })] });
    const cart = bumpCart([], "infantry", "jord", 1);
    expect(freeExtra(v, cart, "jord")).toEqual([]);
  });

  it("ignores units that cost one per unit", () => {
    const v = view();
    expect(freeExtra(v, bumpCart([], "cruiser", "space", 1), null)).toEqual([]);
  });
});
