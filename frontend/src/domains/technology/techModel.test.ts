import { describe, expect, it } from "vitest";
import {
  toResearchOptions,
  afterFirstResearch,
  autoPay,
  autoSkips,
  compoundChoices,
  layoutColumns,
  remainingAfter,
  totalMissing,
  type ResearchOptions,
  type TechRow,
  paidSkipValue,
} from "./techModel";

const row = (over: Partial<TechRow>): TechRow => ({
  id: "x",
  name: "X",
  color: "BIOTIC",
  unitUpgrade: false,
  faction: null,
  baseUpgrade: null,
  prerequisites: [],
  missing: {},
  status: "available",
  ...over,
});

const options = (over: Partial<ResearchOptions>): ResearchOptions => ({
  breakthrough: null,
  propagation: false,
  tree: [],
  ownedColors: {},
  symbolSources: {},
  specialties: {},
  specialtyOptions: {},
  aida: false,
  relicSkips: [],
  passiveRelicSkips: [],
  specialtyWithoutExhaust: false,
  grantSkips: [],
  costDiscounts: [],
  infantrySkips: [],
  paidSkips: [],
  planets: {},
  tradeGoods: 0,
  tradeGoodValue: 1,
  cost: 0,
  researched: [],
  discount: 0,
  compoundPlanets: {},
  tradeGoodsOnly: false,
  asPrimary: false,
  second: null,
  gain: null,
  ...over,
});

