import { useQuery } from "@tanstack/react-query";
import { fetchJson, FetchJsonError } from "@/api/fetchJson";

const BOT_ROOT = "/bot";

/** One briefing bullet, mirroring `BriefingItemDTO` (T-0615). */
export type BriefingItem = {
  text: string;
  source_file: string | null;
  source_heading: string | null;
};

/** One briefing section, mirroring `BriefingSectionDTO` (T-0615). */
export type BriefingSection = {
  key: string;
  heading: string;
  items: BriefingItem[];
};

/** A faction's full briefing, mirroring `FactionBriefingDTO` (T-0615). */
export type FactionBriefing = {
  faction: string;
  title: string;
  tagline: string;
  sections: BriefingSection[];
};

/**
 * Fetches a faction's written briefing (`GET /factions/{id}/briefing`).
 * A 404 means the faction has no briefing yet and resolves to `null`; no retry on 404.
 */
export function useFactionBriefing(factionId: string | null) {
  return useQuery<FactionBriefing | null>({
    queryKey: ["factionBriefing", factionId],
    queryFn: async () => {
      if (!factionId) return null;
      try {
        return await fetchJson<FactionBriefing>(
          `${BOT_ROOT}/factions/${encodeURIComponent(factionId)}/briefing`,
          "faction briefing",
        );
      } catch (error) {
        if (error instanceof FetchJsonError && error.status === 404) return null;
        throw error;
      }
    },
    enabled: factionId !== null,
    retry: (failureCount, error) =>
      !(error instanceof FetchJsonError && error.status === 404) && failureCount < 2,
    staleTime: Infinity,
  });
}
