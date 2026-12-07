/**
 * Types of `fx-geometry.mjs` for the TypeScript side (T-0167). The tool is plain ESM (no build step);
 * `src/pages/fxGeometryViews.test.ts` imports its pure checks and needs these declarations
 * (`moduleResolution: "bundler"` maps `fx-geometry.mjs` to this file).
 */

/** A rectangle in viewport CSS pixels. */
export type GeoBox = { x: number; y: number; w: number; h: number };

/** Sample cadence, in milliseconds. */
export const SAMPLE_MS: number;
/** Last sample of a salvo preview. */
export const SALVO_MS: number;
/** Last sample of an entrance preview. */
export const ENTRY_MS: number;
/** Last sample of an entrance preview whose row holds a war sun. */
export const WAR_SUN_ENTRY_MS: number;
/** A shot is off-hull beyond this distance from the firing side's hull box. */
export const SHOT_TOLERANCE_PX: number;
/** An effect part is off-centre beyond this fraction of the sprite size. */
export const CENTRE_TOLERANCE: number;
/** A part visible on more frames than this is persistent. */
export const PERSISTENT_SHARE: number;
/** Below this opacity an element counts as invisible. */
export const OPACITY_FLOOR: number;
/** `--base` default. */
export const DEFAULT_BASE_URL: string;

/** Parts whose offset is intended: measured, never flagged. */
export const INTENDED_OFFSETS: { match: RegExp; ticket: string; reason: string }[];

/** Centre of a box. */
export function centreOf(rect: GeoBox): { x: number; y: number };
/** Distance from a point to a box: 0 inside, otherwise the gap to the nearest edge. */
export function distanceToBox(point: { x: number; y: number }, box: GeoBox): number;
/** How far a part's centre is from the sprite centre, in units of the sprite size. */
export function centreOffset(
  part: GeoBox,
  sprite: GeoBox,
): { dx: number; dy: number; limitX: number; limitY: number; off: boolean };
/** `clip-path: inset(...)` as an absolute box; `null` when nothing is cut. */
export function insetBox(clip: string, box: GeoBox): GeoBox | null;
/** How far a child sticks out of a clip (0 when inside). */
export function overflowOf(child: GeoBox, clip: GeoBox, slack?: number): number;
/** The ships that fired a bolt: those carrying its faction attribute with the same value. */
export function shootersOf(
  boltAttrs: Record<string, string>,
  ships: { id: string; side: string; attrs: Record<string, string>; hull: GeoBox }[],
): { id: string; side: string; attrs: Record<string, string>; hull: GeoBox }[];
