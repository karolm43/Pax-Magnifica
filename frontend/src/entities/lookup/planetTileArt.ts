import type { CSSProperties } from "react";
import { getTileById } from "@/entities/lookup/systems";
import { getPlanetLocalPosition } from "@/entities/lookup/planets";
import { SPIRAL_TILE_OUTLINES } from "@/entities/geometry/tileOutlines.generated";
import { assetUrl } from "@/shared/assets/resolveAsset";
import type { Planet, Point } from "@/entities/data/types";
import measuredRadius from "@/entities/data/planetArtRadius.json";
import planetShapes from "@/entities/data/planetOutlines.json";

/** Default tile image size (px): a regular hex tile. */
export const TILE_ART_WIDTH = 345;
export const TILE_ART_HEIGHT = 299;

/**
 * Natural size of a system's tile image. Spiral tiles (Creuss, Crimson, Mallice,
 * Kwon, Ethan) draw a larger image from its top-left corner (same as the map,
 * `MapTile`/`tileOutline`), so planet centres in the tile data are already in
 * that image's own pixel space; only the image size differs.
 */
function tileArtSize(tileId: string): { width: number; height: number } {
  const spiral = SPIRAL_TILE_OUTLINES[tileId.toLowerCase()];
  if (spiral) return { width: spiral.width, height: spiral.height };
  return { width: TILE_ART_WIDTH, height: TILE_ART_HEIGHT };
}

/**
 * Promień zwykłej planety na kafelku (px). Duże planety (Mecatol, legendarne, Thunder's Edge)
 * mają promień zmierzony z grafiki (`planetArtRadius.json`, `scripts/measure_planet_radius.py`).
 */
export const DEFAULT_PLANET_RADIUS = 60;

const MEASURED: Readonly<Record<string, number>> = measuredRadius;

/**
 * Exceptions to "a circle around the centre from the tile data"
 * (`planetOutlines.json`, `scripts/gen_planet_outlines.py`): polygons of planets that are not
 * spheres and of space stations, and circles of planets whose data points beside the disc.
 */
const OUTLINES: Readonly<Record<string, { points: number[][] }>> = planetShapes.outlines;
const CIRCLES: Readonly<Record<string, { x: number; y: number; r: number }>> =
  planetShapes.circles;

/** Centre and radius of a shape: the middle of its box, and how far its furthest point is. */
function frameOf(outline: Point[]): { center: Point; radius: number } {
  const xs = outline.map((p) => p.x);
  const ys = outline.map((p) => p.y);
  const center = {
    x: (Math.min(...xs) + Math.max(...xs)) / 2,
    y: (Math.min(...ys) + Math.max(...ys)) / 2,
  };
  const reach = outline.map((p) => Math.hypot(p.x - center.x, p.y - center.y));
  return { center, radius: Math.max(...reach) };
}

/**
 * Grafika planety wycinana z jej kafelka: adres obrazka, środek planety na kafelku
 * i jej promień. Planety rzadko leżą na środku heksa, więc kadr zawsze liczymy od
 * `centerPosition` (albo `positionInTile`). Promień: `planetRadius` z danych, potem pomiar
 * z grafiki, potem standard. `null` - planeta bez kafelka/pozycji.
 */
export function getPlanetTileArt(planet: Planet): PlanetArt | null {
  if (!planet.tileId) return null;
  const tile = getTileById(planet.tileId);
  const center = getPlanetLocalPosition(planet);
  if (!tile || !center) return null;
  const size = tileArtSize(planet.tileId);
  const src = assetUrl(`/tiles/${tile.imagePath}`);
  const outline = OUTLINES[planet.id]?.points.map(([x, y]) => ({ x, y }));
  if (outline) return { src, outline, ...frameOf(outline), ...size };
  const circle = CIRCLES[planet.id];
  if (circle) {
    return { src, center: { x: circle.x, y: circle.y }, radius: circle.r, ...size };
  }
  return {
    src,
    center,
    radius:
      planet.planetLayout?.planetRadius ||
      MEASURED[planet.id] ||
      DEFAULT_PLANET_RADIUS,
    width: size.width,
    height: size.height,
  };
}

/** Planet art cut from its tile: image URL, planet center within the tile and radius. */
export type PlanetArt = {
  src: string;
  center: Point;
  radius: number;
  /**
   * Shape of a planet that is not a sphere, in pixels of the tile image. It fits in the
   * circle of `center` and `radius`; without it the planet is that circle.
   */
  outline?: Point[];
  /** Natural pixel size of the tile image the planet is cut from. */
  width: number;
  height: number;
};

/**
 * Frame for the tile image on a globe: the planet slightly overfills the circle
 * (`ART_FILL`), so labels and resource icons at its edge on the tile stay outside
 * the crop.
 */
const ART_FILL = 0.9;

/** Globe pixels per tile pixel. A shape is cut along its edge, so it needs no overfill. */
function artScale(art: PlanetArt, globeR: number): number {
  return globeR / (art.outline ? art.radius : art.radius * ART_FILL);
}

/**
 * Outline of a planet that is not a sphere, in pixels of its globe (a square of side
 * `2 * globeR`); `undefined` for a round planet.
 */
export function globeOutline(
  art: PlanetArt | null | undefined,
  globeR: number,
): Point[] | undefined {
  if (!art?.outline) return undefined;
  const k = artScale(art, globeR);
  return art.outline.map((p) => ({
    x: globeR + (p.x - art.center.x) * k,
    y: globeR + (p.y - art.center.y) * k,
  }));
}

export function artStyle(art: PlanetArt, globeR: number): CSSProperties {
  const k = artScale(art, globeR);
  return {
    width: `${art.width * k}px`,
    height: `${art.height * k}px`,
    left: `${globeR - art.center.x * k}px`,
    top: `${globeR - art.center.y * k}px`,
  };
}

/** Radius of a standard globe and bounds for smallest / largest (px). */
const GLOBE_R_STANDARD = 76;
const GLOBE_R_MIN = 52;
const GLOBE_R_MAX = 108;

/**
 * Globe radius from the planet radius on the tile: planets of different sizes get
 * different globes (Mecatol, legendary > standard > small). Square-root scale:
 * the difference is clear without huge planets pushing orbits off the stage.
 */
export function globeRadiusOf(art: PlanetArt | null | undefined): number {
  const r = art?.radius ?? DEFAULT_PLANET_RADIUS;
  const g = Math.round(GLOBE_R_STANDARD * Math.sqrt(r / DEFAULT_PLANET_RADIUS));
  return Math.max(GLOBE_R_MIN, Math.min(GLOBE_R_MAX, g));
}
