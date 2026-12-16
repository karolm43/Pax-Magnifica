import type { CSSProperties } from "react";
import { getTileById } from "@/entities/lookup/systems";
import { getPlanetLocalPosition } from "@/entities/lookup/planets";
import { SPIRAL_TILE_OUTLINES } from "@/entities/geometry/tileOutlines.generated";
import { assetUrl } from "@/shared/assets/resolveAsset";
import type { Planet, Point } from "@/entities/data/types";
import measuredRadius from "@/entities/data/planetArtRadius.json";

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
  return {
    src: assetUrl(`/tiles/${tile.imagePath}`),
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

export function artStyle(art: PlanetArt, globeR: number): CSSProperties {
  const k = globeR / (art.radius * ART_FILL);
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
