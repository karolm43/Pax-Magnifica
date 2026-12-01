import { tileAdjacencies } from "@/entities/data/tileAdjacencies";
import { rotateHexSide } from "@/entities/geometry/latticeRotation";

/** Direction indices (0=N … 5=NW) per tile position whose border is "open". */
type OpenSidesResult = Record<string, number[]>;

/**
 * For each stat tile, the sides that face another stat tile. Open sides get
 * sparse internal borders; the rest get solid outer borders. `boardTurns` maps
 * the board directions onto the screen edges they are painted on.
 */
export function determineOpenSides(
  statTiles: string[],
  boardTurns: number = 0,
): OpenSidesResult {
  const result: OpenSidesResult = {};

  for (const tilePos of statTiles) {
    const adjacentPositions = tileAdjacencies[tilePos];
    if (!adjacentPositions) continue;

    const openSides: number[] = [];
    for (let direction = 0; direction < 6; direction++) {
      const adjacentPos = adjacentPositions[direction];
      if (adjacentPos && statTiles.includes(adjacentPos)) {
        openSides.push(rotateHexSide(direction, boardTurns));
      }
    }
    result[tilePos] = openSides;
  }

  return result;
}
