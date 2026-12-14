/*
 * Pure faction-board model (T-0527): grouping by expansion, collapsed
 * variant families at their representative slot, taken markings, the
 * draw-two restriction to the active seat's dealt offers, and the
 * text/expansion filters.
 */
import { describe, expect, it } from "vitest";
import type { FactionInfo } from "@/api/useNewGame";
import { AVAILABLE_COLORS, RANDOM_FACTION } from "../useSetupStore";
import { buildFactionBoard, type FactionBoardSeat } from "./factionBoard";

function makeFaction(id: string, name: string, patch: Partial<FactionInfo> = {}): FactionInfo {
  return {
    id,
    name,
    source: "base",
    home_system: null,
    home_planets: [],
    starting_fleet: null,
    preferred_colours: [],
    starting_tech_options: [],
    starting_tech_amount: 0,
    starting_tech: [],
    abilities: [],
    faction_tech: [],
    leaders: [],
    units: [],
    promissory_notes: [],
    commodities: 4,
    complexity: "Low",
    breakthrough: null,
    starting_units: [],
    implemented: true,
    ...patch,
  } as FactionInfo;
}

const SOL = makeFaction("sol", "The Federation of Sol");
const HACAN = makeFaction("hacan", "The Emirates of Hacan", { source: "base" });
const ARBOREC = makeFaction("arborec", "The Arborec", { source: "pok", complexity: "Medium" });
const KELERESM = makeFaction("keleresm", "The Council Keleres - Mentak", { source: "codex3" });
const KELERESX = makeFaction("keleresx", "The Council Keleres - Xxcha", { source: "codex3" });
const KELERESA = makeFaction("keleresa", "The Council Keleres - Argent", { source: "codex3" });
const FACTIONS = [SOL, HACAN, ARBOREC, KELERESM, KELERESX, KELERESA];

function makeSeat(index: number, patch: Partial<FactionBoardSeat> = {}): FactionBoardSeat {
  return {
    index,
    factionId: RANDOM_FACTION,
    color: AVAILABLE_COLORS[index % AVAILABLE_COLORS.length],
    ...patch,
  };
}

