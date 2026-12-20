import { describe, expect, it } from "vitest";
import { MIN_HOVER_SCALE, placeHoverCard, type Box } from "./hoverPlacement";

const viewport = { width: 1600, height: 900 };
const card = { width: 380, height: 400 };
// Battle field like the real grid: left fleet | 12 px | centre column | 12 px | right fleet.
const leftFleet: Box = { left: 20, top: 80, right: 588, bottom: 880 };
const rightFleet: Box = { left: 1012, top: 80, right: 1580, bottom: 880 };
// Free space under the centre column (dice and buttons end at y = 420).
const slot: Box = { left: 600, top: 420, right: 1000, bottom: 880 };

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
  it("puts the card in one fixed place under the centre column, for either fleet", () => {
    const left = placeHoverCard({ slot, avoid: leftFleet, viewport, card, side: "left" });
    const right = placeHoverCard({ slot, avoid: rightFleet, viewport, card, side: "right" });
    expect(left).toEqual(right);
    expect(left.top).toBeGreaterThanOrEqual(slot.top);
    const box = boxOf(left);
    expect(box.left).toBeGreaterThanOrEqual(slot.left);
    expect(box.right).toBeLessThanOrEqual(slot.right);
    expect(box.bottom).toBeLessThanOrEqual(slot.bottom);
    expect(left.scale).toBe(1);
    expect(overlaps(box, leftFleet)).toBe(false);
    expect(overlaps(box, rightFleet)).toBe(false);
  });

  it("keeps the same centre and top for units with a different card size", () => {
    const other = { width: 340, height: 300 };
    const a = placeHoverCard({ slot, avoid: leftFleet, viewport, card, side: "left" });
    const b = placeHoverCard({ slot, avoid: leftFleet, viewport, card: other, side: "left" });
    expect(b.top).toBe(a.top);
    expect(b.left + other.width / 2).toBe(a.left + card.width / 2);
  });

  it("decision: a tall centre column leaves no room, so the card goes beside the fleet unshrunk", () => {
    // Never shrunk in the slot: a transform would take its 12 px text below the floor.
    const short = { ...slot, top: 600 };
    const place = placeHoverCard({ slot: short, avoid: leftFleet, viewport, card, side: "left" });
    expect(place.scale).toBe(1);
    expect(overlaps(boxOf(place), leftFleet)).toBe(false);
    expect(place.left).toBeGreaterThanOrEqual(leftFleet.right);
    expect(place.top).toBe(leftFleet.top);
  });

  it("mirrors beside the right fleet without a slot", () => {
    const place = placeHoverCard({ avoid: rightFleet, viewport, card, side: "right" });
    expect(overlaps(boxOf(place), rightFleet)).toBe(false);
    expect(place.left + card.width).toBeLessThanOrEqual(rightFleet.left);
  });

  it("prefers the outer side when it has room", () => {
    const avoid = { left: 500, top: 80, right: 900, bottom: 880 };
    const place = placeHoverCard({ avoid, viewport, card, side: "left" });
    expect(place.left + card.width).toBeLessThanOrEqual(avoid.left);
  });

  it("stays on screen vertically", () => {
    const avoid = { left: 20, top: 850, right: 620, bottom: 890 };
    const place = placeHoverCard({ avoid, viewport, card, side: "left" });
    expect(place.top + card.height * place.scale).toBeLessThanOrEqual(viewport.height);
  });

  it("shrinks when no side has room for the full card", () => {
    const small = { width: 900, height: 600 };
    const avoid = { left: 10, top: 10, right: 640, bottom: 590 };
    const place = placeHoverCard({ avoid, viewport: small, card, side: "left" });
    expect(place.scale).toBeLessThan(1);
    expect(place.scale).toBeGreaterThanOrEqual(MIN_HOVER_SCALE);
    expect(overlaps(boxOf(place), avoid)).toBe(false);
  });
});
