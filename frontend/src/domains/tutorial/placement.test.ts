import { describe, expect, it } from "vitest";
import { MARGIN, joinTouching, outside, overlap, placeCallout, ringBox, type Box } from "./placement";

const viewport = { width: 1366, height: 768 };
const size = { width: 340, height: 200 };
const at = (place: { left: number; top: number }): Box => ({ ...size, left: place.left, top: place.top });

describe("ringBox", () => {
  it("pads the ring and clips it to the viewport; off screen = null", () => {
    expect(ringBox({ top: 100, left: 100, width: 50, height: 50 }, viewport)).toEqual({
      top: 94,
      left: 94,
      width: 62,
      height: 62,
    });
    expect(ringBox({ top: 700, left: -100, width: 2000, height: 400 }, viewport)).toEqual({
      top: 694,
      left: 0,
      width: 1366,
      height: 74,
    });
    expect(ringBox({ top: 900, left: 0, width: 100, height: 100 }, viewport)).toBeNull();
  });
});

describe("joinTouching", () => {
  it("makes one box of a fan of cards and leaves distant targets alone", () => {
    const card = (left: number): Box => ({ left, top: 400, width: 120, height: 200 });
    expect(joinTouching([card(100), card(200), card(310), card(900)])).toEqual([
      { left: 100, top: 400, width: 330, height: 200, joined: true },
      { left: 900, top: 400, width: 120, height: 200, joined: false },
    ]);
  });
});

describe("outside", () => {
  it("tells a target its own panel scrolled away from one that is still (partly) on screen", () => {
    const panel = { left: 300, top: 100, width: 600, height: 300 };
    // Below the panel's bottom edge: the ring would land on the hand dock.
    expect(outside({ left: 350, top: 420, width: 200, height: 80 }, panel)).toBe(true);
    // Half in view at the bottom: still clickable, so it keeps its ring.
    expect(outside({ left: 350, top: 360, width: 200, height: 80 }, panel)).toBe(false);
    expect(outside({ left: 0, top: 200, width: 100, height: 40 }, panel)).toBe(true);
  });
});

describe("placeCallout", () => {
  it("never covers a target and stays on screen, wherever the target is", () => {
    for (let left = 0; left <= 1300; left += 130) {
      for (let top = 0; top <= 720; top += 90) {
        const ring = { left, top, width: 60, height: 40 };
        const box = at(placeCallout([ring], size, viewport));
        expect(overlap(box, ring)).toBe(0);
        expect(box.left).toBeGreaterThanOrEqual(MARGIN);
        expect(box.top).toBeGreaterThanOrEqual(MARGIN);
        expect(box.left + box.width).toBeLessThanOrEqual(viewport.width - MARGIN);
        expect(box.top + box.height).toBeLessThanOrEqual(viewport.height - MARGIN);
      }
    }
  });

  it("keeps clear of every target, the prompt and the hand", () => {
    const rings = [
      { left: 500, top: 300, width: 80, height: 80 },
      { left: 700, top: 300, width: 80, height: 80 },
    ];
    const prompt = { left: 450, top: 20, width: 460, height: 260 };
    const hand = { left: 400, top: 660, width: 570, height: 108 };
    const place = placeCallout(rings, size, viewport, { keep: [prompt, hand], avoid: [] });
    expect(place.clear).toBe(true);
    for (const other of [...rings, prompt, hand]) expect(overlap(at(place), other)).toBe(0);
    expect(place.pointer).not.toBeNull();
  });

  it("says when there is no room, so that the callout can fold", () => {
    const everywhere = { left: 0, top: 60, width: 1366, height: 708 };
    const target = { left: 600, top: 300, width: 80, height: 40 };
    const around = { keep: [everywhere], avoid: [] };
    expect(placeCallout([target], size, viewport, around).clear).toBe(false);
    expect(placeCallout([target], { width: 340, height: 40 }, viewport, around).clear).toBe(true);
  });

  it("stays where it is while that place is free", () => {
    const ring = { left: 600, top: 300, width: 80, height: 40 };
    const before = placeCallout([ring], size, viewport);
    const moved = { ...ring, left: 610 };
    expect(placeCallout([moved], size, viewport, undefined, before)).toMatchObject({
      left: before.left,
      top: before.top,
    });
  });

  it("without a target it has no pointer", () => {
    expect(placeCallout([], size, viewport).pointer).toBeNull();
  });
});
