import { useQuery } from "@tanstack/react-query";
import { fetchJson } from "@/api/fetchJson";
import { PAX_CONTENT_SET } from "@/entities/data/officialSources";
import type { RulesIndex } from "@/domains/rules/types";

/*
 * Router reguł żyje w KORZENIU backendu pod prefiksem /rules. Proxy Vite mapuje
 * "/bot/<x>" -> "/<x>" na backendzie, więc bazą jest samo "/bot" (jak dla
 * pozostałych endpointów Custodian Engine, por. useNewGame.ts).
 */
const BOT_ROOT = "/bot";

/**
 * Pobiera pełny indeks tematów Zasad (GET /bot/rules -> /rules).
 *
 * `pax` wybiera zbiór treści: w grze PAX 1.0 indeks zawiera też tematy, które
 * istnieją tylko w korpusie PAX (`?content_set=pax-1.0`).
 *
 * Indeks jest statyczny (pliki Markdown na dysku), więc `staleTime: Infinity`
 * — nie ma potrzeby ponownego pobierania po pierwszym wczytaniu.
 */
export function useRulesIndex(pax = false) {
  return useQuery<RulesIndex>({
    queryKey: ["rules", "index", pax],
    queryFn: () => {
      const query = pax ? `?content_set=${PAX_CONTENT_SET}` : "";
      return fetchJson<RulesIndex>(`${BOT_ROOT}/rules${query}`, "rules index");
    },
    staleTime: Infinity,
  });
}
