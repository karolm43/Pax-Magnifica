/*
 * The pure Milty lobby model (T-0536): extraction from the lobby view, the
 * snake order strip, whose turn it is (own seat vs host-for-any-seat), who
 * took/banned what, and the assembled map tiles. No React, no server.
 */
import { describe, expect, it } from "vitest";
import type { MiltySliceView } from "../../creator/miltySettings";
import {
  deriveMiltyModel,
  miltyMapStringFromLobby,
  miltyMapTiles,
  miltyPublicFromLobby,
  snakeOrder,
  type MiltyPublic,
  type MiltySeatPicks,
} from "./miltyView";

const emptyPicks = (): MiltySeatPicks[] =>
  Array.from({ length: 6 }, () => ({ slice: null, faction: null, position: null }));

function slice(tiles: string[]): MiltySliceView {
  return {
    tiles,
    value: 10,
    breakdown: [],
    optimal: { resources: 4, influence: 5, flex: 0 },
    features: { alpha: 0, beta: 0, otherWormholes: [], legendary: [], techSpecialties: [], anomalies: [] },
  };
}

const SLICES = ["a", "b", "c", "d", "e", "f", "g"].map((t) => slice([`${t}1`, `${t}2`, `${t}3`, `${t}4`, `${t}5`]));

function milty(patch: Partial<MiltyPublic> = {}): MiltyPublic {
  return {
    phase: "waiting",
    slices: SLICES,
    factions: ["sol", "hacan", "winnu", "nekro", "xxcha", "yin", "ardac", "barony", "creuss"],
    bansEnabled: false,
    banned: {},
    remainingFactions: ["sol", "hacan", "winnu", "nekro", "xxcha", "yin", "ardac", "barony", "creuss"],
    picks: emptyPicks(),
    order: [],
    currentTurn: null,
    legalActions: null,
    ...patch,
  };
}

const LABELS = ["Olek", "Anna", "Bot 3", "Bot 4", "Bot 5", "Bot 6"];

describe("miltyPublicFromLobby", () => {
  it("reads the top-level public draft and normalises slices", () => {
    const pub = milty();
    const got = miltyPublicFromLobby({ milty: pub, miltyMap: "0 0" });
    expect(got?.phase).toBe("waiting");
    expect(got?.slices).toHaveLength(7);
    expect(got?.slices[0].tiles).toEqual(["a1", "a2", "a3", "a4", "a5"]);
  });

  it("falls back to draft.milty and fills slice gaps", () => {
    const raw = { ...milty(), slices: [{ tiles: ["x"] } as unknown as MiltySliceView] };
    const got = miltyPublicFromLobby({ draft: { milty: raw } });
    expect(got?.slices[0].tiles).toEqual(["x"]);
    expect(got?.slices[0].optimal).toEqual({ resources: 0, influence: 0, flex: 0 });
    expect(got?.slices[0].features.alpha).toBe(0);
  });

  it("is null before acceptance (a guest sees nothing of the preview)", () => {
    expect(miltyPublicFromLobby({ milty: null, draft: null })).toBeNull();
    expect(miltyPublicFromLobby(null)).toBeNull();
    expect(miltyPublicFromLobby(undefined)).toBeNull();
  });

  it("keeps the map string precedence: top-level, draft, then the draft's own", () => {
    const pub = milty({ mapString: "own" });
    expect(miltyMapStringFromLobby({ miltyMap: "top", draft: { miltyMap: "draft" } }, pub)).toBe("top");
    expect(miltyMapStringFromLobby({ draft: { miltyMap: "draft" } }, pub)).toBe("draft");
    expect(miltyMapStringFromLobby({}, pub)).toBe("own");
    expect(miltyMapStringFromLobby(null, null)).toBe("");
  });
});

describe("snakeOrder", () => {
  it("is the order, reversed, then the order again", () => {
    expect(snakeOrder([2, 0, 1])).toEqual([2, 0, 1, 1, 0, 2, 2, 0, 1]);
  });
});

