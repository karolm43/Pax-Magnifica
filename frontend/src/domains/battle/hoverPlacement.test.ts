import { describe, expect, it } from "vitest";
import { MIN_HOVER_SCALE, placeHoverCard, type Box } from "./hoverPlacement";

const viewport = { width: 1600, height: 900 };
const card = { width: 380, height: 400 };
// Battle field: left fleet | centre column | right fleet.
const leftFleet: Box = { left: 20, top: 80, right: 620, bottom: 880 };
const rightFleet: Box = { left: 980, top: 80, right: 1580, bottom: 880 };
const ship: Box = { left: 400, top: 300, right: 480, bottom: 380 };

const overlaps = (a: Box, b: Box) =>
  a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom;

function boxOf(p: { left: number; top: number; scale: number }): Box {
  return {
    left: p.left,
    top: p.top,
    right: p.left + card.width * p.scale,
    bottom: p.top + card.height * p.scale,
  };
}

describe("placeHoverCard", () => {
  it("never covers the hovered fleet (left fleet: beside its inner edge)", () => {
    const place = placeHoverCard({ anchor: ship, avoid: leftFleet, viewport, card, side: "left" });
    expect(place.scale).toBe(1);
    expect(overlaps(boxOf(place), leftFleet)).toBe(false);
    expect(place.left).toBeGreaterThanOrEqual(leftFleet.right);
  });

  it("mirrors for the right fleet", () => {
    const anchor = { left: 1100, top: 300, right: 1180, bottom: 380 };
    const place = placeHoverCard({ anchor, avoid: rightFleet, viewport, card, side: "right" });
    expect(overlaps(boxOf(place), rightFleet)).toBe(false);
    expect(place.left + card.width).toBeLessThanOrEqual(rightFleet.left);
  });

  it("prefers the outer side when it has room", () => {
    const avoid = { left: 500, top: 80, right: 900, bottom: 880 };
    const place = placeHoverCard({ anchor: ship, avoid, viewport, card, side: "left" });
    expect(place.left + card.width).toBeLessThanOrEqual(avoid.left);
  });

  it("stays on screen vertically", () => {
    const anchor = { left: 400, top: 850, right: 480, bottom: 890 };
    const place = placeHoverCard({ anchor, avoid: leftFleet, viewport, card, side: "left" });
    expect(place.top + card.height * place.scale).toBeLessThanOrEqual(viewport.height);
  });

  it("shrinks when no side has room for the full card", () => {
    const small = { width: 900, height: 600 };
    const avoid = { left: 10, top: 10, right: 640, bottom: 590 };
    const place = placeHoverCard({ anchor: ship, avoid, viewport: small, card, side: "left" });
    expect(place.scale).toBeLessThan(1);
    expect(place.scale).toBeGreaterThanOrEqual(MIN_HOVER_SCALE);
    expect(overlaps(boxOf(place), avoid)).toBe(false);
  });
});
