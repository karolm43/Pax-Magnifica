import { describe, expect, it } from "vitest";
import { planItems, type BattleSide, type BattleUnit } from "@/api/boardQueries";
import { autoMarks, expandShips, planFromMarks } from "./battleAssign";
import { NO_INTENT, reconcileShips } from "./shipIdentity";

const side = (unit: Partial<BattleUnit>): BattleSide => ({
  faction: "bastion",
  playerId: "p1",
  role: "attacker",
  units: [
    {
      baseType: "dreadnought",
      asyncId: "dn",
      name: "Dreadnought",
      count: 4,
      damaged: 0,
      hitsOn: 5,
      baseHitsOn: 5,
      modifier: 0,
      dicePerUnit: 1,
      totalDice: 4,
      expectedHits: 0,
      sustain: false,
      sustainable: 0,
      afbHitsOn: null,
      afbDice: 0,
      ...unit,
    },
  ],
  unitCount: 4,
  totalDice: 4,
  expectedHits: 0,
  hp: 4,
});

const states = (s: BattleSide) =>
  expandShips(s).map((x) => `${x.damaged ? "d" : "-"}${x.galvanized ? "g" : "-"}`);

describe("galvanized ships in the hit assignment (RULES.md 62.27)", () => {
  it("shows all four states as separate ships", () => {
    expect(states(side({ damaged: 2, galvanized: 2, galvanizedDamaged: 1 }))).toEqual([
      "dg",
      "d-",
      "-g",
      "--",
    ]);
  });

  it("sends which of the clicked ships are galvanized - also when none is", () => {
    const ships = expandShips(side({ galvanized: 1 }));
    const token = planFromMarks(ships, { [ships[0].id]: "destroy" });
    expect(planItems(token, "destroy")).toEqual([
      { baseType: "dreadnought", count: 1, galvanized: 1 },
    ]);
    const plain = planFromMarks(ships, { [ships[1].id]: "destroy" });
    expect(planItems(plain, "destroy")).toEqual([
      { baseType: "dreadnought", count: 1, galvanized: 0 },
    ]);
    // Games without galvanized ships send exactly what they did before.
    const none = expandShips(side({}));
    expect(planFromMarks(none, { [none[0].id]: "destroy" })).not.toHaveProperty("galvanized");
  });

  it("Auto destroys galvanized ships last", () => {
    const ships = expandShips(side({ galvanized: 1 }));
    expect(Object.keys(autoMarks(ships, 3))).not.toContain(ships[0].id);
    expect(Object.keys(autoMarks(ships, 4))).toContain(ships[0].id);
  });

  it("a ship keeps its token; galvanizing a ship does not replace it", () => {
    const before = expandShips(side({}));
    const after = reconcileShips(before, expandShips(side({ galvanized: 1 })), NO_INTENT);
    expect(after.map((s) => s.id)).toEqual(before.map((s) => s.id));
    expect(after.filter((s) => s.galvanized)).toHaveLength(1);
    const tokenId = after.find((s) => s.galvanized)!.id;
    // A ship without a token is lost: the galvanized one stays the same ship.
    const fewer = reconcileShips(after, expandShips(side({ count: 3, galvanized: 1 })), NO_INTENT);
    expect(fewer.find((s) => s.galvanized)?.id).toBe(tokenId);
    // The galvanized one is lost: it is the ship that disappears.
    const gone = reconcileShips(after, expandShips(side({ count: 3 })), NO_INTENT);
    expect(gone.some((s) => s.id === tokenId)).toBe(false);
  });
});
