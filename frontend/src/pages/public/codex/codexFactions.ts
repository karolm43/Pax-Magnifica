/**
 * Codex ordering (T-0481): the gallery and the prev/next navigation walk ONE
 * representative per faction-list entry — variant families (Keleres) collapse
 * to their first variant, exactly as in the setup picker — sorted by display
 * label. Pure helpers shared by `CodexGallery` and `FactionCodexPage`.
 */
import type { FactionInfo } from "@/api/useNewGame";
import {
  collapseVariants,
  firstVariant,
  type FactionListEntry,
} from "@/domains/setup/factionVariants";

export interface CodexEntry {
  /** Representative faction: the variant a family card links to (its first in canonical order). */
  faction: FactionInfo;
  /** Display label: the family label for variants, else the faction's own name. */
  label: string;
  /** Every faction id behind this entry (a family contributes all its variants). */
  ids: string[];
}

function entryFaction(entry: FactionListEntry, byId: ReadonlyMap<string, FactionInfo>): CodexEntry {
  if (entry.kind === "single") {
    return { faction: entry.faction, label: entry.faction.name, ids: [entry.faction.id] };
  }
  const representative =
    byId.get(firstVariant(entry.family)) ?? entry.variants[0] ?? null;
  if (!representative) {
    // A collapsed entry always carries at least one variant; this only guards the type.
    return { faction: entry.variants[0], label: entry.label, ids: [] };
  }
  return {
    faction: representative,
    label: entry.label,
    ids: entry.variants.map((variant) => variant.id),
  };
}

/** Collapsed, name-sorted codex entries for a faction list. */
export function codexEntries(factions: readonly FactionInfo[]): CodexEntry[] {
  const byId = new Map(factions.map((faction) => [faction.id, faction]));
  return collapseVariants([...factions])
    .map((entry) => entryFaction(entry, byId))
    .sort((a, b) => a.label.localeCompare(b.label));
}

/** The entry a faction belongs to (itself, or its variant family), if listed. */
export function codexEntryOf(
  entries: readonly CodexEntry[],
  factionId: string,
): number {
  return entries.findIndex((entry) => entry.ids.includes(factionId));
}