describe("deriveMiltyModel", () => {
  it("waiting: nobody acts, the strip waits for the host", () => {
    const model = deriveMiltyModel(milty(), { mySeat: 1, isHost: false, seatLabels: LABELS });
    expect(model.phaseLabel).toContain("waiting");
    expect(model.turnLine).toContain("Waiting for the host");
    expect(model.canAct).toBe(false);
    expect(model.orderItems).toEqual([]);
  });

  it("banning: the baner picks, everyone else waits with names", () => {
    const pub = milty({
      phase: "banning",
      bansEnabled: true,
      order: [1, 0, 2, 3, 4, 5],
      banned: { "1": "sol" },
      currentTurn: { seat: 0, action: "ban" },
      legalActions: { ban: ["hacan"], slice: [], faction: [], position: [] },
    });
    const mine = deriveMiltyModel(pub, { mySeat: 0, isHost: false, seatLabels: LABELS });
    expect(mine.canBan).toBe(true);
    expect(mine.turnLine).toContain("Your turn: ban a faction");
    expect(mine.bannedBy.get("sol")).toBe(1);
    expect(mine.orderItems[0].state).toBe("done");
    expect(mine.orderItems[1].state).toBe("current");

    const other = deriveMiltyModel(pub, { mySeat: 2, isHost: false, seatLabels: LABELS });
    expect(other.canBan).toBe(false);
    expect(other.turnLine).toContain("Waiting for seat 1 (Olek)");
    expect(other.kindsLeft).toEqual([]);
  });

  it("the host may act for any seat; a guest only for their own", () => {
    const pub = milty({
      phase: "picking",
      order: [2, 0, 1, 3, 4, 5],
      currentTurn: { seat: 2, action: "pick" },
      legalActions: { ban: [], slice: [0, 1], faction: ["sol"], position: [1, 2, 3, 4, 5, 6] },
    });
    const host = deriveMiltyModel(pub, { mySeat: 0, isHost: true, seatLabels: LABELS });
    expect(host.canAct).toBe(true);
    expect(host.actingSeat).toBe(2);
    expect(host.canPickSlice).toBe(true);
    expect(host.turnLine).toContain("for seat 3 (Bot 3)");

    const guest = deriveMiltyModel(pub, { mySeat: 0, isHost: false, seatLabels: LABELS });
    expect(guest.canAct).toBe(false);
    expect(guest.canPickSlice).toBe(false);
  });

  it("kinds left follow the acting seat's picks; takers are keyed by seat", () => {
    const picks = emptyPicks();
    picks[1] = { slice: 2, faction: "sol", position: null };
    const pub = milty({
      phase: "picking",
      order: [1, 0, 2, 3, 4, 5],
      picks,
      currentTurn: { seat: 1, action: "pick" },
    });
    const model = deriveMiltyModel(pub, { mySeat: 1, isHost: false, seatLabels: LABELS });
    expect(model.kindsLeft).toEqual(["position"]);
    expect(model.canPickPosition).toBe(true);
    expect(model.canPickSlice).toBe(false);
    expect(model.turnLine).toContain("pick a position");
    expect(model.sliceTaker.get(2)).toBe(1);
    expect(model.factionTaker.get("sol")).toBe(1);
    expect(model.seatSummaries[1].sliceLabel).toBe("C");
    expect(model.seatSummaries[1].isSpeaker).toBe(false);
    picks[1].position = 1;
    const speaker = deriveMiltyModel(pub, { mySeat: 1, isHost: false, seatLabels: LABELS });
    expect(speaker.seatSummaries[1].isSpeaker).toBe(true);
    expect(speaker.positionTaker.get(1)).toBe(1);
  });

  it("picking: the snake strip marks done prefix and current pick", () => {
    const picks = emptyPicks();
    picks[0] = { slice: 0, faction: null, position: null };
    picks[1] = { slice: 1, faction: null, position: null };
    const pub = milty({
      phase: "picking",
      order: [0, 1, 2, 3, 4, 5],
      picks,
      currentTurn: { seat: 2, action: "pick" },
    });
    const model = deriveMiltyModel(pub, { mySeat: 2, isHost: false, seatLabels: LABELS });
    const snake = model.orderItems.filter((i) => i.kind === "pick");
    expect(snake).toHaveLength(18);
    expect(snake[0].state).toBe("done");
    expect(snake[1].state).toBe("done");
    expect(snake[2].state).toBe("current");
    expect(snake[2].seat).toBe(2);
    expect(snake[6].seat).toBe(5);
    expect(snake[6].round).toBe(2);
    // Bans are off in this fixture: NO phantom ban chips ahead of the snake.
    expect(model.orderItems.filter((i) => i.kind === "ban")).toEqual([]);
    expect(model.orderItems).toHaveLength(18);
  });

  it("bans on: exactly one ban item per seat ahead of the snake", () => {
    const banned: Record<string, string> = {
      "0": "sol", "1": "hacan", "2": "winnu", "3": "nekro", "4": "xxcha", "5": "yin",
    };
    const pub = milty({
      phase: "picking",
      bansEnabled: true,
      banned,
      remainingFactions: ["ardac", "barony", "creuss"],
      order: [0, 1, 2, 3, 4, 5],
      currentTurn: { seat: 0, action: "pick" },
    });
    const model = deriveMiltyModel(pub, { mySeat: 0, isHost: false, seatLabels: LABELS });
    const bans = model.orderItems.filter((i) => i.kind === "ban");
    expect(bans).toHaveLength(6);
    expect(bans.every((i) => i.state === "done")).toBe(true);
    expect(model.orderItems).toHaveLength(24);
    expect(model.orderItems[6].kind).toBe("pick");
    expect(model.orderItems[6].state).toBe("current");

    // Mid-ban-round: the remaining bans are current/next, snake untouched.
    const mid = deriveMiltyModel(
      milty({
        phase: "banning",
        bansEnabled: true,
        banned: { "0": "sol", "1": "hacan" },
        order: [0, 1, 2, 3, 4, 5],
        currentTurn: { seat: 2, action: "ban" },
      }),
      { mySeat: 2, isHost: false, seatLabels: LABELS },
    );
    const midBans = mid.orderItems.filter((i) => i.kind === "ban");
    expect(midBans).toHaveLength(6);
    expect(midBans.map((i) => i.state)).toEqual(["done", "done", "current", "next", "next", "next"]);
  });

  it("done: the strip says the host can start the game and nobody acts", () => {
    const pub = milty({ phase: "done", order: [0, 1, 2, 3, 4, 5] });
    const model = deriveMiltyModel(pub, { mySeat: 0, isHost: true, seatLabels: LABELS });
    expect(model.isDone).toBe(true);
    expect(model.canAct).toBe(false);
    expect(model.turnLine).toContain("host can start the game");
    expect(model.orderItems.every((i) => i.state === "done")).toBe(true);
  });
});

describe("miltyMapTiles", () => {
  it("zips the 36-token map string with the board positions, skipping zeros", () => {
    const tokens = Array.from({ length: 36 }, () => "0");
    tokens[0] = "101"; // first ring-1 slot -> position 101
    tokens[17] = "66"; // last ring-2 slot -> position 212
    tokens[18] = "67"; // first ring-3 slot -> position 301
    const tiles = miltyMapTiles(tokens.join(" "));
    expect(tiles).toEqual([
      { position: "101", tile: "101" },
      { position: "212", tile: "66" },
      { position: "301", tile: "67" },
    ]);
  });

  it("is empty for a missing or all-zero map", () => {
    expect(miltyMapTiles("")).toEqual([]);
    expect(miltyMapTiles(undefined)).toEqual([]);
    expect(miltyMapTiles(Array(36).fill("0").join(" "))).toEqual([]);
  });
});
