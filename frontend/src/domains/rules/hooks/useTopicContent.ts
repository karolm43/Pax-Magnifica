import { useQuery } from "@tanstack/react-query";
import { fetchJson } from "@/api/fetchJson";
import { PAX_CONTENT_SET } from "@/entities/data/officialSources";
import type { PaxHeading, TopicContent, TopicGroupKey } from "@/domains/rules/types";

/*
 * Router reguł żyje w KORZENIU backendu pod prefiksem /rules. Proxy Vite mapuje
 * "/bot/<x>" -> "/<x>" na backendzie, więc bazą jest samo "/bot" (por.
 * useRulesIndex.ts oraz useNewGame.ts).
 */
const BOT_ROOT = "/bot";

/**
 * Surowy kształt treści tematu na drucie — lustro `TopicContentDTO` backendu.
 *
 * Backend serializuje pole `is_empty_note` w snake_case; model frontu
 * (`TopicContent`) używa `isEmptyNote` w camelCase. Mapowanie wykonujemy w
 * `queryFn` poniżej, tuż po pobraniu surowego DTO.
 */
type TopicContentRaw = {
  slug: string;
  title: string;
  group: TopicGroupKey;
  markdown: string;
  is_empty_note: boolean;
  pax_headings?: PaxHeading[];
};

/** Mapuje surowe DTO (snake_case) na model frontu (camelCase). */
function toTopicContent(raw: TopicContentRaw): TopicContent {
  return {
    slug: raw.slug,
    title: raw.title,
    group: raw.group,
    markdown: raw.markdown,
    isEmptyNote: raw.is_empty_note,
    paxHeadings: raw.pax_headings ?? [],
  };
}

/**
 * Pobiera treść pojedynczego tematu (GET /bot/rules/:slug -> /rules/:slug).
 *
 * `pax` wybiera zbiór treści: w grze PAX 1.0 backend dokłada rulingi PAX
 * (`?content_set=pax-1.0`), w grze oficjalnej serwuje sam zrzut. Zbiór jest
 * częścią klucza zapytania, więc przełączenie PAX nie pokazuje starej treści.
 *
 * Treść jest statyczna (plik Markdown na dysku), więc `staleTime: Infinity`.
 * Zapytanie uruchamia się wyłącznie, gdy podano `slug` (`enabled`), aby nie
 * strzelać do backendu bez wybranego tematu.
 */
export function useTopicContent(
  slug: string | null | undefined,
  pax = false,
) {
  return useQuery<TopicContent>({
    queryKey: ["rules", "topic", pax, slug],
    queryFn: async () => {
      const query = pax ? `?content_set=${PAX_CONTENT_SET}` : "";
      const raw = await fetchJson<TopicContentRaw>(
        `${BOT_ROOT}/rules/${slug}${query}`,
        "rules topic",
      );
      return toTopicContent(raw);
    },
    enabled: Boolean(slug),
    staleTime: Infinity,
  });
}
