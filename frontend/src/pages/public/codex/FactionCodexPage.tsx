/**
 * Faction character page (T-0481): the codex entry for one faction, composed
 * entirely from the pieces the setup picker already uses — the portrait
 * stage (`FactionPortraitLayer` + `FactionHeader`, quote and author), the
 * long-form lore (`FactionLore`, only when the faction has lore), the
 * click-only `VoiceStrip`, a big-art leaders strip and the full
 * `FactionSummary` (abilities, breakthrough, technologies, units,
 * promissory note, game start, complexity). Nothing here re-implements
 * those sections; a faction without lore simply omits the lore block.
 *
 * The strip above the summary is the one leaders presentation on this page:
 * `FactionSummary` runs with `hideLeaders`, so its leader chips do not
 * duplicate the big-art strip (their `/leaders/<id>.webp` portraits at page
 * size, `object-fit: contain` so no figure is cropped). The strip follows the
 * stage faction, so in the derived preview (Firmament → Obsidian) it shows
 * the derived faction's leaders - each faction's leaders appear exactly once.
 */
import { useCallback, useEffect, useMemo, useState } from "react";
import type { CSSProperties } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import type { FactionInfo } from "@/api/useNewGame";
import { LabAction } from "@/domains/library/ComponentsLibraryBody";
import { fetchLabIndex, type LabIndex } from "@/domains/library/labApi";
import { withReturnContext } from "@/domains/rules/topicHref";
import {
  FactionHeader,
  FactionLore,
  FactionPortraitLayer,
  useFactionAccent,
} from "@/domains/setup/FactionBackdrop";
import { FactionSummary } from "@/domains/setup/FactionSummary";
import {
  familyOfVariant,
  VARIANT_FAMILIES,
  VARIANT_LABEL,
} from "@/domains/setup/factionVariants";
import { getFactionLore, loreToBlocks } from "@/entities/lore/factionLore";
import { getLeaderById } from "@/entities/lookup/leaders";
import { CircularFactionIcon } from "@/shared/ui/CircularFactionIcon/CircularFactionIcon";
import { VoiceStrip } from "./VoiceStrip";
import { codexEntries, codexEntryOf } from "./codexFactions";
import "@/domains/chronicle/chronicleTokens.css";
import styles from "./FactionCodexPage.module.css";

/** Leader roles in canonical order, as in the picker summary. */
const LEADER_ORDER = ["agent", "commander", "hero"] as const;

/** One leader portrait at page size; a missing file degrades to the faction symbol + caption. */
function LeaderArt({ leaderId, factionId }: { leaderId: string; factionId: string }) {
  const [failed, setFailed] = useState(false);
  const data = getLeaderById(leaderId);
  const name = data?.name ?? leaderId;
  const role = data?.type ?? "leader";

  return (
    <figure className={styles.leaderFigure}>
      <span className={styles.leaderArt}>
        {failed ? (
          <span className={styles.leaderSymbol} aria-hidden>
            <CircularFactionIcon faction={factionId} size={72} />
          </span>
        ) : (
          <img
            src={`/leaders/${leaderId}.webp`}
            alt={name}
            className={styles.leaderPortrait}
            loading="lazy"
            onError={() => setFailed(true)}
          />
        )}
      </span>
      <figcaption className={styles.leaderCaption}>
        <span className={styles.leaderName}>{name}</span>
        <span className={styles.leaderRole}>{role}</span>
      </figcaption>
    </figure>
  );
}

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
  const accent = useFactionAccent(faction.id);

  // The stage follows the summary's active faction (Firmament → Obsidian preview).
  // Stable identity: `FactionSummary` reports the active faction from an effect
  // keyed on this callback, so an inline arrow would re-fire it every render.
  const [stageFaction, setStageFaction] = useState<FactionInfo>(faction);
  useEffect(() => setStageFaction(faction), [faction]);
  const handleActiveFactionChange = useCallback((active: FactionInfo | null) => {
    if (active) setStageFaction(active);
  }, []);

  const loreBlocks = loreToBlocks(getFactionLore(stageFaction.id)?.lore);
  const hasLore = loreBlocks.length > 0;

  // The strip follows the stage faction (derived preview included): the
  // summary hides its leader chips, so this strip is each viewed faction's
  // one leaders presentation.
  const orderedLeaders = useMemo(() => {
    const byType = (type: string) =>
      stageFaction.leaders.filter((id) => getLeaderById(id)?.type === type);
    return [
      ...LEADER_ORDER.flatMap((type) => byType(type)),
      ...stageFaction.leaders.filter(
        (id) => !LEADER_ORDER.includes(getLeaderById(id)?.type as (typeof LEADER_ORDER)[number]),
      ),
    ];
  }, [stageFaction.leaders]);

  const entries = useMemo(() => codexEntries(factions), [factions]);
  const entryIndex = codexEntryOf(entries, faction.id);
  const neighbour = (offset: number) => {
    if (entries.length === 0 || entryIndex < 0) return null;
    return entries[(entryIndex + offset + entries.length) % entries.length] ?? null;
  };
  const previous = neighbour(-1);
  const next = neighbour(1);

  const family = familyOfVariant(faction.id);
  const variantSwitch = family
    ? {
        variants: (VARIANT_FAMILIES[family] ?? []).map((id) => ({
          id,
          label: VARIANT_LABEL[id] ?? id,
        })),
        currentId: faction.id,
        onSelect: (id: string) =>
          navigate(withReturnContext(`/codex/${id}`, searchParams)),
      }
    : undefined;

  const stageStyle = { "--accent": accent } as CSSProperties;

  return (
    <div className={styles.page}>
      <div className={styles.topRow}>
        <Link
          to={withReturnContext("/codex", searchParams)}
          className={styles.backLink}
        >
          ← All factions
        </Link>
        <LabTryIt faction={faction} />
      </div>

      {/* Portrait stage: full-height figure with name + quote over it (picker pieces). */}
      <div className={styles.stage} style={stageStyle} key={stageFaction.id}>
        <FactionPortraitLayer faction={stageFaction} softEdge />
        <FactionHeader faction={stageFaction} />
      </div>

      <VoiceStrip factionId={faction.id} />

      {hasLore && (
        <section aria-label="Lore" className={styles.loreSection}>
          <h2 className={styles.sectionHeading}>Lore</h2>
          <div className={styles.loreSlot} key={`lore-${stageFaction.id}`}>
            <FactionLore faction={stageFaction} />
          </div>
        </section>
      )}

      {orderedLeaders.length > 0 && (
        <section aria-label="Leaders" className={styles.leadersSection}>
          <h2 className={styles.sectionHeading}>Leaders</h2>
          <div className={styles.leaderRow}>
            {orderedLeaders.map((id) => (
              <LeaderArt key={id} leaderId={id} factionId={stageFaction.id} />
            ))}
          </div>
        </section>
      )}

      <section aria-label="Abilities and faction components" className={styles.summarySection}>
        <h2 className={styles.sectionHeading}>Abilities, technology &amp; game start</h2>
        <FactionSummary
          faction={faction}
          pax={pax}
          variantSwitch={variantSwitch}
          onActiveFactionChange={handleActiveFactionChange}
          hideLeaders
        />
      </section>

      {entries.length > 1 && (previous || next) && (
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
      )}
    </div>
  );
}
