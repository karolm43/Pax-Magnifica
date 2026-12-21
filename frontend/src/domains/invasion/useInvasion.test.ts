import { describe, expect, it } from "vitest";
import { isSimpleTacticalInvasion } from "./useInvasion";

const active = { system: "101", phase: "COMMIT" };

describe("isSimpleTacticalInvasion (T-0857)", () => {
  it("is true only for an active tactical invasion with a simple, source-less view", () => {
    expect(isSimpleTacticalInvasion(active, { simple: true, source: "" })).toBe(true);
  });

  it("is false without an active invasion, even with a stale simple view", () => {
    expect(isSimpleTacticalInvasion(null, { simple: true, source: "" })).toBe(false);
    expect(isSimpleTacticalInvasion(undefined, { simple: true, source: "" })).toBe(false);
  });

  it("is false for a component invasion (source set) or a non-simple view", () => {
    expect(
      isSimpleTacticalInvasion(active, { simple: true, source: "leaders:yinhero" }),
    ).toBe(false);
    expect(isSimpleTacticalInvasion(active, { simple: false, source: "" })).toBe(false);
    expect(isSimpleTacticalInvasion(active, null)).toBe(false);
    expect(isSimpleTacticalInvasion(active, undefined)).toBe(false);
  });
});
