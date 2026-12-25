import type { ActivityEntry, ActivityKind } from "@/api/useBoardEditor";

/**
 * The Activity panel's category filters (T-0517): the single definition of which
 * feed entries a view shows. The panel's toolbar uses {@link matchesActivityFilter}
 * for every chip, and `RecentActivity` ("What just happened") reuses the default
 * "all" view through the same function, so an entry the panel hides by default
 * (God-Mode edits) is hidden in the short list too — the two can no longer drift.
 */
export type ActivityFilterKey =
  | "all"
  | "strategy"
  | "moves"
  | "combat"
  | "economy"
  | "progress"
  | "flow"
  | "admin";

export const ACTIVITY_FILTERS: {
  key: ActivityFilterKey;
  label: string;
  kinds: ActivityKind[] | null;
  tone?: string;
}[] = [
  { key: "all", label: "All", kinds: null },
  { key: "strategy", label: "Strategy", kinds: ["strategy"], tone: "var(--gd-purple)" },
  { key: "moves", label: "Moves", kinds: ["tactical", "exploration"], tone: "var(--gd-blue)" },
  { key: "combat", label: "Combat", kinds: ["combat"], tone: "var(--gd-red)" },
  { key: "economy", label: "Trades", kinds: ["economy"], tone: "var(--gd-cyan)" },
  { key: "progress", label: "Progress", kinds: ["scoring", "misc"], tone: "var(--gd-green)" },
  { key: "flow", label: "Turns", kinds: ["turn"], tone: "var(--gd-gray)" },
  { key: "admin", label: "God Mode", kinds: ["godmode"], tone: "var(--gd-orange)" },
];

/**
 * Whether `entry` passes the given panel filter. The default "all" view hides
 * God-Mode edits; every other chip shows only its own kinds.
 */
export function matchesActivityFilter(entry: ActivityEntry, filter: ActivityFilterKey): boolean {
  const def = ACTIVITY_FILTERS.find((f) => f.key === filter);
  if (!def || def.kinds === null) return entry.activity.kind !== "godmode";
  return def.kinds.includes(entry.activity.kind);
}
