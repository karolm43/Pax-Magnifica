import { TILE_COORDINATES } from "@/entities/data/tileCoordinates";
import { HEX_VERTICES } from "@/entities/positioning/constants";
import type { Point } from "@/entities/data/types";
import { rotatePoint } from "./latticeRotation";

type TilePosition = {
  systemId: string;
  ringPosition: string;
  x: number;
  y: number;
};

// Magic constants from the Java codebase
const HORIZONTAL_TILE_SPACING = 260;
const SPACE_FOR_TILE_HEIGHT = 300;
export const TILE_HEIGHT = 299;
export const TILE_WIDTH = 345;
const EXTRA_X = 300;
const EXTRA_Y = 300;
const TILE_PADDING = 100;
const RING_MAX_COUNT = 8;
const RING_MIN_COUNT = 3;
/** Ring position of the home system: the middle of the lattice. */
const HOME_POSITION = "000";
/**
 * O ile przesuwamy PLANSZĘ (kafle i pola graczy) w dół, gdy The Fracture jest w grze.
 *
 * Fracture leży u GÓRY, nad planszą i polami graczy. Bump 400 kładzie go na tej samej siatce
 * heksów co pola graczy, w sąsiednich komórkach (decyzja użytkownika 2026-11-23: „przyklej do
 * gracza nr 1 od góry bez przerwy”): frac3/frac4/frac5 stykają się z polem gracza 1, frac1 i
 * frac7 z polami graczy 6 i 2. Odstęp pionowy sąsiadów = 300 = SPACE_FOR_TILE_HEIGHT, więc
 * kafle się nie nachodzą (test w tilePositioning.test.ts). Policzone dla mapy 3-pierścieniowej.
 */
export const FRACTURE_Y_BUMP = 400;
/**
 * Przesunięcie Mallice (róg `tl`), gdy Fracture jest w grze: bez Fracture Mallice wisi nad
 * polem gracza 6, ale to miejsce zajmuje frac1. Decyzja użytkownika 2026-11-23: Mallice niżej,
 * przy planszy. Kafel spiralny jest większy od heksa (416x386, środek kształtu = +208,+193),
 * więc stawiamy go w lewo od frac1 i pola gracza 6 tak, by kształt ich nie nachodził
 * (test w tilePositioning.test.ts).
 */
const MALLICE_BESIDE_FRACTURE = { x: -398, y: 187 };
/** Fracture jest uniesiony o tyle względem współrzędnych bazowych (niezależnie od bumpu). */
const FRACTURE_TOP_LIFT = 50;

/** SVG path tracing the hex outline in tile-local coordinates. */
export const HEX_PATH = `${HEX_VERTICES.map(
  ({ x, y }, index) => `${index === 0 ? "M" : "L"} ${x} ${y}`,
).join(" ")} Z`;

export const HEXAGON_EDGE_MIDPOINTS = [
  {
    x: TILE_WIDTH / 2,
    y: 0,
  },
  {
    x: (7 * TILE_WIDTH) / 8,
    y: TILE_HEIGHT / 4,
  },
  {
    x: (3 * TILE_WIDTH) / 4,
    y: (7 * TILE_HEIGHT) / 8,
  },
  {
    x: TILE_WIDTH / 2,
    y: TILE_HEIGHT,
  },
  {
    x: TILE_WIDTH / 8,
    y: (3 * TILE_HEIGHT) / 4,
  },
  {
    x: TILE_WIDTH / 8,
    y: TILE_HEIGHT / 4,
  },
];

function normalizeRingCount(ringCount: number): number {
  return Math.max(Math.min(ringCount, RING_MAX_COUNT), RING_MIN_COUNT);
}

const FRACTURE_POSITIONS = ["frac1", "frac2", "frac3", "frac4", "frac5", "frac6", "frac7"];

/** True when all seven fracture positions appear in the "position:systemId" entries. */
function isFractureInPlay(tilePositions: string[]): boolean {
  const positionSet = new Set(
    tilePositions.map((entry) => entry.split(":")[0])
  );
  return FRACTURE_POSITIONS.every((pos) => positionSet.has(pos));
}

function getBaseCoordinates(position: string): { x: number; y: number } {
  const coords = TILE_COORDINATES[position];
  if (!coords) {
    throw new Error(`Unknown position: ${position}`);
  }
  return { ...coords };
}

