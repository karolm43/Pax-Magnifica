import { tileAdjacencies } from "@/entities/data/tileAdjacencies";
import type { Tile } from "@/entities/game/types";
import { getHyperlaneActiveSides, isHyperlane } from "@/entities/game/hyperlaneUtils";
import { rotateHexSide } from "@/entities/geometry/latticeRotation";

type ControlOpenSides = Record<string, number[]>;

/**
 * Sides of each controlled tile that touch another tile of the same faction.
 *
 * Directions are board directions (0=N … 5=NW). When the board is turned to the
 * viewer, `boardTurns` shifts them to the screen edges they are painted on;
 * a direction still points at the same neighbour either way.
 */
export function computeControlOpenSides(
  tiles: Tile[],
  boardTurns: number = 0,
): ControlOpenSides {
  const tilesByPosition = new Map(tiles.map((tile) => [tile.position, tile]));
  const hyperlaneSidesByPosition = new Map<string, Set<number>>();
  const openSidesByPosition: ControlOpenSides = {};

  const getActiveSidesForPosition = (
    position: string,
    systemId: string
  ): Set<number> => {
    const cached = hyperlaneSidesByPosition.get(position);
    if (cached) return cached;

    const activeSides = getHyperlaneActiveSides(systemId);
    hyperlaneSidesByPosition.set(position, activeSides);
    return activeSides;
  };

  tiles.forEach((tile) => {
    const faction = tile.controlledBy;
    if (!faction) return;

    const adjacentPositions = tileAdjacencies[tile.position];
    if (!adjacentPositions) return;

    const openSides: number[] = [];
    const currentIsHyperlane = isHyperlane(tile.systemId);

    for (let direction = 0; direction < 6; direction++) {
      const adjacentPos = adjacentPositions[direction];
      if (!adjacentPos) continue;

      const adjacentTile = tilesByPosition.get(adjacentPos);
      if (!adjacentTile || adjacentTile.controlledBy !== faction) continue;

      if (currentIsHyperlane) {
        const activeSides = getActiveSidesForPosition(
          tile.position,
          tile.systemId
        );
        if (!activeSides.has(direction)) continue;
      }

      if (isHyperlane(adjacentTile.systemId)) {
        const neighborAdjacencies = tileAdjacencies[adjacentPos];
        if (!neighborAdjacencies) continue;
        const neighborSide = neighborAdjacencies.findIndex(
          (pos) => pos === tile.position
        );
        if (neighborSide === -1) continue;

        const activeSides = getActiveSidesForPosition(
          adjacentPos,
          adjacentTile.systemId
        );
        if (!activeSides.has(neighborSide)) continue;
      }

      openSides.push(rotateHexSide(direction, boardTurns));
    }

    openSidesByPosition[tile.position] = openSides;
  });

  return openSidesByPosition;
}
