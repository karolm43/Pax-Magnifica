import { describe, expect, it } from "vitest";
import { TILE_HEIGHT, TILE_WIDTH } from "@/entities/geometry/tilePositioning";
import {
  boardCenter,
  boardTransform,
  normalizeDegrees,
  rotatePoint,
  rotatedBounds,
  rotationAngleToSide,
  rotationTranslate,
  seatAnchorFromTiles,
} from "./boardRotation";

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

describe("rotationAngleToSide", () => {
  const center = { x: 0, y: 0 };

  it("leaves a seat that already sits above the centre alone", () => {
    expect(rotationAngleToSide(center, { x: 0, y: -100 }, "top")).toBeCloseTo(0);
    expect(rotationAngleToSide(center, { x: 0, y: 100 }, "bottom")).toBeCloseTo(0);
  });

  it("turns a seat on the right to the top and to the bottom", () => {
    expect(rotationAngleToSide(center, { x: 100, y: 0 }, "top")).toBeCloseTo(-90);
    expect(rotationAngleToSide(center, { x: 100, y: 0 }, "bottom")).toBeCloseTo(90);
  });

  it("turns a seat below the centre all the way up", () => {
    expect(Math.abs(rotationAngleToSide(center, { x: 0, y: 100 }, "top"))).toBe(180);
  });
});

describe("seatAnchorFromTiles", () => {
  it("averages the centres of a stat area's hexes", () => {
    const anchor = seatAnchorFromTiles([
      { x: 0, y: 0 },
      { x: 200, y: 0 },
      { x: 100, y: 200 },
    ]);
    expect(anchor).not.toBeNull();
    expect(anchor?.x).toBeCloseTo((0 + 200 + 100) / 3 + TILE_WIDTH / 2);
    expect(anchor?.y).toBeCloseTo(200 / 3 + TILE_HEIGHT / 2);
  });

  it("has no anchor without stat tiles", () => {
    expect(seatAnchorFromTiles([])).toBeNull();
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

describe("boardTransform", () => {
  it("maps every point to zoom * (center + R * (p - center))", () => {
    const center = { x: 300, y: 200 };
    const zoom = 0.4;
    const angle = 60;
    const translate = rotationTranslate(center, angle, zoom);

    for (const point of [
      { x: 0, y: 0 },
      { x: 300, y: 200 },
      { x: 100, y: 700 },
    ]) {
      const clockwise = rotatePoint(point, center, angle);
      const expected = {
        x: zoom * clockwise.x,
        y: zoom * clockwise.y,
      };
      const actual = {
        x: translate.x + zoom * rotatePoint(point, { x: 0, y: 0 }, angle).x,
        y: translate.y + zoom * rotatePoint(point, { x: 0, y: 0 }, angle).y,
      };
      expect(actual.x).toBeCloseTo(expected.x);
      expect(actual.y).toBeCloseTo(expected.y);
    }
  });

  it("renders a CSS transform that keeps the scale", () => {
    expect(boardTransform({ x: 10, y: 20 }, 30, 0.5)).toContain("rotate(30deg)");
    expect(boardTransform({ x: 10, y: 20 }, 30, 0.5)).toContain("scale(0.5)");
  });
});

describe("rotatedBounds", () => {
  const bounds = { left: 100, right: 500, top: 100, bottom: 300 };

  it("is the original box when nothing is rotated", () => {
    expect(rotatedBounds(bounds, boardCenter(bounds), 0)).toEqual(bounds);
  });

  it("covers every rotated corner", () => {
    const center = boardCenter(bounds);
    const angle = 45;
    const rotated = rotatedBounds(bounds, center, angle);
    const corners = [
      { x: bounds.left, y: bounds.top },
      { x: bounds.right, y: bounds.top },
      { x: bounds.right, y: bounds.bottom },
      { x: bounds.left, y: bounds.bottom },
    ];
    for (const corner of corners) {
      const point = rotatePoint(corner, center, angle);
      expect(point.x).toBeGreaterThanOrEqual(rotated.left - 1e-6);
      expect(point.x).toBeLessThanOrEqual(rotated.right + 1e-6);
      expect(point.y).toBeGreaterThanOrEqual(rotated.top - 1e-6);
      expect(point.y).toBeLessThanOrEqual(rotated.bottom + 1e-6);
    }
    expect(rotated.right - rotated.left).toBeGreaterThan(
      bounds.right - bounds.left,
    );
  });
});
