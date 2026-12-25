import { describe, expect, it } from "vitest";
import { RANDOM_MAP } from "../useSetupStore";
import { knownMapTiles, tilesWithCentre } from "./knownMap";

const CONFIG = { default_map_string: "23 0 77", center_system_id: "112" };
const CENTRE = { position: "000", tile: "112" };

describe("knownMapTiles (T-0882)", () => {
  it("draws the server's default map around the server's centre tile, empty places left out", () => {
    expect(knownMapTiles("", CONFIG)).toEqual([
      CENTRE,
      { position: "101", tile: "23" },
      { position: "103", tile: "77" },
    ]);
  });

  it("a pasted map and the Milty draft get the same centre", () => {
    expect(knownMapTiles("0 41", CONFIG)).toEqual([CENTRE, { position: "102", tile: "41" }]);
    expect(tilesWithCentre("", CONFIG)).toEqual([CENTRE]);
  });

  it("a random or broken map string has no preview", () => {
    expect(knownMapTiles(RANDOM_MAP, CONFIG)).toBeNull();
    expect(knownMapTiles("not a map!", CONFIG)).toBeNull();
  });

  it.each([undefined, {}, { default_map_string: "", center_system_id: "" }])(
    "draws nothing while the server has not said the centre and the default map (%o)",
    (config) => {
      expect(knownMapTiles("", config)).toBeNull();
      expect(knownMapTiles("0 41", config)).toBeNull();
      expect(tilesWithCentre("0 41", config)).toBeNull();
    },
  );
});