function applyRingAdjustments(
  x: number,
  y: number,
  position: string,
  ringCount: number,
  fractureYbump: number = 0
): { x: number; y: number } {
  const normalizedRingCount = normalizeRingCount(ringCount);

  // For 3-ring maps, add extra horizontal spacing
  if (normalizedRingCount === RING_MIN_COUNT) {
    x += HORIZONTAL_TILE_SPACING;
  }

  // For maps smaller than max size, adjust positioning
  if (normalizedRingCount < RING_MAX_COUNT) {
    const lower = RING_MAX_COUNT - normalizedRingCount;

    // Special handling for corner positions
    const lowerPos = position.toLowerCase();
    if (lowerPos === "tl") {
      y -= 150;
      if (fractureYbump > 0) {
        x += MALLICE_BESIDE_FRACTURE.x;
        y += fractureYbump + MALLICE_BESIDE_FRACTURE.y;
      }
    } else if (lowerPos === "bl") {
      y -= lower * SPACE_FOR_TILE_HEIGHT * 2 - 150;
      y += fractureYbump;
    } else if (lowerPos === "tr") {
      x -= lower * HORIZONTAL_TILE_SPACING * 2;
      y -= 150;
    } else if (lowerPos === "br") {
      x -= lower * HORIZONTAL_TILE_SPACING * 2;
      y -= lower * SPACE_FOR_TILE_HEIGHT * 2 - 150;
      y += fractureYbump;
    } else if (position.startsWith("frac")) {
      // Fracture positions: special handling matching Java implementation
      x -= lower * HORIZONTAL_TILE_SPACING;
      y -= FRACTURE_TOP_LIFT; // stała pozycja: nie zależy od przesunięcia planszy
    } else {
      // Regular tiles: center the map by reducing coordinates
      x -= lower * HORIZONTAL_TILE_SPACING;
      y -= lower * SPACE_FOR_TILE_HEIGHT;
      y += fractureYbump;
    }
  }

  return { x, y };
}

function applyFinalPadding(x: number, y: number): { x: number; y: number } {
  return {
    x: x + EXTRA_X - TILE_PADDING,
    y: y + EXTRA_Y - TILE_PADDING,
  };
}

/**
 * Pivot of a 60° lattice turn: the centre of the home system (`000`).
 *
 * Turning about a tile centre keeps every tile centre on the lattice, so tiles
 * stay aligned with each other and the home system does not move.
 */
export function latticePivot(
  ringCount: number | undefined,
  fractureYbump: number = 0,
): Point {
  const { x, y } = calculateSingleTilePosition(
    HOME_POSITION,
    ringCount,
    fractureYbump,
  );
  return { x: x + TILE_WIDTH / 2, y: y + TILE_HEIGHT / 2 };
}

/** Sub-pixel noise from `cos 60°` is never meaningful on a tile grid. */
function round2(value: number): number {
  return Math.round(value * 100) / 100;
}

/**
 * A tile top-left corner after `turns` 60° clockwise lattice turns about `pivot`.
 *
 * The painted hex is symmetric, so its own outline does not turn; only its
 * place on the board does. Returning a corner keeps every consumer on the same
 * convention it already uses (`properties`, `left`/`top` styles).
 */
export function turnTileTopLeft(
  topLeft: Point,
  pivot: Point,
  turns: number,
): Point {
  if (turns === 0) return { ...topLeft };
  const turned = rotatePoint(
    { x: topLeft.x + TILE_WIDTH / 2, y: topLeft.y + TILE_HEIGHT / 2 },
    pivot,
    turns * 60,
  );
  return {
    x: round2(turned.x - TILE_WIDTH / 2),
    y: round2(turned.y - TILE_HEIGHT / 2),
  };
}

function calculateSingleTilePosition(
  position: string,
  ringCount: number = 3,
  fractureYbump: number = 0,
  turns: number = 0
): { x: number; y: number } {
  const baseCoords = getBaseCoordinates(position);
  const adjustedCoords = applyRingAdjustments(
    baseCoords.x,
    baseCoords.y,
    position,
    ringCount,
    fractureYbump
  );
  const padded = applyFinalPadding(adjustedCoords.x, adjustedCoords.y);
  if (turns === 0) return padded;
  return turnTileTopLeft(padded, latticePivot(ringCount, fractureYbump), turns);
}

/**
 * Positions "position:systemId" entries on the board. The fracture Y offset is
 * detected from the entries unless passed explicitly.
 */
const calculateTilePositions = (
  inputData: string[],
  ringCount: number = 3,
  fractureYbump?: number,
  /** 60° clockwise lattice turns that bring the viewer's seat to the top. */
  turns: number = 0
): TilePosition[] => {
  const finalFractureYbump = fractureYbump ?? getFractureYBump(inputData);

  return inputData.map((entry) => {
    const [position, systemId] = entry.split(":");
    const coordinates = calculateSingleTilePosition(
      position,
      ringCount,
      finalFractureYbump,
      turns
    );

    return {
      systemId,
      ringPosition: position,
      x: coordinates.x,
      y: coordinates.y,
    };
  });
};

function getFractureYBump(tilePositions: string[] | undefined): number {
  return tilePositions && isFractureInPlay(tilePositions) ? FRACTURE_Y_BUMP : 0;
}

/**
 * How far The Fracture pushes the whole painted board (tiles and seat areas)
 * down. Shared by every caller that has to reproduce the board pivot.
 */
export function fractureYOffset(
  tilePositions: string[] | undefined,
): number {
  return getFractureYBump(tilePositions);
}

/**
 * Positions a player's stat tiles, shifted the same way as the map's tiles
 * when the fracture is in play, and turned with the same lattice rotation.
 */
function calculateStatTilePositions(
  statPositions: string[],
  ringCount: number | undefined,
  gameTilePositions: string[] | undefined,
  turns: number = 0,
): TilePosition[] {
  return calculateTilePositions(
    statPositions.map((position) => `${position}:stat_${position}`),
    ringCount,
    getFractureYBump(gameTilePositions),
    turns,
  );
}

export {
  calculateTilePositions,
  calculateSingleTilePosition,
  calculateStatTilePositions,
  isFractureInPlay,
  type TilePosition,
};
