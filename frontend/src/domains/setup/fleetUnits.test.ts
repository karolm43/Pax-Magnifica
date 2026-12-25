/*
 * Starting-fleet helpers (T-0924): counts by base type and display names shared by
 * the faction summary's fleet chips and the Home setup's ships in space.
 */
import { describe, expect, it } from "vitest";
import {
  cleanUnitName,
  fleetCountsByType,
  fleetUnitName,
  resolveFleetUnitId,
  type FleetUnitData,
} from "./fleetUnits";

const UNITS: Record<string, FleetUnitData> = {
  carrier: { id: "carrier", name: "Carrier I", baseType: "carrier" },
  // A faction's own base flagship variant vs. the generic flagship.
  nomad_flagship: {
    id: "nomad_flagship",
    name: "Memoria",
    baseType: "flagship",
    faction: "nomad",
  },
  nomad_flagship2: {
    id: "nomad_flagship2",
    name: "Memoria II",
    baseType: "flagship",
    faction: "nomad",
    upgradesFromUnitId: "nomad_flagship",
  },
  flagship: { id: "flagship", name: "Flagship I", baseType: "flagship" },
};

const lookup = (id: string) => UNITS[id];

describe("fleetUnits", () => {
  it("sums starting-fleet counts by base type", () => {
    expect(
      fleetCountsByType([
        { base_type: "carrier", count: 2 },
        { base_type: "fighter", count: 2 },
        { base_type: "carrier", count: 1 },
      ]),
    ).toEqual({ carrier: 3, fighter: 2 });
    expect(fleetCountsByType(undefined)).toEqual({});
  });

  it("drops the intro-tech mark and prefers a faction's own base variant", () => {
    expect(cleanUnitName("Carrier I")).toBe("Carrier");
    expect(cleanUnitName("Memoria")).toBe("Memoria");

    // Ordinary ships stay as seen in Home setup ("2 Carrier").
    expect(fleetUnitName("carrier", [], lookup)).toBe("Carrier");
    expect(resolveFleetUnitId("carrier", [], lookup)).toBe("carrier");

    // Nomad's flagship is its own base unit, not the upgrade and not the generic one.
    expect(resolveFleetUnitId("flagship", ["nomad_flagship", "nomad_flagship2"], lookup)).toBe(
      "nomad_flagship",
    );
    expect(fleetUnitName("flagship", ["nomad_flagship", "nomad_flagship2"], lookup)).toBe(
      "Memoria",
    );

    // An unknown type falls back to its base type.
    expect(fleetUnitName("war_sun", [], lookup)).toBe("war_sun");
  });
});
