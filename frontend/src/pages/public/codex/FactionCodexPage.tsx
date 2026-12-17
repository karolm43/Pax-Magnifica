/**
 * Faction character page (T-0481): the codex entry for one faction. The rich
 * composition itself — portrait stage with the quote above the figure, the
 * full `FactionSummary`, leaders strip, lore and voices (T-0540 order) — is
 * the shared, router-free `FactionPreview`
 * (T-0525); this page only owns what is route-shaped: the back link and the
 * lab "Try it" (header slot), prev/next navigation in the gallery order
 * (scene nav bar, T-0683), variant switching by navigation, and the page-level
 * exits: a click outside the scene composition or Escape returns to the
 * gallery, ArrowLeft / ArrowRight move to the neighbours (T-0683).
 *
 * One leaders presentation: the preview runs `FactionSummary` with
 * `hideLeaders`, so the big-art leaders strip (following the stage faction,
 * derived preview included) is each viewed faction's only one.
 */
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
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
import { ESCAPE_PRIORITY, useEscapeLayer } from "@/ds";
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

/** True when the key event belongs to a text field the arrows should not steal. */
function isEditableTarget(target: EventTarget | null): boolean {
  if (!(target instanceof HTMLElement)) return false;
  const contentEditableAttr = target.getAttribute("contenteditable");
  return (
    target.tagName === "INPUT" ||
    target.tagName === "TEXTAREA" ||
    target.tagName === "SELECT" ||
    target.isContentEditable ||
    target.contentEditable === "true" ||
    target.contentEditable === "" ||
    (contentEditableAttr !== null && contentEditableAttr !== "false")
  );
}

/** An open details card / popover / design-system modal owns Escape until it closes. */
function hasOpenDetailsCard(): boolean {
  return document.querySelector("#ds-portal-root [data-open]") !== null;
}

/** True when the event target sits inside a strip that scrolls horizontally. */
function isInHorizontalScroll(target: EventTarget | null): boolean {
  if (!(target instanceof Element)) return false;
  for (let el: Element | null = target; el && el !== document.body; el = el.parentElement) {
    const overflowX = getComputedStyle(el).overflowX;
    if (
      (overflowX === "auto" || overflowX === "scroll") &&
      el.scrollWidth > el.clientWidth
    ) {
      return true;
    }
  }
  return false;
}

/**
 * Page chrome (top bar, controls) and portal popovers are never the "backdrop
 * around the scene"; a click there must not count as an outside click.
 */
const OUTSIDE_CLICK_IGNORE =
  "header, a, button, input, select, textarea, label, [role='button'], [role='link'], [contenteditable], #ds-portal-root, [data-open]";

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
  const pageRef = useRef<HTMLDivElement>(null);
  // DS factions are display only: no lab "Try it" and no seat action.
  const isDs = faction.source === "ds" || faction.id in dsFactions;

  const galleryHref = withReturnContext("/codex", searchParams);
  const entries = useMemo(() => codexEntries(factions), [factions]);
  const entryIndex = codexEntryOf(entries, faction.id);
  const neighbour = useCallback(
    (offset: number) => {
      if (entries.length === 0 || entryIndex < 0) return null;
      return entries[(entryIndex + offset + entries.length) % entries.length] ?? null;
    },
    [entries, entryIndex],
  );
  const previous = neighbour(-1);
  const next = neighbour(1);
  const hasNeighbours = entries.length > 1 && (previous !== null || next !== null);

  // Click on the page backdrop around the scene composition returns to the
  // gallery. Clicks inside the scene (portrait, side panel, pinned prev/next)
  // and on portaled details cards / popovers never close the page.
  useEffect(() => {
    const onPointerDown = (event: PointerEvent) => {
      if (event.button !== 0) return;
      const target = event.target;
      if (!(target instanceof Element)) return;
      if (pageRef.current?.contains(target)) return;
      if (target.closest(OUTSIDE_CLICK_IGNORE)) return;
      navigate(galleryHref);
    };
    document.addEventListener("pointerdown", onPointerDown);
    return () => document.removeEventListener("pointerdown", onPointerDown);
  }, [navigate, galleryHref]);

  // Escape behaves like the outside click, unless a details card / popover is
  // open: returning false passes the key down the shared Escape stack to it.
  useEscapeLayer(ESCAPE_PRIORITY.takeover, () => {
    if (hasOpenDetailsCard()) return false;
    navigate(galleryHref);
  });

  // ArrowLeft / ArrowRight move through the gallery order like the links.
  // They yield to text fields, horizontally scrolling strips and open
  // details cards / popovers / design-system modals (same guard as Escape).
  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.altKey || event.ctrlKey || event.metaKey) return;
      if (event.key !== "ArrowLeft" && event.key !== "ArrowRight") return;
      if (isEditableTarget(event.target)) return;
      if (isInHorizontalScroll(event.target)) return;
      if (hasOpenDetailsCard()) return;
      const target = event.key === "ArrowLeft" ? previous : next;
      if (!hasNeighbours || !target) return;
      event.preventDefault();
      navigate(withReturnContext(`/codex/${target.faction.id}`, searchParams));
    };
    document.addEventListener("keydown", onKeyDown);
    return () => document.removeEventListener("keydown", onKeyDown);
  }, [previous, next, hasNeighbours, navigate, searchParams]);

  return (
    <div ref={pageRef} className={styles.page}>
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
            <Link to={galleryHref} className={styles.backLink}>
              ← All factions
            </Link>
            {!isDs && <LabTryIt faction={faction} />}
          </div>
        }
        sceneNavSlot={
          hasNeighbours ? (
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
