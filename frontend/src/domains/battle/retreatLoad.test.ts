import type { RetreatLoad } from "@/api/boardQueries";
import { fighterCargo, initialPicks, loadProblem, loadUsed } from "./retreatLoad";

const item = (baseType: string, count: number, fromZone = "space") => ({
  baseType,
  fromZone,
  zoneName: fromZone,
  count,
  cost: 1,
});

describe("Retreat cargo (RULES.md 39.5 O5)", () => {
  it("pre-loads the space area when all of it fits", () => {
    const load: RetreatLoad = {
      faction: "sol",
      capacity: 4,
      cargo: [item("fighter", 2), item("infantry", 3, "jord")],
    };
    const picks = initialPicks(load);
    expect(picks).toEqual({ "fighter@space": 2 });
    expect(loadProblem(load, picks)).toBeNull();
  });

  it("leaves a real choice to the player and requires a full hold", () => {
    const load: RetreatLoad = {
      faction: "sol",
      capacity: 2,
      cargo: [item("fighter", 2), item("infantry", 2)],
    };
    expect(initialPicks(load)).toEqual({});
    expect(loadProblem(load, {})).toMatch(/free capacity/);
    expect(loadProblem(load, { "infantry@space": 2 })).toBeNull();
    expect(loadProblem(load, { "infantry@space": 2, "fighter@space": 1 })).toMatch(/Too much/);
    expect(loadUsed(load, { "infantry@space": 2 })).toBe(2);
  });
});

describe("Retreat Fighter II (R_gravity_rift notes/8.1)", () => {
  it("declares the transported fighters as space cargo and nothing when none ride", () => {
    expect(fighterCargo(0)).toEqual([]);
    expect(fighterCargo(2)).toEqual([
      { baseType: "fighter", fromZone: "space", count: 2 },
    ]);
  });

  it("keeps Fighter IIs out of the cargo rows - they move on their own", () => {
    const load: RetreatLoad = {
      faction: "sol",
      capacity: 1,
      cargo: [item("infantry", 1)],
      fighterChoices: 3,
    };
    expect(initialPicks(load)).toEqual({ "infantry@space": 1 });
    expect(loadProblem(load, initialPicks(load))).toBeNull();
    expect(load.cargo.some((c) => c.baseType === "fighter")).toBe(false);
  });
});
