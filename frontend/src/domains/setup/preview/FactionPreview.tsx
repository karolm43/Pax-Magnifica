/**
 * Router-free faction preview (T-0525): the rich faction composition the
 * Codex page shows — portrait stage (`FactionPortraitLayer` + `FactionHeader`,
 * quote and author above the centred portrait, T-0540), the full
 * `FactionSummary` (abilities, breakthrough, technologies, units, promissory
 * note, game start, complexity) FIRST, then a big-art leaders strip, long-form
 * lore and click-only voices at the bottom.
 *
 * Nothing here knows about routes: the caller supplies the variant-applied
 * faction list (`factions`), the id to show, and optional `headerSlot` /
 * `sceneNavSlot` / `footerSlot` content (the Codex page's back link + lab
 * "Try it" in the header slot and its prev/next navigation in the pinned
 * scene nav bar). Variant-family switching (Keleres)
 * is reported through `onVariantSelect` when given; without it the preview
 * cycles variants locally, so it still works standalone (e.g. in tests).
 *
 * The leaders strip is the one leaders presentation: `FactionSummary` runs
 * with `hideLeaders`, so its leader chips do not duplicate the strip (their
 * `/leaders/<id>.webp` portraits at page size, `object-fit: contain` so no
 * figure is cropped). The strip follows the stage faction, so in the derived
 * preview (Firmament → Obsidian) it shows the derived faction's leaders.
 *
 * `factions` may be source records or already variant-applied (CodexPage
 * maps them); the preview applies the active variant payload itself, exactly
 * like `FactionSummary` does, so header, voices, leaders and summary cannot
 * disagree about the content set. Applying it twice is harmless.
 */
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { CSSProperties, ReactNode } from "react";
import type { FactionInfo } from "@/api/useNewGame";
import {
  FactionHeader,
  FactionLore,
  FactionPortraitLayer,
  useFactionAccent,
} from "@/domains/setup/FactionBackdrop";
import {
  FactionSummary,
  officialFactionCatalog,
  type FactionCatalog,
} from "@/domains/setup/FactionSummary";
import {
  familyOfVariant,
  VARIANT_FAMILIES,
  VARIANT_LABEL,
} from "@/domains/setup/factionVariants";
import { DS_FACTION_LORE } from "@/entities/lore/dsFactionLore";
import { getFactionLore, loreToBlocks } from "@/entities/lore/factionLore";
import { LeaderDetailsCard } from "@/domains/cards/components/LeaderDetailsCard";
import { useDisclosure } from "@/hooks/useDisclosure";
import { variantData, withVariant } from "@/entities/lookup/variantData";
import { assetUrl } from "@/shared/assets/resolveAsset";
import { SmoothPopover } from "@/shared/ui/SmoothPopover";
import { CircularFactionIcon } from "@/shared/ui/CircularFactionIcon/CircularFactionIcon";
import { MoreBelowCue, useMoreBelow } from "@/ds";
import { VoiceStrip } from "./VoiceStrip";
import styles from "./FactionPreview.module.css";

/** Leader roles in canonical order, as in the picker summary. */
const LEADER_ORDER = ["agent", "commander", "hero"] as const;

export interface FactionPreviewProps {
  /** Id of the faction to show (a variant id for variant families). */
  factionId: string;
  /** Every faction the preview may show (source or variant-applied records). */
  factions: readonly FactionInfo[];
  /** PAX content set being created/shown; passed through to the summary. */
  pax?: boolean;
  /**
   * Component lookup resolver. Absent = the official lookups; the DS Codex
   * passes a catalog that also resolves DS ids (leaders strip + summary).
   */
  catalog?: FactionCatalog;
  /** Caller-owned content above the stage (Codex: back link + lab "Try it"). */
  headerSlot?: ReactNode;
  /**
   * Caller-owned control bar pinned above the side scroll in the scene layout
   * (Codex: prev/next navigation). Always on screen, outside the scroll area.
   */
  sceneNavSlot?: ReactNode;
  /** Caller-owned content below the summary (page layout footer slot). */
  footerSlot?: ReactNode;
  /**
   * Reports a variant-family switch (Keleres Mentak/Xxcha/Argent). Without it
   * the preview switches variants locally.
   */
  onVariantSelect?: (factionId: string) => void;
  /**
   * `"page"` (default): stage, then summary, leaders, lore and voices stacked
   * in the page scroll. `"scene"`: the near-fullscreen composition (T-0526) —
   * the quote plate centred above the portrait in its starfield column
   * (T-0540, figure centred, feet at the bottom), beside ONE scrolling
   * content column (summary, leaders, lore at natural height, voices);
   * stacked into a single scroll with a portrait band only under 1200px.
   * Used by the preview modal and the Codex page.
   */
  layout?: "page" | "scene";
}