describe("techModel", () => {
  it("uses Brother Omar's infantry when specialties cannot cover the prerequisites", () => {
    const tech = row({ missing: { BIOTIC: 2 }, status: "skippable", infantrySkip: true });
    const opts = options({
      specialties: { p1: ["BIOTIC"] },
      infantrySkips: [{ value: "infantry:101|p2", label: "Return 1 infantry" }],
    });
    const auto = autoSkips(tech, opts);
    expect(auto.skips).toEqual(["infantry:101|p2"]);
    expect(totalMissing(remainingAfter(tech, auto.skips, opts))).toBe(0);
    const covered = autoSkips(row({ missing: { BIOTIC: 1 }, infantrySkip: true }), opts);
    expect(covered.skips).toEqual(["p1"]);
  });

  it("places techs in color columns by number of prerequisites", () => {
    const grid = layoutColumns([
      row({ id: "a", prerequisites: [] }),
      row({ id: "b", prerequisites: ["BIOTIC", "BIOTIC"] }),
      row({ id: "u", unitUpgrade: true, color: null }),
    ]);
    expect(grid.BIOTIC[0].map((r) => r.id)).toEqual(["a"]);
    expect(grid.BIOTIC[2].map((r) => r.id)).toEqual(["b"]);
    expect(grid.WARFARE.flat()).toEqual([]);
  });

  it("auto-picks the cheapest matching specialty planets", () => {
    const tech = row({ prerequisites: ["BIOTIC", "BIOTIC"], missing: { BIOTIC: 1 } });
    const opts = options({
      specialties: { rich: ["BIOTIC"], poor: ["BIOTIC"], red: ["WARFARE"] },
      planets: { rich: 3, poor: 1, red: 0 },
    });
    const { skips, left } = autoSkips(tech, opts);
    expect(skips).toEqual(["poor"]);
    expect(totalMissing(left)).toBe(0);
    expect(totalMissing(remainingAfter(tech, ["red"], opts))).toBe(1);
  });

  it("uses AI Development Algorithm only for unit upgrades", () => {
    const upgrade = row({ unitUpgrade: true, color: null, missing: { WARFARE: 1 } });
    expect(autoSkips(upgrade, options({ aida: true })).skips).toEqual(["aida"]);
    const colored = row({ missing: { WARFARE: 1 } });
    expect(autoSkips(colored, options({ aida: true })).skips).toEqual([]);
  });

  it("pays without redundant planets and tops up with trade goods", () => {
    expect(autoPay({ a: 3, b: 3, c: 2, d: 2, e: 1 }, [], 5, 4)).toEqual({
      planets: ["a", "e"],
      tradeGoods: 0,
    });
    expect(autoPay({ a: 4, b: 2, c: 1 }, [], 0, 6)).toEqual({ planets: ["a", "b"], tradeGoods: 0 });
    expect(autoPay({ a: 4 }, [], 5, 6)).toEqual({ planets: ["a"], tradeGoods: 2 });
    expect(autoPay({ a: 4 }, ["a"], 5, 4)).toEqual({ planets: [], tradeGoods: 4 });
    expect(autoPay({ a: 4 }, [], 5, 0)).toEqual({ planets: [], tradeGoods: 0 });
  });

  it("Specialist Compounds: only planets of the technology's color pay, never for upgrades", () => {
    const opts = options({ cost: 6, compoundPlanets: { a: ["BIOTIC"], b: ["WARFARE"] } });
    expect(compoundChoices(row({ color: "BIOTIC" }), opts, [])).toEqual(["a"]);
    expect(compoundChoices(row({ color: "BIOTIC" }), opts, ["a"])).toEqual([]);
    expect(compoundChoices(row({ unitUpgrade: true, color: null }), opts, [])).toEqual([]);
    expect(compoundChoices(row({ color: "BIOTIC" }), { ...opts, cost: 0 }, [])).toEqual([]);
  });

  it("Brilliant: the first research counts towards the second one's prerequisites", () => {
    const second = options({
      cost: 6,
      tree: [
        row({ id: "first", color: "BIOTIC" }),
        row({ id: "next", color: "BIOTIC", missing: { BIOTIC: 1 }, status: "locked" }),
      ],
    });
    const after = afterFirstResearch(second, "first");
    expect(after.tree.find((r) => r.id === "first")?.status).toBe("owned");
    expect(after.tree.find((r) => r.id === "next")?.status).toBe("available");
    expect(after.ownedColors.BIOTIC).toBe(1);
    expect(after.researched).toEqual(["first"]);
  });

  it("the second research does not offer what the first one exhausted", () => {
    const second = options({
      cost: 6,
      tree: [row({ id: "first", color: "BIOTIC" })],
      planets: { skip: 2, paid: 3, free: 4 },
      specialties: { skip: ["BIOTIC"], other: ["WARFARE"] },
      aida: true,
    });
    const after = afterFirstResearch(second, "first", { skips: ["skip", "aida"], planets: ["paid"] });
    expect(after.planets).toEqual({ free: 4 });
    expect(Object.keys(after.specialties)).toEqual(["other"]);
    expect(after.aida).toBe(false);
  });

  it("the second research does not re-offer a relic the first one exhausted", () => {
    const second = options({
      tree: [row({ id: "first" })],
      relicSkips: ["prophetstears", "otherrelic"],
    });
    const after = afterFirstResearch(second, "first", { skips: ["relic:prophetstears"] });
    expect(after.relicSkips).toEqual(["otherrelic"]);
  });

  it("a passive PAX relic stays offered for the second research", () => {
    const second = options({
      tree: [row({ id: "first" })],
      relicSkips: ["prophetstears"],
      passiveRelicSkips: ["prophetstears"],
    });
    const after = afterFirstResearch(second, "first", { skips: ["relic:prophetstears"] });
    expect(after.relicSkips).toEqual(["prophetstears"]);
  });

  it("the second research drops the paid skip, its planets and its trade goods", () => {
    const second = options({
      cost: 6,
      tree: [row({ id: "first" })],
      tradeGoods: 5,
      planets: { paidplanet: 3, free: 4 },
      specialties: { paidplanet: ["BIOTIC"] },
      paidSkips: [{ card: "inheritance", name: "Inheritance Systems", cost: 2 }],
    });
    const after = afterFirstResearch(second, "first", {
      skips: [paidSkipValue("inheritance", ["paidplanet"], 2)],
    });
    expect(after.paidSkips).toEqual([]);
    expect(after.planets).toEqual({ free: 4 });
    expect(after.specialties).toEqual({});
    expect(after.tradeGoods).toBe(3);
  });

  it("Propagation: the replaced first pick is not owned and spends nothing but grants", () => {
    const second = options({
      propagation: true,
      tree: [
        row({ id: "first", color: "BIOTIC", missing: { BIOTIC: 1 }, status: "skippable" }),
        row({ id: "next", color: "BIOTIC", missing: { BIOTIC: 1 }, status: "locked" }),
      ],
      ownedColors: {},
      symbolSources: {
        BIOTIC: [{ kind: "planet", id: "spec", name: "Spec", usable: true }],
      },
      specialties: { spec: ["BIOTIC"] },
      specialtyOptions: { spec: [["BIOTIC"]] },
      planets: { spec: 2, costpaid: 3 },
      compoundPlanets: { spec: ["BIOTIC"], costpaid: ["BIOTIC"] },
      tradeGoods: 5,
      aida: true,
      relicSkips: ["prophetstears"],
      paidSkips: [{ card: "inheritance", name: "Inheritance Systems", cost: 2 }],
      grantSkips: [{ value: "grant:leaders:carrina", label: "Doctor Carrina" }],
    });
    const after = afterFirstResearch(second, "first", {
      skips: ["spec", "relic:prophetstears", paidSkipValue("inheritance", ["spec"], 2)],
      planets: ["costpaid"],
    });
    // Not owned: no tree, colour or symbol change; the same pick stays available.
    expect(after.tree.find((r) => r.id === "first")?.status).toBe("skippable");
    expect(after.tree.find((r) => r.id === "next")?.missing).toEqual({ BIOTIC: 1 });
    expect(after.ownedColors).toEqual({});
    expect(after.symbolSources.BIOTIC).toEqual([
      { kind: "planet", id: "spec", name: "Spec", usable: true },
    ]);
    // Nothing spent on prerequisites: specialty planet, relic, paid skip and AIDA stay.
    expect(Object.keys(after.specialties)).toEqual(["spec"]);
    expect(after.aida).toBe(true);
    expect(after.relicSkips).toEqual(["prophetstears"]);
    expect(after.paidSkips).toHaveLength(1);
    expect(after.tradeGoods).toBe(5);
    expect(autoSkips(after.tree[0], after).skips).toContain("spec");
    // But grants end, and a planet paid for the cost stays exhausted.
    expect(after.grantSkips).toEqual([]);
    expect(after.planets).toEqual({ spec: 2 });
    expect(after.compoundPlanets).toEqual({ spec: ["BIOTIC"] });
    expect(after.researched).toEqual(["first"]); // the strategy draft lists the replaced pick
  });

  it("an unused grant still ends with the first research", () => {
    const second = options({
      tree: [row({ id: "first" })],
      grantSkips: [{ value: "grant:leaders:carrina", label: "Doctor Carrina" }],
    });
    const after = afterFirstResearch(second, "first", { skips: [] });
    expect(after.grantSkips).toEqual([]);
  });

  it("Psychoarchaeology: a specialty planet spent on the first research stays usable", () => {
    const second = options({
      tree: [row({ id: "first" })],
      specialtyWithoutExhaust: true,
      planets: { spec: 2, paid: 3 },
      specialties: { spec: ["BIOTIC"], paid: ["WARFARE"] },
      specialtyOptions: { spec: [["BIOTIC"]], paid: [["WARFARE"]] },
      compoundPlanets: { spec: ["BIOTIC"], paid: ["WARFARE"] },
      symbolSources: {
        BIOTIC: [{ kind: "planet", id: "spec", name: "Spec", usable: true }],
        WARFARE: [{ kind: "planet", id: "paid", name: "Paid", usable: true }],
      },
    });
    const after = afterFirstResearch(second, "first", {
      skips: ["spec"],
      planets: ["paid"],
    });
    expect(Object.keys(after.specialties)).toEqual(["spec", "paid"]);
    expect(after.planets).toEqual({ spec: 2 }); // the paying planet is exhausted
    // ...so it cannot pay by specialty either (that needs a ready planet), Psycho or not.
    expect(after.compoundPlanets).toEqual({ spec: ["BIOTIC"] });
    expect(after.symbolSources.BIOTIC).toContainEqual({
      kind: "planet", id: "spec", name: "Spec", usable: true,
    });
    expect(after.symbolSources.WARFARE).toContainEqual({
      kind: "planet", id: "paid", name: "Paid", usable: true,
    });
  });
});

