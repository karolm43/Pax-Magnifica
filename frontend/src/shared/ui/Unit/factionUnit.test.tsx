import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { units } from "@/entities/data/units";
import { Unit } from "@/shared/ui/Unit";
import { engineLengthFactor, FACTION_MOTION } from "./engines";
import { factionUnitOf, resolveFactionUnit, superDreadnoughtLevel } from "./factionUnit";

/**
 * Rule U1 "Final how" (T-0138): a faction unit is keyed by its version-I id plus its version, read
 * from the owner's `unitsOwned` (II once the upgrade is researched). Motion only: the sprite stays
 * plain everywhere.
 */

const byId = (id: string) => units.find((u) => u.id === id);

describe("factionUnitOf", () => {
  it("keys both versions by the version-I id", () => {
    expect(factionUnitOf(byId("l1z1x_dreadnought"))).toEqual({ unitId: "l1z1x_dreadnought", level: 1 });
    expect(factionUnitOf(byId("l1z1x_dreadnought2"))).toEqual({ unitId: "l1z1x_dreadnought", level: 2 });
    expect(factionUnitOf(byId("sol_carrier2"))).toEqual({ unitId: "sol_carrier", level: 2 });
  });

  it("ignores generic units, flagships and mechs", () => {
    expect(factionUnitOf(byId("dreadnought"))).toBeNull();
    expect(factionUnitOf(byId("dreadnought2"))).toBeNull();
    expect(factionUnitOf(byId("l1z1x_flagship"))).toBeNull();
    expect(factionUnitOf(byId("l1z1x_mech"))).toBeNull();
    expect(factionUnitOf(undefined)).toBeNull();
  });
});

describe("resolveFactionUnit", () => {
  it("picks the version from the owner's owned unit", () => {
    expect(resolveFactionUnit("dn", "l1z1x", { unitsOwned: ["l1z1x_dreadnought", "cruiser"] }))
      .toEqual({ unitId: "l1z1x_dreadnought", level: 1 });
    expect(resolveFactionUnit("dn", "l1z1x", { unitsOwned: ["l1z1x_dreadnought2"] }))
      .toEqual({ unitId: "l1z1x_dreadnought", level: 2 });
    // Nekro who assimilated Super Dreadnought II owns the L1Z1X unit itself.
    expect(resolveFactionUnit("dn", "nekro", { unitsOwned: ["l1z1x_dreadnought2"] }))
      .toEqual({ unitId: "l1z1x_dreadnought", level: 2 });
  });

  it("leaves generic units and other unit types alone", () => {
    expect(resolveFactionUnit("dn", "sol", { unitsOwned: ["dreadnought2"] })).toBeNull();
    expect(resolveFactionUnit("ca", "l1z1x", { unitsOwned: ["l1z1x_dreadnought2", "cruiser"] }))
      .toBeNull();
    expect(resolveFactionUnit("fs", "l1z1x", { unitsOwned: ["l1z1x_flagship"] })).toBeNull();
  });

  it("assumes the faction's own version I outside a game", () => {
    expect(resolveFactionUnit("dn", "l1z1x", undefined)).toEqual({ unitId: "l1z1x_dreadnought", level: 1 });
    expect(resolveFactionUnit("dn", "sol", undefined)).toBeNull();
    expect(resolveFactionUnit("dn", undefined, undefined)).toBeNull();
  });
});

describe("Super Dreadnought keys", () => {
  it("reads the level only for the Super Dreadnought", () => {
    expect(superDreadnoughtLevel({ unitId: "l1z1x_dreadnought", level: 2 })).toBe(2);
    expect(superDreadnoughtLevel({ unitId: "sol_carrier", level: 2 })).toBeNull();
    expect(superDreadnoughtLevel(null)).toBeNull();
  });

  it("lengthens the engines per version, only for listed faction units", () => {
    expect(engineLengthFactor({ unitId: "l1z1x_dreadnought", level: 1 })).toBe(FACTION_MOTION.l1z1x_dreadnought.engine[1]);
    expect(engineLengthFactor({ unitId: "l1z1x_dreadnought", level: 2 })).toBeGreaterThan(
      engineLengthFactor({ unitId: "l1z1x_dreadnought", level: 1 }),
    );
    expect(engineLengthFactor({ unitId: "l1z1x_dreadnought", level: 1 })).toBeGreaterThan(1);
    // A faction unit with no engine look at all: the Dimensional Tear (Cabal dock) never moves, so it
    // has no `FACTION_MOTION` row and falls back to the base type's engines (`engines.ts`).
    expect(engineLengthFactor({ unitId: "cabal_spacedock", level: 2 })).toBe(1);
    expect(engineLengthFactor(null)).toBe(1);
  });
});

describe("<Unit> at rest", () => {
  it("draws the plain sprite for the Super Dreadnought: no parts, no scale", () => {
    render(<Unit unitType="dn" colorAlias="red" faction="l1z1x" x={5} y={5} />);
    const sprite = screen.getByRole("img", { name: "l1z1x dn" });
    expect(sprite.childElementCount).toBe(0);
    expect(sprite.parentElement!.style.transform).toBe("translate(-50%, -50%)");
  });
});
