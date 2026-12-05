import type { Tile } from "@/entities/game/types";
import { getRenderedStackFootprint } from "@/entities/geometry/renderedStackGeometry";
import { parsePlanetsFromCoords } from "@/entities/positioning/coordinateUtils";
import {
  centeredFootprint,
  createBounds,
  createReservedBounds,
  intersectionArea,
} from "@/entities/positioning/groundLayoutGeometry";
import type { Bounds, Point } from "@/entities/positioning/groundLayoutTypes";

/** Size of one pod and the distance between two in a row (board px). */
export const POD = { width: 36, height: 58, step: 40 };

/** How far from the middle of the planet a pod may stand, and how fine the search is. */
const REACH = 70;
const STEP = 5;

/** The place for a `width` x pod-height box round `middle` that covers least, the nearest first. */
function freeSpot(middle: Point, width: number, taken: Bounds[]) {
  const footprint = centeredFootprint(width, POD.height);
  let best = { x: 0, y: 0, covered: Infinity, cost: Infinity };
  for (let y = -REACH; y <= REACH; y += STEP) {
    for (let x = -REACH; x <= REACH; x += STEP) {
      if (Math.hypot(x, y) > REACH) continue;
      const box = createBounds({ x: middle.x + x, y: middle.y + y }, footprint);
      const covered = taken.reduce((sum, b) => sum + intersectionArea(box, b), 0);
      const cost = covered + Math.hypot(x, y);
      if (cost < best.cost) best = { x, y, covered, cost };
    }
  }
  return best;
}

/**
 * Where the Yin pods of one planet stand, from the middle of the planet: next to each other, or each in
 * its own gap when the planet is too crowded for a row. The planet names, the values, the unit counts
 * and the other planets of the system stay free (the boxes the board itself uses to place the units).
 */
export function podSpots(tile: Tile, planet: string, count: number): Point[] {
  const planets = parsePlanetsFromCoords(tile.systemId);
  const middle = planets.find((p) => p.name === planet);
  if (!middle) return [];
  const taken = [
    ...planets.flatMap(createReservedBounds),
    ...planets
      .filter((p) => p !== middle)
      // The square inside the disc: the corners round it are free space.
      .map((p) => createBounds(p, centeredFootprint(p.radius * 1.4, p.radius * 1.4))),
    ...tile.entityPlacements.map((s) => createBounds(s, getRenderedStackFootprint(s))),
  ];
  const row = freeSpot(middle, POD.width + (count - 1) * POD.step, taken);
  if (row.covered === 0) {
    return Array.from({ length: count }, (_, i) => ({ x: row.x + (i - (count - 1) / 2) * POD.step, y: row.y }));
  }
  const spots: Point[] = [];
  for (let i = 0; i < count; i++) {
    const { x, y } = freeSpot(middle, POD.width, taken);
    spots.push({ x, y });
    taken.push(createBounds({ x: middle.x + x, y: middle.y + y }, centeredFootprint(POD.width, POD.height)));
  }
  return spots;
}
