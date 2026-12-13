import { describe, expect, it } from "vitest";
import {
  EMPTY_LOBBY_FILTERS,
  filterListings,
  filterSaves,
  freeSeatCount,
  partitionListings,
  tabCounts,
  type LobbyFilters,
} from "./lobbyFilters";
import type { LobbyListing, SaveEntry } from "./useLobby";

const lobby = (over: Partial<LobbyListing>): LobbyListing => ({
  id: "a",
  name: "Friday game",
  host_name: "Ania",
  players: 1,
  capacity: 4,
  bots: 0,
  status: "open",
  url: "http://10.147.17.5:8000",
  own: false,
  vps_to_win: 10,
  map_kind: "default",
  tags: ["pok"],
  round: null,
  phase: null,
  last_move_at: null,
  seats: [],
  spectators: 0,
  ...over,
});

const save = (over: Partial<SaveEntry>): SaveEntry => ({
  name: "friday",
  modified: 0,
  round_number: 2,
  phase: "action",
  players: ["Ania", "Olek"],
  broken: false,
  current: false,
  ...over,
});

const filters = (over: Partial<LobbyFilters>): LobbyFilters => ({ ...EMPTY_LOBBY_FILTERS, ...over });

describe("lobbyFilters", () => {
  it("partitions running games onto Watch and the rest onto Open", () => {
    const rows = [lobby({ id: "a" }), lobby({ id: "b", status: "full" }), lobby({ id: "c", status: "in_game" })];
    const { open, watch } = partitionListings(rows);
    expect(open.map((r) => r.id)).toEqual(["a", "b"]);
    expect(watch.map((r) => r.id)).toEqual(["c"]);
    expect(tabCounts(rows, [save({}), save({ name: "x" })])).toEqual({ open: 2, yours: 2, watch: 1 });
  });

  it("search matches lobby and host names, case-insensitively", () => {
    const rows = [lobby({ id: "a" }), lobby({ id: "b", name: "Other", host_name: "Bob" })];
    expect(filterListings(rows, filters({ query: "bob" })).map((r) => r.id)).toEqual(["b"]);
    expect(filterListings(rows, filters({ query: "FRIDAY" })).map((r) => r.id)).toEqual(["a"]);
    expect(filterListings(rows, filters({ query: "zzz" }))).toEqual([]);
    expect(filterListings(rows, filters({ query: "  " }))).toHaveLength(2);
  });

  it("free-seats filter keeps only rows with a known free seat", () => {
    const rows = [
      lobby({ id: "a", players: 1, capacity: 4 }),
      lobby({ id: "b", players: 4, capacity: 4 }),
      lobby({ id: "c", players: 1, capacity: null }),
    ];
    expect(freeSeatCount(rows[2])).toBeNull();
    expect(filterListings(rows, filters({ freeSeats: true })).map((r) => r.id)).toEqual(["a"]);
  });

  it("VP target, map kind and tags narrow together", () => {
    const rows = [
      lobby({ id: "a", vps_to_win: 10, map_kind: "default", tags: ["pok"] }),
      lobby({ id: "b", vps_to_win: 12, map_kind: "random", tags: ["pok", "pax"] }),
      lobby({ id: "c", vps_to_win: null, map_kind: "random", tags: ["pax"] }),
    ];
    expect(filterListings(rows, filters({ vps: 12 })).map((r) => r.id)).toEqual(["b"]);
    expect(filterListings(rows, filters({ mapKind: "random" })).map((r) => r.id)).toEqual(["b", "c"]);
    expect(filterListings(rows, filters({ tags: ["pok", "pax"] })).map((r) => r.id)).toEqual(["b"]);
    expect(
      filterListings(rows, filters({ mapKind: "random", tags: ["pax"], query: "friday" })).map((r) => r.id),
    ).toEqual(["b", "c"]);
  });

  it("save search matches the file name and seated player names", () => {
    const saves = [save({}), save({ name: "sunday", players: ["Bob"] })];
    expect(filterSaves(saves, "olek").map((s) => s.name)).toEqual(["friday"]);
    expect(filterSaves(saves, "SUN").map((s) => s.name)).toEqual(["sunday"]);
    expect(filterSaves(saves, "")).toHaveLength(2);
  });
});
