/*
 * Variant data for a CONTENT SET (not a running game): the main-menu Components
 * library and the setup faction picker show PAX cards before a game exists.
 *
 * Backend: `GET /api/public/variant-data/{content_set}` (`pax-1.0` / `official`),
 * same payload as `/api/public/game/{id}/variant-data`. The payload is applied to the
 * module singleton in `entities/lookup/variantData`, which every lookup already reads.
 */
import { useQuery } from "@tanstack/react-query";
import { fetchJson } from "@/api/fetchJson";
import { config } from "@/config";
import { PAX_CONTENT_SET } from "@/entities/data/officialSources";
import { setVariantData, type VariantPayload } from "@/entities/lookup/variantData";

async function fetchContentSetVariantData(
  contentSet: string,
): Promise<VariantPayload> {
  const payload = await fetchJson<VariantPayload>(
    `${config.api.botApiUrl}/public/variant-data/${encodeURIComponent(contentSet)}`,
    "variant data",
  );
  setVariantData(payload);
  return payload;
}

/**
 * Applies the PAX content set's variant data while PAX is on, and clears it when off.
 *
 * The payload is applied during render whenever it is cached (not only inside `queryFn`):
 * switching PAX off and back on returns the cached query without re-running `queryFn`, so
 * applying it in the fetcher alone would leave official text after the second switch.
 */
export function useContentSetVariantData(pax: boolean) {
  const key = pax ? PAX_CONTENT_SET : "official";
  const query = useQuery({
    queryKey: ["variantData", "contentSet", key],
    queryFn: () => fetchContentSetVariantData(PAX_CONTENT_SET),
    enabled: pax,
    staleTime: Infinity,
    retry: false,
  });

  if (pax && query.data) setVariantData(query.data);
  if (!pax) setVariantData(null);

  return { loading: pax && query.isLoading };
}
