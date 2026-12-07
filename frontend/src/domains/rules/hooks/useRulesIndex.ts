import { useQuery } from "@tanstack/react-query";
import { fetchJson } from "@/api/fetchJson";
import { PAX_CONTENT_SET } from "@/entities/data/officialSources";
import type {
  RulesIndex,
  TopicGroup,
  TopicGroupKey,
  TopicIndexEntry,
} from "@/domains/rules/types";

/*
 * Router reguł żyje w KORZENIU backendu pod prefiksem /rules. Proxy Vite mapuje
 * "/bot/<x>" -> "/<x>" na backendzie, więc bazą jest samo "/bot" (jak dla
 * pozostałych endpointów Custodian Engine, por. useNewGame.ts).
 */
const BOT_ROOT = "/bot";

/** Surowa pozycja indeksu na drucie — lustro `TopicIndexEntryDTO` backendu. */
type TopicIndexEntryRaw = {
  slug: string;
  title: string;
  group: TopicGroupKey;
  pax_only?: boolean;
};

/** Surowa grupa indeksu na drucie — lustro `TopicGroupDTO` backendu. */
type TopicGroupRaw = {
  group: TopicGroupKey;
  label: string;
  entries: TopicIndexEntryRaw[];
};

/** Surowa odpowiedź `GET /rules` — lustro `RulesIndexResponse` backendu. */
type RulesIndexRaw = {
  groups?: TopicGroupRaw[];
};

/** Mapuje surowe DTO (snake_case) na model frontu (camelCase). */
function toRulesIndex(raw: RulesIndexRaw): RulesIndex {
  const groups: TopicGroup[] = (raw.groups ?? []).map((group) => {
    const entries: TopicIndexEntry[] = group.entries.map((entry) => ({
      slug: entry.slug,
      title: entry.title,
      group: entry.group,
      paxOnly: entry.pax_only ?? false,
    }));
    return { group: group.group, label: group.label, entries };
  });
  return { groups };
}

/**
 * Pobiera pełny indeks tematów Zasad (GET /bot/rules -> /rules).
 *
 * `pax` wybiera zbiór treści: w grze PAX 1.0 indeks zawiera też tematy, które
 * istnieją tylko w korpusie PAX (`?content_set=pax-1.0`); wracają w grupach
 * swojego prefiksu z flagą `paxOnly` do pieczęci PAX w indeksie (T-0195).
 *
 * Indeks jest statyczny (pliki Markdown na dysku), więc `staleTime: Infinity`
 * — nie ma potrzeby ponownego pobierania po pierwszym wczytaniu.
 */
export function useRulesIndex(pax = false) {
  return useQuery<RulesIndex>({
    queryKey: ["rules", "index", pax],
    queryFn: async () => {
      const query = pax ? `?content_set=${PAX_CONTENT_SET}` : "";
      const raw = await fetchJson<RulesIndexRaw>(
        `${BOT_ROOT}/rules${query}`,
        "rules index",
      );
      return toRulesIndex(raw);
    },
    staleTime: Infinity,
  });
}
