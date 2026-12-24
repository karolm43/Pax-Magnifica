import { describe, expect, it } from "vitest";
import { getRelicData } from "@/entities/lookup/relics";
import { getTechData } from "@/entities/lookup/tech";
import { anyColourEffects, tallySymbols } from "./symbolTally";
import { toResearchOptions } from "./techModel";

/** T-0878: the symbols of a colour (column heads) and the effects that fit any colour. */

const row = (over: object) => ({
  id: "x",
  name: "X",
  color: "BIOTIC",
  unitUpgrade: false,
  faction: null,
  baseUpgrade: null,
  prerequisites: ["BIOTIC"],
  missing: { BIOTIC: 1 },
  status: "skippable",
  ...over,
});

describe("tallySymbols", () => {
  const options = toResearchOptions({
    symbol_sources: {
      CYBERNETIC: [
        { kind: "technology", id: "st", name: "Sarween Tools" },
        { kind: "effect", id: "yincommander", name: "Brother Omar" },
        { kind: "planet", id: "semlore", name: "Sem-Lore", usable: true },
        { kind: "planet", id: "lazar", name: "Lazar", usable: false },
      ],
    },
  });

  it("counts technologies and effects as lasting, and usable planets only in the total", () => {
    const tally = tallySymbols(options, "CYBERNETIC");
    expect(tally.technologies.map((s) => s.id)).toEqual(["st"]);
    expect(tally.effects.map((s) => s.id)).toEqual(["yincommander"]);
    expect(tally.planets.map((s) => s.id)).toEqual(["semlore"]);
    expect(tally.lasting).toBe(2);
    expect(tally.total).toBe(3);
  });

  it("names an exhausted planet but leaves it out of both counts", () => {
    const only = toResearchOptions({
      symbol_sources: { CYBERNETIC: [{ kind: "planet", id: "lazar", name: "Lazar", usable: false }] },
    });
    const tally = tallySymbols(only, "CYBERNETIC");
    expect(tally.exhausted.map((s) => s.id)).toEqual(["lazar"]);
    expect(tally.planets).toEqual([]);
    expect(tally.lasting).toBe(0);
    expect(tally.total).toBe(0);
  });

  it("counts every specialty of a planet, each in its own colour", () => {
    const olergodt = { kind: "planet", id: "olergodt", name: "Olergodt", usable: true };
    const twice = toResearchOptions({
      symbol_sources: { CYBERNETIC: [olergodt], WARFARE: [olergodt], BIOTIC: [olergodt, olergodt] },
    });
    expect(tallySymbols(twice, "CYBERNETIC").total).toBe(1);
    expect(tallySymbols(twice, "WARFARE").total).toBe(1);
    expect(tallySymbols(twice, "BIOTIC").total).toBe(2);
  });

  it("is empty for a colour without sources", () => {
    expect(tallySymbols(options, "WARFARE")).toMatchObject({ lasting: 0, total: 0, exhausted: [] });
  });

});

describe("anyColourEffects", () => {
  it("is empty when no effect is ready", () => {
    expect(anyColourEffects(toResearchOptions({ tree: [row({})] }))).toEqual([]);
  });

  it("names every ready effect, its card and its limit", () => {
    const effects = anyColourEffects(
      toResearchOptions({
        tree: [row({ infantrySkip: true }), row({ id: "y", capturedSkips: [{ value: "captured:p2" }] })],
        relic_skips: ["prophetstears"],
        grant_skips: [{ value: "grant:leaders:carrina", label: "Doctor Carrina" }],
        aida: true,
        paid_skips: [{ card: "inheritance", name: "Inheritance Systems", cost: 2 }],
        infantry_skips: [{ value: "infantry:101|space", label: "Space" }],
      }),
    );
    expect(effects.map((e) => [e.name, e.card, e.limit])).toEqual([
      [getRelicData("prophetstears")!.name, { kind: "relic", id: "prophetstears" }, undefined],
      ["Doctor Carrina", { kind: "leader", id: "carrina" }, undefined],
      [getTechData("aida")!.name, { kind: "tech", id: "aida" }, "unit upgrades only"],
      ["Inheritance Systems", { kind: "tech", id: "inheritance" }, "all prerequisites, for 2 resources"],
      [
        "Brother Omar",
        { kind: "leader", id: "yincommander" },
        "only technologies of other players, for 1 infantry",
      ],
      ["Riftmeld", { kind: "ability", id: "riftmeld" }, "unit upgrades only, for 1 captured unit"],
    ]);
  });

  it("leaves out Brother Omar's infantry when no technology on the tree allows it", () => {
    const options = toResearchOptions({
      tree: [row({})],
      infantry_skips: [{ value: "infantry:101|space", label: "Space" }],
    });
    expect(anyColourEffects(options)).toEqual([]);
  });
});
