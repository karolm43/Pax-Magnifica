import type { Point } from "@/entities/data/types";
import type { GameData } from "@/entities/game/types";
import { rotatePoint } from "@/entities/geometry/latticeRotation";
import { tileOutline } from "@/entities/geometry/tileOutline";
import {
  TILE_HEIGHT,
  TILE_WIDTH,
  fractureYOffset,
  latticePivot,
} from "@/entities/geometry/tilePositioning";

/**
 * Where a player points, the same for every viewer (RULES.md 44.8): unscaled units from the centre
 * of ``tile``, or with ``tile: null`` a vector from the lattice pivot of the unrotated board.
 */
export type BoardPointer = { tile: string | null; x: number; y: number };

/** The board as THIS viewer sees it: tile corners already carry the viewer's turns. */
export type BoardGeometry = {
  tiles: { position: string; x: number; y: number; width: number; height: number }[];
  pivot: Point;
  /** 60-degree clockwise turns of this viewer's board. */
  turns: number;
};

/** The board on this viewer's screen: its top left corner (client px) and its zoom. */
export type BoardView = { left: number; top: number; zoom: number };

/** Neighbouring hexes leave a hairline between them; the pointer there still belongs to a tile. */
const HEX_SLACK = 1.02;

export function boardGeometry(
  gameData: Pick<GameData, "tiles" | "ringCount" | "tilePositions" | "boardTurns">,
): BoardGeometry {
  return {
    tiles: Object.values(gameData.tiles).map((tile) => {
      const { width, height } = tileOutline(tile.systemId);
      const { x, y } = tile.properties;
      return { position: tile.position, x, y, width, height };
    }),
    pivot: latticePivot(gameData.ringCount, fractureYOffset(gameData.tilePositions)),
    turns: gameData.boardTurns,
  };
}

/** 0 in the middle of a flat-top hex filling the box, 1 on its outline. */
function hexDistance(point: Point, tile: BoardGeometry["tiles"][number]): number {
  const halfWidth = tile.width / 2;
  const halfHeight = tile.height / 2;
  const dx = Math.abs(point.x - tile.x - halfWidth) / halfWidth;
  const dy = Math.abs(point.y - tile.y - halfHeight) / halfHeight;
  return Math.max(dy, dx + dy / 2);
}

const round1 = (value: number) => Math.round(value * 10) / 10;

/** Client point -> the pointer that travels to the other players. */
export function toPointer(client: Point, view: BoardView, board: BoardGeometry): BoardPointer {
  const point = {
    x: (client.x - view.left) / view.zoom,
    y: (client.y - view.top) / view.zoom,
  };
  let under: BoardGeometry["tiles"][number] | null = null;
  let nearest = HEX_SLACK;
  for (const tile of board.tiles) {
    const distance = hexDistance(point, tile);
    if (distance <= nearest) {
      nearest = distance;
      under = tile;
    }
  }
  if (under) {
    return {
      tile: under.position,
      x: round1(point.x - under.x - TILE_WIDTH / 2),
      y: round1(point.y - under.y - TILE_HEIGHT / 2),
    };
  }
  const unturned = rotatePoint(point, board.pivot, -board.turns * 60);
  return {
    tile: null,
    x: round1(unturned.x - board.pivot.x),
    y: round1(unturned.y - board.pivot.y),
  };
}

/** Pointer -> unscaled point on this viewer's board; null when the tile is not on it (yet). */
export function toBoardPoint(pointer: BoardPointer, board: BoardGeometry): Point | null {
  if (pointer.tile === null) {
    const { pivot, turns } = board;
    return rotatePoint({ x: pivot.x + pointer.x, y: pivot.y + pointer.y }, pivot, turns * 60);
  }
  const tile = board.tiles.find((t) => t.position === pointer.tile);
  if (!tile) return null;
  return { x: tile.x + TILE_WIDTH / 2 + pointer.x, y: tile.y + TILE_HEIGHT / 2 + pointer.y };
}

/** Pointer -> client point on this viewer's screen. */
export function toClient(
  pointer: BoardPointer,
  view: BoardView,
  board: BoardGeometry,
): Point | null {
  const point = toBoardPoint(pointer, board);
  return point && { x: view.left + point.x * view.zoom, y: view.top + point.y * view.zoom };
}
