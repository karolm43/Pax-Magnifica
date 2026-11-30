import { describe, expect, it } from "vitest";
import {
  baseTypeOf,
  galvanizedRange,
  galvanizedValue,
  mergeGalvanized,
  splitGalvanized,
} from "./galvanized";

describe("galvanized units of one type (RULES.md 62.27)", () => {
  it("splits only groups with galvanized units and keeps the damage with its units", () => {
    const plain = { baseType: "carrier", name: "Carrier", count: 2, damaged: 0, galvanized: 0, galvanizedDamaged: 0 };
    const mixed = {
      baseType: "dreadnought",
      name: "Dreadnought",
      count: 4,
      damaged: 2,
      galvanized: 2,
      galvanizedDamaged: 1,
    };
    const rows = splitGalvanized([plain, mixed]);
    expect(rows[0]).toBe(plain);
    expect(rows.slice(1).map((r) => [r.baseType, r.name, r.count, r.damaged])).toEqual([
      ["dreadnought", "Dreadnought", 2, 1],
      ["dreadnought+galvanized", "Dreadnought (galvanized)", 2, 1],
    ]);
    expect(splitGalvanized([{ ...mixed, galvanized: 4 }])).toHaveLength(1);
  });

  it("joins the rows into one request item per type", () => {
    expect(mergeGalvanized({ cruiser: 1, "cruiser+galvanized": 2, carrier: 1, mech: 0 })).toEqual([
      { baseType: "cruiser", count: 3, galvanized: 2 },
      { baseType: "carrier", count: 1, galvanized: 0 },
    ]);
    expect(baseTypeOf("cruiser+galvanized")).toBe("cruiser");
  });

  it("asks only when the split is a real choice", () => {
    expect(galvanizedRange(3, 1, 1)).toEqual({ min: 0, max: 1 });
    expect(galvanizedRange(3, 1, 3)).toEqual({ min: 1, max: 1 }); // the whole group moves
    expect(galvanizedRange(3, 0, 2)).toEqual({ min: 0, max: 0 });
    expect(galvanizedValue({ min: 1, max: 2 }, undefined)).toBe(1);
    expect(galvanizedValue({ min: 0, max: 1 }, 5)).toBe(1);
  });
});
