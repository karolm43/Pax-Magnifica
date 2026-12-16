import { describe, expect, it } from "vitest";
import type { DockForge } from "@/entities/replay/dockForges";
import type {
  MapCombatLaser,
  MapFlightEffect,
  MapUnitTransition,
} from "@/entities/replay/types";
import { planMapReplaySounds } from "./mapReplaySounds";

const shipTransition = (
  entityId: string,
  over: Partial<MapUnitTransition> = {},
): MapUnitTransition => ({
  kind: "moved",
  stack: {
    faction: "sol",
    entityId,
    entityType: "unit",
    count: 1,
    x: 0,
    y: 0,
  } as MapUnitTransition["stack"],
  toX: 400,
  toY: 300,
  locationKey: `101\u0000space\u0000sol\u0000${entityId}`,
  delayMs: 120,
  ...over,
});

describe("planMapReplaySounds", () => {
  it("schedules plasma shots and impacts for Space Cannon volleys, heavier for Hel-Titan", () => {
    const lasers: MapCombatLaser[] = [
      { fromX: 100, fromY: 100, toX: 500, toY: 100, delayMs: 2600, durationMs: 520, color: "cannon" },
      { fromX: 200, fromY: 100, toX: 500, toY: 100, delayMs: 2840, durationMs: 520, color: "cannon", look: "ht:2" },
    ];
    const flightEffects: MapFlightEffect[] = [
      { kind: "cannonImpact", x: 500, y: 100, delayMs: 3016, durationMs: 400, look: "ht:2" },
    ];
    const cues = planMapReplaySounds({
      transitions: [],
      lasers,
      flightEffects,
      forges: [],
      durationMs: 3500,
    });
    expect(cues.map((c) => [c.name, c.atMs, c.opts.heavy])).toEqual([
      ["plasma", 2600, false],
      ["plasma", 2840, true],
      ["impact", 3016, true],
    ]);
  });

  it("schedules warp and arriveHeavy for moving capital ships, skipping War Sun when gateIn handles it", () => {
    const cues = planMapReplaySounds({
      transitions: [shipTransition("dn", { delayMs: 200 })],
      lasers: [],
      flightEffects: [],
      forges: [],
      durationMs: 1800,
    });
    expect(cues.map((c) => [c.name, c.atMs])).toEqual([
      ["warp", 200],
      ["arriveHeavy", 1480],
    ]);

    const wsGateOnly = planMapReplaySounds({
      transitions: [shipTransition("ws", { delayMs: 0 })],
      lasers: [],
      flightEffects: [{ kind: "gateIn", x: 100, y: 100, delayMs: 0, durationMs: 1200 }],
      forges: [],
      durationMs: 1800,
    });
    expect(wsGateOnly).toEqual([]);
  });

  it("schedules explosion on gravity rift blackHole and dockForge on production", () => {
    const forge: DockForge = {
      key: "101|saar",
      faction: "saar",
      look: "ffac:1",
      x: 300,
      y: 250,
      delayMs: 500,
    };
    const cues = planMapReplaySounds({
      transitions: [
        shipTransition("cr", { locationKey: "rift-lost\u0000105\u0000k" }),
      ],
      lasers: [],
      flightEffects: [{ kind: "blackHole", x: 300, y: 200, delayMs: 900, durationMs: 600 }],
      forges: [forge],
      durationMs: 1500,
    });
    expect(cues.map((c) => [c.name, c.atMs])).toEqual([
      ["warp", 120],
      ["dockForge", 180],
      ["explosion", 900],
    ]);
  });

  it("schedules dropPod and podLand when infantry commits to a planet", () => {
    const cues = planMapReplaySounds({
      transitions: [shipTransition("gf", { delayMs: 50 })],
      lasers: [],
      flightEffects: [],
      forges: [],
      durationMs: 1100,
    });
    expect(cues.map((c) => [c.name, c.atMs])).toEqual([
      ["dropPod", 50],
      ["podLand", 840],
    ]);
  });
});
