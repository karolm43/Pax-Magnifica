import { describe, expect, it } from "vitest";
import { showLeader } from "./showLeader";

describe("showLeader", () => {
  it("keeps portraits for the official sets", () => {
    expect(showLeader("base")).toBe(true);
    expect(showLeader("pok")).toBe(true);
    expect(showLeader("thunders_edge")).toBe(true);
  });

  it("keeps portraits for PAX leaders", () => {
    expect(showLeader("absol")).toBe(true);
    expect(showLeader("black_spectrum")).toBe(true);
  });

  it("hides the portrait for a source without one", () => {
    expect(showLeader("codex3")).toBe(false);
    expect(showLeader("")).toBe(false);
  });
});
