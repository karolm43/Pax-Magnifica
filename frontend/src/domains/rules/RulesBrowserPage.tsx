/**
 * Strona przeglądarki Zasad (Rules_Browser) — trasy `/rules` i `/rules/:slug`.
 *
 * Montuje układ dwupanelowy ekranu Zasad (Req 1.5/1.6, 2.1, 3.4, 4.4/4.5, 9.5, 10.2):
 * - nagłówek z kontrolką powrotu (`ReturnControl`) i tytułem ekranu; atrybucja źródła
 *   (`AttributionNotice`) to jedna cicha linia pod indeksem — bez banera nad treścią;
 * - panel indeksu (`TopicIndexPanel`) po lewej — pełny Topic_Index z wyszukiwarką;
 * - panel treści (`TopicContentPanel`) po prawej — treść aktualnie otwartego tematu.
 *
 * Zbiór treści (T-0188): w grze PAX 1.0 strony pokazują rulingi PAX (`docs/rules_pax/`)
 * scalone ze zrzutem, zamiast samego zrzutu. W grze decyduje dokument gry (`isPaxGame`)
 * otwartej przez `?from=game`; w menu głównym — chip PAX 1.0 (start = `paxDefault`),
 * tak jak w bibliotece komponentów. Gra oficjalna czyta zrzut bez zmian.
 *
 * Dane: indeks pobiera `useRulesIndex`, treść — `useTopicContent(slug)`, gdzie `slug`
 * pochodzi z `useParams()` trasy `/rules/:slug`. Ta sama trasa i ten sam komponent
 * obsługują wejście z menu głównego i z panelu gry (jedna implementacja — Req 10.2);
 * kontekst powrotu (`?from=`) jest zachowywany przez `ReturnControl`/`TopicIndexPanel`.
 *
 * Responsywność (Req 9.5): przy szerokości ≤768px panele układają się pionowo
 * (stack), tak aby zarówno pełny indeks, jak i treść otwartego tematu były dostępne
 * bez przycinania uniemożliwiającego odczyt. Na szerszych ekranach — układ dwukolumnowy.
 *
 * Reset scrolla przy Internal_Link (Req 4.5): `ScrollArea` panelu treści dostaje
 * `scrollViewportRef`, który `MarkdownView` wykorzystuje do przewinięcia obszaru
 * treści na początek po zmianie `slug`.
 *
 * Wszystkie elementy wizualne pochodzą wyłącznie z design systemu (`@/ds`).
 */

import { useMemo, useRef, useState } from "react";
import { useParams, useSearchParams } from "react-router-dom";
import {
  Box,
  Group,
  Loader,
  Paper,
  PaxIcon,
  Text,
  Title,
  ToggleChip,
  useMediaQuery,
} from "@/ds";
import { useGameDocument } from "@/api/usePlayerData";
import { useContentSetVariantData } from "@/api/useContentSetVariantData";
import { DEFAULT_GAME_ID } from "@/config";
import { isPaxGame } from "@/entities/data/officialSources";
import { useSettingsStore } from "@/state/appStore";
import { AttributionNotice } from "@/domains/rules/components/AttributionNotice";
import { ReturnControl } from "@/domains/rules/components/ReturnControl";
import { TopicContentPanel } from "@/domains/rules/components/TopicContentPanel";
import { TopicIndexPanel } from "@/domains/rules/components/TopicIndexPanel";
import { useRulesIndex } from "@/domains/rules/hooks/useRulesIndex";
import { useTopicContent } from "@/domains/rules/hooks/useTopicContent";

/** Próg responsywności: ≤768px → układ pionowy (Req 9.5). */
const NARROW_QUERY = "(max-width: 768px)";

/**
 * Rozpoznaje błąd braku tematu (HTTP 404) na podstawie komunikatu `fetchJson`.
 *
 * `fetchJson` rzuca `Error` z komunikatem postaci
 * `Failed to fetch rules topic: 404 Not Found`, więc wykrycie statusu 404 sprowadza
 * się do sprawdzenia obecności „404" w treści błędu. Pozwala to odróżnić brak tematu
 * (Req 4.6/6.3 — `Alert` „Brak tematu") od innego błędu odczytu (Req 2.7/6.5).
 */
function isNotFoundError(error: unknown): boolean {
  return error instanceof Error && error.message.includes("404");
}

/**
 * Ekran Zasad dla wybranego zbioru treści.
 *
 * `pax` wybiera rulingi PAX 1.0 zamiast samego zrzutu; `onTogglePax` pojawia się
 * tylko w menu (chip PAX) — w grze zbiór treści jest własnością gry.
 */
type RulesScreenProps = {
  /** `true` = gra PAX 1.0 (strony scalone z `docs/rules_pax/`). */
  pax: boolean;
  /** Przełączenie PAX chipem; brak = brak chipa (w grze decyduje dokument gry). */
  onTogglePax?: (pax: boolean) => void;
};

