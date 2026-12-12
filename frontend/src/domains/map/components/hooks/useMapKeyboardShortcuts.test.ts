import { describe, expect, it } from "vitest";
import type { Tile } from "@/entities/game/types";
import { homeSystemPosition } from "./useMapKeyboardShortcuts";

function tile(position: string, planets: string[]): Tile {
  return {
    position,
    planets: Object.fromEntries(planets.map((id) => [id, {}])),
  } as unknown as Tile;
}

describe("homeSystemPosition (T-0425 M)", () => {
  it("returns the board position of the faction's homeworld tile", () => {
    const tiles = {
      "18": tile("18", ["jord"]), // Sol homeworld
      "37": tile("37", ["mecatol_rex"]),
    };
    expect(homeSystemPosition(tiles, "sol")).toBe("18");
  });

  it("returns null when no tile holds a homeworld of that faction", () => {
    expect(homeSystemPosition({ "37": tile("37", ["mecatol_rex"]) }, "sol")).toBeNull();
    expect(homeSystemPosition({}, "sol")).toBeNull();
  });
});
