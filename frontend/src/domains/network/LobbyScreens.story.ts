import { queryOptions } from "@tanstack/react-query";
import { fetchJson } from "@/api/fetchJson";
import type { ActivityFeed } from "@/api/useBoardEditor";
import type { SaveEntry } from "./useLobby";

/** Host-only preview shared by Your saga and the load list (T-0477). */
export type SaveStoryWire = {
  name: string;
  broken: boolean;
  round_number: number | null;
  phase: string | null;
  vps_to_win: number | null;
  players: {
    id: string;
    name: string;
    faction_id: string | null;
    color: string | null;
    victory_points: number;
    is_bot: boolean;
  }[];
  activity: ActivityFeed;
};

export const STORY_STALE_MS = 5 * 60_000;

export function saveStoryQuery({ name, modified }: Pick<SaveEntry, "name" | "modified">) {
  return queryOptions({
    queryKey: ["network", "saves", "story", name, modified],
    queryFn: () => fetchJson<SaveStoryWire>(`/bot/saves/${encodeURIComponent(name)}/story`, "save story"),
    staleTime: STORY_STALE_MS,
    retry: false,
  });
}
