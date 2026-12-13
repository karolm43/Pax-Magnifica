/*
 * Pure partitioning + filtering for the Play screen (T-0475): which listings land on the
 * Open / Watch tabs, and how the search box + Filters popover narrow them.
 *
 * The wire listing (T-0471) carries no seated player names, so the search matches the lobby
 * name and the host name (player-name search applies to saves, whose rows carry them).
 */
import type { LobbyListing, SaveEntry } from "./useLobby";

export type LobbyTab = "open" | "yours" | "watch";

export type LobbyFilters = {
  query: string;
  /** Only rows known to have a free human seat. */
  freeSeats: boolean;
  /** VP target (10/12/14) or `null` = any. */
  vps: number | null;
  /** `map_kind` value or `null` = any. */
  mapKind: string | null;
  /** Content tags (`pok` / `thunders_edge` / `pax`); a row must carry all selected. */
  tags: string[];
};

export const EMPTY_LOBBY_FILTERS: LobbyFilters = {
  query: "",
  freeSeats: false,
  vps: null,
  mapKind: null,
  tags: [],
};

/** Content-tag labels for the Filters popover and row meta (wire values from T-0471). */
export const LOBBY_TAG_LABELS: Record<string, string> = {
  pok: "PoK",
  thunders_edge: "Thunder's Edge",
  pax: "PAX",
};

/** Map-kind labels for the filter select (wire values: `default` / `random` / `custom`). */
export const MAP_KIND_LABELS: Record<string, string> = {
  default: "Default map",
  random: "Random map",
  custom: "Custom map",
};

/** Free human seats, or `null` when the listing does not say (capacity still unknown). */
export function freeSeatCount(lobby: LobbyListing): number | null {
  if (lobby.capacity == null) return null;
  return Math.max(0, lobby.capacity - lobby.players);
}

/** Open tab: lobbies that have not started (joinable or full). Watch tab: the running ones. */
export function partitionListings(rows: LobbyListing[]): { open: LobbyListing[]; watch: LobbyListing[] } {
  const open: LobbyListing[] = [];
  const watch: LobbyListing[] = [];
  for (const row of rows) {
    (row.status === "in_game" ? watch : open).push(row);
  }
  return { open, watch };
}

const matchesQuery = (haystacks: (string | null | undefined)[], query: string): boolean => {
  const needle = query.trim().toLowerCase();
  if (!needle) return true;
  return haystacks.some((text) => text?.toLowerCase().includes(needle));
};

/** Search + Filters over listing rows. Pure: inputs are never mutated. */
export function filterListings(rows: LobbyListing[], filters: LobbyFilters): LobbyListing[] {
  return rows.filter((row) => {
    if (!matchesQuery([row.name, row.host_name], filters.query)) return false;
    if (filters.freeSeats && !((freeSeatCount(row) ?? 0) > 0)) return false;
    if (filters.vps != null && row.vps_to_win !== filters.vps) return false;
    if (filters.mapKind != null && row.map_kind !== filters.mapKind) return false;
    const tags = row.tags ?? [];
    if (!filters.tags.every((tag) => tags.includes(tag))) return false;
    return true;
  });
}

/** The search box over saves: the file name or any seated player's name. */
export function filterSaves(saves: SaveEntry[], query: string): SaveEntry[] {
  return saves.filter((save) => matchesQuery([save.name, ...save.players], query));
}

export function tabCounts(rows: LobbyListing[], saves: SaveEntry[]): Record<LobbyTab, number> {
  const { open, watch } = partitionListings(rows);
  return { open: open.length, yours: saves.length, watch: watch.length };
}