describe("buildFactionBoard", () => {
  it("groups tiles by expansion in canonical order and flattens the preview order", () => {
    const board = buildFactionBoard({
      factions: FACTIONS,
      seats: [makeSeat(0), makeSeat(1)],
      activeSeat: 0,
      drawTwo: false,
    });

    expect(board.groups.map((g) => g.expansion)).toEqual(["base", "pok", "thunders_edge"]);
    // Names sorted within a group (the old picker's order).
    expect(board.groups[0].tiles.map((t) => t.name)).toEqual([
      "The Emirates of Hacan",
      "The Federation of Sol",
    ]);
    expect(board.order).toEqual(["hacan", "sol", "arborec", "keleresm"]);
  });

  it("collapses a variant family to one tile at its representative, named by the family", () => {
    const board = buildFactionBoard({
      factions: FACTIONS,
      seats: [makeSeat(0)],
      activeSeat: 0,
      drawTwo: false,
    });

    const keleresTiles = board.groups.flatMap((g) => g.tiles).filter((t) => t.id.startsWith("keleres"));
    expect(keleresTiles).toHaveLength(1);
    expect(keleresTiles[0]).toMatchObject({ id: "keleresm", name: "The Council Keleres" });
  });

  it("marks a tile taken by another seat holding the same family (any variant)", () => {
    const board = buildFactionBoard({
      factions: FACTIONS,
      seats: [makeSeat(0), makeSeat(1, { factionId: "keleresx" })],
      activeSeat: 0,
      drawTwo: false,
    });

    const tile = board.groups.flatMap((g) => g.tiles).find((t) => t.id === "keleresm")!;
    expect(tile.taken).toEqual({
      seatIndex: 1,
      label: "seat 2",
      colour: AVAILABLE_COLORS[1],
    });
  });

  it("does not mark the active seat's own faction taken", () => {
    const board = buildFactionBoard({
      factions: FACTIONS,
      seats: [makeSeat(0, { factionId: "sol" }), makeSeat(1)],
      activeSeat: 0,
      drawTwo: false,
    });

    const tile = board.groups.flatMap((g) => g.tiles).find((t) => t.id === "sol")!;
    expect(tile.taken).toBeNull();
  });

  it("shows only the active seat's dealt offers when draw two is live", () => {
    const board = buildFactionBoard({
      factions: FACTIONS,
      seats: [
        makeSeat(0, { offer: ["hacan", "sol"] }),
        makeSeat(1, { offer: ["arborec", "winnu"] }),
      ],
      activeSeat: 0,
      drawTwo: true,
    });

    expect(board.order).toEqual(["hacan", "sol"]);
    expect(board.groups.flatMap((g) => g.tiles).map((t) => t.id)).not.toContain("arborec");
  });

  it("reads offers from the explicit offers map over the seat projection", () => {
    const board = buildFactionBoard({
      factions: FACTIONS,
      seats: [makeSeat(0), makeSeat(1)],
      activeSeat: 1,
      drawTwo: true,
      offers: { "1": ["arborec", "sol"] },
      // The filter must not widen a live deal.
      filter: { text: "sol" },
    });

    expect([...board.order].sort()).toEqual(["arborec", "sol"]);
  });

  it("is preview-only when a deal is live but the active seat's offers are not projected", () => {
    const board = buildFactionBoard({
      factions: FACTIONS,
      seats: [makeSeat(0), makeSeat(1)],
      activeSeat: 1,
      drawTwo: true,
      // Only seat 0's offers are projected to this caller (T-0511): the
      // catalogue stays browsable, but seat 1 must not pick from it.
      offers: { "0": ["sol", "hacan"] },
    });

    expect(board.order).toContain("arborec");
    expect(board.order).toHaveLength(4);
    expect(board.previewOnly).toBe(true);
  });

  it("stays pickable before any deal (draw two on, nothing dealt yet)", () => {
    const board = buildFactionBoard({
      factions: FACTIONS,
      seats: [makeSeat(0), makeSeat(1)],
      activeSeat: 1,
      drawTwo: true,
    });

    expect(board.previewOnly).toBe(false);
    expect(board.order).toHaveLength(4);
  });

  it("is not preview-only for the dealt seat itself", () => {
    const board = buildFactionBoard({
      factions: FACTIONS,
      seats: [makeSeat(0, { offer: ["sol", "hacan"] }), makeSeat(1)],
      activeSeat: 0,
      drawTwo: true,
    });

    expect(board.previewOnly).toBe(false);
  });

  it("filters by text (name and id) and by expansion", () => {
    const byText = buildFactionBoard({
      factions: FACTIONS,
      seats: [makeSeat(0)],
      activeSeat: 0,
      drawTwo: false,
      filter: { text: "arborec" },
    });
    expect(byText.order).toEqual(["arborec"]);

    const byExpansion = buildFactionBoard({
      factions: FACTIONS,
      seats: [makeSeat(0)],
      activeSeat: 0,
      drawTwo: false,
      filter: { expansion: "pok" },
    });
    expect(byExpansion.groups.map((g) => g.expansion)).toEqual(["pok"]);
    expect(byExpansion.order).toEqual(["arborec"]);
  });

  it("carries complexity pips and the one-line summary on each tile", () => {
    const board = buildFactionBoard({
      factions: FACTIONS,
      seats: [makeSeat(0)],
      activeSeat: 0,
      drawTwo: false,
    });

    const arborec = board.groups.flatMap((g) => g.tiles).find((t) => t.id === "arborec")!;
    expect(arborec.complexity).toBe(2);
    expect(arborec.summary).toContain("4 commodities");
  });
});
