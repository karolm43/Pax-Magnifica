import type { TileData } from "@/entities/data/types";
import { TILE_BRIGHTNESS } from "./tileBrightness.generated";

export const UNCHARTED_TILE_FILTER_ID = "uncharted-tile-backdrop";
const UNCHARTED_SVG_ATTR = "data-uncharted-tile-filter";
const SVG_NS = "http://www.w3.org/2000/svg";

/**
 * 21-point sRGB channel LUT (inputs 0.00..1.00 in 0.05 steps) that shifts
 * Uncharted Space's teal-cyan space backdrop and dark vignette edge toward the
 * deep cobalt-indigo starfield of official TI4 tiles, while leaving near-black
 * nameplates (<= 0.02) and bright planet/icon highlights untouched.
 */
export const UNCHARTED_TILE_LUT = {
  r: "0.000 0.098 0.172 0.213 0.250 0.293 0.337 0.380 0.426 0.472 0.518 0.564 0.610 0.659 0.708 0.756 0.805 0.854 0.903 0.951 1.000",
  g: "0.000 0.070 0.135 0.163 0.203 0.250 0.300 0.350 0.400 0.450 0.500 0.550 0.600 0.650 0.700 0.750 0.800 0.850 0.900 0.950 1.000",
  b: "0.000 0.080 0.178 0.261 0.310 0.347 0.384 0.420 0.460 0.500 0.540 0.580 0.624 0.668 0.712 0.756 0.800 0.850 0.900 0.950 1.000",
} as const;

export function isUnchartedSpaceTile(
  tile: Pick<TileData, "source"> | undefined,
): boolean {
  return tile?.source === "uncharted_space";
}

/**
 * Mount a single shared hidden SVG `<filter>` definition in `document.body`
 * so `filter: url(#uncharted-tile-backdrop)` resolves everywhere without
 * duplicating SVG nodes across tiles.
 */
export function ensureUnchartedTileFilter(): void {
  if (typeof document === "undefined") return;
  if (document.getElementById(UNCHARTED_TILE_FILTER_ID)) return;

  const svg = document.createElementNS(SVG_NS, "svg");
  svg.setAttribute("width", "0");
  svg.setAttribute("height", "0");
  svg.setAttribute("aria-hidden", "true");
  svg.setAttribute(UNCHARTED_SVG_ATTR, "true");
  svg.style.position = "absolute";
  svg.style.pointerEvents = "none";

  const defs = document.createElementNS(SVG_NS, "defs");
  const filter = document.createElementNS(SVG_NS, "filter");
  filter.setAttribute("id", UNCHARTED_TILE_FILTER_ID);
  filter.setAttribute("color-interpolation-filters", "sRGB");

  const transfer = document.createElementNS(SVG_NS, "feComponentTransfer");
  for (const [tag, table] of [
    ["feFuncR", UNCHARTED_TILE_LUT.r],
    ["feFuncG", UNCHARTED_TILE_LUT.g],
    ["feFuncB", UNCHARTED_TILE_LUT.b],
  ] as const) {
    const fn = document.createElementNS(SVG_NS, tag);
    fn.setAttribute("type", "table");
    fn.setAttribute("tableValues", table);
    transfer.appendChild(fn);
  }

  filter.appendChild(transfer);
  defs.appendChild(filter);
  svg.appendChild(defs);
  document.body.appendChild(svg);
}

/**
 * Compute the CSS `filter` string for a regular hex tile image: Uncharted Space
 * tiles use the shared sRGB backdrop LUT; other tiles use per-image brightness
 * multipliers from `TILE_BRIGHTNESS`.
 */
export function getTileBackdropFilter(
  tile: Pick<TileData, "source" | "imagePath"> | undefined,
  irregular = false,
): string | undefined {
  if (!tile || irregular) return undefined;
  if (isUnchartedSpaceTile(tile)) {
    return `url(#${UNCHARTED_TILE_FILTER_ID})`;
  }
  const brightness = TILE_BRIGHTNESS[tile.imagePath];
  return brightness ? `brightness(${brightness})` : undefined;
}
