import { describe, expect, it } from "vitest";
import { calculateTilePositions } from "@/entities/geometry/tilePositioning";
import type { GameData } from "@/entities/game/types";
import { boardGeometry, toBoardPoint, toClient, toPointer, type BoardGeometry } from "./boardPoint";

const ENTRIES = ["000:18", "101:20", "102:21", "204:22", "301:1", "310:2"];
const TURNS = [0, 1, 2, 3, 4, 5];
const ZOOMS = [0.4, 1];

function boardFor(turns: number): BoardGeometry {
  const tiles = calculateTilePositions(ENTRIES, 3, undefined, turns).map((t) => [
    t.ringPosition,
    { position: t.ringPosition, systemId: t.systemId, properties: { x: t.x, y: t.y } },
  ]);
  return boardGeometry({
    tiles: Object.fromEntries(tiles) as GameData["tiles"],
    ringCount: 3,
    tilePositions: ENTRIES,
    boardTurns: turns,
  });
}

const viewFor = (zoom: number) => ({ left: -130, top: 85, zoom });

describe("boardPoint", () => {
  it.each(TURNS.flatMap((turns) => ZOOMS.map((zoom) => [turns, zoom])))(
    "survives the round trip over a tile and beside the board (turns %i, zoom %f)",
    (turns, zoom) => {
      const board = boardFor(turns);
      const view = viewFor(zoom);
      for (const pointer of [
        { tile: "102", x: 40, y: -70 },
        { tile: "310", x: -100, y: 12.5 },
        { tile: null, x: 1400, y: -300 },
      ]) {
        const client = toClient(pointer, view, board)!;
        const back = toPointer(client, view, board);
        expect(back.tile).toBe(pointer.tile);
        expect(back.x).toBeCloseTo(pointer.x, 0);
        expect(back.y).toBeCloseTo(pointer.y, 0);
      }
    },
  );

  it.each(TURNS)("shows the same spot of the same tile to a viewer turned %i times", (turns) => {
    const sent = toPointer(
      toClient({ tile: "204", x: 55, y: 30 }, viewFor(1), boardFor(0))!,
      viewFor(1),
      boardFor(0),
    );
    const theirs = boardFor(turns);
    const seen = toClient(sent, viewFor(0.4), theirs)!;
    const tile = theirs.tiles.find((t) => t.position === "204")!;
    expect((seen.x - -130) / 0.4 - tile.x - 345 / 2).toBeCloseTo(55, 0);
    expect((seen.y - 85) / 0.4 - tile.y - 299 / 2).toBeCloseTo(30, 0);
  });

  it("turns a point beside the board with the viewer's board", () => {
    const { pivot } = boardFor(3);
    const opposite = toBoardPoint({ tile: null, x: 1000, y: 200 }, boardFor(3))!;
    expect(opposite.x).toBeCloseTo(pivot.x - 1000, 3);
    expect(opposite.y).toBeCloseTo(pivot.y - 200, 3);
  });

  it("knows no point for a tile that is not on this board", () => {
    expect(toBoardPoint({ tile: "999", x: 0, y: 0 }, boardFor(0))).toBeNull();
  });
});
