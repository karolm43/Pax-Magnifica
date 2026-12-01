import {
  TILE_HEIGHT,
  TILE_WIDTH,
} from "@/entities/geometry/tilePositioning";

/**
 * Board perspective rotation.
 *
 * In a network game every player sits at their own edge of the table. The map is
 * one rigid hex lattice, so instead of re-laying the tiles out (which would move
 * systems and break every position-keyed API call) the whole painted board is
 * turned about its centre. A tile that is `60°` away from the viewer's seat ends
 * up on the requested side of the screen.
 *
 * Angles use the CSS convention: degrees, clockwise positive, screen Y grows
 * downwards.
 */
export type SeatSide = "top" | "bottom";

export type Point = { x: number; y: number };

export type BoardRotation = {
  /** Clockwise rotation applied to the painted board, in degrees. */
  angleDeg: number;
  /** Rotation pivot in unscaled board coordinates. */
  center: Point;
};

export type BoardBounds = {
  left: number;
  right: number;
  top: number;
  bottom: number;
};

/** Wraps any angle into `(-180, 180]`, the range CSS rotate accepts cleanly. */
export function normalizeDegrees(deg: number): number {
  const wrapped = ((deg % 360) + 360) % 360;
  return wrapped > 180 ? wrapped - 360 : wrapped;
}

/** Pivot of the painted board (tiles plus stat areas), in unscaled coordinates. */
export function boardCenter(bounds: BoardBounds): Point {
  return {
    x: (bounds.left + bounds.right) / 2,
    y: (bounds.top + bounds.bottom) / 2,
  };
}

/**
 * Angle that turns `seat` to `side` of `center`.
 *
 * A point at screen angle `phi = atan2(dy, dx)` moves to `phi + angle` after a
 * clockwise CSS rotation, so aiming at straight up (`-90°`) or straight down
 * (`+90°`) gives `angle = target - phi`.
 */
export function rotationAngleToSide(
  center: Point,
  seat: Point,
  side: SeatSide,
): number {
  const phi =
    Math.atan2(seat.y - center.y, seat.x - center.x) * (180 / Math.PI);
  const target = side === "top" ? -90 : 90;
  return normalizeDegrees(target - phi);
}

/** Rotates a point clockwise around `center` by `angleDeg`. */
export function rotatePoint(
  point: Point,
  center: Point,
  angleDeg: number,
): Point {
  const radians = (angleDeg * Math.PI) / 180;
  const cos = Math.cos(radians);
  const sin = Math.sin(radians);
  const dx = point.x - center.x;
  const dy = point.y - center.y;
  return {
    x: center.x + dx * cos - dy * sin,
    y: center.y + dx * sin + dy * cos,
  };
}

/**
 * Anchor of a player's seat: the centre of their stat-area hexes.
 *
 * `calculateStatTilePositions` returns the top-left corner of every stat hex, so
 * adding half a tile gives the centre. The average of the three hexes points
 * away from the board centre in the direction of the player's home slot.
 */
export function seatAnchorFromTiles(
  tiles: ReadonlyArray<{ x: number; y: number }>,
): Point | null {
  if (tiles.length === 0) return null;
  const sum = tiles.reduce(
    (acc, tile) => ({
      x: acc.x + tile.x + TILE_WIDTH / 2,
      y: acc.y + tile.y + TILE_HEIGHT / 2,
    }),
    { x: 0, y: 0 },
  );
  return { x: sum.x / tiles.length, y: sum.y / tiles.length };
}

/**
 * Axis-aligned box of the painted extents after rotation.
 *
 * The painted corners are turned about `center`; the scrollable board needs the
 * resulting box because a rotated board reaches outside the unrotated one. The
 * wrapper reserves the negative part (above/left of the scroll origin) as
 * margin, since scrolling cannot reach content dragged above or left of it.
 */
export function rotatedBounds(
  bounds: BoardBounds,
  center: Point,
  angleDeg: number,
): BoardBounds {
  if (angleDeg === 0) return { ...bounds };
  const corners = [
    { x: bounds.left, y: bounds.top },
    { x: bounds.right, y: bounds.top },
    { x: bounds.right, y: bounds.bottom },
    { x: bounds.left, y: bounds.bottom },
  ].map((corner) => rotatePoint(corner, center, angleDeg));
  const xs = corners.map((corner) => corner.x);
  const ys = corners.map((corner) => corner.y);
  return {
    left: Math.min(...xs),
    right: Math.max(...xs),
    top: Math.min(...ys),
    bottom: Math.max(...ys),
  };
}

/**
 * CSS translate that keeps the pivot at `center` under `rotate(...) scale(zoom)`.
 *
 * With `transform-origin: 0 0` the transform maps a local point `p` to
 * `translate + zoom · R · p`, while the board must become
 * `zoom · (center + R · (p − center))`. Subtracting gives
 * `translate = zoom · (center − R · center)`, with `R` about the origin.
 */
export function rotationTranslate(
  center: Point,
  angleDeg: number,
  zoom: number,
): Point {
  const rotatedCenter = rotatePoint(center, { x: 0, y: 0 }, angleDeg);
  return {
    x: (center.x - rotatedCenter.x) * zoom,
    y: (center.y - rotatedCenter.y) * zoom,
  };
}

/** Full CSS transform for a board scaled by `zoom` and turned about `center`. */
export function boardTransform(
  center: Point,
  angleDeg: number,
  zoom: number,
): string {
  const offset = rotationTranslate(center, angleDeg, zoom);
  return `translate(${offset.x}px, ${offset.y}px) rotate(${angleDeg}deg) scale(${zoom})`;
}
