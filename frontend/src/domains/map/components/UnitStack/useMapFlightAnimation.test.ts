import { describe, expect, it } from "vitest";
import { buildFlightKeyframes } from "./useMapFlightAnimation";

describe("buildFlightKeyframes (history replays without a route)", () => {
  const fly = (angleDeg: number, rotateToTrajectory = true, parkRotationDeg = 0) => {
    const angle = (angleDeg * Math.PI) / 180;
    return buildFlightKeyframes({
      startX: 0,
      startY: 0,
      endX: 400 * Math.cos(angle),
      endY: 400 * Math.sin(angle),
      rotateToTrajectory,
      startRotationDeg: 0,
      parkRotationDeg,
    }).map((k) => Number(/rotate\((-?[\d.e-]+)deg\)/.exec(String(k.transform))?.[1]));
  };
  const swing = (values: number[]) => Math.max(...values) - Math.min(...values);

  it("turns by at most half a circle onto the course and to park, in any direction", () => {
    for (let angle = 0; angle < 360; angle += 15) {
      const rotations = fly(angle, true, 30);
      // Samples 0-4 = launch (18 %), 16-20 = landing (78 %).
      expect(swing(rotations.slice(0, 4))).toBeLessThanOrEqual(180.001);
      expect(swing(rotations.slice(16))).toBeLessThanOrEqual(180.001);
      expect(swing(rotations.slice(4, 16))).toBeLessThan(90);
      expect((((rotations.at(-1)! - 30) % 360) + 360.0001) % 360).toBeLessThan(0.01);
    }
  });

  it("keeps everything that is not a flying ship upright", () => {
    expect(fly(120, false, 30).every((rotation) => rotation === 0)).toBe(true);
  });
});
