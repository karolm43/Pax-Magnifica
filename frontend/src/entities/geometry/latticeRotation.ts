import type { Point } from "@/entities/data/types";

/**
 * Exact 60° turns of the hex lattice.
 *
 * The board is one rigid hex lattice, so a turn by a multiple of 60° about a
 * hex centre maps every tile centre onto another tile centre. A viewer's seat
 * can therefore be moved to the top of the screen by turning tile positions
 * only: the tiles themselves stay upright, because the art (planets, printed
 * values, names) is not six-fold symmetric.
 *
 * Angles follow the CSS convention: degrees, clockwise positive, screen Y grows
 * downwards. Board directions run 0=N, 1=NE, 2=SE, 3=S, 4=SW, 5=NW.
 */
const SIDES = 6;
const DEGREES_PER_SIDE = 360 / SIDES;

/** Wraps any angle into `(-180, 180]`. */
export function normalizeDegrees(deg: number): number {
  const wrapped = ((deg % 360) + 360) % 360;
  return wrapped > 180 ? wrapped - 360 : wrapped;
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

/** Lattice turn in `angleDeg`, rounded to the nearest side: 0…5 turns of 60°. */
export function snapTurns(angleDeg: number): number {
  const turns = Math.round(angleDeg / DEGREES_PER_SIDE);
  return ((turns % SIDES) + SIDES) % SIDES;
}

/**
 * Board direction that faces `side` after `turns` clockwise lattice turns.
 *
 * The lattice itself does not change — a direction keeps pointing at the same
 * neighbour — but the screen edge that direction is drawn on moves with the
 * turn, so overlays paint a given direction on a different side of the hex.
 */
export function rotateHexSide(side: number, turns: number): number {
  return ((side + turns) % SIDES + SIDES) % SIDES;
}
