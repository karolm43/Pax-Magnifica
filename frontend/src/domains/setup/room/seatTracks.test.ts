import { describe, expect, it } from "vitest";
import { RANDOM_FACTION, type SetupSlot } from "../useSetupStore";
import { followSeats, NO_TRACKS, type TrackedSeat } from "./seatTracks";

const seat = (place: number, color: string, owner: string | null, patch: Partial<SetupSlot> = {}): TrackedSeat => ({
  owner,
  slot: {
    name: "",
    color,
    seat: place,
    factionId: RANDOM_FACTION,
    controlType: owner ? "HUMAN" : "BOT",
    difficulty: null,
    personality: null,
    ...patch,
  },
});

const HOST = seat(0, "red", "host");
const ANIA = seat(1, "blue", "m1");
const BOT_A = seat(2, "green", null);
const BOT_B = seat(3, "white", null);

const start = followSeats(NO_TRACKS, [HOST, ANIA, BOT_A, BOT_B]);
const [host, ania, botA, botB] = start.tracks;

describe("followSeats (T-0882)", () => {
  it("numbers four different seats", () => {
    expect(new Set(start.tracks).size).toBe(4);
  });

  it("a swap moves the track with the player, also between two bots and with the owners first", () => {
    expect(followSeats(start, [ANIA, HOST, BOT_A, BOT_B]).tracks).toEqual([ania, host, botA, botB]);
    expect(followSeats(start, [HOST, ANIA, BOT_B, BOT_A]).tracks).toEqual([host, ania, botB, botA]);
    // Owners arrive one render before the slots.
    const half = followSeats(start, [
      { ...HOST, owner: "m1" },
      { ...ANIA, owner: "host" },
      BOT_A,
      BOT_B,
    ]);
    expect(followSeats(half, [ANIA, HOST, BOT_A, BOT_B]).tracks).toEqual([ania, host, botA, botB]);
  });

  it("a new place or a new colour is not a new player, also when two seats trade it", () => {
    const place = [HOST, ANIA, seat(3, "green", null), seat(2, "white", null)];
    expect(followSeats(start, place).tracks).toEqual(start.tracks);
    const colour = [HOST, ANIA, seat(2, "white", null), seat(3, "green", null)];
    expect(followSeats(start, colour).tracks).toEqual(start.tracks);
  });

  it("fewer seats drop the last track, more seats get fresh ones", () => {
    const fewer = followSeats(start, [HOST, ANIA]);
    expect(fewer.tracks).toEqual([host, ania]);
    const more = followSeats(fewer, [HOST, ANIA, BOT_A]);
    expect(start.tracks).not.toContain(more.tracks[2]);
  });

  it("a seat keeps its track when its owner leaves and somebody else sits down", () => {
    const open = followSeats(start, [HOST, seat(1, "blue", null, { controlType: "HUMAN" }), BOT_A, BOT_B]);
    expect(open.tracks).toEqual(start.tracks);
    expect(followSeats(open, [HOST, seat(1, "blue", "m2"), BOT_A, BOT_B]).tracks).toEqual(start.tracks);
  });
});
