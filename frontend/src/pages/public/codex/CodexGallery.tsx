/**
 * Faction Codex gallery (T-0481): tall portrait cards for every playable
 * faction, filterable by expansion and complexity, with a search box. Each
 * card links to the faction's character page (`/codex/<faction>`), preserving
 * the `from`/`game` return context like the public-page nav does.
 *
 * Portraits reuse the shared `portraitCandidates` chain (own file → hero →
 * faction icon) and are framed UNCROPPED (`object-fit: contain`, anchored
 * left-bottom, T-0472): the whole figure stays visible on the tall card.
 */
import { useEffect, useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { TextInput } from "@/ds";
import type { FactionInfo } from "@/api/useNewGame";
import { portraitCandidates } from "@/domains/setup/FactionBackdrop";
import {
  CODEX_EXPANSION_ORDER,
  EXPANSION_LABEL,
  expansionGroup,
  type ExpansionGroup,
} from "@/domains/setup/factionVariants";
import { withReturnContext } from "@/domains/rules/topicHref";
import { CircularFactionIcon } from "@/shared/ui/CircularFactionIcon/CircularFactionIcon";
import { codexEntries, type CodexEntry } from "./codexFactions";
import styles from "./CodexGallery.module.css";

type ExpansionFilter = ExpansionGroup | "all";

/**
 * Portrait thumbnail walking the candidate chain like `FactionPortraitLayer`:
 * each failure advances to the next source, and an exhausted chain renders
 * NO img at all (never a broken-image glyph) — just the faction symbol.
 */
function CardPortrait({ faction }: { faction: FactionInfo }) {
  const candidates = useMemo(() => portraitCandidates(faction), [faction]);
  const [index, setIndex] = useState(0);
  useEffect(() => setIndex(0), [candidates]);
  const exhausted = index >= candidates.length;
  const src = exhausted ? undefined : candidates[index];
  return (
    <span className={styles.cardArt} aria-hidden>
      {src && (
        <img
          key={src}
          src={src}
          alt=""
          className={styles.cardPortrait}
          loading="lazy"
          onError={() => setIndex((i) => i + 1)}
        />
      )}
      <span className={styles.cardSymbol}>
        <CircularFactionIcon faction={faction.id} size={30} />
      </span>
    </span>
  );
}

function FactionCard({ entry }: { entry: CodexEntry }) {
  const [searchParams] = useSearchParams();
  const { faction, label } = entry;
  const meta = [
    EXPANSION_LABEL[expansionGroup(faction.source)],
    faction.complexity ? `Complexity: ${faction.complexity}` : null,
    `${faction.commodities} commodities`,
  ].filter((part): part is string => Boolean(part));

  return (
    <Link
      to={withReturnContext(`/codex/${faction.id}`, searchParams)}
      className={styles.card}
      aria-label={label}
    >
      <CardPortrait faction={faction} />
      <span className={styles.cardBody}>
        <span className={styles.cardName}>{label}</span>
        <span className={styles.cardMeta}>{meta.join(" · ")}</span>
      </span>
    </Link>
  );
}

export function CodexGallery({ factions }: { factions: readonly FactionInfo[] }) {
  const [query, setQuery] = useState("");
  const [expansion, setExpansion] = useState<ExpansionFilter>("all");
  const [complexity, setComplexity] = useState<string>("all");

  const entries = useMemo(() => codexEntries(factions), [factions]);

  /** Complexities present in the data, easiest first, then any others alphabetically. */
  const complexities = useMemo(() => {
    const present = [...new Set(entries.map((e) => e.faction.complexity).filter(Boolean))] as string[];
    const rank = (value: string) => {
      const word = value.toLowerCase();
      if (word.includes("low") || word.includes("easy")) return 0;
      if (word.includes("med") || word.includes("mod")) return 1;
      if (word.includes("high") || word.includes("hard")) return 2;
      return 3;
    };
    return present.sort((a, b) => rank(a) - rank(b) || a.localeCompare(b));
  }, [entries]);

  const visible = useMemo(() => {
    const q = query.trim().toLowerCase();
    return entries.filter((entry) => {
      if (expansion !== "all" && expansionGroup(entry.faction.source) !== expansion) return false;
      if (complexity !== "all" && entry.faction.complexity !== complexity) return false;
      if (
        q.length > 0 &&
        !entry.label.toLowerCase().includes(q) &&
        !entry.faction.name.toLowerCase().includes(q) &&
        !entry.faction.id.toLowerCase().includes(q)
      ) {
        return false;
      }
      return true;
    });
  }, [entries, query, expansion, complexity]);

  // Discordant Stars is a Codex-only group (PAX on); with PAX off the codex
  // shows the same chips as before — no DS chip for an empty group.
  const expansionGroups = useMemo(
    () =>
      CODEX_EXPANSION_ORDER.filter(
        (group) =>
          group !== "ds" ||
          entries.some((entry) => expansionGroup(entry.faction.source) === "ds"),
      ),
    [entries],
  );

  const chipClass = (active: boolean) =>
    `${styles.chip} ${active ? styles.chipActive : ""}`;

  const filtersActive =
    query.trim().length > 0 || expansion !== "all" || complexity !== "all";

  return (
    <div className={styles.gallery}>
      <div className={styles.filters}>
        <TextInput
          placeholder="Search factions…"
          aria-label="Search factions"
          value={query}
          onChange={(event) => setQuery(event.currentTarget.value)}
        />

        <div className={styles.filterGroup} role="group" aria-label="Filter by expansion">
          <button
            type="button"
            className={chipClass(expansion === "all")}
            aria-pressed={expansion === "all"}
            onClick={() => setExpansion("all")}
          >
            All expansions
          </button>
          {expansionGroups.map((group) => (
            <button
              key={group}
              type="button"
              className={chipClass(expansion === group)}
              aria-pressed={expansion === group}
              onClick={() => setExpansion(group)}
            >
              {EXPANSION_LABEL[group]}
            </button>
          ))}
        </div>

        {complexities.length > 1 && (
          <div className={styles.filterGroup} role="group" aria-label="Filter by complexity">
            <button
              type="button"
              className={chipClass(complexity === "all")}
              aria-pressed={complexity === "all"}
              onClick={() => setComplexity("all")}
            >
              All complexities
            </button>
            {complexities.map((value) => (
              <button
                key={value}
                type="button"
                className={chipClass(complexity === value)}
                aria-pressed={complexity === value}
                onClick={() => setComplexity(value)}
              >
                {value}
              </button>
            ))}
          </div>
        )}
      </div>

      {visible.length === 0 ? (
        <p className={styles.empty}>
          {filtersActive
            ? "No factions match the current filters."
            : "No factions are available yet."}
        </p>
      ) : (
        <div className={styles.grid} role="list" aria-label="Factions">
          {visible.map((entry) => (
            <div key={entry.faction.id} role="listitem" className={styles.gridItem}>
              <FactionCard entry={entry} />
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
