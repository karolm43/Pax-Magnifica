import { describe, expect, it } from "vitest";
import { PLACEHOLDER_URL } from "./resolveAsset";
import { tileArtFallbackUrl, tileArtUrl } from "./tileArt";

describe("tileArtUrl", () => {
  it("returns the HD map and planet copies when the manifest has them", () => {
    expect(tileArtUrl("01_Jord.png", "map")).toBe("/static/tiles_hd/map/01_Jord.webp");
    expect(tileArtUrl("01_Jord.png", "planet")).toBe("/static/tiles_hd/planet/01_Jord.webp");
    expect(tileArtUrl("51_Creuss.png", "planet")).toBe("/static/tiles_hd/planet/51_Creuss.webp");
  });

  it("falls back to the original tile, not the placeholder, when the manifest has no HD file", () => {
    // 00_blank.png is in the asset manifest; it is not a tile in play and has no HD copy.
    expect(tileArtUrl("00_blank.png", "map")).toBe("/static/tiles/00_blank.png");
    expect(tileArtUrl("00_blank.png", "planet")).toBe("/static/tiles/00_blank.png");
  });

  it("keeps the resolver placeholder for a tile unknown to the manifest", () => {
    expect(tileArtUrl("not_a_tile.png", "map")).toBe(PLACEHOLDER_URL);
    expect(tileArtUrl("not_a_tile.png", "planet")).toBe(PLACEHOLDER_URL);
  });

  it("maps a failed HD address to the original tile, and non-HD addresses to null", () => {
    expect(tileArtFallbackUrl("/static/tiles_hd/map/01_Jord.webp")).toBe(
      "/static/tiles/01_Jord.png",
    );
    expect(tileArtFallbackUrl("/static/tiles_hd/planet/01_Jord.webp")).toBe(
      "/static/tiles/01_Jord.png",
    );
    expect(tileArtFallbackUrl("/static/tiles/01_Jord.png")).toBeNull();
    expect(tileArtFallbackUrl(PLACEHOLDER_URL)).toBeNull();
    expect(tileArtFallbackUrl("/elsewhere/x.webp")).toBeNull();
  });
});
