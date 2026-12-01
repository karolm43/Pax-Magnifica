import { describe, expect, it } from "vitest";
import { TILE_HEIGHT, TILE_WIDTH } from "@/entities/geometry/tilePositioning";
import {
  calculateStatTilePositions,
  calculateTilePositions,
  latticePivot,
  turnTileTopLeft,
} from "@/entities/geometry/tilePositioning";
import {
  boardCenter,
  boardTransform,
  rotatePoint,
  rotatedBounds,
  rotationAngleToSide,
  rotationTranslate,
  seatAnchorFromTiles,
  seatTurns,
} from "./boardRotation";

/** Mapa 6p (3 pierścienie) z gry testowej: plansza, Creuss w rogu. */
const BOARD = [
  "000:18", "101:29", "102:33", "103:72", "104:117", "105:46", "106:76",
  "201:49", "202:115", "203:59", "204:116", "205:35", "206:80", "207:69", "208:25",
  "209:110", "210:105", "211:36", "212:79", "301:08", "302:39", "303:45", "304:54",
  "305:64", "306:60", "307:53", "308:47", "309:100", "310:17", "311:43", "312:24",
  "313:96a", "314:78", "315:67", "316:95", "317:23", "318:102", "br:51", "tl:82a",
];
/** Stat areas of players 1..6, in seat order from player 1 at the top. */
const SEATS = [
  ["401", "402", "424"],
  ["405", "404", "406"],
  ["409", "408", "410"],
  ["413", "412", "414"],
  ["417", "416", "418"],
  ["421", "420", "422"],
];

describe("rotationAngleToSide", () => {
  const center = { x: 0, y: 0 };

  it("leaves a seat that already sits above the centre alone", () => {
    expect(rotationAngleToSide(center, { x: 0, y: -100 }, "top")).toBeCloseTo(0);
    expect(rotationAngleToSide(center, { x: 0, y: 100 }, "bottom")).toBeCloseTo(0);
  });

  it("turns a seat on the right to the top and to the bottom", () => {
    expect(rotationAngleToSide(center, { x: 100, y: 0 }, "top")).toBeCloseTo(-90);
    expect(rotationAngleToSide(center, { x: 100, y: 0 }, "bottom")).toBeCloseTo(90);
  });

  it("turns a seat below the centre all the way up", () => {
    expect(Math.abs(rotationAngleToSide(center, { x: 0, y: 100 }, "top"))).toBe(180);
  });
});

describe("seatAnchorFromTiles", () => {
  it("averages the centres of a stat area's hexes", () => {
    const anchor = seatAnchorFromTiles([
      { x: 0, y: 0 },
      { x: 200, y: 0 },
      { x: 100, y: 200 },
    ]);
    expect(anchor).not.toBeNull();
    expect(anchor?.x).toBeCloseTo((0 + 200 + 100) / 3 + TILE_WIDTH / 2);
    expect(anchor?.y).toBeCloseTo(200 / 3 + TILE_HEIGHT / 2);
  });

  it("has no anchor without stat tiles", () => {
    expect(seatAnchorFromTiles([])).toBeNull();
  });
});

describe("boardTransform", () => {
  it("maps every point to zoom * (center + R * (p - center))", () => {
    const center = { x: 300, y: 200 };
    const zoom = 0.4;
    const angle = 60;
    const translate = rotationTranslate(center, angle, zoom);

    for (const point of [
      { x: 0, y: 0 },
      { x: 300, y: 200 },
      { x: 100, y: 700 },
    ]) {
      const clockwise = rotatePoint(point, center, angle);
      const expected = {
        x: zoom * clockwise.x,
        y: zoom * clockwise.y,
      };
      const actual = {
        x: translate.x + zoom * rotatePoint(point, { x: 0, y: 0 }, angle).x,
        y: translate.y + zoom * rotatePoint(point, { x: 0, y: 0 }, angle).y,
      };
      expect(actual.x).toBeCloseTo(expected.x);
      expect(actual.y).toBeCloseTo(expected.y);
    }
  });

  it("renders a CSS transform that keeps the scale", () => {
    expect(boardTransform({ x: 10, y: 20 }, 30, 0.5)).toContain("rotate(30deg)");
    expect(boardTransform({ x: 10, y: 20 }, 30, 0.5)).toContain("scale(0.5)");
  });
});

