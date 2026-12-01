import { describe, expect, it } from "vitest";
import type { Tile } from "@/entities/game/types";
import type { MapPick } from "@/state/appStore";
import { buildPickTargets, nextPickTarget } from "./pickTargets";

function tile(position: string, x: number, y: number, planets: string[] = []): Tile {
  return {
    position,
    systemId: position,
    planets: Object.fromEntries(planets.map((p) => [p, {}])),
    properties: { x, y },
  } as unknown as Tile;
}

const NAMES = { systemName: (t: Tile) => `System ${t.systemId}`, planetName: (id: string) => id.toUpperCase() };
const pick = (systems: string[], planets: string[] = []): MapPick => ({
  systems,
  planets,
  onPick: () => {},
});

const board = [
  tile("000", 0, 0, ["mr"]),
  tile("101", 100, -170),
  tile("102", 200, 0, ["a", "b"]),
  tile("104", 0, 340),
];

describe("buildPickTargets", () => {
  it("lists systems and planets in reading order with readable labels", () => {
    const targets = buildPickTargets(pick(["101", "104"], ["mr", "b"]), board, NAMES);
    expect(targets.map((t) => t.key)).toEqual([
      "system:101",
      "planet:mr",
      "planet:b",
      "system:104",
    ]);
    expect(targets[1].label).toBe("MR (system 000)");
  });

  it("skips targets that are not on the board", () => {
    expect(buildPickTargets(pick(["999"], ["nope"]), board, NAMES)).toEqual([]);
  });
});

describe("nextPickTarget", () => {
  const targets = buildPickTargets(pick(["101", "104"], ["mr", "a", "b"]), board, NAMES);

  it("moves to the nearest target in the pressed direction", () => {
    expect(nextPickTarget(targets, "planet:mr", "right")?.key).toBe("planet:a");
    expect(nextPickTarget(targets, "planet:mr", "down")?.key).toBe("system:104");
    expect(nextPickTarget(targets, "planet:mr", "up")?.key).toBe("system:101");
  });

  it("returns null when nothing lies that way", () => {
    expect(nextPickTarget(targets, "system:104", "down")).toBeNull();
  });

  it("steps through planets that share a tile before leaving it", () => {
    expect(nextPickTarget(targets, "planet:a", "down")?.key).toBe("planet:b");
    expect(nextPickTarget(targets, "planet:b", "up")?.key).toBe("planet:a");
  });

  it("falls back to the first target when the current one is gone", () => {
    expect(nextPickTarget(targets, "planet:gone", "left")?.key).toBe(targets[0].key);
  });
});
