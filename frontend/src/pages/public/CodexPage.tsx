/**
 * Faction Codex page (T-0480 shell, T-0481 content): `/codex` is the portrait
 * gallery; `/codex/:faction` is that faction's character page. An unknown
 * faction id degrades to a plain not-found line with a link back to the
 * gallery (the loading state names the requested id the same way, so the
 * paragraph is always there to read).
 *
 * Content set (PAX): the codex is reached from the main menu and, with
 * `?from=game`, from a running game — the same split as the rules browser
 * (`RulesBrowserPage`). From the menu the content set is the local
 * `paxDefault` setting and `useContentSetVariantData` loads the PAX payload
 * into the shared variant singleton. From a game the payload belongs to that
 * game (`useGameDocument` applies it) and the content-set hook must NOT run:
 * it would clear or overwrite the running game's variant data. Either way,
 * every surface below renders the SAME display list — each faction mapped
 * through `withVariant("factions", …)` (the library's pattern) — so gallery,
 * header, leaders, voices, lab keys and the summary cannot disagree about
 * which content set they are showing.
 */
import { useMemo } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { useFactions, type FactionInfo } from "@/api/useNewGame";
import { useContentSetVariantData } from "@/api/useContentSetVariantData";
import { useGameDocument } from "@/api/usePlayerData";
import { DEFAULT_GAME_ID } from "@/config";
import { withReturnContext } from "@/domains/rules/topicHref";
import { factions as dsFactions } from "@/entities/data/dsCodex";
import { isPaxGame } from "@/entities/data/officialSources";
import { variantData, withVariant } from "@/entities/lookup/variantData";
import { useSettingsStore } from "@/state/appStore";
import { PublicPageShell } from "./PublicPageShell";
import { CodexGallery } from "./codex/CodexGallery";
import { FactionCodexPage } from "./codex/FactionCodexPage";
import styles from "./codex/CodexPage.module.css";

/** Shared body: renders the gallery or one faction from the display (variant-applied) list. */
function CodexBody({
  factionParam,
  pax,
  pending = false,
}: {
  factionParam?: string;
  /** Effective content set, matching the variant payload the display list was built from. */
  pax: boolean;
  /** The running game's document (PAX flag + variant payload) is still loading. */
  pending?: boolean;
}) {
  const [searchParams] = useSearchParams();
  const { data: factions, isLoading, isError } = useFactions();
  const loading = isLoading || pending;

  // PAX may change a faction's own record (name, leaders, complexity, …). The variant
  // payload object is the dependency, so the list re-maps the moment the payload is
  // applied or cleared — the same pattern as the components library's faction list.
  // Discordant Stars factions exist only here, and only while PAX is on (display only:
  // they never enter /bot/factions, the lobby, a game or the engine).
  const factionVariants = variantData().entries.factions;
  const dsList = useMemo(
    () => (pax ? (Object.values(dsFactions) as FactionInfo[]) : []),
    [pax],
  );
  const displayFactions = useMemo(
    () =>
      [...(factions ?? []), ...dsList].map(
        (faction) => withVariant("factions", faction.id, faction) ?? faction,
      ),
    [factions, dsList, factionVariants],
  );

  if (!factionParam) {
    return (
      <PublicPageShell title="Faction Codex">
        {loading ? (
          <p>Loading the codex…</p>
        ) : isError ? (
          <p role="status">The faction list could not be loaded. Try reloading the page.</p>
        ) : (
          <CodexGallery factions={displayFactions} />
        )}
      </PublicPageShell>
    );
  }

  const faction = displayFactions.find(
    (candidate) => candidate.id.toLowerCase() === factionParam.toLowerCase(),
  );

  if (faction) {
    return (
      <PublicPageShell title="Faction Codex">
        <FactionCodexPage faction={faction} factions={displayFactions} pax={pax} />
      </PublicPageShell>
    );
  }

  if (loading) {
    return (
      <PublicPageShell title="Faction Codex">
        <p>Loading the codex entry for “{factionParam}”…</p>
      </PublicPageShell>
    );
  }

  if (isError) {
    return (
      <PublicPageShell title="Faction Codex">
        <p role="status">
          The faction list could not be loaded, so the codex entry for “{factionParam}” cannot
          be shown. Try reloading the page.
        </p>
      </PublicPageShell>
    );
  }

  return (
    <PublicPageShell title="Faction Codex">
      <p>No codex entry for “{factionParam}” was found.</p>
      <Link to={withReturnContext("/codex", searchParams)} className={styles.backLink}>
        Browse all factions
      </Link>
    </PublicPageShell>
  );
}

/** Main menu: the content set is the local `paxDefault` setting (rules browser pattern). */
function CodexFromMenu({ factionParam }: { factionParam?: string }) {
  const pax = useSettingsStore((state) => state.settings.paxDefault);
  useContentSetVariantData(pax);
  return <CodexBody factionParam={factionParam} pax={pax} />;
}

/**
 * From a running game: the content set comes from the game document, never from
 * settings — `useGameDocument` applies (or clears) the game's own variant
 * payload, and the content-set hook stays out of the way.
 */
function CodexFromGame({ factionParam }: { factionParam?: string }) {
  const [searchParams] = useSearchParams();
  const { data, isLoading } = useGameDocument(searchParams.get("game") ?? DEFAULT_GAME_ID);
  const pax = data !== undefined && isPaxGame(data.cardPool);
  return <CodexBody factionParam={factionParam} pax={pax} pending={isLoading} />;
}

export function CodexPage() {
  const { faction: factionParam } = useParams<{ faction?: string }>();
  const [searchParams] = useSearchParams();

  if (searchParams.get("from") === "game") {
    return <CodexFromGame factionParam={factionParam} />;
  }
  return <CodexFromMenu factionParam={factionParam} />;
}
