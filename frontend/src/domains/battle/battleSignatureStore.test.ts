import { describe, expect, it } from "vitest";

import { battleAnchorSide, useBattleSignatureFx } from "./battleSignatureStore";

/**
 * In-battle signature routing (RULES.md 64.5, F2): the anchor names a fleet, not a map tile.
 * Attacker is always the left panel in the battle window, defender the right one.
 */
describe("battleAnchorSide", () => {
  it("puts the owner's own mark on its own panel", () => {
    expect(battleAnchorSide("mentak", "self", "mentak", "sol")).toBe("left");
    expect(battleAnchorSide("sol", "self", "mentak", "sol")).toBe("right");
  });

  it("puts a foe mark on the other panel", () => {
    expect(battleAnchorSide("sardakk", "foe", "sardakk", "letnev")).toBe("right");
    expect(battleAnchorSide("sardakk", "foe", "letnev", "sardakk")).toBe("left");
  });

  it("falls back to the middle for a centre anchor or an unknown owner", () => {
    expect(battleAnchorSide("nomad", "center", "nomad", "argent")).toBe("center");
    expect(battleAnchorSide(null, "self", "mentak", "sol")).toBe("center");
    expect(battleAnchorSide("jolnar", "self", "mentak", "sol")).toBe("center");
  });
});

describe("useBattleSignatureFx", () => {
  it("holds one run at a time and stops it", () => {
    useBattleSignatureFx.getState().play({
      component: "abilities:ambush",
      recipe: { battle: { anchor: "self" }, mark: "ambush", ms: 2600 },
      faction: "mentak",
      color: "red",
    });
    const run = useBattleSignatureFx.getState().run;
    expect(run?.component).toBe("abilities:ambush");
    expect(run?.recipe.mark).toBe("ambush");
    expect(run?.id).toBeGreaterThan(0);
    useBattleSignatureFx.getState().stop();
    expect(useBattleSignatureFx.getState().run).toBeNull();
  });
});
