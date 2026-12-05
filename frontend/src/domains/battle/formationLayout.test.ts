import { beforeEach, describe, expect, it } from "vitest";
import { forgetFormationPlans, planFormation, shipSize } from "./formationLayout";

const fleet = (units: Record<string, number>) =>
  Object.entries(units).flatMap(([asyncId, n]) =>
    Array.from({ length: n }, (_, i) => ({ ship: { id: `${asyncId}-${i}`, asyncId } })),
  );

/** Free area of one fleet panel (without header and unit table). */
const FULL_HD = { width: 690, height: 690 };
const LAPTOP = { width: 455, height: 400 };

const FLEETS: [string, Record<string, number>][] = [
  ["1 unit", { cv: 1 }],
  ["4 units", { ca: 4 }],
  ["12 units", { ff: 6, dd: 2, cv: 2, dn: 2 }],
  ["30 units", { ff: 12, dd: 6, ca: 5, cv: 3, dn: 2, fs: 1, ws: 1 }],
  ["30 ground forces", { gf: 24, mf: 6 }],
];

describe("planFormation", () => {
  // The kept plans are module-wide: every test starts without them, so one test cannot answer
  // with another one's plan.
  beforeEach(forgetFormationPlans);

  it.each(FLEETS)("%s fit both screen sizes", (_, units) => {
    for (const box of [FULL_HD, LAPTOP]) {
      const plan = planFormation(fleet(units), box, (id) => (id === "fs" ? "flagship" : null));
      expect(plan.width).toBeLessThanOrEqual(box.width);
      expect(plan.height).toBeLessThanOrEqual(box.height);
      expect(plan.fit).toBeGreaterThan(0.3);
    }
  });

  it("ships are never larger than their own size, also in the smallest battle", () => {
    for (const [, units] of FLEETS) {
      for (const box of [FULL_HD, LAPTOP, { width: 1600, height: 1200 }]) {
        expect(planFormation(fleet(units), box).fit).toBeLessThanOrEqual(1);
      }
    }
    for (const [, units] of FLEETS.slice(0, 2)) {
      expect(planFormation(fleet(units), FULL_HD).fit).toBe(1);
    }
  });

  it("a small fleet fills the field with distance: wide gaps, loose places", () => {
    const plan = planFormation(fleet({ cv: 2, ff: 3 }), FULL_HD);
    expect(plan.rankGap).toBeGreaterThan(80);
    expect(plan.ranks.get(3)!.rowGap).toBeGreaterThan(60);
    expect(plan.ranks.get(3)!.loose.y).toBeGreaterThan(8);
  });

  it("lines further back are a little smaller, and the order of the types stays", () => {
    const plan = planFormation(fleet({ ff: 3, dd: 1, ca: 1, cv: 1, dn: 1, ws: 1 }), FULL_HD);
    const size = (id: string, no: number) => shipSize(id) * plan.ranks.get(no)!.depth;
    const sizes = [size("ff", 0), size("dd", 1), size("ca", 2), size("cv", 3), size("dn", 4), size("ws", 5)];
    expect(sizes).toEqual([...sizes].sort((a, b) => a - b));
    expect(plan.ranks.get(5)!.depth).toBeLessThan(plan.ranks.get(1)!.depth);
  });

  it("breaks a long rank into columns and drops name plates wider than the ships", () => {
    const infantry = planFormation(fleet({ gf: 24 }), LAPTOP).ranks.get(0)!;
    expect(infantry.layout).toBe("grid");
    expect(infantry.cols).toBeGreaterThan(1);
    expect(planFormation(fleet({ cv: 2 }), FULL_HD).labels).toBe(true);
    expect(planFormation(fleet(FLEETS[3][1]), LAPTOP).labels).toBe(false);
  });

  it("has a valid plan before the panel is measured and for an empty fleet", () => {
    const plan = planFormation(fleet({ ca: 3 }), null);
    expect(plan.fit).toBe(1);
    expect([...plan.ranks.values()][0]).toMatchObject({ layout: "column", cols: 1 });
    expect(planFormation([], FULL_HD).ranks.size).toBe(0);
  });

  it("a roll without losses does not plan the formation again", () => {
    const box = { width: 520, height: 560 };
    const before = planFormation(fleet({ ca: 20, dd: 5 }), box);
    // A new state read hands over a new array of new objects with the same ships, in the same order.
    const again = planFormation(fleet({ ca: 20, dd: 5 }), { ...box });
    expect(again).toBe(before);
    expect(again.ranks).toBe(before.ranks);
    // A loss, another box and another ship type do plan again.
    const after = planFormation(fleet({ ca: 19, dd: 5 }), box);
    expect(after).not.toBe(before);
    expect(planFormation(fleet({ ca: 20, dd: 5 }), { width: 521, height: 560 })).not.toBe(before);
    expect(planFormation(fleet({ ca: 20, dd: 5 }), box, () => "faction")).not.toBe(before);
    // and the kept plan still describes the same fleet
    expect(after.fit).toBeGreaterThan(0);
    expect(before.ranks.size).toBe(again.ranks.size);
  });

  it("keeps eight fleets at most, the one used longest ago goes first", () => {
    const box = { width: 690, height: 690 };
    const first = planFormation(fleet({ cv: 1 }), box);
    const second = planFormation(fleet({ cv: 2 }), box);
    for (let n = 3; n <= 8; n += 1) planFormation(fleet({ cv: n }), box);
    // Using a plan marks it as the one used now, so the ninth fleet pushes out the next oldest.
    expect(planFormation(fleet({ cv: 1 }), box)).toBe(first);
    planFormation(fleet({ cv: 9 }), box);
    expect(planFormation(fleet({ cv: 1 }), box)).toBe(first);
    expect(planFormation(fleet({ cv: 2 }), box)).not.toBe(second);
  });
});
