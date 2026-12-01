import {
  TILE_HEIGHT,
  TILE_WIDTH,
} from "@/entities/geometry/tilePositioning";
import { normalizeDegrees, snapTurns } from "@/entities/geometry/latticeRotation";
import type { Point } from "@/entities/data/types";

/**
 * Board perspective rotation.
 *
 * In a network game every player sits at their own edge of the table. The map is
 * one rigid hex lattice, so a turn by a whole 60° step about the home system
 * maps the board onto itself. The viewer's seat is moved to the requested screen
 * edge by turning tile *positions* (`GameData.boardTurns`), which is what lets
 * the painted tiles stay upright.
 *
 * Angles use the CSS convention: degrees, clockwise positive, screen Y grows
 * downwards.
 */
export type SeatSide = "top" | "bottom";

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

/**
 * Lattice turns (0…5) that bring `seat` to `side` of `center`.
 *
 * A seat that is not exactly on a lattice direction snaps to the nearest one,
 * so it can be off the requested edge by at most 30°.
 */
export function seatTurns(
  center: Point,
  seat: Point,
  side: SeatSide,
): number {
  return snapTurns(rotationAngleToSide(center, seat, side));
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
