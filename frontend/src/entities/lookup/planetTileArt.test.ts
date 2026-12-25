import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { afterEach, describe, expect, it } from "vitest";
import {
  artStyle,
  DEFAULT_PLANET_RADIUS,
  getPlanetTileArt,
  globeOutline,
  globeRadiusOf,
} from "./planetTileArt";
import { getPlanetData, getPlanetLocalPosition } from "./planets";
import { setVariantData } from "./variantData";
import { planets } from "@/entities/data/planets";
import { PAX_CONTENT_SET } from "@/entities/data/officialSources";
import measuredRadius from "@/entities/data/planetArtRadius.json";
import type { Planet } from "@/entities/data/types";
import paxContent from "../../../../assets/config/pax.json";
import planetShapes from "@/entities/data/planetOutlines.json";

const ART_FILL = 0.9;

/** A PAX planet as the backend sends it: the entry from `assets/planets`. */
const paxPlanet = (id: string): Planet =>
  JSON.parse(
    readFileSync(resolve(__dirname, `../../../../assets/planets/${id}.json`), "utf8"),
  ) as Planet;

describe("getPlanetTileArt", () => {
  it("uses the default 345x299 art size for a regular hex tile", () => {
    const planet = getPlanetData("arretze");
    expect(planet).toBeDefined();
    const art = getPlanetTileArt(planet!);
    expect(art).not.toBeNull();
    expect(art!.src).toBe("/static/tiles_hd/planet/16_Arretze.webp");
    expect(art!.width).toBe(345);
    expect(art!.height).toBe(299);
    expect(art!.center).toEqual({ x: 209, y: 80 });
  });

  it("uses the spiral tile's own size for Creuss (tile 51)", () => {
    const planet = getPlanetData("creuss");
    expect(planet).toBeDefined();
    const art = getPlanetTileArt(planet!);
    expect(art).not.toBeNull();
    expect(art!.src).toBe("/static/tiles_hd/planet/51_Creuss.webp");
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

describe("planets that are not standard circles (T-0919)", () => {
  afterEach(() => setVariantData(null));

  const shaped = Object.keys(planetShapes.outlines);
  const moved = Object.keys(planetShapes.circles);

  it("leaves every official round planet as it was", () => {
    const measured: Record<string, number> = measuredRadius;
    const touched = planets.map((p) => p.id).filter((id) => [...shaped, ...moved].includes(id));
    expect(touched.sort()).toEqual([
      "acheron", "elnath", "lisisii", "neutera", "oluzstation", "ordinianc4", "phlegethon",
      "ragh", "revelation", "thedark", "thewatchtower", "tsionstation", "zohbat",
    ]);
    for (const planet of planets) {
      const art = getPlanetTileArt(planet);
      if (!art || touched.includes(planet.id)) continue;
      expect(art.outline, planet.id).toBeUndefined();
      expect(art.center, planet.id).toEqual(getPlanetLocalPosition(planet));
      expect(art.radius, planet.id).toBe(
        planet.planetLayout?.planetRadius || measured[planet.id] || 60,
      );
    }
  });

  it("has an outline for every official space station", () => {
    // Stations without a tile of their own: the Lost Station is a token.
    const withoutTile = ["loststation"];
    const stations = planets.filter(
      (p) => p.planetType === "SPACESTATION" || p.planetTypes?.includes("SPACESTATION"),
    );
    expect(stations.filter((p) => !p.tileId).map((p) => p.id)).toEqual(withoutTile);
    for (const station of stations) {
      if (withoutTile.includes(station.id)) continue;
      expect(getPlanetTileArt(station)?.outline, station.id).toBeDefined();
    }
  });

  it("corrects exactly the PAX planets with a tile and three official ones", () => {
    const paxPlanets = Object.keys(paxContent.cards.planets).map((id) => paxPlanet(id));
    const paxWithTile = paxPlanets.filter((p) => p.tileId).map((p) => p.id);
    expect([...moved].sort()).toEqual(
      [...paxWithTile, "ordinianc4", "thedark", "zohbat"].sort(),
    );

    setVariantData({
      variants: [PAX_CONTENT_SET],
      badges: {},
      decks: {},
      entries: { planets: Object.fromEntries(paxPlanets.map((p) => [p.id, p])) },
    });
    for (const id of moved) {
      const { center, radius, width, height } = getPlanetTileArt(getPlanetData(id)!)!;
      expect(center.x - radius, id).toBeGreaterThanOrEqual(0);
      expect(center.x + radius, id).toBeLessThanOrEqual(width);
      expect(center.y - radius, id).toBeGreaterThanOrEqual(0);
      expect(center.y + radius, id).toBeLessThanOrEqual(height);
      expect(radius, id).toBeGreaterThan(50);
    }
  });

  it.each(shaped)("keeps the outline of %s inside its tile and its globe", (id) => {
    const art = getPlanetTileArt(getPlanetData(id)!)!;
    expect(art.outline!.length).toBeGreaterThan(8);
    for (const p of art.outline!) {
      expect(p.x).toBeGreaterThanOrEqual(0);
      expect(p.x).toBeLessThanOrEqual(art.width);
      expect(p.y).toBeGreaterThanOrEqual(0);
      expect(p.y).toBeLessThanOrEqual(art.height);
    }
    const globeR = globeRadiusOf(art);
    const reach = globeOutline(art, globeR)!.map((p) => Math.hypot(p.x - globeR, p.y - globeR));
    // Nothing is cut off, and the furthest point uses the whole globe.
    expect(Math.max(...reach)).toBeCloseTo(globeR, 6);
  });

  it("lays the picture under the outline at the same scale", () => {
    const art = getPlanetTileArt(getPlanetData("lisisii")!)!;
    const [point] = globeOutline(art, 80)!;
    const [source] = art.outline!;
    const style = artStyle(art, 80);
    const k = parseFloat(String(style.width)) / art.width;
    expect(parseFloat(String(style.left)) + source.x * k).toBeCloseTo(point.x, 6);
    expect(parseFloat(String(style.top)) + source.y * k).toBeCloseTo(point.y, 6);
  });

  it("frames Zohbat and Ordinian Rex on the planet, without the number and the name plate", () => {
    const zohbat = getPlanetTileArt(getPlanetData("zohbat")!)!;
    // Its number badge starts at (222, 254) on the tile, the plate at y = 262.
    expect(Math.hypot(222 - zohbat.center.x, 254 - zohbat.center.y)).toBeGreaterThan(
      zohbat.radius * ART_FILL,
    );
    expect(zohbat.center.y + zohbat.radius * ART_FILL).toBeLessThan(262);
    const ordinian = getPlanetTileArt(getPlanetData("ordinianc4")!)!;
    // The influence badge starts at y = 241 below the planet, the plate at y = 247.
    expect(ordinian.center.y + ordinian.radius * ART_FILL).toBeLessThanOrEqual(241);
  });

  it("corrects the centre of a PAX planet that comes with the variant data", () => {
    setVariantData({
      variants: [PAX_CONTENT_SET],
      badges: {},
      decks: {},
      entries: {
        planets: {
          salin: paxPlanet("salin"),
        },
      },
    });
    const art = getPlanetTileArt(getPlanetData("salin")!)!;
    expect(art.center).toEqual({ x: 137, y: 92 });
    expect(art.radius).toBe(55);
    expect(art.outline).toBeUndefined();
  });
});
