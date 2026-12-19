import { describe, expect, it } from "vitest";
import { clampDragDelta, layoutDragDelta } from "./keepOnScreen";

/*
 * T-0741: the decision window drag was dead in a real browser because `clampDragDelta`
 * spread its DOMRect argument (`{ ...rect }`): prototype getters are not own properties, so
 * the spread dropped left/top/right/bottom and the delta came back NaN. A real DOMRect must
 * stay finite and correct.
 */
describe("clampDragDelta (T-0741)", () => {
  it("accepts a real DOMRect with its edges on the prototype", () => {
    const rect = new DOMRect(100, 50, 300, 200); // right 400, bottom 250
    expect(clampDragDelta(rect, 120, 80)).toEqual({ dx: 120, dy: 80 });
    expect(clampDragDelta(rect, 0, 0)).toEqual({ dx: 0, dy: 0 });
  });

  it("clamps a huge drag so the whole window stays inside the viewport (finite)", () => {
    const rect = new DOMRect(100, 50, 300, 200);
    const delta = clampDragDelta(rect, 5000, 5000);
    expect(Number.isFinite(delta.dx)).toBe(true);
    expect(Number.isFinite(delta.dy)).toBe(true);
    expect(delta).toEqual({
      dx: window.innerWidth - 4 - 400,
      dy: window.innerHeight - 4 - 250,
    });
    const back = clampDragDelta(rect, -5000, -5000);
    expect(back).toEqual({ dx: 4 - 100, dy: 4 - 50 });
  });

  it("converts a cursor delta to layout px through the UI scale", () => {
    document.documentElement.style.setProperty("--ui-scale", "2");
    try {
      expect(layoutDragDelta(200, 100)).toEqual({ dx: 100, dy: 50 });
    } finally {
      document.documentElement.style.removeProperty("--ui-scale");
    }
  });
});
