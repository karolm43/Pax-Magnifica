import { NEUTRAL_KEY, decidesForNeutral, hitDecider } from "./hitDecider";

describe("Neutral hit assignment (R_neutral_units notes/10.1)", () => {
  it("keeps the owner as the decider of their own units", () => {
    expect(hitDecider("sol", "hacan")).toBe("sol");
    expect(decidesForNeutral("sol", "sol")).toBe(false);
  });

  it("hands the neutral units to the Speaker", () => {
    expect(hitDecider(NEUTRAL_KEY, "hacan")).toBe("hacan");
    expect(decidesForNeutral(NEUTRAL_KEY, "hacan")).toBe(true);
  });

  it("falls back to the neutral key when no Speaker is set yet", () => {
    expect(hitDecider(NEUTRAL_KEY, null)).toBe(NEUTRAL_KEY);
    expect(decidesForNeutral(NEUTRAL_KEY, NEUTRAL_KEY)).toBe(false);
  });
});
