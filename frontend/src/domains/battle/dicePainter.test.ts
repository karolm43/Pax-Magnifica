import { describe, expect, it } from "vitest";
import { dieState, planDice, DIE_MS } from "./diceRoll";
import { dieMatrix, glowAt, projectDie } from "./dicePainter";
import { faceOf } from "./dieGeometry";
import { easeOut, puffAt, puffsOf } from "./BattleSmoke";

const REST = { x: 0, y: 0, z: 0, rx: 0, ry: 0, rz: 0 };
const area = (points: [number, number][]) =>
  points.reduce((sum, [x, y], i) => {
    const [nx, ny] = points[(i + 1) % points.length];
    return sum + x * ny - nx * y;
  }, 0) / 2;

describe("dicePainter", () => {
  it("a die at rest shows its value in front, upright and largest", () => {
    for (let value = 1; value <= 10; value += 1) {
      const faces = projectDie(dieMatrix(REST, faceOf(value)));
      const size = (f: (typeof faces)[number]) => Math.abs(area(f.outer));
      const front = [...faces].sort((a, b) => size(b) - size(a))[0];
      expect(front.face.value).toBe(value);
      // Flat towards the viewer: the number is neither turned nor sheared.
      expect(front.map.b).toBeCloseTo(0, 3);
      expect(front.map.c).toBeCloseTo(0, 3);
      expect(front.map.a).toBeGreaterThan(0.9);
      expect(front.map.d).toBeCloseTo(front.map.a, 3);
    }
  });

  it("the engine's value lands on top at the end of every throw", () => {
    const dice = planDice({
      left: [{ dice: [1, 5, 10, 7], modifier: 0, hitsOn: 7 }],
      right: [{ dice: [2, 9], modifier: 0, hitsOn: 7 }],
      width: 1600,
      height: 800,
      seed: 5,
      fromPool: false,
      pool: { left: 0, right: 0 },
    });
    for (const die of dice) {
      const pose = dieState(die, DIE_MS);
      const faces = projectDie(dieMatrix(pose, faceOf(die.value)));
      const front = [...faces].sort((a, b) => Math.abs(area(b.outer)) - Math.abs(area(a.outer)))[0];
      expect(front.face.value).toBe(die.value);
    }
  });

  it("draws only the faces turned to the viewer, as one closed solid", () => {
    for (let i = 0; i < 60; i += 1) {
      const faces = projectDie(dieMatrix({ ...REST, rx: i * 0.7, ry: i * 1.3, rz: i * 0.4 }, 0));
      expect(faces.length).toBeGreaterThanOrEqual(3);
      expect(faces.length).toBeLessThanOrEqual(7);
      for (const f of faces) {
        expect(f.light).toBeGreaterThanOrEqual(0.5);
        expect(f.light).toBeLessThanOrEqual(1.25);
        expect(Math.abs(area(f.inner))).toBeLessThan(Math.abs(area(f.outer)));
      }
    }
  });

  it("the glow of a hit fades in and breathes", () => {
    expect(glowAt(0).alpha).toBe(0);
    expect(glowAt(1800)).toEqual({ alpha: 1, scale: 1 });
    expect(glowAt(2700).alpha).toBeCloseTo(0.75, 5);
    expect(glowAt(2700).scale).toBeCloseTo(1.12, 5);
  });
});

describe("missile smoke", () => {
  const trail = { from: { x: 0, y: 0 }, bend: { x: 300, y: -200 }, to: { x: 600, y: 0 }, delayMs: 500 };

  it("leaves puffs on the curve, evenly and in step with the missile", () => {
    const puffs = puffsOf(trail, 1300);
    expect(puffs).toHaveLength(14);
    const gaps = puffs.slice(1).map((p, i) => Math.hypot(p.x - puffs[i].x, p.y - puffs[i].y));
    expect(Math.max(...gaps) - Math.min(...gaps)).toBeLessThan(1);
    expect(puffs[0].t).toBeGreaterThan(500);
    expect(puffs.at(-1)!.t).toBeLessThan(1800);
    expect(Math.min(...puffs.map((p) => p.y))).toBeGreaterThan(-101);
  });

  it("a puff grows and fades away", () => {
    expect(puffAt(0)).toEqual({ alpha: 0, scale: 0.4 });
    expect(puffAt(0.12).alpha).toBeCloseTo(0.85, 3);
    expect(puffAt(1).alpha).toBeCloseTo(0, 5);
    expect(puffAt(1).scale).toBeCloseTo(2.8, 5);
    expect(easeOut(0.5)).toBeGreaterThan(0.6);
  });
});