function RulesScreen({ pax, onTogglePax }: RulesScreenProps) {
  const { slug } = useParams<{ slug: string }>();
  const activeSlug = slug ?? null;
  const isNarrow = useMediaQuery(NARROW_QUERY);

  // Ref viewportu przewijanego obszaru treści — do resetu scrolla przy zmianie tematu.
  const scrollViewportRef = useRef<HTMLDivElement>(null);

  const indexQuery = useRulesIndex(pax);
  const topicQuery = useTopicContent(slug, pax);

  const groups = useMemo(() => indexQuery.data?.groups ?? [], [indexQuery.data]);

  // Zbiór wszystkich znanych slugów (z indeksu) — Link_Mapper na froncie (Req 4.1/4.3).
  const knownSlugs = useMemo(
    () => new Set(groups.flatMap((group) => group.entries.map((entry) => entry.slug))),
    [groups],
  );

  const indexPanel = indexQuery.isLoading ? (
    <Group gap="xs" style={{ padding: "var(--ds-space-md)" }}>
      <Loader size="sm" />
      <Text size="sm" style={{ color: "var(--ds-ink-lo)" }}>
        Wczytywanie indeksu…
      </Text>
    </Group>
  ) : (
    <TopicIndexPanel groups={groups} activeSlug={activeSlug} />
  );

  const contentPanel = (
    <TopicContentPanel
      topic={topicQuery.data}
      isLoading={topicQuery.isLoading && Boolean(slug)}
      isError={topicQuery.isError}
      isNotFound={isNotFoundError(topicQuery.error)}
      knownSlugs={knownSlugs}
      scrollViewportRef={scrollViewportRef}
    />
  );

  // Strona z rulingami PAX podaje własne źródło obok atrybucji zrzutu (T-0188, punkt 8).
  const hasPaxContent = (topicQuery.data?.paxHeadings.length ?? 0) > 0;

  return (
    <Box style={{ display: "flex", flexDirection: "column", height: "100vh" }}>
      {/* Nagłówek: kontrolka powrotu + tytuł ekranu (+ chip PAX w menu). */}
      <Group
        justify="space-between"
        style={{
          padding: "var(--ds-space-sm) var(--ds-space-md)",
          // Ciepła linia oprawy TI (styles/tiChrome.css), jak w nagłówkach okien gry.
          borderBottom: "1px solid rgb(var(--ti-gold-rgb) / 0.32)",
        }}
      >
        <ReturnControl />
        <Group gap="sm" align="center" wrap="nowrap">
          <Title
            order={1}
            size="h3"
            style={{
              fontFamily: "var(--ti-font-title)",
              letterSpacing: "0.08em",
              textTransform: "uppercase",
              color: "color-mix(in oklab, var(--ti-gold-hi) 18%, var(--ds-ink-hi))",
            }}
          >
            Rules
          </Title>
          {onTogglePax ? (
            // Ten sam chip co w bibliotece komponentów: cała przeglądarka czyta PAX 1.0.
            <ToggleChip
              checked={pax}
              onChange={(event) => onTogglePax(event.currentTarget.checked)}
              label={
                <>
                  <PaxIcon size={14} /> PAX 1.0
                </>
              }
            />
          ) : null}
        </Group>
      </Group>

      {/* Obszar główny: dwa panele (kolumny na szerokich, stack na wąskich ≤768px). */}
      <Box
        style={{
          flex: 1,
          minHeight: 0,
          display: "flex",
          flexDirection: isNarrow ? "column" : "row",
          gap: "var(--ds-space-md)",
          padding: "var(--ds-space-md)",
        }}
      >
        <Paper
          withBorder
          style={{
            // Na wąskich ekranach indeks dostaje ograniczoną, przewijalną wysokość;
            // na szerokich — stała szerokość kolumny i pełna wysokość (Req 9.5).
            flex: isNarrow ? "0 0 auto" : "0 0 320px",
            maxHeight: isNarrow ? "40vh" : undefined,
            minHeight: 0,
            overflow: "hidden",
            padding: "var(--ds-space-sm)",
            display: "flex",
            flexDirection: "column",
          }}
        >
          <Box style={{ flex: 1, minHeight: 0, display: "flex", flexDirection: "column" }}>
            {indexPanel}
          </Box>
          {/* Source credit: one quiet line under the index (no banner above the rules). */}
          <AttributionNotice pax={hasPaxContent} />
        </Paper>

        <Paper
          withBorder
          style={{
            flex: 1,
            minHeight: isNarrow ? "40vh" : 0,
            overflow: "hidden",
          }}
        >
          {contentPanel}
        </Paper>
      </Box>
    </Box>
  );
}

/**
 * Menu główne: chip PAX 1.0 (start = `paxDefault`, jak w bibliotece komponentów).
 *
 * Dane wariantów zestawu treści są potrzebne znacznikom kart przy nagłówkach PAX i
 * wyskakującym kartom w treści; hook wołany bezwarunkowo (jak `ComponentsLibrary`)
 * czyści je po wyłączeniu PAX, więc oficjalny widok nie pokazuje kart PAX.
 */
function MenuRulesScreen() {
  const [pax, setPax] = useState(
    () => useSettingsStore.getState().settings.paxDefault,
  );
  useContentSetVariantData(pax);
  return <RulesScreen pax={pax} onTogglePax={setPax} />;
}

/**
 * Gra: zbiór treści pochodzi z dokumentu gry (`cardPool.variants`), nie z ustawień.
 *
 * `useGameDocument` robi to samo co widok planszy: dociąga dokument gry i — w grze
 * PAX — dane wariantów (nakładane na współdzielony moduł), więc zimne wejście na
 * `/rules?from=game` ma od razu kompletne znaczniki kart i karty w wyskakujących oknach.
 */
function GameRulesScreen({ gameId }: { gameId: string }) {
  const { data } = useGameDocument(gameId);
  const pax = data !== undefined && isPaxGame(data.cardPool);
  return <RulesScreen pax={pax} />;
}

/**
 * Renderuje ekran Zasad: nagłówek + atrybucja + dwa panele (indeks / treść).
 *
 * Eksport nazwany `RulesBrowserPage` — używany przez trasy `createBrowserRouter`
 * (`main.tsx`) jako `Component` w lazy-importach `/rules` i `/rules/:slug`.
 */
export function RulesBrowserPage() {
  const [searchParams] = useSearchParams();
  if (searchParams.get("from") === "game") {
    return (
      <GameRulesScreen gameId={searchParams.get("game") ?? DEFAULT_GAME_ID} />
    );
  }
  return <MenuRulesScreen />;
}