describe("Inheritance Systems (paid skip)", () => {
  it("skip paid: ignoruje wszystkie brakujące prerekwizyty", () => {
    const row = { missing: { BIOTIC: 2 } } as unknown as Parameters<typeof remainingAfter>[0];
    expect(remainingAfter(row, [], options({}))).toEqual({ BIOTIC: 2 });
    expect(remainingAfter(row, [paidSkipValue("is", ["a", "b"], 1)], options({}))).toEqual({});
    expect(paidSkipValue("is", [], 2)).toBe("paid:is||2");
  });
});

describe("Riftmeld (RULES.md 62.17)", () => {
  it("returning a captured unit ignores all prerequisites", () => {
    const skip = {
      value: "captured:p2", unit: "cruiser", count: 1, player: "p2", faction: "sol",
      color: "blue",
    };
    const tech = row({
      missing: { WARFARE: 2, BIOTIC: 1 }, status: "skippable", unitUpgrade: true,
      capturedSkips: [skip],
    });
    const opts = options({});
    const auto = autoSkips(tech, opts);
    expect(auto.skips).toEqual(["captured:p2"]);
    expect(totalMissing(remainingAfter(tech, auto.skips, opts))).toBe(0);
  });
});

describe("Multi-specialty planets (R_planets 4.1, R_technology 12.1)", () => {
  it("Olergodt (WARFARE + CYBERNETIC) covers both symbols of a two-prerequisite upgrade alone", () => {
    // PDS II: one CYBERNETIC and one WARFARE prerequisite.
    const pds2 = row({
      id: "pds2",
      color: null,
      unitUpgrade: true,
      prerequisites: ["CYBERNETIC", "WARFARE"],
      missing: { CYBERNETIC: 1, WARFARE: 1 },
      status: "skippable",
    });
    const opts = options({
      specialties: { olergodt: ["WARFARE", "CYBERNETIC"], tiamat: ["CYBERNETIC"] },
      specialtyOptions: {
        olergodt: [["WARFARE"], ["CYBERNETIC"]],
        tiamat: [["CYBERNETIC"]],
      },
      planets: { olergodt: 2, tiamat: 1 },
    });
    const auto = autoSkips(pds2, opts);
    expect(auto.skips).toEqual(["tiamat", "olergodt"]);
    expect(totalMissing(auto.left)).toBe(0);
    // The expensive planet alone is enough: one exhaustion, two symbols.
    const onlyOlergodt = autoSkips(pds2, {
      ...opts,
      specialties: { olergodt: ["WARFARE", "CYBERNETIC"] },
      specialtyOptions: { olergodt: [["WARFARE"], ["CYBERNETIC"]] },
    });
    expect(onlyOlergodt.skips).toEqual(["olergodt"]);
    expect(totalMissing(remainingAfter(pds2, ["olergodt"], opts))).toBe(0);
  });

  it("counts one symbol per specialty, not one per planet colour", () => {
    // Tiamat has CYBERNETIC twice: it covers two CYBERNETIC symbols, not one.
    const twice = row({ missing: { CYBERNETIC: 2 } });
    const opts = options({
      specialties: { tiamat: ["CYBERNETIC"] },
      specialtyOptions: { tiamat: [["CYBERNETIC"], ["CYBERNETIC"]] },
    });
    expect(autoSkips(twice, opts).skips).toEqual(["tiamat"]);
    expect(totalMissing(remainingAfter(twice, ["tiamat"], opts))).toBe(0);
  });

  it("a specialty with no missing colour of its own is wasted (either or both)", () => {
    const tech = row({ missing: { CYBERNETIC: 1 } });
    const opts = options({
      specialties: { olergodt: ["WARFARE", "CYBERNETIC"] },
      specialtyOptions: { olergodt: [["WARFARE"], ["CYBERNETIC"]] },
    });
    expect(totalMissing(remainingAfter(tech, ["olergodt"], opts))).toBe(0);
    // One WARFARE symbol only: the CYBERNETIC specialty cannot help and stays unused.
    const warfare = row({ missing: { WARFARE: 2 } });
    expect(remainingAfter(warfare, ["olergodt"], opts)).toEqual({ WARFARE: 1 });
  });

  it("synergy lets each specialty count as either colour of the pair", () => {
    const tech = row({ missing: { PROPULSION: 1, BIOTIC: 1 } });
    const opts = options({
      specialties: { olergodt: ["WARFARE", "CYBERNETIC"] },
      specialtyOptions: { olergodt: [["WARFARE", "PROPULSION"], ["CYBERNETIC", "BIOTIC"]] },
    });
    expect(totalMissing(remainingAfter(tech, ["olergodt"], opts))).toBe(0);
  });
});

