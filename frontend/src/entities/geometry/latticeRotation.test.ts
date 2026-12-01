import { describe, expect, it } from "vitest";
import {
  normalizeDegrees,
  rotateHexSide,
  rotatePoint,
  snapTurns,
} from "./latticeRotation";

describe("normalizeDegrees", () => {
  it("wraps into (-180, 180]", () => {
    expect(normalizeDegrees(0)).toBe(0);
    expect(normalizeDegrees(90)).toBe(90);
    expect(normalizeDegrees(180)).toBe(180);
    expect(normalizeDegrees(270)).toBe(-90);
    expect(normalizeDegrees(-270)).toBe(90);
    expect(normalizeDegrees(540)).toBe(180);
  });
});

describe("snapTurns", () => {
  it("snaps to the nearest whole 60° turn", () => {
    expect(snapTurns(0)).toBe(0);
    expect(snapTurns(25)).toBe(0);
    expect(snapTurns(35)).toBe(1);
    expect(snapTurns(60)).toBe(1);
    expect(snapTurns(115)).toBe(2);
    expect(snapTurns(150)).toBe(3);
    expect(snapTurns(210)).toBe(4);
    expect(snapTurns(320)).toBe(5);
  });

  it("wraps negative and full angles onto 0…5", () => {
    expect(snapTurns(-35)).toBe(5);
    expect(snapTurns(-90)).toBe(5);
    expect(snapTurns(-140)).toBe(4);
    expect(snapTurns(360)).toBe(0);
    expect(snapTurns(-180)).toBe(3);
  });
});

describe("rotateHexSide", () => {
  it("is the identity without turns", () => {
    for (let side = 0; side < 6; side++) {
      expect(rotateHexSide(side, 0)).toBe(side);
    }
  });

  it("moves a board direction to the screen edge it is painted on", () => {
    expect(rotateHexSide(0, 1)).toBe(1);
    expect(rotateHexSide(0, 2)).toBe(2);
    expect(rotateHexSide(5, 1)).toBe(0);
    expect(rotateHexSide(1, 5)).toBe(0);
    expect(rotateHexSide(2, 3)).toBe(5);
  });

  it("comes back to the same side after six turns", () => {
    for (let side = 0; side < 6; side++) {
      expect(rotateHexSide(side, 6)).toBe(side);
    }
  });
});

describe("rotatePoint", () => {
  it("turns clockwise around the pivot", () => {
    const rotated = rotatePoint({ x: 10, y: 0 }, { x: 0, y: 0 }, 90);
    expect(rotated.x).toBeCloseTo(0);
    expect(rotated.y).toBeCloseTo(10);
  });

  it("keeps the pivot in place", () => {
    const pivot = { x: 40, y: 70 };
    const rotated = rotatePoint(pivot, pivot, 123);
    expect(rotated.x).toBeCloseTo(pivot.x);
    expect(rotated.y).toBeCloseTo(pivot.y);
  });
});
