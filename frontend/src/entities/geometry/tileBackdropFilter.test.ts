import { afterEach, describe, expect, it } from "vitest";
import { systems } from "@/entities/data/systems";
import { getTileById } from "@/entities/lookup/systems";
import {
  ensureUnchartedTileFilter,
  getTileBackdropFilter,
  UNCHARTED_TILE_FILTER_ID,
} from "./tileBackdropFilter";
import { TILE_BRIGHTNESS } from "./tileBrightness.generated";

describe("tileBackdropFilter", () => {
  afterEach(() => {
    document
      .querySelectorAll("[data-uncharted-tile-filter]")
      .forEach((node) => node.remove());
  });

  it("uses the shared sRGB LUT filter for all Uncharted Space tiles and omits them from TILE_BRIGHTNESS", () => {
    const uncharted = systems.filter((s) => s.source === "uncharted_space");
    expect(uncharted.length).toBe(24);
    for (const tile of uncharted) {
      expect(getTileBackdropFilter(tile)).toBe(`url(#${UNCHARTED_TILE_FILTER_ID})`);
      expect(getTileBackdropFilter(tile, true)).toBeUndefined();
      expect(TILE_BRIGHTNESS[tile.imagePath]).toBeUndefined();
    }
  });

  it("preserves per-image brightness multipliers for non-Uncharted regular tiles", () => {
    const wellon = getTileById("19");
    expect(wellon).toBeDefined();
    expect(getTileBackdropFilter(wellon)).toBe(`brightness(${TILE_BRIGHTNESS["19_Wellon.png"]})`);
    expect(getTileBackdropFilter(wellon, true)).toBeUndefined();
  });

  it("mounts exactly one hidden sRGB SVG filter definition in document.body", () => {
    ensureUnchartedTileFilter();
    ensureUnchartedTileFilter();

    const svgs = document.querySelectorAll("[data-uncharted-tile-filter]");
    expect(svgs).toHaveLength(1);

    const filter = document.getElementById(UNCHARTED_TILE_FILTER_ID);
    expect(filter).not.toBeNull();
    expect(filter?.getAttribute("color-interpolation-filters")).toBe("sRGB");
    expect(filter?.querySelectorAll("feFuncR, feFuncG, feFuncB")).toHaveLength(3);
  });
});
