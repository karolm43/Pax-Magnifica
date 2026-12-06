import type { Tile } from "@/entities/game/types";
import { getRenderedStackFootprint } from "@/entities/geometry/renderedStackGeometry";
import { TILE_HEIGHT, TILE_WIDTH } from "@/entities/geometry/tilePositioning";
import { parsePlanetsFromCoords } from "@/entities/positioning/coordinateUtils";
import {
  centeredFootprint,
  createBounds,
  createReservedBounds,
  intersectionArea,
} from "@/entities/positioning/groundLayoutGeometry";
import type { Bounds, Point } from "@/entities/positioning/groundLayoutTypes";

/** Size of one shadow's box and the gap kept round it (board px). */
export const SHADOW = { size: 52, gap: 4 };

/** Ranks behind each real ship (the Baron's armada, rank after rank). */
export const LEGION_RANKS = 2;
/** Most shadows one system draws: restrained, so the system never turns into a black blot. */
export const LEGION_MAX = 8;

/** How far inside the hex edge a shadow stays, and how fine the search is. */
const INSET = 22;
const STEP = 6;
/** The system number in the lower right corner of every tile. */
const NUMBER: Bounds = { left: TILE_WIDTH - 120, right: TILE_WIDTH, top: TILE_HEIGHT - 52, bottom: TILE_HEIGHT };

/** True when (x, y), tile-local, lies inside the flat-topped hex shrunk by `INSET`. */
function insideHex(x: number, y: number): boolean {
  const r = TILE_WIDTH / 2 - INSET;
  const dx = Math.abs(x - TILE_WIDTH / 2);
  const dy = Math.abs(y - TILE_HEIGHT / 2);
  return dy <= (Math.sqrt(3) / 2) * r && Math.sqrt(3) * dx + dy <= Math.sqrt(3) * r;
}

/**
 * What an effect must never sit on in one tile (tile-local boxes): the planet discs, their names and
 * values, the unit stacks with their counts and the system number - the boxes the board itself uses.
 */
export function takenBoxes(tile: Tile, { planetDiscs = true, stacks = true } = {}): Bounds[] {
  const planets = parsePlanetsFromCoords(tile.systemId);
  return [
    NUMBER,
    ...planets.flatMap(createReservedBounds),
    // `planetDiscs: false` = the caller tests the round discs itself (`parsePlanetsFromCoords`).
    ...(planetDiscs ? planets.map((p) => createBounds(p, centeredFootprint(p.radius * 2, p.radius * 2))) : []),
    // `stacks: false` = the effect may pass under the unit stacks (Saar's glass band, T-0133).
    ...(stacks ? (tile.entityPlacements ?? []).map((s) => createBounds(s, getRenderedStackFootprint(s))) : []),
  ];
}

export type LegionShadow = { unit: string; rank: number; x: number; y: number };

/**
 * Where the shadows of Void Transference stand in one system (Letnev hero, T-0133): `LEGION_RANKS`
 * shadows for each real non-fighter ship of the owner there (`ships`), at most `LEGION_MAX`, the
 * first rank nearest to the fleet. Only free space counts: the planets, their names and values, the
 * unit stacks with their counts and the system number stay uncovered (the boxes the board itself
 * uses, as `podSpots` does). A shadow with no free place is left out, never drawn over something.
 * Offsets are from the tile centre.
 */
export function legionSpots(tile: Tile, ships: string[]): LegionShadow[] {
  if (ships.length === 0) return [];
  const taken = takenBoxes(tile);
  // The fleet the shadows gather behind: the owner's space stacks, else the system centre.
  const fleet = (tile.entityPlacements ?? []).filter((s) => !s.planetName && ships.includes(s.entityId));
  const anchor: Point = fleet.length
    ? { x: fleet.reduce((sum, s) => sum + s.x, 0) / fleet.length, y: fleet.reduce((sum, s) => sum + s.y, 0) / fleet.length }
    : { x: TILE_WIDTH / 2, y: TILE_HEIGHT / 2 };
  const box = centeredFootprint(SHADOW.size + SHADOW.gap, SHADOW.size + SHADOW.gap);
  const wanted = Math.min(LEGION_MAX, ships.length * LEGION_RANKS);
  const spots: LegionShadow[] = [];
  for (let i = 0; i < wanted; i++) {
    let best: Point | undefined;
    let bestCost = Infinity;
    for (let y = 0; y <= TILE_HEIGHT; y += STEP) {
      for (let x = 0; x <= TILE_WIDTH; x += STEP) {
        if (!insideHex(x, y)) continue;
        const here = createBounds({ x, y }, box);
        if (taken.some((b) => intersectionArea(here, b) > 0)) continue;
        const cost = Math.hypot(x - anchor.x, y - anchor.y);
        if (cost < bestCost) {
          bestCost = cost;
          best = { x, y };
        }
      }
    }
    if (!best) break;
    taken.push(createBounds(best, box));
    spots.push({
      unit: ships[i % ships.length],
      rank: Math.floor(i / ships.length),
      x: best.x - TILE_WIDTH / 2,
      y: best.y - TILE_HEIGHT / 2,
    });
  }
  return spots;
}