/**
 * One leader portrait at page size; a missing file degrades to the faction
 * symbol + caption. The whole figure is a button (T-0600): clicking it opens
 * the shared `LeaderDetailsCard` popover, exactly like the clickable
 * `LeaderChip` in `FactionSummary` (which this strip replaces via
 * `hideLeaders`) and the other chips in the summary.
 */
function LeaderArt({
  leaderId,
  factionId,
  catalog,
}: {
  leaderId: string;
  factionId: string;
  catalog: FactionCatalog;
}) {
  const [failed, setFailed] = useState(false);
  const { opened, setOpened, toggle } = useDisclosure(false);
  const data = catalog.getLeader(leaderId);
  const name = data?.name ?? leaderId;
  const role = data?.type ?? "leader";
  const portraitSrc = data?.imagePath ? assetUrl(data.imagePath) : `/leaders/${leaderId}.webp`;

  return (
    <SmoothPopover opened={opened} onChange={setOpened}>
      <SmoothPopover.Target>
        <button
          type="button"
          className={styles.leaderFigure}
          onClick={toggle}
          title={name}
          aria-label={`${name}, ${role}`}
        >
          <span className={styles.leaderArt}>
            {failed ? (
              <span className={styles.leaderSymbol} aria-hidden>
                <CircularFactionIcon faction={factionId} size={72} />
              </span>
            ) : (
              <img
                src={portraitSrc}
                alt={name}
                className={styles.leaderPortrait}
                loading="lazy"
                onError={() => setFailed(true)}
              />
            )}
          </span>
          <span className={styles.leaderCaption}>
            <span className={styles.leaderName}>{name}</span>
            <span className={styles.leaderRole}>{role}</span>
          </span>
        </button>
      </SmoothPopover.Target>
      <SmoothPopover.Dropdown p={0}>
        <LeaderDetailsCard leaderId={leaderId} leader={data} />
      </SmoothPopover.Dropdown>
    </SmoothPopover>
  );
}

