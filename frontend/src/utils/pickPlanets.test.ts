import { describe, expect, it } from "vitest";
import { pickPayment, pickPlanets } from "./pickPlanets";

/** Best subset by walking ALL subsets: smallest surplus, then fewest planets, then lex ids. */
const brutePick = (values: Record<string, number>, need: number): string[] => {
  if (need <= 0) return [];
  const ids = Object.keys(values)
    .filter((id) => values[id] > 0)
    .sort();
  if (ids.reduce((sum, id) => sum + values[id], 0) < need) return ids;
  let best: string[] | undefined;
  for (let mask = 0; mask < 1 << ids.length; mask += 1) {
    const combo = ids.filter((_, i) => (mask >> i) & 1);
    const total = combo.reduce((sum, id) => sum + values[id], 0);
    if (total < need) continue;
    const key = [total - need, combo.length, combo.join(",")] as const;
    if (
      best === undefined ||
      key[0] <
        best.reduce((sum, id) => sum + values[id], 0) - need ||
      (key[0] === best.reduce((sum, id) => sum + values[id], 0) - need &&
        (key[1] < best.length ||
          (key[1] === best.length && key[2] < best.join(","))))
    ) {
      best = combo;
    }
  }
  return best ?? [];
};

describe("pickPlanets", () => {
  it("cost 4 from 3, 3, 2, 2, 1 loses nothing (never 3+3)", () => {
    const values: Record<string, number> = { a: 3, b: 3, c: 2, d: 2, e: 1 };
    const picked = pickPlanets(values, 4);
    expect(picked.reduce((sum, id) => sum + values[id], 0)).toBe(4);
    expect(picked).toEqual(["a", "e"]); // lexicographically smallest of the surplus-0 pairs
  });

  it("matches the all-subsets brute force on small sets", () => {
    const cases: [Record<string, number>, number][] = [
      [{ a: 3, b: 3, c: 2, d: 2, e: 1 }, 6],
      [{ a: 4, b: 2, c: 2, d: 1 }, 4], // fewer planets: "a" alone
      [{ b: 2, a: 2, c: 2 }, 4], // lexicographic tie: ("a", "b")
      [{ a: 0, b: 2, c: 1 }, 2], // a zero-value planet never helps
      [{ a: 0, b: 2, c: 1 }, 9], // cost above all planets together: all positive
      [{ a: 5 }, 0],
      [{}, 3],
      [{ a: 1, b: 1, c: 4, d: 3, e: 2, f: 2 }, 7],
      [{ x: 5, y: 5, z: 4, w: 4, v: 1 }, 8],
    ];
    for (const [values, need] of cases) {
      expect(pickPlanets(values, need)).toEqual(brutePick(values, need));
    }
  });

  it("stays exact with 20 planets", () => {
    const values: Record<string, number> = {};
    for (let i = 0; i < 20; i += 1)
      values[`p${String(i).padStart(2, "0")}`] = (i * 7) % 5;
    const picked = pickPlanets(values, 13);
    const total = picked.reduce((sum, id) => sum + values[id], 0);
    expect(total).toBe(13); // exact: an exact-13 subset exists among the 20 planets
    expect(picked.every((id) => values[id] > 0)).toBe(true);
  });
});

/** Best payment by walking ALL subsets: smallest TG count closing the gap, then least loss. */
const brutePayment = (
  values: Record<string, number>,
  need: number,
  tradeGoods: number,
  worth: number,
): { planets: string[]; tradeGoods: number } => {
  if (need <= 0) return { planets: [], tradeGoods: 0 };
  const ids = Object.keys(values)
    .filter((id) => values[id] > 0)
    .sort();
  const total = ids.reduce((sum, id) => sum + values[id], 0);
  const tgNeeded = total >= need ? 0 : Math.ceil((need - total) / worth);
  if (tgNeeded > tradeGoods) return { planets: ids, tradeGoods };
  let best: string[] | undefined;
  let bestKey: [number, number, string] | undefined;
  for (let mask = 0; mask < 1 << ids.length; mask += 1) {
    const combo = ids.filter((_, i) => (mask >> i) & 1);
    const paid =
      combo.reduce((sum, id) => sum + values[id], 0) + tgNeeded * worth;
    if (paid < need) continue;
    const key: [number, number, string] = [paid - need, combo.length, combo.join(",")];
    if (
      bestKey === undefined ||
      key[0] < bestKey[0] ||
      (key[0] === bestKey[0] &&
        (key[1] < bestKey[1] || (key[1] === bestKey[1] && key[2] < bestKey[2])))
    ) {
      best = combo;
      bestKey = key;
    }
  }
  return { planets: best ?? [], tradeGoods: tgNeeded };
};

describe("pickPayment", () => {
  it("Mirror Computing example: 5, 2, 1 against 9 pays 5+2 plus one trade good", () => {
    expect(pickPayment({ a: 5, b: 2, c: 1 }, 5, 9, 2)).toEqual({
      planets: ["a", "b"],
      tradeGoods: 1,
    });
  });

  it("matches the all-subsets brute force for trade goods worth 2", () => {
    const cases: [Record<string, number>, number, number][] = [
      [{ a: 5, b: 2, c: 1 }, 9, 5],
      [{ a: 5, b: 2, c: 1 }, 9, 0],
      [{ a: 5, b: 2, c: 1 }, 9, 1],
      [{ a: 3, b: 3, c: 2, d: 2, e: 1 }, 10, 3], // planets cover: no TG spent
      [{ a: 4, b: 1, c: 1 }, 8, 2],
      [{ a: 4, b: 1, c: 1, d: 0 }, 12, 1], // even all TG do not suffice
      [{ a: 0, b: 3 }, 2, 4],
    ];
    for (const [values, need, tradeGoods] of cases) {
      expect(pickPayment(values, tradeGoods, need, 2)).toEqual(
        brutePayment(values, need, tradeGoods, 2),
      );
    }
  });
});
