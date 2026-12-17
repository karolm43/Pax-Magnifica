/**
 * Faction character page (T-0481): the codex entry for one faction. The rich
 * composition itself — portrait stage with the quote above the figure, the
 * full `FactionSummary`, leaders strip, lore and voices (T-0540 order) — is
 * the shared, router-free `FactionPreview`
 * (T-0525); this page only owns what is route-shaped: the back link and the
 * lab "Try it" (header slot), prev/next navigation in the gallery order
 * (footer slot) and variant switching by navigation.
 *
 * One leaders presentation: the preview runs `FactionSummary` with
 * `hideLeaders`, so the big-art leaders strip (following the stage faction,
 * derived preview included) is each viewed faction's only one.
 */
import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import type { FactionInfo } from "@/api/useNewGame";
import {
  abilities as dsAbilities,
  breakthroughs as dsBreakthroughs,
  factions as dsFactions,
  leaders as dsLeaders,
  planets as dsPlanets,
  promissoryNotes as dsPromissoryNotes,
  technologies as dsTechnologies,
  units as dsUnits,
} from "@/entities/data/dsCodex";
import { getBreakthroughData } from "@/entities/lookup/breakthroughs";
import { getPlanetData } from "@/entities/lookup/planets";
import { getTechData } from "@/entities/lookup/tech";
import { getUnitData } from "@/entities/lookup/units";
import { LabAction } from "@/domains/library/ComponentsLibraryBody";
import { fetchLabIndex, type LabIndex } from "@/domains/library/labApi";
import { withReturnContext } from "@/domains/rules/topicHref";
import type { FactionCatalog } from "@/domains/setup/FactionSummary";
import { FactionPreview } from "@/domains/setup/preview/FactionPreview";
import { codexEntries, codexEntryOf } from "./codexFactions";
import "@/domains/chronicle/chronicleTokens.css";
import styles from "./FactionCodexPage.module.css";

/**
 * Codex-only Discordant Stars catalog (T-0677). DS ids resolve here and only
 * on a DS faction page; the global `entities/lookup/*` maps stay official.
 * Generic base units/techs a DS faction lists still come from the official
 * lookups.
 */
const dsCodexCatalog: FactionCatalog = {
  getAbility: (id) => dsAbilities[id],
  getLeader: (id) => dsLeaders[id],
  getTech: (id) => dsTechnologies[id] ?? getTechData(id),
  getUnit: (id) => dsUnits[id] ?? getUnitData(id),
  getPlanet: (id) => dsPlanets[id] ?? getPlanetData(id),
  getPromissoryNote: (id) => dsPromissoryNotes[id],
  getBreakthrough: (id) => dsBreakthroughs[id] ?? getBreakthroughData(id),
};

/** Lab component keys for this faction, in the order its summary presents them. */
function labKeysFor(faction: FactionInfo): string[] {
  return [
    ...faction.abilities.map((id) => `abilities:${id}`),
    ...(faction.breakthrough ? [`breakthroughs:${faction.breakthrough}`] : []),
    ...faction.faction_tech.map((id) => `technologies:${id}`),
    ...faction.leaders.map((id) => `leaders:${id}`),
    ...faction.units.map((id) => `units:${id}`),
    ...faction.promissory_notes.map((id) => `promissory_notes:${id}`),
  ];
}

/**
 * "Try it" where the card lab has a save for one of this faction's components
 * (the library's lab flow, `labApi`): loads that save and opens the table as
 * the seat that must act. No lab or no save for this faction means no button —
 * and a failed load keeps the page open with the server's message, as in the library.
 */
function LabTryIt({ faction }: { faction: FactionInfo }) {
  const [index, setIndex] = useState<LabIndex | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let alive = true;
    fetchLabIndex()
      .then((loaded) => {
        if (alive) setIndex(loaded);
      })
      .catch(() => {
        if (alive) setIndex({});
      });
    return () => {
      alive = false;
    };
  }, []);

  const componentKey = useMemo(() => {
    if (!index) return null;
    return labKeysFor(faction).find((key) => (index[key]?.length ?? 0) > 0) ?? null;
  }, [index, faction]);

  if (!componentKey) return null;

  return (
    <div className={styles.tryIt}>
      <LabAction
        componentKey={componentKey}
        label={`Try it: ${faction.name} lab scenario`}
        onClose={() => undefined}
        onError={setError}
        size="sm"
      />
      {error && (
        <p className={styles.tryItError} role="status">
          {error}
        </p>
      )}
    </div>
  );
}

export function FactionCodexPage({
  faction,
  factions,
  pax,
}: {
  /**
   * The faction to show — already mapped through the content set's variant
   * payload by `CodexPage`, so header, leaders, voices and lab keys read the
   * same record the summary shows.
   */
  faction: FactionInfo;
  /** Every playable faction, variant-applied like `faction` (prev/next walks the collapsed list). */
  factions: readonly FactionInfo[];
  /** Effective content set, matching the payload `faction` was mapped from. */
  pax: boolean;
}) {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  // DS factions are display only: no lab "Try it" and no seat action.
  const isDs = faction.source === "ds" || faction.id in dsFactions;

  const entries = useMemo(() => codexEntries(factions), [factions]);
  const entryIndex = codexEntryOf(entries, faction.id);
  const neighbour = (offset: number) => {
    if (entries.length === 0 || entryIndex < 0) return null;
    return entries[(entryIndex + offset + entries.length) % entries.length] ?? null;
  };
  const previous = neighbour(-1);
  const next = neighbour(1);

  return (
    <div className={styles.page}>
      <FactionPreview
        factionId={faction.id}
        factions={factions}
        pax={pax}
        catalog={isDs ? dsCodexCatalog : undefined}
        layout="scene"
        onVariantSelect={(id) =>
          navigate(withReturnContext(`/codex/${id}`, searchParams))
        }
        headerSlot={
          <div className={styles.topRow}>
            <Link
              to={withReturnContext("/codex", searchParams)}
              className={styles.backLink}
            >
              ← All factions
            </Link>
            {!isDs && <LabTryIt faction={faction} />}
          </div>
        }
        footerSlot={
          entries.length > 1 && (previous || next) ? (
            <nav aria-label="Faction navigation" className={styles.prevNext}>
              {previous ? (
                <Link
                  to={withReturnContext(`/codex/${previous.faction.id}`, searchParams)}
                  className={styles.prevNextLink}
                  aria-label={`Previous faction: ${previous.label}`}
                >
                  ← {previous.label}
                </Link>
              ) : (
                <span />
              )}
              {next && (
                <Link
                  to={withReturnContext(`/codex/${next.faction.id}`, searchParams)}
                  className={styles.prevNextLink}
                  aria-label={`Next faction: ${next.label}`}
                >
                  {next.label} →
                </Link>
              )}
            </nav>
          ) : undefined
        }
      />
    </div>
  );
}