describe("rotatedBounds", () => {
  const bounds = { left: 100, right: 500, top: 100, bottom: 300 };

  it("is the original box when nothing is rotated", () => {
    expect(rotatedBounds(bounds, boardCenter(bounds), 0)).toEqual(bounds);
  });

  it("covers every rotated corner", () => {
    const center = boardCenter(bounds);
    const angle = 45;
    const rotated = rotatedBounds(bounds, center, angle);
    const corners = [
      { x: bounds.left, y: bounds.top },
      { x: bounds.right, y: bounds.top },
      { x: bounds.right, y: bounds.bottom },
      { x: bounds.left, y: bounds.bottom },
    ];
    for (const corner of corners) {
      const point = rotatePoint(corner, center, angle);
      expect(point.x).toBeGreaterThanOrEqual(rotated.left - 1e-6);
      expect(point.x).toBeLessThanOrEqual(rotated.right + 1e-6);
      expect(point.y).toBeGreaterThanOrEqual(rotated.top - 1e-6);
      expect(point.y).toBeLessThanOrEqual(rotated.bottom + 1e-6);
    }
    expect(rotated.right - rotated.left).toBeGreaterThan(
      bounds.right - bounds.left,
    );
  });
});

describe("seatTurns", () => {
  const pivot = latticePivot(3, 0);

  const anchorOf = (seat: string[]) =>
    seatAnchorFromTiles(calculateStatTilePositions(seat, 3, BOARD))!;

  it("pivots on the centre of the home system", () => {
    const home = calculateTilePositions(BOARD, 3).find(
      (tile) => tile.ringPosition === "000",
    )!;
    expect(pivot.x).toBeCloseTo(home.x + TILE_WIDTH / 2, 6);
    expect(pivot.y).toBeCloseTo(home.y + TILE_HEIGHT / 2, 6);
  });

  it.each(SEATS.map((seat, index) => [index + 1, seat] as const))(
    "brings seat %i to the top and to the bottom of the screen",
    (_seatNumber, seat) => {
      // The seat anchors of the six-player layout sit on lattice directions,
      // so the snapped turn leaves them within a fraction of a degree.
      const tolerance = Math.tan((1 * Math.PI) / 180);
      const anchor = anchorOf(seat);
      const toTop = seatTurns(pivot, anchor, "top");
      const up = rotatePoint(anchor, pivot, toTop * 60);
      expect(up.y - pivot.y).toBeLessThan(0);
      expect(Math.abs(up.x - pivot.x)).toBeLessThanOrEqual(
        Math.abs(up.y - pivot.y) * tolerance,
      );

      const toBottom = seatTurns(pivot, anchor, "bottom");
      const down = rotatePoint(anchor, pivot, toBottom * 60);
      expect(down.y - pivot.y).toBeGreaterThan(0);
      expect(Math.abs(down.x - pivot.x)).toBeLessThanOrEqual(
        Math.abs(down.y - pivot.y) * tolerance,
      );
    },
  );

  it("snaps every seat of the six-player layout to its own turn", () => {
    const turns = SEATS.map((seat) => seatTurns(pivot, anchorOf(seat), "top"));
    expect(new Set(turns).size).toBe(SEATS.length);
  });
});

describe("turnTileTopLeft", () => {
  const pivot = { x: 1000, y: 800 };

  it("keeps the top-left corner of a tile without turns", () => {
    expect(turnTileTopLeft({ x: 40, y: 60 }, pivot, 0)).toEqual({ x: 40, y: 60 });
  });

  it("keeps a tile whose centre is the pivot in place", () => {
    const topLeft = {
      x: pivot.x - TILE_WIDTH / 2,
      y: pivot.y - TILE_HEIGHT / 2,
    };
    const turned = turnTileTopLeft(topLeft, pivot, 3);
    expect(turned.x).toBeCloseTo(topLeft.x, 2);
    expect(turned.y).toBeCloseTo(topLeft.y, 2);
  });

  it("moves the northern neighbour one cell clockwise", () => {
    const topLeft = {
      x: pivot.x - TILE_WIDTH / 2,
      y: pivot.y - TILE_HEIGHT / 2 - 300,
    };
    const turned = turnTileTopLeft(topLeft, pivot, 1);
    const centre = {
      x: turned.x + TILE_WIDTH / 2 - pivot.x,
      y: turned.y + TILE_HEIGHT / 2 - pivot.y,
    };
    // A turn of 60° clockwise sends north (0, -300) to (300·sin 60°, -150).
    expect(centre.x).toBeCloseTo((300 * Math.sqrt(3)) / 2, 1);
    expect(centre.y).toBeCloseTo(-150, 1);
  });
});
