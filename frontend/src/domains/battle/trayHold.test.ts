import { describe, expect, it } from "vitest";
import { CROWDED_DICE, diceLandMs, trayHoldMs, volleyStartMs } from "./diceRoll";

describe("trayHoldMs", () => {
  it("clears a crowded table exactly when the volley starts", () => {
    expect(trayHoldMs(diceLandMs(33, 20), 53, true)).toBe(volleyStartMs(33, 20));
  });

  it("keeps a few dice on the table during the first shots", () => {
    const hold = trayHoldMs(diceLandMs(5, 2), 7, true);
    expect(hold).toBeGreaterThan(volleyStartMs(5, 2));
    expect(trayHoldMs(1000, CROWDED_DICE, true)).toBe(trayHoldMs(1000, 1, true));
  });

  it("does not shorten rolls without a volley", () => {
    expect(trayHoldMs(1000, 40, false)).toBe(trayHoldMs(1000, 2, false));
  });
});