describe("symbol sources", () => {
  it("an old payload without symbol_sources parses to an empty default", () => {
    expect(toResearchOptions({}).symbolSources).toEqual({});
    expect(toResearchOptions({ symbol_sources: null }).symbolSources).toEqual({});
  });

  it("without symbol_sources the owned technologies of the tree are the sources", () => {
    const parsed = toResearchOptions({
      tree: [row({ id: "dxa", name: "Dacxive Animators", status: "owned" })],
      owned_colors: { BIOTIC: 1 },
    });
    expect(parsed.symbolSources.BIOTIC).toEqual([
      { kind: "technology", id: "dxa", name: "Dacxive Animators" },
    ]);
    // Present but empty is respected: derivation only when the field is absent.
    expect(
      toResearchOptions({
        symbol_sources: {},
        tree: [row({ id: "dxa", name: "Dacxive Animators", status: "owned" })],
      }).symbolSources,
    ).toEqual({});
  });

  it("reads the passive relic and specialty-without-exhaust flags; absent means neither", () => {
    const parsed = toResearchOptions({
      passive_relic_skips: ["prophetstears"],
      specialty_without_exhaust: true,
    });
    expect(parsed.passiveRelicSkips).toEqual(["prophetstears"]);
    expect(parsed.specialtyWithoutExhaust).toBe(true);
    const old = toResearchOptions({});
    expect(old.passiveRelicSkips).toEqual([]);
    expect(old.specialtyWithoutExhaust).toBe(false);
  });

  it("reads the sources per colour from the view", () => {
    const parsed = toResearchOptions({
      symbol_sources: {
        BIOTIC: [
          { kind: "technology", id: "dxa", name: "Dacxive Animators" },
          { kind: "effect", id: "leaders:yincommander", name: "Brother Omar" },
          { kind: "planet", id: "faunus", name: "Faunus", usable: false },
        ],
      },
    });
    expect(parsed.symbolSources.BIOTIC).toEqual([
      { kind: "technology", id: "dxa", name: "Dacxive Animators" },
      { kind: "effect", id: "leaders:yincommander", name: "Brother Omar" },
      { kind: "planet", id: "faunus", name: "Faunus", usable: false },
    ]);
  });

  it("after the first research the new technology is a source and spent planets are not usable", () => {
    const second = options({
      tree: [row({ id: "first", color: "BIOTIC" })],
      specialties: { p1: ["BIOTIC"] },
      symbolSources: {
        BIOTIC: [{ kind: "planet", id: "p1", name: "P1", usable: true }],
      },
    });
    const after = afterFirstResearch(second, "first", { skips: ["p1"] });
    expect(after.symbolSources.BIOTIC).toContainEqual({
      kind: "technology",
      id: "first",
      name: "X",
    });
    expect(after.symbolSources.BIOTIC).toContainEqual({
      kind: "planet",
      id: "p1",
      name: "P1",
      usable: false,
    });
  });
});

describe("Propagation (RULES.md 62.24)", () => {
  it("the research view carries the Nekro's replacement flag", () => {
    expect(toResearchOptions({ propagation: true }).propagation).toBe(true);
    expect(toResearchOptions({}).propagation).toBe(false);
  });
});

describe("Deepwrought research helpers (RULES.md 62.26)", () => {
  it("reads the granted skip and the discount holders", () => {
    const options = toResearchOptions({
      grant_skips: [{ value: "grant:leaders:deepwroughtagent", label: "Doctor Carrina" }],
      cost_discounts: [{ player: "p1", faction: "deepwrought", name: "The Deepwrought Scholarate" }],
    });
    expect(options.grantSkips[0].label).toBe("Doctor Carrina");
    expect(options.costDiscounts[0].player).toBe("p1");
  });
});
