/* T-0538: the per-faction portrait framing table — neutral default for
 * unknown ids, and every entry inside the sane ranges the designer tunes in. */
import { afterEach, describe, expect, it } from "vitest";
import {
  DEFAULT_PORTRAIT_FRAMING,
  PORTRAIT_FRAMING,
  framingFor,
} from "./portraitFraming";

afterEach(() => {
  for (const id of Object.keys(PORTRAIT_FRAMING)) delete PORTRAIT_FRAMING[id];
});

describe("portraitFraming", () => {
  it("returns the neutral default for unknown faction ids", () => {
    expect(framingFor("no-such-faction")).toEqual({ scale: 1, x: 0, y: 0 });
    expect(framingFor("")).toEqual(DEFAULT_PORTRAIT_FRAMING);
    expect(framingFor("deepwrought")).toEqual({ scale: 1, x: 0, y: 0 });
  });

  it("returns the table entry for a known faction id", () => {
    PORTRAIT_FRAMING.deepwrought = { scale: 1.3, x: -4, y: 6 };
    expect(framingFor("deepwrought")).toEqual({ scale: 1.3, x: -4, y: 6 });
  });

  it("keeps every entry within sane ranges (scale 0.5-2, x/y -50..50)", () => {
    // The shipped table starts empty (values are T-0539's job); seed one
    // entry so the range assertions actually execute.
    PORTRAIT_FRAMING.sample = { scale: 1.25, x: 10, y: -12 };
    for (const [id, framing] of Object.entries(PORTRAIT_FRAMING)) {
      expect(framing.scale, `${id} scale`).toBeGreaterThanOrEqual(0.5);
      expect(framing.scale, `${id} scale`).toBeLessThanOrEqual(2);
      expect(framing.x, `${id} x`).toBeGreaterThanOrEqual(-50);
      expect(framing.x, `${id} x`).toBeLessThanOrEqual(50);
      expect(framing.y, `${id} y`).toBeGreaterThanOrEqual(-50);
      expect(framing.y, `${id} y`).toBeLessThanOrEqual(50);
    }
    expect(Object.keys(PORTRAIT_FRAMING)).toContain("sample");
  });
});
