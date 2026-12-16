import { describe, expect, it } from "vitest";
import {
  artStyle,
  DEFAULT_PLANET_RADIUS,
  getPlanetTileArt,
  globeRadiusOf,
} from "./planetTileArt";
import { getPlanetData } from "./planets";

const ART_FILL = 0.9;

describe("getPlanetTileArt", () => {
  it("uses the default 345x299 art size for a regular hex tile", () => {
    const planet = getPlanetData("arretze");
    expect(planet).toBeDefined();
    const art = getPlanetTileArt(planet!);
    expect(art).not.toBeNull();
    expect(art!.width).toBe(345);
    expect(art!.height).toBe(299);
    expect(art!.center).toEqual({ x: 209, y: 80 });
  });

  it("uses the spiral tile's own size for Creuss (tile 51)", () => {
    const planet = getPlanetData("creuss");
    expect(planet).toBeDefined();
    const art = getPlanetTileArt(planet!);
    expect(art).not.toBeNull();
    expect(art!.width).toBe(416);
    expect(art!.height).toBe(386);
    expect(art!.center).toEqual({ x: 206, y: 161 });
  });

  it("uses the spiral tile's own size for another table entry (Mallice, 82b)", () => {
    const planet = getPlanetData("mallice");
    expect(planet).toBeDefined();
    const art = getPlanetTileArt(planet!);
    expect(art).not.toBeNull();
    expect(art!.width).toBe(416);
    expect(art!.height).toBe(386);
    expect(art!.center).toEqual({ x: 236, y: 156 });
  });
});

describe("artStyle", () => {
  it("keeps a regular tile's frame as before", () => {
    const art = getPlanetTileArt(getPlanetData("arretze")!)!;
    const globeR = globeRadiusOf(art);
    expect(globeR).toBe(76);
    const k = globeR / (DEFAULT_PLANET_RADIUS * ART_FILL);
    expect(artStyle(art, globeR)).toEqual({
      width: `${345 * k}px`,
      height: `${299 * k}px`,
      left: `${globeR - 209 * k}px`,
      top: `${globeR - 80 * k}px`,
    });
  });

  it("centres Creuss on its planet at the 416-based scale, not the 345 hex scale", () => {
    const art = getPlanetTileArt(getPlanetData("creuss")!)!;
    const globeR = globeRadiusOf(art);
    const k = globeR / (DEFAULT_PLANET_RADIUS * ART_FILL);
    const style = artStyle(art, globeR);

    expect(style).toEqual({
      width: `${416 * k}px`,
      height: `${386 * k}px`,
      left: `${globeR - 206 * k}px`,
      top: `${globeR - 161 * k}px`,
    });

    // The planet's pixel in the full tile art lands on the globe centre. With
    // the old 345 width scale it landed ~50 px off-centre and showed the label.
    const width = parseFloat(String(style.width));
    const height = parseFloat(String(style.height));
    const left = parseFloat(String(style.left));
    const top = parseFloat(String(style.top));
    expect(width).toBeCloseTo(416 * k, 6);
    expect(height).toBeCloseTo(386 * k, 6);
    expect(left + art.center.x * (width / art.width)).toBeCloseTo(globeR, 6);
    expect(top + art.center.y * (height / art.height)).toBeCloseTo(globeR, 6);
  });
});
