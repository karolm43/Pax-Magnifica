import { afterEach, describe, expect, it } from "vitest";
import {
  clientPointToLayoutPoint,
  clientRectToLayoutRect,
  clientToLayoutPx,
  getUiScale,
  layoutPointToClientPoint,
  layoutToClientPx,
  layoutViewportSize,
} from "./layoutViewport";

// T-0703 spike (Chromium): client px = layout px x zoom; layout px is what
// style/transform/scroll values use. Conversions pass the scale explicitly.
describe("layoutViewport conversions", () => {
  it("divides client px by the scale and multiplies back", () => {
    expect(clientToLayoutPx(300, 1.5)).toBe(200);
    expect(clientToLayoutPx(85, 0.85)).toBeCloseTo(100, 10);
    expect(layoutToClientPx(200, 1.5)).toBe(300);
    expect(layoutToClientPx(clientToLayoutPx(1234, 1.3333), 1.3333)).toBeCloseTo(1234, 6);
  });

  it("layout viewport at 2560x1440 with an explicit 4/3 zoom is 1920x1080", () => {
    const size = layoutViewportSize(4 / 3, { innerWidth: 2560, innerHeight: 1440 });
    expect(size.width).toBeCloseTo(1920, 6);
    expect(size.height).toBeCloseTo(1080, 6);
  });

  it("converts points both ways", () => {
    expect(clientPointToLayoutPoint({ x: 300, y: 150 }, 1.5)).toEqual({ x: 200, y: 100 });
    expect(layoutPointToClientPoint({ x: 200, y: 100 }, 1.5)).toEqual({ x: 300, y: 150 });
  });

  it("converts a bounding rect field by field", () => {
    const rect = clientRectToLayoutRect(
      { x: 133.3, y: 266.6, left: 133.3, top: 266.6, right: 399.9, bottom: 399.9, width: 266.6, height: 133.3 },
      1.333,
    );
    expect(rect.left).toBeCloseTo(100, 0);
    expect(rect.width).toBeCloseTo(200, 0);
    expect(rect.bottom).toBeCloseTo(300, 0);
  });
});

describe("getUiScale", () => {
  afterEach(() => {
    document.documentElement.style.removeProperty("--ui-scale");
  });

  it("is 1 before the hook applies anything", () => {
    expect(getUiScale()).toBe(1);
  });

  it("reads the --ui-scale custom property the hook sets", () => {
    document.documentElement.style.setProperty("--ui-scale", "1.3333");
    expect(getUiScale()).toBeCloseTo(1.3333, 10);
    expect(clientToLayoutPx(1333.3)).toBeCloseTo(1000, 1);
  });
});
