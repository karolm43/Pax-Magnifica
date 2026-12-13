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

  // T-0463, real ids: a keleresm seat's home is system 94new (planet mollprimusk,
  // factionHomeworld keleresm) placed at board position 301 - backend game setup
  // (tests/test_web_data.py) confirms faction/planet/position exactly like this.
  it("centres a Keleres seat on its engine homePosition even when the homeworld planet is gone (T-0463)", () => {
    const tiles = {
      "18": tile("18", ["jord"]), // Sol homeworld, unrelated
      // mollprimusk destroyed: no longer among the tile's planets, so the
      // homeworld lookup alone cannot find this tile - only homePosition can.
      "301": tile("301", []),
      "37": tile("37", ["mecatol_rex"]),
    };
    expect(homeSystemPosition(tiles, "keleresm", "301")).toBe("301");
  });

  it("resolves the real Keleres home tile (94new/mollprimusk at 301) from homePosition", () => {
    const tiles = {
      "301": tile("301", ["mollprimusk"]),
      "37": tile("37", ["mecatol_rex"]),
    };
    expect(homeSystemPosition(tiles, "keleresm", "301")).toBe("301");
  });

  it("uses homePosition for a normal faction too (step 1 is faction-agnostic)", () => {
    const tiles = {
      "301": tile("301", ["mollprimusk"]),
      "18": tile("18", []), // jord destroyed, tile remains
    };
    expect(homeSystemPosition(tiles, "sol", "18")).toBe("18");
  });

  it("falls back to the homeworld lookup when homePosition is absent or unknown", () => {
    const tiles = {
      "301": tile("301", ["mollprimus"]), // Mentak homeworld must not win for sol
      "18": tile("18", ["jord"]),
    };
    expect(homeSystemPosition(tiles, "sol")).toBe("18");
    expect(homeSystemPosition(tiles, "sol", null)).toBe("18");
    expect(homeSystemPosition(tiles, "sol", "999")).toBe("18");
  });
});