export function FactionPreview({
  factionId,
  factions,
  pax = false,
  catalog = officialFactionCatalog,
  headerSlot,
  sceneNavSlot,
  footerSlot,
  onVariantSelect,
  layout = "page",
}: FactionPreviewProps) {
  // The scene's ONE scroll container (T-0526 attempt 3): the content column
  // beside the portrait, at every width. The More-below cue lives in its own
  // non-scrolling row under it (StatusPhasePanel pattern), so it never
  // covers text; thinner than 1200px the same column scrolls under the
  // portrait band instead of beside it.
  const sideRef = useRef<HTMLDivElement>(null);
  const [moreInSide, scrollSideOn] = useMoreBelow(sideRef);
  // Local variant cycling when the caller does not own the selection.
  const [localVariantId, setLocalVariantId] = useState<string | null>(null);
  useEffect(() => setLocalVariantId(null), [factionId]);

  // The active variant payload is the dependency, so the list re-maps the
  // moment PAX data is applied or cleared (CodexPage pattern).
  const factionVariants = variantData().entries.factions;
  const displayFactions = useMemo(
    () =>
      factions.map(
        (faction) => withVariant("factions", faction.id, faction) ?? faction,
      ),
    [factions, factionVariants],
  );

  const shownId =
    localVariantId !== null &&
    displayFactions.some((faction) => faction.id === localVariantId)
      ? localVariantId
      : factionId;
  const faction =
    displayFactions.find((candidate) => candidate.id === shownId) ?? null;

  const accent = useFactionAccent(faction?.id ?? factionId);

  // The stage follows the summary's active faction (Firmament → Obsidian preview).
  // Stable identity: `FactionSummary` reports the active faction from an effect
  // keyed on this callback, so an inline arrow would re-fire it every render.
  const [stageFaction, setStageFaction] = useState<FactionInfo | null>(faction);
  useEffect(() => {
    if (faction) setStageFaction(faction);
  }, [faction]);
  const handleActiveFactionChange = useCallback((active: FactionInfo | null) => {
    if (active) setStageFaction(active);
  }, []);

  const stage = stageFaction ?? faction;

  const loreBlocks = loreToBlocks(
    stage ? (getFactionLore(stage.id) ?? DS_FACTION_LORE[stage.id])?.lore : undefined,
  );
  const hasLore = loreBlocks.length > 0;

  // The strip follows the stage faction (derived preview included): the
  // summary hides its leader chips, so this strip is each viewed faction's
  // one leaders presentation.
  const orderedLeaders = useMemo(() => {
    if (!stage) return [];
    const byType = (type: string) =>
      stage.leaders.filter((id) => catalog.getLeader(id)?.type === type);
    return [
      ...LEADER_ORDER.flatMap((type) => byType(type)),
      ...stage.leaders.filter(
        (id) => !LEADER_ORDER.includes(catalog.getLeader(id)?.type as (typeof LEADER_ORDER)[number]),
      ),
    ];
  }, [stage, catalog]);

  const family = faction ? familyOfVariant(faction.id) : null;
  const variantSwitch =
    family && faction
      ? {
          variants: (VARIANT_FAMILIES[family] ?? []).map((id) => ({
            id,
            label: VARIANT_LABEL[id] ?? id,
          })),
          currentId: faction.id,
          onSelect: (id: string) => {
            if (onVariantSelect) onVariantSelect(id);
            else setLocalVariantId(id);
          },
        }
      : undefined;

  if (!faction || !stage) return null;

  const stageStyle = { "--accent": accent } as CSSProperties;

  const voices = <VoiceStrip factionId={faction.id} />;

  const lore = hasLore ? (
    <section aria-label="Lore" className={styles.loreSection}>
      <h2 className={styles.sectionHeading}>Lore</h2>
      <div className={styles.loreSlot} key={`lore-${stage.id}`}>
        <FactionLore faction={stage} />
      </div>
    </section>
  ) : null;

  const leaders = orderedLeaders.length > 0 ? (
    <section aria-label="Leaders" className={styles.leadersSection}>
      <h2 className={styles.sectionHeading}>Leaders</h2>
      <div className={styles.leaderRow}>
        {orderedLeaders.map((id) => (
          <LeaderArt key={id} leaderId={id} factionId={stage.id} catalog={catalog} />
        ))}
      </div>
    </section>
  ) : null;

  const summary = (
    <section aria-label="Abilities and faction components" className={styles.summarySection}>
      <h2 className={styles.sectionHeading}>Abilities, technology &amp; game start</h2>
      <FactionSummary
        faction={faction}
        pax={pax}
        catalog={catalog}
        variantSwitch={variantSwitch}
        onActiveFactionChange={handleActiveFactionChange}
        hideLeaders
        withTexts={layout === "scene"}
      />
    </section>
  );

  // Scene (T-0540): the header plate (name + quote + author) is centred above
  // the portrait in the portrait column, so the quote heads the figure and
  // never covers its head (SH-27); the figure stands centred on the starfield.
  // No `softEdge`: its one-sided right fade would eat into the centred figure;
  // `centered` feathers both side edges (and the bottom) of the image box instead.
  const portraitBlock = (
    <>
      <div className={styles.sceneQuote} key={`head-${stage.id}`}>
        <FactionHeader faction={stage} />
      </div>
      <div className={styles.stageInner} key={stage.id}>
        <FactionPortraitLayer faction={stage} centered />
      </div>
    </>
  );

  if (layout === "scene") {
    return (
      <div className={`${styles.preview} ${styles.previewScene}`}>
        <div className={styles.sceneMain} style={stageStyle}>
          {portraitBlock}
        </div>
        <div className={styles.sceneSide}>
          {sceneNavSlot ? <div className={styles.sceneNav}>{sceneNavSlot}</div> : null}
          <div
            className={`${styles.sceneScroll} ${sceneNavSlot ? styles.sceneScrollWithNav : ""}`}
            ref={sideRef}
          >
            {headerSlot}
            {summary}
            {leaders}
            {lore}
            {voices}
            {footerSlot}
          </div>
          {moreInSide && (
            <div className={styles.sceneSideCue}>
              <MoreBelowCue onClick={scrollSideOn} />
            </div>
          )}
        </div>
      </div>
    );
  }

  return (
    <div className={styles.preview}>
      {headerSlot}

      {/* Portrait stage: centred figure on the starfield, name + quote in the
          reserved band above it (picker pieces). */}
      <div className={styles.stage} style={stageStyle} key={stage.id}>
        <FactionPortraitLayer faction={stage} centered />
        <FactionHeader faction={stage} />
      </div>

      {summary}
      {leaders}
      {lore}
      {voices}
      {footerSlot}
    </div>
  );
}
